/**
 * XeroxGo Frontend API Service
 * Communicates with local FastAPI backend on Raspberry Pi server.
 */

import {
  SystemSessionInfo,
  UploadedFileItem,
  PrintPreferences,
  CostEstimate,
  OrderTracking,
  QueueStatusResponse,
  PrinterCapabilities,
  PrinterStatusInfo,
  CollageConfig,
  DocumentPageItem,
  DocumentEditPayload,
  ImageEditPayload,
  PassportPhotoPayload
} from '../types';

const API_BASE = '/api';

async function parseErrorDetail(res: Response, fallback: string): Promise<string> {
  if (res.status === 511) {
    return 'Public tunnel requires verification (HTTP 511). Use the local Wi-Fi URL or complete the tunnel prompt.';
  }
  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    const err = await res.json().catch(() => null);
    if (err && typeof err.detail === 'string') return err.detail;
    if (err && Array.isArray(err.detail)) {
      return err.detail.map((d: any) => d.msg || JSON.stringify(d)).join('; ');
    }
  }
  return `${fallback} (HTTP ${res.status})`;
}

function normalizeUploadedFile(data: any): UploadedFileItem {
  return {
    id: data.id || data.file_id,
    original_filename: data.original_filename,
    file_type: data.file_type,
    file_size_bytes: data.file_size_bytes,
    page_count: data.page_count,
    thumbnail_url: data.thumbnail_url,
  };
}

function normalizeCollageConfig(config?: CollageConfig): any {
  if (!config) return undefined;
  return {
    ...config,
    pages: config.pages.map((p) => ({
      ...p,
      slots: p.slots.map((s) => ({
        ...s,
        custom_width_mm: s.custom_width_mm ?? s.width_mm ?? 85,
        custom_height_mm: s.custom_height_mm ?? s.height_mm ?? 80,
        lock_aspect_ratio: s.lock_aspect_ratio ?? s.aspect_ratio_locked ?? true,
      })),
    })),
  };
}

// 1. Session API
export async function getSession(sessionToken?: string, accessCode?: string): Promise<SystemSessionInfo> {
  const res = await fetch(`${API_BASE}/session`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_token: sessionToken, access_code: accessCode })
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, 'Failed to create or restore customer session'));
  return res.json();
}

// 2. Upload Document
export async function uploadDocument(
  file: File,
  sessionToken: string,
  onProgress?: (pct: number) => void
): Promise<UploadedFileItem> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('session_token', sessionToken);

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${API_BASE}/files/upload`);

    if (xhr.upload && onProgress) {
      xhr.upload.onprogress = (evt) => {
        if (evt.lengthComputable) {
          const pct = Math.round((evt.loaded / evt.total) * 100);
          onProgress(pct);
        }
      };
    }

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          const data = JSON.parse(xhr.responseText);
          resolve(normalizeUploadedFile(data));
        } catch {
          reject(new Error('Invalid response from server'));
        }
      } else {
        try {
          const err = JSON.parse(xhr.responseText);
          reject(new Error(err.detail || 'Upload failed'));
        } catch {
          reject(new Error(`Upload failed with status ${xhr.status}`));
        }
      }
    };

    xhr.onerror = () => reject(new Error('Local network error during upload'));
    xhr.send(formData);
  });
}

// 3. Delete Document
export async function deleteDocument(fileId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/files/${fileId}`, { method: 'DELETE' });
  if (!res.ok) throw new Error('Failed to delete file');
}

// 4. Convert / Transform Document
export async function convertDocument(
  fileId: string,
  pageRange: string = 'all',
  rotation: number = 0,
  customWidthMm?: number,
  customHeightMm?: number
): Promise<{ file_id: string; converted_pdf_url: string; page_count: number }> {
  const res = await fetch(`${API_BASE}/documents/convert`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      file_id: fileId,
      page_range: pageRange,
      rotation,
      custom_width_mm: customWidthMm,
      custom_height_mm: customHeightMm
    })
  });
  if (!res.ok) throw new Error('Document conversion failed');
  return res.json();
}

