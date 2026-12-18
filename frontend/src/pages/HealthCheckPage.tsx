import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Database,
  RefreshCw,
  Server,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import { API_BASE_URL, getHealth, getSystemInfo } from '../services/api';
import type { HealthResponse, SystemInfoResponse } from '../types/system';

type ConnectionState = 'checking' | 'connected' | 'degraded' | 'error';

interface StatusSnapshot {
  state: ConnectionState;
  health: HealthResponse | null;
  systemInfo: SystemInfoResponse | null;
  errorMessage: string | null;
  lastChecked: string;
}

async function queryBackend(signal?: AbortSignal): Promise<StatusSnapshot | null> {
  try {
    const [healthData, infoData] = await Promise.all([
      getHealth(signal),
      getSystemInfo(signal),
    ]);
    return {
      state: healthData.status === 'ok' ? 'connected' : 'degraded',
      health: healthData,
      systemInfo: infoData,
      errorMessage: null,
      lastChecked: new Date().toLocaleTimeString(),
    };
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      return null;
    }
    return {
      state: 'error',
      health: null,
      systemInfo: null,
      errorMessage: err instanceof Error ? err.message : 'Unable to reach backend API.',
      lastChecked: new Date().toLocaleTimeString(),
    };
  }
}

export function HealthCheckPage() {
  const [snapshot, setSnapshot] = useState<StatusSnapshot>({
    state: 'checking',
    health: null,
    systemInfo: null,
    errorMessage: null,
    lastChecked: '',
  });
  const { state, health, systemInfo, errorMessage } = snapshot;
  const lastChecked = snapshot.lastChecked || null;

  const handleRecheck = useCallback(() => {
    setSnapshot((prev) => ({ ...prev, state: 'checking', errorMessage: null }));
    void queryBackend().then((result) => {
      if (result) {
        setSnapshot(result);
      }
    });
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;

    void queryBackend(controller.signal).then((result) => {
      if (!cancelled && result) {
        setSnapshot(result);
      }
    });

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, []);

  const statusBadge = {
    checking: {
      label: 'Checking Backend…',
      classes: 'border-slate-600 bg-slate-800/80 text-slate-200',
      icon: <RefreshCw className="h-4 w-4 animate-spin" />,
    },
    connected: {
      label: 'Backend Connected',
      classes: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300',
      icon: <CheckCircle2 className="h-4 w-4" />,
    },
    degraded: {
      label: 'Backend Degraded',
      classes: 'border-amber-500/40 bg-amber-500/10 text-amber-300',
      icon: <AlertTriangle className="h-4 w-4" />,
    },
    error: {
      label: 'Backend Disconnected',
      classes: 'border-rose-500/40 bg-rose-500/10 text-rose-300',
      icon: <XCircle className="h-4 w-4" />,
    },
  }[state];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-5xl px-6 py-12">
        {/* Header */}
        <header className="flex flex-col gap-4 border-b border-slate-800 pb-8 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-amber-400">
              <ShieldAlert className="h-4 w-4" />
              IIT Madras Road Safety Innovation Challenge 2027
            </div>
            <h1 className="text-3xl font-bold tracking-tight text-white">BlindGuard</h1>
            <p className="mt-1 text-sm text-slate-400">
              Phase 1 Environment &amp; Backend Health Verification (Temporary Page)
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <span
              className={`inline-flex items-center gap-2 rounded-full border px-3.5 py-1.5 text-sm font-medium ${statusBadge.classes}`}
              role="status"
            >
              {statusBadge.icon}
              {statusBadge.label}
            </span>

            <button
              type="button"
              onClick={handleRecheck}
              disabled={state === 'checking'}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 px-3.5 py-1.5 text-sm font-medium text-slate-200 transition hover:border-slate-500 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
            >
              <RefreshCw className={`h-4 w-4 ${state === 'checking' ? 'animate-spin' : ''}`} />
              Re-check
            </button>
          </div>
        </header>

        {/* Connection Error Panel */}
        {state === 'error' && (
          <section className="mt-8 rounded-xl border border-rose-500/30 bg-rose-950/30 p-6">
            <h2 className="flex items-center gap-2 text-base font-semibold text-rose-200">
              <XCircle className="h-5 w-5" />
              Could not connect to BlindGuard backend
            </h2>
            <p className="mt-2 font-mono text-sm text-rose-300">{errorMessage}</p>
            <p className="mt-3 text-sm text-slate-300">
              Expected backend API at{' '}
              <code className="rounded bg-slate-900 px-1.5 py-0.5 text-slate-100">
                {API_BASE_URL}
              </code>
              . Start the backend using{' '}
              <code className="rounded bg-slate-900 px-1.5 py-0.5 text-slate-100">
                .\scripts\start-backend.ps1
              </code>
              .
            </p>
          </section>
        )}

        {/* Health Summary Cards */}
        <section className="mt-8 grid gap-4 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-slate-400">
              <Server className="h-4 w-4 text-sky-400" />
              API Service
            </div>
            <p className="mt-2 text-lg font-semibold text-white">
              {health ? `${health.service} v${health.version}` : '—'}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              Status: {health ? health.status : state}
            </p>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-slate-400">
              <Database className="h-4 w-4 text-emerald-400" />
              SQLite Database
            </div>
            <p className="mt-2 text-lg font-semibold text-white">
              {health ? (health.database_connected ? 'Connected' : 'Unavailable') : '—'}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              Endpoint: {API_BASE_URL}/api/health
            </p>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-slate-400">
              <Cpu className="h-4 w-4 text-amber-400" />
              Inference Device
            </div>
            <p className="mt-2 text-lg font-semibold text-white">
              {systemInfo ? systemInfo.selected_device : '—'}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              {systemInfo ? systemInfo.device_reason : 'Awaiting /api/system/info'}
            </p>
          </div>
        </section>

        {/* Detailed Runtime Info */}
        <section className="mt-8 rounded-xl border border-slate-800 bg-slate-900/60 p-6">
          <h2 className="flex items-center gap-2 text-base font-semibold text-white">
            <Activity className="h-4 w-4 text-sky-400" />
            Live Runtime Diagnostics
          </h2>

          {systemInfo ? (
            <dl className="mt-5 grid gap-x-8 gap-y-4 text-sm sm:grid-cols-2">
              <InfoRow label="Application Version" value={systemInfo.application_version} />
              <InfoRow label="Environment" value={systemInfo.environment} />
              <InfoRow label="Python Version" value={systemInfo.python_version} />
              <InfoRow
                label="PyTorch Version"
                value={systemInfo.pytorch_version ?? 'Not installed'}
              />
              <InfoRow
                label="CUDA Available"
                value={systemInfo.cuda_available ? 'Yes' : 'No (CPU fallback)'}
              />
              <InfoRow
                label="PyTorch CUDA Build"
                value={systemInfo.cuda_version ?? 'N/A'}
              />
              <InfoRow
                label="GPU Name"
                value={systemInfo.gpu_name ?? 'None detected'}
              />
              <InfoRow
                label="GPU VRAM"
                value={
                  systemInfo.gpu_memory_total_mb !== null
                    ? `${systemInfo.gpu_memory_total_mb} MiB`
                    : 'N/A'
                }
              />
              <InfoRow
                label="OpenCV Version"
                value={systemInfo.opencv_version ?? 'Not installed'}
              />
              <InfoRow label="OS Platform" value={systemInfo.os_platform} />
            </dl>
          ) : (
            <p className="mt-4 text-sm text-slate-400">
              {state === 'checking'
                ? 'Querying /api/system/info …'
                : 'No runtime diagnostics available while backend is unreachable.'}
            </p>
          )}
        </section>

        {/* Prototype Disclaimer Footer */}
        <footer className="mt-8 flex flex-col gap-2 border-t border-slate-800 pt-6 text-xs text-slate-400 sm:flex-row sm:items-center sm:justify-between">
          <p>
            {systemInfo?.notice ??
              'Research and hackathon prototype only. Not a certified road safety system.'}
          </p>
          <p>Last checked: {lastChecked ?? 'Never'}</p>
        </footer>
      </div>
    </div>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-0.5 border-b border-slate-800/80 pb-3">
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="font-mono text-sm text-slate-100">{value}</dd>
    </div>
  );
}
