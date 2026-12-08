import React, { useState, useEffect } from 'react';
import {
  X, Printer, CheckCircle, AlertCircle, FileText,
  ChevronLeft, ChevronRight, ZoomIn, ZoomOut, Eye, ExternalLink
} from 'lucide-react';
import { PrintPreferences, CostEstimate, CollageConfig } from '../types';
import { Language, translations } from '../utils/translations';

interface LivePrintPreviewModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirmPrint: () => void;
  isSubmitting: boolean;
  estimate: CostEstimate | null;
  preferences: PrintPreferences;
  printMode: 'standard' | 'collage';
  lang: Language;
  error?: string | null;
}

export const LivePrintPreviewModal: React.FC<LivePrintPreviewModalProps> = ({
  isOpen,
  onClose,
  onConfirmPrint,
  isSubmitting,
  estimate,
  preferences,
  printMode,
  lang,
  error
}) => {
  const t = translations[lang];
  const [zoom, setZoom] = useState<number>(100);
  const [pageIdx, setPageIdx] = useState<number>(0);

  useEffect(() => {
    setPageIdx(0);
    setZoom(100);
  }, [estimate?.preview_url]);

  if (!isOpen) return null;

  const previewPages = estimate?.preview_pages || [];
  const hasPageImages = previewPages.length > 0;

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/70 backdrop-blur-sm flex items-center justify-center p-3 sm:p-5">
      <div className="bg-white rounded-xl shadow-2xl border border-slate-200 max-w-4xl w-full max-h-[92vh] flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between bg-slate-50">
          <div className="flex items-center space-x-2">
            <Eye className="w-5 h-5 text-blue-600" />
            <h3 className="font-bold text-slate-900 text-sm sm:text-base">
              {t.previewAndSubmit} — HP Smart Tank 585
            </h3>
          </div>
          <button
            onClick={onClose}
            disabled={isSubmitting}
            className="p-1 rounded-md text-slate-400 hover:text-slate-700 hover:bg-slate-200 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content Body: Preview on left, Order Specifications on right */}
        <div className="flex-1 overflow-y-auto grid grid-cols-1 md:grid-cols-3 gap-0">
          {/* PDF / Page Image Viewer Pane */}
          <div className="md:col-span-2 p-4 bg-slate-100 flex flex-col items-center justify-center min-h-[380px] border-b md:border-b-0 md:border-r border-slate-200">
            {estimate?.preview_url ? (
              <div className="w-full h-full flex flex-col items-center">
                {/* Zoom & Page controls */}
                <div className="flex flex-wrap items-center justify-center gap-2 mb-2.5 bg-white px-3 py-1 rounded-full shadow-xs border border-slate-200 text-xs text-slate-600">
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Math.max(50, z - 25))}
                    className="p-1 hover:text-slate-900"
                    title="Zoom out"
                  >
                    <ZoomOut className="w-3.5 h-3.5" />
                  </button>
                  <span className="font-semibold">{zoom}%</span>
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Math.min(175, z + 25))}
                    className="p-1 hover:text-slate-900"
                    title="Zoom in"
                  >
                    <ZoomIn className="w-3.5 h-3.5" />
                  </button>

                  {hasPageImages && previewPages.length > 1 && (
                    <>
                      <span className="text-slate-300">|</span>
                      <button
                        type="button"
                        onClick={() => setPageIdx((p) => Math.max(0, p - 1))}
                        disabled={pageIdx === 0}
                        className="p-1 hover:text-slate-900 disabled:opacity-30"
                        title="Previous page"
                      >
                        <ChevronLeft className="w-3.5 h-3.5" />
                      </button>
                      <span className="font-semibold">
                        Page {pageIdx + 1} / {previewPages.length}
                      </span>
                      <button
                        type="button"
                        onClick={() => setPageIdx((p) => Math.min(previewPages.length - 1, p + 1))}
                        disabled={pageIdx >= previewPages.length - 1}
                        className="p-1 hover:text-slate-900 disabled:opacity-30"
                        title="Next page"
                      >
                        <ChevronRight className="w-3.5 h-3.5" />
                      </button>
                    </>
                  )}

                  <span className="text-slate-300">|</span>
                  <a
                    href={estimate.preview_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-blue-700 hover:underline font-medium px-1"
                  >
                    <span>PDF</span>
                    <ExternalLink className="w-3 h-3" />
                  </a>
                </div>

                {/* Page Preview Frame */}
                <div className="w-full flex-1 bg-white rounded shadow-md border border-slate-300 overflow-auto max-h-[460px] flex items-start justify-center p-2">
                  {hasPageImages ? (
                    <img
                      src={previewPages[pageIdx]}
                      alt={`Print Preview Page ${pageIdx + 1}`}
                      className="max-w-full h-auto border border-slate-200 transition-transform"
                      style={{
                        width: `${zoom}%`,
                        filter: preferences.color_mode !== 'color' ? 'grayscale(100%)' : 'none'
                      }}
                    />
                  ) : (
                    <iframe
                      src={`${estimate.preview_url}#toolbar=0&navpanes=0&scrollbar=0`}
                      title="Document Print Preview"
                      className="w-full h-[380px] sm:h-[450px] border-0"
                    />
                  )}
                </div>
              </div>
            ) : (
              <div className="text-center p-6 text-slate-500">
                <FileText className="w-12 h-12 mx-auto text-slate-300 mb-2" />
                <p className="text-xs font-semibold">Generating print-ready PDF preview...</p>
              </div>
            )}
          </div>

          {/* Specifications & Summary Pane */}
          <div className="p-5 flex flex-col justify-between space-y-4 bg-white">
            <div className="space-y-4">
              <h4 className="font-bold text-slate-900 text-xs uppercase tracking-wider border-b border-slate-100 pb-2">
                Order Specifications
              </h4>

              <div className="space-y-2.5 text-xs text-slate-600">
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="font-medium">Printer:</span>
                  <span className="font-semibold text-slate-900">HP Smart Tank 585</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="font-medium">Paper Size:</span>
                  <span className="font-semibold text-slate-900">{preferences.paper_size} Plain Paper</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="font-medium">Color Mode:</span>
                  <span className="font-semibold text-slate-900 capitalize">
                    {preferences.color_mode === 'color' ? t.color : t.blackAndWhite}
                  </span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="font-medium">Copies:</span>
                  <span className="font-semibold text-slate-900">{preferences.copies}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="font-medium">Total Document Pages:</span>
                  <span className="font-semibold text-slate-900">{estimate?.total_pages || 1}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="font-medium">Paper Sheets Required:</span>
                  <span className="font-bold text-blue-700">{estimate?.estimated_sheets || 1} Sheets</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="font-medium">Duplex (Sides):</span>
                  <span className="text-slate-500">Single Sided (Hardware default)</span>
                </div>
              </div>

              {/* Price Calculation (if configured) */}
              {estimate && estimate.total_amount > 0 && (
                <div className="bg-blue-50 border border-blue-200 rounded-lg p-3">
                  <div className="flex justify-between items-center text-xs text-blue-900 font-medium">
                    <span>Estimated Total:</span>
                    <span className="text-base font-extrabold text-blue-800">
                      ₹{estimate.total_amount.toFixed(2)}
                    </span>
                  </div>
                  <p className="text-[11px] text-blue-600 mt-1">
                    Pay at counter upon collecting your prints.
                  </p>
                </div>
              )}

              {/* Offline Assurance Note */}
              <div className="bg-slate-50 border border-slate-200 rounded p-2.5 text-[11px] text-slate-600">
                <p className="font-semibold text-slate-800 mb-0.5">Local Network Printing</p>
                <p>
                  Sent over the local shop network. The job enters the queue and prints in sequence.
                </p>
              </div>
            </div>

            {/* Print Now CTA */}
            <div className="pt-3 border-t border-slate-200 space-y-2">
              {error && (
                <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-[11px] text-rose-700 flex items-start gap-1.5">
                  <AlertCircle className="w-3.5 h-3.5 flex-shrink-0 mt-0.5" />
                  <span>{error}</span>
                </div>
              )}
              <button
                type="button"
                onClick={onConfirmPrint}
                disabled={isSubmitting || !estimate}
                className="w-full py-3 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-bold text-sm shadow-md transition-all flex items-center justify-center space-x-2"
              >
                <Printer className="w-5 h-5" />
                <span>{isSubmitting ? t.submittingOrder : t.printNow}</span>
              </button>
              <button
                type="button"
                onClick={onClose}
                disabled={isSubmitting}
                className="w-full py-2 text-xs font-semibold text-slate-500 hover:text-slate-800"
              >
                Change Printing Settings
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
