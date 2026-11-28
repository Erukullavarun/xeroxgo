import os
from datetime import datetime, date, timedelta, timezone
from pathlib import Path
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, Header, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, update, and_

from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    verify_password, get_password_hash, create_access_token,
    decode_access_token, calculate_sha256
)
from app.models.models import (
    Profile, Shop, Order, OrderFile, PrintSettings, Printer,
    PrinterAgent, PrintJob, PricingRule, ShopSettings, AuditLog
)
from app.schemas.schemas import (
    LoginRequest, TokenResponse, ProfileResponse, AdminStatsResponse,
    AdminOrderSummary, AdminOrderActionRequest, PricingRuleSchema, ShopSettingsSchema
)
from app.services.cleanup_service import CleanupService
from app.api.websocket import ws_manager

router = APIRouter(prefix="/admin", tags=["Admin"])

# Authentication Dependency
async def get_current_admin(
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db)
) -> Profile:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization token required"
        )
    token = authorization.split(" ")[1]
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token"
        )
    
    user_id = payload["sub"]
    res = await db.execute(select(Profile).filter_by(id=user_id, is_active=True))
    profile = res.scalar_one_or_none()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or account deactivated"
        )
    return profile

@router.post("/auth/login", response_model=TokenResponse)
async def admin_login(
    req: LoginRequest,
    db: AsyncSession = Depends(get_db)
):
    """Authenticates staff and returns a JWT access token."""
    res = await db.execute(select(Profile).filter_by(email=req.email.lower().strip()))
    profile = res.scalar_one_or_none()
    
    if not profile or not verify_password(req.password, profile.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
        
    if not profile.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive. Contact store owner."
        )

    profile.last_login_at = datetime.now(timezone.utc)
    await db.commit()

    token = create_access_token(data={
        "sub": profile.id,
        "shop_id": profile.shop_id,
        "role": profile.role,
        "email": profile.email
    })

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        user={
            "id": profile.id,
            "email": profile.email,
            "full_name": profile.full_name,
            "role": profile.role,
            "shop_id": profile.shop_id
        }
    )

