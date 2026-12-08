import React, { useState, useEffect, useRef } from 'react';
import {
  X, Lock, Unlock, RotateCw, Check, AlertTriangle,
  Undo2, Redo2, RotateCcw, Copy, Ruler, ArrowRight
} from 'lucide-react';
import { UploadedFileItem, CollageSlot } from '../types';
import { Language, translations } from '../utils/translations';

interface ImageResizeEditorProps {
  file: UploadedFileItem;
  slot?: CollageSlot;
  isCollageMode: boolean;
  cellMaxW_mm?: number; // e.g. 93 mm
  cellMaxH_mm?: number; // e.g. 89.6 mm
  lang: Language;
  onApply: (updatedSlot: Partial<CollageSlot>, applyToAll?: boolean) => void;
  onSwitchToIndividual?: () => void;
  onClose: () => void;
}

export type UnitType = 'mm' | 'cm' | 'in';

export interface SizePreset {
  id: string;
  name: string;
  width_mm: number;
  height_mm: number;
  label: string;
}

const PRESETS: SizePreset[] = [
  { id: 'passport', name: 'Passport Size', width_mm: 35, height_mm: 45, label: '35 × 45 mm' },
  { id: 'square', name: 'Square', width_mm: 50, height_mm: 50, label: '50 × 50 mm' },
  { id: 'small_photo', name: 'Small Photo', width_mm: 50, height_mm: 70, label: '50 × 70 mm' },
  { id: '2x2_in', name: '2 × 2 Inches (Visa)', width_mm: 50.8, height_mm: 50.8, label: '2" × 2" (50.8 × 50.8 mm)' },
  { id: '4x6_in', name: '4 × 6 Inches (Postcard)', width_mm: 101.6, height_mm: 152.4, label: '4" × 6" (101.6 × 152.4 mm)' },
  { id: '5x7_in', name: '5 × 7 Inches', width_mm: 127.0, height_mm: 177.8, label: '5" × 7" (127 × 177.8 mm)' },
  { id: 'fit', name: 'Fit to Cell / Page', width_mm: 0, height_mm: 0, label: 'Auto Fit' },
];

