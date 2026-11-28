"""
XeroxGo Database Models
Table schemas strictly conforming to Section 20 requirements:
- customer_sessions
- orders
- order_files
- print_settings
- collage_images
- printers
- print_jobs
- print_job_events
- queue_tokens
- security_events
- system_settings
- audit_logs
"""

import uuid
from datetime import datetime, date, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy import (
    String, Boolean, Integer, Float, Numeric, Text, DateTime, Date,
    ForeignKey, BigInteger, JSON, UniqueConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base

def get_utc_now():
    return datetime.now(timezone.utc)

def generate_uuid_str():
    return str(uuid.uuid4())

# 1. CUSTOMER SESSIONS
class CustomerSession(Base):
    __tablename__ = "customer_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid_str)
    session_token: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    ip_hash: Mapped[Optional[str]] = mapped_column(String(64))
    user_agent_hash: Mapped[Optional[str]] = mapped_column(String(64))
    active_orders_count: Mapped[int] = mapped_column(Integer, default=0)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now)
    last_active_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now)

    # Relationships
    orders: Mapped[List["Order"]] = relationship("Order", back_populates="session", cascade="all, delete-orphan")

# 2. ORDERS
class Order(Base):
    __tablename__ = "orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid_str)
    session_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("customer_sessions.id", ondelete="SET NULL"), index=True)
    token_number: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # e.g. X001
    tracking_secret: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(128), unique=True, index=True)
    
    # Status: queued -> printing -> completed / failed / cancelled (no admin approval required)
    status: Mapped[str] = mapped_column(
        String(50), default="queued", nullable=False, index=True
    )
    print_mode: Mapped[str] = mapped_column(String(20), default="standard")  # standard, collage
    total_pages: Mapped[int] = mapped_column(Integer, default=0)
    total_impressions: Mapped[int] = mapped_column(Integer, default=0)
    estimated_sheets: Mapped[int] = mapped_column(Integer, default=0)
    total_amount: Mapped[float] = mapped_column(Numeric(10, 2), default=0.00)
    customer_notes: Mapped[Optional[str]] = mapped_column(Text)
    failure_reason: Mapped[Optional[str]] = mapped_column(Text)
    
    # Generated print-ready combined PDF
    print_ready_pdf_path: Mapped[Optional[str]] = mapped_column(Text)
    print_ready_pdf_hash: Mapped[Optional[str]] = mapped_column(String(64))
    
    # Auto-deletion lifecycle
    files_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    files_deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    
    # Timestamps
    queued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now)
    started_printing_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now)

    # Relationships
    session: Mapped[Optional["CustomerSession"]] = relationship("CustomerSession", back_populates="orders")
    files: Mapped[List["OrderFile"]] = relationship("OrderFile", back_populates="order", cascade="all, delete-orphan", order_by="OrderFile.sort_order")
    print_settings: Mapped[Optional["PrintSettings"]] = relationship("PrintSettings", back_populates="order", uselist=False, cascade="all, delete-orphan", lazy="selectin")
    collage_images: Mapped[List["CollageImage"]] = relationship("CollageImage", back_populates="order", cascade="all, delete-orphan")
    print_jobs: Mapped[List["PrintJob"]] = relationship("PrintJob", back_populates="order", cascade="all, delete-orphan")

# 3. ORDER FILES
class OrderFile(Base):
    __tablename__ = "order_files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid_str)
    order_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("orders.id", ondelete="CASCADE"), nullable=True, index=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("customer_sessions.id", ondelete="CASCADE"), nullable=True, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)
    converted_pdf_path: Mapped[Optional[str]] = mapped_column(Text)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=1)
    is_converted: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now)

    order: Mapped["Order"] = relationship("Order", back_populates="files")
    collage_images: Mapped[List["CollageImage"]] = relationship("CollageImage", back_populates="file", cascade="all, delete-orphan")

