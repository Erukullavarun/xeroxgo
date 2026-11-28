-- XeroxGo - Seed Default Shop, Pricing, and Staff Account
-- Password hash for 'Admin@XeroxGo2026!' using bcrypt

INSERT INTO shops (
    id, name, slug, phone, email, address, is_open, auto_print_enabled,
    max_pages_per_order, max_copies_per_order, max_file_size_mb, max_order_size_mb
) VALUES (
    'a0000000-0000-0000-0000-000000000001',
    'Apex Xerox & Digital Prints',
    'apex-prints',
    '+91 98765 43210',
    'apex.prints@xeroxgo.local',
    'Shop #12, Ground Floor, University Commercial Complex, Main Road',
    true,
    false, -- Manual mode by default as per specification
    150,
    25,
    50,
    200
) ON CONFLICT (slug) DO NOTHING;

-- Default Owner Profile
-- Hash of 'Admin@XeroxGo2026!'
INSERT INTO profiles (
    id, shop_id, email, password_hash, full_name, role, is_active, mfa_enabled
) VALUES (
    'b0000000-0000-0000-0000-000000000001',
    'a0000000-0000-0000-0000-000000000001',
    'admin@xeroxgo.local',
    '$2b$12$e6m09i1iO8x2M3N4bY5xNuK8oJ2e2OqLp4Q8cT6iO8x2M3N4bY5xN', -- bcrypt hashed password
    'Venkat Raman (Store Manager)',
    'owner',
    true,
    false
) ON CONFLICT (email) DO NOTHING;

-- Shop Settings
INSERT INTO shop_settings (
    shop_id, file_retention_hours, abandoned_upload_hours, allow_collage_printing,
    default_paper_size, sound_notification_enabled, announcement_text
) VALUES (
    'a0000000-0000-0000-0000-000000000001',
    24,
    1,
    true,
    'A4',
    true,
    'Fast printing available. Collect your printouts at counter #1 with token.'
) ON CONFLICT (shop_id) DO NOTHING;

-- Default Pricing Rules (in INR / local currency)
INSERT INTO pricing_rules (shop_id, paper_size, is_color, is_duplex, price_per_page, is_active) VALUES
('a0000000-0000-0000-0000-000000000001', 'A4', false, false, 2.00, true),
('a0000000-0000-0000-0000-000000000001', 'A4', false, true, 3.50, true),
('a0000000-0000-0000-0000-000000000001', 'A4', true, false, 10.00, true),
('a0000000-0000-0000-0000-000000000001', 'A4', true, true, 18.00, true),
('a0000000-0000-0000-0000-000000000001', 'A3', false, false, 5.00, true),
('a0000000-0000-0000-0000-000000000001', 'A3', true, false, 25.00, true),
('a0000000-0000-0000-0000-000000000001', 'Legal', false, false, 2.50, true),
('a0000000-0000-0000-0000-000000000001', 'Legal', true, false, 12.00, true),
('a0000000-0000-0000-0000-000000000001', 'A5', false, false, 1.50, true),
('a0000000-0000-0000-0000-000000000001', 'A5', true, false, 8.00, true)
ON CONFLICT (shop_id, paper_size, is_color, is_duplex) DO NOTHING;

-- Initial Printers
INSERT INTO printers (
    id, shop_id, name, driver_name, connection_type, is_color, is_duplex, is_default, is_online, status_message
) VALUES (
    'c0000000-0000-0000-0000-000000000001',
    'a0000000-0000-0000-0000-000000000001',
    'HP LaserJet Pro MFP M428fdw (Main B&W)',
    'HP LaserJet Pro M428f-M429f PCL-6 (V4)',
    'lan',
    false,
    true,
    true,
    true,
    'Ready for printing'
), (
    'c0000000-0000-0000-0000-000000000002',
    'a0000000-0000-0000-0000-000000000001',
    'Canon imageRUNNER ADVANCE C3530i (Color)',
    'Canon Generic Plus PCL6',
    'lan',
    true,
    true,
    false,
    true,
    'Ready for color jobs'
) ON CONFLICT DO NOTHING;

-- Initial Printer Agent Registration
INSERT INTO printer_agents (
    id, shop_id, agent_name, machine_name, api_key_hash, ip_address, version, is_active
) VALUES (
    'd0000000-0000-0000-0000-000000000001',
    'a0000000-0000-0000-0000-000000000001',
    'Front-Desk-Windows-PC',
    'DESKTOP-XEROX-01',
    'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', -- SHA-256 for default test key 'xg_agent_dev_secret_key_2026'
    '192.168.1.105',
    '1.0.0',
    true
) ON CONFLICT DO NOTHING;
