import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Printer, Settings, AlertTriangle, ShieldCheck,
  RefreshCw, Power, Trash2, Cpu, HardDrive, FileText
} from 'lucide-react';
import { SystemHealthResponse, PrinterStatusInfo, PrinterCapabilities } from '../types';
import { getPrinterStatus, getPrinterCapabilities } from '../services/api';

export const AdminDashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const [pin, setPin] = useState<string>('1234');
  const [health, setHealth] = useState<SystemHealthResponse | null>(null);
  const [printerStatus, setPrinterStatus] = useState<PrinterStatusInfo | null>(null);
  const [capabilities, setCapabilities] = useState<PrinterCapabilities | null>(null);
  const [isTestPrinting, setIsTestPrinting] = useState<boolean>(false);
  const [autoPrintEnabled, setAutoPrintEnabled] = useState<boolean>(true);
  const [shopName, setShopName] = useState<string>('XeroxGo Express');
  const [saveMessage, setSaveMessage] = useState<string | null>(null);

  const loadData = async () => {
    try {
      const resHealth = await fetch('/api/health');
      if (resHealth.ok) setHealth(await resHealth.json());

      const [pStat, pCaps] = await Promise.all([
        getPrinterStatus().catch(() => null),
        getPrinterCapabilities().catch(() => null)
      ]);
      if (pStat) setPrinterStatus(pStat);
      if (pCaps) setCapabilities(pCaps);
    } catch (e) {
      console.error('Failed to load maintenance data:', e);
    }
  };

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 5000);
    return () => clearInterval(interval);
  }, []);

  const handleTestPrint = async () => {
    try {
      setIsTestPrinting(true);
      const res = await fetch('/api/maintenance/test-print', {
        method: 'POST',
        headers: { 'X-Owner-PIN': pin }
      });
      if (res.ok) {
        alert('Test print page sent to HP Smart Tank 585. Please check the output tray.');
      } else {
        const errData = await res.json().catch(() => ({ detail: 'Failed to trigger test print.' }));
        alert(errData.detail || 'Failed to trigger test print.');
      }
    } catch {
      alert('Error triggering test print.');
    } finally {
      setIsTestPrinting(false);
    }
  };

  const handleToggleAutoPrint = async () => {
    const nextVal = !autoPrintEnabled;
    try {
      const res = await fetch('/api/maintenance/settings', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Owner-PIN': pin
        },
        body: JSON.stringify({ auto_print_enabled: nextVal })
      });
      if (res.ok) {
        setAutoPrintEnabled(nextVal);
        setSaveMessage(`Auto-printing is now ${nextVal ? 'ENABLED' : 'PAUSED'}.`);
      }
    } catch {
      alert('Failed to update setting.');
    }
  };

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await fetch('/api/maintenance/settings', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Owner-PIN': pin
        },
        body: JSON.stringify({ shop_name: shopName })
      });
      if (res.ok) {
        setSaveMessage('Settings saved successfully.');
      }
    } catch {
      alert('Failed to save settings.');
    }
  };

  return (
    <div className="min-h-screen bg-slate-100 p-4 sm:p-6 text-slate-900">
      <div className="max-w-4xl mx-auto space-y-6">
        {/* Header */}
        <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-lg bg-blue-600 flex items-center justify-center text-white font-bold">
              <Settings className="w-5 h-5" />
            </div>
            <div>
              <h1 className="font-bold text-lg text-slate-900">XeroxGo Maintenance Console</h1>
              <p className="text-xs text-slate-500">HP Smart Tank 585 Hardware & System Diagnostics</p>
            </div>
          </div>
          <button
            onClick={() => navigate('/')}
            className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50"
          >
            Back to Customer View
          </button>
        </div>

        {/* System Diagnostics Bar */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
            <div className="flex items-center space-x-2 text-slate-500 mb-1">
              <Cpu className="w-4 h-4 text-blue-600" />
              <span>CPU Load</span>
            </div>
            <p className="text-lg font-bold text-slate-900">{health?.cpu_percent || 0}%</p>
          </div>

          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
            <div className="flex items-center space-x-2 text-slate-500 mb-1">
              <HardDrive className="w-4 h-4 text-blue-600" />
              <span>Storage Free</span>
            </div>
            <p className="text-lg font-bold text-slate-900">{health?.storage_free_mb || 0} MB</p>
          </div>

          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
            <div className="flex items-center space-x-2 text-slate-500 mb-1">
              <Printer className="w-4 h-4 text-blue-600" />
              <span>Printer State</span>
            </div>
            <p className="text-lg font-bold text-emerald-600">{printerStatus?.state || 'Available'}</p>
          </div>

          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs">
            <div className="flex items-center space-x-2 text-slate-500 mb-1">
              <ShieldCheck className="w-4 h-4 text-blue-600" />
              <span>Database WAL</span>
            </div>
            <p className="text-lg font-bold text-slate-900">{health?.database_ok ? 'Healthy' : 'Error'}</p>
          </div>
        </div>

        {/* Controls Card */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {/* Hardware & Test Print */}
          <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-4 text-xs">
            <h3 className="font-bold text-sm text-slate-900 border-b border-slate-100 pb-2 flex items-center justify-between">
              <span>HP Smart Tank 585 Control</span>
              <span className="text-[11px] font-normal text-slate-500">CUPS Driverless IPP</span>
            </h3>

            <div className="space-y-2 text-slate-600">
              <div className="flex justify-between">
                <span>Model:</span>
                <span className="font-semibold text-slate-900">{capabilities?.model || 'HP Smart Tank 585'}</span>
              </div>
              <div className="flex justify-between">
                <span>Tray Status:</span>
                <span className="font-semibold text-slate-900 capitalize">{printerStatus?.paper_tray_status || 'Ready'}</span>
              </div>
              <div className="flex justify-between">
                <span>Automatic Duplex:</span>
                <span className="font-semibold text-slate-900">Disabled (Hardware unsupported)</span>
              </div>
              <div className="flex justify-between">
                <span>A3 Support:</span>
                <span className="font-semibold text-slate-900">No (A4 standard)</span>
              </div>
            </div>

            <div className="pt-2 border-t border-slate-100 space-y-2">
              <button
                type="button"
                disabled={isTestPrinting}
                onClick={handleTestPrint}
                className="w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-bold rounded-lg shadow-xs transition-colors flex items-center justify-center space-x-2"
              >
                <Printer className="w-4 h-4" />
                <span>{isTestPrinting ? 'Printing Test Page...' : 'Perform Hardware Test Print'}</span>
              </button>

              <button
                type="button"
                onClick={handleToggleAutoPrint}
                className={`w-full py-2.5 px-4 rounded-lg font-bold text-xs border transition-colors flex items-center justify-center space-x-2 ${
                  autoPrintEnabled
                    ? 'border-amber-300 bg-amber-50 text-amber-800 hover:bg-amber-100'
                    : 'border-emerald-300 bg-emerald-50 text-emerald-800 hover:bg-emerald-100'
                }`}
              >
                <Power className="w-4 h-4" />
                <span>{autoPrintEnabled ? 'Pause Automatic Printing' : 'Resume Automatic Printing'}</span>
              </button>
            </div>
          </div>

          {/* Shop Configuration */}
          <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-4 text-xs">
            <h3 className="font-bold text-sm text-slate-900 border-b border-slate-100 pb-2">
              Shop & Offline Network Settings
            </h3>

            <form onSubmit={handleSaveSettings} className="space-y-3">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Shop Name</label>
                <input
                  type="text"
                  value={shopName}
                  onChange={(e) => setShopName(e.target.value)}
                  className="w-full border border-slate-300 rounded-md px-3 py-2 text-xs focus:ring-1 focus:ring-blue-600"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Wi-Fi SSID</label>
                <input
                  type="text"
                  value="XeroxGo-Local"
                  disabled
                  className="w-full border border-slate-200 bg-slate-50 text-slate-500 rounded-md px-3 py-2 text-xs"
                />
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Server Local IP</label>
                <input
                  type="text"
                  value="192.168.50.10"
                  disabled
                  className="w-full border border-slate-200 bg-slate-50 text-slate-500 rounded-md px-3 py-2 text-xs font-mono"
                />
              </div>

              {saveMessage && (
                <p className="text-xs text-emerald-600 font-semibold">{saveMessage}</p>
              )}

              <button
                type="submit"
                className="w-full py-2.5 px-4 bg-slate-800 hover:bg-slate-900 text-white font-bold rounded-lg shadow-xs transition-colors"
              >
                Save Settings
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
};
