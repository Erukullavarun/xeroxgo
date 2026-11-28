import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Upload, FileText, Image as ImageIcon, Camera, Trash2,
  Check, AlertCircle, Plus, Minus, Info, Printer,
  Sparkles, ExternalLink, RefreshCw, Ruler, X, HelpCircle, Search
} from 'lucide-react';
import {
  SystemSessionInfo, UploadedFileItem, PrintPreferences, CostEstimate,
  CollageConfig, ColorMode, SupportedPaperSize
} from '../types';
import { Language, translations } from '../utils/translations';
import { Navbar } from '../components/Navbar';
import { DocumentScanner } from '../components/DocumentScanner';
import { CollageEditor } from '../components/CollageEditor';
import { ImageResizeEditor } from '../components/ImageResizeEditor';
import { LivePrintPreviewModal } from '../components/LivePrintPreviewModal';
import {
  getSession, uploadDocument, deleteDocument, generateLivePreview,
  submitPrintOrder, getQueueStatus
} from '../services/api';

export const CustomerUploadPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  // Bilingual Language State
  const [lang, setLang] = useState<Language>('en');
  const t = translations[lang];

  // System Session State
  const [session, setSession] = useState<SystemSessionInfo | null>(null);
  const [isLoadingSession, setIsLoadingSession] = useState<boolean>(true);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const [activeQueueLength, setActiveQueueLength] = useState<number>(0);

  // Uploaded Files
  const [files, setFiles] = useState<UploadedFileItem[]>([]);
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Print Mode: 'standard' or 'collage'
  const [printMode, setPrintMode] = useState<'standard' | 'collage'>('standard');

  // Scanner modal state
  const [showScanner, setShowScanner] = useState<boolean>(false);

  // Individual Image resize editor modal
  const [editingFileId, setEditingFileId] = useState<string | null>(null);

  // Live Print Preview Modal
  const [showPreviewModal, setShowPreviewModal] = useState<boolean>(false);
  const [previewEstimate, setPreviewEstimate] = useState<CostEstimate | null>(null);
  const [isPreviewLoading, setIsPreviewLoading] = useState<boolean>(false);

  // Token Tracking search input
  const [trackTokenInput, setTrackTokenInput] = useState<string>('');

  // 6-Image Collage Configuration (Mandatory 2x3 layout, max 6 per page)
  const [collageConfig, setCollageConfig] = useState<CollageConfig>({
    pages: [],
    spacing_mm: 4,
    margin_mm: 10,
    border_enabled: false
  });

  // Printing Preferences (HP Smart Tank 585 defaults)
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
    customer_notes: ''
  });

  // Submission State
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  // Active Tab for Help / Instructions
  const [activeNavTab, setActiveNavTab] = useState<'print' | 'track' | 'help'>('print');

  // 1. Fetch Local Session & Queue Status
  useEffect(() => {
    async function loadSession() {
      try {
        setIsLoadingSession(true);
        const savedToken = localStorage.getItem('xeroxgo_session_token') || undefined;
        const data = await getSession(savedToken);
        setSession(data);
        localStorage.setItem('xeroxgo_session_token', data.session_token);

        // Fetch queue status
        const qData = await getQueueStatus().catch(() => ({ active_queue_length: 0 }));
        setActiveQueueLength(qData.active_queue_length);
      } catch (err: any) {
        setSessionError(err.message || 'Could not connect to local XeroxGo server');
      } finally {
        setIsLoadingSession(false);
      }
    }
    loadSession();
  }, []);

  // Handle Multi-file Upload
  const handleFilesSelected = async (selectedFiles: FileList | null) => {
    if (!selectedFiles || selectedFiles.length === 0 || !session) return;
    setIsUploading(true);
    setUploadError(null);

    const newUploadedItems: UploadedFileItem[] = [];

    for (let i = 0; i < selectedFiles.length; i++) {
      const f = selectedFiles[i];
      try {
        const item = await uploadDocument(f, session.session_token);
        newUploadedItems.push(item);
      } catch (err: any) {
        setUploadError(err.message || `Failed to upload ${f.name}`);
      }
    }

    if (newUploadedItems.length > 0) {
      setFiles((prev) => [...prev, ...newUploadedItems]);
      const hasImages = newUploadedItems.some((f) => ['jpg', 'jpeg', 'png', 'webp', 'heic'].includes(f.file_type));
      if (hasImages && files.length === 0 && newUploadedItems.length >= 2) {
        setPrintMode('collage');
      }
    }

    setIsUploading(false);
  };

  const handleRemoveFile = async (fileId: string) => {
    try {
      await deleteDocument(fileId);
    } catch {
      // Ignore cleanup error if already removed
    }
    setFiles((prev) => prev.filter((f) => f.id !== fileId));
  };

  // Open Live Preview
  const handleOpenPreview = async () => {
    if (!session || files.length === 0) return;
    try {
      setIsPreviewLoading(true);
      setSubmitError(null);
      const est = await generateLivePreview(
        session.session_token,
        files.map((f) => f.id),
        printMode,
        preferences,
        printMode === 'collage' ? collageConfig : undefined
      );
      setPreviewEstimate(est);
      setShowPreviewModal(true);
    } catch (err: any) {
      setSubmitError(err.message || 'Could not generate document preview');
    } finally {
      setIsPreviewLoading(false);
    }
  };

  // Submit Order (Prints automatically without administrator approval!)
  const handleConfirmPrint = async () => {
    if (!session || files.length === 0) return;
    try {
      setIsSubmitting(true);
      setSubmitError(null);

      const res = await submitPrintOrder(
        session.session_token,
        files.map((f) => f.id),
        printMode,
        preferences,
        printMode === 'collage' ? collageConfig : undefined
      );

      setShowPreviewModal(false);
      // Directly route customer to digital token tracking page!
      navigate(`/track/${res.order_id}?secret=${encodeURIComponent(res.tracking_secret)}`);
    } catch (err: any) {
      setSubmitError(err.message || 'Order submission failed.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleTrackSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!trackTokenInput.trim()) return;
    navigate(`/track/${encodeURIComponent(trackTokenInput.trim())}`);
  };

  if (isLoadingSession) {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center p-4">
        <div className="w-10 h-10 border-4 border-blue-600 border-t-transparent rounded-full animate-spin mb-3"></div>
        <p className="text-sm font-semibold text-slate-700">Connecting to local XeroxGo server...</p>
        <p className="text-xs text-slate-400 mt-1">HP Smart Tank 585 Self-Service Network</p>
      </div>
    );
  }

  if (sessionError) {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center p-4">
        <div className="bg-white p-6 rounded-xl shadow-sm border border-red-200 max-w-md text-center">
          <AlertCircle className="w-10 h-10 text-red-600 mx-auto mb-3" />
          <h2 className="text-lg font-bold text-slate-900 mb-1">Local Network Notice</h2>
          <p className="text-xs text-slate-600 mb-4">{sessionError}</p>
          <p className="text-xs text-slate-500 mb-4">
            Please make sure your phone is connected to the XeroxGo local Wi-Fi router.
          </p>
          <button
            onClick={() => window.location.reload()}
            className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-semibold text-xs rounded-md shadow-sm transition-colors"
          >
            Retry Connection
          </button>
        </div>
      </div>
    );
  }

  const imageFiles = files.filter((f) => ['jpg', 'jpeg', 'png', 'webp', 'heic'].includes(f.file_type));

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-between">
      <div>
        <Navbar
          session={session}
          lang={lang}
          onLanguageToggle={() => setLang(lang === 'en' ? 'te' : 'en')}
          activeQueueLength={activeQueueLength}
        />

        <main className="max-w-4xl mx-auto px-4 py-5 space-y-5">
          {/* Top Tabs: Print, Track Token, Instructions */}
          <div className="flex border-b border-slate-200 bg-white rounded-t-lg px-2 pt-2 space-x-2 text-xs font-semibold">
            <button
              onClick={() => setActiveNavTab('print')}
              className={`pb-2.5 px-3 border-b-2 transition-colors flex items-center space-x-1.5 ${
                activeNavTab === 'print'
                  ? 'border-blue-600 text-blue-600 font-bold'
                  : 'border-transparent text-slate-600 hover:text-slate-900'
              }`}
            >
              <Printer className="w-4 h-4" />
              <span>{t.uploadDocumentsTab}</span>
            </button>
            <button
              onClick={() => setActiveNavTab('track')}
              className={`pb-2.5 px-3 border-b-2 transition-colors flex items-center space-x-1.5 ${
                activeNavTab === 'track'
                  ? 'border-blue-600 text-blue-600 font-bold'
                  : 'border-transparent text-slate-600 hover:text-slate-900'
              }`}
            >
              <Search className="w-4 h-4" />
              <span>{t.trackOrderTab}</span>
            </button>
            <button
              onClick={() => setActiveNavTab('help')}
              className={`pb-2.5 px-3 border-b-2 transition-colors flex items-center space-x-1.5 ${
                activeNavTab === 'help'
                  ? 'border-blue-600 text-blue-600 font-bold'
                  : 'border-transparent text-slate-600 hover:text-slate-900'
              }`}
            >
              <HelpCircle className="w-4 h-4" />
              <span>{t.helpTab}</span>
            </button>
          </div>

          {/* TAB 1: PRINTING INTERFACE */}
          {activeNavTab === 'print' && (
            <div className="space-y-5">
              {/* Notice: No Administrator Approval Required */}
              <div className="bg-blue-50 border border-blue-200 text-blue-900 px-4 py-2.5 rounded-lg flex items-center justify-between text-xs font-medium shadow-xs">
                <div className="flex items-center space-x-2">
                  <span className="w-2 h-2 rounded-full bg-blue-600 animate-pulse"></span>
                  <span>Automatic self-service: Documents print directly to HP Smart Tank 585 without staff approval.</span>
                </div>
                <span className="font-bold text-blue-800 hidden sm:inline">100% Offline</span>
              </div>

              {/* Mode Selector: Standard Document vs 6-Image Collage */}
              <div className="flex border border-slate-200 rounded-lg p-1 bg-white shadow-xs text-xs font-semibold">
                <button
                  type="button"
                  onClick={() => setPrintMode('standard')}
                  className={`flex-1 py-2.5 rounded-md flex items-center justify-center space-x-2 transition-colors ${
                    printMode === 'standard'
                      ? 'bg-blue-600 text-white shadow-sm font-bold'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  <FileText className="w-4 h-4" />
                  <span>{t.uploadDocumentsTab}</span>
                </button>

                <button
                  type="button"
                  onClick={() => setPrintMode('collage')}
                  className={`flex-1 py-2.5 rounded-md flex items-center justify-center space-x-2 transition-colors ${
                    printMode === 'collage'
                      ? 'bg-blue-600 text-white shadow-sm font-bold'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  <ImageIcon className="w-4 h-4" />
                  <span>{t.collageTab}</span>
                </button>
              </div>

              {/* File Upload Dropzone */}
              <div
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  handleFilesSelected(e.dataTransfer.files);
                }}
                className="border-2 border-dashed border-slate-300 hover:border-blue-500 rounded-xl p-6 sm:p-8 bg-white text-center transition-colors shadow-xs"
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  multiple
                  accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.jpg,.jpeg,.png,.webp,.txt,.heic"
                  onChange={(e) => handleFilesSelected(e.target.files)}
                  className="hidden"
                />

                <div className="w-12 h-12 rounded-full bg-blue-50 text-blue-600 flex items-center justify-center mx-auto mb-3">
                  <Upload className="w-6 h-6" />
                </div>

                <h3 className="text-base font-bold text-slate-900 mb-1">{t.dropzoneTitle}</h3>
                <p className="text-xs text-slate-500 max-w-md mx-auto mb-4">{t.dropzoneSub}</p>

                <div className="flex flex-wrap items-center justify-center gap-3">
                  <button
                    type="button"
                    disabled={isUploading}
                    onClick={() => fileInputRef.current?.click()}
                    className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-semibold text-xs px-5 py-2.5 rounded-md shadow-sm transition-colors flex items-center space-x-2"
                  >
                    <Upload className="w-4 h-4" />
                    <span>{isUploading ? 'Uploading...' : t.browseFiles}</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setShowScanner(true)}
                    className="bg-slate-100 hover:bg-slate-200 text-slate-800 font-semibold text-xs px-4 py-2.5 rounded-md border border-slate-300 transition-colors flex items-center space-x-2"
                  >
                    <Camera className="w-4 h-4 text-blue-600" />
                    <span>{t.useCamera}</span>
                  </button>
                </div>

                {uploadError && (
                  <p className="mt-3 text-xs text-red-600 font-semibold flex items-center justify-center space-x-1">
                    <AlertCircle className="w-4 h-4" /> <span>{uploadError}</span>
                  </p>
                )}
              </div>

              {/* Uploaded Files Summary List */}
              {files.length > 0 && (
                <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-xs space-y-3">
                  <div className="flex items-center justify-between pb-2 border-b border-slate-100">
                    <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider">
                      {t.uploadedFiles} ({files.length})
                    </h4>
                    <span className="text-[11px] text-slate-500 font-medium">{t.reorderHint}</span>
                  </div>

                  <div className="space-y-2">
                    {files.map((file, idx) => (
                      <div
                        key={file.id}
                        className="flex items-center justify-between gap-3 p-2.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-white transition-colors text-xs"
                      >
                        <div className="flex items-center space-x-3 overflow-hidden">
                          <span className="w-5 text-center font-bold text-slate-400 text-[11px]">#{idx + 1}</span>
                          <div className="w-9 h-9 rounded bg-blue-50 text-blue-700 flex items-center justify-center font-bold text-xs uppercase shrink-0">
                            {file.file_type.slice(0, 3)}
                          </div>
                          <div className="overflow-hidden">
                            <p className="font-semibold text-slate-900 truncate max-w-xs sm:max-w-md">
                              {file.original_filename}
                            </p>
                            <p className="text-[11px] text-slate-500">
                              {file.page_count} {file.page_count === 1 ? t.page : t.pages} • {(file.file_size_bytes / 1024).toFixed(0)} KB
                            </p>
                          </div>
                        </div>

                        <div className="flex items-center space-x-2 shrink-0">
                          {printMode === 'standard' && ['jpg', 'jpeg', 'png', 'webp', 'heic'].includes(file.file_type) && (
                            <button
                              type="button"
                              onClick={() => setEditingFileId(file.id)}
                              className="px-2 py-1 rounded text-blue-600 hover:bg-blue-50 border border-blue-200 flex items-center space-x-1 text-[11px] font-semibold"
                            >
                              <Ruler className="w-3.5 h-3.5" />
                              <span className="hidden sm:inline">Exact Size</span>
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => handleRemoveFile(file.id)}
                            className="p-1.5 text-slate-400 hover:text-red-600 hover:bg-red-50 rounded transition-colors"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* 6-IMAGE COLLAGE EDITOR COMPONENT (Section 10 & 11) */}
              {printMode === 'collage' && imageFiles.length > 0 && (
                <CollageEditor
                  files={imageFiles}
                  lang={lang}
                  onConfigChange={setCollageConfig}
                  onRemoveFile={handleRemoveFile}
                  onSwitchToIndividual={() => setPrintMode('standard')}
                />
              )}

              {/* PRINTING SETTINGS FORM (Section 13) */}
              {files.length > 0 && (
                <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs space-y-5">
                  <div className="border-b border-slate-100 pb-2 flex items-center justify-between">
                    <h4 className="font-bold text-slate-900 text-sm">{t.printPreferences}</h4>
                    <span className="text-xs font-medium text-slate-500">HP Smart Tank 585 Settings</span>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                    {/* Color Mode */}
                    <div>
                      <label className="block font-semibold text-slate-700 mb-1.5">{t.colorMode}</label>
                      <div className="grid grid-cols-2 gap-2">
                        <button
                          type="button"
                          onClick={() => setPreferences({ ...preferences, color_mode: 'monochrome' })}
                          className={`py-2 px-3 rounded-md border font-semibold transition-colors text-center ${
                            preferences.color_mode === 'monochrome'
                              ? 'border-blue-600 bg-blue-50 text-blue-900'
                              : 'border-slate-200 hover:border-slate-300 text-slate-700'
                          }`}
                        >
                          {t.blackAndWhite}
                        </button>
                        <button
                          type="button"
                          onClick={() => setPreferences({ ...preferences, color_mode: 'color' })}
                          className={`py-2 px-3 rounded-md border font-semibold transition-colors text-center ${
                            preferences.color_mode === 'color'
                              ? 'border-blue-600 bg-blue-50 text-blue-900'
                              : 'border-slate-200 hover:border-slate-300 text-slate-700'
                          }`}
                        >
                          {t.color}
                        </button>
                      </div>
                    </div>

                    {/* Paper Size: NO A3 supported */}
                    <div>
                      <label className="block font-semibold text-slate-700 mb-1.5">{t.paperSize}</label>
                      <select
                        value={preferences.paper_size}
                        disabled={printMode === 'collage'} // Collage is strictly A4 portrait
                        onChange={(e) => setPreferences({ ...preferences, paper_size: e.target.value as SupportedPaperSize })}
                        className="w-full border border-slate-300 rounded-md px-3 py-2 bg-white text-xs font-medium focus:ring-1 focus:ring-blue-600"
                      >
                        <option value="A4">A4 (210 × 297 mm) — Default Plain Paper</option>
                        <option value="A6">A6 (105 × 148 mm)</option>
                        <option value="B5">B5 (176 × 250 mm)</option>
                        <option value="Letter">Letter (8.5 × 11 in)</option>
                        <option value="Legal">Legal (8.5 × 14 in)</option>
                        <option value="4x6 Photo">4 × 6 Photo Paper</option>
                      </select>
                    </div>

                    {/* Orientation */}
                    <div>
                      <label className="block font-semibold text-slate-700 mb-1.5">{t.orientation}</label>
                      <div className="grid grid-cols-2 gap-2">
                        <button
                          type="button"
                          disabled={printMode === 'collage'}
                          onClick={() => setPreferences({ ...preferences, orientation: 'portrait' })}
                          className={`py-2 px-3 rounded-md border font-semibold transition-colors text-center ${
                            preferences.orientation === 'portrait'
                              ? 'border-blue-600 bg-blue-50 text-blue-900'
                              : 'border-slate-200 hover:border-slate-300 text-slate-700'
                          }`}
                        >
                          {t.portrait}
                        </button>
                        <button
                          type="button"
                          disabled={printMode === 'collage'}
                          onClick={() => setPreferences({ ...preferences, orientation: 'landscape' })}
                          className={`py-2 px-3 rounded-md border font-semibold transition-colors text-center ${
                            preferences.orientation === 'landscape'
                              ? 'border-blue-600 bg-blue-50 text-blue-900'
                              : 'border-slate-200 hover:border-slate-300 text-slate-700'
                          }`}
                        >
                          {t.landscape}
                        </button>
                      </div>
                    </div>

                    {/* Copies: Max 3 copies per order (Abuse Prevention) */}
                    <div>
                      <label className="block font-semibold text-slate-700 mb-1.5">{t.copies}</label>
                      <div className="flex items-center space-x-2">
                        <button
                          type="button"
                          disabled={preferences.copies <= 1}
                          onClick={() => setPreferences({ ...preferences, copies: Math.max(1, preferences.copies - 1) })}
                          className="w-9 h-9 border border-slate-300 rounded-md flex items-center justify-center font-bold text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                        >
                          -
                        </button>
                        <span className="w-12 text-center font-bold text-sm text-slate-900">
                          {preferences.copies}
                        </span>
                        <button
                          type="button"
                          disabled={preferences.copies >= 3}
                          onClick={() => setPreferences({ ...preferences, copies: Math.min(3, preferences.copies + 1) })}
                          className="w-9 h-9 border border-slate-300 rounded-md flex items-center justify-center font-bold text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                        >
                          +
                        </button>
                        <span className="text-[11px] text-slate-500 pl-2">Max 3 copies per order</span>
                      </div>
                    </div>

                    {/* Page Range Selection */}
                    <div>
                      <label className="block font-semibold text-slate-700 mb-1.5">{t.pageRange}</label>
                      <input
                        type="text"
                        value={preferences.page_range}
                        onChange={(e) => setPreferences({ ...preferences, page_range: e.target.value })}
                        placeholder={t.pageRangePlaceholder}
                        className="w-full border border-slate-300 rounded-md px-3 py-2 text-xs focus:ring-1 focus:ring-blue-600"
                      />
                      <p className="text-[10px] text-slate-500 mt-1">{t.pageRangeHelp}</p>
                    </div>

                    {/* Scaling: Fit to Page vs Actual Size */}
                    <div>
                      <label className="block font-semibold text-slate-700 mb-1.5">{t.scaling}</label>
                      <select
                        value={preferences.scaling}
                        onChange={(e) => setPreferences({ ...preferences, scaling: e.target.value as any })}
                        className="w-full border border-slate-300 rounded-md px-3 py-2 bg-white text-xs font-medium focus:ring-1 focus:ring-blue-600"
                      >
                        <option value="fit">{t.fitToPage}</option>
                        <option value="actual">{t.actualSize}</option>
                      </select>
                    </div>

                    {/* Quality: Normal, Draft, High */}
                    <div>
                      <label className="block font-semibold text-slate-700 mb-1.5">{t.quality}</label>
                      <select
                        value={preferences.quality}
                        onChange={(e) => setPreferences({ ...preferences, quality: e.target.value as any })}
                        className="w-full border border-slate-300 rounded-md px-3 py-2 bg-white text-xs font-medium focus:ring-1 focus:ring-blue-600"
                      >
                        <option value="normal">{t.normal}</option>
                        <option value="draft">{t.draft}</option>
                        <option value="high">{t.high}</option>
                      </select>
                    </div>

                    {/* Double-sided Notice (Strictly disabled on HP Smart Tank 585) */}
                    <div>
                      <label className="block font-semibold text-slate-700 mb-1.5">Sides / Duplex</label>
                      <div className="p-2.5 bg-slate-100 rounded-md text-xs text-slate-600 flex items-center space-x-2">
                        <Info className="w-4 h-4 text-slate-500 shrink-0" />
                        <span>{t.duplexNote}</span>
                      </div>
                    </div>
                  </div>

                  {submitError && (
                    <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-xs rounded-lg flex items-center space-x-2">
                      <AlertCircle className="w-4 h-4 shrink-0" />
                      <span>{submitError}</span>
                    </div>
                  )}

                  {/* PREVIEW & PRINT NOW CTA */}
                  <div className="pt-2 flex flex-col sm:flex-row items-center justify-between gap-3 border-t border-slate-100">
                    <p className="text-xs text-slate-500">
                      Print Now triggers immediate printing on the HP Smart Tank 585.
                    </p>
                    <button
                      type="button"
                      disabled={isPreviewLoading || isSubmitting}
                      onClick={handleOpenPreview}
                      className="w-full sm:w-auto px-6 py-3 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-bold text-xs rounded-lg shadow-md transition-colors flex items-center justify-center space-x-2"
                    >
                      <Printer className="w-4 h-4" />
                      <span>{isPreviewLoading ? 'Generating Preview...' : t.previewAndSubmit}</span>
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 2: TRACK TOKEN */}
          {activeNavTab === 'track' && (
            <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-xs max-w-lg mx-auto text-center space-y-4">
              <div className="w-12 h-12 rounded-full bg-blue-50 text-blue-600 flex items-center justify-center mx-auto">
                <Search className="w-6 h-6" />
              </div>
              <h3 className="text-base font-bold text-slate-900">Track Your Print Order</h3>
              <p className="text-xs text-slate-500">
                Enter your order ID or digital token number (e.g. X001) to check live printing status.
              </p>
              <form onSubmit={handleTrackSubmit} className="space-y-3">
                <input
                  type="text"
                  value={trackTokenInput}
                  onChange={(e) => setTrackTokenInput(e.target.value)}
                  placeholder="Enter Token (e.g. X001) or Order ID"
                  className="w-full border border-slate-300 rounded-md px-3 py-2.5 text-xs text-center font-bold focus:ring-1 focus:ring-blue-600"
                />
                <button
                  type="submit"
                  className="w-full py-2.5 bg-blue-600 hover:bg-blue-700 text-white font-bold text-xs rounded-md shadow-xs transition-colors"
                >
                  Track Order
                </button>
              </form>
            </div>
          )}

          {/* TAB 3: HELP & INSTRUCTIONS */}
          {activeNavTab === 'help' && (
            <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-xs space-y-5 text-slate-800 text-xs">
              <div className="border-b border-slate-100 pb-3">
                <h3 className="text-base font-bold text-slate-900">How to Print with XeroxGo</h3>
                <p className="text-xs text-slate-500">Fast, offline, self-service printing in 4 easy steps.</p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="p-3.5 bg-slate-50 rounded-lg border border-slate-200">
                  <div className="flex items-center space-x-2 font-bold text-blue-700 mb-1">
                    <span className="w-5 h-5 rounded-full bg-blue-100 flex items-center justify-center text-xs">1</span>
                    <span>Connect to Wi-Fi</span>
                  </div>
                  <p className="text-slate-600 text-[11px]">
                    Scan QR Code 1 or join the local Wi-Fi network: <b>{session?.wifi_ssid || 'XeroxGo-Local'}</b> (no internet needed).
                  </p>
                </div>

                <div className="p-3.5 bg-slate-50 rounded-lg border border-slate-200">
                  <div className="flex items-center space-x-2 font-bold text-blue-700 mb-1">
                    <span className="w-5 h-5 rounded-full bg-blue-100 flex items-center justify-center text-xs">2</span>
                    <span>Open Website</span>
                  </div>
                  <p className="text-slate-600 text-[11px]">
                    Scan QR Code 2 or open <b>http://{session?.server_ip || '192.168.50.10'}</b> in your phone browser.
                  </p>
                </div>

                <div className="p-3.5 bg-slate-50 rounded-lg border border-slate-200">
                  <div className="flex items-center space-x-2 font-bold text-blue-700 mb-1">
                    <span className="w-5 h-5 rounded-full bg-blue-100 flex items-center justify-center text-xs">3</span>
                    <span>Upload & Customize</span>
                  </div>
                  <p className="text-slate-600 text-[11px]">
                    Upload documents or photos. Choose color or B&W, copies, and customize sizes or 6-photo collage.
                  </p>
                </div>

                <div className="p-3.5 bg-slate-50 rounded-lg border border-slate-200">
                  <div className="flex items-center space-x-2 font-bold text-blue-700 mb-1">
                    <span className="w-5 h-5 rounded-full bg-blue-100 flex items-center justify-center text-xs">4</span>
                    <span>Print & Collect</span>
                  </div>
                  <p className="text-slate-600 text-[11px]">
                    Click Print Now. Receive your digital token (e.g. X001) and pick up your documents directly from the HP Smart Tank 585 tray!
                  </p>
                </div>
              </div>
            </div>
          )}
        </main>
      </div>

      {/* Live Print Preview Modal */}
      <LivePrintPreviewModal
        isOpen={showPreviewModal}
        onClose={() => setShowPreviewModal(false)}
        onConfirmPrint={handleConfirmPrint}
        isSubmitting={isSubmitting}
        estimate={previewEstimate}
        preferences={preferences}
        printMode={printMode}
        lang={lang}
      />

      {/* Single Image Exact Sizing Modal */}
      {editingFileId && (
        <ImageResizeEditor
          file={files.find((f) => f.id === editingFileId)!}
          isCollageMode={false}
          lang={lang}
          onApply={(updatedSlot) => {
            setEditingFileId(null);
          }}
          onClose={() => setEditingFileId(null)}
        />
      )}

      {/* Camera Document Scanner Modal */}
      {showScanner && (
        <DocumentScanner
          lang={lang}
          onCapture={(enhancedBlob) => {
            const capturedFile = new File([enhancedBlob], `scan_${Date.now()}.png`, { type: 'image/png' });
            setShowScanner(false);
            const dt = new DataTransfer();
            dt.items.add(capturedFile);
            handleFilesSelected(dt.files);
          }}
          onClose={() => setShowScanner(false)}
        />
      )}

      {/* Footer */}
      <footer className="mt-8 border-t border-slate-200 py-4 bg-white text-center text-xs text-slate-500">
        <div className="max-w-4xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-2">
          <span>XeroxGo • {t.tagline}</span>
          <span>HP Smart Tank 585 Dedicated Offline System</span>
          <a href="/admin" className="text-slate-400 hover:text-slate-600">
            Maintenance
          </a>
        </div>
      </footer>
    </div>
  );
};
