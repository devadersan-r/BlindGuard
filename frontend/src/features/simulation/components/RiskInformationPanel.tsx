import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  EyeOff,
  HelpCircle,
  ShieldAlert,
} from 'lucide-react';
import type { SimFrame, WarningState } from '../types/simulation';

interface RiskInformationPanelProps {
  scenarioTitle: string;
  frame: SimFrame | null;
  predictionHorizonS: number;
  eventCount: number;
}

const STATE_UI: Record<
  WarningState,
  { label: string; classes: string; icon: typeof Activity }
> = {
  MONITORING: {
    label: 'Monitoring',
    classes: 'border-teal-500/40 bg-teal-500/10 text-[#14B8A6]',
    icon: Activity,
  },
  CAUTION: {
    label: 'Caution',
    classes: 'border-amber-500/50 bg-amber-500/10 text-[#F59E0B]',
    icon: AlertTriangle,
  },
  WARNING: {
    label: 'Warning',
    classes: 'border-orange-500/60 bg-orange-500/15 text-orange-400',
    icon: ShieldAlert,
  },
  CRITICAL: {
    label: 'Critical Conflict',
    classes: 'border-red-500/70 bg-red-500/15 text-[#EF4444]',
    icon: AlertOctagon,
  },
  INSUFFICIENT_DATA: {
    label: 'Insufficient Data',
    classes: 'border-slate-600 bg-slate-800/80 text-slate-300',
    icon: HelpCircle,
  },
};

function formatVisibility(state: string | null | undefined): string {
  if (!state) return 'Unavailable';
  switch (state) {
    case 'VISIBLE':
      return 'Estimated visible';
    case 'POTENTIALLY_RIDER_OCCLUDED':
      return 'Potentially occluded';
    case 'CAMERA_TRACK_LOST':
      return 'Tracking lost';
    default:
      return 'Unknown';
  }
}

function formatMetric(value: number | null | undefined, unit: string, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'Unavailable';
  return `${value.toFixed(digits)} ${unit}`;
}

export function RiskInformationPanel({
  scenarioTitle,
  frame,
  predictionHorizonS,
  eventCount,
}: RiskInformationPanelProps) {
  const state: WarningState = frame?.active_warning_state ?? 'INSUFFICIENT_DATA';
  const ui = STATE_UI[state];
  const Icon = ui.icon;
  const topW = frame?.top_warning ?? null;
  const moto = frame?.objects.find((o) => o.class_name === 'motorcycle' && o.track_id === topW?.motorcycle_track_id)
    ?? frame?.objects.find((o) => o.class_name === 'motorcycle');
  const ped = frame?.objects.find((o) => o.class_name === 'person' && o.track_id === topW?.pedestrian_track_id)
    ?? frame?.objects.find((o) => o.class_name === 'person');
  const bus = frame?.obstructions[0] ?? null;

  return (
    <aside className="flex flex-col gap-3 rounded-lg border border-slate-700/80 bg-[#101B2D] p-4">
      {/* Warning Banner */}
      <div className={`rounded-lg border p-3 ${ui.classes}`}>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Icon className="h-5 w-5 shrink-0" />
            <span className="text-base font-bold tracking-wide">{ui.label}</span>
          </div>
          {topW?.is_blind_spot_warning && (
            <span className="inline-flex items-center gap-1 rounded border border-amber-400/60 bg-amber-500/20 px-2 py-0.5 text-[10px] font-semibold text-amber-300">
              <EyeOff className="h-3 w-3" />
              Blind Spot
            </span>
          )}
        </div>
        <p className="mt-1 text-[11px] opacity-85">
          {topW?.is_blind_spot_warning
            ? 'Rider-specific blind-spot conflict warning'
            : state === 'WARNING' || state === 'CRITICAL'
              ? 'General predicted conflict warning'
              : state === 'MONITORING'
                ? 'No qualifying conflict currently predicted'
                : 'Assessment limited by available data'}
        </p>
      </div>

      {/* Prominent Human-Readable Explanation */}
      <div className="rounded-md border border-slate-700/80 bg-[#17243A] p-3">
        <div className="text-[10px] font-semibold uppercase tracking-wider text-[#A4B4CA]">
          Reason &amp; Evidence
        </div>
        <p className="mt-1 text-xs leading-relaxed text-[#F1F5F9]">
          {frame?.top_explanation ?? 'Run or select a simulation scenario to inspect frame analysis.'}
        </p>
      </div>

      {/* Key Metrics Grid */}
      <div className="grid grid-cols-2 gap-2 text-xs">
        <MetricCell label="Simulation Time" value={frame ? `${frame.timestamp_s.toFixed(2)} s` : 'Unavailable'} />
        <MetricCell label="Prediction Horizon" value={`${predictionHorizonS.toFixed(1)} s`} />
        <MetricCell label="Motorcycle ID" value={moto ? `MOTO ${String(moto.track_id).padStart(2, '0')}` : 'Unavailable'} />
        <MetricCell label="Pedestrian ID" value={ped ? `PED ${String(ped.track_id).padStart(2, '0')}` : 'Unavailable'} />
        <MetricCell label="Obstruction ID" value={bus?.track_id != null ? `BUS ${String(bus.track_id).padStart(2, '0')}` : 'None confirmed'} />
        <MetricCell label="Rider Visibility" value={formatVisibility(topW?.visibility_state ?? frame?.visibilities[0]?.visibility_state)} />
        <MetricCell label="Motorcycle Speed" value={formatMetric(moto?.speed_m_s ?? null, 'm/s', 1)} />
        <MetricCell label="Pedestrian Speed" value={formatMetric(ped?.speed_m_s ?? null, 'm/s', 1)} />
        <MetricCell label="Min Separation" value={formatMetric(topW?.min_predicted_separation_m ?? null, 'm')} />
        <MetricCell label="Closest Approach" value={formatMetric(topW?.time_to_closest_approach_s ?? null, 's')} />
        <MetricCell label="Predicted TTC" value={formatMetric(topW?.predicted_time_to_contact_s ?? null, 's')} highlight={topW?.predicted_time_to_contact_s != null} />
        <MetricCell label="Recorded Events" value={String(eventCount)} />
      </div>

      <div className="mt-auto border-t border-slate-800 pt-2.5 text-[11px] text-[#A4B4CA]">
        <div className="font-medium text-[#F1F5F9]">{scenarioTitle}</div>
        <div className="mt-1 text-[10px] leading-snug text-slate-400">
          Controlled simulation using BlindGuard&apos;s prediction engine. Real-world effectiveness remains unverified.
        </div>
      </div>
    </aside>
  );
}

function MetricCell({
  label,
  value,
  highlight = false,
}: {
  label: string;
  value: string;
  highlight?: boolean;
}) {
  return (
    <div className="rounded-md border border-slate-800 bg-[#080F1C]/60 px-2.5 py-2">
      <div className="text-[10px] uppercase tracking-wide text-slate-400">{label}</div>
      <div
        className={`mt-0.5 font-mono text-xs font-semibold ${
          value === 'Unavailable'
            ? 'text-slate-500'
            : highlight
              ? 'text-orange-400'
              : 'text-[#F1F5F9]'
        }`}
      >
        {value}
      </div>
    </div>
  );
}
