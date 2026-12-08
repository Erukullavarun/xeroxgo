"""
XeroxGo Background Automatic Printing Worker
Runs continuously on the Raspberry Pi server.
Performs transactional job claiming, idempotency verification,
CUPS job submission, and live order status tracking.
"""

import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import select, update
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.models.models import Order, PrintJob, PrintJobEvent, SystemSetting, Printer, CustomerSession
from app.printer.cups_service import cups_service

logger = logging.getLogger("xeroxgo.worker.print")

def get_utc_now():
    return datetime.now(timezone.utc)

class PrintQueueWorker:
    def __init__(self, poll_interval_seconds: float = 2.0):
        self.poll_interval = poll_interval_seconds
        self._running = False
        self._task: asyncio.Task | None = None

    def start(self):
        """Starts the background print worker task."""
        if not self._running:
            self._running = True
            self._task = asyncio.create_task(self._run_loop())
            logger.info("Automatic Print Queue Worker started.")

    def stop(self):
        """Stops the worker gracefully."""
        self._running = False
        if self._task:
            self._task.cancel()
            logger.info("Automatic Print Queue Worker stopped.")

    async def _run_loop(self):
        """Continuous polling and job processing loop."""
        while self._running:
            try:
                await self.process_next_job()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in print worker loop: {e}", exc_info=True)
            await asyncio.sleep(self.poll_interval)

    async def process_next_job(self):
        """
        Atomically claims the next pending print job and submits it to CUPS.
        """
        async with AsyncSessionLocal() as db:
            # 1. Check if auto_print_enabled is ON
            setting_res = await db.execute(select(SystemSetting).filter_by(key="auto_print_enabled"))
            auto_setting = setting_res.scalar_one_or_none()
            if auto_setting and auto_setting.value.lower() != "true":
                # Emergency pause or disabled
                return

            # Always monitor any existing in-flight jobs first
            await self._monitor_active_jobs(db)

            # 2. Check if printer is online and accepting jobs
            printer_status = cups_service.get_status()
            if not printer_status.is_online or not printer_status.is_accepting_jobs:
                # Do not dispatch jobs while printer is offline or in error state
                return

            # If printer is currently busy printing a previous job, wait
            if printer_status.state in ("Busy", "Paper required", "Printing error", "Queue paused"):
                return

            # 3. Find next pending print job in queue (FIFO)
            stmt = (
                select(PrintJob)
                .join(Order)
                .filter(PrintJob.status == "pending", Order.status == "queued")
                .order_by(PrintJob.created_at.asc())
                .limit(1)
            )
            res = await db.execute(stmt)
            job = res.scalar_one_or_none()

            if not job:
                # Also check active jobs to see if any completed
                await self._monitor_active_jobs(db)
                return

            # 4. Transactionally claim job
            job.status = "claimed"
            job.claimed_at = get_utc_now()
            
            # Update order to 'printing'
            order_res = await db.execute(select(Order).filter_by(id=job.order_id))
            order = order_res.scalar_one_or_none()
            if order:
                order.status = "printing"
                order.started_printing_at = get_utc_now()

            # Record event
            event = PrintJobEvent(
                print_job_id=job.id,
                event_type="claimed",
                message=f"Job claimed by automatic printing worker for Token {order.token_number if order else 'Unknown'}"
            )
            db.add(event)
            await db.commit()

            # 5. Submit document to CUPS via CupsPrinterService
            try:
                pdf_path = job.print_file_path
                if not Path(pdf_path).exists():
                    raise FileNotFoundError(f"Print file missing: {pdf_path}")

                # Load print settings
                color_mode = "monochrome"
                paper_size = "A4"
                quality = "normal"
                orientation = "portrait"
                scaling = "fit"
                if order and order.print_settings:
                    color_mode = order.print_settings.color_mode
                    paper_size = order.print_settings.paper_size
                    quality = order.print_settings.quality
                    orientation = order.print_settings.orientation or "portrait"
                    scaling = order.print_settings.scaling or "fit"

                cups_job_id, submit_msg = cups_service.submit_job(
                    file_path=pdf_path,
                    title=f"XeroxGo-{order.token_number if order else 'Doc'}",
                    copies=job.copies,
                    color_mode=color_mode,
                    paper_size=paper_size,
                    quality=quality,
                    scaling=scaling,
                    orientation=orientation
                )

                # Update job record with CUPS job ID
                job.cups_job_id = cups_job_id
                job.status = "submitted"
                job.submitted_to_cups_at = get_utc_now()

                event_sub = PrintJobEvent(
                    print_job_id=job.id,
                    event_type="submitted",
                    message=submit_msg,
                    metadata_json={"cups_job_id": cups_job_id, "printer": cups_service.printer_name}
                )
                db.add(event_sub)
                await db.commit()
                logger.info(f"Dispatched order {order.token_number if order else job.id} to CUPS as job #{cups_job_id}")

            except Exception as e:
                logger.error(f"Failed to submit print job {job.id} to CUPS: {e}")
                job.status = "failed"
                job.error_message = str(e)
                if order:
                    order.status = "failed"
                    order.failure_reason = str(e)

                event_err = PrintJobEvent(
                    print_job_id=job.id,
                    event_type="error",
                    message=f"CUPS submission failed: {e}"
                )
                db.add(event_err)
                await db.commit()

    async def _monitor_active_jobs(self, db):
        """Monitors in-flight submitted CUPS jobs and marks them completed upon physical printing."""
        active_stmt = select(PrintJob).filter(PrintJob.status.in_(["submitted", "printing"]))
        active_res = await db.execute(active_stmt)
        active_jobs = active_res.scalars().all()

        for ajob in active_jobs:
            if not ajob.cups_job_id:
                continue

            status_info = cups_service.query_job_status(ajob.cups_job_id)
            c_status = status_info.get("status")

            if c_status == "completed":
                ajob.status = "completed"
                ajob.completed_at = get_utc_now()
                ajob.physical_completion_verified = status_info.get("physical_verified", True)

                # Update parent order
                order_res = await db.execute(select(Order).filter_by(id=ajob.order_id))
                ord_obj = order_res.scalar_one_or_none()
                if ord_obj:
                    ord_obj.status = "completed"
                    ord_obj.completed_at = get_utc_now()
                    if ord_obj.session_id:
                        sess_res = await db.execute(select(CustomerSession).filter_by(id=ord_obj.session_id))
                        sess_obj = sess_res.scalar_one_or_none()
                        if sess_obj and sess_obj.active_orders_count > 0:
                            sess_obj.active_orders_count -= 1

                ev = PrintJobEvent(
                    print_job_id=ajob.id,
                    event_type="completed",
                    message=status_info.get("completion_note", "Print job completed successfully.")
                )
                db.add(ev)
                await db.commit()
                logger.info(f"Print job #{ajob.cups_job_id} for order {ord_obj.token_number if ord_obj else ''} marked completed.")

            elif c_status in ("failed", "cancelled"):
                ajob.status = c_status
                order_res = await db.execute(select(Order).filter_by(id=ajob.order_id))
                ord_obj = order_res.scalar_one_or_none()
                if ord_obj:
                    ord_obj.status = c_status
                    ord_obj.failure_reason = status_info.get("completion_note") or f"Job was {c_status} in print spooler"
                    if ord_obj.session_id:
                        sess_res = await db.execute(select(CustomerSession).filter_by(id=ord_obj.session_id))
                        sess_obj = sess_res.scalar_one_or_none()
                        if sess_obj and sess_obj.active_orders_count > 0:
                            sess_obj.active_orders_count -= 1

                ev = PrintJobEvent(
                    print_job_id=ajob.id,
                    event_type=c_status,
                    message=status_info.get("completion_note") or f"Job marked {c_status} by print spooler"
                )
                db.add(ev)
                await db.commit()

# Global worker instance
print_worker = PrintQueueWorker()
