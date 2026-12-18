import {
  Activity,
  Cpu,
  ExternalLink,
  FlaskConical,
  Layers,
  ShieldAlert,
  Upload,
  Users,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { EventDetailDrawer } from '../components/EventDetailDrawer';
import {
  BlindSpotBadge,
  CalibrationBadge,
  SeverityBadge,
  SourceBadge,
  StatusBadge,
} from '../components/ui/Badges';
import { MetricCard } from '../components/ui/MetricCard';
import { EmptyState, ErrorBanner, LoadingState } from '../components/ui/States';
import { VideoPlayer } from '../components/ui/VideoPlayer';
import type { BackendStatusState } from '../hooks/useBackendStatus';
import { API_BASE_URL, api } from '../services/apiClient';
import type {
  AnalyticsEvents,
  AnalyticsOverview,
  AnalyticsTraffic,
  RiskEventItem,
  SessionItem,
} from '../types/api';
import { formatNullableNumber, formatVideoTime } from '../utils/format';

interface DashboardPageProps {
  backendStatus: BackendStatusState;
  onNavigate: (path: string) => void;
  onOpenSession: (sessionId: string) => void;
}

const SEV_COLORS: Record<string, string> = {
  CRITICAL: '#EF4444',
  WARNING: '#F59E0B',
  CAUTION: '#EAB308',
  MONITORING: '#14B8A6',
  INSUFFICIENT_DATA: '#94A3B8',
};

export function DashboardPage({
  backendStatus,
  onNavigate,
  onOpenSession,
}: DashboardPageProps) {
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [traffic, setTraffic] = useState<AnalyticsTraffic | null>(null);
  const [eventAnalytics, setEventAnalytics] = useState<AnalyticsEvents | null>(null);
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [recentEvents, setRecentEvents] = useState<RiskEventItem[]>([]);
  const [previewId, setPreviewId] = useState<string>('');
  const [showOriginal, setShowOriginal] = useState(false);
  const [selectedEvent, setSelectedEvent] = useState<RiskEventItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    void Promise.all([
      api.getAnalyticsOverview('REAL_VIDEO', ctrl.signal),
      api.getAnalyticsTraffic('REAL_VIDEO', ctrl.signal),
      api.getAnalyticsEvents('REAL_VIDEO', ctrl.signal),
      api.listSessions({}, ctrl.signal),
      api.listEvents({ source_type: 'REAL_VIDEO', page: 1, page_size: 6 }, ctrl.signal),
    ])
      .then(([ov, tr, ea, sl, ev]) => {
        if (ctrl.signal.aborted) return;
        setOverview(ov);
        setTraffic(tr);
        setEventAnalytics(ea);
        setSessions(sl.items);
        setRecentEvents(ev.items);
        const firstPlayable =
          sl.items.find((s) => s.id === 'sess_6bde6eb22a81' && s.video_url) ??
          sl.items.find((s) => s.source_type === 'REAL_VIDEO' && s.browser_compatible_h264 && s.video_url) ??
          sl.items.find((s) => s.source_type === 'REAL_VIDEO' && s.video_url) ??
          sl.items.find((s) => s.video_url);
        if (firstPlayable) setPreviewId(firstPlayable.id);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!ctrl.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Unable to fetch dashboard metrics.');
        }
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setLoading(false);
      });
    return () => ctrl.abort();
  }, []);

  if (loading) return <LoadingState message="Loading BlindGuard operational overview…" />;

  const previewSession = sessions.find((s) => s.id === previewId) ?? null;
  const previewVideoUrl = previewSession
    ? showOriginal && previewSession.video_id
      ? `${API_BASE_URL}/api/videos/${previewSession.video_id}/stream`
      : previewSession.video_url
        ? `${API_BASE_URL}${previewSession.video_url}`
        : null
    : null;

  const trafficChartData = Object.entries(traffic?.unique_tracks_by_class ?? {}).map(
    ([name, count]) => ({ name, count }),
  );
  const severityChartData = Object.entries(eventAnalytics?.severity_distribution ?? {}).map(
    ([name, count]) => ({ name, count }),
  );

  const conflictVal =
    overview?.risk_metrics_status === 'AVAILABLE'
      ? (overview.total_predicted_conflict_events ?? 0)
      : 'Unavailable';
  const blindVal =
    overview?.risk_metrics_status === 'AVAILABLE'
      ? (overview.blind_spot_conflict_events ?? 0)
      : 'Unavailable';

  return (
    <div className="space-y-5">
      {error && <ErrorBanner message={error} />}

      {/* Section A: Real Overview KPIs (strictly REAL_VIDEO) */}
      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Real Analysis Sessions"
          value={overview?.total_analysis_sessions ?? 'Unavailable'}
          sublabel={`${overview?.completed_sessions ?? 0} completed · excludes simulations`}
          icon={Layers}
          tone="cyan"
        />
        <MetricCard
          label="Unique Tracked Objects"
          value={overview?.unique_tracked_objects ?? 'Unavailable'}
          sublabel={`${(overview?.total_detections ?? 0).toLocaleString()} total detections`}
          icon={Users}
          tone="teal"
        />
        <MetricCard
          label="Predicted Conflict Events"
          value={conflictVal}
          sublabel={
            overview?.risk_metrics_status === 'INSUFFICIENT_DATA_UNCALIBRATED'
              ? 'Calibration required for physical risk'
              : 'Predicted — not confirmed crashes'
          }
          icon={ShieldAlert}
          tone={conflictVal === 'Unavailable' ? 'default' : 'amber'}
        />
        <MetricCard
          label="Blind-Spot Conflict Events"
          value={blindVal}
          sublabel={
            overview?.calibration_coverage
              ? `${overview.calibration_coverage.calibrated_sessions} calibrated / ${overview.calibration_coverage.uncalibrated_sessions} uncalibrated`
              : undefined
          }
          icon={Activity}
          tone={blindVal === 'Unavailable' ? 'default' : 'red'}
        />
      </section>

      {/* Section B + C: Dominant Preview & Recent Risk Events */}
      <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
        <section className="space-y-3 rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-[#F1F5F9]">Monitoring Workspace</h2>
              <p className="text-[11px] text-[#8192AA]">
                Latest processed road footage or completed simulation playback
              </p>
            </div>
            {sessions.some((s) => s.video_url) && (
              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Select monitoring preview session"
                  value={previewId}
                  onChange={(e) => {
                    setPreviewId(e.target.value);
                    setShowOriginal(false);
                  }}
                  className="w-full max-w-[340px] truncate rounded-md border border-[#25364D] bg-[#080F1C] py-1.5 pl-2.5 pr-7 text-xs text-[#F1F5F9] sm:w-auto"
                >
                  {sessions
                    .filter((s) => s.video_url)
                    .map((s) => (
                      <option key={s.id} value={s.id}>
                        [{s.source_type === 'SIMULATION' ? 'SIM' : 'REAL'}] {s.source_name}
                      </option>
                    ))}
                </select>
                {previewSession?.video_id && (
                  <button
                    type="button"
                    onClick={() => setShowOriginal((v) => !v)}
                    className="rounded-md border border-[#25364D] bg-[#17243A] px-2.5 py-1.5 text-xs text-[#F1F5F9] hover:border-[#22D3EE]"
                  >
                    {showOriginal ? 'Annotated' : 'Original'}
                  </button>
                )}
              </div>
            )}
          </div>

          {previewSession && previewVideoUrl ? (
            <>
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <SourceBadge sourceType={previewSession.source_type} />
                <CalibrationBadge status={previewSession.calibration_status} />
                <StatusBadge status={previewSession.processing_status} />
                <span className="font-mono text-[11px] text-[#8192AA]">
                  {previewSession.model_name} · {previewSession.inference_device}
                </span>
                <button
                  type="button"
                  onClick={() =>
                    previewSession.source_type === 'SIMULATION'
                      ? onNavigate('/simulation')
                      : onOpenSession(previewSession.id)
                  }
                  className="ml-auto inline-flex items-center gap-1 text-[11px] font-medium text-[#22D3EE] hover:underline"
                >
                  Open full view <ExternalLink className="h-3 w-3" />
                </button>
              </div>
              <VideoPlayer
                src={previewVideoUrl}
                title={previewSession.source_name}
                browserCompatibleH264={showOriginal ? true : previewSession.browser_compatible_h264}
                downloadUrl={api.exportUrls(previewSession.id).video}
                className="max-h-[410px]"
              />
            </>
          ) : (
            <EmptyState
              title="No processed footage available yet"
              description="Upload and analyse roadside traffic footage or explore BlindGuard's 10 deterministic blind-spot simulations."
              actions={
                <>
                  <button
                    type="button"
                    onClick={() => onNavigate('/analysis')}
                    className="inline-flex items-center gap-1.5 rounded-md bg-[#22D3EE] px-3 py-1.5 text-xs font-semibold text-[#080F1C] hover:bg-cyan-300"
                  >
                    <Upload className="h-3.5 w-3.5" /> Analyse a video
                  </button>
                  <button
                    type="button"
                    onClick={() => onNavigate('/simulation')}
                    className="inline-flex items-center gap-1.5 rounded-md border border-[#25364D] bg-[#17243A] px-3 py-1.5 text-xs font-medium text-[#F1F5F9] hover:border-slate-500"
                  >
                    <FlaskConical className="h-3.5 w-3.5 text-[#F59E0B]" /> Explore simulations
                  </button>
                </>
              }
            />
          )}
        </section>

        {/* Section C: Recent Real Risk Events Feed */}
        <section className="flex flex-col rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#F1F5F9]">Recent Risk Events</h2>
            <button
              type="button"
              onClick={() => onNavigate('/events')}
              className="text-[11px] font-medium text-[#22D3EE] hover:underline"
            >
              View all
            </button>
          </div>
          {recentEvents.length === 0 ? (
            <EmptyState
              title="No real-video risk events"
              description={
                overview?.risk_metrics_status === 'INSUFFICIENT_DATA_UNCALIBRATED'
                  ? 'Real footage processed so far is uncalibrated. Calibrate a fixed camera to enable physical conflict assessment.'
                  : 'Predicted conflicts from calibrated real video sessions will appear here.'
              }
            />
          ) : (
            <div className="space-y-2">
              {recentEvents.map((ev) => (
                <button
                  key={ev.id}
                  type="button"
                  onClick={() => setSelectedEvent(ev)}
                  className="w-full rounded-md border border-[#25364D] bg-[#080F1C]/60 p-2.5 text-left transition hover:border-[#22D3EE]"
                >
                  <div className="flex flex-wrap items-center justify-between gap-1.5">
                    <SeverityBadge state={ev.peak_warning_state} />
                    <span className="font-mono text-[11px] text-[#8192AA]">
                      {formatVideoTime(ev.event_start_timestamp)}
                    </span>
                  </div>
                  <div className="mt-1.5 flex items-center gap-2 text-[11px] font-medium text-[#F1F5F9]">
                    <span>
                      MOTO #{ev.motorcycle_track_id} ↔ PED #{ev.pedestrian_track_id}
                    </span>
                    {ev.is_blind_spot && <BlindSpotBadge />}
                  </div>
                  <p className="mt-1 line-clamp-2 text-[11px] text-[#A4B4CA]">
                    {ev.warning_reason}
                  </p>
                </button>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Section D + E: Analytics Preview & System Information */}
      <div className="grid gap-4 lg:grid-cols-3">
        <section className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-[#A4B4CA]">
            Unique Tracks by Category (Real Video)
          </h3>
          {trafficChartData.length === 0 ? (
            <p className="py-12 text-center text-xs text-[#8192AA]">No tracked real-video data yet.</p>
          ) : (
            <div className="h-[200px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={trafficChartData}>
                  <CartesianGrid stroke="#25364D" strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="name" tick={{ fill: '#A4B4CA', fontSize: 11 }} />
                  <YAxis tick={{ fill: '#A4B4CA', fontSize: 11 }} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0B1322',
                      border: '1px solid #25364D',
                      fontSize: 12,
                    }}
                  />
                  <Bar dataKey="count" fill="#22D3EE" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        <section className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-[#A4B4CA]">
            Warning Severity Distribution (Real Video)
          </h3>
          {severityChartData.length === 0 ? (
            <p className="py-12 text-center text-xs text-[#8192AA]">
              {overview?.risk_metrics_status === 'INSUFFICIENT_DATA_UNCALIBRATED'
                ? 'Unavailable — calibration required'
                : 'No real-video risk events yet.'}
            </p>
          ) : (
            <div className="h-[200px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={severityChartData}>
                  <CartesianGrid stroke="#25364D" strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="name" tick={{ fill: '#A4B4CA', fontSize: 10 }} />
                  <YAxis tick={{ fill: '#A4B4CA', fontSize: 11 }} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0B1322',
                      border: '1px solid #25364D',
                      fontSize: 12,
                    }}
                  />
                  <Bar dataKey="count" radius={[3, 3, 0, 0]}>
                    {severityChartData.map((entry) => (
                      <Cell key={entry.name} fill={SEV_COLORS[entry.name] ?? '#94A3B8'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        <section className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[#A4B4CA]">
              <Cpu className="h-3.5 w-3.5 text-[#22D3EE]" /> System Status
            </h3>
            <button
              type="button"
              onClick={() => onNavigate('/settings')}
              className="text-[11px] text-[#22D3EE] hover:underline"
            >
              Diagnostics
            </button>
          </div>
          <dl className="space-y-2 text-xs">
            <SysRow
              label="Backend Connectivity"
              value={backendStatus.connected ? 'Connected' : 'Disconnected'}
              tone={backendStatus.connected ? 'teal' : 'red'}
            />
            <SysRow
              label="Inference Device"
              value={backendStatus.systemInfo?.selected_device ?? 'Unavailable'}
            />
            <SysRow
              label="GPU Hardware"
              value={backendStatus.systemInfo?.gpu_name ?? 'CPU fallback'}
            />
            <SysRow
              label="Measured Avg FPS"
              value={formatNullableNumber(overview?.average_processing_fps ?? null, 'FPS', 1)}
            />
            <SysRow label="Active Jobs" value={String(backendStatus.activeJobs)} />
            <SysRow
              label="Calibrated Sessions"
              value={
                overview
                  ? `${overview.calibration_coverage.calibrated_sessions} / ${overview.completed_sessions}`
                  : 'Unavailable'
              }
            />
          </dl>
        </section>
      </div>

      <EventDetailDrawer
        event={selectedEvent}
        onClose={() => setSelectedEvent(null)}
        onOpenSession={onOpenSession}
      />
    </div>
  );
}

function SysRow({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: 'teal' | 'red';
}) {
  return (
    <div className="flex items-center justify-between gap-2 border-b border-[#25364D]/60 pb-1.5 last:border-0">
      <dt className="text-[#8192AA]">{label}</dt>
      <dd
        className={`truncate font-mono text-[11px] font-medium ${
          tone === 'teal'
            ? 'text-[#14B8A6]'
            : tone === 'red'
              ? 'text-[#EF4444]'
              : 'text-[#F1F5F9]'
        }`}
      >
        {value}
      </dd>
    </div>
  );
}
