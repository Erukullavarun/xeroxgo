import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  FileText, Image as ImageIcon, LayoutGrid, Search, ArrowLeft,
  Printer, Check, AlertCircle, RefreshCw, HelpCircle, Wifi, ExternalLink
} from 'lucide-react';
import {
  SystemSessionInfo, UploadedFileItem, PrintPreferences, CostEstimate,
  CollageConfig, PrinterStatusInfo, OrderTracking
} from '../types';
import { Language, translations } from '../utils/translations';
import { AppHeader } from '../components/AppHeader';
import { UploadZone } from '../components/UploadZone';
import { FileList } from '../components/FileList';
import { PrintSettings } from '../components/PrintSettings';
import { CollageEditor } from '../components/CollageEditor';
import { ImageResizeEditor } from '../components/ImageResizeEditor';
import { LivePrintPreviewModal } from '../components/LivePrintPreviewModal';
import { BottomActionBar } from '../components/BottomActionBar';
import { TokenDisplay } from '../components/TokenDisplay';
import { DocumentScanner } from '../components/DocumentScanner';
import {
  getSession, uploadDocument, deleteDocument, generateLivePreview,
  submitPrintOrder, getQueueStatus, getPrinterStatus, getOrderStatus, cancelOrder, editImage
} from '../services/api';

