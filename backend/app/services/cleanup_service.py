import os
import shutil
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timedelta, timezone
from pathlib import Path
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.core.config import settings
from app.models.models import Order, OrderFile, ShopSettings

logger = logging.getLogger("xeroxgo.cleanup")

class CleanupService:
    @staticmethod
    def securely_delete_file(file_path: Optional[str]) -> bool:
        """Removes a file from disk safely."""
        if not file_path:
            return False
        try:
            p = Path(file_path)
            if p.exists() and p.is_file():
                p.unlink(missing_ok=True)
                return True
        except Exception as e:
            logger.error(f"Error securely deleting file {file_path}: {e}")
        return False

    @classmethod
    async def cleanup_expired_orders(cls, db: AsyncSession) -> Dict[str, int]:
        """
        Deletes files for completed orders older than file_retention_hours (default 24h)
        and cancelled orders. Retains non-sensitive metadata for shop records.
        """
        now = datetime.now(timezone.utc)
        stats = {"completed_cleaned": 0, "cancelled_cleaned": 0, "files_removed": 0}

        # 1. Completed orders past retention window
        # Find orders with files_deleted=False where ready_at or collected_at older than retention
        stmt = select(Order).filter(
            Order.files_deleted == False,
            Order.status.in_(["collected", "ready_for_collection"]),
            Order.created_at <= now - timedelta(hours=settings.DEFAULT_FILE_RETENTION_HOURS)
        )
        res = await db.execute(stmt)
        expired_orders = res.scalars().all()

        for order in expired_orders:
            # Delete order files
            files_stmt = select(OrderFile).filter_by(order_id=order.id)
            f_res = await db.execute(files_stmt)
            files = f_res.scalars().all()
            for f in files:
                cls.securely_delete_file(f.storage_path)
                cls.securely_delete_file(f.converted_storage_path)
                stats["files_removed"] += 1
            order.files_deleted = True
            order.files_deleted_at = now
            stats["completed_cleaned"] += 1

        # 2. Cancelled or Failed orders past 2 hours
        cancel_stmt = select(Order).filter(
            Order.files_deleted == False,
            Order.status.in_(["cancelled", "failed"]),
            Order.created_at <= now - timedelta(hours=2)
        )
        c_res = await db.execute(cancel_stmt)
        cancelled_orders = c_res.scalars().all()

        for order in cancelled_orders:
            files_stmt = select(OrderFile).filter_by(order_id=order.id)
            f_res = await db.execute(files_stmt)
            files = f_res.scalars().all()
            for f in files:
                cls.securely_delete_file(f.storage_path)
                cls.securely_delete_file(f.converted_storage_path)
                stats["files_removed"] += 1
            order.files_deleted = True
            order.files_deleted_at = now
            stats["cancelled_cleaned"] += 1

        await db.commit()
        return stats

    @classmethod
    def cleanup_temp_storage(cls) -> int:
        """Cleans up temp directory files older than abandoned_upload_hours."""
        cleaned = 0
        threshold = datetime.now() - timedelta(hours=settings.ABANDONED_UPLOAD_HOURS)
        for p in settings.TEMP_DIR.glob("*"):
            try:
                if p.is_file():
                    mtime = datetime.fromtimestamp(p.stat().st_mtime)
                    if mtime < threshold:
                        p.unlink(missing_ok=True)
                        cleaned += 1
            except Exception as e:
                logger.error(f"Failed to clean temp file {p}: {e}")
        return cleaned
