import React from 'react';
import { Link } from 'react-router-dom';
import { Printer, Monitor, Search, Globe, Shield } from 'lucide-react';
import { PrinterStatusInfo } from '../types';
import { Language } from '../utils/translations';
import { PrinterStatusBadge } from './PrinterStatusBadge';

interface AppHeaderProps {
  printerStatus: PrinterStatusInfo | null;
  activeQueueLength: number;
  currentLang: Language;
  onLanguageChange: (lang: Language) => void;
  onOpenTrackModal?: () => void;
}

export const AppHeader: React.FC<AppHeaderProps> = ({
  printerStatus,
  activeQueueLength,
  currentLang,
  onLanguageChange,
  onOpenTrackModal,
}) => {
  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-30 shadow-none">
      <div className="max-w-4xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between">
        {/* Brand & Shop Identity */}
        <Link to="/" className="flex items-center gap-2.5 focus-visible:outline-2 focus-visible:outline-blue-700 rounded-lg p-1">
          <div className="w-8 h-8 rounded-lg bg-blue-700 text-white flex items-center justify-center font-bold text-base shadow-sm">
            X
          </div>
          <div className="flex flex-col">
            <div className="flex items-center gap-1.5 leading-none">
              <span className="font-semibold text-slate-900 tracking-tight text-base">XeroxGo</span>
              <span className="text-[11px] font-medium text-slate-500 uppercase tracking-wider">Express</span>
            </div>
            <span className="text-[11px] text-slate-500 leading-tight">Scan. Customize. Print.</span>
          </div>
        </Link>

        {/* Right Section: Hardware Status, Queue, Controls */}
        <div className="flex items-center gap-2 sm:gap-3">
          {/* Real Printer Status */}
          <div className="hidden xs:flex">
            <PrinterStatusBadge status={printerStatus} />
          </div>

          {/* Queue Count Pill */}
          {activeQueueLength > 0 ? (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-700 border border-slate-200">
              <span className="w-1.5 h-1.5 rounded-full bg-blue-600 animate-pulse" />
              <span>{activeQueueLength} in queue</span>
            </span>
          ) : null}

          {/* TV Display Link */}
          <Link
            to="/tv"
            target="_blank"
            rel="noopener noreferrer"
            className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium text-slate-600 hover:text-slate-900 hover:bg-slate-50 rounded-lg border border-slate-200 transition-colors"
            title="In-Shop TV Queue Screen"
          >
            <Monitor className="w-3.5 h-3.5 text-slate-500" />
            <span>TV Queue</span>
          </Link>

          {/* Language Selector: Clean segmented toggle */}
          <div className="inline-flex items-center rounded-lg border border-slate-200 p-0.5 bg-slate-50 text-xs">
            <button
              type="button"
              onClick={() => onLanguageChange('en')}
              className={`px-2 py-1 rounded-md font-medium transition-colors ${
                currentLang === 'en'
                  ? 'bg-white text-blue-700 shadow-sm border border-slate-200/50'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              EN
            </button>
            <button
              type="button"
              onClick={() => onLanguageChange('te')}
              className={`px-2 py-1 rounded-md font-medium transition-colors ${
                currentLang === 'te'
                  ? 'bg-white text-blue-700 shadow-sm border border-slate-200/50'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              తెలుగు
            </button>
          </div>
        </div>
      </div>
    </header>
  );
};
