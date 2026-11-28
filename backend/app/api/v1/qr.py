import io
import os
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import qrcode
from qrcode.image.pil import PilImage
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor

from app.core.config import settings
from app.core.database import get_db
from app.models.models import Shop

router = APIRouter(prefix="/qr", tags=["QR Code"])

@router.get("/code")
async def generate_qr_code_image(
    shop_id: Optional[str] = None,
    base_url: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """Generates high-resolution PNG QR code pointing directly to customer upload."""
    target_shop_id = shop_id or settings.DEFAULT_SHOP_ID
    res = await db.execute(select(Shop).filter_by(id=target_shop_id))
    shop = res.scalar_one_or_none()
    if not shop:
        raise HTTPException(status_code=404, detail="Shop not found")

    target_host = base_url or "http://localhost:5173"
    upload_url = f"{target_host.rstrip('/')}/?shop={shop.id}"

    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=12,
        border=3,
    )
    qr.add_data(upload_url)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#1D4ED8", back_color="#FFFFFF")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    return StreamingResponse(buf, media_type="image/png")

@router.get("/poster")
async def generate_qr_poster_pdf(
    shop_id: Optional[str] = None,
    base_url: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Generates a professional, printable A4 Shop Poster PDF:
    SCAN. UPLOAD. PRINT. COLLECT.
    """
    target_shop_id = shop_id or settings.DEFAULT_SHOP_ID
    res = await db.execute(select(Shop).filter_by(id=target_shop_id))
    shop = res.scalar_one_or_none()
    if not shop:
        raise HTTPException(status_code=404, detail="Shop not found")

    target_host = base_url or "http://localhost:5173"
    upload_url = f"{target_host.rstrip('/')}/?shop={shop.id}"

    # Generate QR Image
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=15,
        border=2,
    )
    qr.add_data(upload_url)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="#1D4ED8", back_color="#FFFFFF")

    temp_qr_path = str(settings.TEMP_DIR / f"temp_qr_{shop.id}.png")
    qr_img.save(temp_qr_path)

    # Build A4 Poster PDF
    pdf_buf = io.BytesIO()
    c = canvas.Canvas(pdf_buf, pagesize=A4)
    width, height = A4 # 595.27 x 841.89 points

    # Background header banner
    c.setFillColor(HexColor("#1D4ED8"))
    c.rect(0, height - 140, width, 140, fill=True, stroke=False)

    # Title
    c.setFillColor(HexColor("#FFFFFF"))
    c.setFont("Helvetica-Bold", 32)
    c.drawCentredString(width / 2.0, height - 60, "XeroxGo")
    
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(width / 2.0, height - 90, "SCAN. UPLOAD. PRINT. COLLECT.")

    c.setFont("Helvetica", 11)
    c.drawCentredString(width / 2.0, height - 115, "Skip the queue. Print directly from your mobile.")

    # Shop Name
    c.setFillColor(HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(width / 2.0, height - 190, shop.name)

    c.setFont("Helvetica", 12)
    c.setFillColor(HexColor("#64748B"))
    if shop.address:
        c.drawCentredString(width / 2.0, height - 215, shop.address[:70])

    # Draw QR Code image in center
    qr_size = 280
    qr_x = (width - qr_size) / 2.0
    qr_y = height - 540
    c.drawImage(temp_qr_path, qr_x, qr_y, width=qr_size, height=qr_size)

    # Instructions box below QR
    c.setFillColor(HexColor("#F8FAFC"))
    c.setStrokeColor(HexColor("#E2E8F0"))
    c.roundRect(50, 100, width - 100, 160, 8, fill=True, stroke=True)

    c.setFillColor(HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 14)
    c.drawString(70, 230, "How it works:")

    steps = [
        "1. Open your camera and scan this QR code.",
        "2. Upload documents, photos or create a 6-image collage.",
        "3. Select printing preferences and receive your digital token.",
        "4. Collect your printouts at the counter and pay in person."
    ]

    c.setFont("Helvetica", 11)
    c.setFillColor(HexColor("#334155"))
    y_step = 205
    for s in steps:
        c.drawString(70, y_step, s)
        y_step -= 24

    # Footer
    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(HexColor("#15803D"))
    c.drawCentredString(width / 2.0, 50, "No customer app installation required. Pay at counter.")

    c.save()
    pdf_buf.seek(0)

    # Clean up temp QR image
    try:
        os.remove(temp_qr_path)
    except Exception:
        pass

    return StreamingResponse(
        pdf_buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=XeroxGo_Shop_Poster_{shop.slug}.pdf"}
    )
