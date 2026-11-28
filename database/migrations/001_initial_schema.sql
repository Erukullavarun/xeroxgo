-- XeroxGo - Database Schema
-- Production PostgreSQL / Supabase Schema

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. SHOPS
CREATE TABLE IF NOT EXISTS shops (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(100) UNIQUE NOT NULL,
    logo_url TEXT,
    phone VARCHAR(20),
    email VARCHAR(255),
    address TEXT,
    is_open BOOLEAN DEFAULT true,
    auto_print_enabled BOOLEAN DEFAULT false,
    max_pages_per_order INT DEFAULT 100,
    max_copies_per_order INT DEFAULT 20,
    max_file_size_mb INT DEFAULT 50,
    max_order_size_mb INT DEFAULT 200,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. PROFILES (Staff & Admin)
CREATE TABLE IF NOT EXISTS profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'staff', -- 'owner', 'manager', 'staff'
    is_active BOOLEAN DEFAULT true,
    mfa_enabled BOOLEAN DEFAULT false,
    mfa_secret VARCHAR(255),
    last_login_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 3. STAFF ROLES & PERMISSIONS
CREATE TABLE IF NOT EXISTS staff_roles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    role_name VARCHAR(50) NOT NULL,
    permissions JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(shop_id, role_name)
);

-- 4. CUSTOMER SESSIONS (No compulsory registration)
CREATE TABLE IF NOT EXISTS customer_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    session_token VARCHAR(255) UNIQUE NOT NULL,
    ip_hash VARCHAR(64),
    user_agent_hash VARCHAR(64),
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 5. PRICING RULES (Server-authoritative pricing)
CREATE TABLE IF NOT EXISTS pricing_rules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    paper_size VARCHAR(20) NOT NULL, -- 'A4', 'A3', 'A5', 'Letter', 'Legal'
    is_color BOOLEAN NOT NULL DEFAULT false,
    is_duplex BOOLEAN NOT NULL DEFAULT false,
    price_per_page NUMERIC(10, 2) NOT NULL,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(shop_id, paper_size, is_color, is_duplex)
);

-- 6. SHOP SETTINGS
CREATE TABLE IF NOT EXISTS shop_settings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID UNIQUE NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    file_retention_hours INT DEFAULT 24,
    abandoned_upload_hours INT DEFAULT 1,
    allow_collage_printing BOOLEAN DEFAULT true,
    default_paper_size VARCHAR(20) DEFAULT 'A4',
    sound_notification_enabled BOOLEAN DEFAULT true,
    announcement_text TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 7. QUEUE TOKENS (Per-day sequence generator)
CREATE TABLE IF NOT EXISTS queue_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    date_key DATE NOT NULL DEFAULT CURRENT_DATE,
    current_sequence INT NOT NULL DEFAULT 0,
    prefix VARCHAR(5) DEFAULT 'X',
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(shop_id, date_key, prefix)
);

-- 8. ORDERS
CREATE TABLE IF NOT EXISTS orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    session_id UUID REFERENCES customer_sessions(id) ON DELETE SET NULL,
    token_number VARCHAR(20) NOT NULL,
    tracking_secret VARCHAR(64) NOT NULL,
    idempotency_key VARCHAR(128) UNIQUE,
    status VARCHAR(50) NOT NULL DEFAULT 'processing',
    -- 'processing', 'awaiting_approval', 'queued', 'printing', 'ready_for_collection', 'collected', 'failed', 'cancelled'
    print_mode VARCHAR(20) NOT NULL DEFAULT 'standard', -- 'standard', 'collage'
    total_pages INT NOT NULL DEFAULT 0,
    total_impressions INT NOT NULL DEFAULT 0,
    estimated_sheets INT NOT NULL DEFAULT 0,
    total_amount NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    customer_notes TEXT,
    rejection_reason TEXT,
    failure_reason TEXT,
    files_deleted BOOLEAN DEFAULT false,
    files_deleted_at TIMESTAMPTZ,
    approved_by UUID REFERENCES profiles(id),
    approved_at TIMESTAMPTZ,
    ready_at TIMESTAMPTZ,
    collected_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 9. ORDER FILES
