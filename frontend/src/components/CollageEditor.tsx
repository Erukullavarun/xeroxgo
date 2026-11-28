import React, { useState, useEffect } from 'react';
import {
  RotateCw, Trash2, Sliders, ChevronLeft, ChevronRight, Check,
  AlertTriangle, Undo2, Redo2, Maximize2, Minimize2, Move,
  Crop, Ruler, RefreshCw, Sparkles, Image as ImageIcon
} from 'lucide-react';
import { UploadedFileItem, CollageConfig, CollagePage, CollageSlot } from '../types';
import { Language, translations } from '../utils/translations';
import { DimensionInput } from './DimensionInput';

interface CollageEditorProps {
  files: UploadedFileItem[];
  lang: Language;
  onConfigChange: (config: CollageConfig) => void;
  onRemoveFile: (fileId: string) => void;
  onSwitchToIndividual?: () => void;
}

const SLOTS_PER_PAGE = 6; // Mandatory 2 columns x 3 rows on A4 portrait

export const CollageEditor: React.FC<CollageEditorProps> = ({
  files,
  lang,
  onConfigChange,
  onRemoveFile,
  onSwitchToIndividual,
}) => {
  const t = translations[lang];

  // Global layout settings
  const [spacingMm, setSpacingMm] = useState<number>(4);
  const [marginMm, setMarginMm] = useState<number>(10);
  const [borderEnabled, setBorderEnabled] = useState<boolean>(false);

  // Pagination (0-based)
  const [activePageIndex, setActivePageIndex] = useState<number>(0);

  // Active selected slot
  const [selectedSlotKey, setSelectedSlotKey] = useState<{ pageIdx: number; slotIdx: number } | null>(null);

  // Unit selector (mm, cm, in)
  const [unit, setUnit] = useState<'mm' | 'cm' | 'in'>('mm');

  // Pages & Slots state
  const [pages, setPages] = useState<CollagePage[]>([]);

  // History for Undo / Redo
  const [history, setHistory] = useState<CollagePage[][]>([]);
  const [historyIndex, setHistoryIndex] = useState<number>(-1);

  // Mobile drawer state
  const [isMobilePanelOpen, setIsMobilePanelOpen] = useState(false);

  // Automatically recalculate pages when files change (6->1, 7->2, 12->2, 13->3, 24->4)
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
            width_mm: 85,
            height_mm: 80,
            rotation: 0,
            fit_mode: 'fit',
            aspect_ratio_locked: true,
          });
        }
      }

      newPages.push({
        page_number: p + 1,
        slots,
      });
    }

    setPages(newPages);
    setHistory([newPages]);
    setHistoryIndex(0);

    if (activePageIndex >= totalPagesNeeded) {
      setActivePageIndex(totalPagesNeeded - 1);
    }
  }, [files]);

  // Sync state upstream
  useEffect(() => {
    if (pages.length > 0) {
      onConfigChange({
        pages,
        spacing_mm: spacingMm,
        margin_mm: marginMm,
        border_enabled: borderEnabled,
      });
    }
  }, [pages, spacingMm, marginMm, borderEnabled]);

  // Push history snapshot
  const pushHistory = (newPages: CollagePage[]) => {
    const nextHistory = history.slice(0, historyIndex + 1);
    nextHistory.push(newPages);
    setHistory(nextHistory);
    setHistoryIndex(nextHistory.length - 1);
  };

  const handleUndo = () => {
    if (historyIndex > 0) {
      const prev = history[historyIndex - 1];
      setPages(prev);
      setHistoryIndex(historyIndex - 1);
    }
  };

  const handleRedo = () => {
    if (historyIndex < history.length - 1) {
      const next = history[historyIndex + 1];
      setPages(next);
      setHistoryIndex(historyIndex + 1);
    }
  };

  // Find slot data
  const getSlot = (pageIdx: number, slotIdx: number): CollageSlot | undefined => {
    return pages[pageIdx]?.slots.find((s) => s.slot_index === slotIdx);
  };

  const updateSelectedSlot = (updates: Partial<CollageSlot>) => {
    if (!selectedSlotKey) return;
    const { pageIdx, slotIdx } = selectedSlotKey;

    setPages((prevPages) => {
      const next = [...prevPages];
      const page = { ...next[pageIdx] };
      const sIndex = page.slots.findIndex((s) => s.slot_index === slotIdx);
      if (sIndex >= 0) {
        page.slots = [...page.slots];
        page.slots[sIndex] = { ...page.slots[sIndex], ...updates };
        next[pageIdx] = page;
        pushHistory(next);
      }
      return next;
    });
  };

  // Rotate selected slot
  const handleRotate = () => {
    if (!selectedSlotKey) return;
    const slot = getSlot(selectedSlotKey.pageIdx, selectedSlotKey.slotIdx);
    if (!slot) return;
    const nextRot = ((slot.rotation || 0) + 90) % 360;
    updateSelectedSlot({ rotation: nextRot });
  };

  // Toggle fit / fill
  const handleToggleFit = () => {
    if (!selectedSlotKey) return;
    const slot = getSlot(selectedSlotKey.pageIdx, selectedSlotKey.slotIdx);
    if (!slot) return;
    const nextFit = slot.fit_mode === 'fit' ? 'fill' : 'fit';
    updateSelectedSlot({ fit_mode: nextFit });
  };

  // Apply size to all slots
  const handleApplySizeToAll = () => {
    if (!selectedSlotKey) return;
    const current = getSlot(selectedSlotKey.pageIdx, selectedSlotKey.slotIdx);
    if (!current) return;

    setPages((prevPages) => {
      const next = prevPages.map((page) => ({
        ...page,
        slots: page.slots.map((s) => ({
          ...s,
          width_mm: current.width_mm,
          height_mm: current.height_mm,
          aspect_ratio_locked: current.aspect_ratio_locked,
        })),
      }));
      pushHistory(next);
      return next;
    });
  };

  const selectedSlot = selectedSlotKey ? getSlot(selectedSlotKey.pageIdx, selectedSlotKey.slotIdx) : undefined;
  const selectedFile = selectedSlot ? files.find((f) => f.id === selectedSlot.order_file_id) : undefined;

  // DPI calculation: image width px / (width mm / 25.4)
  const calcDpi = (slot?: CollageSlot, file?: UploadedFileItem): number => {
    if (!slot || !file) return 300;
    const widthInches = (slot.width_mm || 85) / 25.4;
    return widthInches > 0 ? (1200 / widthInches) : 300;
  };

  const isLowDpi = calcDpi(selectedSlot, selectedFile) < 150;

  return (
    <div className="flex flex-col gap-4 bg-slate-50 border border-slate-200 rounded-2xl p-4 sm:p-6">
      {/* Top Header: Title, Pagination & Undo/Redo */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            6-Image Collage Editor (A4)
          </h2>
          <p className="text-xs text-slate-500">
            2 columns × 3 rows • Max 6 photos per page • Unused slots remain blank
          </p>
        </div>

        <div className="flex items-center gap-2">
          {/* Undo / Redo */}
          <div className="flex items-center rounded-lg border border-slate-200 bg-white p-0.5">
            <button
              type="button"
              onClick={handleUndo}
              disabled={historyIndex <= 0}
              aria-label="Undo"
              className="p-1.5 rounded text-slate-600 hover:text-slate-900 disabled:opacity-30 disabled:pointer-events-none"
            >
              <Undo2 className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={handleRedo}
              disabled={historyIndex >= history.length - 1}
              aria-label="Redo"
              className="p-1.5 rounded text-slate-600 hover:text-slate-900 disabled:opacity-30 disabled:pointer-events-none"
            >
              <Redo2 className="w-4 h-4" />
            </button>
          </div>

          {/* Page Navigator */}
          <div className="flex items-center gap-1.5 bg-white border border-slate-200 rounded-lg px-2 py-1 text-xs font-medium">
            <button
              type="button"
              disabled={activePageIndex === 0}
              onClick={() => setActivePageIndex(activePageIndex - 1)}
              className="p-1 rounded text-slate-600 hover:text-slate-900 disabled:opacity-30 disabled:pointer-events-none"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span>
              Page {activePageIndex + 1} of {pages.length}
            </span>
            <button
              type="button"
              disabled={activePageIndex >= pages.length - 1}
              onClick={() => setActivePageIndex(activePageIndex + 1)}
              className="p-1 rounded text-slate-600 hover:text-slate-900 disabled:opacity-30 disabled:pointer-events-none"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Main Layout: 3 Columns on Desktop, Stacked on Mobile */}
      <div className="grid grid-cols-1 lg:grid-cols-[220px_1fr_280px] gap-5 items-start">
        {/* Left Sidebar: Uploaded Images Picker */}
        <div className="hidden lg:flex flex-col gap-2 bg-white border border-slate-200 rounded-xl p-3 max-h-[560px] overflow-y-auto">
          <span className="text-xs font-semibold text-slate-700 px-1">
            Photos ({files.length})
          </span>
          <div className="flex flex-col gap-1.5">
            {files.map((f) => (
              <div
                key={f.id}
                className="flex items-center gap-2 p-1.5 rounded-lg border border-slate-100 hover:border-slate-200 bg-slate-50/50 text-xs"
              >
                <div className="w-8 h-8 rounded bg-slate-200 overflow-hidden flex-shrink-0 flex items-center justify-center">
                  {f.thumbnail_url ? (
                    <img src={f.thumbnail_url} alt="" className="w-full h-full object-cover" />
                  ) : (
                    <ImageIcon className="w-4 h-4 text-slate-400" />
                  )}
                </div>
                <span className="truncate flex-1 font-medium text-slate-800">
                  {f.original_filename}
                </span>
                <button
                  type="button"
                  onClick={() => onRemoveFile(f.id)}
                  className="text-slate-400 hover:text-rose-600 p-1"
                  title="Remove"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Center Workspace: A4 Paper Preview Canvas (2 x 3 Grid) */}
        <div className="flex flex-col items-center justify-center bg-slate-200/60 border border-slate-300 rounded-xl p-4 sm:p-6 overflow-hidden">
          {/* A4 Sheet Container (210 x 297 mm Aspect Ratio = 1 : 1.414) */}
          <div
            className="w-full max-w-[420px] aspect-[1/1.414] bg-white rounded shadow-sm border border-slate-300 p-3 sm:p-4 grid grid-cols-2 grid-rows-3 gap-2 relative transition-all"
            style={{
              padding: `${marginMm / 2}px`,
              gap: `${spacingMm / 2}px`,
            }}
          >
            {/* 6 Fixed Slots */}
            {Array.from({ length: SLOTS_PER_PAGE }).map((_, slotIdx) => {
              const slot = getSlot(activePageIndex, slotIdx);
              const file = slot ? files.find((f) => f.id === slot.order_file_id) : undefined;
              const isSelected = selectedSlotKey?.pageIdx === activePageIndex && selectedSlotKey?.slotIdx === slotIdx;

              return (
                <div
                  key={slotIdx}
                  onClick={() => {
                    if (slot) {
                      setSelectedSlotKey({ pageIdx: activePageIndex, slotIdx });
                      setIsMobilePanelOpen(true);
                    }
                  }}
                  className={`relative rounded-md overflow-hidden flex items-center justify-center transition-all cursor-pointer ${
                    isSelected
                      ? 'ring-2 ring-blue-700 bg-blue-50/20'
                      : 'hover:border-slate-300 bg-slate-50/50 border border-dashed border-slate-200'
                  } ${borderEnabled ? 'border-solid border-slate-400' : ''}`}
                >
                  {file ? (
                    <div className="relative w-full h-full flex items-center justify-center overflow-hidden p-1">
                      <img
                        src={file.thumbnail_url || URL.createObjectURL(file as any)}
                        alt=""
                        className={`max-w-full max-h-full transition-transform ${
                          slot?.fit_mode === 'fill' ? 'object-cover w-full h-full' : 'object-contain'
                        }`}
                        style={{
                          transform: `rotate(${slot?.rotation || 0}deg)`,
                        }}
                      />

                      {/* Visible Resizing Outline when Selected */}
                      {isSelected && (
                        <div className="absolute inset-1 border-2 border-blue-600 rounded pointer-events-none">
                          <span className="absolute -top-1.5 -left-1.5 w-3 h-3 bg-blue-700 border-2 border-white rounded-full" />
                          <span className="absolute -top-1.5 -right-1.5 w-3 h-3 bg-blue-700 border-2 border-white rounded-full" />
                          <span className="absolute -bottom-1.5 -left-1.5 w-3 h-3 bg-blue-700 border-2 border-white rounded-full" />
                          <span className="absolute -bottom-1.5 -right-1.5 w-3 h-3 bg-blue-700 border-2 border-white rounded-full" />
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="text-center p-2 text-slate-300 text-xs">
                      <span className="block text-slate-400 font-mono text-[11px]">#{slotIdx + 1}</span>
                      <span className="text-[10px]">Blank</span>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <span className="text-[11px] text-slate-500 mt-2 font-mono">
            A4 Portrait (210 × 297 mm) • HP Smart Tank 585
          </span>
        </div>

        {/* Right Sidebar: Selected Image Properties & Global Page Controls */}
        <div className="flex flex-col gap-4">
          {selectedSlot ? (
            <DimensionInput
              widthMm={selectedSlot.width_mm || 85}
              heightMm={selectedSlot.height_mm || 80}
              unit={unit}
              aspectRatioLocked={selectedSlot.aspect_ratio_locked ?? true}
              onWidthChange={(w) => updateSelectedSlot({ width_mm: w })}
              onHeightChange={(h) => updateSelectedSlot({ height_mm: h })}
              onUnitChange={setUnit}
              onToggleAspectLock={() =>
                updateSelectedSlot({ aspect_ratio_locked: !selectedSlot.aspect_ratio_locked })
              }
              onApplyPreset={(w, h) =>
                updateSelectedSlot({ width_mm: w, height_mm: h })
              }
              onApplyToAll={handleApplySizeToAll}
              lowDpi={isLowDpi}
              dpi={calcDpi(selectedSlot, selectedFile)}
            />
          ) : (
            <div className="p-4 bg-white border border-slate-200 rounded-xl text-center text-xs text-slate-500">
              <Sliders className="w-6 h-6 text-slate-400 mx-auto mb-1.5" />
              <span>Tap any photo in the A4 grid to customize its physical dimensions.</span>
            </div>
          )}

          {/* Quick Toolbar for Selected Slot */}
          {selectedSlot && (
            <div className="grid grid-cols-3 gap-2 bg-white border border-slate-200 rounded-xl p-2.5">
              <button
                type="button"
                onClick={handleRotate}
                className="flex flex-col items-center justify-center p-2 rounded-lg bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-medium transition-colors"
                title="Rotate 90°"
              >
                <RotateCw className="w-4 h-4 mb-1 text-slate-600" />
                <span>Rotate</span>
              </button>
              <button
                type="button"
                onClick={handleToggleFit}
                className="flex flex-col items-center justify-center p-2 rounded-lg bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-medium transition-colors"
                title="Toggle Fit / Fill"
              >
                {selectedSlot.fit_mode === 'fill' ? (
                  <Minimize2 className="w-4 h-4 mb-1 text-slate-600" />
                ) : (
                  <Maximize2 className="w-4 h-4 mb-1 text-slate-600" />
                )}
                <span>{selectedSlot.fit_mode === 'fill' ? 'Fit' : 'Fill'}</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  if (selectedFile) onRemoveFile(selectedFile.id);
                  setSelectedSlotKey(null);
                }}
                className="flex flex-col items-center justify-center p-2 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs font-medium transition-colors"
                title="Remove Photo"
              >
                <Trash2 className="w-4 h-4 mb-1 text-rose-600" />
                <span>Delete</span>
              </button>
            </div>
          )}

          {/* Global Sheet Settings: Spacing, Margins, Borders */}
          <div className="flex flex-col gap-3 bg-white border border-slate-200 rounded-xl p-3.5 text-xs">
            <span className="font-semibold text-slate-900 border-b border-slate-100 pb-1.5">
              Page Spacing & Borders
            </span>

            {/* Spacing Slider */}
            <div className="flex flex-col gap-1">
              <div className="flex justify-between text-slate-600">
                <span>Spacing between photos:</span>
                <span className="font-medium text-slate-900">{spacingMm} mm</span>
              </div>
              <input
                type="range"
                min="0"
                max="15"
                value={spacingMm}
                onChange={(e) => setSpacingMm(parseInt(e.target.value, 10))}
                className="w-full accent-blue-700"
              />
            </div>

            {/* Margin Slider */}
            <div className="flex flex-col gap-1">
              <div className="flex justify-between text-slate-600">
                <span>Page margins:</span>
                <span className="font-medium text-slate-900">{marginMm} mm</span>
              </div>
              <input
                type="range"
                min="5"
                max="25"
                value={marginMm}
                onChange={(e) => setMarginMm(parseInt(e.target.value, 10))}
                className="w-full accent-blue-700"
              />
            </div>

            {/* Border Cut Lines Toggle */}
            <label className="flex items-center gap-2 cursor-pointer pt-1 text-slate-700">
              <input
                type="checkbox"
                checked={borderEnabled}
                onChange={(e) => setBorderEnabled(e.target.checked)}
                className="w-4 h-4 rounded text-blue-700 focus:ring-blue-700"
              />
              <span>Add photo cutting border lines</span>
            </label>
          </div>
        </div>
      </div>
    </div>
  );
};