export const CustomerUploadPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  // Language state
  const [lang, setLang] = useState<Language>('en');
  const t = translations[lang];

  // Session & hardware telemetry
  const [session, setSession] = useState<SystemSessionInfo | null>(null);
  const [printerStatus, setPrinterStatus] = useState<PrinterStatusInfo | null>(null);
  const [activeQueueLength, setActiveQueueLength] = useState<number>(0);
  const [isServerDisconnected, setIsServerDisconnected] = useState<boolean>(false);

  // Workflow view mode: 'home' | 'documents' | 'photos' | 'collage'
  const [activeWorkflow, setActiveWorkflow] = useState<'home' | 'documents' | 'photos' | 'collage'>('home');

  // Uploaded files
  const [files, setFiles] = useState<UploadedFileItem[]>([]);
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [uploadProgress, setUploadProgress] = useState<number | undefined>(undefined);
  const [uploadError, setUploadError] = useState<string | null>(null);

  // Modals
  const [showScanner, setShowScanner] = useState<boolean>(false);
  const [editingFileId, setEditingFileId] = useState<string | null>(null);
  const [showPreviewModal, setShowPreviewModal] = useState<boolean>(false);
  const [isPreviewLoading, setIsPreviewLoading] = useState<boolean>(false);
  const [previewEstimate, setPreviewEstimate] = useState<CostEstimate | null>(null);

  // Active Submitted Order Tracking State
  const [activeOrder, setActiveOrder] = useState<OrderTracking | null>(null);
  const [isCancellingOrder, setIsCancellingOrder] = useState<boolean>(false);

  // Track Token input on homepage
  const [trackTokenInput, setTrackTokenInput] = useState<string>('');
  const [trackError, setTrackError] = useState<string | null>(null);
  const [isTrackSearching, setIsTrackSearching] = useState<boolean>(false);

  // 6-Image Collage Configuration (Mandatory 2x3 layout)
  const [collageConfig, setCollageConfig] = useState<CollageConfig>({
    pages: [],
    spacing_mm: 4,
    margin_mm: 10,
    border_enabled: false,
  });

  // Printing Settings (HP Smart Tank 585 defaults)
  const [preferences, setPreferences] = useState<PrintPreferences>({
    color_mode: 'monochrome',
    paper_size: 'A4',
    orientation: 'portrait',
    copies: 1,
    page_selection: 'all',
    page_range: 'all',
    scaling: 'fit',
    custom_scale_percent: 100,
    quality: 'normal',
    collated: true,
    customer_notes: '',
  });

  // Submission state
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const sessionInitializedRef = useRef<boolean>(false);

  // 1. Initial Telemetry & Session Fetch (create session once, poll printer/queue)
  const pollPrinterAndQueue = async () => {
    try {
      const [pStat, qStat] = await Promise.all([
        getPrinterStatus(),
        getQueueStatus().catch(() => ({ active_queue_length: 0 }))
      ]);
      setPrinterStatus(pStat);
      setActiveQueueLength(qStat.active_queue_length);
      setIsServerDisconnected(false);
    } catch {
      setIsServerDisconnected(true);
    }
  };

  useEffect(() => {
    let active = true;
    const initSession = async () => {
      if (sessionInitializedRef.current) return;
      sessionInitializedRef.current = true;
      try {
        const savedToken = localStorage.getItem('xeroxgo_session_token') || undefined;
        const sess = await getSession(savedToken);
        if (!active) return;
        setSession(sess);
        localStorage.setItem('xeroxgo_session_token', sess.session_token);
        await pollPrinterAndQueue();
      } catch {
        sessionInitializedRef.current = false;
        if (active) setIsServerDisconnected(true);
      }
    };

    initSession();
    const interval = setInterval(() => {
      if (!sessionInitializedRef.current) {
        initSession();
      } else {
        pollPrinterAndQueue();
      }
    }, 8000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, []);

  // Poll order tracking if active order is present
  useEffect(() => {
    if (!activeOrder || activeOrder.status === 'completed' || activeOrder.status === 'cancelled') return;
    const interval = setInterval(async () => {
      try {
        const updated = await getOrderStatus(activeOrder.order_id, activeOrder.tracking_secret);
        setActiveOrder(updated);
      } catch {
        // Keep existing on transient network drop
      }
    }, 3500);
    return () => clearInterval(interval);
  }, [activeOrder]);

  // Handle Multi-file Upload
  const handleFilesSelected = async (selectedFiles: FileList | null) => {
    if (!selectedFiles || selectedFiles.length === 0 || !session) return;
    setIsUploading(true);
    setUploadProgress(10);
    setUploadError(null);

    const newUploaded: UploadedFileItem[] = [];

    for (let i = 0; i < selectedFiles.length; i++) {
      const f = selectedFiles[i];
      try {
        setUploadProgress(Math.round(((i + 0.5) / selectedFiles.length) * 100));
        const item = await uploadDocument(f, session.session_token);
        newUploaded.push(item);
      } catch (err: any) {
        setUploadError(err.message || `Failed to process ${f.name}`);
      }
    }

    setUploadProgress(100);
    setTimeout(() => {
      setIsUploading(false);
      setUploadProgress(undefined);
    }, 300);

    if (newUploaded.length > 0) {
      setFiles((prev) => [...prev, ...newUploaded]);
      if (activeWorkflow === 'home') {
        const hasDocs = newUploaded.some((f) => ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt'].includes(f.file_type));
        setActiveWorkflow(hasDocs ? 'documents' : 'photos');
      }
    }
  };

  const handleRemoveFile = async (fileId: string) => {
    try {
      await deleteDocument(fileId);
    } catch {
      // Ignore cleanup error
    }
    setFiles((prev) => prev.filter((f) => f.id !== fileId));
  };

  // Open Live Print Preview
  const handleOpenPreview = async () => {
    if (!session) {
      setSubmitError('Session not ready. Check connection to XeroxGo server.');
      return;
    }
    const fileIds = files.map((f) => f.id).filter(Boolean);
    if (fileIds.length === 0) {
      setSubmitError('Please upload at least one valid file first.');
      return;
    }
    setIsPreviewLoading(true);
    setSubmitError(null);

    try {
      const estimate = await generateLivePreview(
        session.session_token,
        fileIds,
        activeWorkflow === 'collage' ? 'collage' : 'standard',
        preferences,
        activeWorkflow === 'collage' ? collageConfig : undefined
      );
      setPreviewEstimate(estimate);
      setShowPreviewModal(true);
    } catch (err: any) {
      setSubmitError(err.message || 'Failed to generate print preview.');
    } finally {
      setIsPreviewLoading(false);
    }
  };

  // Confirm and Submit Order (Strictly Zero Admin Approval Required)
  const handleConfirmPrint = async () => {
    if (!session) {
      setSubmitError('Session expired. Refreshing connection...');
      return;
    }
    const fileIds = files.map((f) => f.id).filter(Boolean);
    if (fileIds.length === 0) return;
    setIsSubmitting(true);
    setSubmitError(null);

    try {
      const res = await submitPrintOrder(
        session.session_token,
        fileIds,
        activeWorkflow === 'collage' ? 'collage' : 'standard',
        preferences,
        activeWorkflow === 'collage' ? collageConfig : undefined
      );

      setShowPreviewModal(false);
      const trackingData = await getOrderStatus(res.order_id, res.tracking_secret).catch(() => ({
        order_id: res.order_id,
        token_number: res.token_number,
        tracking_secret: res.tracking_secret,
        status: (res.status as any) || 'queued',
        queue_position: res.queue_position,
        total_pages: totalPages,
        estimated_sheets: res.estimated_sheets,
        total_amount: res.total_amount,
        copies: preferences.copies,
        color_mode: preferences.color_mode,
        created_at: new Date().toISOString(),
        estimated_wait_time_minutes: res.estimated_wait_time_minutes,
        can_cancel: true,
        status_message: res.message,
      }));
      setActiveOrder(trackingData);
      setFiles([]);
    } catch (err: any) {
      setSubmitError(err.message || 'Failed to submit print order to HP Smart Tank 585.');
    } finally {
      setIsSubmitting(false);
    }
  };

  // Cancel order in queue
  const handleCancelActiveOrder = async () => {
    if (!activeOrder) return;
    setIsCancellingOrder(true);
    try {
      await cancelOrder(activeOrder.order_id, activeOrder.tracking_secret);
      setActiveOrder({
        ...activeOrder,
        status: 'cancelled',
        status_message: 'Print order was cancelled by customer.',
      });
    } catch (err: any) {
      alert(err.message || 'Could not cancel order.');
    } finally {
      setIsCancellingOrder(false);
    }
  };

  // Token Tracking search
  const handleSearchToken = async (e: React.FormEvent) => {
    e.preventDefault();
    const token = trackTokenInput.trim().toUpperCase();
    if (!token) return;
    setIsTrackSearching(true);
    setTrackError(null);

    try {
      // Direct navigation if user has order
      navigate(`/track/${token}`);
    } catch {
      setTrackError('Order not found. Please check your token number.');
    } finally {
      setIsTrackSearching(false);
    }
  };

  // Reset to print another document
  const handlePrintAnother = () => {
    setActiveOrder(null);
    setFiles([]);
    setActiveWorkflow('home');
  };

  const totalPages = activeWorkflow === 'collage'
    ? Math.max(1, Math.ceil(files.length / 6))
    : files.reduce((acc, f) => acc + (f.page_count || 1), 0);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col font-sans">
      {/* 1. Unslop Header */}
      <AppHeader
        printerStatus={printerStatus}
        activeQueueLength={activeQueueLength}
        currentLang={lang}
        onLanguageChange={setLang}
      />

      {/* Disconnection Banner (if offline server unreachable) */}
      {isServerDisconnected && (
        <div className="bg-amber-500 text-white px-4 py-2 text-xs font-medium text-center flex items-center justify-center gap-2">
          <AlertCircle className="w-4 h-4" />
          <span>{t.reconnectingServer}</span>
        </div>
      )}

      {/* 2. Main Content Container */}
      <main className="flex-1 max-w-4xl w-full mx-auto px-4 sm:px-6 py-6 sm:py-8 flex flex-col">
        {/* If Active Order Submitted: Show Clean Token Display */}
        {activeOrder ? (
          <div className="flex-1 flex items-center justify-center py-6">
            <TokenDisplay
              tracking={activeOrder}
              onCancelOrder={handleCancelActiveOrder}
              isCancelling={isCancellingOrder}
              onPrintAnother={handlePrintAnother}
            />
          </div>
        ) : activeWorkflow === 'home' && files.length === 0 ? (
          /* ======================================================== */
          /* STAGE 1: CUSTOMER HOMEPAGE (Anti-AI Unslop Design)      */
          /* Direct printing application without marketing fluff      */
          /* ======================================================== */
          <div className="flex flex-col max-w-2xl mx-auto w-full">
            {/* Heading */}
            <div className="mb-6">
              <h1 className="text-2xl sm:text-[26px] font-bold text-slate-900 tracking-tight mb-1">
                {t.whatToPrint}
              </h1>
              <p className="text-sm text-slate-500">
                HP Smart Tank 585 • No registration required • Prints automatically
              </p>
            </div>

            {/* 3 Primary Action Options (Clean, compact, vertical) */}
            <div className="flex flex-col gap-3 mb-8">
              {/* Option 1: Print Documents */}
              <button
                type="button"
                onClick={() => setActiveWorkflow('documents')}
                className="flex items-center gap-4 p-4 rounded-xl bg-white border border-slate-200 hover:border-blue-600 hover:shadow-xs transition-all text-left group"
              >
                <div className="w-12 h-12 rounded-xl bg-blue-50 text-blue-700 flex items-center justify-center flex-shrink-0 group-hover:bg-blue-700 group-hover:text-white transition-colors">
                  <FileText className="w-6 h-6" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="text-base font-semibold text-slate-900 group-hover:text-blue-700 transition-colors">
                    {t.printDocsOption}
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    {t.printDocsDesc}
                  </div>
                </div>
              </button>

              {/* Option 2: Print Photos */}
              <button
                type="button"
                onClick={() => setActiveWorkflow('photos')}
                className="flex items-center gap-4 p-4 rounded-xl bg-white border border-slate-200 hover:border-blue-600 hover:shadow-xs transition-all text-left group"
              >
                <div className="w-12 h-12 rounded-xl bg-slate-100 text-slate-700 flex items-center justify-center flex-shrink-0 group-hover:bg-blue-700 group-hover:text-white transition-colors">
                  <ImageIcon className="w-6 h-6" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="text-base font-semibold text-slate-900 group-hover:text-blue-700 transition-colors">
                    {t.printPhotosOption}
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    {t.printPhotosDesc}
                  </div>
                </div>
              </button>

              {/* Option 3: Create Collage */}
              <button
                type="button"
                onClick={() => setActiveWorkflow('collage')}
                className="flex items-center gap-4 p-4 rounded-xl bg-white border border-slate-200 hover:border-blue-600 hover:shadow-xs transition-all text-left group"
              >
                <div className="w-12 h-12 rounded-xl bg-slate-100 text-slate-700 flex items-center justify-center flex-shrink-0 group-hover:bg-blue-700 group-hover:text-white transition-colors">
                  <LayoutGrid className="w-6 h-6" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="text-base font-semibold text-slate-900 group-hover:text-blue-700 transition-colors">
                    {t.createCollageOption}
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    {t.createCollageDesc}
                  </div>
                </div>
              </button>
            </div>

            {/* Track Printing Input */}
            <div className="p-4 rounded-xl bg-white border border-slate-200 mb-8">
              <span className="text-xs font-semibold text-slate-800 uppercase tracking-wider block mb-2">
                Already have a token? Track your print
              </span>
              <form onSubmit={handleSearchToken} className="flex gap-2">
                <div className="relative flex-1">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3.5" />
                  <input
                    type="text"
                    placeholder="Enter token (e.g. X001)"
                    value={trackTokenInput}
                    onChange={(e) => setTrackTokenInput(e.target.value)}
                    className="w-full h-11 pl-9 pr-3 rounded-lg border border-slate-200 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-blue-700/20"
                  />
                </div>
                <button
                  type="submit"
                  disabled={isTrackSearching}
                  className="h-11 px-4 rounded-lg bg-slate-900 hover:bg-slate-800 text-white font-medium text-sm transition-colors"
                >
                  Track
                </button>
              </form>
              {trackError && <p className="text-xs text-rose-600 mt-1.5">{trackError}</p>}
            </div>

            {/* Brief 3-Step Instructions */}
            <div className="border-t border-slate-200/80 pt-6">
              <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider block mb-3">
                How It Works (Fully Offline)
              </span>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs text-slate-600">
                <div className="p-3 rounded-lg bg-white border border-slate-200">
                  <span className="font-bold text-blue-700 block text-sm mb-0.5">1. Connect</span>
                  <span>Join local Wi-Fi. No internet or app download needed.</span>
                </div>
                <div className="p-3 rounded-lg bg-white border border-slate-200">
                  <span className="font-bold text-blue-700 block text-sm mb-0.5">2. Customize</span>
                  <span>Upload files, choose B&W or Color, and check preview.</span>
                </div>
                <div className="p-3 rounded-lg bg-white border border-slate-200">
                  <span className="font-bold text-blue-700 block text-sm mb-0.5">3. Collect</span>
                  <span>Order prints directly on the HP Smart Tank 585 tray.</span>
                </div>
              </div>
            </div>
          </div>
        ) : (
          /* ======================================================== */
          /* STAGE 2: UPLOAD & CUSTOMIZATION WORKFLOW                 */
          /* ======================================================== */
          <div className="flex flex-col gap-6">
            {/* Back Navigation Bar */}
            <div className="flex items-center justify-between">
              <button
                type="button"
                onClick={() => {
                  if (files.length > 0 && !window.confirm('Leave without printing? Uploaded files will be cleared.')) return;
                  setFiles([]);
                  setActiveWorkflow('home');
                }}
                className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 hover:text-slate-900 transition-colors"
              >
                <ArrowLeft className="w-4 h-4" />
                <span>{t.backToHome}</span>
              </button>

              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold text-slate-700 uppercase tracking-wider">
                  {activeWorkflow === 'collage' ? 'Collage Mode' : activeWorkflow === 'photos' ? 'Photo Mode' : 'Document Mode'}
                </span>
              </div>
            </div>

            {/* Upload Dropzone */}
            <UploadZone
              onFilesSelected={handleFilesSelected}
              isUploading={isUploading}
              uploadProgress={uploadProgress}
              onOpenScanner={() => setShowScanner(true)}
              acceptedFileTypes={
                activeWorkflow === 'documents'
                  ? '.pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.txt'
                  : '.jpg,.jpeg,.png,.webp,.heic'
              }
            />

            {uploadError && (
              <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-700 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 flex-shrink-0" />
                <span>{uploadError}</span>
              </div>
            )}

            {submitError && (
              <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-700 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 flex-shrink-0" />
                <span>{submitError}</span>
              </div>
            )}

            {/* If in Collage Workflow: Show 6-Image Collage Editor */}
            {activeWorkflow === 'collage' ? (
              <CollageEditor
                files={files}
                lang={lang}
                onConfigChange={setCollageConfig}
                onRemoveFile={handleRemoveFile}
                onSwitchToIndividual={() => setActiveWorkflow('photos')}
              />
            ) : (
              /* Standard File List */
              <FileList
                files={files}
                onRemoveFile={handleRemoveFile}
                onEditImage={(id) => setEditingFileId(id)}
                onMoveUp={(idx) => {
                  if (idx <= 0) return;
                  setFiles((prev) => {
                    const copy = [...prev];
                    [copy[idx - 1], copy[idx]] = [copy[idx], copy[idx - 1]];
                    return copy;
                  });
                }}
                onMoveDown={(idx) => {
                  if (idx >= files.length - 1) return;
                  setFiles((prev) => {
                    const copy = [...prev];
                    [copy[idx + 1], copy[idx]] = [copy[idx], copy[idx + 1]];
                    return copy;
                  });
                }}
              />
            )}

            {/* Printing Preferences Panel */}
            {files.length > 0 && (
              <PrintSettings
                preferences={preferences}
                onChange={(updated) => setPreferences((p) => ({ ...p, ...updated }))}
                isCollageMode={activeWorkflow === 'collage'}
              />
            )}
          </div>
        )}
      </main>

      {/* 3. Sticky Bottom Action Bar */}
      {files.length > 0 && !activeOrder && (
        <BottomActionBar
          totalFiles={files.length}
          totalPages={totalPages}
          colorMode={preferences.color_mode}
          copies={preferences.copies}
          onPrimaryClick={handleOpenPreview}
          isLoading={isPreviewLoading}
          isDisabled={isUploading || files.length === 0}
        />
      )}

      {/* 4. Live Print Preview Modal */}
      <LivePrintPreviewModal
        isOpen={showPreviewModal}
        onClose={() => setShowPreviewModal(false)}
        onConfirmPrint={handleConfirmPrint}
        isSubmitting={isSubmitting}
        estimate={previewEstimate}
        preferences={preferences}
        printMode={activeWorkflow === 'collage' ? 'collage' : 'standard'}
        lang={lang}
        error={submitError}
      />

      {/* 5. Document Scanner Modal */}
      {showScanner && (
        <DocumentScanner
          lang={lang}
          onClose={() => setShowScanner(false)}
          onCapture={(file) => {
            const dt = new DataTransfer();
            dt.items.add(file);
            handleFilesSelected(dt.files);
            setShowScanner(false);
          }}
        />
      )}

      {/* 6. Individual Image Resize Editor Modal */}
      {editingFileId && files.find((f) => f.id === editingFileId) && (
        <ImageResizeEditor
          file={files.find((f) => f.id === editingFileId)!}
          isCollageMode={activeWorkflow === 'collage'}
          lang={lang}
          onApply={async (updatedSlot: any) => {
            try {
              await editImage({
                file_id: editingFileId,
                custom_width_mm: updatedSlot.custom_width_mm,
                custom_height_mm: updatedSlot.custom_height_mm,
                unit: 'mm',
                rotation: updatedSlot.rotation || 0,
                brightness: updatedSlot.brightness || 0,
                contrast: updatedSlot.contrast || 0,
                grayscale: updatedSlot.grayscale || false,
                border_width_mm: updatedSlot.border_width_mm || 0,
                border_color: updatedSlot.border_color || 'black',
                fit_mode: updatedSlot.fit_mode || 'custom_size'
              });
            } catch (err: any) {
              setSubmitError(err.message || 'Failed to apply image resize.');
            }
            setEditingFileId(null);
          }}
          onClose={() => setEditingFileId(null)}
        />
      )}
    </div>
  );
};
