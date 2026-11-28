import React, { useState } from 'react';
import { ChevronDown, ChevronUp, Sliders, Info, Check } from 'lucide-react';
import { PrintPreferences, ColorMode, SupportedPaperSize } from '../types';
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
    <div className="flex flex-col gap-5 bg-white border border-slate-200 rounded-xl p-4 sm:p-5">
      <div className="flex items-center justify-between border-b border-slate-100 pb-3">
        <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
          <Sliders className="w-4 h-4 text-blue-700" />
          <span>Print Settings</span>
        </h3>
        <span className="text-xs text-slate-500">HP Smart Tank 585</span>
      </div>

      {/* 1. Color Mode Segmented Control */}
      <div className="flex flex-col gap-1.5">
        <label className="text-xs font-medium text-slate-700">Color Mode</label>
        <div className="grid grid-cols-2 gap-2 p-1 bg-slate-50 border border-slate-200 rounded-lg">
          <button
            type="button"
            onClick={() => onChange({ color_mode: 'monochrome' })}
            className={`h-10 rounded-md text-sm font-medium transition-colors flex items-center justify-center gap-1.5 ${
              preferences.color_mode === 'monochrome'
                ? 'bg-white text-slate-900 shadow-sm border border-slate-200/60 font-semibold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <span>Black & White</span>
          </button>
          <button
            type="button"
            onClick={() => onChange({ color_mode: 'color' })}
            className={`h-10 rounded-md text-sm font-medium transition-colors flex items-center justify-center gap-1.5 ${
              preferences.color_mode === 'color'
                ? 'bg-white text-blue-700 shadow-sm border border-slate-200/60 font-semibold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <span>Color</span>
          </button>
        </div>
      </div>

      {/* 2. Copies Stepper */}
      <CopyStepper
        value={preferences.copies}
        min={1}
        max={3}
        onChange={(val) => onChange({ copies: val })}
      />

      {/* 3. Paper Size & Orientation */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {/* Paper Size */}
        <div className="flex flex-col gap-1.5">
          <label className="text-xs font-medium text-slate-700">Paper Size</label>
          <select
            value={preferences.paper_size}
            onChange={(e) => onChange({ paper_size: e.target.value as SupportedPaperSize })}
            className="h-11 px-3 rounded-lg border border-slate-200 bg-white text-sm text-slate-900 font-medium focus:outline-none focus:ring-2 focus:ring-blue-700/20 focus:border-blue-700"
          >
            <option value="A4">A4 (210 × 297 mm) — Default</option>
            <option value="Letter">Letter (8.5 × 11 in)</option>
            <option value="Legal">Legal (8.5 × 14 in)</option>
            <option value="A6">A6 (105 × 148 mm)</option>
            <option value="B5">B5 (176 × 250 mm)</option>
            <option value="4x6">4 × 6 Photo Paper</option>
          </select>
        </div>

        {/* Orientation */}
        <div className="flex flex-col gap-1.5">
          <label className="text-xs font-medium text-slate-700">Orientation</label>
          <div className="grid grid-cols-2 gap-1 p-1 bg-slate-50 border border-slate-200 rounded-lg h-11">
            <button
              type="button"
              onClick={() => onChange({ orientation: 'portrait' })}
              className={`rounded-md text-xs font-medium transition-colors ${
                preferences.orientation === 'portrait'
                  ? 'bg-white text-slate-900 shadow-sm font-semibold'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Portrait
            </button>
            <button
              type="button"
              onClick={() => onChange({ orientation: 'landscape' })}
              className={`rounded-md text-xs font-medium transition-colors ${
                preferences.orientation === 'landscape'
                  ? 'bg-white text-slate-900 shadow-sm font-semibold'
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
          <label className="text-xs font-medium text-slate-700">Pages to Print</label>
          <div className="grid grid-cols-4 gap-1 p-1 bg-slate-50 border border-slate-200 rounded-lg text-xs">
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
                className={`py-2 rounded-md font-medium capitalize transition-colors ${
                  (preferences.page_selection === mode || (mode === 'custom' && preferences.page_selection === 'range'))
                    ? 'bg-white text-blue-700 shadow-sm font-semibold'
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
              className="mt-1 h-10 px-3 rounded-lg border border-slate-200 bg-white text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-700/20 focus:border-blue-700"
            />
          )}
        </div>
      )}

      {/* Hardware Note (Duplex disabled) */}
      <div className="flex items-start gap-2 p-2.5 rounded-lg bg-slate-50 border border-slate-200/80 text-xs text-slate-600">
        <Info className="w-4 h-4 text-slate-500 flex-shrink-0 mt-0.5" />
        <span>HP Smart Tank 585 prints single-sided. Double-sided is disabled in self-service mode.</span>
      </div>

      {/* 5. Progressive Disclosure: Advanced Settings */}
      <div className="border-t border-slate-100 pt-3">
        <button
          type="button"
          onClick={() => setShowAdvanced(!showAdvanced)}
          className="flex items-center justify-between w-full text-xs font-semibold text-slate-700 hover:text-slate-900 py-1"
        >
          <span>Advanced Quality & Scaling Options</span>
          {showAdvanced ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>

        {showAdvanced && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mt-3 pt-3 border-t border-slate-100/60">
            {/* Print Quality */}
            <div className="flex flex-col gap-1.5">
              <label className="text-xs font-medium text-slate-700">Print Quality</label>
              <select
                value={preferences.quality}
                onChange={(e) => onChange({ quality: e.target.value as any })}
                className="h-10 px-3 rounded-lg border border-slate-200 bg-white text-sm text-slate-900 focus:outline-none"
              >
                <option value="draft">Draft (Fastest)</option>
                <option value="normal">Normal (Recommended)</option>
                <option value="high">High Quality (Fine Detail)</option>
              </select>
            </div>

            {/* Scaling */}
            <div className="flex flex-col gap-1.5">
              <label className="text-xs font-medium text-slate-700">Page Scaling</label>
              <select
                value={preferences.scaling}
                onChange={(e) => onChange({ scaling: e.target.value as any })}
                className="h-10 px-3 rounded-lg border border-slate-200 bg-white text-sm text-slate-900 focus:outline-none"
              >
                <option value="fit">Fit to Printable Area</option>
                <option value="actual">Actual Size (100%)</option>
              </select>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
