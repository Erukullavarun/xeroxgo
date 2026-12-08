"""
Pydantic Request & Response Schemas for XeroxGo APIs
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

# Session Schemas
class SessionCreateRequest(BaseModel):
    session_token: Optional[str] = None
    access_code: Optional[str] = None  # Optional daily shop PIN

class SessionResponse(BaseModel):
    session_id: str
    session_token: str
    active_orders_count: int
    expires_at: str
    shop_name: str
    tagline: str
    auto_print_enabled: bool
    server_ip: str
    wifi_ssid: str
    pricing: Dict[str, float]
    limits: Dict[str, int]
    printer_status: str

# File Upload & Conversion Schemas
class FileUploadResponse(BaseModel):
    file_id: str
    original_filename: str
    file_type: str
    file_size_bytes: int
    page_count: int
    thumbnail_url: str

class DocumentConvertRequest(BaseModel):
    file_id: str
    page_range: Optional[str] = "all"
    rotation: Optional[int] = 0  # 0, 90, 180, 270
    custom_width_mm: Optional[float] = None
    custom_height_mm: Optional[float] = None

class DocumentConvertResponse(BaseModel):
    file_id: str
    converted_pdf_url: str
    page_count: int
    preview_url: str

class DocumentEditRequest(BaseModel):
    file_id: str
    action: Optional[str] = "modify"  # "reorder", "delete", "rotate", "extract", "layout", "modify"
    page_order: Optional[List[int]] = None  # e.g. [2, 0, 1]
    delete_pages: Optional[List[int]] = None  # e.g. [1]
    page_rotations: Optional[Dict[str, int]] = None  # e.g. {"0": 90, "1": 180}
    rotation: Optional[int] = 0
    extract_pages: Optional[List[int]] = None
    page_range: Optional[str] = "all"
    orientation: Optional[str] = "portrait"
    margin_mm: Optional[float] = 0.0
    scaling: Optional[str] = "fit"
    scale_percent: Optional[float] = 100.0

class DocumentMergeRequest(BaseModel):
    session_token: str
    file_ids: List[str]

class DocumentPageInfo(BaseModel):
    page_index: int
    width_pt: float
    height_pt: float
    rotation: int
    thumbnail_url: str

class DocumentPagesResponse(BaseModel):
    file_id: str
    total_pages: int
    pages: List[DocumentPageInfo]

class CollageCropInput(BaseModel):
    x: float = 0.0
    y: float = 0.0
    width: float = 100.0
    height: float = 100.0

class ImageEditRequest(BaseModel):
    file_id: str
    custom_width_mm: Optional[float] = None
    custom_height_mm: Optional[float] = None
    unit: str = "mm"  # mm, cm, in
    crop: Optional[CollageCropInput] = None
    rotation: int = 0
    brightness: float = 0.0  # -100 to 100
    contrast: float = 0.0    # -100 to 100
    grayscale: bool = False
    border_width_mm: float = 0.0
    border_color: str = "black"
    fit_mode: str = "fit"  # fit, fill, custom_size
    offset_x_mm: float = 0.0
    offset_y_mm: float = 0.0

class PassportPhotoRequest(BaseModel):
    file_id: str
    preset: str = "35x45"  # "35x45", "2x2", "custom"
    custom_width_mm: Optional[float] = 35.0
    custom_height_mm: Optional[float] = 45.0
    copies_count: int = 6
    crop: Optional[CollageCropInput] = None
    rotation: int = 0
    brightness: float = 0.0
    contrast: float = 0.0
    grayscale: bool = False
    show_cut_guides: bool = True

class ImageDuplicateRequest(BaseModel):
    session_token: str
    file_id: str

# Collage Editor Schemas
class CollageSlotInput(BaseModel):
    slot_index: int = Field(..., ge=0, le=5)  # 2 columns x 3 rows = max 6 slots per page
    order_file_id: str
    custom_width_mm: Optional[float] = 50.0
    custom_height_mm: Optional[float] = 50.0
    unit: str = "mm"  # mm, cm, in
    preset_name: Optional[str] = "custom"
    crop: Optional[CollageCropInput] = None
    rotation: int = 0
    fit_mode: str = "fit"  # fit, fill
    lock_aspect_ratio: bool = True
    offset_x_mm: float = 0.0
    offset_y_mm: float = 0.0
    brightness: float = 0.0
    contrast: float = 0.0
    grayscale: bool = False
    border_width_mm: float = 0.0
    border_color: str = "black"

class CollagePageInput(BaseModel):
    page_number: int
    slots: List[CollageSlotInput]

class CollageConfigInput(BaseModel):
    pages: List[CollagePageInput]
    spacing_mm: int = 4
    margin_mm: int = 10
    border_enabled: bool = False

class CollageGenerateResponse(BaseModel):
    preview_urls: List[str]
    total_pages: int
    warnings: List[str]

# Print Preferences & Order Submission
class PrintSettingsInput(BaseModel):
    color_mode: str = "monochrome"  # monochrome, grayscale, color
    paper_size: str = "A4"          # Default A4, Letter, Legal, 4x6 Photo. NO A3.
    orientation: str = "portrait"   # portrait, landscape, auto
    copies: int = Field(1, ge=1, le=3)
    page_selection: str = "all"     # all, range, odd, even
    page_range: str = "all"
    scaling: str = "fit"            # fit, actual, custom
    custom_scale_percent: int = 100
    quality: str = "normal"         # draft, normal, high
    collated: bool = True

class PrintOrderSubmitRequest(BaseModel):
    session_token: str
    file_ids: List[str]
    print_mode: str = "standard"  # standard, collage
    settings: PrintSettingsInput
    collage_config: Optional[CollageConfigInput] = None
    customer_notes: Optional[str] = None
    idempotency_key: Optional[str] = None

class PrintOrderSubmitResponse(BaseModel):
    order_id: str
    token_number: str  # e.g. X001
    tracking_secret: str
    status: str
    queue_position: int
    estimated_sheets: int
    total_amount: float
    estimated_wait_time_minutes: int
    message: str

# Order Status & Tracking
class OrderStatusResponse(BaseModel):
    order_id: str
    token_number: str
    status: str
    queue_position: int
    total_pages: int
    estimated_sheets: int
    total_amount: float
    copies: int
    color_mode: str
    created_at: str
    started_printing_at: Optional[str] = None
    completed_at: Optional[str] = None
    estimated_wait_time_minutes: int
    can_cancel: bool
    status_message: str

# Queue & TV Display
class QueueItem(BaseModel):
    token_number: str
    status: str
    total_pages: int
    queued_at: str

class QueueStatusResponse(BaseModel):
    active_queue_length: int
    estimated_wait_time_minutes: int
    currently_printing_token: Optional[str] = None
    items: List[QueueItem]

# Maintenance & Health Schemas
class SystemHealthResponse(BaseModel):
    status: str
    cpu_percent: float
    ram_used_mb: float
    ram_total_mb: float
    storage_free_mb: float
    database_ok: bool
    printer_online: bool
    active_jobs: int

class MaintenanceLoginRequest(BaseModel):
    pin: str

class MaintenanceSettingsUpdateRequest(BaseModel):
    shop_name: Optional[str] = None
    tagline: Optional[str] = None
    auto_print_enabled: Optional[bool] = None
    price_per_sheet_bw: Optional[float] = None
    price_per_sheet_color: Optional[float] = None
    max_sheets_per_order: Optional[int] = None
    max_copies_per_order: Optional[int] = None
    daily_access_code: Optional[str] = None
    file_retention_minutes: Optional[int] = None
