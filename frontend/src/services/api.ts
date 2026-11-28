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
  CollageConfig
} from '../types';

const API_BASE = '/api';

// 1. Session API
export async function getSession(sessionToken?: string, accessCode?: string): Promise<SystemSessionInfo> {
  const res = await fetch(`${API_BASE}/session`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_token: sessionToken, access_code: accessCode })
  });
  if (!res.ok) throw new Error('Failed to create or restore customer session');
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
          resolve(data);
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
    body: JSON.stringify(config)
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Collage generation failed' }));
    throw new Error(err.detail || 'Collage generation failed');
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
      collage_config: collageConfig,
      customer_notes: settings.customer_notes
    })
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to generate print preview' }));
    throw new Error(err.detail || 'Failed to generate print preview');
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
      collage_config: collageConfig,
      customer_notes: settings.customer_notes
    })
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Print order submission failed' }));
    throw new Error(err.detail || 'Print order submission failed');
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
