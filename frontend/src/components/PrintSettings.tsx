import React, { useState } from 'react';
import {
  ChevronDown, ChevronUp, Sliders, Info, Check, Copy,
  Printer, Layers, Sparkles
} from 'lucide-react';
import { PrintPreferences, SupportedPaperSize } from '../types';
import { CopyStepper } from './CopyStepper';

interface PrintSettingsProps {
  preferences: PrintPreferences;
  onChange: (updated: Partial<PrintPreferences>) => void;
  isCollageMode?: boolean;
}

export const PrintSettings: React.FC<PrintSettingsProps> = ({
  preferences,
  onChange,
  isCollageMode = false,
}) => {
  const [showAdvanced, setShowAdvanced] = useState(false);

  return (
    <div className="flex flex-col gap-5 bg-white border border-slate-200 rounded-2xl p-4 sm:p-6 shadow-xs">
      <div className="flex items-center justify-between border-b border-slate-100 pb-3">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
          <Sliders className="w-4 h-4 text-blue-700" />
          <span>Customer Printing Settings</span>
        </h3>
        <span className="text-xs font-semibold text-blue-700 bg-blue-50 px-2.5 py-1 rounded-full border border-blue-100">
          HP Smart Tank 585
        </span>
      </div>

      {/* 1. Color Mode Segmented Control */}
      <div className="flex flex-col gap-1.5">
        <label className="text-xs font-semibold text-slate-700">Print Color Mode</label>
        <div className="grid grid-cols-2 gap-2 p-1 bg-slate-50 border border-slate-200 rounded-xl">
          <button
            type="button"
            onClick={() => onChange({ color_mode: 'monochrome' })}
            className={`h-11 rounded-lg text-sm font-medium transition-all flex items-center justify-center gap-1.5 ${
              preferences.color_mode === 'monochrome'
                ? 'bg-white text-slate-900 shadow-xs border border-slate-200/80 font-bold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <span>Black & White</span>
          </button>
          <button
            type="button"
            onClick={() => onChange({ color_mode: 'color' })}
            className={`h-11 rounded-lg text-sm font-medium transition-all flex items-center justify-center gap-1.5 ${
              preferences.color_mode === 'color'
                ? 'bg-white text-blue-700 shadow-xs border border-blue-200/80 font-bold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <span>Color</span>
          </button>
        </div>
      </div>

      {/* 2. Copies Stepper */}
      <div className="flex flex-col gap-1.5">
        <CopyStepper
          value={preferences.copies}
          min={1}
          max={3}
          onChange={(val) => onChange({ copies: val })}
        />
      </div>

      {/* 3. Paper Size & Orientation */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {/* Paper Size (HP Smart Tank 585 supported only) */}
        <div className="flex flex-col gap-1.5">
          <label className="text-xs font-semibold text-slate-700">Paper Size</label>
          <select
            value={preferences.paper_size}
            onChange={(e) => onChange({ paper_size: e.target.value as SupportedPaperSize })}
            className="h-11 px-3 rounded-xl border border-slate-200 bg-white text-sm text-slate-900 font-medium focus:outline-none focus:ring-2 focus:ring-blue-700/20 focus:border-blue-700"
          >
            <option value="A4">A4 (210 × 297 mm) — Default Plain Paper</option>
            <option value="Letter">Letter (8.5 × 11 in)</option>
            <option value="Legal">Legal (8.5 × 14 in)</option>
            <option value="A6">A6 (105 × 148 mm)</option>
            <option value="B5">B5 (176 × 250 mm)</option>
            <option value="4x6 Photo">4 × 6 Photo Paper</option>
          </select>
        </div>

        {/* Orientation */}
        <div className="flex flex-col gap-1.5">
          <label className="text-xs font-semibold text-slate-700">Orientation</label>
          <div className="grid grid-cols-2 gap-1 p-1 bg-slate-50 border border-slate-200 rounded-xl h-11">
            <button
              type="button"
              onClick={() => onChange({ orientation: 'portrait' })}
              className={`rounded-lg text-xs font-medium transition-colors ${
                preferences.orientation === 'portrait'
                  ? 'bg-white text-slate-900 shadow-xs font-bold'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Portrait
            </button>
            <button
              type="button"
              onClick={() => onChange({ orientation: 'landscape' })}
              className={`rounded-lg text-xs font-medium transition-colors ${
                preferences.orientation === 'landscape'
                  ? 'bg-white text-slate-900 shadow-xs font-bold'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Landscape
            </button>
          </div>
        </div>
      </div>

      {/* 4. Page Selection (for standard multi-page documents) */}
      {!isCollageMode && (
        <div className="flex flex-col gap-1.5">
          <label className="text-xs font-semibold text-slate-700">Pages to Print</label>
          <div className="grid grid-cols-4 gap-1 p-1 bg-slate-50 border border-slate-200 rounded-xl text-xs">
            {(['all', 'odd', 'even', 'custom'] as const).map((mode) => (
              <button
                key={mode}
                type="button"
                onClick={() => {
                  if (mode === 'all') onChange({ page_selection: 'all', page_range: 'all' });
                  else if (mode === 'odd') onChange({ page_selection: 'odd', page_range: 'odd' });
                  else if (mode === 'even') onChange({ page_selection: 'even', page_range: 'even' });
                  else onChange({ page_selection: 'range' });
                }}
                className={`py-2.5 rounded-lg font-medium capitalize transition-all ${
                  (preferences.page_selection === mode || (mode === 'custom' && preferences.page_selection === 'range'))
                    ? 'bg-white text-blue-700 shadow-xs font-bold'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {mode === 'all' ? 'All' : mode === 'custom' ? 'Range' : mode}
              </button>
            ))}
          </div>

          {preferences.page_selection === 'range' && (
            <input
              type="text"
              placeholder="e.g. 1-3, 5, 8"
              value={preferences.page_range === 'all' ? '' : preferences.page_range}
              onChange={(e) => onChange({ page_range: e.target.value })}
              className="mt-1 h-11 px-3 rounded-xl border border-slate-200 bg-white text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-700/20 focus:border-blue-700"
            />
          )}
        </div>
      )}

      {/* HP Smart Tank 585 Hardware Notice */}
      <div className="flex items-start gap-2 p-3 rounded-xl bg-slate-50 border border-slate-200/80 text-xs text-slate-600 leading-relaxed">
        <Info className="w-4 h-4 text-slate-500 flex-shrink-0 mt-0.5" />
        <span>
          HP Smart Tank 585 prints single-sided plain paper. Unsupported A3 paper size and automatic duplexing are strictly disabled in self-service mode.
        </span>
      </div>

      {/* 5. Progressive Disclosure: Advanced Settings */}
      <div className="border-t border-slate-100 pt-3">
        <button
          type="button"
          onClick={() => setShowAdvanced(!showAdvanced)}
          className="flex items-center justify-between w-full text-xs font-bold text-slate-700 hover:text-slate-900 py-1"
        >
          <span>Advanced Quality, Scaling & Collating</span>
          {showAdvanced ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>

        {showAdvanced && (
          <div className="flex flex-col gap-4 mt-3 pt-3 border-t border-slate-100/60">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {/* Print Quality */}
              <div className="flex flex-col gap-1.5">
                <label className="text-xs font-semibold text-slate-700">Print Quality</label>
                <select
                  value={preferences.quality}
                  onChange={(e) => onChange({ quality: e.target.value as any })}
                  className="h-11 px-3 rounded-xl border border-slate-200 bg-white text-sm text-slate-900 focus:outline-none"
                >
                  <option value="draft">Draft (Fastest)</option>
                  <option value="normal">Normal (Recommended)</option>
                  <option value="high">High Quality (Fine Detail)</option>
                </select>
              </div>

              {/* Scaling */}
              <div className="flex flex-col gap-1.5">
                <label className="text-xs font-semibold text-slate-700">Page Scaling</label>
                <select
                  value={preferences.scaling}
                  onChange={(e) => onChange({ scaling: e.target.value as any })}
                  className="h-11 px-3 rounded-xl border border-slate-200 bg-white text-sm text-slate-900 focus:outline-none"
                >
                  <option value="fit">Fit to Printable Area</option>
                  <option value="actual">Actual Size (100%)</option>
                  <option value="custom">Custom Percentage</option>
                </select>
              </div>
            </div>

            {/* Custom Scaling Input */}
            {preferences.scaling === 'custom' && (
              <div className="flex flex-col gap-1 bg-slate-50 p-3 rounded-xl border border-slate-200">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-700">Custom Scale</span>
                  <span className="font-bold text-blue-700">{preferences.custom_scale_percent || 100}%</span>
                </div>
                <input
                  type="range"
                  min={50}
                  max={150}
                  value={preferences.custom_scale_percent || 100}
                  onChange={(e) => onChange({ custom_scale_percent: Number(e.target.value) })}
                  className="w-full accent-blue-700 h-1.5 bg-slate-200 rounded-lg cursor-pointer"
                />
              </div>
            )}

            {/* Collated Copies & Borderless Toggles */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
              <label className="flex items-center gap-2 p-3 rounded-xl bg-slate-50 border border-slate-200 cursor-pointer">
                <input
                  type="checkbox"
                  checked={preferences.collated}
                  onChange={(e) => onChange({ collated: e.target.checked })}
                  className="w-4 h-4 text-blue-700 rounded border-slate-300 focus:ring-blue-500"
                />
                <div className="flex flex-col">
                  <span className="text-xs font-bold text-slate-800">Collated Copies</span>
                  <span className="text-[11px] text-slate-500">Keep pages in 1-2-3 sequence</span>
                </div>
              </label>

              <label className="flex items-center gap-2 p-3 rounded-xl bg-slate-50 border border-slate-200 cursor-pointer">
                <input
                  type="checkbox"
                  checked={preferences.paper_size === '4x6 Photo'}
                  onChange={(e) => {
                    if (e.target.checked) onChange({ paper_size: '4x6 Photo' });
                    else onChange({ paper_size: 'A4' });
                  }}
                  className="w-4 h-4 text-blue-700 rounded border-slate-300 focus:ring-blue-500"
                />
                <div className="flex flex-col">
                  <span className="text-xs font-bold text-slate-800">Photo Paper Mode</span>
                  <span className="text-[11px] text-slate-500">4×6 borderless photo tray</span>
                </div>
              </label>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
