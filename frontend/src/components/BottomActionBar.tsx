import React from 'react';
import { Printer, Eye, ArrowRight, Loader2 } from 'lucide-react';

interface BottomActionBarProps {
  totalFiles: number;
  totalPages: number;
  colorMode: string;
  copies: number;
  onPrimaryClick: () => void;
  primaryLabel?: string;
  isLoading?: boolean;
  isDisabled?: boolean;
  secondaryAction?: React.ReactNode;
}

export const BottomActionBar: React.FC<BottomActionBarProps> = ({
  totalFiles,
  totalPages,
  colorMode,
  copies,
  onPrimaryClick,
  primaryLabel = 'Preview & Print',
  isLoading = false,
  isDisabled = false,
  secondaryAction,
}) => {
  const totalSheets = totalPages * copies;

  return (
    <div className="sticky bottom-0 left-0 right-0 z-20 bg-white border-t border-slate-200 px-4 py-3 sm:py-3.5 shadow-sm">
      <div className="max-w-4xl mx-auto flex items-center justify-between gap-4">
        {/* Left summary info */}
        <div className="flex flex-col text-left">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 leading-none">
            <span>{totalSheets} {totalSheets === 1 ? 'Sheet' : 'Sheets'} Required</span>
            <span className="text-slate-300">•</span>
            <span className="text-xs font-normal text-slate-500 capitalize">
              {colorMode === 'color' ? 'Full Color' : 'B&W'}
            </span>
          </div>
          <span className="text-xs text-slate-500 mt-1">
            {totalFiles} {totalFiles === 1 ? 'file' : 'files'} • {copies} {copies === 1 ? 'copy' : 'copies'}
          </span>
        </div>

        {/* Right action buttons */}
        <div className="flex items-center gap-2.5">
          {secondaryAction}

          <button
            type="button"
            onClick={onPrimaryClick}
            disabled={isDisabled || isLoading}
            className="inline-flex items-center justify-center gap-2 h-11 px-5 rounded-lg bg-blue-700 hover:bg-blue-800 text-white font-medium text-sm transition-colors shadow-sm disabled:opacity-40 disabled:pointer-events-none min-w-[140px]"
          >
            {isLoading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Processing...</span>
              </>
            ) : (
              <>
                <span>{primaryLabel}</span>
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};