# 4. PRINT SETTINGS
class PrintSettings(Base):
    __tablename__ = "print_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid_str)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey("orders.id", ondelete="CASCADE"), unique=True, nullable=False)
    
    # Color options: monochrome, grayscale, color
    color_mode: Mapped[str] = mapped_column(String(20), default="monochrome", nullable=False)  # monochrome, grayscale, color
    is_color: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    
    # Paper size: default A4, letter, legal, photo sizes. NO A3.
    paper_size: Mapped[str] = mapped_column(String(20), default="A4", nullable=False)
    orientation: Mapped[str] = mapped_column(String(20), default="portrait")  # portrait, landscape, auto
    
    # HP Smart Tank 585 has NO duplex hardware. Double-sided is strictly disabled.
    is_duplex: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    
    copies: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    page_selection: Mapped[str] = mapped_column(String(20), default="all")  # all, range, odd, even
    page_range: Mapped[str] = mapped_column(String(100), default="all")
    
    # Scaling: fit, actual, custom
    scaling: Mapped[str] = mapped_column(String(20), default="fit")  # fit, actual, custom
    custom_scale_percent: Mapped[int] = mapped_column(Integer, default=100)
    
    # Print quality: draft, normal, high
    quality: Mapped[str] = mapped_column(String(20), default="normal")  # draft, normal, high
    collated: Mapped[bool] = mapped_column(Boolean, default=True)
    borderless: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now)

    order: Mapped["Order"] = relationship("Order", back_populates="print_settings")

# 5. COLLAGE IMAGES (Mandatory 2x3 max 6 images per page)
class CollageImage(Base):
    __tablename__ = "collage_images"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid_str)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    order_file_id: Mapped[str] = mapped_column(String(36), ForeignKey("order_files.id", ondelete="CASCADE"), nullable=False)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)  # 1, 2, 3...
    slot_index: Mapped[int] = mapped_column(Integer, nullable=False)   # 0 to 5 (2 columns x 3 rows)
    
    # Custom physical sizing
    width_mm: Mapped[float] = mapped_column(Float, default=50.0)
    height_mm: Mapped[float] = mapped_column(Float, default=50.0)
    unit: Mapped[str] = mapped_column(String(10), default="mm")  # mm, cm, in
    preset_name: Mapped[Optional[str]] = mapped_column(String(50))  # e.g. "35x45mm", "2x2in", "custom"
    
    crop_data: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    rotation: Mapped[int] = mapped_column(Integer, default=0)  # 0, 90, 180, 270
    fit_mode: Mapped[str] = mapped_column(String(20), default="fit")  # fit, fill
    lock_aspect_ratio: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Spacing and layout
    spacing_mm: Mapped[float] = mapped_column(Float, default=4.0)
    margin_mm: Mapped[float] = mapped_column(Float, default=10.0)
    border_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now)

    order: Mapped["Order"] = relationship("Order", back_populates="collage_images")
    file: Mapped["OrderFile"] = relationship("OrderFile", back_populates="collage_images")

# 6. PRINTERS (HP Smart Tank 585 default)
class Printer(Base):
    __tablename__ = "printers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid_str)
    name: Mapped[str] = mapped_column(String(255), nullable=False)  # "HP Smart Tank 585"
    uri: Mapped[str] = mapped_column(String(255), default="ipp://localhost/printers/HP_Smart_Tank_585")
    driver_name: Mapped[Optional[str]] = mapped_column(String(255), default="driverless")
    connection_type: Mapped[str] = mapped_column(String(50), default="ipp")  # ipp, usb, wifi
    
    # Hardware capabilities of HP Smart Tank 585
    is_color: Mapped[bool] = mapped_column(Boolean, default=True)
    is_duplex: Mapped[bool] = mapped_column(Boolean, default=False)  # Never automatic duplex on HP 585
    supported_paper_sizes: Mapped[List[str]] = mapped_column(
        JSON, default=lambda: ["A4", "A6", "B5", "Letter", "Legal", "4x6 Photo"]
    )
    supported_qualities: Mapped[List[str]] = mapped_column(
        JSON, default=lambda: ["draft", "normal", "high"]
    )
    supported_color_modes: Mapped[List[str]] = mapped_column(
        JSON, default=lambda: ["monochrome", "grayscale", "color"]
    )
    
    # Status tracking
    is_default: Mapped[bool] = mapped_column(Boolean, default=True)
    is_online: Mapped[bool] = mapped_column(Boolean, default=True)
    state: Mapped[str] = mapped_column(String(50), default="idle")  # idle, processing, stopped, error
    state_reasons: Mapped[List[str]] = mapped_column(JSON, default=list)  # e.g. ["none"] or ["media-empty"]
    status_message: Mapped[Optional[str]] = mapped_column(String(255), default="Ready to print")
    paper_tray_status: Mapped[str] = mapped_column(String(50), default="ready")  # ready, low, empty
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now)

    print_jobs: Mapped[List["PrintJob"]] = relationship("PrintJob", back_populates="printer")

