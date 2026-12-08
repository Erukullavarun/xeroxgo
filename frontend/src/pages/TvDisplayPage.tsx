import React, { useState, useEffect } from 'react';
import { Printer, Clock, Maximize2, Minimize2, CheckCircle2 } from 'lucide-react';
import { getQueueStatus, getPrinterStatus } from '../services/api';
import { QueueStatusResponse, PrinterStatusInfo } from '../types';

export const TvDisplayPage: React.FC = () => {
  const [queue, setQueue] = useState<QueueStatusResponse | null>(null);
  const [printer, setPrinter] = useState<PrinterStatusInfo | null>(null);
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);
  const [currentTime, setCurrentTime] = useState<string>('');

  const loadData = async () => {
    try {
      const [qData, pData] = await Promise.all([
        getQueueStatus().catch(() => null),
        getPrinterStatus().catch(() => null)
      ]);
      if (qData) setQueue(qData);
      if (pData) setPrinter(pData);
    } catch (e) {
      console.error('Failed to load queue data:', e);
    }
  };

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 3000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    const timer = setInterval(() => {
      const now = new Date();
      setCurrentTime(now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }));
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const toggleFullscreen = () => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen().then(() => setIsFullscreen(true)).catch(() => {});
    } else {
      document.exitFullscreen().then(() => setIsFullscreen(false)).catch(() => {});
    }
  };

  return (
    <div className="min-h-screen bg-slate-900 text-white flex flex-col justify-between p-6 sm:p-8 select-none">
      {/* Header */}
      <header className="flex items-center justify-between border-b border-slate-800 pb-5">
        <div className="flex items-center space-x-4">
          <div className="w-12 h-12 rounded-xl bg-blue-600 flex items-center justify-center font-black text-2xl text-white shadow-lg">
            X
          </div>
          <div>
            <div className="flex items-center space-x-3">
              <h1 className="text-2xl font-black tracking-tight">XeroxGo Express</h1>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-blue-500/20 text-blue-400 border border-blue-500/30">
                HP Smart Tank 585
              </span>
            </div>
            <p className="text-xs text-slate-400 font-medium">Self-service shop printing</p>
          </div>
        </div>

        <div className="flex items-center space-x-6">
          <div className="text-right">
            <p className="text-2xl font-mono font-bold tracking-wider">{currentTime}</p>
            <div className={`flex items-center space-x-1.5 justify-end text-xs ${printer?.is_online === false ? 'text-rose-400' : 'text-emerald-400'}`}>
              <span className={`w-2 h-2 rounded-full ${printer?.is_online === false ? 'bg-rose-500' : 'bg-emerald-500 animate-pulse'}`}></span>
              <span>Printer: {printer?.state || 'Checking...'}</span>
            </div>
          </div>

          <button
            onClick={toggleFullscreen}
            className="p-2.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 transition-colors"
            title="Toggle Fullscreen"
          >
            {isFullscreen ? <Minimize2 className="w-5 h-5" /> : <Maximize2 className="w-5 h-5" />}
          </button>
        </div>
      </header>

      {/* Main Boards */}
      <main className="flex-1 grid grid-cols-1 md:grid-cols-2 gap-6 my-6">
        {/* Currently Printing Board */}
        <div className="bg-slate-800/60 rounded-2xl p-6 border border-slate-700/60 flex flex-col justify-between">
          <div>
            <div className="flex items-center space-x-2 text-blue-400 font-bold text-sm uppercase tracking-wider mb-4">
              <Printer className="w-5 h-5 animate-pulse" />
              <span>Now Printing</span>
            </div>

            {queue?.currently_printing_token ? (
              <div className="text-center py-10 space-y-3">
                <span className="text-7xl sm:text-8xl font-black text-blue-400 font-mono tracking-tight drop-shadow-md">
                  {queue.currently_printing_token}
                </span>
                <p className="text-sm font-semibold text-slate-300">Printing in progress on HP Smart Tank 585</p>
              </div>
            ) : (
              <div className="text-center py-16 text-slate-500">
                <p className="text-lg font-bold">No active printing job</p>
                <p className="text-xs mt-1">Next customer order will print immediately</p>
              </div>
            )}
          </div>

          <div className="bg-slate-900/60 p-4 rounded-xl border border-slate-800 text-xs text-slate-400 flex items-center justify-between">
            <span>Estimated Wait: ~{queue?.estimated_wait_time_minutes || 0} mins</span>
            <span>Total in Queue: {queue?.active_queue_length || 0}</span>
          </div>
        </div>

        {/* In Queue Tokens Board */}
        <div className="bg-slate-800/60 rounded-2xl p-6 border border-slate-700/60 flex flex-col justify-between">
          <div>
            <div className="flex items-center space-x-2 text-amber-400 font-bold text-sm uppercase tracking-wider mb-4">
              <Clock className="w-5 h-5" />
              <span>Next in Queue</span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              {queue?.items && queue.items.length > 0 ? (
                queue.items.map((item, idx) => (
                  <div
                    key={item.token_number}
                    className={`p-3 rounded-xl border text-center transition-all ${
                      item.status === 'printing'
                        ? 'bg-blue-600/20 border-blue-500 text-blue-300'
                        : 'bg-slate-900/50 border-slate-800 text-slate-200'
                    }`}
                  >
                    <p className="text-xs text-slate-400 font-mono">#{idx + 1}</p>
                    <p className="text-2xl font-black font-mono mt-1">{item.token_number}</p>
                    <p className="text-[10px] text-slate-400 mt-1 capitalize">{item.status}</p>
                  </div>
                ))
              ) : (
                <div className="col-span-3 text-center py-16 text-slate-500">
                  <p className="text-base font-bold">Queue is currently clear</p>
                  <p className="text-xs mt-1">Scan QR code to submit a print order</p>
                </div>
              )}
            </div>
          </div>

          <div className="bg-slate-900/60 p-4 rounded-xl border border-slate-800 text-xs text-slate-400 text-center">
            Collect printed documents directly from the output tray
          </div>
        </div>
      </main>

      {/* Footer Instructions */}
      <footer className="border-t border-slate-800 pt-4 flex flex-col sm:flex-row items-center justify-between text-xs text-slate-400">
        <span>Connect Wi-Fi: XeroxGo-Local • Web URL: http://192.168.50.10</span>
        <span>HP Smart Tank 585 Queue Monitor</span>
      </footer>
    </div>
  );
};
