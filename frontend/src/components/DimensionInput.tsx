import React from 'react';
import { Lock, Unlock, AlertTriangle, Check, RefreshCw } from 'lucide-react';

interface DimensionInputProps {
  widthMm: number;
  heightMm: number;
  unit: 'mm' | 'cm' | 'in';
  aspectRatioLocked: boolean;
  onWidthChange: (wMm: number) => void;
  onHeightChange: (hMm: number) => void;
  onUnitChange: (unit: 'mm' | 'cm' | 'in') => void;
  onToggleAspectLock: () => void;
  onApplyPreset: (wMm: number, hMm: number) => void;
  onApplyToAll?: () => void;
  lowDpi?: boolean;
  dpi?: number;
}

export const DimensionInput: React.FC<DimensionInputProps> = ({
  widthMm,
  heightMm,
  unit,
  aspectRatioLocked,
  onWidthChange,
  onHeightChange,
  onUnitChange,
  onToggleAspectLock,
  onApplyPreset,
  onApplyToAll,
  lowDpi = false,
  dpi,
}) => {
  // Unit conversion helpers
  const toUnitValue = (mmVal: number): number => {
    if (unit === 'cm') return Number((mmVal / 10).toFixed(2));
    if (unit === 'in') return Number((mmVal / 25.4).toFixed(2));
    return Math.round(mmVal);
  };

  const fromUnitValue = (val: number): number => {
    if (unit === 'cm') return val * 10;
    if (unit === 'in') return val * 25.4;
    return val;
  };

  const currentW = toUnitValue(widthMm);
  const currentH = toUnitValue(heightMm);

  return (
    <div className="flex flex-col gap-4 bg-white border border-slate-200 rounded-xl p-4 text-xs">
      <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
        <span className="font-semibold text-slate-900 text-sm">Image Dimensions</span>
        {/* Unit Selector */}
        <div className="inline-flex rounded-md p-0.5 bg-slate-100 text-[11px] font-medium">
          {(['mm', 'cm', 'in'] as const).map((u) => (
            <button
              key={u}
              type="button"
              onClick={() => onUnitChange(u)}
              className={`px-2 py-0.5 rounded transition-colors ${
                unit === u
                  ? 'bg-white text-blue-700 shadow-sm font-semibold'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {u}
            </button>
          ))}
        </div>
      </div>

      {/* Preset Pills */}
      <div className="flex flex-col gap-1.5">
        <span className="text-[11px] font-medium text-slate-500 uppercase tracking-wider">
          Standard Physical Presets
        </span>
        <div className="grid grid-cols-3 gap-1.5">
          <button
            type="button"
            onClick={() => onApplyPreset(35, 45)}
            className="p-1.5 rounded-lg border border-slate-200 hover:border-blue-600 hover:bg-blue-50 text-slate-700 text-center font-medium transition-colors"
          >
            35 × 45 mm
            <span className="block text-[10px] text-slate-400 font-normal">Passport</span>
          </button>
          <button
            type="button"
            onClick={() => onApplyPreset(50, 50)}
            className="p-1.5 rounded-lg border border-slate-200 hover:border-blue-600 hover:bg-blue-50 text-slate-700 text-center font-medium transition-colors"
          >
            50 × 50 mm
            <span className="block text-[10px] text-slate-400 font-normal">2 × 2 in (Visa)</span>
          </button>
          <button
            type="button"
            onClick={() => onApplyPreset(101.6, 152.4)}
            className="p-1.5 rounded-lg border border-slate-200 hover:border-blue-600 hover:bg-blue-50 text-slate-700 text-center font-medium transition-colors"
          >
            4 × 6 in
            <span className="block text-[10px] text-slate-400 font-normal">Standard Photo</span>
          </button>
        </div>
      </div>

      {/* Numerical Width / Height Inputs with Aspect Ratio Lock */}
      <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-2">
        <div className="flex flex-col gap-1">
          <label className="text-[11px] font-medium text-slate-600">Width ({unit})</label>
          <input
            type="number"
            step={unit === 'mm' ? '1' : '0.1'}
            value={currentW}
            onChange={(e) => onWidthChange(fromUnitValue(parseFloat(e.target.value) || 0))}
            className="h-10 px-2.5 rounded-lg border border-slate-200 bg-white text-sm font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-700/20"
          />
        </div>

        <button
          type="button"
          onClick={onToggleAspectLock}
          className={`p-2 rounded-lg border transition-colors mt-4 ${
            aspectRatioLocked
              ? 'bg-blue-50 border-blue-200 text-blue-700'
              : 'bg-slate-50 border-slate-200 text-slate-400'
          }`}
          title={aspectRatioLocked ? 'Aspect Ratio Locked' : 'Aspect Ratio Unlocked'}
        >
          {aspectRatioLocked ? <Lock className="w-4 h-4" /> : <Unlock className="w-4 h-4" />}
        </button>

        <div className="flex flex-col gap-1">
          <label className="text-[11px] font-medium text-slate-600">Height ({unit})</label>
          <input
            type="number"
            step={unit === 'mm' ? '1' : '0.1'}
            value={currentH}
            onChange={(e) => onHeightChange(fromUnitValue(parseFloat(e.target.value) || 0))}
            className="h-10 px-2.5 rounded-lg border border-slate-200 bg-white text-sm font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-700/20"
          />
        </div>
      </div>

      {/* Resolution Quality Check */}
      {lowDpi && (
        <div className="flex items-start gap-2 p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-[11px] leading-relaxed">
          <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
          <span>
            Low Resolution Warning: At this physical size, image resolution is {dpi ? `${Math.round(dpi)} DPI` : '< 150 DPI'}. It may look pixelated when printed.
          </span>
        </div>
      )}

      {/* Apply to All Action */}
      {onApplyToAll && (
        <button
          type="button"
          onClick={onApplyToAll}
          className="w-full h-9 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-800 font-medium text-xs transition-colors"
        >
          Apply This Size to All Images
        </button>
      )}
    </div>
  );
};
