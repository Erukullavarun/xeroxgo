import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { Shield, Lock, ArrowLeft, AlertCircle } from 'lucide-react';

export const AdminLoginPage: React.FC = () => {
  const navigate = useNavigate();
  const [pin, setPin] = useState<string>('1234');
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (pin.trim() === '1234') {
      localStorage.setItem('xeroxgo_maintenance_pin', pin);
      navigate('/admin/dashboard');
    } else {
      setError('Invalid maintenance PIN. Default is 1234.');
    }
  };

  return (
    <div className="min-h-screen bg-slate-900 flex flex-col justify-center py-12 px-4 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center">
        <Link to="/" className="inline-flex items-center space-x-1.5 text-xs text-slate-400 hover:text-white mb-6 font-semibold">
          <ArrowLeft className="w-4 h-4" /> <span>Back to Customer Upload</span>
        </Link>
        <div className="w-12 h-12 rounded-xl bg-blue-600 text-white flex items-center justify-center font-black text-2xl mx-auto shadow-md mb-3">
          X
        </div>
        <h2 className="text-2xl font-bold text-white tracking-tight">XeroxGo Maintenance Console</h2>
        <p className="mt-1 text-xs text-slate-400">Restricted hardware & diagnostic access for owner</p>
      </div>

      <div className="mt-6 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-white py-8 px-6 shadow-xl rounded-xl border border-slate-200">
          <form className="space-y-4" onSubmit={handleSubmit}>
            {error && (
              <div className="bg-red-50 border border-red-200 text-red-700 p-3 rounded-md text-xs flex items-center space-x-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Owner Maintenance PIN
              </label>
              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-400">
                  <Lock className="w-4 h-4" />
                </div>
                <input
                  type="password"
                  value={pin}
                  onChange={(e) => setPin(e.target.value)}
                  placeholder="Enter 4-digit PIN (default 1234)"
                  className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-md text-xs focus:ring-1 focus:ring-blue-600"
                />
              </div>
              <p className="text-[11px] text-slate-500 mt-1">Default hardware setup PIN: 1234</p>
            </div>

            <button
              type="submit"
              className="w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-700 text-white font-bold text-xs rounded-md shadow-xs transition-colors"
            >
              Access Maintenance Console
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
