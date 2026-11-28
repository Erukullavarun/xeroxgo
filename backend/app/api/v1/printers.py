import os
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Header, Response, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.core.config import settings
from app.core.database import get_db
from app.core.security import calculate_sha256
from app.models.models import PrinterAgent, Printer, PrintJob, Order, PrintSettings, PrintJobEvent
from app.schemas.schemas import (
    PrinterRegisterRequest, PrinterHeartbeatRequest,
    PrintJobClaimResponse, PrintJobStatusUpdate
)
from app.api.websocket import ws_manager

router = APIRouter(prefix="/agent", tags=["Print Agent"])

# Helper to authenticate Windows Print Agent by API key
async def authenticate_agent(
    api_key: str,
    db: AsyncSession
) -> PrinterAgent:
    key_hash = hashlib.sha256(api_key.encode()).hexdigest()
    stmt = select(PrinterAgent).filter_by(api_key_hash=key_hash, is_active=True)
    res = await db.execute(stmt)
    agent = res.scalar_one_or_none()
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Print Agent credentials"
        )
    return agent

@router.post("/register")
async def register_print_agent(
    req: PrinterRegisterRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Registers the shop Windows computer and syncs detected physical printers.
    """
    key_hash = hashlib.sha256(req.api_key.encode()).hexdigest()
    
    # Check if agent exists
    stmt = select(PrinterAgent).filter_by(api_key_hash=key_hash)
    res = await db.execute(stmt)
    agent = res.scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if not agent:
        agent = PrinterAgent(
            shop_id=req.shop_id,
            agent_name=req.agent_name,
            machine_name=req.machine_name,
            api_key_hash=key_hash,
            version=req.version,
            last_heartbeat_at=now,
            is_active=True
        )
        db.add(agent)
    else:
        agent.agent_name = req.agent_name
        agent.machine_name = req.machine_name
        agent.last_heartbeat_at = now
        agent.version = req.version

    await db.flush()

    # Sync installed physical printers reported by Windows spooler
    for p_info in req.installed_printers:
        p_name = p_info.get("name")
        if not p_name:
            continue
        p_stmt = select(Printer).filter_by(shop_id=req.shop_id, name=p_name)
        p_res = await db.execute(p_stmt)
        printer = p_res.scalar_one_or_none()

        if not printer:
            printer = Printer(
                shop_id=req.shop_id,
                name=p_name,
                driver_name=p_info.get("driver_name"),
                port_name=p_info.get("port_name"),
                connection_type=p_info.get("connection_type", "usb"),
                is_color=p_info.get("is_color", False),
                is_duplex=p_info.get("is_duplex", False),
                is_online=True,
                status_message="Online via Print Agent",
                last_seen_at=now
            )
            db.add(printer)
        else:
            printer.is_online = True
            printer.driver_name = p_info.get("driver_name")
            printer.last_seen_at = now
            printer.status_message = "Online via Print Agent"

    await db.commit()
    return {"success": True, "agent_id": agent.id, "message": "Agent registered and printers synced."}

@router.post("/heartbeat")
async def agent_heartbeat(
    req: PrinterHeartbeatRequest,
    db: AsyncSession = Depends(get_db)
):
    """Outbound heartbeat sent by Windows Print Agent."""
    agent = await authenticate_agent(req.api_key, db)
    agent.last_heartbeat_at = datetime.now(timezone.utc)

    # Update printer statuses if sent
    if req.installed_printers:
        for p_info in req.installed_printers:
            p_name = p_info.get("name")
            if p_name:
                await db.execute(
                    update(Printer)
                    .where(Printer.shop_id == agent.shop_id, Printer.name == p_name)
                    .values(
                        is_online=p_info.get("is_online", True),
                        status_message=p_info.get("status_message", "Ready"),
                        last_seen_at=datetime.now(timezone.utc)
                    )
                )

    await db.commit()
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}

@router.post("/claim-job", response_model=PrintJobClaimResponse)
async def claim_next_print_job(
    api_key: str = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """
    Atomically claims the next pending print job for this shop:
    Uses SELECT FOR UPDATE SKIP LOCKED to prevent duplicate execution.
    """
    agent = await authenticate_agent(api_key, db)

    # Find pending job
    stmt = (
        select(PrintJob, Order, PrintSettings, Printer)
        .join(Order, Order.id == PrintJob.order_id)
        .outerjoin(PrintSettings, PrintSettings.order_id == Order.id)
        .outerjoin(Printer, Printer.id == PrintJob.printer_id)
        .filter(
            Order.shop_id == agent.shop_id,
            PrintJob.status == "pending"
        )
        .order_by(PrintJob.created_at.asc())
        .with_for_update(skip_locked=True)
    )

    res = await db.execute(stmt)
    row = res.first()

    if not row:
        return PrintJobClaimResponse(has_job=False)

    job, order, p_settings, printer = row

    # Mark claimed
    now = datetime.now(timezone.utc)
    job.status = "claimed"
    job.agent_id = agent.id
    job.claimed_at = now
    order.status = "printing"

    # Event
    event = PrintJobEvent(
        print_job_id=job.id,
        event_type="JOB_CLAIMED",
        message=f"Claimed by agent {agent.agent_name} on {agent.machine_name}"
    )
    db.add(event)
    await db.commit()

    # WebSocket update
    await ws_manager.broadcast_order_update(order.id, "printing", order.token_number)

    printer_name = printer.name if printer else "Default Windows Printer"

    return PrintJobClaimResponse(
        has_job=True,
        job_id=job.id,
        order_id=order.id,
        token_number=order.token_number,
        printer_name=printer_name,
        download_url=f"/api/v1/agent/download-job/{job.id}?api_key={api_key}",
        file_sha256=job.file_sha256,
        total_pages=job.total_pages,
        copies=job.copies,
        duplex_mode=p_settings.duplex_mode if p_settings else "single",
        paper_size=p_settings.paper_size if p_settings else "A4",
        is_color=p_settings.is_color if p_settings else False,
        orientation=p_settings.orientation if p_settings else "portrait"
    )

@router.get("/download-job/{job_id}")
async def download_job_file(
    job_id: str,
    api_key: str = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """
    Downloads the print-ready PDF for the Windows Print Spooler.
    Includes X-File-SHA256 response header for cryptographic verification.
    """
    agent = await authenticate_agent(api_key, db)
    
    stmt = select(PrintJob).filter_by(id=job_id)
    res = await db.execute(stmt)
    job = res.scalar_one_or_none()
    if not job or not os.path.exists(job.print_file_path):
        raise HTTPException(status_code=404, detail="Print file not found")

    return FileResponse(
        job.print_file_path,
        media_type="application/pdf",
        headers={
            "X-File-SHA256": job.file_sha256,
            "Cache-Control": "no-store, must-revalidate"
        }
    )

@router.post("/update-status")
async def update_job_status(
    req: PrintJobStatusUpdate,
    db: AsyncSession = Depends(get_db)
):
    """
    Reports spooler submission, completion, or failure from Windows Print Agent.
    """
    agent = await authenticate_agent(req.api_key, db)

    stmt = select(PrintJob).filter_by(id=req.job_id)
    res = await db.execute(stmt)
    job = res.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Print job not found")

    now = datetime.now(timezone.utc)
    job.status = req.status
    if req.spooler_job_id:
        job.spooler_job_id = req.spooler_job_id
        job.spooled_at = now

    if req.error_message:
        job.error_message = req.error_message

    # Fetch order
    o_res = await db.execute(select(Order).filter_by(id=job.order_id))
    order = o_res.scalar_one_or_none()

    if req.status == "printed":
        job.completed_at = now
        if order:
            order.status = "ready_for_collection"
            order.ready_at = now
    elif req.status == "failed":
        if order:
            order.status = "failed"
            order.failure_reason = req.error_message or "Printer error during physical output."

    # Record Event
    event = PrintJobEvent(
        print_job_id=job.id,
        event_type=f"JOB_{req.status.upper()}",
        message=req.error_message or f"Status transitioned to {req.status}"
    )
    db.add(event)
    await db.commit()

    if order:
        await ws_manager.broadcast_order_update(order.id, order.status, order.token_number)

    return {"success": True, "message": f"Job status updated to {req.status}"}
