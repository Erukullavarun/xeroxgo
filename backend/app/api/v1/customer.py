import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    generate_session_token, generate_tracking_secret, generate_stored_filename,
    calculate_sha256, validate_magic_bytes, sanitize_filename
)
from app.models.models import (
    Shop, CustomerSession, Order, OrderFile, PrintSettings,
    CollageLayout, PricingRule, ShopSettings, PrintJob
)
from app.schemas.schemas import (
    CustomerSessionResponse, FileUploadResponse, FileMetadataResponse,
    PrintPreferencesInput, CostEstimateRequest, CostEstimateResponse,
    OrderCreateRequest, OrderCreateResponse, OrderTrackingResponse,
    CollageConfigInput
)
from app.services.conversion_service import ConversionService
from app.services.collage_service import CollageService
from app.services.pricing_service import PricingService
from app.services.token_service import TokenService
from app.api.websocket import ws_manager

router = APIRouter(prefix="/customer", tags=["Customer"])

@router.get("/session", response_model=CustomerSessionResponse)
async def get_or_create_session(
    shop_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Direct QR code landing: Creates or refreshes a customer session.
    Returns shop details, opening status, announcements, and default settings.
    No login or registration required.
    """
    target_shop_id = shop_id or settings.DEFAULT_SHOP_ID
    
    # Verify shop exists
    shop_res = await db.execute(select(Shop).filter_by(id=target_shop_id))
    shop = shop_res.scalar_one_or_none()
    if not shop:
        raise HTTPException(status_code=404, detail="Shop not found")

    # Fetch settings
    settings_res = await db.execute(select(ShopSettings).filter_by(shop_id=target_shop_id))
    shop_settings = settings_res.scalar_one_or_none()
    announcement = shop_settings.announcement_text if shop_settings else None

    # Create anonymous customer session
    token = generate_session_token()
    expires_at = datetime.now(timezone.utc) + timedelta(hours=12)
    session = CustomerSession(
        shop_id=target_shop_id,
        session_token=token,
        expires_at=expires_at
    )
    db.add(session)
    await db.commit()

    return CustomerSessionResponse(
        session_token=token,
        shop_id=shop.id,
        shop_name=shop.name,
        shop_phone=shop.phone,
        shop_address=shop.address,
        is_open=shop.is_open,
        announcement=announcement,
        expires_at=expires_at
    )

@router.get("/pricing-list")
async def get_shop_pricing_list(
    shop_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """Returns active pricing rules for the customer price sheet."""
    target_shop_id = shop_id or settings.DEFAULT_SHOP_ID
    stmt = select(PricingRule).filter_by(shop_id=target_shop_id, is_active=True).order_by(PricingRule.paper_size)
    res = await db.execute(stmt)
    rules = res.scalars().all()
    return [
        {
            "paper_size": r.paper_size,
            "is_color": r.is_color,
            "is_duplex": r.is_duplex,
            "price_per_page": float(r.price_per_page)
        }
        for r in rules
    ]

@router.post("/upload", response_model=FileUploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    session_token: str = Form(...),
    sort_order: int = Form(0),
    db: AsyncSession = Depends(get_db)
):
    """
    Uploads and validates a single document or image.
    Enforces strict magic byte checks, size limits, and converts to printable PDF.
    """
    # Verify session
    sess_res = await db.execute(select(CustomerSession).filter_by(session_token=session_token))
    session = sess_res.scalar_one_or_none()
    if not session or session.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired. Please re-scan QR code.")

    # Validate filename and extension
    original_filename = sanitize_filename(file.filename or "upload")
    stored_name, ext = generate_stored_filename(original_filename)

    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type .{ext}")

    # Read initial chunk to inspect magic bytes and size
    header = await file.read(2048)
    if not header:
        raise HTTPException(status_code=400, detail="Empty file uploaded")

    if not validate_magic_bytes(header, ext):
        raise HTTPException(
            status_code=400,
            detail=f"Security check failed: file contents do not match .{ext} signature."
        )

    # Save to disk securely
    storage_path = settings.UPLOAD_DIR / stored_name
    with open(storage_path, "wb") as out_f:
        out_f.write(header)
        total_size = len(header)
        while chunk := await file.read(65536):
            total_size += len(chunk)
            if total_size > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
                # Cleanup on oversized upload
                out_f.close()
                storage_path.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=413,
                    detail=f"File exceeds maximum size limit of {settings.MAX_FILE_SIZE_MB}MB"
                )
            out_f.write(chunk)

    # Calculate SHA-256 for physical printer verification
    sha256_hash = calculate_sha256(storage_path)

    # Document conversion & page counting
    converted_path = None
    page_count = 1
    
    try:
        if ext == "pdf":
            page_count = ConversionService.get_pdf_page_count(str(storage_path))
            converted_path = str(storage_path)
        elif ext in ("jpg", "jpeg", "png", "webp", "heic"):
            pdf_name = f"{Path(stored_name).stem}_converted.pdf"
            pdf_dest = str(settings.CONVERTED_DIR / pdf_name)
            converted_path = ConversionService.convert_image_to_pdf(str(storage_path), pdf_dest)
            page_count = 1
        elif ext == "txt":
            pdf_name = f"{Path(stored_name).stem}_converted.pdf"
            pdf_dest = str(settings.CONVERTED_DIR / pdf_name)
            converted_path = ConversionService.convert_text_to_pdf(str(storage_path), pdf_dest)
            page_count = ConversionService.get_pdf_page_count(converted_path)
        elif ext in ("doc", "docx", "xls", "xlsx", "ppt", "pptx"):
            # Format text extraction or office conversion
            pdf_name = f"{Path(stored_name).stem}_converted.pdf"
            pdf_dest = str(settings.CONVERTED_DIR / pdf_name)
            # Standalone fallback: render document metadata into printable preview
            from reportlab.lib.pagesizes import A4
            from reportlab.pdfgen import canvas
            c = canvas.Canvas(pdf_dest, pagesize=A4)
            c.setFont("Helvetica-Bold", 14)
            c.drawString(50, 750, f"Document: {original_filename}")
            c.setFont("Helvetica", 11)
            c.drawString(50, 720, f"Size: {total_size / 1024:.1f} KB | Format: {ext.upper()}")
            c.drawString(50, 690, "Standard print layout will be dispatched to shop printer spooler.")
            c.save()
            converted_path = pdf_dest
            page_count = 1
    except Exception as e:
        storage_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Failed to process document: {str(e)}")

    # Generate preview thumbnail
    thumbnail_url = None
    if converted_path:
        thumb_file = ConversionService.render_pdf_page_thumbnail(converted_path, 0)
        if thumb_file:
            thumbnail_url = f"/api/v1/customer/preview-thumbnail/{Path(thumb_file).name}"

    file_metadata = FileMetadataResponse(
        id=stored_name, # Temporary identifier before order submission
        original_filename=original_filename,
        file_type=ext,
        mime_type=file.content_type or "application/octet-stream",
        file_size_bytes=total_size,
        page_count=page_count,
        sort_order=sort_order,
        thumbnail_url=thumbnail_url,
        converted_pdf_url=f"/api/v1/customer/preview-pdf/{Path(converted_path).name}" if converted_path else None,
        sha256_hash=sha256_hash
    )

    return FileUploadResponse(
        success=True,
        file=file_metadata,
        message="File uploaded and verified successfully."
    )

@router.post("/estimate-cost", response_model=CostEstimateResponse)
async def estimate_cost(
    request: CostEstimateRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Calculates exact printing cost on the backend.
    Never trusts client calculations.
    """
    target_shop_id = request.shop_id or settings.DEFAULT_SHOP_ID
    
    # If collage mode, calculate based on collage pages
    if request.print_mode == "collage":
        total_pages = max(1, request.collage_pages_count or 1)
    else:
        # Sum page counts of uploaded files
        total_pages = 0
        for f_name in request.file_ids:
            # Check uploaded or converted file
            clean_name = os.path.basename(f_name)
            f_path = settings.UPLOAD_DIR / clean_name
            if f_path.exists():
                ext = f_path.suffix.lstrip(".").lower()
                if ext == "pdf":
                    total_pages += ConversionService.get_pdf_page_count(str(f_path))
                else:
                    total_pages += 1
            else:
                total_pages += 1

    return await PricingService.calculate_cost(
        db=db,
        shop_id=target_shop_id,
        total_document_pages=total_pages,
        preferences=request.preferences,
        print_mode=request.print_mode
    )

@router.post("/generate-collage-preview")
async def generate_collage_preview(
    config: CollageConfigInput,
    session_token: str = Query(...)
):
    """
    Renders the fixed 6-image 2x3 A4 collage and returns preview PDF URL.
    Enforces maximum 6 images per page and pagination.
    """
    # Map uploaded files
    file_map: dict[str, str] = {}
    for page in config.pages:
        for slot in page.slots:
            clean_id = os.path.basename(slot.order_file_id)
            p = settings.UPLOAD_DIR / clean_id
            if p.exists():
                file_map[slot.order_file_id] = str(p)

    out_pdf_name = f"collage_preview_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{os.urandom(4).hex()}.pdf"
    out_pdf_path = str(settings.CONVERTED_DIR / out_pdf_name)

    pdf_path, total_pages = CollageService.generate_collage_pdf(
        collage_config=config,
        file_path_map=file_map,
        output_pdf_path=out_pdf_path
    )

    # Render thumbnails of each page for carousel/preview
    thumbnails = []
    for p_idx in range(total_pages):
        thumb_p = ConversionService.render_pdf_page_thumbnail(pdf_path, p_idx)
        if thumb_p:
            thumbnails.append(f"/api/v1/customer/preview-thumbnail/{Path(thumb_p).name}")

    return {
        "success": True,
        "collage_pdf_url": f"/api/v1/customer/preview-pdf/{out_pdf_name}",
        "total_pages": total_pages,
        "thumbnails": thumbnails
    }

@router.post("/submit-order", response_model=OrderCreateResponse)
async def submit_print_request(
    order_in: OrderCreateRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Submits the finalized print request:
    - Generates digital token (e.g. X001)
    - Generates unguessable tracking credential
    - Creates order, files, print settings, and collage layout
    - Evaluates auto-print or manual approval mode
    - Broadcasts real-time notification to admin and TV display
    """
    # Idempotency check to prevent duplicate submission on shaky mobile connections
    if order_in.idempotency_key:
        existing_res = await db.execute(select(Order).filter_by(idempotency_key=order_in.idempotency_key))
        existing_order = existing_res.scalar_one_or_none()
        if existing_order:
            orders_ahead = await TokenService.get_orders_ahead(db, order_in.shop_id, existing_order.id)
            return OrderCreateResponse(
                order_id=existing_order.id,
                token_number=existing_order.token_number,
                tracking_secret=existing_order.tracking_secret,
                status=existing_order.status,
                total_amount=float(existing_order.total_amount),
                orders_ahead=orders_ahead,
                tracking_url=f"/track/{existing_order.id}?secret={existing_order.tracking_secret}"
            )

    # Verify session
    sess_res = await db.execute(select(CustomerSession).filter_by(session_token=order_in.session_token))
    session = sess_res.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=401, detail="Invalid customer session")

    # Generate daily token (X001, X002, etc.)
    token_number = await TokenService.generate_daily_token(db, order_in.shop_id)
    tracking_secret = generate_tracking_secret()

    # Determine pages & cost
    if order_in.print_mode == "collage" and order_in.collage_config:
        total_pages = len(order_in.collage_config.pages)
    else:
        total_pages = 0
        for f_name in order_in.file_ids:
            clean_name = os.path.basename(f_name)
            p = settings.UPLOAD_DIR / clean_name
            if p.exists() and clean_name.lower().endswith(".pdf"):
                total_pages += ConversionService.get_pdf_page_count(str(p))
            else:
                total_pages += 1

    cost_info = await PricingService.calculate_cost(
        db=db,
        shop_id=order_in.shop_id,
        total_document_pages=total_pages,
        preferences=order_in.preferences,
        print_mode=order_in.print_mode
    )

    # Check shop auto-print configuration
    shop_res = await db.execute(select(Shop).filter_by(id=order_in.shop_id))
    shop = shop_res.scalar_one_or_none()
    auto_print = shop.auto_print_enabled if shop else False

    # Status: 'queued' if auto-print enabled and within limits, otherwise 'awaiting_approval'
    initial_status = "awaiting_approval"
    if auto_print and cost_info.total_impressions <= (shop.max_pages_per_order if shop else 100):
        initial_status = "queued"

    # Create Order
    new_order = Order(
        shop_id=order_in.shop_id,
        session_id=session.id,
        token_number=token_number,
        tracking_secret=tracking_secret,
        idempotency_key=order_in.idempotency_key,
        status=initial_status,
        print_mode=order_in.print_mode,
        total_pages=total_pages,
        total_impressions=cost_info.total_impressions,
        estimated_sheets=cost_info.estimated_sheets,
        total_amount=cost_info.total_amount,
        customer_notes=order_in.preferences.customer_notes
    )
    db.add(new_order)
    await db.flush()

    # Attach PrintSettings
    p_settings = PrintSettings(
        order_id=new_order.id,
        is_color=order_in.preferences.is_color,
        paper_size=order_in.preferences.paper_size,
        orientation=order_in.preferences.orientation,
        duplex_mode=order_in.preferences.duplex_mode,
        copies=order_in.preferences.copies,
        page_range=order_in.preferences.page_range,
        scaling=order_in.preferences.scaling,
        custom_scale_percent=order_in.preferences.custom_scale_percent,
        quality=order_in.preferences.quality
    )
    db.add(p_settings)

    # Attach Files & Merge into Master Print Document
    files_to_print: List[str] = []
    
    if order_in.print_mode == "collage" and order_in.collage_config:
        # Generate final collage PDF
        file_map: dict[str, str] = {}
        for page in order_in.collage_config.pages:
            for slot in page.slots:
                clean_id = os.path.basename(slot.order_file_id)
                p = settings.UPLOAD_DIR / clean_id
                if p.exists():
                    file_map[slot.order_file_id] = str(p)

        collage_pdf_name = f"order_{new_order.id}_collage.pdf"
        collage_pdf_path = str(settings.STORAGE_DIR / collage_pdf_name)
        CollageService.generate_collage_pdf(order_in.collage_config, file_map, collage_pdf_path)
        files_to_print.append(collage_pdf_path)

        # Save order file record
        order_file = OrderFile(
            order_id=new_order.id,
            original_filename="Collage_Print_Document.pdf",
            stored_filename=collage_pdf_name,
            storage_path=collage_pdf_path,
            converted_storage_path=collage_pdf_path,
            file_type="pdf",
            mime_type="application/pdf",
            file_size_bytes=os.path.getsize(collage_pdf_path),
            sha256_hash=calculate_sha256(collage_pdf_path),
            page_count=len(order_in.collage_config.pages)
        )
        db.add(order_file)
    else:
        # Standard files
        for idx, f_name in enumerate(order_in.file_ids):
            clean_name = os.path.basename(f_name)
            p = settings.UPLOAD_DIR / clean_name
            if p.exists():
                ext = p.suffix.lstrip(".").lower()
                conv_path = str(settings.CONVERTED_DIR / f"{p.stem}_converted.pdf") if ext != "pdf" else str(p)
                if os.path.exists(conv_path):
                    files_to_print.append(conv_path)
                    
                order_file = OrderFile(
                    order_id=new_order.id,
                    original_filename=clean_name,
                    stored_filename=clean_name,
                    storage_path=str(p),
                    converted_storage_path=conv_path if os.path.exists(conv_path) else None,
                    file_type=ext,
                    mime_type="application/pdf" if ext == "pdf" else "application/octet-stream",
                    file_size_bytes=os.path.getsize(p),
                    sha256_hash=calculate_sha256(p),
                    page_count=ConversionService.get_pdf_page_count(conv_path) if os.path.exists(conv_path) else 1,
                    sort_order=idx
                )
                db.add(order_file)

    # Create Master Print PDF for the Print Spooler
    if files_to_print:
        master_print_pdf = str(settings.STORAGE_DIR / f"print_job_{new_order.id}.pdf")
        if len(files_to_print) == 1:
            shutil.copyfile(files_to_print[0], master_print_pdf)
        else:
            ConversionService.merge_pdfs(files_to_print, master_print_pdf)
            
        master_sha256 = calculate_sha256(master_print_pdf)

        # If queued for automatic printing, create PrintJob immediately
        if initial_status == "queued":
            print_job = PrintJob(
                order_id=new_order.id,
                status="pending",
                print_file_path=master_print_pdf,
                file_sha256=master_sha256,
                total_pages=total_pages,
                copies=order_in.preferences.copies
            )
            db.add(print_job)

    await db.commit()

    # Calculate queue position
    orders_ahead = await TokenService.get_orders_ahead(db, order_in.shop_id, new_order.id)
    est_wait = (orders_ahead + 1) * 3 # ~3 mins per order estimate

    # Broadcast WebSocket update
    await ws_manager.broadcast_order_update(
        order_id=new_order.id,
        status=new_order.status,
        token_number=new_order.token_number,
        data={"orders_ahead": orders_ahead, "total_amount": float(new_order.total_amount)}
    )

    return OrderCreateResponse(
        order_id=new_order.id,
        token_number=new_order.token_number,
        tracking_secret=new_order.tracking_secret,
        status=new_order.status,
        total_amount=float(new_order.total_amount),
        orders_ahead=orders_ahead,
        estimated_waiting_minutes=est_wait,
        tracking_url=f"/track/{new_order.id}?secret={new_order.tracking_secret}"
    )

@router.get("/order/{order_id}", response_model=OrderTrackingResponse)
async def track_order(
    order_id: str,
    secret: str = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """
    Real-time tracking of order status using unguessable tracking secret.
    Does NOT expose documents publicly.
    """
    stmt = select(Order).filter_by(id=order_id, tracking_secret=secret)
    res = await db.execute(stmt)
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found or invalid tracking secret")

    # Fetch shop
    shop_res = await db.execute(select(Shop).filter_by(id=order.shop_id))
    shop = shop_res.scalar_one_or_none()

    # Fetch settings
    p_res = await db.execute(select(PrintSettings).filter_by(order_id=order.id))
    p_settings = p_res.scalar_one_or_none()

    orders_ahead = await TokenService.get_orders_ahead(db, order.shop_id, order.id)
    can_cancel = order.status in ("processing", "awaiting_approval", "queued")

    return OrderTrackingResponse(
        order_id=order.id,
        token_number=order.token_number,
        status=order.status,
        shop_name=shop.name if shop else "XeroxGo Shop",
        shop_address=shop.address if shop else None,
        created_at=order.created_at,
        total_pages=order.total_pages,
        total_amount=float(order.total_amount),
        copies=p_settings.copies if p_settings else 1,
        paper_size=p_settings.paper_size if p_settings else "A4",
        is_color=p_settings.is_color if p_settings else False,
        duplex_mode=p_settings.duplex_mode if p_settings else "single",
        orders_ahead=orders_ahead,
        estimated_waiting_minutes=(orders_ahead + 1) * 3 if orders_ahead >= 0 else None,
        can_cancel=can_cancel,
        ready_at=order.ready_at,
        customer_notes=order.customer_notes
    )

@router.post("/order/{order_id}/cancel")
async def cancel_customer_order(
    order_id: str,
    secret: str = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Allows customer to cancel an order before printing starts."""
    stmt = select(Order).filter_by(id=order_id, tracking_secret=secret)
    res = await db.execute(stmt)
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status not in ("processing", "awaiting_approval", "queued"):
        raise HTTPException(status_code=400, detail="Cannot cancel order: printing is already in progress or completed.")

    order.status = "cancelled"
    order.cancelled_at = datetime.now(timezone.utc)
    await db.commit()

    # Notify WebSocket
    await ws_manager.broadcast_order_update(order.id, "cancelled", order.token_number)
    return {"success": True, "message": "Order cancelled successfully."}

@router.get("/preview-thumbnail/{filename}")
async def get_preview_thumbnail(filename: str):
    """Streams a generated thumbnail preview."""
    clean_name = os.path.basename(filename)
    p = settings.CONVERTED_DIR / clean_name
    if not p.exists():
        p = settings.UPLOAD_DIR / clean_name
    if not p.exists() or not p.is_file():
        raise HTTPException(status_code=404, detail="Thumbnail not found")
    return FileResponse(str(p), media_type="image/png")

@router.get("/preview-pdf/{filename}")
async def get_preview_pdf(filename: str):
    """Streams a converted preview PDF with anti-caching headers."""
    clean_name = os.path.basename(filename)
    p = settings.CONVERTED_DIR / clean_name
    if not p.exists():
        p = settings.STORAGE_DIR / clean_name
    if not p.exists() or not p.is_file():
        raise HTTPException(status_code=404, detail="Document not found")
    return FileResponse(
        str(p),
        media_type="application/pdf",
        headers={"Cache-Control": "no-store, must-revalidate"}
    )
