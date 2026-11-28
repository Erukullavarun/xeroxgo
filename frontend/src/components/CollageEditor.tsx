import React, { useState, useEffect } from 'react';
import {
  RotateCw, Maximize2, Minimize2, Trash2, Sliders,
  ChevronLeft, ChevronRight, Check, Ruler, AlertCircle
} from 'lucide-react';
import { UploadedFileItem, CollageConfig, CollagePage, CollageSlot } from '../types';
import { Language, translations } from '../utils/translations';
import { ImageResizeEditor } from './ImageResizeEditor';

interface CollageEditorProps {
  files: UploadedFileItem[];
  lang: Language;
  onConfigChange: (config: CollageConfig) => void;
  onRemoveFile: (fileId: string) => void;
  onSwitchToIndividual?: () => void;
}

const SLOTS_PER_PAGE = 6; // Mandatory 2x3 layout

export const CollageEditor: React.FC<CollageEditorProps> = ({
  files,
  lang,
  onConfigChange,
  onRemoveFile,
  onSwitchToIndividual
}) => {
  const t = translations[lang];

  // Global layout parameters
  const [spacingMm, setSpacingMm] = useState<number>(4);
  const [marginMm, setMarginMm] = useState<number>(10);
  const [borderEnabled, setBorderEnabled] = useState<boolean>(false);

  // Active viewing page index (0-based)
  const [activePageIndex, setActivePageIndex] = useState<number>(0);

  // Active slot open in ImageResizeEditor modal
  const [editingSlot, setEditingSlot] = useState<{ pageIdx: number; slotIdx: number } | null>(null);

  // Drag-and-drop state
  const [draggedSlot, setDraggedSlot] = useState<{ pageIdx: number; slotIdx: number } | null>(null);

  // Internal state of pages and slots
  const [pages, setPages] = useState<CollagePage[]>([]);

  // Automatically recalculate pages when files change (1-6 -> 1 page, 7-12 -> 2 pages, etc.)
  useEffect(() => {
    const totalPagesNeeded = Math.max(1, Math.ceil(files.length / SLOTS_PER_PAGE));
    const newPages: CollagePage[] = [];

    for (let p = 0; p < totalPagesNeeded; p++) {
      const startIndex = p * SLOTS_PER_PAGE;
      const pageFiles = files.slice(startIndex, startIndex + SLOTS_PER_PAGE);
      const slots: CollageSlot[] = [];

      for (let s = 0; s < SLOTS_PER_PAGE; s++) {
        const file = pageFiles[s];
        if (file) {
          slots.push({
            slot_index: s,
            order_file_id: file.id,
            rotation: 0,
            fit_mode: 'fit'
          });
        }
      }

      newPages.push({
        page_number: p + 1,
        slots
      });
    }

    setPages(newPages);
    if (activePageIndex >= totalPagesNeeded) {
      setActivePageIndex(totalPagesNeeded - 1);
    }
  }, [files]);

  // Sync with parent
  useEffect(() => {
    if (pages.length > 0) {
      onConfigChange({
        pages,
        spacing_mm: spacingMm,
        margin_mm: marginMm,
        border_enabled: borderEnabled
      });
    }
  }, [pages, spacingMm, marginMm, borderEnabled]);

  const updateSlot = (pageIdx: number, slotIdx: number, updates: Partial<CollageSlot>) => {
    setPages((prevPages) => {
      const next = [...prevPages];
      const page = { ...next[pageIdx] };
      const sIndex = page.slots.findIndex((s) => s.slot_index === slotIdx);
      if (sIndex >= 0) {
        page.slots = [...page.slots];
        page.slots[sIndex] = { ...page.slots[sIndex], ...updates };
        next[pageIdx] = page;
      }
      return next;
    });
  };

  const handleApplyCustomSize = (updatedSlot: Partial<CollageSlot>, applyToAll: boolean = false) => {
    if (!editingSlot) return;
    if (applyToAll) {
      // Apply custom dimensions across all pages and slots
      setPages((prevPages) => {
        return prevPages.map((page) => ({
          ...page,
          slots: page.slots.map((s) => ({
            ...s,
            ...updatedSlot
          }))
        }));
      });
    } else {
      updateSlot(editingSlot.pageIdx, editingSlot.slotIdx, updatedSlot);
    }
  };

  const handleRotate = (pageIdx: number, slotIdx: number) => {
    const slot = pages[pageIdx]?.slots.find((s) => s.slot_index === slotIdx);
    if (!slot) return;
    const nextRot = (slot.rotation + 90) % 360;
    updateSlot(pageIdx, slotIdx, { rotation: nextRot });
  };

  const handleToggleFit = (pageIdx: number, slotIdx: number) => {
    const slot = pages[pageIdx]?.slots.find((s) => s.slot_index === slotIdx);
    if (!slot) return;
    const nextMode = slot.fit_mode === 'fit' ? 'fill' : 'fit';
    updateSlot(pageIdx, slotIdx, { fit_mode: nextMode, custom_width_mm: undefined, custom_height_mm: undefined });
  };

  // Drag and drop reordering
  const handleDragStart = (pageIdx: number, slotIdx: number) => {
    setDraggedSlot({ pageIdx, slotIdx });
  };

  const handleDrop = (targetPageIdx: number, targetSlotIdx: number) => {
    if (!draggedSlot) return;
    if (draggedSlot.pageIdx === targetPageIdx && draggedSlot.slotIdx === targetSlotIdx) return;

    setPages((prevPages) => {
      const next = JSON.parse(JSON.stringify(prevPages)) as CollagePage[];
      const sourcePage = next[draggedSlot.pageIdx];
      const targetPage = next[targetPageIdx];

      const sSlotIdx = sourcePage.slots.findIndex((s) => s.slot_index === draggedSlot.slotIdx);
      const tSlotIdx = targetPage.slots.findIndex((s) => s.slot_index === targetSlotIdx);

      if (sSlotIdx >= 0 && tSlotIdx >= 0) {
        const temp = { ...sourcePage.slots[sSlotIdx] };
        sourcePage.slots[sSlotIdx].order_file_id = targetPage.slots[tSlotIdx].order_file_id;
        targetPage.slots[tSlotIdx].order_file_id = temp.order_file_id;
      } else if (sSlotIdx >= 0 && tSlotIdx === -1) {
        const moved = sourcePage.slots.splice(sSlotIdx, 1)[0];
        moved.slot_index = targetSlotIdx;
        targetPage.slots.push(moved);
      }

      return next;
    });

    setDraggedSlot(null);
  };

  const currentPage = pages[activePageIndex];
  const totalPages = pages.length;

  // Selected file for ImageResizeEditor
  const editingFile = editingSlot
    ? files.find(
        (f) =>
          f.id ===
          pages[editingSlot.pageIdx]?.slots.find((s) => s.slot_index === editingSlot.slotIdx)?.order_file_id
      )
    : null;
  const editingSlotData = editingSlot
    ? pages[editingSlot.pageIdx]?.slots.find((s) => s.slot_index === editingSlot.slotIdx)
    : undefined;

  return (
    <div className="bg-white border border-slate-200 rounded-lg p-4 shadow-sm space-y-4">
      {/* Title & Toolbar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-100">
        <div>
          <h3 className="font-bold text-slate-900 text-sm flex items-center gap-2">
            {t.collageTitle}
            <span className="text-[11px] font-semibold bg-brand-50 text-brand-700 px-2.5 py-0.5 rounded-full border border-brand-200">
              2 Columns × 3 Rows (A4)
            </span>
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Click any image or use the ruler icon to customize exact print dimensions (e.g. Passport 35×45mm).
          </p>
        </div>

        {/* Global Spacing and Margin Controls */}
        <div className="flex flex-wrap items-center gap-3 text-xs bg-slate-50 p-2 rounded-lg border border-slate-200">
          <div className="flex items-center gap-1.5">
            <span className="text-slate-500">{t.spacing}:</span>
            <input
              type="range"
              min="0"
              max="15"
              value={spacingMm}
              onChange={(e) => setSpacingMm(Number(e.target.value))}
              className="w-16 accent-brand-700 h-1 bg-slate-200 rounded cursor-pointer"
            />
            <span className="font-medium text-slate-700 w-6">{spacingMm}mm</span>
          </div>

          <div className="flex items-center gap-1.5">
            <span className="text-slate-500">{t.margins}:</span>
            <input
              type="range"
              min="5"
              max="25"
              value={marginMm}
              onChange={(e) => setMarginMm(Number(e.target.value))}
              className="w-16 accent-brand-700 h-1 bg-slate-200 rounded cursor-pointer"
            />
            <span className="font-medium text-slate-700 w-6">{marginMm}mm</span>
          </div>

          <label className="flex items-center gap-1.5 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={borderEnabled}
              onChange={(e) => setBorderEnabled(e.target.checked)}
              className="rounded text-brand-700 focus:ring-brand-700 h-3.5 w-3.5"
            />
            <span className="text-slate-600 font-medium">{t.borders}</span>
          </label>
        </div>
      </div>

      {/* Multi-Page Navigation Tabs */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between bg-slate-50 p-1.5 rounded-md border border-slate-200 text-xs">
          <div className="flex items-center gap-1.5 overflow-x-auto">
            {pages.map((p, idx) => (
              <button
                key={p.page_number}
                type="button"
                onClick={() => setActivePageIndex(idx)}
                className={`px-3 py-1.5 rounded font-semibold transition-colors flex items-center gap-1 ${
                  activePageIndex === idx
                    ? 'bg-brand-700 text-white shadow-sm'
                    : 'text-slate-600 hover:bg-slate-200'
                }`}
              >
                {t.pageNumber} {p.page_number}
                <span className="text-[10px] opacity-80">({p.slots.length}/6)</span>
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1">
            <button
              type="button"
              disabled={activePageIndex === 0}
              onClick={() => setActivePageIndex((p) => Math.max(0, p - 1))}
              className="p-1 rounded text-slate-500 hover:bg-slate-200 disabled:opacity-30"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="text-slate-600 font-medium">
              {activePageIndex + 1} / {totalPages}
            </span>
            <button
              type="button"
              disabled={activePageIndex === totalPages - 1}
              onClick={() => setActivePageIndex((p) => Math.min(totalPages - 1, p + 1))}
              className="p-1 rounded text-slate-500 hover:bg-slate-200 disabled:opacity-30"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* A4 Portrait Collage Canvas Simulation (Aspect Ratio 210:297) */}
      <div className="flex justify-center bg-slate-100 p-4 sm:p-6 rounded-lg overflow-x-auto">
        <div
          className="bg-white shadow-md border border-slate-300 relative transition-all"
          style={{
            width: '380px',
            height: '537px', // 380 * (297 / 210) = 537px (Exact A4 proportion)
            padding: `${(marginMm / 210) * 380}px`
          }}
        >
          {/* 2 Columns x 3 Rows Grid */}
          <div
            className="w-full h-full grid grid-cols-2 grid-rows-3"
            style={{
              gap: `${(spacingMm / 210) * 380}px`
            }}
          >
            {[0, 1, 2, 3, 4, 5].map((slotIndex) => {
              const slot = currentPage?.slots.find((s) => s.slot_index === slotIndex);
              const fileItem = files.find((f) => f.id === slot?.order_file_id);

              return (
                <div
                  key={slotIndex}
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={() => handleDrop(activePageIndex, slotIndex)}
                  className={`relative rounded border overflow-hidden flex items-center justify-center bg-slate-50 transition-all ${
                    borderEnabled ? 'border-slate-300' : 'border-dashed border-slate-200'
                  } ${slot ? 'group hover:border-brand-500 cursor-pointer' : 'opacity-60'}`}
                  onClick={() => {
                    if (slot && fileItem) {
                      setEditingSlot({ pageIdx: activePageIndex, slotIdx: slotIndex });
                    }
                  }}
                >
                  {slot && fileItem ? (
                    <>
                      <img
                        src={fileItem.thumbnail_url || `/api/files/preview/${fileItem.id}`}
                        alt={fileItem.original_filename}
                        draggable
                        onDragStart={(e) => {
                          e.stopPropagation();
                          handleDragStart(activePageIndex, slotIndex);
                        }}
                        className={`w-full h-full transition-transform ${
                          slot.fit_mode === 'fill' ? 'object-cover' : 'object-contain'
                        }`}
                        style={{
                          transform: `rotate(${slot.rotation}deg)`
                        }}
                      />

                      {/* Dimension Badge in bottom left */}
                      <span className="absolute bottom-1 left-1 bg-black/75 text-white text-[9px] font-mono px-1.5 py-0.5 rounded backdrop-blur-sm pointer-events-none">
                        {slot.custom_width_mm && slot.custom_height_mm
                          ? `${slot.custom_width_mm}×${slot.custom_height_mm}mm`
                          : slot.fit_mode.toUpperCase()}
                      </span>

                      {/* Hover Overlay Controls */}
                      <div
                        className="absolute inset-0 bg-slate-900/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center gap-1.5 p-1"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <button
                          type="button"
                          onClick={() => setEditingSlot({ pageIdx: activePageIndex, slotIdx: slotIndex })}
                          title="Resize Physical Dimensions"
                          className="p-1 bg-brand-700 hover:bg-brand-800 text-white rounded shadow-sm text-xs flex items-center gap-1"
                        >
                          <Ruler className="w-3.5 h-3.5" />
                        </button>

                        <button
                          type="button"
                          onClick={() => handleRotate(activePageIndex, slotIndex)}
                          title={t.rotate}
                          className="p-1 bg-white/90 hover:bg-white text-slate-800 rounded shadow-sm text-xs"
                        >
                          <RotateCw className="w-3.5 h-3.5" />
                        </button>

                        <button
                          type="button"
                          onClick={() => handleToggleFit(activePageIndex, slotIndex)}
                          title={slot.fit_mode === 'fit' ? 'Switch to Fill' : 'Switch to Fit'}
                          className="p-1 bg-white/90 hover:bg-white text-slate-800 rounded shadow-sm text-xs"
                        >
                          {slot.fit_mode === 'fit' ? (
                            <Maximize2 className="w-3.5 h-3.5" />
                          ) : (
                            <Minimize2 className="w-3.5 h-3.5" />
                          )}
                        </button>

                        <button
                          type="button"
                          onClick={() => onRemoveFile(fileItem.id)}
                          title={t.removeFile}
                          className="p-1 bg-red-600 hover:bg-red-700 text-white rounded shadow-sm text-xs"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </>
                  ) : (
                    <div className="text-center p-2 text-slate-400">
                      <span className="text-[10px] font-medium block">Blank Position</span>
                      <span className="text-[8px] opacity-70">Slot #{slotIndex + 1}</span>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Advanced Physical Dimension Editor Modal */}
      {editingSlot && editingFile && (
        <ImageResizeEditor
          file={editingFile}
          slot={editingSlotData}
          isCollageMode={true}
          cellMaxW_mm={93.0}
          cellMaxH_mm={89.6}
          lang={lang}
          onApply={handleApplyCustomSize}
          onSwitchToIndividual={onSwitchToIndividual}
          onClose={() => setEditingSlot(null)}
        />
      )}
    </div>
  );
};
