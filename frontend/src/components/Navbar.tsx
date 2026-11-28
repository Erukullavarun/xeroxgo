import React from 'react';
import { Printer, Globe, Wifi, Clock, CheckCircle2, AlertCircle } from 'lucide-react';
import { Language, translations } from '../utils/translations';
import { SystemSessionInfo } from '../types';

interface NavbarProps {
  session: SystemSessionInfo | null;
  lang: Language;
  onLanguageToggle: () => void;
  activeQueueLength?: number;
}

export const Navbar: React.FC<NavbarProps> = ({
  session,
  lang,
  onLanguageToggle,
  activeQueueLength = 0
}) => {
  const t = translations[lang];
  const printerState = session?.printer_status || 'Available';

  const isOnline = printerState !== 'Offline';
  const isAvailable = printerState === 'Available';

  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-40">
      <div className="max-w-6xl mx-auto px-4 py-3 flex items-center justify-between">
        {/* Brand & Tagline */}
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 rounded-lg bg-blue-600 flex items-center justify-center text-white font-bold text-xl shadow-sm">
            X
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="font-bold text-lg text-slate-900 tracking-tight">XeroxGo</span>
              <span className="text-xs px-2 py-0.5 rounded bg-blue-50 text-blue-700 font-medium border border-blue-200">
                HP Smart Tank 585
              </span>
            </div>
            <p className="text-xs text-slate-500 font-medium">
              {session?.shop_name || t.shopName} • {t.tagline}
            </p>
          </div>
        </div>

        {/* Live Status Indicators & Language Toggle */}
        <div className="flex items-center space-x-2 sm:space-x-3">
          {/* Printer Status Pill */}
          <div
            className={`hidden sm:flex items-center space-x-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${
              isAvailable
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : printerState === 'Busy'
                ? 'bg-blue-50 text-blue-700 border-blue-200'
                : 'bg-amber-50 text-amber-700 border-amber-200'
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                isAvailable ? 'bg-emerald-500 animate-pulse' : printerState === 'Busy' ? 'bg-blue-500' : 'bg-amber-500'
              }`}
            />
            <span>{printerState}</span>
          </div>

          {/* Queue Length */}
          <div className="flex items-center space-x-1 px-2.5 py-1 rounded-md bg-slate-100 text-slate-700 text-xs font-medium">
            <Clock className="w-3.5 h-3.5 text-slate-500" />
            <span>
              {activeQueueLength === 0 ? t.instantPrint : `${activeQueueLength} ${t.queueLength}`}
            </span>
          </div>

          {/* Bilingual Language Switcher */}
          <button
            onClick={onLanguageToggle}
            className="flex items-center space-x-1 px-2.5 py-1 rounded-md border border-slate-200 hover:bg-slate-50 text-slate-700 text-xs font-semibold transition-colors"
            title="Switch Language / భాషను మార్చండి"
          >
            <Globe className="w-3.5 h-3.5 text-blue-600" />
            <span>{lang === 'en' ? 'తెలుగు' : 'English'}</span>
          </button>
        </div>
      </div>
    </header>
  );
};
