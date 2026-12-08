"""
XeroxGo Core Customer & Printer APIs
Strictly implements Section 21 specification:
- POST /api/session
- POST /api/files/upload
- DELETE /api/files/{id}
- POST /api/documents/convert
- POST /api/collage/generate
- POST /api/preview
- POST /api/print
- GET /api/print/status/{id}
- POST /api/print/cancel/{id}
- GET /api/printer/status
- GET /api/printer/capabilities
- GET /api/queue/status
- GET /api/health
"""

import os
import uuid
import hashlib
import logging
import psutil

logger = logging.getLogger("xeroxgo.api")
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Header, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, or_
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import get_db
from app.models.models import (
    CustomerSession, Order, OrderFile, PrintSettings, CollageImage,
    Printer, PrintJob, PrintJobEvent, QueueToken, SecurityEvent, SystemSetting
)
from app.schemas.schemas import (
    SessionCreateRequest, SessionResponse,
    FileUploadResponse, DocumentConvertRequest, DocumentConvertResponse,
    DocumentEditRequest, DocumentMergeRequest, DocumentPageInfo, DocumentPagesResponse,
    ImageEditRequest, PassportPhotoRequest, ImageDuplicateRequest,
    CollageConfigInput, CollageGenerateResponse,
    PrintOrderSubmitRequest, PrintOrderSubmitResponse,
    OrderStatusResponse, QueueStatusResponse, QueueItem,
    SystemHealthResponse, MaintenanceLoginRequest, MaintenanceSettingsUpdateRequest
)
from app.services.conversion_service import ConversionService
from app.services.collage_service import CollageService
from app.services.token_service import TokenService
from app.services.pricing_service import PricingService
from app.printer.cups_service import cups_service

router = APIRouter(prefix="", tags=["XeroxGo APIs"])

def get_utc_now():
    return datetime.now(timezone.utc)

def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt

