import { X } from 'lucide-react';
import { API_BASE_URL } from '../services/apiClient';
import type { RiskEventItem } from '../types/api';
import { formatDateTime, formatNullableNumber, formatVideoTime } from '../utils/format';
import { BlindSpotBadge, CalibrationBadge, SeverityBadge, SourceBadge } from './ui/Badges';

interface EventDetailDrawerProps {
  event: RiskEventItem | null;
  onClose: () => void;
  onOpenSession?: (sessionId: string) => void;
}

export function EventDetailDrawer({
  event,
  onClose,
  onOpenSession,
}: EventDetailDrawerProps) {
  if (!event) return null;

  const firstBlindSpotTr = event.state_transitions.find((tr) =>
    tr.reason_code.toUpperCase().includes('BLIND_SPOT'),
  );
  const firstCriticalTr = event.state_transitions.find(
    (tr) => tr.to.toUpperCase() === 'CRITICAL',
  );

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-black/60" role="dialog" aria-modal="true">
      <div className="flex h-full w-full max-w-lg flex-col border-l border-[#25364D] bg-[#0B1322] shadow-2xl">
        <div className="flex items-center justify-between border-b border-[#25364D] px-5 py-4">
          <div>
            <div className="text-[10px] font-semibold uppercase tracking-wider text-[#8192AA]">
              Predicted Conflict Detail
            </div>
            <h2 className="mt-0.5 font-mono text-sm font-semibold text-[#F1F5F9]">
              {event.original_event_id}
            </h2>
          </div>
          <button
            type="button"
            aria-label="Close event detail"
            onClick={onClose}
            className="rounded-md p-1.5 text-[#A4B4CA] hover:bg-[#1C2C43] hover:text-[#F1F5F9]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <SeverityBadge state={event.peak_warning_state} />
            <SourceBadge sourceType={event.source_type} />
            <CalibrationBadge status={event.calibration_status} />
            {event.is_blind_spot && <BlindSpotBadge />}
          </div>

          {event.thumbnail_url && (
            <div className="overflow-hidden rounded-lg border border-[#25364D] bg-black">
              <img
                src={`${API_BASE_URL}${event.thumbnail_url}`}
                alt={`Frame preview at ${event.event_start_timestamp.toFixed(2)}s`}
                className="w-full object-contain"
              />
            </div>
          )}

          <div className="rounded-lg border border-[#25364D] bg-[#111D2E] p-3">
            <div className="text-[10px] font-semibold uppercase tracking-wider text-[#8192AA]">
              Warning Explanation
            </div>
            <p className="mt-1.5 leading-relaxed text-[#F1F5F9]">{event.warning_reason}</p>
            <p className="mt-2 text-[10px] text-[#8192AA]">
              Predicted conflict from prototype algorithms — NOT a confirmed collision.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <DetailCell label="Event Start Time" value={formatVideoTime(event.event_start_timestamp)} />
            <DetailCell label="Peak Severity" value={event.peak_warning_state} />
            <DetailCell
              label="First Blind-Spot Warning"
              value={firstBlindSpotTr ? formatVideoTime(firstBlindSpotTr.timestamp_s) : 'Unavailable'}
            />
            <DetailCell
              label="First Critical Warning"
              value={firstCriticalTr ? formatVideoTime(firstCriticalTr.timestamp_s) : 'Unavailable'}
            />
            <DetailCell
              label="Minimum TTC"
              value={formatNullableNumber(event.predicted_time_to_contact, 's')}
            />
            <DetailCell label="Duration" value={formatVideoTime(event.event_duration)} />
            <DetailCell label="Motorcycle ID" value={`MOTO #${event.motorcycle_track_id}`} />
            <DetailCell label="Pedestrian ID" value={`PED #${event.pedestrian_track_id}`} />
            <DetailCell label="Obstruction" value={event.obstruction_track_id ?? 'None'} />
            <DetailCell label="Visibility" value={event.visibility_state} />
            <DetailCell
              label="Min Separation"
              value={formatNullableNumber(event.predicted_minimum_separation, 'm')}
            />
            <DetailCell
              label="Closest Approach"
              value={formatNullableNumber(event.time_to_closest_approach, 's')}
            />
            <DetailCell
              label="Track Reliability"
              value={formatNullableNumber(event.track_reliability, '', 2)}
            />
          </div>

          {event.state_transitions.length > 0 && (
            <div className="rounded-lg border border-[#25364D] bg-[#111D2E] p-3">
              <div className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-[#8192AA]">
                Lifecycle State Transitions
              </div>
              <div className="space-y-1.5">
                {event.state_transitions.map((tr, i) => (
                  <div
                    key={`${tr.timestamp_s}-${i}`}
                    className="flex flex-wrap items-center justify-between gap-2 border-b border-[#25364D]/60 pb-1.5 last:border-0 last:pb-0"
                  >
                    <span className="font-mono text-[#22D3EE]">{tr.timestamp_s.toFixed(2)}s</span>
                    <span className="text-[#F1F5F9]">
                      {tr.from} → {tr.to}
                    </span>
                    <span className="text-[10px] text-[#8192AA]">{tr.reason_code}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="text-[11px] text-[#8192AA]">
            Recorded: {formatDateTime(event.created_at)}
          </div>
        </div>

        <div className="flex justify-end gap-2 border-t border-[#25364D] px-5 py-3">
          {onOpenSession && (
            <button
              type="button"
              onClick={() => {
                onOpenSession(event.session_id);
                onClose();
              }}
              className="rounded-md bg-[#22D3EE] px-3 py-1.5 text-xs font-semibold text-[#080F1C] hover:bg-cyan-300"
            >
              Open Session
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-[#25364D] bg-[#17243A] px-3 py-1.5 text-xs text-[#F1F5F9] hover:bg-[#1C2C43]"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}

function DetailCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-[#25364D] bg-[#111D2E] px-3 py-2">
      <div className="text-[10px] uppercase tracking-wide text-[#8192AA]">{label}</div>
      <div
        className={`mt-0.5 tabular-nums font-semibold ${
          value === 'Unavailable' ? 'text-[#8192AA]' : 'text-[#F1F5F9]'
        }`}
      >
        {value}
      </div>
    </div>
  );
}
