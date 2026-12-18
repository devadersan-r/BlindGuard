import type { TimelineMarker } from '../types/simulation';

interface EventTimelineProps {
  currentTimeS: number;
  durationS: number;
  markers: TimelineMarker[];
  onSeek: (timeS: number) => void;
}

const MARKER_COLORS: Record<string, string> = {
  INITIAL_DETECTION: 'bg-cyan-400',
  OBSTRUCTION_CONFIRMED: 'bg-amber-400',
  BLIND_SPOT_DETECTED: 'bg-amber-500',
  VISIBILITY_RESTORED: 'bg-teal-400',
  WARNING_ACTIVATED: 'bg-orange-500',
  CRITICAL_ACTIVATED: 'bg-red-500',
  CONFLICT_CLEARED: 'bg-emerald-400',
  TRACK_LOST: 'bg-slate-400',
};

export function EventTimeline({
  currentTimeS,
  durationS,
  markers,
  onSeek,
}: EventTimelineProps) {
  const safeDuration = durationS > 0 ? durationS : 1;
  const pct = Math.max(0, Math.min(100, (currentTimeS / safeDuration) * 100));

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-xs text-[#A4B4CA]">
        <span className="font-mono text-[#F1F5F9]">t = {currentTimeS.toFixed(2)}s</span>
        <span className="font-mono">{durationS.toFixed(2)}s total</span>
      </div>

      <div className="relative pt-1 pb-5">
        <div className="relative h-2 w-full rounded-full bg-slate-800">
          <div
            className="h-2 rounded-full bg-[#22D3EE]"
            style={{ width: `${pct}%` }}
          />
          <input
            type="range"
            aria-label="Simulation timeline scrubber"
            min={0}
            max={safeDuration}
            step={0.02}
            value={Math.min(safeDuration, currentTimeS)}
            onChange={(e) => onSeek(Number(e.target.value))}
            className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
          />
        </div>

        {/* Real clickable event markers */}
        <div className="relative mt-1.5 h-4">
          {markers.map((m, idx) => {
            const left = Math.max(0, Math.min(100, (m.timestamp_s / safeDuration) * 100));
            const color = MARKER_COLORS[m.type] ?? 'bg-slate-400';
            return (
              <button
                key={`${m.type}-${idx}`}
                type="button"
                title={`${m.label} (${m.timestamp_s.toFixed(1)}s)`}
                onClick={() => onSeek(m.timestamp_s)}
                style={{ left: `${left}%` }}
                className="group absolute -top-2 -translate-x-1/2 cursor-pointer p-1 focus:outline-none"
              >
                <span className={`block h-2.5 w-2.5 rounded-full ring-2 ring-[#080F1C] transition group-hover:scale-125 ${color}`} />
              </button>
            );
          })}
        </div>
      </div>

      {markers.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {markers.map((m, idx) => {
            const active = Math.abs(currentTimeS - m.timestamp_s) < 0.12;
            const dot = MARKER_COLORS[m.type] ?? 'bg-slate-400';
            return (
              <button
                key={`pill-${m.type}-${idx}`}
                type="button"
                onClick={() => onSeek(m.timestamp_s)}
                className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-[11px] transition ${
                  active
                    ? 'border-[#22D3EE] bg-[#17243A] text-[#F1F5F9]'
                    : 'border-slate-700/80 bg-[#101B2D] text-[#A4B4CA] hover:border-slate-500 hover:text-[#F1F5F9]'
                }`}
              >
                <span className={`h-2 w-2 rounded-full ${dot}`} />
                <span>{m.label}</span>
                <span className="font-mono text-[10px] opacity-80">{m.timestamp_s.toFixed(1)}s</span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