# 1. POST /api/session
@router.post("/session", response_model=SessionResponse)
async def create_or_resume_session(
    req: SessionCreateRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Creates a new customer session or validates an existing token.
    No registration or personal details collected.
    """
    now = get_utc_now()
    session = None

    if req.session_token:
        stmt = select(CustomerSession).filter_by(session_token=req.session_token)
        res = await db.execute(stmt)
        existing = res.scalar_one_or_none()
        if existing and ensure_utc(existing.expires_at) > now:
            session = existing
            session.last_active_at = now
            await db.commit()

    if not session:
        new_token = f"sess_{uuid.uuid4().hex}"
        session = CustomerSession(
            session_token=new_token,
            expires_at=now + timedelta(hours=settings.SESSION_EXPIRE_HOURS),
            active_orders_count=0
        )
        db.add(session)
        await db.commit()
        await db.refresh(session)

    # Load system settings
    settings_res = await db.execute(select(SystemSetting))
    sys_map = {s.key: s.value for s in settings_res.scalars().all()}

    shop_name = sys_map.get("shop_name", "XeroxGo Express")
    tagline = sys_map.get("tagline", "Scan. Customize. Print. Collect.")
    auto_print = sys_map.get("auto_print_enabled", "true").lower() == "true"
    price_bw = float(sys_map.get("price_per_sheet_bw", "2.00"))
    price_color = float(sys_map.get("price_per_sheet_color", "10.00"))

    p_status = cups_service.get_status()

    return SessionResponse(
        session_id=session.id,
        session_token=session.session_token,
        active_orders_count=session.active_orders_count,
        expires_at=session.expires_at.isoformat(),
        shop_name=shop_name,
        tagline=tagline,
        auto_print_enabled=auto_print,
        server_ip=settings.SERVER_IP,
        wifi_ssid=settings.WIFI_SSID,
        pricing={"bw": price_bw, "color": price_color},
        limits={
            "max_file_size_mb": settings.MAX_FILE_SIZE_MB,
            "max_order_size_mb": settings.MAX_TOTAL_ORDER_MB,
            "max_sheets": settings.MAX_SHEETS_PER_ORDER,
            "max_copies": settings.MAX_COPIES_PER_ORDER,
        },
        printer_status=p_status.state
    )

# 2. POST /api/files/upload
@router.post("/files/upload", response_model=FileUploadResponse)
async def upload_file(
    file: UploadFile = File(...),
    session_token: str = Form(...),
    db: AsyncSession = Depends(get_db)
):
    """
    Accepts customer upload (PDF, DOC, DOCX, XLS, XLSX, PPT, PPTX, JPG, PNG, WEBP, TXT, HEIC).
    Validates magic bytes, enforces 25MB limit, counts pages, and creates preview thumbnail.
    """
    # Validate session
    sess_res = await db.execute(select(CustomerSession).filter_by(session_token=session_token))
    session = sess_res.scalar_one_or_none()
    if not session or ensure_utc(session.expires_at) <= get_utc_now():
        raise HTTPException(status_code=401, detail="Session expired or invalid")

    orig_name = Path(file.filename or "upload.bin").name
    ext = orig_name.split(".")[-1].lower() if "." in orig_name else ""

    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported format: .{ext}")

    # Generate random unique filename
    storage_filename = f"{uuid.uuid4().hex}.{ext}"
    storage_path = settings.UPLOAD_DIR / storage_filename

    # Save to disk streamingly while computing SHA256 and checking size
    hasher = hashlib.sha256()
    total_bytes = 0
    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024

    with open(storage_path, "wb") as f_out:
        while chunk := await file.read(65536):
            total_bytes += len(chunk)
            if total_bytes > max_bytes:
                storage_path.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail=f"File exceeds maximum allowed size ({settings.MAX_FILE_SIZE_MB}MB)")
            hasher.update(chunk)
            f_out.write(chunk)

    sha256_hash = hasher.hexdigest()

    # Security: Verify magic bytes against extension
    is_safe, msg = ConversionService.validate_file_safety(str(storage_path), orig_name)
    if not is_safe:
        storage_path.unlink(missing_ok=True)
        # Log security event
        db.add(SecurityEvent(
            event_type="malicious_file_blocked",
            severity="high",
            payload={"filename": orig_name, "reason": msg, "sha256": sha256_hash}
        ))
        await db.commit()
        raise HTTPException(status_code=400, detail=f"Security check failed: {msg}")

    # Calculate page count and generate thumbnail
    page_count = 1
    converted_path = None

    if ext == "pdf":
        page_count = ConversionService.get_pdf_page_count(str(storage_path))
        thumb_path = ConversionService.render_pdf_page_thumbnail(str(storage_path), 0)
    elif ext in ("jpg", "jpeg", "png", "webp", "heic"):
        page_count = 1
        thumb_path = str(storage_path)
    elif ext == "txt":
        converted = ConversionService.convert_text_to_pdf(str(storage_path))
        converted_path = converted
        page_count = ConversionService.get_pdf_page_count(converted)
        thumb_path = ConversionService.render_pdf_page_thumbnail(converted, 0)
    elif ext in ("doc", "docx", "xls", "xlsx", "ppt", "pptx"):
        converted = ConversionService.convert_office_to_pdf(str(storage_path))
        converted_path = converted
        page_count = ConversionService.get_pdf_page_count(converted)
        thumb_path = ConversionService.render_pdf_page_thumbnail(converted, 0)
    else:
        thumb_path = ""

    # Create file record associated with customer session
    order_file = OrderFile(
        order_id=None,
        session_id=session.id,
        original_filename=orig_name,
        stored_filename=storage_filename,
        storage_path=str(storage_path),
        converted_pdf_path=converted_path,
        file_type=ext,
        mime_type=file.content_type or "application/octet-stream",
        file_size_bytes=total_bytes,
        sha256_hash=sha256_hash,
        page_count=page_count
    )
    db.add(order_file)
    await db.commit()
    await db.refresh(order_file)

    thumb_url = f"/api/files/preview/{order_file.id}"

    return FileUploadResponse(
        file_id=order_file.id,
        original_filename=orig_name,
        file_type=ext,
        file_size_bytes=total_bytes,
        page_count=page_count,
        thumbnail_url=thumb_url
    )

# File thumbnail retrieval
@router.get("/files/preview/{file_id}")
async def get_file_thumbnail(file_id: str, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(OrderFile).filter_by(id=file_id))
    f = res.scalar_one_or_none()
    if not f:
        raise HTTPException(status_code=404, detail="File preview not found")

    if f.file_type in ("jpg", "jpeg", "png", "webp"):
        return FileResponse(f.storage_path, media_type=f.mime_type)

    target_pdf = f.converted_pdf_path or f.storage_path
    thumb = ConversionService.render_pdf_page_thumbnail(target_pdf, 0)
    if thumb and os.path.exists(thumb):
        return FileResponse(thumb, media_type="image/png")

    return FileResponse(target_pdf, media_type="application/pdf")

# 3. DELETE /api/files/{id}
@router.delete("/files/{file_id}")
async def delete_file(file_id: str, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(OrderFile).filter_by(id=file_id))
    f = res.scalar_one_or_none()
    if not f:
        raise HTTPException(status_code=404, detail="File not found")

    if os.path.exists(f.storage_path):
        try:
            os.remove(f.storage_path)
        except OSError:
            pass

    if f.converted_pdf_path and os.path.exists(f.converted_pdf_path):
        try:
            os.remove(f.converted_pdf_path)
        except OSError:
            pass

    await db.delete(f)
    await db.commit()
    return {"status": "success", "message": "File deleted"}

# 4. POST /api/documents/convert
@router.post("/documents/convert", response_model=DocumentConvertResponse)
async def convert_document(req: DocumentConvertRequest, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(OrderFile).filter_by(id=req.file_id))
    f = res.scalar_one_or_none()
    if not f:
        raise HTTPException(status_code=404, detail="File not found")

    source_path = f.converted_pdf_path or f.storage_path
    output_pdf = str(settings.PREVIEWS_DIR / f"mod_{f.id}.pdf")

    if f.file_type in ("jpg", "jpeg", "png", "webp", "heic") and req.custom_width_mm and req.custom_height_mm:
        out = ConversionService.convert_image_to_pdf(
            f.storage_path,
            output_pdf_path=output_pdf,
            custom_width_mm=req.custom_width_mm,
            custom_height_mm=req.custom_height_mm
        )
    else:
        out = ConversionService.process_pdf_modifications(
            source_path,
            output_pdf,
            page_range_str=req.page_range or "all",
            rotation_degrees=req.rotation or 0
        )

    page_count = ConversionService.get_pdf_page_count(out)
    f.converted_pdf_path = out
    f.page_count = page_count
    await db.commit()

    return DocumentConvertResponse(
        file_id=f.id,
        converted_pdf_url=f"/api/preview/{f.id}",
        page_count=page_count,
        preview_url=f"/api/files/preview/{f.id}"
    )

# Dedicated Page Preview Thumbnail
@router.get("/files/page-preview/{stem}/{page_num}")
async def get_page_preview_thumbnail(stem: str, page_num: int):
    thumb_path = settings.PREVIEWS_DIR / f"{stem}_thumb_p{page_num}.png"
    if thumb_path.exists():
        return FileResponse(thumb_path, media_type="image/png")
    # Check if pdf exists to render it
    for dir_path in [settings.PREVIEWS_DIR, settings.UPLOAD_DIR]:
        for candidate in dir_path.glob(f"{stem}*.pdf"):
            generated = ConversionService.render_pdf_page_thumbnail(str(candidate), page_num)
            if generated and os.path.exists(generated):
                return FileResponse(generated, media_type="image/png")
    raise HTTPException(status_code=404, detail="Page preview not found")

# Visual Document Page Inspection
@router.get("/documents/{file_id}/pages", response_model=DocumentPagesResponse)
async def get_document_pages(file_id: str, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(OrderFile).filter_by(id=file_id))
    f = res.scalar_one_or_none()
    if not f:
        raise HTTPException(status_code=404, detail="File not found")

    target_pdf = f.converted_pdf_path or f.storage_path
    if f.file_type != "pdf" and not f.converted_pdf_path:
        # Convert first if needed
        if f.file_type in ("jpg", "jpeg", "png", "webp", "heic"):
            target_pdf = ConversionService.convert_image_to_pdf(f.storage_path)
        elif f.file_type == "txt":
            target_pdf = ConversionService.convert_text_to_pdf(f.storage_path)
        elif f.file_type in ("doc", "docx", "xls", "xlsx", "ppt", "pptx"):
            target_pdf = ConversionService.convert_office_to_pdf(f.storage_path)
        f.converted_pdf_path = target_pdf
        await db.commit()

    pages_info = ConversionService.get_pdf_pages_info(target_pdf)
    pages_list = [
        DocumentPageInfo(
            page_index=p["page_index"],
            width_pt=p["width_pt"],
            height_pt=p["height_pt"],
            rotation=p["rotation"],
            thumbnail_url=p["thumbnail_url"]
        )
        for p in pages_info
    ]

    return DocumentPagesResponse(
        file_id=f.id,
        total_pages=len(pages_list),
        pages=pages_list
    )

# Full Mobile Document Editor
@router.post("/documents/edit", response_model=DocumentConvertResponse)
async def edit_document(req: DocumentEditRequest, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(OrderFile).filter_by(id=req.file_id))
    f = res.scalar_one_or_none()
    if not f:
        raise HTTPException(status_code=404, detail="File not found")

    source_path = f.converted_pdf_path or f.storage_path
    if f.file_type != "pdf" and not f.converted_pdf_path:
        if f.file_type in ("jpg", "jpeg", "png", "webp", "heic"):
            source_path = ConversionService.convert_image_to_pdf(f.storage_path)
        elif f.file_type == "txt":
            source_path = ConversionService.convert_text_to_pdf(f.storage_path)
        elif f.file_type in ("doc", "docx", "xls", "xlsx", "ppt", "pptx"):
            source_path = ConversionService.convert_office_to_pdf(f.storage_path)
        f.converted_pdf_path = source_path
        await db.commit()

    output_pdf = str(settings.PREVIEWS_DIR / f"edited_{uuid.uuid4().hex}_{f.id}.pdf")

    # Parse rotation mapping
    page_rotations = None
    if req.page_rotations:
        page_rotations = {int(k): v for k, v in req.page_rotations.items()}

    out = ConversionService.process_pdf_modifications(
        input_pdf_path=source_path,
        output_pdf_path=output_pdf,
        page_range_str=req.page_range or "all",
        rotation_degrees=req.rotation or 0,
        delete_pages=req.delete_pages,
        page_order=req.page_order or req.extract_pages,
        page_rotations=page_rotations,
        orientation=req.orientation,
        margin_mm=req.margin_mm,
        scale_percent=req.scale_percent
    )

    page_count = ConversionService.get_pdf_page_count(out)
    f.converted_pdf_path = out
    f.page_count = page_count
    await db.commit()

    # Re-render initial thumbnail
    ConversionService.render_pdf_page_thumbnail(out, 0)

    return DocumentConvertResponse(
        file_id=f.id,
        converted_pdf_url=f"/api/preview/{f.id}",
        page_count=page_count,
        preview_url=f"/api/files/preview/{f.id}"
    )

# PDF Document Merging
@router.post("/documents/merge", response_model=FileUploadResponse)
async def merge_documents(req: DocumentMergeRequest, db: AsyncSession = Depends(get_db)):
    sess_res = await db.execute(select(CustomerSession).filter_by(session_token=req.session_token))
    session = sess_res.scalar_one_or_none()
    if not session or ensure_utc(session.expires_at) <= get_utc_now():
        raise HTTPException(status_code=401, detail="Session expired or invalid")

    res = await db.execute(select(OrderFile).filter(OrderFile.id.in_(req.file_ids)))
    files = res.scalars().all()
    if not files:
        raise HTTPException(status_code=400, detail="No files found to merge")

    file_order_map = {fid: idx for idx, fid in enumerate(req.file_ids)}
    sorted_files = sorted(files, key=lambda x: file_order_map.get(x.id, 999))

    temp_pdfs = []
    for f in sorted_files:
        src = f.converted_pdf_path or f.storage_path
        if f.file_type != "pdf" and not f.converted_pdf_path:
            if f.file_type in ("jpg", "jpeg", "png", "webp", "heic"):
                src = ConversionService.convert_image_to_pdf(f.storage_path)
            elif f.file_type == "txt":
                src = ConversionService.convert_text_to_pdf(f.storage_path)
            elif f.file_type in ("doc", "docx", "xls", "xlsx", "ppt", "pptx"):
                src = ConversionService.convert_office_to_pdf(f.storage_path)
        temp_pdfs.append(src)

    merged_filename = f"merged_{uuid.uuid4().hex}.pdf"
    merged_path = str(settings.PREVIEWS_DIR / merged_filename)
    ConversionService.merge_pdfs(temp_pdfs, merged_path)
    total_pages = ConversionService.get_pdf_page_count(merged_path)

    merged_record = OrderFile(
        order_id=None,
        session_id=session.id,
        original_filename=f"Merged_Document_{len(sorted_files)}_Files.pdf",
        stored_filename=merged_filename,
        storage_path=merged_path,
        converted_pdf_path=merged_path,
        file_type="pdf",
        mime_type="application/pdf",
        file_size_bytes=os.path.getsize(merged_path),
        sha256_hash=hashlib.sha256(open(merged_path, "rb").read()).hexdigest(),
        page_count=total_pages
    )
    db.add(merged_record)
    await db.commit()
    await db.refresh(merged_record)

    ConversionService.render_pdf_page_thumbnail(merged_path, 0)

    return FileUploadResponse(
        file_id=merged_record.id,
        original_filename=merged_record.original_filename,
        file_type="pdf",
        file_size_bytes=merged_record.file_size_bytes,
        page_count=total_pages,
        thumbnail_url=f"/api/files/preview/{merged_record.id}"
    )

# Image Editing & Sizing
@router.post("/images/edit", response_model=DocumentConvertResponse)
async def edit_image(req: ImageEditRequest, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(OrderFile).filter_by(id=req.file_id))
    f = res.scalar_one_or_none()
    if not f:
        raise HTTPException(status_code=404, detail="Image file not found")

    # Load source image
    from PIL import Image, ImageOps, ImageEnhance, ImageDraw
    img = Image.open(f.storage_path)
    img = ImageOps.exif_transpose(img)

    # 1. Rotation
    if req.rotation != 0:
        img = img.rotate(-req.rotation, expand=True)

    # 2. Crop
    if req.crop and req.crop.width > 0 and req.crop.height > 0:
        iw, ih = img.size
        left = int((req.crop.x / 100.0) * iw)
        top = int((req.crop.y / 100.0) * ih)
        right = int(left + (req.crop.width / 100.0) * iw)
        bottom = int(top + (req.crop.height / 100.0) * ih)
        left = max(0, min(left, iw - 1))
        top = max(0, min(top, ih - 1))
        right = max(left + 1, min(right, iw))
        bottom = max(top + 1, min(bottom, ih))
        img = img.crop((left, top, right, bottom))

    # 3. Brightness
    if req.brightness != 0.0:
        b_factor = max(0.1, min(2.5, 1.0 + (req.brightness / 100.0)))
        img = ImageEnhance.Brightness(img).enhance(b_factor)

    # 4. Contrast
    if req.contrast != 0.0:
        c_factor = max(0.1, min(2.5, 1.0 + (req.contrast / 100.0)))
        img = ImageEnhance.Contrast(img).enhance(c_factor)

    # 5. Grayscale
    if req.grayscale:
        img = ImageOps.grayscale(img).convert("RGB")

    # Convert mm / cm / in dimensions
    target_w_mm = req.custom_width_mm
    target_h_mm = req.custom_height_mm
    if req.unit == "cm" and target_w_mm and target_h_mm:
        target_w_mm *= 10.0
        target_h_mm *= 10.0
    elif req.unit == "in" and target_w_mm and target_h_mm:
        target_w_mm *= 25.4
        target_h_mm *= 25.4

    # Save modified image to temp for conversion
    temp_img_path = str(settings.PREVIEWS_DIR / f"img_edit_{uuid.uuid4().hex}.jpg")
    if img.mode != "RGB":
        img = img.convert("RGB")
    img.save(temp_img_path, "JPEG", quality=95)

    # Render to print-ready A4 PDF
    output_pdf = str(settings.PREVIEWS_DIR / f"img_pdf_{uuid.uuid4().hex}.pdf")
    ConversionService.convert_image_to_pdf(
        image_path=temp_img_path,
        output_pdf_path=output_pdf,
        custom_width_mm=target_w_mm,
        custom_height_mm=target_h_mm
    )

    f.converted_pdf_path = output_pdf
    f.page_count = 1
    await db.commit()

    ConversionService.render_pdf_page_thumbnail(output_pdf, 0)

    return DocumentConvertResponse(
        file_id=f.id,
        converted_pdf_url=f"/api/preview/{f.id}",
        page_count=1,
        preview_url=f"/api/files/preview/{f.id}"
    )

# Passport Photo Multi-Copy Generation
@router.post("/images/passport", response_model=DocumentConvertResponse)
async def generate_passport_photo(req: PassportPhotoRequest, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(OrderFile).filter_by(id=req.file_id))
    f = res.scalar_one_or_none()
    if not f:
        raise HTTPException(status_code=404, detail="Image file not found")

    width_mm = 35.0
    height_mm = 45.0
    if req.preset == "2x2":
        width_mm = 50.8
        height_mm = 50.8
    elif req.preset == "custom" and req.custom_width_mm and req.custom_height_mm:
        width_mm = req.custom_width_mm
        height_mm = req.custom_height_mm

    output_pdf = str(settings.PREVIEWS_DIR / f"passport_{uuid.uuid4().hex}.pdf")

    pdf_path, total_pages = CollageService.generate_passport_pdf(
        img_path=f.storage_path,
        output_pdf_path=output_pdf,
        width_mm=width_mm,
        height_mm=height_mm,
        copies_count=min(max(1, req.copies_count), 24),
        crop=req.crop,
        rotation=req.rotation,
        brightness=req.brightness,
        contrast=req.contrast,
        grayscale=req.grayscale,
        show_cut_guides=req.show_cut_guides
    )

    f.converted_pdf_path = output_pdf
    f.page_count = total_pages
    await db.commit()

    ConversionService.render_pdf_page_thumbnail(output_pdf, 0)

    return DocumentConvertResponse(
        file_id=f.id,
        converted_pdf_url=f"/api/preview/{f.id}",
        page_count=total_pages,
        preview_url=f"/api/files/preview/{f.id}"
    )

# Image Duplication in Session
@router.post("/images/duplicate", response_model=FileUploadResponse)
async def duplicate_image(req: ImageDuplicateRequest, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(OrderFile).filter_by(id=req.file_id))
    f = res.scalar_one_or_none()
    if not f:
        raise HTTPException(status_code=404, detail="Original file not found")

    new_id = uuid.uuid4().hex
    ext = f.file_type
    new_filename = f"{new_id}.{ext}"
    new_path = settings.UPLOAD_DIR / new_filename

    import shutil
    shutil.copy2(f.storage_path, new_path)

    dup = OrderFile(
        order_id=None,
        session_id=f.session_id,
        original_filename=f"Copy_{f.original_filename}",
        stored_filename=new_filename,
        storage_path=str(new_path),
        converted_pdf_path=f.converted_pdf_path,
        file_type=ext,
        mime_type=f.mime_type,
        file_size_bytes=f.file_size_bytes,
        sha256_hash=f.sha256_hash,
        page_count=f.page_count
    )
    db.add(dup)
    await db.commit()
    await db.refresh(dup)

    return FileUploadResponse(
        file_id=dup.id,
        original_filename=dup.original_filename,
        file_type=ext,
        file_size_bytes=dup.file_size_bytes,
        page_count=dup.page_count,
        thumbnail_url=f"/api/files/preview/{dup.id}"
    )

# 5. POST /api/collage/generate
@router.post("/collage/generate", response_model=CollageGenerateResponse)
async def generate_collage(config: CollageConfigInput, db: AsyncSession = Depends(get_db)):
    """
    Renders 2x3 A4 collage with max 6 images per page.
    Generates preview images and resolution warnings.
    """
    # Enforce maximum 6 images per page
    for p in config.pages:
        if len(p.slots) > 6:
            raise HTTPException(status_code=400, detail=f"Page {p.page_number} exceeds maximum 6 images per page.")

    # Gather file paths
    file_ids = [s.order_file_id for p in config.pages for s in p.slots]
    res = await db.execute(select(OrderFile).filter(OrderFile.id.in_(file_ids)))
    files = res.scalars().all()
    file_map = {f.id: f.storage_path for f in files}

    # Render preview PDF
    preview_pdf_path = str(settings.PREVIEWS_DIR / f"collage_preview_{uuid.uuid4().hex}.pdf")
    pdf_path, total_pages = CollageService.generate_collage_pdf(config, file_map, preview_pdf_path)

    # Check for resolution warnings
    warnings: List[str] = []
    for p in config.pages:
        for s in p.slots:
            if s.order_file_id in file_map and s.custom_width_mm and s.custom_height_mm:
                try:
                    with Image.open(file_map[s.order_file_id]) as im:
                        dpi, is_low = CollageService.check_dpi_quality(
                            im.width, im.height, s.custom_width_mm, s.custom_height_mm
                        )
                        if is_low:
                            warnings.append(
                                f"Image in Page {p.page_number}, Slot {s.slot_index + 1} has low resolution ({dpi:.0f} DPI). Output may appear soft."
                            )
                except Exception:
                    pass

    preview_urls = [f"/api/preview/collage/{Path(preview_pdf_path).name}"]

    return CollageGenerateResponse(
        preview_urls=preview_urls,
        total_pages=total_pages,
        warnings=warnings
    )

@router.get("/preview/collage/{pdf_name}")
async def get_collage_preview_file(pdf_name: str):
    p = settings.PREVIEWS_DIR / pdf_name
    if not p.exists():
        raise HTTPException(status_code=404, detail="Collage preview not found")
    return FileResponse(p, media_type="application/pdf")

# 6. POST /api/preview
@router.post("/preview")
async def generate_live_preview(req: PrintOrderSubmitRequest, db: AsyncSession = Depends(get_db)):
    """
    Generates the final print document preview.
    Returns total pages, sheets, cost estimate, and preview URL.
    """
    res = await db.execute(select(OrderFile).filter(OrderFile.id.in_(req.file_ids)))
    files_raw = res.scalars().all()
    order_map = {fid: idx for idx, fid in enumerate(req.file_ids)}
    files = sorted(files_raw, key=lambda x: order_map.get(x.id, 999))
    if not files:
        raise HTTPException(status_code=400, detail="No files found for preview")

    file_paths = [f.converted_pdf_path or f.storage_path for f in files]
    preview_out = str(settings.PREVIEWS_DIR / f"order_preview_{uuid.uuid4().hex}.pdf")

    if req.print_mode == "collage" and req.collage_config:
        file_map = {f.id: f.storage_path for f in files}
        _, total_pages = CollageService.generate_collage_pdf(req.collage_config, file_map, preview_out)
    else:
        _, total_pages = ConversionService.prepare_order_print_document(
            file_paths,
            preview_out,
            page_range_str=req.settings.page_range,
            orientation=req.settings.orientation
        )

    # Estimate sheets & cost
    impressions, sheets, amount = PricingService.calculate_estimate(
        total_pages=total_pages,
        copies=req.settings.copies,
        is_color=(req.settings.color_mode == "color")
    )

    # Generate page preview URLs for mobile-friendly swipeable viewer
    preview_stem = Path(preview_out).stem
    preview_pages = []
    for p_idx in range(total_pages):
        ConversionService.render_pdf_page_thumbnail(preview_out, p_idx)
        preview_pages.append(f"/api/files/page-preview/{preview_stem}/{p_idx}")

    paper_dim_map = {
        "A4": "210 × 297 mm",
        "Letter": "215.9 × 279.4 mm (8.5 × 11 in)",
        "Legal": "215.9 × 355.6 mm (8.5 × 14 in)",
        "A6": "105 × 148 mm",
        "B5": "176 × 250 mm",
        "4x6": "101.6 × 152.4 mm (4 × 6 in)"
    }
    paper_dimensions = paper_dim_map.get(req.settings.paper_size, "210 × 297 mm (A4)")

    return {
        "preview_url": f"/api/preview/collage/{Path(preview_out).name}",
        "preview_pages": preview_pages,
        "paper_dimensions": paper_dimensions,
        "total_pages": total_pages,
        "estimated_sheets": sheets,
        "copies": req.settings.copies,
        "total_amount": amount,
        "color_mode": req.settings.color_mode,
        "paper_size": req.settings.paper_size,
        "quality": req.settings.quality,
        "orientation": req.settings.orientation
    }

# 7. POST /api/print (Strictly No Admin Approval Required)
@router.post("/print", response_model=PrintOrderSubmitResponse)
async def submit_print_order(req: PrintOrderSubmitRequest, db: AsyncSession = Depends(get_db)):
    """
    Full customer print submission.
    Validates limits, generates token (X001), compiles PDF, enters print queue automatically.
    """
    # 1. Validate session
    sess_res = await db.execute(select(CustomerSession).filter_by(session_token=req.session_token))
    session = sess_res.scalar_one_or_none()
    if not session or ensure_utc(session.expires_at) <= get_utc_now():
        raise HTTPException(status_code=401, detail="Session expired")

    if session.active_orders_count >= settings.MAX_ACTIVE_ORDERS_PER_SESSION:
        raise HTTPException(
            status_code=429,
            detail=f"Active order limit reached ({settings.MAX_ACTIVE_ORDERS_PER_SESSION} orders max per session)."
        )

    # 2. Check Idempotency Key
    if req.idempotency_key:
        idem_res = await db.execute(select(Order).filter_by(idempotency_key=req.idempotency_key))
        existing_order = idem_res.scalar_one_or_none()
        if existing_order:
            return PrintOrderSubmitResponse(
                order_id=existing_order.id,
                token_number=existing_order.token_number,
                tracking_secret=existing_order.tracking_secret,
                status=existing_order.status,
                queue_position=1,
                estimated_sheets=existing_order.estimated_sheets,
                total_amount=float(existing_order.total_amount),
                estimated_wait_time_minutes=2,
                message="Order already submitted (idempotent replay)."
            )

    # 3. Retrieve files in exact customer order
    res = await db.execute(select(OrderFile).filter(OrderFile.id.in_(req.file_ids)))
    files_raw = res.scalars().all()
    order_map = {fid: idx for idx, fid in enumerate(req.file_ids)}
    files = sorted(files_raw, key=lambda x: order_map.get(x.id, 999))
    if not files:
        raise HTTPException(status_code=400, detail="No valid files selected for printing")

    file_paths = [f.converted_pdf_path or f.storage_path for f in files]

    # 4. Generate final print-ready PDF
    print_ready_name = f"print_{uuid.uuid4().hex}.pdf"
    print_ready_path = str(settings.PRINT_READY_DIR / print_ready_name)

    if req.print_mode == "collage" and req.collage_config:
        file_map = {f.id: f.storage_path for f in files}
        _, total_pages = CollageService.generate_collage_pdf(req.collage_config, file_map, print_ready_path)
    else:
        _, total_pages = ConversionService.prepare_order_print_document(
            file_paths,
            print_ready_path,
            page_range_str=req.settings.page_range,
            orientation=req.settings.orientation
        )

    # 5. Enforce Abuse Limits (Section 24)
    copies = min(max(1, req.settings.copies), settings.MAX_COPIES_PER_ORDER)
    impressions, sheets, amount = PricingService.calculate_estimate(
        total_pages=total_pages,
        copies=copies,
        is_color=(req.settings.color_mode == "color")
    )

    if sheets > settings.MAX_SHEETS_PER_ORDER:
        if os.path.exists(print_ready_path):
            os.remove(print_ready_path)
        raise HTTPException(
            status_code=400,
            detail=f"Order exceeds maximum limit of {settings.MAX_SHEETS_PER_ORDER} paper sheets."
        )

    # Compute PDF hash
    with open(print_ready_path, "rb") as f:
        pdf_sha256 = hashlib.sha256(f.read()).hexdigest()

    # 6. Generate Digital Token (e.g. X001) and secret tracking credential
    token_num = await TokenService.generate_next_token(db, prefix="X")
    tracking_sec = TokenService.generate_tracking_secret()

    # 7. Create Order directly in status 'queued' (No admin approval!)
    order = Order(
        session_id=session.id,
        token_number=token_num,
        tracking_secret=tracking_sec,
        idempotency_key=req.idempotency_key,
        status="queued",  # Straight to print queue!
        print_mode=req.print_mode,
        total_pages=total_pages,
        total_impressions=impressions,
        estimated_sheets=sheets,
        total_amount=amount,
        customer_notes=req.customer_notes,
        print_ready_pdf_path=print_ready_path,
        print_ready_pdf_hash=pdf_sha256
    )
    db.add(order)
    await db.flush()

    # Attach print settings
    # HP Smart Tank 585 has no duplex -> is_duplex strictly False
    p_settings = PrintSettings(
        order_id=order.id,
        color_mode=req.settings.color_mode,
        is_color=(req.settings.color_mode == "color"),
        paper_size=req.settings.paper_size,
        orientation=req.settings.orientation,
        is_duplex=False,
        copies=copies,
        page_selection=req.settings.page_selection,
        page_range=req.settings.page_range,
        scaling=req.settings.scaling,
        custom_scale_percent=req.settings.custom_scale_percent,
        quality=req.settings.quality,
        collated=req.settings.collated
    )
    db.add(p_settings)

    # Associate order files with this order
    for f in files:
        f.order_id = order.id

    # 8. Create PrintJob in status 'pending' for the background worker
    p_job = PrintJob(
        order_id=order.id,
        status="pending",
        print_file_path=print_ready_path,
        file_sha256=pdf_sha256,
        total_pages=total_pages,
        copies=copies
    )
    db.add(p_job)

    # Increment active orders for session
    session.active_orders_count += 1
    await db.commit()

    # Calculate queue position
    q_stmt = select(func.count(Order.id)).filter(Order.status == "queued", Order.created_at <= order.created_at)
    q_res = await db.execute(q_stmt)
    q_pos = q_res.scalar() or 1

    wait_mins = max(1, q_pos * 2)

    logger.info(f"Order {order.token_number} placed successfully. Enqueued for HP Smart Tank 585.")

    return PrintOrderSubmitResponse(
        order_id=order.id,
        token_number=order.token_number,
        tracking_secret=order.tracking_secret,
        status="queued",
        queue_position=q_pos,
        estimated_sheets=sheets,
        total_amount=amount,
        estimated_wait_time_minutes=wait_mins,
        message=f"Order enqueued automatically with Token {order.token_number}. Printing will begin shortly."
    )

# 8. GET /api/print/status/{id}
@router.get("/print/status/{order_id}", response_model=OrderStatusResponse)
async def get_print_order_status(
    order_id: str,
    secret: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    stmt = (
        select(Order)
        .options(selectinload(Order.print_settings))
        .filter(or_(Order.id == order_id, Order.token_number == order_id.strip().upper()))
        .order_by(Order.created_at.desc())
        .limit(1)
    )
    res = await db.execute(stmt)
    order = res.scalar_one_or_none()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # Security check: If tracking_secret provided, verify it
    if secret and order.tracking_secret != secret:
        raise HTTPException(status_code=403, detail="Invalid tracking secret")

    # Queue position
    q_pos = 0
    if order.status == "queued":
        q_stmt = select(func.count(Order.id)).filter(Order.status == "queued", Order.created_at <= order.created_at)
        q_res = await db.execute(q_stmt)
        q_pos = q_res.scalar() or 1

    can_cancel = (order.status == "queued")

    # Detailed status message
    p_status = cups_service.get_status()
    if order.status == "queued":
        if not p_status.is_online:
            msg = f"In queue (Position #{q_pos}). Waiting for HP Smart Tank 585 to come online."
        else:
            msg = f"In queue (Position #{q_pos}). Waiting for printer."
    elif order.status == "printing":
        msg = "Printing on HP Smart Tank 585."
    elif order.status == "completed":
        msg = "Printing completed. Please check the printer output tray."
    elif order.status == "cancelled":
        msg = "Order was cancelled."
    elif order.status == "failed":
        msg = order.failure_reason or "Print job failed. Check printer status."
    else:
        msg = f"Order status: {order.status}"

    copies = order.print_settings.copies if order.print_settings else 1
    color_mode = order.print_settings.color_mode if order.print_settings else "monochrome"

    return OrderStatusResponse(
        order_id=order.id,
        token_number=order.token_number,
        status=order.status,
        queue_position=q_pos,
        total_pages=order.total_pages,
        estimated_sheets=order.estimated_sheets,
        total_amount=float(order.total_amount),
        copies=copies,
        color_mode=color_mode,
        created_at=order.created_at.isoformat(),
        started_printing_at=order.started_printing_at.isoformat() if order.started_printing_at else None,
        completed_at=order.completed_at.isoformat() if order.completed_at else None,
        estimated_wait_time_minutes=max(1, q_pos * 2) if order.status == "queued" else 0,
        can_cancel=can_cancel,
        status_message=msg
    )

# 9. POST /api/print/cancel/{id}
@router.post("/print/cancel/{order_id}")
async def cancel_print_order(
    order_id: str,
    secret: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    stmt = (
        select(Order)
        .filter(or_(Order.id == order_id, Order.token_number == order_id.strip().upper()))
        .order_by(Order.created_at.desc())
        .limit(1)
    )
    res = await db.execute(stmt)
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if secret and order.tracking_secret != secret:
        raise HTTPException(status_code=403, detail="Invalid tracking secret")

    if order.status not in ("queued", "processing"):
        raise HTTPException(status_code=400, detail="Cannot cancel order once printing has commenced")

    order.status = "cancelled"
    order.cancelled_at = get_utc_now()

    # Cancel associated print jobs
    job_stmt = select(PrintJob).filter_by(order_id=order.id)
    j_res = await db.execute(job_stmt)
    for j in j_res.scalars().all():
        j.status = "cancelled"
        if j.cups_job_id:
            cups_service.cancel_job(j.cups_job_id)

    # Decrement active order count on session
    if order.session_id:
        sess_stmt = select(CustomerSession).filter_by(id=order.session_id)
        s_res = await db.execute(sess_stmt)
        sess = s_res.scalar_one_or_none()
        if sess and sess.active_orders_count > 0:
            sess.active_orders_count -= 1

    await db.commit()
    logger.info(f"Order {order.token_number} cancelled by customer.")
    return {"status": "success", "message": f"Order {order.token_number} cancelled."}

# 10. GET /api/printer/status
@router.get("/printer/status")
async def get_printer_status():
    return cups_service.get_status()

# 11. GET /api/printer/capabilities
@router.get("/printer/capabilities")
async def get_printer_capabilities():
    return cups_service.get_capabilities()

# 12. GET /api/queue/status
@router.get("/queue/status", response_model=QueueStatusResponse)
async def get_queue_status(db: AsyncSession = Depends(get_db)):
    """
    Returns public queue status for customer dashboard and in-shop TV displays.
    Displays only tokens, statuses, and queue length (no personal information).
    """
    stmt = select(Order).filter(Order.status.in_(["queued", "printing"])).order_by(Order.created_at.asc())
    res = await db.execute(stmt)
    active_orders = res.scalars().all()

    items: List[QueueItem] = []
    currently_printing = None

    for ord_obj in active_orders:
        if ord_obj.status == "printing" and not currently_printing:
            currently_printing = ord_obj.token_number
        items.append(QueueItem(
            token_number=ord_obj.token_number,
            status=ord_obj.status,
            total_pages=ord_obj.total_pages,
            queued_at=ord_obj.created_at.strftime("%H:%M")
        ))

    return QueueStatusResponse(
        active_queue_length=len(active_orders),
        estimated_wait_time_minutes=max(1, len(active_orders) * 2),
        currently_printing_token=currently_printing,
        items=items
    )

# 13. GET /api/health
@router.get("/health", response_model=SystemHealthResponse)
async def get_system_health(db: AsyncSession = Depends(get_db)):
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage(str(settings.STORAGE_DIR))
    p_status = cups_service.get_status()

    # Test DB
    db_ok = True
    try:
        await db.execute(select(func.count(Order.id)))
    except Exception:
        db_ok = False

    return SystemHealthResponse(
        status="healthy" if db_ok and p_status.is_online else "degraded",
        cpu_percent=psutil.cpu_percent(interval=None),
        ram_used_mb=round(mem.used / (1024 * 1024), 1),
        ram_total_mb=round(mem.total / (1024 * 1024), 1),
        storage_free_mb=round(disk.free / (1024 * 1024), 1),
        database_ok=db_ok,
        printer_online=p_status.is_online,
        active_jobs=p_status.active_jobs_count
    )

# Owner Maintenance Endpoints (Section 26)
@router.post("/maintenance/settings")
async def update_maintenance_settings(
    req: MaintenanceSettingsUpdateRequest,
    pin: str = Header(..., alias="X-Owner-PIN"),
    db: AsyncSession = Depends(get_db)
):
    if pin != "1234":  # Default local maintenance PIN
        raise HTTPException(status_code=401, detail="Unauthorized")

    fields = req.model_dump(exclude_unset=True)
    for k, v in fields.items():
        stmt = select(SystemSetting).filter_by(key=k)
        res = await db.execute(stmt)
        s = res.scalar_one_or_none()
        if s:
            s.value = str(v).lower() if isinstance(v, bool) else str(v)
        else:
            db.add(SystemSetting(key=k, value=str(v), value_type=type(v).__name__, is_public=True))

    await db.commit()
    return {"status": "success", "updated": list(fields.keys())}

@router.post("/maintenance/test-print")
async def trigger_test_print(
    pin: str = Header(..., alias="X-Owner-PIN"),
    db: AsyncSession = Depends(get_db)
):
    if pin != "1234":
        raise HTTPException(status_code=401, detail="Unauthorized")

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    test_pdf = str(settings.TEMP_DIR / "test_print_page.pdf")

    c = canvas.Canvas(test_pdf, pagesize=A4)
    w, h = A4
    c.setFont("Helvetica-Bold", 20)
    c.drawString(50, h - 80, "XeroxGo — HP Smart Tank 585 Test Print")
    c.setFont("Helvetica", 12)
    c.drawString(50, h - 120, "Scan. Customize. Print. Collect.")
    c.drawString(50, h - 140, f"Timestamp: {get_utc_now().isoformat()}")
    c.drawString(50, h - 160, "CUPS & IPP Driverless Printing Verified.")
    c.rect(50, 100, w - 100, h - 300)
    c.drawString(60, h - 200, "If this page printed clearly, your HP Smart Tank 585 is fully operational.")
    c.save()

    try:
        job_id, msg = cups_service.submit_job(
            test_pdf,
            title="XeroxGo-Hardware-Test",
            copies=1,
            color_mode="monochrome",
            paper_size="A4"
        )
        return {"status": "success", "job_id": job_id, "message": msg}
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))
