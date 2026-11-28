-- XeroxGo - Row Level Security (RLS) Policies
-- Shop Tenancy Isolation & Role-Based Access Control

ALTER TABLE shops ENABLE ROW LEVEL SECURITY;
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE staff_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE customer_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE pricing_rules ENABLE ROW LEVEL SECURITY;
ALTER TABLE shop_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE queue_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE print_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE collage_layouts ENABLE ROW LEVEL SECURITY;
ALTER TABLE printers ENABLE ROW LEVEL SECURITY;
ALTER TABLE printer_agents ENABLE ROW LEVEL SECURITY;
ALTER TABLE print_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE print_job_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE security_events ENABLE ROW LEVEL SECURITY;

-- Helper functions for claims/auth context
CREATE OR REPLACE FUNCTION current_user_shop_id() RETURNS UUID AS $$
    SELECT NULLIF(current_setting('app.current_shop_id', true), '')::UUID;
$$ LANGUAGE SQL STABLE;

CREATE OR REPLACE FUNCTION current_user_role() RETURNS TEXT AS $$
    SELECT NULLIF(current_setting('app.current_user_role', true), '')::TEXT;
$$ LANGUAGE SQL STABLE;

-- 1. SHOPS POLICIES
CREATE POLICY shop_isolation_select ON shops
    FOR SELECT USING (
        id = current_user_shop_id() OR current_user_shop_id() IS NULL
    );

CREATE POLICY shop_isolation_update ON shops
    FOR UPDATE USING (
        id = current_user_shop_id() AND current_user_role() = 'owner'
    );

-- 2. PROFILES POLICIES
CREATE POLICY profiles_shop_isolation ON profiles
    FOR ALL USING (
        shop_id = current_user_shop_id()
    );

-- 3. PRICING RULES (Staff can read/manage; public can read active prices)
CREATE POLICY pricing_read_active ON pricing_rules
    FOR SELECT USING (
        is_active = true AND (shop_id = current_user_shop_id() OR current_user_shop_id() IS NULL)
    );

CREATE POLICY pricing_staff_manage ON pricing_rules
    FOR ALL USING (
        shop_id = current_user_shop_id() AND current_user_role() IN ('owner', 'manager')
    );

-- 4. ORDERS POLICIES
-- Staff can access orders for their shop
CREATE POLICY orders_staff_access ON orders
    FOR ALL USING (
        shop_id = current_user_shop_id()
    );

-- Public / Customers can query order by tracking_secret
CREATE POLICY orders_customer_tracking ON orders
    FOR SELECT USING (
        tracking_secret = NULLIF(current_setting('app.tracking_secret', true), '')
    );

-- Public TV display can query token status without sensitive data
CREATE POLICY orders_tv_display ON orders
    FOR SELECT USING (
        shop_id = current_user_shop_id() AND status IN ('queued', 'printing', 'ready_for_collection')
    );

-- 5. ORDER FILES POLICIES
-- Staff can access files for their shop orders
CREATE POLICY order_files_staff_access ON order_files
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM orders
            WHERE orders.id = order_files.order_id
            AND orders.shop_id = current_user_shop_id()
        )
    );

-- Customer can access files only if tracking secret matches
CREATE POLICY order_files_customer_access ON order_files
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM orders
            WHERE orders.id = order_files.order_id
            AND orders.tracking_secret = NULLIF(current_setting('app.tracking_secret', true), '')
        )
    );

-- 6. PRINTERS & PRINTER AGENTS POLICIES
CREATE POLICY printers_shop_isolation ON printers
    FOR ALL USING (
        shop_id = current_user_shop_id()
    );

CREATE POLICY printer_agents_isolation ON printer_agents
    FOR ALL USING (
        shop_id = current_user_shop_id()
    );

-- 7. PRINT JOBS POLICIES
CREATE POLICY print_jobs_shop_isolation ON print_jobs
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM orders
            WHERE orders.id = print_jobs.order_id
            AND orders.shop_id = current_user_shop_id()
        )
    );

-- 8. AUDIT LOGS (Read-only for staff, append-only)
CREATE POLICY audit_logs_read ON audit_logs
    FOR SELECT USING (
        shop_id = current_user_shop_id() AND current_user_role() IN ('owner', 'manager')
    );

CREATE POLICY audit_logs_insert ON audit_logs
    FOR INSERT WITH CHECK (
        shop_id = current_user_shop_id() OR current_user_shop_id() IS NULL
    );