CREATE TABLE IF NOT EXISTS order_files (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    original_filename VARCHAR(255) NOT NULL,
    stored_filename VARCHAR(255) NOT NULL,
    storage_path TEXT NOT NULL,
    converted_storage_path TEXT,
    file_type VARCHAR(50) NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    file_size_bytes BIGINT NOT NULL,
    sha256_hash VARCHAR(64) NOT NULL,
    page_count INT NOT NULL DEFAULT 1,
    is_converted BOOLEAN DEFAULT false,
    sort_order INT NOT NULL DEFAULT 0,
    is_deleted BOOLEAN DEFAULT false,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 10. PRINT SETTINGS
CREATE TABLE IF NOT EXISTS print_settings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID UNIQUE NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    is_color BOOLEAN NOT NULL DEFAULT false,
    paper_size VARCHAR(20) NOT NULL DEFAULT 'A4',
    orientation VARCHAR(20) NOT NULL DEFAULT 'portrait', -- 'portrait', 'landscape'
    duplex_mode VARCHAR(20) NOT NULL DEFAULT 'single', -- 'single', 'long_edge', 'short_edge'
    copies INT NOT NULL DEFAULT 1,
    page_range VARCHAR(100) DEFAULT 'all',
    scaling VARCHAR(20) DEFAULT 'fit', -- 'fit', 'actual', 'custom'
    custom_scale_percent INT DEFAULT 100,
    quality VARCHAR(20) DEFAULT 'normal', -- 'draft', 'normal', 'high'
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 11. COLLAGE LAYOUTS (Mandatory 2x3 max 6 images per page)
CREATE TABLE IF NOT EXISTS collage_layouts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    page_number INT NOT NULL,
    slot_index INT NOT NULL CHECK (slot_index >= 0 AND slot_index <= 5),
    order_file_id UUID NOT NULL REFERENCES order_files(id) ON DELETE CASCADE,
    crop_data JSONB DEFAULT '{"x": 0, "y": 0, "width": 100, "height": 100, "zoom": 1}'::jsonb,
    rotation INT DEFAULT 0 CHECK (rotation IN (0, 90, 180, 270)),
    fit_mode VARCHAR(20) DEFAULT 'fit', -- 'fit', 'fill'
    aspect_ratio NUMERIC(5, 3),
    spacing_mm INT DEFAULT 4,
    margin_mm INT DEFAULT 10,
    border_enabled BOOLEAN DEFAULT false,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 12. PRINTERS
CREATE TABLE IF NOT EXISTS printers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    driver_name VARCHAR(255),
    port_name VARCHAR(100),
    connection_type VARCHAR(50) DEFAULT 'usb', -- 'usb', 'wifi', 'lan', 'shared'
    is_color BOOLEAN DEFAULT false,
    is_duplex BOOLEAN DEFAULT false,
    supported_paper_sizes JSONB DEFAULT '["A4", "A3", "A5", "Letter", "Legal"]'::jsonb,
    is_default BOOLEAN DEFAULT false,
    is_online BOOLEAN DEFAULT true,
    status_message VARCHAR(255),
    last_seen_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 13. PRINTER AGENTS (Windows Local Print Agent)
CREATE TABLE IF NOT EXISTS printer_agents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    agent_name VARCHAR(100) NOT NULL,
    machine_name VARCHAR(100),
    api_key_hash VARCHAR(128) NOT NULL UNIQUE,
    last_heartbeat_at TIMESTAMPTZ DEFAULT NOW(),
    ip_address VARCHAR(50),
    version VARCHAR(50),
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 14. PRINT JOBS
CREATE TABLE IF NOT EXISTS print_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    printer_id UUID REFERENCES printers(id) ON DELETE SET NULL,
    agent_id UUID REFERENCES printer_agents(id) ON DELETE SET NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    -- 'pending', 'claimed', 'downloading', 'spooling', 'printed', 'failed', 'cancelled'
    spooler_job_id INT,
    print_file_path TEXT NOT NULL,
    file_sha256 VARCHAR(64) NOT NULL,
    total_pages INT NOT NULL,
    copies INT NOT NULL DEFAULT 1,
    retry_count INT DEFAULT 0,
    max_retries INT DEFAULT 3,
    error_message TEXT,
    claimed_at TIMESTAMPTZ,
    spooled_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 15. PRINT JOB EVENTS
CREATE TABLE IF NOT EXISTS print_job_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    print_job_id UUID NOT NULL REFERENCES print_jobs(id) ON DELETE CASCADE,
    event_type VARCHAR(50) NOT NULL,
    message TEXT,
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 16. AUDIT LOGS
CREATE TABLE IF NOT EXISTS audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    actor_id UUID,
    actor_type VARCHAR(50) NOT NULL, -- 'staff', 'system', 'agent'
    action VARCHAR(100) NOT NULL,
    entity_type VARCHAR(50) NOT NULL,
    entity_id UUID,
    details JSONB,
    ip_address VARCHAR(50),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 17. SECURITY EVENTS
CREATE TABLE IF NOT EXISTS security_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id UUID REFERENCES shops(id) ON DELETE SET NULL,
    event_type VARCHAR(100) NOT NULL,
    severity VARCHAR(20) NOT NULL, -- 'low', 'medium', 'high', 'critical'
    ip_address VARCHAR(50),
    user_agent TEXT,
    payload JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- INDEXES FOR PERFORMANCE
CREATE INDEX IF NOT EXISTS idx_orders_shop_status ON orders(shop_id, status);
CREATE INDEX IF NOT EXISTS idx_orders_token ON orders(shop_id, token_number);
CREATE INDEX IF NOT EXISTS idx_orders_tracking ON orders(tracking_secret);
CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(shop_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_order_files_order ON order_files(order_id);
CREATE INDEX IF NOT EXISTS idx_print_jobs_agent_status ON print_jobs(agent_id, status);
CREATE INDEX IF NOT EXISTS idx_print_jobs_order ON print_jobs(order_id);
CREATE INDEX IF NOT EXISTS idx_pricing_rules_lookup ON pricing_rules(shop_id, paper_size, is_color, is_duplex);
CREATE INDEX IF NOT EXISTS idx_customer_sessions_token ON customer_sessions(session_token);
CREATE INDEX IF NOT EXISTS idx_audit_logs_shop ON audit_logs(shop_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_security_events_type ON security_events(event_type, created_at DESC);