export const ImageResizeEditor: React.FC<ImageResizeEditorProps> = ({
  file,
  slot,
  isCollageMode,
  cellMaxW_mm = 93.0,
  cellMaxH_mm = 89.6,
  lang,
  onApply,
  onSwitchToIndividual,
  onClose
}) => {
  const t = translations[lang];

  // Unit
  const [unit, setUnit] = useState<UnitType>(slot?.unit || 'mm');
  const [lockRatio, setLockRatio] = useState<boolean>(slot?.lock_aspect_ratio ?? true);
  const [rotation, setRotation] = useState<number>(slot?.rotation || 0);

  // Physical dimensions in mm (source of truth)
  const defaultW = slot?.custom_width_mm || (isCollageMode ? 50 : 100);
  const defaultH = slot?.custom_height_mm || (isCollageMode ? 50 : 150);
  const [widthMm, setWidthMm] = useState<number>(defaultW);
  const [heightMm, setHeightMm] = useState<number>(defaultH);
  const [selectedPreset, setSelectedPreset] = useState<string>(slot?.preset || 'custom');

  // Image Adjustments
  const [brightness, setBrightness] = useState<number>(0);
  const [contrast, setContrast] = useState<number>(0);
  const [grayscale, setGrayscale] = useState<boolean>(false);
  const [borderWidthMm, setBorderWidthMm] = useState<number>(0);
  const [borderColor, setBorderColor] = useState<string>('black');

  // Aspect ratio of source image (default 1)
  const [sourceRatio, setSourceRatio] = useState<number>(1);
  const [sourceResolution, setSourceResolution] = useState<{ w: number; h: number }>({ w: 1200, h: 1200 });

  // History stack for Undo / Redo
  const [history, setHistory] = useState<Array<{ w: number; h: number; rot: number; preset: string }>>([
    { w: defaultW, h: defaultH, rot: slot?.rotation || 0, preset: slot?.preset || 'custom' }
  ]);
  const [historyIndex, setHistoryIndex] = useState<number>(0);

  // Interactivity dragging refs
  const previewBoxRef = useRef<HTMLDivElement>(null);
  const isDraggingRef = useRef<boolean>(false);
  const dragStartRef = useRef<{ mouseX: number; mouseY: number; startW: number; startH: number }>({
    mouseX: 0, mouseY: 0, startW: defaultW, startH: defaultH
  });

  // Load natural image dimensions
  useEffect(() => {
    const img = new Image();
    img.onload = () => {
      const w = img.naturalWidth || 1200;
      const h = img.naturalHeight || 1200;
      setSourceResolution({ w, h });
      setSourceRatio(w / h);
    };
    img.src = file.thumbnail_url || `/api/files/preview/${file.id}`;
  }, [file.id]);

  // Convert mm to active unit for display
  const toDisplayValue = (valMm: number): number => {
    if (unit === 'cm') return Number((valMm / 10).toFixed(2));
    if (unit === 'in') return Number((valMm / 25.4).toFixed(2));
    return Number(valMm.toFixed(1));
  };

  // Convert active unit input to mm
  const fromDisplayValue = (val: number): number => {
    if (unit === 'cm') return val * 10;
    if (unit === 'in') return val * 25.4;
    return val;
  };

  // Push state to undo stack
  const recordHistory = (w: number, h: number, rot: number, pr: string) => {
    const updated = history.slice(0, historyIndex + 1);
    updated.push({ w, h, rot, preset: pr });
    setHistory(updated);
    setHistoryIndex(updated.length - 1);
  };

  const handleUndo = () => {
    if (historyIndex > 0) {
      const prev = history[historyIndex - 1];
      setWidthMm(prev.w);
      setHeightMm(prev.h);
      setRotation(prev.rot);
      setSelectedPreset(prev.preset);
      setHistoryIndex(historyIndex - 1);
    }
  };

  const handleRedo = () => {
    if (historyIndex < history.length - 1) {
      const next = history[historyIndex + 1];
      setWidthMm(next.w);
      setHeightMm(next.h);
      setRotation(next.rot);
      setSelectedPreset(next.preset);
      setHistoryIndex(historyIndex + 1);
    }
  };

  const handleReset = () => {
    const baseW = isCollageMode ? 50 : 100;
    const baseH = isCollageMode ? 50 : 150;
    setWidthMm(baseW);
    setHeightMm(baseH);
    setRotation(0);
    setSelectedPreset('custom');
    recordHistory(baseW, baseH, 0, 'custom');
  };

  // Preset Selection
  const applyPreset = (preset: SizePreset) => {
    setSelectedPreset(preset.id);
    if (preset.id === 'fit') {
      const fitW = isCollageMode ? cellMaxW_mm : 190;
      const fitH = isCollageMode ? cellMaxH_mm : 277;
      let targetW = fitW;
      let targetH = fitH;
      if (sourceRatio > fitW / fitH) {
        targetH = Number((fitW / sourceRatio).toFixed(1));
      } else {
        targetW = Number((fitH * sourceRatio).toFixed(1));
      }
      setWidthMm(targetW);
      setHeightMm(targetH);
      recordHistory(targetW, targetH, rotation, preset.id);
      return;
    }

    setWidthMm(preset.width_mm);
    setHeightMm(preset.height_mm);
    recordHistory(preset.width_mm, preset.height_mm, rotation, preset.id);
  };

  // Manual Width Change
  const handleWidthChange = (valDisplay: number) => {
    const valMm = fromDisplayValue(valDisplay);
    if (valMm < 10) return;
    setWidthMm(valMm);
    setSelectedPreset('custom');
    let newH = heightMm;
    if (lockRatio && sourceRatio > 0) {
      newH = Number((valMm / sourceRatio).toFixed(1));
      setHeightMm(newH);
    }
    recordHistory(valMm, newH, rotation, 'custom');
  };

  // Manual Height Change
  const handleHeightChange = (valDisplay: number) => {
    const valMm = fromDisplayValue(valDisplay);
    if (valMm < 10) return;
    setHeightMm(valMm);
    setSelectedPreset('custom');
    let newW = widthMm;
    if (lockRatio && sourceRatio > 0) {
      newW = Number((valMm * sourceRatio).toFixed(1));
      setWidthMm(newW);
    }
    recordHistory(newW, valMm, rotation, 'custom');
  };

  // Interactive Drag Corner Handle
  const onMouseDownResize = (e: React.MouseEvent) => {
    e.preventDefault();
    isDraggingRef.current = true;
    dragStartRef.current = {
      mouseX: e.clientX,
      mouseY: e.clientY,
      startW: widthMm,
      startH: heightMm
    };

    const onMouseMove = (moveEvt: MouseEvent) => {
      if (!isDraggingRef.current) return;
      const deltaX_px = moveEvt.clientX - dragStartRef.current.mouseX;
      // Convert screen px delta to mm (approx 3.78 px per mm on 96dpi monitor)
      const deltaMm = deltaX_px / 3.78;
      let newW = Math.max(15, Math.min(290, dragStartRef.current.startW + deltaMm));
      let newH = dragStartRef.current.startH;
      if (lockRatio && sourceRatio > 0) {
        newH = newW / sourceRatio;
      } else {
        const deltaY_px = moveEvt.clientY - dragStartRef.current.mouseY;
        newH = Math.max(15, Math.min(400, dragStartRef.current.startH + deltaY_px / 3.78));
      }
      setWidthMm(Number(newW.toFixed(1)));
      setHeightMm(Number(newH.toFixed(1)));
      setSelectedPreset('custom');
    };

    const onMouseUp = () => {
      isDraggingRef.current = false;
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mouseup', onMouseUp);
      recordHistory(widthMm, heightMm, rotation, 'custom');
    };

    window.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);
  };

  // Touch Resize Support
  const onTouchStartResize = (e: React.TouchEvent) => {
    if (e.touches.length !== 1) return;
    const touch = e.touches[0];
    isDraggingRef.current = true;
    dragStartRef.current = {
      mouseX: touch.clientX,
      mouseY: touch.clientY,
      startW: widthMm,
      startH: heightMm
    };

    const onTouchMove = (moveEvt: TouchEvent) => {
      if (!isDraggingRef.current || moveEvt.touches.length !== 1) return;
      const touchMove = moveEvt.touches[0];
      const deltaX_px = touchMove.clientX - dragStartRef.current.mouseX;
      const deltaMm = deltaX_px / 3.78;
      let newW = Math.max(15, Math.min(290, dragStartRef.current.startW + deltaMm));
      let newH = dragStartRef.current.startH;
      if (lockRatio && sourceRatio > 0) {
        newH = newW / sourceRatio;
      }
      setWidthMm(Number(newW.toFixed(1)));
      setHeightMm(Number(newH.toFixed(1)));
      setSelectedPreset('custom');
    };

    const onTouchEnd = () => {
      isDraggingRef.current = false;
      window.removeEventListener('touchmove', onTouchMove);
      window.removeEventListener('touchend', onTouchEnd);
      recordHistory(widthMm, heightMm, rotation, 'custom');
    };

    window.addEventListener('touchmove', onTouchMove);
    window.addEventListener('touchend', onTouchEnd);
  };

  // Validation: Check if requested size fits in collage cell
  const exceedsCollageCell = isCollageMode && (widthMm > cellMaxW_mm || heightMm > cellMaxH_mm);

  // Calculate effective DPI at requested physical size
  const wInches = widthMm / 25.4;
  const hInches = heightMm / 25.4;
  const effectiveDpi = Math.min(
    sourceResolution.w / (wInches || 1),
    sourceResolution.h / (hInches || 1)
  );
  const isLowRes = effectiveDpi < 150;

  const handleSave = (applyToAll: boolean = false) => {
    onApply(
      {
        custom_width_mm: widthMm,
        custom_height_mm: heightMm,
        unit,
        lock_aspect_ratio: lockRatio,
        preset: selectedPreset,
        rotation,
        fit_mode: 'custom_size',
        brightness,
        contrast,
        grayscale,
        border_width_mm: borderWidthMm,
        border_color: borderColor
      } as any,
      applyToAll
    );
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-3 sm:p-4">
      <div className="bg-white rounded-lg shadow-2xl w-full max-w-3xl overflow-hidden flex flex-col max-h-[95vh] border border-slate-200">
        {/* Header */}
        <div className="px-5 py-3 border-b border-slate-200 flex items-center justify-between bg-slate-50">
          <div className="flex items-center gap-2">
            <Ruler className="w-5 h-5 text-brand-700" />
            <div>
              <h3 className="font-bold text-slate-900 text-sm">
                Physical Print Dimensions Editor
              </h3>
              <p className="text-[11px] text-slate-500">
                {file.original_filename} ({sourceResolution.w} × {sourceResolution.h} px)
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleUndo}
              disabled={historyIndex <= 0}
              title="Undo"
              className="p-1.5 rounded text-slate-500 hover:text-slate-900 hover:bg-slate-200 disabled:opacity-30"
            >
              <Undo2 className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={handleRedo}
              disabled={historyIndex >= history.length - 1}
              title="Redo"
              className="p-1.5 rounded text-slate-500 hover:text-slate-900 hover:bg-slate-200 disabled:opacity-30"
            >
              <Redo2 className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={handleReset}
              title="Reset"
              className="p-1.5 rounded text-slate-500 hover:text-slate-900 hover:bg-slate-200"
            >
              <RotateCcw className="w-4 h-4" />
            </button>
            <button
              onClick={onClose}
              className="p-1.5 rounded text-slate-400 hover:text-slate-700 hover:bg-slate-200 ml-2"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Main Body */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-5 grid grid-cols-1 md:grid-cols-12 gap-5">
          {/* Left Column: Visual Canvas with Measurement Rulers */}
          <div className="md:col-span-7 flex flex-col items-center justify-center bg-slate-100 rounded-lg p-4 border border-slate-200 relative min-h-[320px]">
            {/* Top Horizontal Ruler */}
            <div className="w-full h-5 bg-white border-b border-slate-300 flex items-end justify-between px-2 text-[9px] text-slate-400 select-none mb-2 font-mono">
              <span>0mm</span>
              <span>50mm</span>
              <span>100mm</span>
              <span>150mm</span>
              <span>200mm</span>
            </div>

            {/* Interactive Preview Container */}
            <div className="relative flex items-center justify-center p-3">
              <div
                ref={previewBoxRef}
                className="relative bg-white shadow-lg border-2 border-brand-700 overflow-hidden select-none transition-all group"
                style={{
                  width: `${Math.min(260, Math.max(80, widthMm * 1.8))}px`,
                  height: `${Math.min(280, Math.max(80, heightMm * 1.8))}px`,
                  transform: `rotate(${rotation}deg)`
                }}
              >
                <img
                  src={file.thumbnail_url || `/api/files/preview/${file.id}`}
                  alt="Resize preview"
                  className="w-full h-full object-cover pointer-events-none"
                  style={{
                    filter: `brightness(${1 + brightness / 100}) contrast(${1 + contrast / 100}) ${grayscale ? 'grayscale(100%)' : ''}`
                  }}
                />

                {/* Dimension Badge in center */}
                <div className="absolute inset-0 bg-black/30 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none">
                  <span className="bg-black/75 text-white text-[11px] font-bold px-2 py-1 rounded backdrop-blur-sm">
                    {widthMm.toFixed(1)} × {heightMm.toFixed(1)} mm
                  </span>
                </div>

                {/* Corner Drag Resize Handle */}
                <div
                  onMouseDown={onMouseDownResize}
                  onTouchStart={onTouchStartResize}
                  title="Drag to resize interactively"
                  className="absolute bottom-0 right-0 w-6 h-6 bg-brand-700 text-white flex items-center justify-center cursor-nwse-resize shadow-md active:scale-110 z-10"
                >
                  <div className="w-2 h-2 border-r-2 border-b-2 border-white"></div>
                </div>
              </div>
            </div>

            {/* Dimension Indicator below preview */}
            <div className="mt-3 flex items-center gap-3 text-xs text-slate-600 bg-white px-3 py-1.5 rounded-full border border-slate-200 shadow-sm font-medium">
              <span>
                <strong className="text-slate-900">{widthMm.toFixed(1)} mm</strong> × <strong className="text-slate-900">{heightMm.toFixed(1)} mm</strong>
              </span>
              <span className="text-slate-300">|</span>
              <span>
                {(widthMm / 25.4).toFixed(2)}" × {(heightMm / 25.4).toFixed(2)}"
              </span>
              <span className="text-slate-300">|</span>
              <span className={isLowRes ? 'text-amber-600 font-bold' : 'text-emerald-700'}>
                ~{Math.round(effectiveDpi)} DPI
              </span>
            </div>

            {/* Exceeds cell warning */}
            {exceedsCollageCell && (
              <div className="mt-3 w-full bg-amber-50 border border-amber-300 text-amber-900 p-2.5 rounded-md text-xs flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <div>
                  <p className="font-semibold">Exceeds 6-image collage cell limit ({cellMaxW_mm} × {cellMaxH_mm} mm)</p>
                  <p className="mt-0.5 text-[11px] text-amber-800">
                    To prevent overlapping, print larger images in Individual mode.
                  </p>
                  {onSwitchToIndividual && (
                    <button
                      type="button"
                      onClick={() => {
                        onSwitchToIndividual();
                        handleSave(false);
                      }}
                      className="mt-1.5 text-xs font-bold text-brand-700 hover:text-brand-900 underline flex items-center gap-1"
                    >
                      Switch to Individual Print Mode <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              </div>
            )}

            {/* Low-res warning */}
            {isLowRes && !exceedsCollageCell && (
              <div className="mt-2 text-[11px] text-amber-700 flex items-center gap-1">
                <AlertTriangle className="w-3.5 h-3.5" /> Source resolution is under 150 DPI for this size. Print may look slightly grainy.
              </div>
            )}
          </div>

          {/* Right Column: Precise Controls & Presets */}
          <div className="md:col-span-5 flex flex-col justify-between space-y-4">
            <div className="space-y-4">
              {/* Unit Selector */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">Measurement Unit</label>
                <div className="grid grid-cols-3 gap-1 border border-slate-200 p-1 rounded-md bg-slate-50 text-xs font-medium">
                  {(['mm', 'cm', 'in'] as UnitType[]).map((u) => (
                    <button
                      key={u}
                      type="button"
                      onClick={() => setUnit(u)}
                      className={`py-1 rounded transition-colors ${
                        unit === u ? 'bg-brand-700 text-white font-bold' : 'text-slate-600 hover:text-slate-900'
                      }`}
                    >
                      {u.toUpperCase()}
                    </button>
                  ))}
                </div>
              </div>

              {/* Exact Numerical Inputs */}
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Width ({unit})
                  </label>
                  <input
                    type="number"
                    step={unit === 'in' ? '0.05' : '1'}
                    value={toDisplayValue(widthMm)}
                    onChange={(e) => handleWidthChange(Number(e.target.value))}
                    className="w-full text-sm font-semibold border border-slate-300 rounded-md px-2.5 py-1.5 focus:ring-1 focus:ring-brand-700 focus:border-brand-700"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Height ({unit})
                  </label>
                  <input
                    type="number"
                    step={unit === 'in' ? '0.05' : '1'}
                    value={toDisplayValue(heightMm)}
                    onChange={(e) => handleHeightChange(Number(e.target.value))}
                    className="w-full text-sm font-semibold border border-slate-300 rounded-md px-2.5 py-1.5 focus:ring-1 focus:ring-brand-700 focus:border-brand-700"
                  />
                </div>
              </div>

              {/* Aspect Ratio Lock & Rotation */}
              <div className="flex items-center justify-between pt-1">
                <button
                  type="button"
                  onClick={() => setLockRatio(!lockRatio)}
                  className={`flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-md border transition-colors ${
                    lockRatio
                      ? 'bg-brand-50 border-brand-300 text-brand-700'
                      : 'bg-slate-50 border-slate-300 text-slate-600'
                  }`}
                >
                  {lockRatio ? <Lock className="w-3.5 h-3.5" /> : <Unlock className="w-3.5 h-3.5" />}
                  {lockRatio ? 'Aspect Ratio Locked' : 'Ratio Unlocked'}
                </button>

                <button
                  type="button"
                  onClick={() => setRotation((r) => (r + 90) % 360)}
                  className="flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-md border border-slate-300 bg-white hover:bg-slate-50 text-slate-700"
                >
                  <RotateCw className="w-3.5 h-3.5" />
                  {rotation}°
                </button>
              </div>

              {/* Standard Physical Presets */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">Standard Photo Presets</label>
                <div className="grid grid-cols-2 gap-1.5 max-h-48 overflow-y-auto pr-1">
                  {PRESETS.map((p) => {
                    const fitsInCollage = !isCollageMode || p.id === 'fit' || (p.width_mm <= cellMaxW_mm && p.height_mm <= cellMaxH_mm);
                    return (
                      <button
                        key={p.id}
                        type="button"
                        onClick={() => applyPreset(p)}
                        className={`text-left p-2 rounded border text-xs transition-colors flex flex-col ${
                          selectedPreset === p.id
                            ? 'border-brand-700 bg-brand-50 text-brand-900 font-bold'
                            : fitsInCollage
                            ? 'border-slate-200 hover:border-slate-300 bg-white text-slate-700'
                            : 'border-slate-100 bg-slate-50 text-slate-400'
                        }`}
                      >
                        <span className="truncate">{p.name}</span>
                        <span className="text-[10px] opacity-75">{p.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>

            {/* Bottom Actions */}
            <div className="pt-3 border-t border-slate-200 space-y-2">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleSave(true)}
                  title="Apply these exact dimensions to all uploaded images"
                  className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 border border-slate-300 hover:bg-slate-50 text-slate-700 rounded-md text-xs font-semibold transition-colors"
                >
                  <Copy className="w-3.5 h-3.5" /> Apply to All
                </button>

                <button
                  type="button"
                  onClick={() => handleSave(false)}
                  className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 bg-brand-700 hover:bg-brand-800 text-white rounded-md text-xs font-bold shadow-sm transition-colors"
                >
                  <Check className="w-3.5 h-3.5" /> Apply Size
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
