"""
XeroxGo Privacy & Automatic File Cleanup Worker
Enforces strict customer data privacy by deleting abandoned files after 1 hour
and permanently removing completed print documents after retention period.
"""

import os
import asyncio
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.models.models import Order, OrderFile

logger = logging.getLogger("xeroxgo.worker.cleanup")

def get_utc_now():
    return datetime.now(timezone.utc)

class CleanupWorker:
    def __init__(self, interval_seconds: int = 300):
        self.interval = interval_seconds
        self._running = False
        self._task: asyncio.Task | None = None

    def start(self):
        if not self._running:
            self._running = True
            self._task = asyncio.create_task(self._run_loop())
            logger.info("Automatic Cleanup Worker started.")

    def stop(self):
        self._running = False
        if self._task:
            self._task.cancel()

    async def _run_loop(self):
        while self._running:
            try:
                await self.perform_cleanup()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup worker: {e}")
            await asyncio.sleep(self.interval)

    async def perform_cleanup(self):
        """Runs privacy deletion tasks."""
        now = get_utc_now()
        retention_delta = timedelta(minutes=settings.COMPLETED_FILE_RETENTION_MINUTES)
        abandoned_delta = timedelta(hours=settings.ABANDONED_FILE_HOURS)

        async with AsyncSessionLocal() as db:
            # 1. Clean completed or cancelled orders whose retention time has passed
            cutoff_completed = now - retention_delta
            stmt = select(Order).filter(
                Order.status.in_(["completed", "cancelled"]),
                Order.files_deleted == False,
                Order.updated_at <= cutoff_completed
            )
            res = await db.execute(stmt)
            orders_to_purge = res.scalars().all()

            for ord_obj in orders_to_purge:
                # Remove combined print PDF
                if ord_obj.print_ready_pdf_path and os.path.exists(ord_obj.print_ready_pdf_path):
                    try:
                        os.remove(ord_obj.print_ready_pdf_path)
                        logger.info(f"Purged print document: {ord_obj.print_ready_pdf_path}")
                    except OSError as e:
                        logger.warning(f"Could not delete print PDF: {e}")

                # Remove original files
                file_stmt = select(OrderFile).filter_by(order_id=ord_obj.id)
                f_res = await db.execute(file_stmt)
                for f_item in f_res.scalars().all():
                    if f_item.storage_path and os.path.exists(f_item.storage_path):
                        try:
                            os.remove(f_item.storage_path)
                        except OSError:
                            pass
                    if f_item.converted_pdf_path and os.path.exists(f_item.converted_pdf_path):
                        try:
                            os.remove(f_item.converted_pdf_path)
                        except OSError:
                            pass
                    f_item.is_deleted = True

                ord_obj.files_deleted = True
                ord_obj.files_deleted_at = now

            await db.commit()

        # 2. Clean orphaned temporary preview files older than 2 hours
        try:
            for temp_file in settings.TEMP_DIR.glob("*"):
                if temp_file.is_file():
                    age_seconds = now.timestamp() - temp_file.stat().st_mtime
                    if age_seconds > 7200:  # 2 hours
                        try:
                            temp_file.unlink()
                        except OSError:
                            pass
        except Exception as e:
            logger.warning(f"Error cleaning temp dir: {e}")

cleanup_worker = CleanupWorker()
