import os
import sys
os.environ["DISABLE_SQLALCHEMY_CEXT"] = "1"

from pathlib import Path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

import pytest
import asyncio
from app.core.database import init_db, engine
from sqlalchemy import text

@pytest.mark.asyncio
async def test_schema():
    await init_db()
    async with engine.connect() as conn:
        res = await conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;"))
        tables = [r[0] for r in res.fetchall()]
        print("DATABASE_TABLES:", tables)
        expected_tables = [
            "customer_sessions", "orders", "order_files", "print_settings",
            "collage_images", "printers", "print_jobs", "print_job_events",
            "queue_tokens", "security_events", "system_settings", "audit_logs"
        ]
        for tbl in expected_tables:
            assert tbl in tables, f"Expected table {tbl} not found in database"
        
        # Verify WAL mode
        res_wal = await conn.execute(text("PRAGMA journal_mode;"))
        wal_mode = res_wal.scalar()
        print("JOURNAL_MODE:", wal_mode)
        assert wal_mode.lower() == "wal"

if __name__ == "__main__":
    asyncio.run(test_schema())
