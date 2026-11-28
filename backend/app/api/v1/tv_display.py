from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.core.database import get_db
from app.models.models import Shop, Order, ShopSettings
from app.schemas.schemas import LiveQueueResponse

router = APIRouter(prefix="/tv", tags=["TV Display"])

@router.get("/queue", response_model=LiveQueueResponse)
async def get_live_tv_queue(
    shop_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Public shop monitor / TV screen display data:
    Strict privacy: NEVER exposes customer names, filenames, phone numbers or uploaded files!
    Only displays anonymous token numbers (e.g. X001).
    """
    target_shop_id = shop_id or settings.DEFAULT_SHOP_ID

    shop_res = await db.execute(select(Shop).filter_by(id=target_shop_id))
    shop = shop_res.scalar_one_or_none()
    if not shop:
        raise HTTPException(status_code=404, detail="Shop not found")

    settings_res = await db.execute(select(ShopSettings).filter_by(shop_id=target_shop_id))
    shop_settings = settings_res.scalar_one_or_none()
    announcement = shop_settings.announcement_text if shop_settings else None

    # Fetch active orders
    stmt = (
        select(Order.token_number, Order.status)
        .filter(
            Order.shop_id == target_shop_id,
            Order.status.in_(["queued", "awaiting_approval", "printing", "ready_for_collection"])
        )
        .order_by(Order.created_at.asc())
    )
    res = await db.execute(stmt)
    rows = res.all()

    waiting = []
    printing = []
    ready = []

    for token_num, status in rows:
        if status in ("queued", "awaiting_approval"):
            waiting.append(token_num)
        elif status == "printing":
            printing.append(token_num)
        elif status == "ready_for_collection":
            ready.append(token_num)

    current_time_str = datetime.now(timezone.utc).strftime("%I:%M %p UTC")

    return LiveQueueResponse(
        shop_name=shop.name,
        is_open=shop.is_open,
        current_time=current_time_str,
        announcement=announcement,
        waiting_tokens=waiting,
        printing_tokens=printing,
        ready_tokens=ready
    )
