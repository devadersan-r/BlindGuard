import { useEffect, useState } from 'react';
import { EventDetailDrawer } from '../components/EventDetailDrawer';
import {
  BlindSpotBadge,
  SeverityBadge,
  SourceBadge,
} from '../components/ui/Badges';
import { EmptyState, ErrorBanner, LoadingState } from '../components/ui/States';
import { api } from '../services/apiClient';
import type { RiskEventItem, SourceFilter } from '../types/api';
import { formatNullableNumber, formatVideoTime } from '../utils/format';

export function RiskEventsPage({
  onOpenSession,
}: {
  onOpenSession: (sessionId: string) => void;
}) {
  const [events, setEvents] = useState<RiskEventItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [sourceType, setSourceType] = useState<SourceFilter>('REAL_VIDEO');
  const [severity, setSeverity] = useState('');
  const [blindSpot, setBlindSpot] = useState('');
  const [calStatus, setCalStatus] = useState('');
  const [selected, setSelected] = useState<RiskEventItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const pageSize = 20;

  useEffect(() => {
    const ctrl = new AbortController();
    void api
      .listEvents(
        {
          source_type: sourceType,
          severity: severity || undefined,
          blind_spot: blindSpot === '' ? undefined : blindSpot === 'true',
          calibration_status: calStatus || undefined,
          page,
          page_size: pageSize,
          sort_by: 'created_at',
          sort_order: 'desc',
        },
        ctrl.signal,
      )
      .then((res) => {
        if (!ctrl.signal.aborted) {
          setEvents(res.items);
          setTotal(res.total);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!ctrl.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Unable to load risk events.');
        }
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setLoading(false);
      });
    return () => ctrl.abort();
  }, [sourceType, severity, blindSpot, calStatus, page]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[#25364D] bg-[#111D2E] p-3">
        <select
          aria-label="Source filter"
          value={sourceType}
          onChange={(e) => {
            setSourceType(e.target.value as SourceFilter);
            setPage(1);
          }}
          className="rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
        >
          <option value="REAL_VIDEO">Real video only</option>
          <option value="SIMULATION">Simulations only</option>
          <option value="ALL">All sources (labelled)</option>
        </select>

        <select
          aria-label="Severity filter"
          value={severity}
          onChange={(e) => {
            setSeverity(e.target.value);
            setPage(1);
          }}
          className="rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
        >
          <option value="">All severities</option>
          <option value="CRITICAL">Critical</option>
          <option value="WARNING">Warning</option>
          <option value="CAUTION">Caution</option>
          <option value="INSUFFICIENT_DATA">Insufficient Data</option>
        </select>

        <select
          aria-label="Blind-spot filter"
          value={blindSpot}
          onChange={(e) => {
            setBlindSpot(e.target.value);
            setPage(1);
          }}
          className="rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
        >
          <option value="">Blind-spot: All</option>
          <option value="true">Blind-spot only</option>
          <option value="false">General conflicts only</option>
        </select>

        <select
          aria-label="Calibration status filter"
          value={calStatus}
          onChange={(e) => {
            setCalStatus(e.target.value);
            setPage(1);
          }}
          className="rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
        >
          <option value="">All calibration</option>
          <option value="CALIBRATED">Calibrated</option>
          <option value="UNCALIBRATED">Uncalibrated</option>
        </select>
      </div>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <LoadingState message="Loading risk events…" />
      ) : events.length === 0 ? (
        <EmptyState
          title="No predicted conflict events match these filters"
          description="Real uncalibrated traffic videos do not generate physical conflict events. Switch source to Simulations to inspect controlled scenario events."
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-[#25364D] bg-[#111D2E]">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#0B1322] text-[10px] uppercase tracking-wider text-[#8192AA]">
              <tr>
                <th className="px-3 py-2.5">Event ID</th>
                <th className="px-3 py-2.5">Source</th>
                <th className="px-3 py-2.5">Start Time</th>
                <th className="px-3 py-2.5">Peak Severity</th>
                <th className="px-3 py-2.5">1st Blind-Spot</th>
                <th className="px-3 py-2.5">1st Critical</th>
                <th className="px-3 py-2.5">Pair</th>
                <th className="px-3 py-2.5">Obstruction</th>
                <th className="px-3 py-2.5">Min Sep</th>
                <th className="px-3 py-2.5">Min TTC</th>
                <th className="px-3 py-2.5">Duration</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#25364D]/60">
              {events.map((ev) => {
                const firstBs = ev.state_transitions.find((tr) =>
                  tr.reason_code.toUpperCase().includes('BLIND_SPOT'),
                );
                const firstCrit = ev.state_transitions.find(
                  (tr) => tr.to.toUpperCase() === 'CRITICAL',
                );
                return (
                <tr
                  key={ev.id}
                  onClick={() => setSelected(ev)}
                  className="cursor-pointer hover:bg-[#1C2C43]/60"
                >
                  <td className="px-3 py-2.5 font-mono text-[11px] text-[#22D3EE]">
                    {ev.original_event_id}
                  </td>
                  <td className="px-3 py-2.5">
                    <SourceBadge sourceType={ev.source_type} />
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[#F1F5F9]">
                    {formatVideoTime(ev.event_start_timestamp)}
                  </td>
                  <td className="px-3 py-2.5">
                    <div className="flex flex-wrap items-center gap-1">
                      <SeverityBadge state={ev.peak_warning_state} />
                      {ev.is_blind_spot && <BlindSpotBadge />}
                    </div>
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[#F59E0B]">
                    {firstBs ? formatVideoTime(firstBs.timestamp_s) : 'Unavailable'}
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[#EF4444]">
                    {firstCrit ? formatVideoTime(firstCrit.timestamp_s) : 'Unavailable'}
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[#F1F5F9]">
                    #{ev.motorcycle_track_id} ↔ #{ev.pedestrian_track_id}
                  </td>
                  <td className="px-3 py-2.5 text-[#A4B4CA]">
                    {ev.obstruction_track_id ?? 'None'}
                  </td>
                  <td className="px-3 py-2.5 tabular-nums text-[#F1F5F9]">
                    {formatNullableNumber(ev.predicted_minimum_separation, 'm')}
                  </td>
                  <td className="px-3 py-2.5 tabular-nums text-[#F1F5F9]">
                    {formatNullableNumber(ev.predicted_time_to_contact, 's')}
                  </td>
                  <td className="px-3 py-2.5 tabular-nums text-[#A4B4CA]">
                    {formatVideoTime(ev.event_duration)}
                  </td>
                </tr>
                );
              })}
            </tbody>
          </table>

          <div className="flex items-center justify-between border-t border-[#25364D] px-3 py-2 text-xs text-[#A4B4CA]">
            <span>{total} total predicted conflict events (not confirmed crashes)</span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded border border-[#25364D] px-2.5 py-1 disabled:opacity-40"
              >
                Prev
              </button>
              <span className="font-mono">
                {page} / {totalPages}
              </span>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="rounded border border-[#25364D] px-2.5 py-1 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      <EventDetailDrawer
        event={selected}
        onClose={() => setSelected(null)}
        onOpenSession={onOpenSession}
      />
    </div>
  );
}