# 7. PRINT JOBS
class PrintJob(Base):
    __tablename__ = "print_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid_str)
    order_id: Mapped[str] = mapped_column(String(36), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    printer_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("printers.id", ondelete="SET NULL"), index=True)
    
    # Status: pending, claimed, spooling, submitted, printing, completed, failed, cancelled
    status: Mapped[str] = mapped_column(
        String(50), default="pending", nullable=False, index=True
    )
    cups_job_id: Mapped[Optional[int]] = mapped_column(Integer, index=True)
    print_file_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    total_pages: Mapped[int] = mapped_column(Integer, nullable=False)
    copies: Mapped[int] = mapped_column(Integer, default=1)
    
    # Retry / Fault handling
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, default=1)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    physical_completion_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Lifecycle timestamps
    claimed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    submitted_to_cups_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now)

    order: Mapped["Order"] = relationship("Order", back_populates="print_jobs")
    printer: Mapped[Optional["Printer"]] = relationship("Printer", back_populates="print_jobs")
    events: Mapped[List["PrintJobEvent"]] = relationship("PrintJobEvent", back_populates="print_job", cascade="all, delete-orphan")

# 8. PRINT JOB EVENTS
class PrintJobEvent(Base):
    __tablename__ = "print_job_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid_str)
    print_job_id: Mapped[str] = mapped_column(String(36), ForeignKey("print_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)  # claimed, submitted, completed, error
    message: Mapped[Optional[str]] = mapped_column(Text)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now)

    print_job: Mapped["PrintJob"] = relationship("PrintJob", back_populates="events")

# 9. QUEUE TOKENS
class QueueToken(Base):
    __tablename__ = "queue_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid_str)
    date_key: Mapped[date] = mapped_column(Date, default=date.today, nullable=False, index=True)
    current_sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    prefix: Mapped[str] = mapped_column(String(5), default="X", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now)

    __table_args__ = (UniqueConstraint("date_key", "prefix", name="uq_queue_token_day"),)

# 10. SECURITY EVENTS
class SecurityEvent(Base):
    __tablename__ = "security_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid_str)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)  # malware_detected, limit_exceeded, rate_limit
    severity: Mapped[str] = mapped_column(String(20), nullable=False)  # low, medium, high, critical
    ip_address: Mapped[Optional[str]] = mapped_column(String(50))
    user_agent: Mapped[Optional[str]] = mapped_column(Text)
    payload: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now, index=True)

# 11. SYSTEM SETTINGS
class SystemSetting(Base):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    value_type: Mapped[str] = mapped_column(String(20), default="string")  # string, int, float, bool, json
    description: Mapped[Optional[str]] = mapped_column(Text)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)  # Safe for customer frontend to read
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now)

# 12. AUDIT LOGS
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid_str)
    actor_id: Mapped[Optional[str]] = mapped_column(String(36))
    actor_type: Mapped[str] = mapped_column(String(50), nullable=False)  # customer, system, owner
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(36))
    details: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)
    ip_address: Mapped[Optional[str]] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=get_utc_now, index=True)