// 5. Generate Collage
export async function generateCollagePreview(
  config: CollageConfig
): Promise<{ preview_urls: string[]; total_pages: number; warnings: string[] }> {
  const res = await fetch(`${API_BASE}/collage/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(normalizeCollageConfig(config))
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, 'Collage generation failed'));
  }
  return res.json();
}

// 6. Generate Live Preview & Cost Calculation
export async function generateLivePreview(
  sessionToken: string,
  fileIds: string[],
  printMode: 'standard' | 'collage',
  settings: PrintPreferences,
  collageConfig?: CollageConfig
): Promise<CostEstimate> {
  const res = await fetch(`${API_BASE}/preview`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      session_token: sessionToken,
      file_ids: fileIds,
      print_mode: printMode,
      settings: {
        color_mode: settings.color_mode,
        paper_size: settings.paper_size,
        orientation: settings.orientation,
        copies: settings.copies,
        page_selection: settings.page_selection,
        page_range: settings.page_range,
        scaling: settings.scaling,
        custom_scale_percent: settings.custom_scale_percent,
        quality: settings.quality,
        collated: settings.collated
      },
      collage_config: normalizeCollageConfig(collageConfig),
      customer_notes: settings.customer_notes
    })
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, 'Failed to generate print preview'));
  }
  return res.json();
}

// 7. Submit Print Order (Automatically Queued!)
export async function submitPrintOrder(
  sessionToken: string,
  fileIds: string[],
  printMode: 'standard' | 'collage',
  settings: PrintPreferences,
  collageConfig?: CollageConfig
): Promise<{
  order_id: string;
  token_number: string;
  tracking_secret: string;
  status: string;
  queue_position: number;
  estimated_sheets: number;
  total_amount: number;
  estimated_wait_time_minutes: number;
  message: string;
}> {
  const res = await fetch(`${API_BASE}/print`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      session_token: sessionToken,
      file_ids: fileIds,
      print_mode: printMode,
      settings: {
        color_mode: settings.color_mode,
        paper_size: settings.paper_size,
        orientation: settings.orientation,
        copies: settings.copies,
        page_selection: settings.page_selection,
        page_range: settings.page_range,
        scaling: settings.scaling,
        custom_scale_percent: settings.custom_scale_percent,
        quality: settings.quality,
        collated: settings.collated
      },
      collage_config: normalizeCollageConfig(collageConfig),
      customer_notes: settings.customer_notes
    })
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, 'Print order submission failed'));
  }
  return res.json();
}

// 8. Order Status Tracking
export async function getOrderStatus(orderId: string, trackingSecret?: string): Promise<OrderTracking> {
  const url = trackingSecret
    ? `${API_BASE}/print/status/${orderId}?secret=${encodeURIComponent(trackingSecret)}`
    : `${API_BASE}/print/status/${orderId}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error('Order not found or access denied');
  return res.json();
}

// 9. Cancel Order
export async function cancelOrder(orderId: string, trackingSecret?: string): Promise<void> {
  const url = trackingSecret
    ? `${API_BASE}/print/cancel/${orderId}?secret=${encodeURIComponent(trackingSecret)}`
    : `${API_BASE}/print/cancel/${orderId}`;
  const res = await fetch(url, { method: 'POST' });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Cannot cancel order' }));
    throw new Error(err.detail || 'Cannot cancel order');
  }
}

// 10. Printer Status & Capabilities
export async function getPrinterStatus(): Promise<PrinterStatusInfo> {
  const res = await fetch(`${API_BASE}/printer/status`);
  if (!res.ok) throw new Error('Failed to read printer status');
  return res.json();
}

export async function getPrinterCapabilities(): Promise<PrinterCapabilities> {
  const res = await fetch(`${API_BASE}/printer/capabilities`);
  if (!res.ok) throw new Error('Failed to read printer capabilities');
  return res.json();
}

// 11. Queue Status (For TV Display & Customer Homepage)
export async function getQueueStatus(): Promise<QueueStatusResponse> {
  const res = await fetch(`${API_BASE}/queue/status`);
  if (!res.ok) throw new Error('Failed to read queue status');
  return res.json();
}

// 12. Visual Document Page Operations
export async function getDocumentPages(fileId: string): Promise<{ file_id: string; total_pages: number; pages: DocumentPageItem[] }> {
  const res = await fetch(`${API_BASE}/documents/${fileId}/pages`);
  if (!res.ok) throw new Error('Failed to load document pages');
  return res.json();
}

export async function editDocument(payload: DocumentEditPayload): Promise<{ file_id: string; converted_pdf_url: string; page_count: number; preview_url?: string }> {
  const res = await fetch(`${API_BASE}/documents/edit`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Document edit failed' }));
    throw new Error(err.detail || 'Document edit failed');
  }
  return res.json();
}

export async function mergeDocuments(sessionToken: string, fileIds: string[]): Promise<UploadedFileItem> {
  const res = await fetch(`${API_BASE}/documents/merge`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_token: sessionToken, file_ids: fileIds })
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, 'Merge documents failed'));
  }
  return normalizeUploadedFile(await res.json());
}

// 13. Mobile Image Editing & Passport Photos
export async function editImage(payload: ImageEditPayload): Promise<{ file_id: string; converted_pdf_url: string; page_count: number; preview_url?: string }> {
  const res = await fetch(`${API_BASE}/images/edit`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, 'Image edit failed'));
  }
  return res.json();
}

export async function generatePassportPhoto(payload: PassportPhotoPayload): Promise<{ file_id: string; converted_pdf_url: string; page_count: number; preview_url?: string }> {
  const res = await fetch(`${API_BASE}/images/passport`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, 'Passport photo generation failed'));
  }
  return res.json();
}

export async function duplicateImage(sessionToken: string, fileId: string): Promise<UploadedFileItem> {
  const res = await fetch(`${API_BASE}/images/duplicate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_token: sessionToken, file_id: fileId })
  });
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, 'Duplicate image failed'));
  }
  return normalizeUploadedFile(await res.json());
}
