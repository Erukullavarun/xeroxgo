"""
XeroxGo Core Configuration
Configured for fully offline Raspberry Pi deployment with HP Smart Tank 585.
"""

import os
from pathlib import Path
from pydantic_settings import BaseSettings
from typing import List, Set

class Settings(BaseSettings):
    PROJECT_NAME: str = "XeroxGo"
    PROJECT_TAGLINE: str = "Scan. Customize. Print. Collect."
    VERSION: str = "1.0.0"
    API_PREFIX: str = "/api"
    
    # Environment
    ENV: str = "production"
    DEBUG: bool = False
    
    # Security
    SECRET_KEY: str = "xg_offline_local_pi_secret_key_8f7b2c9d1a3e50462981"
    OWNER_PIN_HASH: str = ""  # Hash of maintenance owner PIN (defaults to 1234 on first boot)
    SESSION_EXPIRE_HOURS: int = 4
    
    # Network
    SERVER_IP: str = "192.168.50.10"
    SERVER_PORT: int = 8000
    WIFI_SSID: str = "XeroxGo-Local"
    WIFI_PASSWORD: str = "printoffline"
    
    # Local SQLite Database with WAL mode
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    ROOT_DIR: Path = BASE_DIR.parent
    DATABASE_PATH: Path = BASE_DIR / "xeroxgo.db"
    DATABASE_URL: str = f"sqlite+aiosqlite:///{BASE_DIR / 'xeroxgo.db'}"
    
    # File Storage Paths (Conforming to Section 29)
    STORAGE_DIR: Path = ROOT_DIR / "storage"
    UPLOAD_DIR: Path = STORAGE_DIR / "uploads"
    QUARANTINE_DIR: Path = STORAGE_DIR / "quarantine"
    PREVIEWS_DIR: Path = STORAGE_DIR / "previews"
    PRINT_READY_DIR: Path = STORAGE_DIR / "print-ready"
    TEMP_DIR: Path = STORAGE_DIR / "temporary"
    
    # Abuse Prevention & Operational Limits (Section 24)
    MAX_FILE_SIZE_MB: int = 25
    MAX_ORDER_FILES_COUNT: int = 20
    MAX_TOTAL_ORDER_MB: int = 100
    MAX_SHEETS_PER_ORDER: int = 20
    MAX_COPIES_PER_ORDER: int = 3
    MAX_ACTIVE_ORDERS_PER_SESSION: int = 2
    MAX_QUEUE_LENGTH: int = 50
    GLOBAL_DAILY_SHEET_LIMIT: int = 500
    GLOBAL_DAILY_COLOR_LIMIT: int = 100
    
    # Allowed File Extensions & Mime Types
    ALLOWED_EXTENSIONS: Set[str] = {
        "pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx",
        "jpg", "jpeg", "png", "webp", "heic", "txt"
    }
    
    # Conversion limits
    CONVERSION_TIMEOUT_SECONDS: int = 30
    MAX_IMAGE_PIXELS: int = 40_000_000  # Prevent decompression bomb
    MIN_DPI_WARNING: int = 150
    
    # Privacy & Automatic Cleanup (Section 25)
    ABANDONED_FILE_HOURS: int = 1
    COMPLETED_FILE_RETENTION_MINUTES: int = 60
    CLEANUP_INTERVAL_MINUTES: int = 15
    
    # Printer Configuration (HP Smart Tank 585)
    PRINTER_NAME: str = "HP_Smart_Tank_585"
    PRINTER_MODEL: str = "HP Smart Tank 585"
    CUPS_SERVER: str = "localhost"
    CUPS_PORT: int = 631
    ALLOW_MOCK_PRINTER_IF_UNAVAILABLE: bool = True  # Fallback for dev / cross-platform testing
    
    # CORS (Local Network & Dev)
    CORS_ORIGINS: List[str] = [
        "http://localhost",
        "http://localhost:5173",
        "http://localhost:8000",
        "http://127.0.0.1",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:8000",
        "http://192.168.50.10",
        "http://192.168.50.1",
    ]

    class Config:
        case_sensitive = True
        env_file = ".env"
        extra = "ignore"

settings = Settings()

# Ensure storage directories exist
for path in [
    settings.STORAGE_DIR,
    settings.UPLOAD_DIR,
    settings.QUARANTINE_DIR,
    settings.PREVIEWS_DIR,
    settings.PRINT_READY_DIR,
    settings.TEMP_DIR,
]:
    path.mkdir(parents=True, exist_ok=True)
