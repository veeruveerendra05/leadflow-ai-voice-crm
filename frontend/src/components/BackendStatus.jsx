import { useEffect, useState } from 'react';
import { checkBackendHealth } from '../api/client';
import { Database, RefreshCw, CheckCircle2, AlertTriangle, XCircle, Sparkles } from 'lucide-react';

export default function BackendStatus({ compact = false }) {
  const [health, setHealth] = useState({
    loading: true,
    connected: false,
    app: '',
    database: { connected: false, configured: false, message: '' },
    latencyMs: null,
    error: null,
  });

  const fetchHealth = async () => {
    setHealth((prev) => ({ ...prev, loading: true }));
    const result = await checkBackendHealth();
    if (result.success) {
      setHealth({
        loading: false,
        connected: true,
        app: result.app,
        database: result.database,
        latencyMs: result.latencyMs,
        error: null,
      });
    } else {
      setHealth({
        loading: false,
        connected: false,
        app: '',
        database: { connected: false, configured: false, message: '' },
        latencyMs: null,
        error: result.message,
      });
    }
  };

  useEffect(() => {
    let isMounted = true;
    const runCheck = async () => {
      const result = await checkBackendHealth();
      if (!isMounted) return;
      if (result.success) {
        setHealth({
          loading: false,
          connected: true,
          app: result.app,
          database: result.database,
          latencyMs: result.latencyMs,
          error: null,
        });
      } else {
        setHealth({
          loading: false,
          connected: false,
          app: '',
          database: { connected: false, configured: false, message: '' },
          latencyMs: null,
          error: result.message,
        });
      }
    };

    runCheck();
    const interval = setInterval(runCheck, 15000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  if (compact) {
    return (
      <div className="flex items-center gap-2 text-xs">
        {/* API Health Pill */}
        <div
          className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full font-medium transition-all ${
            health.connected
              ? 'bg-[#17132E]/80 text-[#F2D78B] border border-[#D4AF37]/30 shadow-xs'
              : 'bg-rose-950/40 text-rose-300 border border-rose-500/30'
          }`}
          title={health.connected ? `FastAPI Online (${health.latencyMs}ms)` : 'FastAPI Offline'}
        >
          <span
            className={`w-2 h-2 rounded-full ${
              health.connected ? 'bg-[#D4AF37] shadow-[0_0_8px_#D4AF37] animate-pulse' : 'bg-rose-500'
            }`}
          />
          <span className="text-[11px] font-semibold">{health.connected ? 'AI Core Active' : 'API Offline'}</span>
        </div>

        {/* Database Health Pill */}
        <div
          className={`hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-full font-medium transition-all ${
            health.database.connected
              ? 'bg-[#7C3AED]/15 text-[#EAE2FF] border border-[#7C3AED]/30'
              : health.database.configured
              ? 'bg-amber-950/40 text-amber-300 border border-amber-500/30'
              : 'bg-slate-900/40 text-slate-400 border border-slate-700'
          }`}
          title={health.database.message || 'Database status'}
        >
          <Database className={`w-3 h-3 ${health.database.connected ? 'text-[#D4AF37]' : 'text-slate-400'}`} />
          <span className="text-[11px] font-medium">
            {health.database.connected ? 'Atlas Connected' : 'In-Memory Mirror'}
          </span>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-luxury space-y-4">
      <div className="flex items-center justify-between pb-3 border-b border-slate-100">
        <div className="flex items-center gap-2">
          <div className="p-2 rounded-xl bg-[#17132E] text-[#F2D78B]">
            <Sparkles className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-[#17132E]">System Diagnostics & Connectivity</h3>
            <p className="text-xs text-[#77718B]">Real-time operational status for API & MongoDB Atlas</p>
          </div>
        </div>
        <button
          onClick={fetchHealth}
          disabled={health.loading}
          className="p-1.5 rounded-lg text-slate-500 hover:text-[#7C3AED] hover:bg-[#EAE2FF]/50 transition-all"
          title="Refresh diagnostics"
        >
          <RefreshCw className={`w-4 h-4 ${health.loading ? 'animate-spin text-[#7C3AED]' : ''}`} />
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
        <div className="p-3 rounded-xl bg-[#FAF9F6] border border-slate-200/80 space-y-1">
          <span className="text-[#77718B] font-medium">FastAPI Backend</span>
          <div className="flex items-center gap-2">
            {health.connected ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            ) : (
              <XCircle className="w-4 h-4 text-rose-600" />
            )}
            <span className="font-bold text-[#17132E]">
              {health.connected ? `Connected (${health.latencyMs}ms)` : 'Unavailable'}
            </span>
          </div>
        </div>

        <div className="p-3 rounded-xl bg-[#FAF9F6] border border-slate-200/80 space-y-1">
          <span className="text-[#77718B] font-medium">MongoDB Atlas Database</span>
          <div className="flex items-center gap-2">
            {health.database.connected ? (
              <CheckCircle2 className="w-4 h-4 text-[#D4AF37]" />
            ) : health.database.configured ? (
              <AlertTriangle className="w-4 h-4 text-amber-500" />
            ) : (
              <XCircle className="w-4 h-4 text-rose-500" />
            )}
            <span className="font-bold text-[#17132E]">
              {health.database.connected ? 'leadflow_db (Persistent)' : 'Temporary Fallback'}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
