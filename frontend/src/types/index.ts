/**
 * XeroxGo TypeScript Type Definitions
 * Tailored for offline HP Smart Tank 585 self-service operation.
 */

export type SupportedPaperSize = 'A4' | 'A6' | 'B5' | 'Letter' | 'Legal' | '4x6 Photo';
export type Orientation = 'portrait' | 'landscape' | 'auto';
export type ColorMode = 'monochrome' | 'grayscale' | 'color';
export type PrintQuality = 'draft' | 'normal' | 'high';
export type PrintMode = 'standard' | 'collage' | 'passport';

export type OrderStatus =
  | 'queued'
  | 'printing'
  | 'completed'
  | 'failed'
  | 'cancelled';

export interface SystemSessionInfo {
  session_id: string;
  session_token: string;
  active_orders_count: number;
  expires_at: string;
  shop_name: string;
  tagline: string;
  auto_print_enabled: boolean;
  server_ip: string;
  wifi_ssid: string;
  pricing: {
    bw: number;
    color: number;
  };
  limits: {
    max_file_size_mb: number;
    max_order_size_mb: number;
    max_sheets: number;
    max_copies: number;
  };
  printer_status: string;
}

export interface UploadedFileItem {
  id: string;
  original_filename: string;
  file_type: string;
  file_size_bytes: number;
  page_count: number;
  thumbnail_url: string;
  uploadProgress?: number;
}

export interface PrintPreferences {
  color_mode: ColorMode;
  paper_size: SupportedPaperSize;
  orientation: Orientation;
  copies: number;
  page_selection: 'all' | 'range' | 'odd' | 'even';
  page_range: string;
  scaling: 'fit' | 'actual' | 'custom';
  custom_scale_percent: number;
  quality: PrintQuality;
  collated: boolean;
  customer_notes?: string;
}

export interface CollageCropData {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface CollageSlot {
  slot_index: number; // 0 to 5 (strictly max 6 per page)
  order_file_id: string;
  crop?: CollageCropData;
  rotation: number;
  fit_mode: 'fit' | 'fill' | 'custom_size';
  custom_width_mm?: number;
  custom_height_mm?: number;
  width_mm?: number;
  height_mm?: number;
  aspect_ratio_locked?: boolean;
  unit?: 'mm' | 'cm' | 'in';
  preset_name?: string;
  preset?: string;
  lock_aspect_ratio?: boolean;
  offset_x_mm?: number;
  offset_y_mm?: number;
  dpi_warning?: boolean;
}

export interface CollagePage {
  page_number: number;
  slots: CollageSlot[];
}

export interface CollageConfig {
  pages: CollagePage[];
  spacing_mm: number;
  margin_mm: number;
  border_enabled: boolean;
}

export interface CostEstimate {
  preview_url: string;
  preview_pages?: string[];
  paper_dimensions?: string;
  total_pages: number;
  estimated_sheets: number;
  copies: number;
  total_amount: number;
  color_mode: string;
  paper_size: string;
  quality?: string;
  orientation?: string;
}

export interface DocumentPageItem {
  page_index: number;
  width_pt: number;
  height_pt: number;
  rotation: number;
  thumbnail_url: string;
}

export interface DocumentEditPayload {
  file_id: string;
  action?: string;
  page_order?: number[];
  delete_pages?: number[];
  page_rotations?: Record<string, number>;
  rotation?: number;
  extract_pages?: number[];
  page_range?: string;
  orientation?: string;
  margin_mm?: number;
  scaling?: string;
  scale_percent?: number;
}

export interface ImageEditPayload {
  file_id: string;
  custom_width_mm?: number;
  custom_height_mm?: number;
  unit?: 'mm' | 'cm' | 'in';
  crop?: CollageCropData;
  rotation?: number;
  brightness?: number;
  contrast?: number;
  grayscale?: boolean;
  border_width_mm?: number;
  border_color?: string;
  fit_mode?: string;
}

export interface PassportPhotoPayload {
  file_id: string;
  preset: '35x45' | '2x2' | 'custom';
  custom_width_mm?: number;
  custom_height_mm?: number;
  copies_count: number;
  crop?: CollageCropData;
  rotation?: number;
  brightness?: number;
  contrast?: number;
  grayscale?: boolean;
  show_cut_guides?: boolean;
}

export interface OrderTracking {
  order_id: string;
  token_number: string;
  tracking_secret?: string;
  status: OrderStatus;
  queue_position: number;
  total_pages: number;
  estimated_sheets: number;
  total_amount: number;
  copies: number;
  color_mode: string;
  created_at: string;
  started_printing_at?: string;
  completed_at?: string;
  estimated_wait_time_minutes: number;
  can_cancel: boolean;
  status_message: string;
}

export interface QueueItem {
  token_number: string;
  status: string;
  total_pages: number;
  queued_at: string;
}

export interface QueueStatusResponse {
  active_queue_length: number;
  estimated_wait_time_minutes: number;
  currently_printing_token?: string;
  items: QueueItem[];
}

export interface SystemHealthResponse {
  status: string;
  cpu_percent: number;
  ram_used_mb: number;
  ram_total_mb: number;
  storage_free_mb: number;
  database_ok: boolean;
  printer_online: boolean;
  active_jobs: number;
}

export interface PrinterCapabilities {
  name: string;
  model: string;
  color_modes: string[];
  paper_sizes: string[];
  quality_options: string[];
  supports_duplex: boolean;
  default_paper_size: string;
  default_color_mode: string;
}

export interface PrinterStatusInfo {
  name: string;
  is_online: boolean;
  state: string;
  state_reasons: string[];
  status_message: string;
  is_accepting_jobs: boolean;
  active_jobs_count: number;
  paper_tray_status: string;
}