@router.get("/dashboard/stats", response_model=AdminStatsResponse)
async def get_dashboard_stats(
    admin: Profile = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Computes real operational statistics from the database.
    No mock data or fake statistics. Empty state when zero orders.
    """
    today_start = datetime.combine(date.today(), datetime.min.time(), tzinfo=timezone.utc)

    # 1. Today's orders
    t_orders = await db.execute(
        select(func.count(Order.id)).filter(
            Order.shop_id == admin.shop_id,
            Order.created_at >= today_start
        )
    )
    today_count = t_orders.scalar() or 0

    # 2. Status counts
    pending_res = await db.execute(
        select(func.count(Order.id)).filter(
            Order.shop_id == admin.shop_id,
            Order.status.in_(["awaiting_approval", "queued"])
        )
    )
    pending_count = pending_res.scalar() or 0

    printing_res = await db.execute(
        select(func.count(Order.id)).filter(
            Order.shop_id == admin.shop_id,
            Order.status == "printing"
        )
    )
    printing_count = printing_res.scalar() or 0

    ready_res = await db.execute(
        select(func.count(Order.id)).filter(
            Order.shop_id == admin.shop_id,
            Order.status == "ready_for_collection"
        )
    )
    ready_count = ready_res.scalar() or 0

    completed_res = await db.execute(
        select(func.count(Order.id)).filter(
            Order.shop_id == admin.shop_id,
            Order.status == "collected"
        )
    )
    completed_count = completed_res.scalar() or 0

    # 3. Printed impressions & breakdown
    pages_res = await db.execute(
        select(func.coalesce(func.sum(Order.total_impressions), 0)).filter(
            Order.shop_id == admin.shop_id,
            Order.status.in_(["ready_for_collection", "collected"])
        )
    )
    total_pages = pages_res.scalar() or 0

    # Color vs B&W
    color_res = await db.execute(
        select(func.coalesce(func.sum(Order.total_impressions), 0))
        .join(PrintSettings, PrintSettings.order_id == Order.id)
        .filter(
            Order.shop_id == admin.shop_id,
            Order.status.in_(["ready_for_collection", "collected"]),
            PrintSettings.is_color == True
        )
    )
    color_count = color_res.scalar() or 0
    bw_count = max(0, total_pages - color_count)

    # 4. Printers & Print Agent
    printers_res = await db.execute(
        select(func.count(Printer.id)).filter_by(shop_id=admin.shop_id, is_online=True)
    )
    printers_count = printers_res.scalar() or 0

    agent_res = await db.execute(
        select(PrinterAgent).filter_by(shop_id=admin.shop_id, is_active=True)
    )
    agent = agent_res.scalars().first()
    agent_online = False
    agent_last_seen = None
    if agent:
        agent_last_seen = agent.last_heartbeat_at
        # Online if seen in last 2 minutes
        if agent_last_seen and (datetime.now(timezone.utc) - agent_last_seen) < timedelta(minutes=2):
            agent_online = True

    return AdminStatsResponse(
        today_orders=today_count,
        pending_orders=pending_count,
        printing_orders=printing_count,
        ready_orders=ready_count,
        completed_orders=completed_count,
        total_printed_pages=total_pages,
        color_printed_count=color_count,
        bw_printed_count=bw_count,
        connected_printers_count=printers_count,
        agent_online=agent_online,
        agent_last_seen=agent_last_seen
    )

@router.get("/orders", response_model=List[AdminOrderSummary])
async def list_orders(
    status_filter: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    admin: Profile = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Lists orders with search by token and filtering by status."""
    query = (
        select(Order, PrintSettings)
        .outerjoin(PrintSettings, PrintSettings.order_id == Order.id)
        .filter(Order.shop_id == admin.shop_id)
        .order_by(Order.created_at.desc())
    )

    if status_filter:
        query = query.filter(Order.status == status_filter)

    if search:
        search_clean = search.strip().upper()
        query = query.filter(Order.token_number.like(f"%{search_clean}%"))

    query = query.limit(limit).offset(offset)
    res = await db.execute(query)
    rows = res.all()

    output = []
    for order, p_set in rows:
        # Count files
        f_count_res = await db.execute(select(func.count(OrderFile.id)).filter_by(order_id=order.id))
        f_count = f_count_res.scalar() or 0

        output.append(AdminOrderSummary(
            id=order.id,
            token_number=order.token_number,
            status=order.status,
            print_mode=order.print_mode,
            total_pages=order.total_pages,
            copies=p_set.copies if p_set else 1,
            is_color=p_set.is_color if p_set else False,
            paper_size=p_set.paper_size if p_set else "A4",
            duplex_mode=p_set.duplex_mode if p_set else "single",
            total_amount=float(order.total_amount),
            files_count=f_count,
            created_at=order.created_at,
            ready_at=order.ready_at,
            files_deleted=order.files_deleted,
            customer_notes=order.customer_notes
        ))
    return output

@router.get("/orders/{order_id}")
async def get_order_details(
    order_id: str,
    admin: Profile = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Fetches full order details including files, previews, and settings."""
    stmt = select(Order).filter_by(id=order_id, shop_id=admin.shop_id)
    res = await db.execute(stmt)
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # Files
    f_res = await db.execute(select(OrderFile).filter_by(order_id=order.id).order_by(OrderFile.sort_order))
    files = f_res.scalars().all()

    # Settings
    s_res = await db.execute(select(PrintSettings).filter_by(order_id=order.id))
    p_settings = s_res.scalar_one_or_none()

    # Print Job
    job_res = await db.execute(select(PrintJob).filter_by(order_id=order.id))
    job = job_res.scalars().first()

    return {
        "order": {
            "id": order.id,
            "token_number": order.token_number,
            "status": order.status,
            "print_mode": order.print_mode,
            "total_pages": order.total_pages,
            "total_impressions": order.total_impressions,
            "estimated_sheets": order.estimated_sheets,
            "total_amount": float(order.total_amount),
            "customer_notes": order.customer_notes,
            "files_deleted": order.files_deleted,
            "created_at": order.created_at,
            "ready_at": order.ready_at,
            "collected_at": order.collected_at
        },
        "settings": {
            "is_color": p_settings.is_color if p_settings else False,
            "paper_size": p_settings.paper_size if p_settings else "A4",
            "orientation": p_settings.orientation if p_settings else "portrait",
            "duplex_mode": p_settings.duplex_mode if p_settings else "single",
            "copies": p_settings.copies if p_settings else 1,
            "page_range": p_settings.page_range if p_settings else "all",
            "scaling": p_settings.scaling if p_settings else "fit",
            "quality": p_settings.quality if p_settings else "normal"
        },
        "files": [
            {
                "id": f.id,
                "original_filename": f.original_filename,
                "file_type": f.file_type,
                "file_size_bytes": f.file_size_bytes,
                "page_count": f.page_count,
                "preview_pdf_url": f"/api/v1/customer/preview-pdf/{Path(f.converted_storage_path or f.storage_path).name}" if not order.files_deleted else None,
                "sha256": f.sha256_hash
            }
            for f in files
        ],
        "job": {
            "id": job.id,
            "status": job.status,
            "printer_id": job.printer_id,
            "spooler_job_id": job.spooler_job_id,
            "error_message": job.error_message
        } if job else None
    }

@router.post("/orders/{order_id}/action")
async def perform_order_action(
    order_id: str,
    action_in: AdminOrderActionRequest,
    admin: Profile = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Handles administrator state transitions:
    approve, reject, assign_printer, print, reprint, mark_ready, mark_collected, delete_files.
    Logs sensitive actions to audit trail.
    """
    stmt = select(Order).filter_by(id=order_id, shop_id=admin.shop_id)
    res = await db.execute(stmt)
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    action = action_in.action
    now = datetime.now(timezone.utc)

    if action == "approve":
        order.status = "queued"
        order.approved_by = admin.id
        order.approved_at = now
        
        # Check or create PrintJob
        job_res = await db.execute(select(PrintJob).filter_by(order_id=order.id))
        job = job_res.scalars().first()
        if not job:
            master_pdf = str(settings.STORAGE_DIR / f"print_job_{order.id}.pdf")
            if not os.path.exists(master_pdf):
                # Fallback to first file
                f_res = await db.execute(select(OrderFile).filter_by(order_id=order.id))
                f_one = f_res.scalars().first()
                if f_one:
                    master_pdf = f_one.converted_storage_path or f_one.storage_path
            sha = calculate_sha256(master_pdf) if os.path.exists(master_pdf) else "0" * 64
            
            p_res = await db.execute(select(PrintSettings).filter_by(order_id=order.id))
            p_set = p_res.scalar_one_or_none()
            copies = p_set.copies if p_set else 1

            job = PrintJob(
                order_id=order.id,
                printer_id=action_in.printer_id,
                status="pending",
                print_file_path=master_pdf,
                file_sha256=sha,
                total_pages=order.total_pages,
                copies=copies
            )
            db.add(job)
        else:
            job.status = "pending"
            if action_in.printer_id:
                job.printer_id = action_in.printer_id

    elif action == "reject":
        order.status = "failed"
        order.rejection_reason = action_in.rejection_reason or "Order declined by store operator."

    elif action == "assign_printer":
        job_res = await db.execute(select(PrintJob).filter_by(order_id=order.id))
        job = job_res.scalars().first()
        if job:
            job.printer_id = action_in.printer_id

    elif action == "mark_ready":
        order.status = "ready_for_collection"
        order.ready_at = now

    elif action == "mark_collected":
        order.status = "collected"
        order.collected_at = now

    elif action == "reprint":
        # Create a new print job attempt
        job_res = await db.execute(select(PrintJob).filter_by(order_id=order.id))
        job = job_res.scalars().first()
        if job:
            job.status = "pending"
            job.error_message = None
            job.spooler_job_id = None
        order.status = "queued"

    elif action == "delete_files":
        # Permanent document deletion
        f_res = await db.execute(select(OrderFile).filter_by(order_id=order.id))
        files = f_res.scalars().all()
        for f in files:
            CleanupService.securely_delete_file(f.storage_path)
            CleanupService.securely_delete_file(f.converted_storage_path)
        order.files_deleted = True
        order.files_deleted_at = now

    # Record Audit Log
    audit = AuditLog(
        shop_id=admin.shop_id,
        actor_id=admin.id,
        actor_type="staff",
        action=f"ORDER_{action.upper()}",
        entity_type="order",
        entity_id=order.id,
        details={"token_number": order.token_number, "action": action}
    )
    db.add(audit)
    await db.commit()

    # Notify WebSocket channels
    await ws_manager.broadcast_order_update(order.id, order.status, order.token_number)

    return {"success": True, "status": order.status, "message": f"Order marked as {order.status}"}

@router.get("/pricing", response_model=List[PricingRuleSchema])
async def get_pricing_rules(
    admin: Profile = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Lists shop pricing rules."""
    stmt = select(PricingRule).filter_by(shop_id=admin.shop_id).order_by(PricingRule.paper_size)
    res = await db.execute(stmt)
    rules = res.scalars().all()
    return [
        PricingRuleSchema(
            id=r.id,
            paper_size=r.paper_size,
            is_color=r.is_color,
            is_duplex=r.is_duplex,
            price_per_page=float(r.price_per_page),
            is_active=r.is_active
        )
        for r in rules
    ]

@router.put("/pricing")
async def update_pricing_rule(
    rule_in: PricingRuleSchema,
    admin: Profile = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Updates or creates a pricing rule."""
    if admin.role not in ("owner", "manager"):
        raise HTTPException(status_code=403, detail="Permission denied")

    stmt = select(PricingRule).filter_by(
        shop_id=admin.shop_id,
        paper_size=rule_in.paper_size,
        is_color=rule_in.is_color,
        is_duplex=rule_in.is_duplex
    )
    res = await db.execute(stmt)
    existing = res.scalar_one_or_none()

    if existing:
        existing.price_per_page = rule_in.price_per_page
        existing.is_active = rule_in.is_active
    else:
        new_rule = PricingRule(
            shop_id=admin.shop_id,
            paper_size=rule_in.paper_size,
            is_color=rule_in.is_color,
            is_duplex=rule_in.is_duplex,
            price_per_page=rule_in.price_per_page,
            is_active=rule_in.is_active
        )
        db.add(new_rule)

    await db.commit()
    return {"success": True, "message": "Pricing rule updated successfully."}

@router.get("/settings", response_model=ShopSettingsSchema)
async def get_shop_settings(
    admin: Profile = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Reads shop operational configuration."""
    shop_res = await db.execute(select(Shop).filter_by(id=admin.shop_id))
    shop = shop_res.scalar_one_or_none()

    s_res = await db.execute(select(ShopSettings).filter_by(shop_id=admin.shop_id))
    s = s_res.scalar_one_or_none()

    return ShopSettingsSchema(
        file_retention_hours=s.file_retention_hours if s else 24,
        abandoned_upload_hours=s.abandoned_upload_hours if s else 1,
        allow_collage_printing=s.allow_collage_printing if s else True,
        default_paper_size=s.default_paper_size if s else "A4",
        sound_notification_enabled=s.sound_notification_enabled if s else True,
        announcement_text=s.announcement_text if s else None,
        auto_print_enabled=shop.auto_print_enabled if shop else False
    )

@router.put("/settings")
async def update_shop_settings(
    settings_in: ShopSettingsSchema,
    admin: Profile = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Updates shop configuration including auto-print toggle."""
    if admin.role != "owner":
        raise HTTPException(status_code=403, detail="Owner privileges required")

    # Update shop auto_print_enabled
    await db.execute(
        update(Shop)
        .where(Shop.id == admin.shop_id)
        .values(auto_print_enabled=settings_in.auto_print_enabled)
    )

    # Update settings
    s_res = await db.execute(select(ShopSettings).filter_by(shop_id=admin.shop_id))
    s = s_res.scalar_one_or_none()
    if s:
        s.file_retention_hours = settings_in.file_retention_hours
        s.abandoned_upload_hours = settings_in.abandoned_upload_hours
        s.allow_collage_printing = settings_in.allow_collage_printing
        s.default_paper_size = settings_in.default_paper_size
        s.sound_notification_enabled = settings_in.sound_notification_enabled
        s.announcement_text = settings_in.announcement_text

    await db.commit()
    return {"success": True, "message": "Shop settings updated."}

@router.get("/printers")
async def list_shop_printers(
    admin: Profile = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Lists registered printers."""
    stmt = select(Printer).filter_by(shop_id=admin.shop_id).order_by(Printer.name)
    res = await db.execute(stmt)
    printers = res.scalars().all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "driver_name": p.driver_name,
            "connection_type": p.connection_type,
            "is_color": p.is_color,
            "is_duplex": p.is_duplex,
            "is_default": p.is_default,
            "is_online": p.is_online,
            "status_message": p.status_message,
            "last_seen_at": p.last_seen_at
        }
        for p in printers
    ]

@router.get("/audit-logs")
async def get_audit_logs(
    limit: int = 50,
    admin: Profile = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Lists security and administrative audit logs."""
    stmt = select(AuditLog).filter_by(shop_id=admin.shop_id).order_by(AuditLog.created_at.desc()).limit(limit)
    res = await db.execute(stmt)
    logs = res.scalars().all()
    return [
        {
            "id": l.id,
            "action": l.action,
            "actor_type": l.actor_type,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details,
            "created_at": l.created_at
        }
        for l in logs
    ]
