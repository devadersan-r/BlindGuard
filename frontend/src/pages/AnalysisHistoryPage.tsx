import { Download, Search } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { CalibrationBadge, SourceBadge, StatusBadge } from '../components/ui/Badges';
import { EmptyState, ErrorBanner, LoadingState } from '../components/ui/States';
import { api } from '../services/apiClient';
import type { SessionItem } from '../types/api';
import { formatDateTime } from '../utils/format';

interface AnalysisHistoryPageProps {
  onOpenSession: (sessionId: string) => void;
  onNavigateSimulation: () => void;
}

const PAGE_SIZE = 12;

export function AnalysisHistoryPage({
  onOpenSession,
  onNavigateSimulation,
}: AnalysisHistoryPageProps) {
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [query, setQuery] = useState('');
  const [sourceFilter, setSourceFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [calFilter, setCalFilter] = useState('');
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    void api
      .listSessions({}, ctrl.signal)
      .then((res) => {
        if (!ctrl.signal.aborted) setSessions(res.items);
      })
      .catch((err: unknown) => {
        if (!ctrl.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Failed to load analysis history.');
        }
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setLoading(false);
      });
    return () => ctrl.abort();
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return sessions.filter((s) => {
      if (sourceFilter && s.source_type !== sourceFilter) return false;
      if (statusFilter && s.processing_status !== statusFilter) return false;
      if (calFilter && s.calibration_status !== calFilter) return false;
      if (q && !`${s.id} ${s.source_name} ${s.model_name}`.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [sessions, query, sourceFilter, statusFilter, calFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageItems = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  if (loading) return <LoadingState message="Loading session history…" />;

  return (
    <div className="space-y-4">
      {error && <ErrorBanner message={error} />}

      <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[#25364D] bg-[#111D2E] p-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#8192AA]" />
          <input
            type="search"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setPage(1);
            }}
            placeholder="Search session ID, filename, or model…"
            className="w-full rounded-md border border-[#25364D] bg-[#080F1C] py-1.5 pl-8 pr-3 text-xs text-[#F1F5F9]"
          />
        </div>

        <select
          value={sourceFilter}
          onChange={(e) => {
            setSourceFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
        >
          <option value="">All sources</option>
          <option value="REAL_VIDEO">Real video</option>
          <option value="SIMULATION">Simulation</option>
        </select>

        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
        >
          <option value="">All statuses</option>
          <option value="COMPLETED">Completed</option>
          <option value="PROCESSING">Processing</option>
          <option value="FAILED">Failed</option>
          <option value="CANCELLED">Cancelled</option>
        </select>

        <select
          value={calFilter}
          onChange={(e) => {
            setCalFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
        >
          <option value="">All calibration</option>
          <option value="CALIBRATED">Calibrated</option>
          <option value="UNCALIBRATED">Uncalibrated</option>
        </select>
      </div>

      {pageItems.length === 0 ? (
        <EmptyState
          title="No matching analysis sessions"
          description="Try clearing filters or start a new video analysis or simulation run."
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-[#25364D] bg-[#111D2E]">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#0B1322] text-[10px] uppercase tracking-wider text-[#8192AA]">
              <tr>
                <th className="px-3 py-2.5">Session</th>
                <th className="px-3 py-2.5">Source</th>
                <th className="px-3 py-2.5">Status</th>
                <th className="px-3 py-2.5">Calibration</th>
                <th className="px-3 py-2.5">Model</th>
                <th className="px-3 py-2.5">Tracks</th>
                <th className="px-3 py-2.5">Conflicts</th>
                <th className="px-3 py-2.5">Created</th>
                <th className="px-3 py-2.5">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#25364D]/60">
              {pageItems.map((s) => {
                const exp = api.exportUrls(s.id);
                return (
                  <tr key={s.id} className="hover:bg-[#1C2C43]/50">
                    <td className="px-3 py-2.5">
                      <button
                        type="button"
                        onClick={() =>
                          s.source_type === 'SIMULATION'
                            ? onNavigateSimulation()
                            : onOpenSession(s.id)
                        }
                        className="text-left"
                      >
                        <div className="font-mono text-[11px] font-medium text-[#22D3EE] hover:underline">
                          {s.id}
                        </div>
                        <div className="max-w-[220px] truncate text-[11px] text-[#A4B4CA]">
                          {s.source_name}
                        </div>
                      </button>
                    </td>
                    <td className="px-3 py-2.5">
                      <SourceBadge sourceType={s.source_type} />
                    </td>
                    <td className="px-3 py-2.5">
                      <StatusBadge status={s.processing_status} />
                    </td>
                    <td className="px-3 py-2.5">
                      <CalibrationBadge status={s.calibration_status} />
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[11px] text-[#A4B4CA]">
                      {s.model_name}
                    </td>
                    <td className="px-3 py-2.5 tabular-nums text-[#F1F5F9]">{s.unique_tracks}</td>
                    <td className="px-3 py-2.5 tabular-nums text-[#F1F5F9]">
                      {s.calibration_status === 'CALIBRATED' ? s.total_risk_events : 'Unavailable'}
                    </td>
                    <td className="px-3 py-2.5 text-[11px] text-[#A4B4CA]">
                      {formatDateTime(s.created_at)}
                    </td>
                    <td className="px-3 py-2.5">
                      <div className="flex items-center gap-1.5">
                        <a
                          href={exp.json}
                          title="Export JSON"
                          className="rounded border border-[#25364D] p-1 text-[#A4B4CA] hover:border-[#22D3EE] hover:text-[#F1F5F9]"
                        >
                          <Download className="h-3 w-3" />
                        </a>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>

          <div className="flex items-center justify-between border-t border-[#25364D] px-3 py-2 text-xs text-[#A4B4CA]">
            <span>
              Showing {pageItems.length} of {filtered.length} sessions
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={safePage <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded border border-[#25364D] px-2.5 py-1 disabled:opacity-40"
              >
                Prev
              </button>
              <span className="font-mono">
                {safePage} / {totalPages}
              </span>
              <button
                type="button"
                disabled={safePage >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="rounded border border-[#25364D] px-2.5 py-1 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
