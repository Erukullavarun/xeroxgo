"""
Database Connection & Lifecycle Management
Configures SQLite with Write-Ahead Logging (WAL) and foreign keys enabled.
"""

import logging
from sqlalchemy import event, select, text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings

logger = logging.getLogger("xeroxgo.database")

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}
)

# Enable SQLite WAL mode, foreign keys, and 5000ms busy timeout on connection
@event.listens_for(engine.sync_engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    if "sqlite" in settings.DATABASE_URL:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.execute("PRAGMA busy_timeout=5000;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.close()

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False
)

class Base(DeclarativeBase):
    pass

async def get_db():
    """Dependency providing per-request database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

async def init_db():
    """Initializes schema and seeds HP Smart Tank 585 and system settings."""
    from app.models.models import Printer, SystemSetting

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        # 1. Seed or update HP Smart Tank 585 printer
        res = await session.execute(select(Printer).filter_by(name=settings.PRINTER_MODEL))
        existing_printer = res.scalar_one_or_none()
        
        if not existing_printer:
            logger.info("Seeding default HP Smart Tank 585 printer...")
            hp_printer = Printer(
                name=settings.PRINTER_MODEL,
                uri=f"ipp://{settings.SERVER_IP}:631/printers/{settings.PRINTER_NAME}",
                driver_name="everywhere",
                connection_type="ipp",
                is_color=True,
                is_duplex=False,  # HP Smart Tank 585 has no automatic duplexer
                supported_paper_sizes=["A4", "A6", "B5", "Letter", "Legal", "4x6 Photo"],
                supported_qualities=["draft", "normal", "high"],
                supported_color_modes=["monochrome", "grayscale", "color"],
                is_default=True,
                is_online=True,
                state="idle",
                state_reasons=["none"],
                status_message="Available — Ready for print requests",
                paper_tray_status="ready"
            )
            session.add(hp_printer)

        # 2. Seed System Settings
        default_settings = {
            "shop_name": ("XeroxGo Express", "string", "Display name of the self-service print shop", True),
            "tagline": ("Scan. Customize. Print. Collect.", "string", "Official system tagline", True),
            "auto_print_enabled": ("true", "bool", "Automatic printing without administrator approval", True),
            "server_ip": (settings.SERVER_IP, "string", "Local server IP address", True),
            "wifi_ssid": (settings.WIFI_SSID, "string", "Local Wi-Fi SSID", True),
            "price_per_sheet_bw": ("2.00", "float", "Price per sheet for Black and White (INR)", True),
            "price_per_sheet_color": ("10.00", "float", "Price per sheet for Color (INR)", True),
            "max_file_size_mb": (str(settings.MAX_FILE_SIZE_MB), "int", "Maximum single file size in MB", True),
            "max_sheets_per_order": (str(settings.MAX_SHEETS_PER_ORDER), "int", "Maximum sheets per print order", True),
            "max_copies_per_order": (str(settings.MAX_COPIES_PER_ORDER), "int", "Maximum copies allowed", True),
            "file_retention_minutes": (str(settings.COMPLETED_FILE_RETENTION_MINUTES), "int", "File retention in minutes after print", False),
            "daily_access_code": ("", "string", "Optional daily shop PIN code (empty to disable)", True),
        }

        for key, (val, val_type, desc, is_pub) in default_settings.items():
            check = await session.execute(select(SystemSetting).filter_by(key=key))
            if not check.scalar_one_or_none():
                session.add(SystemSetting(
                    key=key,
                    value=val,
                    value_type=val_type,
                    description=desc,
                    is_public=is_pub
                ))

        await session.commit()
        logger.info("Database schema and seeds ready.")
