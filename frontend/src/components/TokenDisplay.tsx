import React from 'react';
import { CheckCircle2, Clock, AlertCircle, XCircle, Printer, ArrowLeft, RefreshCw } from 'lucide-react';
import { OrderTracking } from '../types';

interface TokenDisplayProps {
  tracking: OrderTracking;
  onCancelOrder?: () => void;
  isCancelling?: boolean;
  onPrintAnother?: () => void;
}

export const TokenDisplay: React.FC<TokenDisplayProps> = ({
  tracking,
  onCancelOrder,
  isCancelling = false,
  onPrintAnother,
}) => {
  const isQueued = tracking.status === 'queued';
  const isPrinting = tracking.status === 'printing';
  const isCompleted = tracking.status === 'completed';
  const isFailed = tracking.status === 'failed';
  const isCancelled = tracking.status === 'cancelled';

  return (
    <div className="flex flex-col items-center text-center p-6 sm:p-8 bg-white border border-slate-200 rounded-2xl max-w-md mx-auto">
      {/* Status Icon */}
      <div className="mb-4">
        {isCompleted && (
          <div className="w-14 h-14 rounded-full bg-emerald-50 text-emerald-600 border border-emerald-200 flex items-center justify-center">
            <CheckCircle2 className="w-8 h-8" />
          </div>
        )}
        {isPrinting && (
          <div className="w-14 h-14 rounded-full bg-blue-50 text-blue-700 border border-blue-200 flex items-center justify-center">
            <Printer className="w-8 h-8 animate-pulse" />
          </div>
        )}
        {isQueued && (
          <div className="w-14 h-14 rounded-full bg-slate-100 text-slate-700 border border-slate-200 flex items-center justify-center">
            <Clock className="w-8 h-8 animate-spin" />
          </div>
        )}
        {(isFailed || isCancelled) && (
          <div className="w-14 h-14 rounded-full bg-rose-50 text-rose-600 border border-rose-200 flex items-center justify-center">
            <XCircle className="w-8 h-8" />
          </div>
        )}
      </div>

      {/* Digital Token Badge */}
      <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">
        Queue Token
      </span>
      <div className="inline-block px-6 py-2.5 rounded-xl bg-slate-900 text-white font-mono text-3xl sm:text-4xl font-bold tracking-wider mb-3 shadow-sm">
        {tracking.token_number}
      </div>

      {/* State Badge & Message */}
      <div className="flex items-center gap-2 mb-2">
        <span className="text-sm font-semibold text-slate-900 capitalize">
          {isPrinting ? 'Printing in Progress' : isQueued ? 'In Print Queue' : isCompleted ? 'Ready for Collection' : tracking.status}
        </span>
      </div>

      <p className="text-sm text-slate-600 mb-6 max-w-xs leading-relaxed">
        {tracking.status_message || (isCompleted ? 'Collect your printouts from the HP Smart Tank 585 tray.' : 'Waiting for printer.')}
      </p>

      {/* Order Details Grid */}
      <div className="w-full grid grid-cols-3 gap-2 p-3 bg-slate-50 border border-slate-200 rounded-xl text-left mb-6 text-xs">
        <div>
          <span className="text-slate-400 block">Queue Pos</span>
          <span className="font-semibold text-slate-800 text-sm">
            #{tracking.queue_position}
          </span>
        </div>
        <div>
          <span className="text-slate-400 block">Sheets</span>
          <span className="font-semibold text-slate-800 text-sm">
            {tracking.estimated_sheets}
          </span>
        </div>
        <div>
          <span className="text-slate-400 block">Mode</span>
          <span className="font-semibold text-slate-800 text-sm capitalize">
            {tracking.color_mode === 'color' ? 'Color' : 'B&W'}
          </span>
        </div>
      </div>

      {/* Actions */}
      <div className="w-full flex flex-col gap-2.5">
        {isQueued && onCancelOrder && (
          <button
            type="button"
            onClick={onCancelOrder}
            disabled={isCancelling}
            className="w-full h-11 px-4 rounded-lg bg-white border border-rose-200 text-rose-700 hover:bg-rose-50 font-medium text-sm transition-colors disabled:opacity-50"
          >
            {isCancelling ? 'Cancelling Order...' : 'Cancel Pending Print'}
          </button>
        )}

        {onPrintAnother && (
          <button
            type="button"
            onClick={onPrintAnother}
            className="w-full h-11 px-4 rounded-lg bg-blue-700 hover:bg-blue-800 text-white font-medium text-sm transition-colors shadow-sm flex items-center justify-center gap-2"
          >
            <RefreshCw className="w-4 h-4" />
            <span>Print Another Document</span>
          </button>
        )}
      </div>
    </div>
  );
};
