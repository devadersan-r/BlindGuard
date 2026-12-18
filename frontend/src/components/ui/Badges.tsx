import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Clock,
  EyeOff,
  FlaskConical,
  HelpCircle,
  Loader2,
  ShieldAlert,
  Video,
  XCircle,
} from 'lucide-react';

export function SeverityBadge({ state }: { state: string }) {
  const s = state.toUpperCase();
  const map: Record<string, { label: string; cls: string; icon: typeof Activity }> = {
    MONITORING: {
      label: 'Monitoring',
      cls: 'border-teal-500/40 bg-teal-500/10 text-[#14B8A6]',
      icon: Activity,
    },
    CAUTION: {
      label: 'Caution',
      cls: 'border-yellow-500/40 bg-yellow-500/10 text-[#EAB308]',
      icon: AlertTriangle,
    },
    WARNING: {
      label: 'Warning',
      cls: 'border-amber-500/50 bg-amber-500/15 text-[#F59E0B]',
      icon: ShieldAlert,
    },
    CRITICAL: {
      label: 'Critical',
      cls: 'border-red-500/60 bg-red-500/15 text-[#EF4444]',
      icon: AlertOctagon,
    },
    INSUFFICIENT_DATA: {
      label: 'Insufficient Data',
      cls: 'border-slate-600 bg-slate-800/80 text-[#94A3B8]',
      icon: HelpCircle,
    },
  };
  const ui = map[s] ?? map.INSUFFICIENT_DATA;
  const Icon = ui.icon;
  return (
    <span className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium ${ui.cls}`}>
      <Icon className="h-3 w-3 shrink-0" />
      {ui.label}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const s = status.toUpperCase();
  const map: Record<string, { label: string; cls: string; icon: typeof CheckCircle2; spin?: boolean }> = {
    COMPLETED: { label: 'Completed', cls: 'border-teal-500/40 bg-teal-500/10 text-[#14B8A6]', icon: CheckCircle2 },
    PASS: { label: 'Pass', cls: 'border-teal-500/40 bg-teal-500/10 text-[#14B8A6]', icon: CheckCircle2 },
    PROCESSING: { label: 'Processing', cls: 'border-cyan-500/40 bg-cyan-500/10 text-[#22D3EE]', icon: Loader2, spin: true },
    INITIALIZING: { label: 'Initializing', cls: 'border-cyan-500/40 bg-cyan-500/10 text-[#22D3EE]', icon: Loader2, spin: true },
    QUEUED: { label: 'Queued', cls: 'border-yellow-500/40 bg-yellow-500/10 text-[#EAB308]', icon: Clock },
    FAILED: { label: 'Failed', cls: 'border-red-500/50 bg-red-500/15 text-[#EF4444]', icon: XCircle },
    FAIL: { label: 'Fail', cls: 'border-red-500/50 bg-red-500/15 text-[#EF4444]', icon: XCircle },
    CANCELLED: { label: 'Cancelled', cls: 'border-slate-600 bg-slate-800/80 text-[#94A3B8]', icon: XCircle },
  };
  const ui = map[s] ?? { label: status, cls: 'border-slate-600 bg-slate-800/80 text-[#94A3B8]', icon: HelpCircle };
  const Icon = ui.icon;
  return (
    <span className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium ${ui.cls}`}>
      <Icon className={`h-3 w-3 shrink-0 ${ui.spin ? 'animate-spin' : ''}`} />
      {ui.label}
    </span>
  );
}

export function SourceBadge({ sourceType }: { sourceType: string }) {
  const isSim = sourceType.toUpperCase() === 'SIMULATION';
  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
        isSim
          ? 'border-amber-500/50 bg-amber-500/10 text-[#F59E0B]'
          : 'border-cyan-500/40 bg-cyan-500/10 text-[#22D3EE]'
      }`}
    >
      {isSim ? <FlaskConical className="h-3 w-3" /> : <Video className="h-3 w-3" />}
      {isSim ? 'Simulated' : sourceType === 'WEBCAM' ? 'Webcam' : 'Real Video'}
    </span>
  );
}

export function CalibrationBadge({ status }: { status: string }) {
  const cal = status.toUpperCase() === 'CALIBRATED';
  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
        cal
          ? 'border-teal-500/40 bg-teal-500/10 text-[#14B8A6]'
          : 'border-slate-600 bg-slate-800/80 text-[#94A3B8]'
      }`}
    >
      {cal ? 'Calibrated' : 'Uncalibrated'}
    </span>
  );
}

export function BlindSpotBadge() {
  return (
    <span className="inline-flex items-center gap-1 rounded border border-amber-500/50 bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-300">
      <EyeOff className="h-3 w-3" />
      Blind Spot
    </span>
  );
}
