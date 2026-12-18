import { useEffect, useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, FlaskConical, Info } from 'lucide-react';
import { EmptyState, ErrorBanner, LoadingState } from '../components/ui/States';
import { api } from '../services/apiClient';
import type {
  AnalyticsEvents,
  AnalyticsOverview,
  AnalyticsPerformance,
  AnalyticsTimeline,
  AnalyticsTraffic,
  SourceFilter,
} from '../types/api';
import { formatNullableNumber } from '../utils/format';

const SEVERITY_COLORS: Record<string, string> = {
  CRITICAL: '#EF4444',
  WARNING: '#F59E0B',
  CAUTION: '#EAB308',
  MONITORING: '#14B8A6',
  INSUFFICIENT_DATA: '#94A3B8',
};

const TOOLTIP_STYLE = {
  backgroundColor: '#0B1322',
  border: '1px solid #25364D',
  borderRadius: 6,
  fontSize: 12,
  color: '#F1F5F9',
};

export function AnalyticsPage() {
  const [sourceType, setSourceType] = useState<SourceFilter>('REAL_VIDEO');
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [eventsData, setEventsData] = useState<AnalyticsEvents | null>(null);
  const [trafficData, setTrafficData] = useState<AnalyticsTraffic | null>(null);
  const [perfData, setPerfData] = useState<AnalyticsPerformance | null>(null);
  const [timelineData, setTimelineData] = useState<AnalyticsTimeline | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    Promise.all([
      api.getAnalyticsOverview(sourceType, ctrl.signal),
      api.getAnalyticsEvents(sourceType, ctrl.signal),
      api.getAnalyticsTraffic(sourceType, ctrl.signal),
      api.getAnalyticsPerformance(sourceType, ctrl.signal),
      api.getAnalyticsTimeline(sourceType, 1.0, ctrl.signal),
    ])
      .then(([ov, ev, tr, pf, tl]) => {
        if (ctrl.signal.aborted) return;
        setOverview(ov);
        setEventsData(ev);
        setTrafficData(tr);
        setPerfData(pf);
        setTimelineData(tl);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!ctrl.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Unable to load analytics.');
        }
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setLoading(false);
      });
    return () => ctrl.abort();
  }, [sourceType]);

  const handleSourceChange = (next: SourceFilter) => {
    setLoading(true);
    setSourceType(next);
  };

  const timelineRows = useMemo(
    () =>
      (timelineData?.timeline ?? []).map((b) => ({
        bucket: `${b.window_start_s.toFixed(0)}–${b.window_end_s.toFixed(0)}s`,
        total: b.event_count,
        blindSpot: b.blind_spot_count,
        general: Math.max(0, b.event_count - b.blind_spot_count),
      })),
    [timelineData],
  );

  const severityRows = useMemo(
    () =>
      Object.entries(eventsData?.severity_distribution ?? {}).map(([name, value]) => ({
        name,
        value,
      })),
    [eventsData],
  );

  const conflictTypeRows = useMemo(() => {
    if (!eventsData) return [];
    const general = Math.max(0, eventsData.total_events - eventsData.blind_spot_events);
    if (eventsData.total_events === 0) return [];
    return [
      { category: 'Blind-Spot Conflicts', count: eventsData.blind_spot_events, fill: '#F59E0B' },
      { category: 'General Conflicts', count: general, fill: '#22D3EE' },
    ];
  }, [eventsData]);

  const trafficRows = useMemo(() => {
    if (!trafficData) return [];
    const classes = new Set([
      ...Object.keys(trafficData.unique_tracks_by_class),
      ...Object.keys(trafficData.detections_by_class),
    ]);
    return Array.from(classes)
      .sort()
      .map((cls) => ({
        category: cls,
        uniqueTracks: trafficData.unique_tracks_by_class[cls] ?? 0,
        detections: trafficData.detections_by_class[cls] ?? 0,
      }));
  }, [trafficData]);

  const perfRows = useMemo(
    () =>
      (perfData?.sessions ?? [])
        .filter((s) => s.average_processing_fps !== null)
        .map((s) => ({
          session: s.session_id.replace(/^sess_/, '').slice(0, 8),
          fps: Number((s.average_processing_fps ?? 0).toFixed(2)),
          model: s.model_name,
          device: s.device,
          vramMiB: s.peak_gpu_memory_mib,
        })),
    [perfData],
  );

  const calibrationRows = useMemo(() => {
    if (!overview) return [];
    const { calibrated_sessions, uncalibrated_sessions } = overview.calibration_coverage;
    if (calibrated_sessions + uncalibrated_sessions === 0) return [];
    return [
      { status: 'Calibrated', sessions: calibrated_sessions, fill: '#14B8A6' },
      { status: 'Uncalibrated', sessions: uncalibrated_sessions, fill: '#94A3B8' },
    ];
  }, [overview]);

  const modelRows = useMemo(
    () =>
      Object.entries(perfData?.model_distribution ?? {}).map(([model, sessions]) => ({
        model,
        sessions,
      })),
    [perfData],
  );

  const isSimIncluded = sourceType === 'SIMULATION' || sourceType === 'ALL';

  return (
    <div className="space-y-5">
      {/* Header & explicit source selector */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#25364D] bg-[#111D2E] p-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-[#A4B4CA]">Data source:</span>
          {(
            [
              { id: 'REAL_VIDEO', label: 'Real Videos (Default)' },
              { id: 'SIMULATION', label: 'Simulations Only' },
              { id: 'ALL', label: 'All Sources (Combined)' },
            ] as Array<{ id: SourceFilter; label: string }>
          ).map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => handleSourceChange(opt.id)}
              className={`rounded-md border px-3 py-1.5 text-xs font-medium transition ${
                sourceType === opt.id
                  ? opt.id === 'SIMULATION'
                    ? 'border-amber-500/60 bg-amber-500/15 text-amber-300'
                    : 'border-[#22D3EE]/60 bg-cyan-500/15 text-[#22D3EE]'
                  : 'border-[#25364D] bg-[#080F1C] text-[#A4B4CA] hover:text-[#F1F5F9]'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <span className="text-[11px] text-[#8192AA]">
          Active filter: <code className="text-[#F1F5F9]">{sourceType}</code>
        </span>
      </div>

      {/* Simulation separation banner */}
      {isSimIncluded && (
        <div className="flex items-start gap-2.5 rounded-lg border border-amber-500/50 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
          <FlaskConical className="mt-0.5 h-4 w-4 shrink-0 text-[#F59E0B]" />
          <div>
            <span className="font-semibold">
              {sourceType === 'SIMULATION'
                ? 'SIMULATED DATA ONLY — NOT REAL-WORLD VALIDATION.'
                : 'MIXED SOURCES — Includes synthetic simulation runs.'}
            </span>{' '}
            Controlled simulation events verify geometric and conflict algorithms only; they do
            not represent real road-safety incidents or detection accuracy.
          </div>
        </div>
      )}

      {/* Uncalibrated data integrity notice */}
      {overview?.risk_metrics_status === 'INSUFFICIENT_DATA_UNCALIBRATED' && (
        <div className="flex items-start gap-2.5 rounded-lg border border-[#25364D] bg-[#17243A] px-4 py-3 text-xs text-[#A4B4CA]">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#22D3EE]" />
          <span>
            No calibrated sessions exist for <strong className="text-[#F1F5F9]">{sourceType}</strong>.
            Predicted conflict metrics are marked <strong className="text-[#F1F5F9]">Unavailable</strong>{' '}
            rather than zero because uncalibrated footage cannot support ground-plane collision estimates.
          </span>
        </div>
      )}

      {error && <ErrorBanner message={error} onRetry={() => handleSourceChange(sourceType)} />}

      {loading ? (
        <LoadingState message="Loading analytics from database…" />
      ) : !overview || overview.total_analysis_sessions === 0 ? (
        <EmptyState
          title={`No ${sourceType === 'SIMULATION' ? 'simulation' : 'real-video'} analysis sessions yet`}
          description={
            sourceType === 'REAL_VIDEO'
              ? 'Upload and analyse a real traffic video under Video Analysis to populate real-video metrics, or switch to Simulations Only to inspect verified scenario runs.'
              : 'Run one or more controlled scenarios in Simulation Lab to populate simulation analytics.'
          }
        />
      ) : (
        <>
          {/* Summary strip */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <SummaryTile label="Sessions" value={overview.total_analysis_sessions} />
            <SummaryTile label="Processed Frames" value={overview.total_processed_frames} />
            <SummaryTile label="Unique Tracked Objects" value={overview.unique_tracked_objects} />
            <SummaryTile
              label="Total Frame Detections"
              value={overview.total_detections}
              note="Per-frame boxes (not unique users)"
            />
            <SummaryTile
              label="Predicted Conflicts"
              value={
                overview.total_predicted_conflict_events === null
                  ? 'Unavailable'
                  : overview.total_predicted_conflict_events
              }
              note={
                overview.risk_metrics_status === 'INSUFFICIENT_DATA_UNCALIBRATED'
                  ? 'Requires calibration'
                  : `Blind-spot: ${overview.blind_spot_conflict_events ?? 'Unavailable'}`
              }
            />
          </div>

          {/* Row 1: Conflicts by Time & Severity Distribution */}
          <div className="grid gap-4 lg:grid-cols-2">
            <ChartCard
              title="Predicted Conflicts by Video Time"
              subtitle={`Window bucket: ${timelineData?.bucket_seconds ?? 1}s`}
            >
              {timelineRows.length === 0 ? (
                <ChartEmpty message="No predicted conflict events recorded for this source." />
              ) : (
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={timelineRows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#25364D" />
                    <XAxis dataKey="bucket" stroke="#8192AA" fontSize={11} />
                    <YAxis allowDecimals={false} stroke="#8192AA" fontSize={11} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar
                      dataKey="blindSpot"
                      stackId="a"
                      name="Blind-Spot Conflicts"
                      fill="#F59E0B"
                      radius={[0, 0, 0, 0]}
                    />
                    <Bar
                      dataKey="general"
                      stackId="a"
                      name="General Conflicts"
                      fill="#22D3EE"
                      radius={[3, 3, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <ChartCard
              title="Warning Severity Distribution"
              subtitle="Grouped by peak warning state"
            >
              {severityRows.length === 0 ? (
                <ChartEmpty message="No warning state events recorded for this source." />
              ) : (
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={severityRows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#25364D" />
                    <XAxis dataKey="name" stroke="#8192AA" fontSize={11} />
                    <YAxis allowDecimals={false} stroke="#8192AA" fontSize={11} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="value" name="Events" radius={[3, 3, 0, 0]}>
                      {severityRows.map((entry) => (
                        <Cell
                          key={entry.name}
                          fill={SEVERITY_COLORS[entry.name] ?? '#22D3EE'}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          </div>

          {/* Row 2: Road-user unique tracks vs detections & Blind-spot split */}
          <div className="grid gap-4 lg:grid-cols-2">
            <ChartCard
              title="Unique Tracked Objects by Class"
              subtitle="Distinct tracker IDs (frame detections listed separately below)"
            >
              {trafficRows.length === 0 ? (
                <ChartEmpty message="No tracked object data recorded for this source." />
              ) : (
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={trafficRows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#25364D" />
                    <XAxis dataKey="category" stroke="#8192AA" fontSize={11} />
                    <YAxis allowDecimals={false} stroke="#8192AA" fontSize={11} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar
                      dataKey="uniqueTracks"
                      name="Unique Tracks"
                      fill="#14B8A6"
                      radius={[3, 3, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <ChartCard
              title="Blind-Spot vs General Predicted Conflicts"
              subtitle="Rider-occluded line of sight vs unoccluded conflicts"
            >
              {conflictTypeRows.length === 0 ? (
                <ChartEmpty
                  message={
                    overview.risk_metrics_status === 'INSUFFICIENT_DATA_UNCALIBRATED'
                      ? 'Unavailable without valid ground-plane camera calibration.'
                      : 'No predicted conflicts recorded for this source.'
                  }
                />
              ) : (
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={conflictTypeRows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#25364D" />
                    <XAxis dataKey="category" stroke="#8192AA" fontSize={11} />
                    <YAxis allowDecimals={false} stroke="#8192AA" fontSize={11} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="count" name="Events" radius={[3, 3, 0, 0]}>
                      {conflictTypeRows.map((entry) => (
                        <Cell key={entry.category} fill={entry.fill} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          </div>

          {/* Row 3: Processing FPS, Calibration Coverage, Model Distribution */}
          <div className="grid gap-4 lg:grid-cols-3">
            <ChartCard
              title="Processing Throughput (FPS)"
              subtitle="Measured end-to-end FPS per session"
            >
              {perfRows.length === 0 ? (
                <ChartEmpty message="No measured FPS records for this source." />
              ) : (
                <ResponsiveContainer width="100%" height={210}>
                  <BarChart data={perfRows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#25364D" />
                    <XAxis dataKey="session" stroke="#8192AA" fontSize={10} />
                    <YAxis stroke="#8192AA" fontSize={11} unit=" fps" />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="fps" name="Avg FPS" fill="#22D3EE" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <ChartCard
              title="Calibration Coverage"
              subtitle="Sessions with vs without homography calibration"
            >
              {calibrationRows.length === 0 ? (
                <ChartEmpty message="No sessions available." />
              ) : (
                <ResponsiveContainer width="100%" height={210}>
                  <BarChart data={calibrationRows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#25364D" />
                    <XAxis dataKey="status" stroke="#8192AA" fontSize={11} />
                    <YAxis allowDecimals={false} stroke="#8192AA" fontSize={11} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="sessions" name="Sessions" radius={[3, 3, 0, 0]}>
                      {calibrationRows.map((entry) => (
                        <Cell key={entry.status} fill={entry.fill} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>

            <ChartCard
              title="Model Usage Distribution"
              subtitle="Sessions grouped by YOLO model or simulator"
            >
              {modelRows.length === 0 ? (
                <ChartEmpty message="No model records available." />
              ) : (
                <ResponsiveContainer width="100%" height={210}>
                  <BarChart data={modelRows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#25364D" />
                    <XAxis dataKey="model" stroke="#8192AA" fontSize={10} />
                    <YAxis allowDecimals={false} stroke="#8192AA" fontSize={11} />
                    <Tooltip contentStyle={TOOLTIP_STYLE} />
                    <Bar dataKey="sessions" name="Sessions" fill="#EAB308" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </ChartCard>
          </div>

          {/* Explicit breakdown table: Unique tracks vs Frame detections */}
          {trafficRows.length > 0 && (
            <div className="overflow-x-auto rounded-lg border border-[#25364D] bg-[#111D2E]">
              <div className="border-b border-[#25364D] px-4 py-3">
                <h3 className="text-sm font-semibold text-[#F1F5F9]">
                  Object Counts: Unique Tracks vs Frame Detections
                </h3>
                <p className="text-[11px] text-[#8192AA]">
                  Frame detections count a visible object on every frame; unique tracks count distinct tracker IDs.
                </p>
              </div>
              <table className="w-full text-left text-xs">
                <thead className="bg-[#0B1322] text-[10px] uppercase tracking-wider text-[#8192AA]">
                  <tr>
                    <th className="px-4 py-2">Category</th>
                    <th className="px-4 py-2">Unique Tracks</th>
                    <th className="px-4 py-2">Total Frame Detections</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#25364D]/60">
                  {trafficRows.map((row) => (
                    <tr key={row.category}>
                      <td className="px-4 py-2 font-medium capitalize text-[#F1F5F9]">
                        {row.category.replace(/_/g, ' ')}
                      </td>
                      <td className="px-4 py-2 tabular-nums text-[#14B8A6]">{row.uniqueTracks}</td>
                      <td className="px-4 py-2 tabular-nums text-[#A4B4CA]">{row.detections}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Prototype disclaimer footer */}
          <div className="flex items-start gap-2 rounded-lg border border-[#25364D] bg-[#0B1322] px-4 py-3 text-[11px] text-[#8192AA]">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#F59E0B]" />
            <span>
              {overview.disclaimer} Average measured FPS across completed sessions:{' '}
              <span className="font-mono text-[#F1F5F9]">
                {formatNullableNumber(overview.average_processing_fps, 'fps')}
              </span>
              . Tracking uncertainty events:{' '}
              <span className="font-mono text-[#F1F5F9]">
                {eventsData?.tracking_uncertainty_events ?? 0}
              </span>
              .
            </span>
          </div>
        </>
      )}
    </div>
  );
}

function SummaryTile({
  label,
  value,
  note,
}: {
  label: string;
  value: string | number;
  note?: string;
}) {
  const unavailable = value === 'Unavailable';
  return (
    <div className="rounded-lg border border-[#25364D] bg-[#111D2E] p-3.5">
      <div className="text-[11px] text-[#A4B4CA]">{label}</div>
      <div
        className={`mt-1 tabular-nums font-bold ${
          unavailable ? 'text-base text-[#8192AA]' : 'text-xl text-[#F1F5F9]'
        }`}
      >
        {value}
      </div>
      {note && <div className="mt-0.5 text-[10px] text-[#8192AA]">{note}</div>}
    </div>
  );
}

function ChartCard({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
      <h3 className="text-sm font-semibold text-[#F1F5F9]">{title}</h3>
      <p className="mb-3 text-[11px] text-[#8192AA]">{subtitle}</p>
      {children}
    </div>
  );
}

function ChartEmpty({ message }: { message: string }) {
  return (
    <div className="flex h-[200px] items-center justify-center rounded border border-dashed border-[#25364D] px-4 text-center text-xs text-[#8192AA]">
      {message}
    </div>
  );
}
