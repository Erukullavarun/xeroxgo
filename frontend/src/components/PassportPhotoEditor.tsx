import React, { useState, useRef, useEffect } from 'react';
import {
  X, Check, RotateCw, RotateCcw, Sliders, Scissors,
  Sun, Contrast, CheckCircle2, AlertCircle, Info, RefreshCw
} from 'lucide-react';
import { UploadedFileItem } from '../types';
import { Language, translations } from '../utils/translations';
import { generatePassportPhoto } from '../services/api';

interface PassportPhotoEditorProps {
  file: UploadedFileItem;
  isOpen: boolean;
  lang: Language;
  onClose: () => void;
  onApplied: (updatedFile: UploadedFileItem) => void;
}

export type PassportPreset = '35x45' | '2x2' | 'custom';

export const PassportPhotoEditor: React.FC<PassportPhotoEditorProps> = ({
  file,
  isOpen,
  lang,
  onClose,
  onApplied,
}) => {
  const t = translations[lang];

  // Presets & Sizing
  const [preset, setPreset] = useState<PassportPreset>('35x45');
  const [customWidthMm, setCustomWidthMm] = useState<number>(35);
  const [customHeightMm, setCustomHeightMm] = useState<number>(45);
  const [unit, setUnit] = useState<'mm' | 'cm' | 'in'>('mm');

  // Copies count (default 6 for 1 A4 sheet 2x3)
  const [copiesCount, setCopiesCount] = useState<number>(6);

  // Rotation & Enhancements
  const [rotation, setRotation] = useState<number>(0);
  const [brightness, setBrightness] = useState<number>(0);
  const [contrast, setContrast] = useState<number>(0);
  const [grayscale, setGrayscale] = useState<boolean>(false);
  const [showCutGuides, setShowCutGuides] = useState<boolean>(true);

  // Processing state
  const [isProcessing, setIsProcessing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  // Active mm dimensions
  const activeWidthMm = preset === '35x45' ? 35 : preset === '2x2' ? 50.8 : customWidthMm;
  const activeHeightMm = preset === '35x45' ? 45 : preset === '2x2' ? 50.8 : customHeightMm;

  // Aspect ratio for framing preview
  const frameRatio = activeWidthMm / activeHeightMm;

  const handleApply = async () => {
    setIsProcessing(true);
    setError(null);

    try {
      const res = await generatePassportPhoto({
        file_id: file.id,
        preset,
        custom_width_mm: customWidthMm,
        custom_height_mm: customHeightMm,
        copies_count: copiesCount,
        rotation,
        brightness,
        contrast,
        grayscale,
        show_cut_guides: showCutGuides,
      });

      onApplied({
        ...file,
        page_count: res.page_count,
        thumbnail_url: res.preview_url || file.thumbnail_url,
      });
      onClose();
    } catch (err: any) {
      setError(err.message || 'Failed to generate passport photos');
    } finally {
      setIsProcessing(false);
    }
  };

  const pagesCount = Math.ceil(copiesCount / 6);

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/70 backdrop-blur-xs flex items-center justify-center p-2 sm:p-4">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 max-w-2xl w-full max-h-[94vh] flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between bg-slate-50 flex-shrink-0">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-blue-100 text-blue-700 flex items-center justify-center font-bold text-xs">
              ID
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">{t.passportTitle}</h2>
              <p className="text-xs text-slate-500">2 × 3 A4 grid • Max 6 photos per page</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isProcessing}
            className="p-2 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content Body */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-6 flex flex-col gap-5">
          {error && (
            <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs font-medium">
              {error}
            </div>
          )}

          {/* Photo Preview with Framing Guide */}
          <div className="flex flex-col items-center justify-center p-4 bg-slate-100 rounded-xl border border-slate-200">
            <div
              className="relative bg-white rounded-lg shadow-sm border-2 border-dashed border-blue-400 overflow-hidden flex items-center justify-center"
              style={{
                width: '180px',
                height: `${180 / frameRatio}px`,
                maxHeight: '260px',
              }}
            >
              <img
                src={file.thumbnail_url || `/api/files/preview/${file.id}`}
                alt="Passport Photo Preview"
                className="w-full h-full object-cover transition-transform duration-200"
                style={{
                  transform: `rotate(${rotation}deg)`,
                  filter: `brightness(${1 + brightness / 100}) contrast(${1 + contrast / 100}) ${grayscale ? 'grayscale(100%)' : ''}`,
                }}
              />

              {/* Head / Face Alignment Guide Overlay */}
              <div className="absolute inset-0 pointer-events-none flex flex-col items-center justify-center">
                <div
                  className="rounded-full border border-blue-500/50 bg-blue-500/5"
                  style={{ width: '55%', height: '62%' }}
                />
                <div className="w-full border-t border-dashed border-blue-400/40 absolute top-1/2" />
                <div className="h-full border-l border-dashed border-blue-400/40 absolute left-1/2" />
              </div>
            </div>

            <span className="text-[11px] text-slate-500 mt-2 font-medium">
              Face centering guide • {activeWidthMm} × {activeHeightMm} mm
            </span>
          </div>

          {/* Preset Selector */}
          <div className="flex flex-col gap-2">
            <label className="text-xs font-semibold text-slate-800">Photo Size Preset</label>
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => setPreset('35x45')}
                className={`p-3 rounded-xl border text-left transition-all ${
                  preset === '35x45'
                    ? 'border-blue-700 bg-blue-50/50 ring-2 ring-blue-700/10'
                    : 'border-slate-200 hover:border-slate-300 bg-white'
                }`}
              >
                <div className="text-xs font-bold text-slate-900">35 × 45 mm</div>
                <div className="text-[11px] text-slate-500 mt-0.5">Standard Passport</div>
              </button>

              <button
                type="button"
                onClick={() => setPreset('2x2')}
                className={`p-3 rounded-xl border text-left transition-all ${
                  preset === '2x2'
                    ? 'border-blue-700 bg-blue-50/50 ring-2 ring-blue-700/10'
                    : 'border-slate-200 hover:border-slate-300 bg-white'
                }`}
              >
                <div className="text-xs font-bold text-slate-900">2 × 2 Inches</div>
                <div className="text-[11px] text-slate-500 mt-0.5">Visa / US Size</div>
              </button>

              <button
                type="button"
                onClick={() => setPreset('custom')}
                className={`p-3 rounded-xl border text-left transition-all ${
                  preset === 'custom'
                    ? 'border-blue-700 bg-blue-50/50 ring-2 ring-blue-700/10'
                    : 'border-slate-200 hover:border-slate-300 bg-white'
                }`}
              >
                <div className="text-xs font-bold text-slate-900">Custom Size</div>
                <div className="text-[11px] text-slate-500 mt-0.5">Exact mm / in</div>
              </button>
            </div>
          </div>

          {/* Custom Dimension Inputs */}
          {preset === 'custom' && (
            <div className="p-3.5 bg-slate-50 border border-slate-200 rounded-xl grid grid-cols-2 gap-3">
              <div className="flex flex-col gap-1">
                <label className="text-[11px] font-semibold text-slate-600">Width (mm)</label>
                <input
                  type="number"
                  min={20}
                  max={90}
                  value={customWidthMm}
                  onChange={(e) => setCustomWidthMm(Number(e.target.value))}
                  className="h-10 px-3 rounded-lg border border-slate-200 bg-white text-sm font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-700/20"
                />
              </div>
              <div className="flex flex-col gap-1">
                <label className="text-[11px] font-semibold text-slate-600">Height (mm)</label>
                <input
                  type="number"
                  min={20}
                  max={90}
                  value={customHeightMm}
                  onChange={(e) => setCustomHeightMm(Number(e.target.value))}
                  className="h-10 px-3 rounded-lg border border-slate-200 bg-white text-sm font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-700/20"
                />
              </div>
            </div>
          )}

          {/* Copies Stepper */}
          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <label className="text-xs font-semibold text-slate-800">
                Number of Photos to Print
              </label>
              <span className="text-xs text-slate-500 font-medium">
                {copiesCount} photos • {pagesCount} {pagesCount === 1 ? 'A4 page' : 'A4 pages'}
              </span>
            </div>
            <div className="grid grid-cols-3 gap-2">
              {[6, 12, 18].map((qty) => (
                <button
                  key={qty}
                  type="button"
                  onClick={() => setCopiesCount(qty)}
                  className={`h-11 rounded-xl border text-sm font-semibold transition-colors ${
                    copiesCount === qty
                      ? 'border-blue-700 bg-blue-700 text-white shadow-xs'
                      : 'border-slate-200 hover:bg-slate-50 text-slate-700 bg-white'
                  }`}
                >
                  {qty} Photos ({Math.ceil(qty / 6)} {Math.ceil(qty / 6) === 1 ? 'Sheet' : 'Sheets'})
                </button>
              ))}
            </div>
          </div>

          {/* Photo Adjustments */}
          <div className="flex flex-col gap-3 p-4 bg-slate-50 border border-slate-200 rounded-xl">
            <span className="text-xs font-semibold text-slate-800">Photo Adjustments</span>

            {/* Rotation Controls */}
            <div className="flex items-center justify-between">
              <span className="text-xs text-slate-600">Orientation</span>
              <div className="flex gap-1.5">
                <button
                  type="button"
                  onClick={() => setRotation((r) => (r - 90 + 360) % 360)}
                  className="p-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 text-slate-700"
                  title="Rotate Left"
                >
                  <RotateCcw className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={() => setRotation((r) => (r + 90) % 360)}
                  className="p-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 text-slate-700"
                  title="Rotate Right"
                >
                  <RotateCw className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Brightness Slider */}
            <div className="flex flex-col gap-1">
              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-600 flex items-center gap-1.5">
                  <Sun className="w-3.5 h-3.5 text-slate-500" />
                  <span>Brightness</span>
                </span>
                <span className="font-semibold text-slate-700">{brightness > 0 ? `+${brightness}` : brightness}%</span>
              </div>
              <input
                type="range"
                min={-50}
                max={50}
                value={brightness}
                onChange={(e) => setBrightness(Number(e.target.value))}
                className="w-full accent-blue-700 h-1.5 bg-slate-200 rounded-lg cursor-pointer"
              />
            </div>

            {/* Contrast Slider */}
            <div className="flex flex-col gap-1">
              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-600 flex items-center gap-1.5">
                  <Contrast className="w-3.5 h-3.5 text-slate-500" />
                  <span>Contrast</span>
                </span>
                <span className="font-semibold text-slate-700">{contrast > 0 ? `+${contrast}` : contrast}%</span>
              </div>
              <input
                type="range"
                min={-50}
                max={50}
                value={contrast}
                onChange={(e) => setContrast(Number(e.target.value))}
                className="w-full accent-blue-700 h-1.5 bg-slate-200 rounded-lg cursor-pointer"
              />
            </div>

            {/* Toggles: Grayscale & Cutting Guidelines */}
            <div className="grid grid-cols-2 gap-2 pt-1 border-t border-slate-200">
              <label className="flex items-center gap-2 cursor-pointer p-2 rounded-lg hover:bg-slate-100/80">
                <input
                  type="checkbox"
                  checked={grayscale}
                  onChange={(e) => setGrayscale(e.target.checked)}
                  className="w-4 h-4 text-blue-700 rounded border-slate-300 focus:ring-blue-500"
                />
                <span className="text-xs text-slate-700 font-medium">Black & White ID</span>
              </label>

              <label className="flex items-center gap-2 cursor-pointer p-2 rounded-lg hover:bg-slate-100/80">
                <input
                  type="checkbox"
                  checked={showCutGuides}
                  onChange={(e) => setShowCutGuides(e.target.checked)}
                  className="w-4 h-4 text-blue-700 rounded border-slate-300 focus:ring-blue-500"
                />
                <span className="text-xs text-slate-700 font-medium">Cut Guidelines</span>
              </label>
            </div>
          </div>

          {/* Unslop Advisory (Requirement 7) */}
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80 flex items-start gap-2 text-xs text-slate-500 leading-relaxed">
            <Info className="w-4 h-4 text-slate-400 flex-shrink-0 mt-0.5" />
            <span>
              Advisory: Dimension presets provided for printing convenience. Verify specific embassy, passport office, or exam authority guidelines before submission.
            </span>
          </div>
        </div>

        {/* Footer */}
        <div className="px-5 py-3.5 border-t border-slate-200 bg-white flex items-center justify-between gap-3 flex-shrink-0">
          <button
            type="button"
            onClick={onClose}
            disabled={isProcessing}
            className="h-11 px-4 rounded-xl border border-slate-200 text-slate-700 hover:bg-slate-50 font-medium text-sm transition-colors"
          >
            Cancel
          </button>

          <button
            type="button"
            onClick={handleApply}
            disabled={isProcessing}
            className="h-11 px-6 rounded-xl bg-blue-700 hover:bg-blue-800 text-white font-medium text-sm transition-colors shadow-xs flex items-center gap-2 disabled:opacity-50"
          >
            {isProcessing ? (
              <>
                <RefreshCw className="w-4 h-4 animate-spin" />
                <span>Preparing grid...</span>
              </>
            ) : (
              <>
                <Check className="w-4 h-4" />
                <span>Create {copiesCount} Passport Photos ({pagesCount} {pagesCount === 1 ? 'Page' : 'Pages'})</span>
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};
