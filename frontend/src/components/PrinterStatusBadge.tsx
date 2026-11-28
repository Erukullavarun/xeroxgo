import React from 'react';
import { CheckCircle2, AlertCircle, Clock, PauseCircle, WifiOff } from 'lucide-react';
import { PrinterStatusInfo } from '../types';

interface PrinterStatusBadgeProps {
  status: PrinterStatusInfo | null;
  isLoading?: boolean;
}

export const PrinterStatusBadge: React.FC<PrinterStatusBadgeProps> = ({ status, isLoading }) => {
  if (isLoading || !status) {
    return (
      <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200">
        <span className="w-1.5 h-1.5 rounded-full bg-slate-400 animate-pulse" />
        <span>Checking Printer...</span>
      </div>
    );
  }

  const state = status.state;

  if (state === 'Available') {
    return (
      <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-50 text-emerald-800 border border-emerald-200" title={status.status_message}>
        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
        <span>HP 585 Ready</span>
      </div>
    );
  }

  if (state === 'Busy') {
    return (
      <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-blue-50 text-blue-800 border border-blue-200" title={status.status_message}>
        <Clock className="w-3.5 h-3.5 text-blue-600 animate-spin" />
        <span>Printing ({status.active_jobs_count} in queue)</span>
      </div>
    );
  }

  if (state === 'Paper required') {
    return (
      <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-50 text-amber-800 border border-amber-200" title={status.status_message}>
        <AlertCircle className="w-3.5 h-3.5 text-amber-600" />
        <span>Paper Tray Empty</span>
      </div>
    );
  }

  if (state === 'Queue paused') {
    return (
      <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-slate-100 text-slate-800 border border-slate-300" title={status.status_message}>
        <PauseCircle className="w-3.5 h-3.5 text-slate-600" />
        <span>Queue Paused</span>
      </div>
    );
  }

  return (
    <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-rose-50 text-rose-800 border border-rose-200" title={status.status_message}>
      <WifiOff className="w-3.5 h-3.5 text-rose-600" />
      <span>Printer Offline</span>
    </div>
  );
};
