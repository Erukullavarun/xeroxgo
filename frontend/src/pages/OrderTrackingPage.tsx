import React, { useState, useEffect } from 'react';
import { useParams, useSearchParams, Link } from 'react-router-dom';
import {
  Printer, CheckCircle2, Clock, AlertCircle, XCircle,
  FileText, ArrowLeft, RefreshCw, ShieldCheck
} from 'lucide-react';
import { OrderTracking } from '../types';
import { Language, translations } from '../utils/translations';
import { getOrderStatus, cancelOrder } from '../services/api';

export const OrderTrackingPage: React.FC = () => {
  const { orderId } = useParams<{ orderId: string }>();
  const [searchParams] = useSearchParams();
  const secret = searchParams.get('secret') || undefined;

  const [lang, setLang] = useState<Language>('en');
  const t = translations[lang];

  const [order, setOrder] = useState<OrderTracking | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [isCancelling, setIsCancelling] = useState<boolean>(false);

  // Load Order Status
  const loadOrder = async () => {
    if (!orderId) {
      setError('Missing order token or ID.');
      setIsLoading(false);
      return;
    }
    try {
      const data = await getOrderStatus(orderId, secret);
      setOrder(data);
    } catch (err: any) {
      setError(err.message || 'Could not find order. Please verify your token.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadOrder();
    // Poll every 2.5 seconds while order is in flight
    const timer = setInterval(() => {
      if (order?.status !== 'completed' && order?.status !== 'cancelled' && order?.status !== 'failed') {
        loadOrder();
      }
    }, 2500);

    return () => clearInterval(timer);
  }, [orderId, secret, order?.status]);

  const handleCancel = async () => {
    if (!orderId || !window.confirm(t.cancelConfirm)) return;
    try {
      setIsCancelling(true);
      await cancelOrder(orderId, secret);
      await loadOrder();
    } catch (err: any) {
      alert(err.message || 'Could not cancel order');
    } finally {
      setIsCancelling(false);
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center p-4">
        <div className="w-10 h-10 border-4 border-blue-600 border-t-transparent rounded-full animate-spin mb-3"></div>
        <p className="text-sm font-semibold text-slate-700">Checking print status...</p>
      </div>
    );
  }

  if (error || !order) {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center p-4">
        <div className="bg-white p-6 rounded-xl shadow-sm border border-slate-200 max-w-md text-center space-y-3">
          <AlertCircle className="w-10 h-10 text-amber-500 mx-auto" />
          <h2 className="text-lg font-bold text-slate-900">Order Not Found</h2>
          <p className="text-xs text-slate-600">{error || 'Unable to retrieve order details.'}</p>
          <Link
            to="/"
            className="inline-flex items-center space-x-1.5 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-semibold text-xs rounded-md shadow-xs transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Return to Printing</span>
          </Link>
        </div>
      </div>
    );
  }

  const isQueued = order.status === 'queued';
  const isPrinting = order.status === 'printing';
  const isCompleted = order.status === 'completed';
  const isCancelled = order.status === 'cancelled';
  const isFailed = order.status === 'failed';

  return (
    <div className="min-h-screen bg-slate-50 pb-16">
      <header className="bg-white border-b border-slate-200 py-3 px-4">
        <div className="max-w-2xl mx-auto flex items-center justify-between">
          <Link to="/" className="flex items-center space-x-2 text-xs font-semibold text-slate-700 hover:text-blue-600">
            <ArrowLeft className="w-4 h-4" />
            <span>New Print Job</span>
          </Link>
          <span className="text-xs font-bold text-slate-900">XeroxGo Live Token</span>
        </div>
      </header>

      <main className="max-w-xl mx-auto px-4 py-6 space-y-5">
        {/* Token Card */}
        <div className="bg-white border border-slate-200 rounded-2xl p-6 sm:p-8 text-center shadow-sm space-y-4">
          <p className="text-xs font-bold uppercase tracking-wider text-slate-400">
            {t.tokenNumber}
          </p>

          <div className="inline-block px-8 py-3 rounded-2xl bg-blue-50 border-2 border-blue-600 text-blue-900 text-4xl sm:text-5xl font-extrabold tracking-tight">
            {order.token_number}
          </div>

          {/* Status Badge */}
          <div className="flex items-center justify-center space-x-2">
            {isQueued && (
              <span className="inline-flex items-center space-x-1 px-3 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200">
                <Clock className="w-3.5 h-3.5 animate-spin" />
                <span>{t.status_queued}</span>
              </span>
            )}
            {isPrinting && (
              <span className="inline-flex items-center space-x-1 px-3 py-1 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">
                <Printer className="w-3.5 h-3.5 animate-pulse" />
                <span>{t.status_printing}</span>
              </span>
            )}
            {isCompleted && (
              <span className="inline-flex items-center space-x-1 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>{t.status_completed}</span>
              </span>
            )}
            {isCancelled && (
              <span className="inline-flex items-center space-x-1 px-3 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-600 border border-slate-200">
                <XCircle className="w-3.5 h-3.5" />
                <span>{t.status_cancelled}</span>
              </span>
            )}
            {isFailed && (
              <span className="inline-flex items-center space-x-1 px-3 py-1 rounded-full text-xs font-semibold bg-red-50 text-red-700 border border-red-200">
                <AlertCircle className="w-3.5 h-3.5" />
                <span>{t.status_failed}</span>
              </span>
            )}
          </div>

          <p className="text-xs font-medium text-slate-600 max-w-sm mx-auto">
            {order.status_message}
          </p>

          {/* Instructions upon completion */}
          {isCompleted && (
            <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl text-emerald-900 text-xs font-medium space-y-1">
              <p className="font-bold text-sm">Your documents are ready!</p>
              <p>{t.counterInstruction}</p>
            </div>
          )}

          {/* Queue Details */}
          {isQueued && (
            <div className="grid grid-cols-2 gap-3 pt-3 border-t border-slate-100 text-xs text-slate-600">
              <div className="p-3 bg-slate-50 rounded-lg">
                <p className="font-medium text-slate-400 text-[11px]">{t.ordersAhead}</p>
                <p className="text-base font-bold text-slate-900 mt-0.5">#{order.queue_position}</p>
              </div>
              <div className="p-3 bg-slate-50 rounded-lg">
                <p className="font-medium text-slate-400 text-[11px]">{t.estWait}</p>
                <p className="text-base font-bold text-slate-900 mt-0.5">~{order.estimated_wait_time_minutes} {t.mins}</p>
              </div>
            </div>
          )}
        </div>

        {/* Order Details Specifications */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs space-y-3 text-xs">
          <h4 className="font-bold text-slate-900 uppercase tracking-wider text-[11px] border-b border-slate-100 pb-2">
            Print Specifications
          </h4>

          <div className="space-y-2 text-slate-600">
            <div className="flex justify-between">
              <span>Printer:</span>
              <span className="font-semibold text-slate-900">HP Smart Tank 585</span>
            </div>
            <div className="flex justify-between">
              <span>Total Document Pages:</span>
              <span className="font-semibold text-slate-900">{order.total_pages}</span>
            </div>
            <div className="flex justify-between">
              <span>Paper Sheets:</span>
              <span className="font-semibold text-slate-900">{order.estimated_sheets} Sheets</span>
            </div>
            <div className="flex justify-between">
              <span>Color Mode:</span>
              <span className="font-semibold text-slate-900 capitalize">{order.color_mode}</span>
            </div>
            <div className="flex justify-between">
              <span>Copies:</span>
              <span className="font-semibold text-slate-900">{order.copies}</span>
            </div>
            {order.total_amount > 0 && (
              <div className="flex justify-between pt-2 border-t border-slate-100 font-bold text-blue-700">
                <span>Amount Payable:</span>
                <span>₹{order.total_amount.toFixed(2)}</span>
              </div>
            )}
          </div>

          {/* Cancel Order Option (Allowed while queued) */}
          {order.can_cancel && (
            <div className="pt-3 border-t border-slate-100">
              <button
                type="button"
                disabled={isCancelling}
                onClick={handleCancel}
                className="w-full py-2 px-3 border border-red-200 text-red-600 hover:bg-red-50 rounded-lg font-semibold text-xs transition-colors"
              >
                {isCancelling ? 'Cancelling...' : t.cancelOrder}
              </button>
            </div>
          )}
        </div>
      </main>
    </div>
  );
};
