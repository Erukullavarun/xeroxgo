import React, { useState, useEffect } from 'react';
import {
  X, RotateCw, Trash2, ArrowLeft, ArrowRight, Check,
  Sliders, RefreshCw, ZoomIn, ZoomOut, Move, Scissors, FileText, Undo2
} from 'lucide-react';
import { UploadedFileItem, DocumentPageItem } from '../types';
import { Language, translations } from '../utils/translations';
import { getDocumentPages, editDocument } from '../services/api';

interface DocumentEditorModalProps {
  file: UploadedFileItem;
  isOpen: boolean;
  lang: Language;
  onClose: () => void;
  onSaved: (updatedFile: UploadedFileItem) => void;
}

export const DocumentEditorModal: React.FC<DocumentEditorModalProps> = ({
  file,
  isOpen,
  lang,
  onClose,
  onSaved
}) => {
  const t = translations[lang];

  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Pages state
  const [pages, setPages] = useState<DocumentPageItem[]>([]);
  // Current page order: array of original page_index
  const [pageOrder, setPageOrder] = useState<number[]>([]);
  // Set of deleted original page_index
  const [deletedPages, setDeletedPages] = useState<Set<number>>(new Set());
  // Mapping of page_index -> extra rotation (0, 90, 180, 270)
  const [pageRotations, setPageRotations] = useState<Record<number, number>>({});
  // Selected page for detailed inspection
  const [selectedPageIndex, setSelectedPageIndex] = useState<number | null>(null);

  // Document layout adjustments
  const [orientation, setOrientation] = useState<'portrait' | 'landscape'>('portrait');
  const [marginMm, setMarginMm] = useState<number>(0);
  const [scalePercent, setScalePercent] = useState<number>(100);

  // Load document pages on open
  useEffect(() => {
    if (!isOpen) return;
    setIsLoading(true);
    setError(null);

    getDocumentPages(file.id)
      .then((res) => {
        setPages(res.pages);
        setPageOrder(res.pages.map((p) => p.page_index));
        setDeletedPages(new Set());
        setPageRotations({});
        setSelectedPageIndex(res.pages.length > 0 ? res.pages[0].page_index : null);
      })
      .catch((err) => {
        setError(err.message || 'Could not load document pages');
      })
      .finally(() => {
        setIsLoading(false);
      });
  }, [isOpen, file.id]);

  if (!isOpen) return null;

  // Move page left
  const handleMoveLeft = (currentPos: number) => {
    if (currentPos <= 0) return;
    const nextOrder = [...pageOrder];
    const temp = nextOrder[currentPos - 1];
    nextOrder[currentPos - 1] = nextOrder[currentPos];
    nextOrder[currentPos] = temp;
    setPageOrder(nextOrder);
  };

  // Move page right
  const handleMoveRight = (currentPos: number) => {
    if (currentPos >= pageOrder.length - 1) return;
    const nextOrder = [...pageOrder];
    const temp = nextOrder[currentPos + 1];
    nextOrder[currentPos + 1] = nextOrder[currentPos];
    nextOrder[currentPos] = temp;
    setPageOrder(nextOrder);
  };

  // Toggle page deletion
  const handleToggleDelete = (pIdx: number) => {
    const next = new Set(deletedPages);
    if (next.has(pIdx)) {
      next.delete(pIdx);
    } else {
      // Prevent deleting ALL pages
      if (next.size >= pageOrder.length - 1) {
        return;
      }
      next.add(pIdx);
    }
    setDeletedPages(next);
  };

  // Rotate individual page by 90 deg
  const handleRotatePage = (pIdx: number) => {
    const current = pageRotations[pIdx] || 0;
    const next = (current + 90) % 360;
    setPageRotations((prev) => ({ ...prev, [pIdx]: next }));
  };

  // Rotate all pages by 90 deg
  const handleRotateAll = () => {
    const nextMap: Record<number, number> = {};
    pageOrder.forEach((pIdx) => {
      const current = pageRotations[pIdx] || 0;
      nextMap[pIdx] = (current + 90) % 360;
    });
    setPageRotations(nextMap);
  };

  // Reset modifications
  const handleReset = () => {
    setPageOrder(pages.map((p) => p.page_index));
    setDeletedPages(new Set());
    setPageRotations({});
    setOrientation('portrait');
    setMarginMm(0);
    setScalePercent(100);
  };

  // Save changes
  const handleSave = async () => {
    setIsSaving(true);
    setError(null);

    try {
      const activeOrder = pageOrder.filter((idx) => !deletedPages.has(idx));
      const rotPayload: Record<string, number> = {};
      Object.entries(pageRotations).forEach(([k, v]) => {
        if (v !== 0) rotPayload[k] = v;
      });

      const res = await editDocument({
        file_id: file.id,
        action: 'modify',
        page_order: activeOrder,
        delete_pages: Array.from(deletedPages),
        page_rotations: Object.keys(rotPayload).length > 0 ? rotPayload : undefined,
        orientation,
        margin_mm: marginMm,
        scaling: scalePercent === 100 ? 'actual' : 'custom',
        scale_percent: scalePercent
      });

      onSaved({
        ...file,
        page_count: res.page_count,
        thumbnail_url: res.preview_url || file.thumbnail_url
      });
      onClose();
    } catch (err: any) {
      setError(err.message || 'Failed to save document modifications');
    } finally {
      setIsSaving(false);
    }
  };

  const activePagesCount = pageOrder.filter((idx) => !deletedPages.has(idx)).length;

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/70 backdrop-blur-xs flex items-center justify-center p-2 sm:p-4">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 max-w-4xl w-full max-h-[94vh] flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-4 sm:px-6 py-3.5 border-b border-slate-200 flex items-center justify-between bg-slate-50 flex-shrink-0">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-lg bg-blue-100 text-blue-700 flex items-center justify-center flex-shrink-0">
              <FileText className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <h2 className="text-base font-bold text-slate-900 truncate">
                {t.docEditorTitle}
              </h2>
              <p className="text-xs text-slate-500 truncate">
                {file.original_filename} • {activePagesCount} {activePagesCount === 1 ? 'page' : 'pages'}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isSaving}
            className="p-2 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Global Toolbar */}
        <div className="px-4 sm:px-6 py-2.5 bg-white border-b border-slate-100 flex flex-wrap items-center justify-between gap-2 text-xs flex-shrink-0">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleRotateAll}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 text-slate-700 font-medium transition-colors"
            >
              <RotateCw className="w-3.5 h-3.5" />
              <span>{t.rotateAll}</span>
            </button>
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 text-slate-500 font-medium transition-colors"
            >
              <Undo2 className="w-3.5 h-3.5" />
              <span>Reset</span>
            </button>
          </div>

          <div className="flex items-center gap-3">
            {/* Orientation */}
            <div className="flex items-center gap-1 bg-slate-100 p-0.5 rounded-lg">
              <button
                type="button"
                onClick={() => setOrientation('portrait')}
                className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                  orientation === 'portrait' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600'
                }`}
              >
                Portrait
              </button>
              <button
                type="button"
                onClick={() => setOrientation('landscape')}
                className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                  orientation === 'landscape' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600'
                }`}
              >
                Landscape
              </button>
            </div>
          </div>
        </div>

        {/* Body: Pages Grid */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-6 bg-slate-50/50">
          {error && (
            <div className="mb-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs font-medium">
              {error}
            </div>
          )}

          {isLoading ? (
            <div className="py-20 flex flex-col items-center justify-center text-slate-400 gap-3">
              <RefreshCw className="w-8 h-8 animate-spin text-blue-700" />
              <p className="text-sm font-medium">Loading document pages...</p>
            </div>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-4">
              {pageOrder.map((origIdx, pos) => {
                const pageItem = pages.find((p) => p.page_index === origIdx);
                const isDeleted = deletedPages.has(origIdx);
                const rotation = pageRotations[origIdx] || 0;

                return (
                  <div
                    key={origIdx}
                    className={`relative flex flex-col rounded-xl border transition-all overflow-hidden bg-white ${
                      isDeleted
                        ? 'opacity-40 border-rose-200 bg-rose-50/20'
                        : 'border-slate-200 hover:border-blue-500 shadow-xs'
                    }`}
                  >
                    {/* Thumbnail Card */}
                    <div className="relative aspect-[3/4] bg-slate-100 flex items-center justify-center overflow-hidden p-2">
                      {pageItem?.thumbnail_url ? (
                        <img
                          src={pageItem.thumbnail_url}
                          alt={`Page ${pos + 1}`}
                          className="max-h-full max-w-full object-contain transition-transform duration-200 shadow-xs"
                          style={{ transform: `rotate(${rotation}deg)` }}
                        />
                      ) : (
                        <div className="text-center text-slate-400 text-xs">
                          Page {origIdx + 1}
                        </div>
                      )}

                      {/* Deleted Overlay Badge */}
                      {isDeleted && (
                        <div className="absolute inset-0 bg-rose-900/20 backdrop-blur-[1px] flex items-center justify-center">
                          <span className="px-2.5 py-1 rounded-md bg-rose-600 text-white text-[11px] font-bold tracking-wider uppercase shadow-xs">
                            Deleted
                          </span>
                        </div>
                      )}

                      {/* Page Number Badge */}
                      <div className="absolute top-2 left-2 px-2 py-0.5 rounded-md bg-slate-900/75 text-white text-[11px] font-semibold">
                        {pos + 1}
                      </div>
                    </div>

                    {/* Page Action Bar */}
                    <div className="p-2 border-t border-slate-100 flex items-center justify-between gap-1 text-slate-600">
                      {/* Move controls */}
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => handleMoveLeft(pos)}
                          disabled={pos === 0 || isDeleted}
                          className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-600 disabled:opacity-30 disabled:pointer-events-none"
                          title="Move Left"
                        >
                          <ArrowLeft className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleMoveRight(pos)}
                          disabled={pos === pageOrder.length - 1 || isDeleted}
                          className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-600 disabled:opacity-30 disabled:pointer-events-none"
                          title="Move Right"
                        >
                          <ArrowRight className="w-3.5 h-3.5" />
                        </button>
                      </div>

                      {/* Rotate & Delete controls */}
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => handleRotatePage(origIdx)}
                          disabled={isDeleted}
                          className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-700 disabled:opacity-30"
                          title="Rotate 90°"
                        >
                          <RotateCw className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleToggleDelete(origIdx)}
                          className={`p-1.5 rounded-lg transition-colors ${
                            isDeleted
                              ? 'text-blue-600 hover:bg-blue-50 font-semibold'
                              : 'text-slate-400 hover:text-rose-600 hover:bg-rose-50'
                          }`}
                          title={isDeleted ? 'Restore Page' : 'Delete Page'}
                        >
                          {isDeleted ? <Check className="w-3.5 h-3.5" /> : <Trash2 className="w-3.5 h-3.5" />}
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Footer Bar */}
        <div className="px-4 sm:px-6 py-3.5 border-t border-slate-200 bg-white flex items-center justify-between gap-3 flex-shrink-0">
          <button
            type="button"
            onClick={onClose}
            disabled={isSaving}
            className="h-11 px-4 rounded-xl border border-slate-200 text-slate-700 hover:bg-slate-50 font-medium text-sm transition-colors"
          >
            Cancel
          </button>

          <button
            type="button"
            onClick={handleSave}
            disabled={isSaving || activePagesCount === 0}
            className="h-11 px-6 rounded-xl bg-blue-700 hover:bg-blue-800 text-white font-medium text-sm transition-colors shadow-xs flex items-center gap-2 disabled:opacity-50"
          >
            {isSaving ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                <span>Applying changes...</span>
              </>
            ) : (
              <>
                <Check className="w-4 h-4" />
                <span>{t.saveChanges} ({activePagesCount} {activePagesCount === 1 ? 'Page' : 'Pages'})</span>
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};
