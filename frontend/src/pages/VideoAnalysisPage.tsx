import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileVideo,
  Play,
  StopCircle,
  Upload,
} from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { CalibrationBadge, SeverityBadge, StatusBadge } from '../components/ui/Badges';
import { MetricCard } from '../components/ui/MetricCard';
import { EmptyState, ErrorBanner } from '../components/ui/States';
import { VideoPlayer } from '../components/ui/VideoPlayer';
import { useSessionSocket } from '../hooks/useSessionSocket';
import { API_BASE_URL, api } from '../services/apiClient';
import type {
  CalibrationItem,
  RiskEventItem,
  SessionItem,
  TrackedObjectItem,
  VideoItem,
} from '../types/api';
import { formatFileSize, formatNullableNumber, formatVideoTime } from '../utils/format';

interface VideoAnalysisPageProps {
  initialSessionId?: string | null;
  onSessionChange?: (sessionId: string | null) => void;
}

export function VideoAnalysisPage({
  initialSessionId = null,
  onSessionChange,
}: VideoAnalysisPageProps) {
  const [videos, setVideos] = useState<VideoItem[]>([]);
  const [calibrations, setCalibrations] = useState<CalibrationItem[]>([]);
  const [selectedVideo, setSelectedVideo] = useState<VideoItem | null>(null);
  const [uploadPct, setUploadPct] = useState<number | null>(null);
  const [dragActive, setDragActive] = useState(false);

  // Configuration state
  const [modelName, setModelName] = useState<'yolo11n.pt' | 'yolo11s.pt'>('yolo11s.pt');
  const [imgsz, setImgsz] = useState(640);
  const [confidence, setConfidence] = useState(0.25);
  const [devicePref, setDevicePref] = useState<'auto' | 'cuda' | 'cpu'>('auto');
  const [outputMode, setOutputMode] = useState<'combined' | 'detection_only' | 'both'>('combined');
  const [calibrationId, setCalibrationId] = useState<string>('');
  const [maxFrames, setMaxFrames] = useState<string>('300');

  // Active session & results
  const [activeSessionId, setActiveSessionId] = useState<string | null>(initialSessionId);
  const [session, setSession] = useState<SessionItem | null>(null);
  const [tracks, setTracks] = useState<TrackedObjectItem[]>([]);
  const [events, setEvents] = useState<RiskEventItem[]>([]);
  const [viewOriginal, setViewOriginal] = useState(false);
  const [seekTimeS, setSeekTimeS] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const ws = useSessionSocket(
    session && !['COMPLETED', 'FAILED', 'CANCELLED'].includes(session.processing_status)
      ? activeSessionId
      : activeSessionId && !session
        ? activeSessionId
        : null,
  );

  const applyCatalog = useCallback(
    (
      vList: { items: VideoItem[] },
      cList: CalibrationItem[],
      settings: {
        model_name: 'yolo11n.pt' | 'yolo11s.pt';
        imgsz: number;
        confidence_threshold: number;
        device_preference: 'auto' | 'cuda' | 'cpu';
        output_video_mode: 'combined' | 'detection_only' | 'both';
      } | null,
    ) => {
      setVideos(vList.items);
      setCalibrations(cList);
      if (vList.items.length > 0) {
        setSelectedVideo((prev) => prev ?? vList.items[0]);
      }
      if (settings) {
        setModelName(settings.model_name);
        setImgsz(settings.imgsz);
        setConfidence(settings.confidence_threshold);
        setDevicePref(settings.device_preference);
        setOutputMode(settings.output_video_mode);
      }
    },
    [],
  );

  const loadSessionBundle = useCallback((sid: string, signal?: AbortSignal) => {
    void api
      .getSession(sid, signal)
      .then((s) => {
        if (signal?.aborted) return;
        setSession(s);
        if (s.processing_status === 'COMPLETED') {
          return Promise.all([
            api.getSessionTracks(sid, signal),
            api.getSessionEvents(sid, signal),
          ]).then(([t, e]) => {
            if (signal?.aborted) return;
            setTracks(t);
            setEvents(e);
          });
        }
        return undefined;
      })
      .catch((err: unknown) => {
        if (!signal?.aborted) {
          setError(err instanceof Error ? err.message : 'Failed to load analysis session.');
        }
      });
  }, []);

  useEffect(() => {
    const ctrl = new AbortController();
    void Promise.all([
      api.listVideos(ctrl.signal),
      api.listCalibrations(ctrl.signal),
      api.getSettings(ctrl.signal).catch(() => null),
    ])
      .then(([vList, cList, settings]) => {
        if (!ctrl.signal.aborted) {
          applyCatalog(vList, cList, settings);
        }
      })
      .catch((err: unknown) => {
        if (!ctrl.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Failed to load uploaded videos.');
        }
      });
    return () => ctrl.abort();
  }, [applyCatalog]);

  useEffect(() => {
    if (!initialSessionId) return;
    const ctrl = new AbortController();
    void api
      .getSession(initialSessionId, ctrl.signal)
      .then((s) => {
        if (ctrl.signal.aborted) return;
        setActiveSessionId(initialSessionId);
        setSession(s);
        if (s.processing_status === 'COMPLETED') {
          return Promise.all([
            api.getSessionTracks(initialSessionId, ctrl.signal),
            api.getSessionEvents(initialSessionId, ctrl.signal),
          ]).then(([t, e]) => {
            if (ctrl.signal.aborted) return;
            setTracks(t);
            setEvents(e);
          });
        }
        return undefined;
      })
      .catch((err: unknown) => {
        if (!ctrl.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Failed to load analysis session.');
        }
      });
    return () => ctrl.abort();
  }, [initialSessionId]);

  // Reload full results once WS/poll reports terminal status
  const terminalStatus = ws.progress?.processing_status;
  useEffect(() => {
    if (!activeSessionId || !terminalStatus) return;
    if (!['COMPLETED', 'FAILED', 'CANCELLED'].includes(terminalStatus)) return;
    const ctrl = new AbortController();
    void api
      .getSession(activeSessionId, ctrl.signal)
      .then((s) => {
        if (ctrl.signal.aborted) return;
        setSession(s);
        if (s.processing_status === 'COMPLETED') {
          return Promise.all([
            api.getSessionTracks(activeSessionId, ctrl.signal),
            api.getSessionEvents(activeSessionId, ctrl.signal),
          ]).then(([t, e]) => {
            if (ctrl.signal.aborted) return;
            setTracks(t);
            setEvents(e);
          });
        }
        return undefined;
      })
      .catch((err: unknown) => {
        if (!ctrl.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Failed to load analysis session.');
        }
      });
    return () => ctrl.abort();
  }, [activeSessionId, terminalStatus]);

  const handleUploadFile = async (file: File) => {
    setError(null);
    setUploadPct(0);
    try {
      const uploaded = await api.uploadVideoWithProgress(file, (pct) => setUploadPct(pct));
      setVideos((prev) => [uploaded, ...prev]);
      setSelectedVideo(uploaded);
      setUploadPct(null);
    } catch (err) {
      setUploadPct(null);
      setError(err instanceof Error ? err.message : 'Video upload failed.');
    }
  };

  const handleStartAnalysis = async () => {
    if (!selectedVideo) return;
    setError(null);
    setStarting(true);
    try {
      const parsedMax = maxFrames.trim() ? Number(maxFrames) : null;
      const started = await api.startSession({
        video_id: selectedVideo.id,
        model_name: modelName,
        calibration_id: calibrationId || null,
        imgsz,
        confidence_threshold: confidence,
        device_preference: devicePref,
        output_video_mode: outputMode,
        prediction_horizon_s: 3.0,
        max_frames: parsedMax && parsedMax > 0 ? parsedMax : null,
      });
      setSession(started);
      setTracks([]);
      setEvents([]);
      setViewOriginal(false);
      setActiveSessionId(started.id);
      onSessionChange?.(started.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start analysis session.');
    } finally {
      setStarting(false);
    }
  };

  const handleCancel = async () => {
    if (!activeSessionId) return;
    try {
      await api.cancelSession(activeSessionId);
      await loadSessionBundle(activeSessionId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to cancel session.');
    }
  };

  const compatibleCals = selectedVideo
    ? calibrations.filter(
        (c) =>
          c.source_width === selectedVideo.resolution_width &&
          c.source_height === selectedVideo.resolution_height,
      )
    : [];

  const liveStatus = ws.progress?.processing_status ?? session?.processing_status;
  const isRunning =
    liveStatus === 'QUEUED' || liveStatus === 'INITIALIZING' || liveStatus === 'PROCESSING';
  const progressPct = ws.progress?.progress_percentage ?? session?.progress_percentage ?? 0;
  const processedFrames = ws.progress?.processed_frames ?? session?.processed_frames ?? 0;
  const totalFrames = ws.progress?.total_frames ?? session?.total_frames ?? null;
  const liveFps = ws.progress?.processing_fps ?? session?.average_processing_fps ?? null;

  const originalVideoUrl = session?.video_id
    ? `${API_BASE_URL}/api/videos/${session.video_id}/stream`
    : selectedVideo
      ? `${API_BASE_URL}${selectedVideo.stream_url}`
      : null;
  const annotatedVideoUrl = session?.video_url ? `${API_BASE_URL}${session.video_url}` : null;
  const activeExportUrls = session ? api.exportUrls(session.id) : null;

  return (
    <div className="space-y-5">
      {error && <ErrorBanner message={error} onRetry={() => setError(null)} />}

      {/* Stage 1 & 2 Grid: Upload + Configuration */}
      <div className="grid gap-4 xl:grid-cols-2">
        {/* Stage 1: Upload */}
        <section className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#F1F5F9]">1. Video Source</h2>
            <span className="text-[11px] text-[#8192AA]">MP4, AVI, MOV</span>
          </div>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              const f = e.dataTransfer.files[0];
              if (f) void handleUploadFile(f);
            }}
            className={`flex flex-col items-center justify-center rounded-lg border border-dashed px-4 py-6 text-center transition ${
              dragActive
                ? 'border-[#22D3EE] bg-cyan-500/10'
                : 'border-[#25364D] bg-[#080F1C]/60'
            }`}
          >
            <Upload className="h-5 w-5 text-[#22D3EE]" />
            <p className="mt-2 text-xs font-medium text-[#F1F5F9]">
              Drag and drop traffic video here
            </p>
            <p className="mt-0.5 text-[11px] text-[#8192AA]">
              Validated by OpenCV decoding; stored locally with server-generated ID.
            </p>
            <input
              ref={fileInputRef}
              type="file"
              accept=".mp4,.avi,.mov,video/*"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void handleUploadFile(f);
              }}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="mt-3 rounded-md border border-[#25364D] bg-[#17243A] px-3 py-1.5 text-xs font-medium text-[#F1F5F9] hover:border-[#22D3EE]"
            >
              Browse Video
            </button>
            {uploadPct !== null && (
              <div className="mt-3 w-full max-w-xs">
                <div className="h-1.5 w-full rounded bg-slate-800">
                  <div
                    className="h-1.5 rounded bg-[#22D3EE]"
                    style={{ width: `${uploadPct}%` }}
                  />
                </div>
                <div className="mt-1 text-[10px] text-[#A4B4CA]">Uploading… {uploadPct}%</div>
              </div>
            )}
          </div>

          {videos.length > 0 && (
            <div className="mt-3 space-y-1.5">
              <label className="text-[11px] font-medium text-[#A4B4CA]">
                Existing Uploaded Videos ({videos.length})
              </label>
              <select
                value={selectedVideo?.id ?? ''}
                onChange={(e) => {
                  const found = videos.find((v) => v.id === e.target.value) ?? null;
                  setSelectedVideo(found);
                  setCalibrationId('');
                }}
                className="w-full rounded-md border border-[#25364D] bg-[#080F1C] px-3 py-2 text-xs text-[#F1F5F9]"
              >
                {videos.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.original_filename} — {v.resolution_width}×{v.resolution_height} ·{' '}
                    {formatFileSize(v.file_size)}
                  </option>
                ))}
              </select>
              {selectedVideo && (
                <div className="grid grid-cols-3 gap-2 pt-1 text-[11px] text-[#A4B4CA]">
                  <div className="rounded bg-[#080F1C]/70 px-2 py-1.5">
                    <span className="text-[#8192AA]">Resolution</span>
                    <div className="font-mono text-[#F1F5F9]">
                      {selectedVideo.resolution_width}×{selectedVideo.resolution_height}
                    </div>
                  </div>
                  <div className="rounded bg-[#080F1C]/70 px-2 py-1.5">
                    <span className="text-[#8192AA]">Source FPS</span>
                    <div className="font-mono text-[#F1F5F9]">
                      {selectedVideo.source_fps.toFixed(1)} fps
                    </div>
                  </div>
                  <div className="rounded bg-[#080F1C]/70 px-2 py-1.5">
                    <span className="text-[#8192AA]">Duration</span>
                    <div className="font-mono text-[#F1F5F9]">
                      {formatVideoTime(selectedVideo.duration_seconds)}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </section>

        {/* Stage 2: Configuration */}
        <section className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
          <h2 className="mb-3 text-sm font-semibold text-[#F1F5F9]">2. Analysis Configuration</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Detection Model">
              <select
                value={modelName}
                onChange={(e) => setModelName(e.target.value as 'yolo11n.pt' | 'yolo11s.pt')}
                className="w-full rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
              >
                <option value="yolo11s.pt">YOLO11s (Higher accuracy)</option>
                <option value="yolo11n.pt">YOLO11n (Lower VRAM)</option>
              </select>
            </Field>

            <Field label="Inference Resolution">
              <select
                value={imgsz}
                onChange={(e) => setImgsz(Number(e.target.value))}
                className="w-full rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
              >
                <option value={480}>480 px</option>
                <option value={640}>640 px (Recommended)</option>
                <option value={960}>960 px</option>
              </select>
            </Field>

            <Field label={`Confidence Threshold (${confidence.toFixed(2)})`}>
              <input
                type="range"
                min={0.1}
                max={0.9}
                step={0.05}
                value={confidence}
                onChange={(e) => setConfidence(Number(e.target.value))}
                className="w-full accent-[#22D3EE]"
              />
            </Field>

            <Field label="Device Preference">
              <select
                value={devicePref}
                onChange={(e) => setDevicePref(e.target.value as 'auto' | 'cuda' | 'cpu')}
                className="w-full rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
              >
                <option value="auto">Auto (CUDA with CPU fallback)</option>
                <option value="cuda">CUDA GPU</option>
                <option value="cpu">CPU Only</option>
              </select>
            </Field>

            <Field label="Output Video Mode">
              <select
                value={outputMode}
                onChange={(e) =>
                  setOutputMode(e.target.value as 'combined' | 'detection_only' | 'both')
                }
                className="w-full rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
              >
                <option value="combined">Combined risk video</option>
                <option value="detection_only">Detection video only</option>
                <option value="both">Both videos</option>
              </select>
            </Field>

            <Field label="Max Frames (blank = full video)">
              <input
                type="number"
                min={1}
                value={maxFrames}
                onChange={(e) => setMaxFrames(e.target.value)}
                placeholder="Full video"
                className="w-full rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
              />
            </Field>
          </div>

          <div className="mt-3">
            <Field label="Compatible Camera Calibration">
              <select
                value={calibrationId}
                onChange={(e) => setCalibrationId(e.target.value)}
                className="w-full rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
              >
                <option value="">None (Uncalibrated analysis — detection & tracking only)</option>
                {compatibleCals.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.source_width}×{c.source_height}, RMSE {c.reprojection_error.toFixed(3)}m)
                  </option>
                ))}
              </select>
            </Field>
            {!calibrationId && (
              <p className="mt-2 flex items-start gap-1.5 rounded border border-slate-700/80 bg-[#080F1C]/60 px-2.5 py-2 text-[11px] text-[#A4B4CA]">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#F59E0B]" />
                Without valid camera calibration, object detection and tracking run normally, while
                physical speeds, distances, and collision warnings remain unavailable.
              </p>
            )}
          </div>

          <div className="mt-4 flex justify-end">
            <button
              type="button"
              disabled={!selectedVideo || isRunning || starting}
              onClick={() => void handleStartAnalysis()}
              className="inline-flex items-center gap-2 rounded-md bg-[#22D3EE] px-4 py-2 text-xs font-semibold text-[#080F1C] hover:bg-cyan-300 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {starting ? 'Starting…' : isRunning ? 'Job Running…' : 'Start Analysis Session'}
            </button>
          </div>
        </section>
      </div>

      {/* Stage 3: Live Processing Status */}
      {isRunning && (
        <section className="rounded-lg border border-cyan-500/40 bg-[#111D2E] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <StatusBadge status={liveStatus ?? 'PROCESSING'} />
              <span className="font-mono text-xs text-[#A4B4CA]">{activeSessionId}</span>
              <span className="rounded bg-[#17243A] px-2 py-0.5 text-[10px] uppercase text-[#8192AA]">
                {ws.transport === 'websocket' ? 'Live WebSocket' : 'Polling fallback'}
              </span>
            </div>
            <button
              type="button"
              onClick={() => void handleCancel()}
              className="inline-flex items-center gap-1.5 rounded-md border border-red-500/50 bg-red-500/10 px-3 py-1.5 text-xs font-medium text-[#EF4444] hover:bg-red-500/20"
            >
              <StopCircle className="h-3.5 w-3.5" />
              Cancel Processing
            </button>
          </div>

          <div className="mt-3 h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
            <div
              className="h-2.5 rounded-full bg-[#22D3EE] transition-all"
              style={{ width: `${Math.max(2, Math.min(100, progressPct))}%` }}
            />
          </div>
          <div className="mt-2 flex flex-wrap gap-x-6 gap-y-1 font-mono text-xs text-[#A4B4CA]">
            <span>Progress: {progressPct.toFixed(1)}%</span>
            <span>
              Frames: {processedFrames} / {totalFrames ?? '—'}
            </span>
            <span>FPS: {liveFps !== null ? liveFps.toFixed(1) : '—'}</span>
            <span>
              ETA: {ws.progress?.eta_seconds != null ? `${ws.progress.eta_seconds.toFixed(1)}s` : 'Calculating…'}
            </span>
            <span>Device: {session?.inference_device ?? '—'}</span>
          </div>
        </section>
      )}

      {/* Stage 4: Results */}
      {session && session.processing_status === 'COMPLETED' ? (
        <section className="space-y-4 rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-[#14B8A6]" />
              <h2 className="text-sm font-semibold text-[#F1F5F9]">4. Analysis Results</h2>
              <CalibrationBadge status={session.calibration_status} />
              <span className="font-mono text-[11px] text-[#8192AA]">
                {session.model_name} · {session.inference_device}
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              {originalVideoUrl && annotatedVideoUrl && (
                <button
                  type="button"
                  onClick={() => setViewOriginal((v) => !v)}
                  className="rounded-md border border-[#25364D] bg-[#17243A] px-2.5 py-1.5 text-xs text-[#F1F5F9] hover:border-[#22D3EE]"
                >
                  {viewOriginal ? 'Show Annotated' : 'Show Original'}
                </button>
              )}
              {activeExportUrls && (
                <>
                  <a
                    href={activeExportUrls.video}
                    className="inline-flex items-center gap-1 rounded-md border border-[#25364D] bg-[#17243A] px-2.5 py-1.5 text-xs text-[#F1F5F9] hover:border-slate-500"
                  >
                    <Download className="h-3 w-3" /> Video
                  </a>
                  <a
                    href={activeExportUrls.json}
                    className="inline-flex items-center gap-1 rounded-md border border-[#25364D] bg-[#17243A] px-2.5 py-1.5 text-xs text-[#F1F5F9] hover:border-slate-500"
                  >
                    <Download className="h-3 w-3" /> JSON
                  </a>
                  <a
                    href={activeExportUrls.csv}
                    className="inline-flex items-center gap-1 rounded-md border border-[#25364D] bg-[#17243A] px-2.5 py-1.5 text-xs text-[#F1F5F9] hover:border-slate-500"
                  >
                    <Download className="h-3 w-3" /> CSV
                  </a>
                  <a
                    href={activeExportUrls.report}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-md border border-[#25364D] bg-[#17243A] px-2.5 py-1.5 text-xs text-[#F1F5F9] hover:border-slate-500"
                  >
                    Report
                  </a>
                </>
              )}
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard label="Processed Frames" value={session.processed_frames} icon={FileVideo} tone="cyan" />
            <MetricCard label="Unique Tracks" value={session.unique_tracks} sublabel={`${session.total_detections.toLocaleString()} total detections`} icon={CheckCircle2} tone="teal" />
            <MetricCard label="Avg Processing FPS" value={formatNullableNumber(session.average_processing_fps, 'FPS', 1)} sublabel={`Peak VRAM: ${formatNullableNumber(session.peak_gpu_memory_mib, 'MiB', 1)}`} icon={Play} />
            <MetricCard
              label="Predicted Conflicts"
              value={session.calibration_status === 'CALIBRATED' ? session.total_risk_events : 'Unavailable'}
              sublabel={session.calibration_status === 'CALIBRATED' ? `${session.blind_spot_events} blind-spot` : 'Uncalibrated footage'}
              icon={AlertTriangle}
              tone={session.calibration_status === 'CALIBRATED' ? 'amber' : 'default'}
            />
          </div>

          {(viewOriginal ? originalVideoUrl : annotatedVideoUrl) && (
            <VideoPlayer
              src={(viewOriginal ? originalVideoUrl : annotatedVideoUrl) ?? ''}
              title={session.source_name}
              seekTimeS={seekTimeS}
              browserCompatibleH264={viewOriginal ? true : session.browser_compatible_h264}
              downloadUrl={activeExportUrls?.video}
            />
          )}

          {events.length > 0 && (
            <div>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-[#A4B4CA]">
                Seek to Risk Events ({events.length})
              </h3>
              <div className="flex flex-wrap gap-2">
                {events.map((ev) => (
                  <button
                    key={ev.id}
                    type="button"
                    onClick={() => {
                      setViewOriginal(false);
                      setSeekTimeS(ev.event_start_timestamp);
                    }}
                    className="inline-flex items-center gap-2 rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs hover:border-[#22D3EE]"
                  >
                    <SeverityBadge state={ev.peak_warning_state} />
                    <span className="font-mono text-[#F1F5F9]">
                      {ev.event_start_timestamp.toFixed(2)}s
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="overflow-x-auto rounded-lg border border-[#25364D]">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#0B1322] text-[10px] uppercase tracking-wider text-[#8192AA]">
                <tr>
                  <th className="px-3 py-2">Track ID</th>
                  <th className="px-3 py-2">Category</th>
                  <th className="px-3 py-2">Association</th>
                  <th className="px-3 py-2">Observations</th>
                  <th className="px-3 py-2">Window</th>
                  <th className="px-3 py-2">Avg Confidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#25364D]/60">
                {tracks.slice(0, 20).map((t) => (
                  <tr key={t.id} className="hover:bg-[#1C2C43]/50">
                    <td className="px-3 py-2 font-mono text-[#22D3EE]">#{t.tracking_id}</td>
                    <td className="px-3 py-2 capitalize text-[#F1F5F9]">{t.object_class}</td>
                    <td className="px-3 py-2 text-[#A4B4CA]">{t.association_status ?? '—'}</td>
                    <td className="px-3 py-2 tabular-nums text-[#F1F5F9]">{t.observation_count}</td>
                    <td className="px-3 py-2 font-mono text-[#A4B4CA]">
                      {t.first_seen_timestamp.toFixed(1)}s – {t.last_seen_timestamp.toFixed(1)}s
                    </td>
                    <td className="px-3 py-2 tabular-nums text-[#A4B4CA]">
                      {formatNullableNumber(t.average_confidence, '', 2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {tracks.length > 20 && (
              <div className="border-t border-[#25364D] px-3 py-2 text-[11px] text-[#8192AA]">
                Showing first 20 of {tracks.length} unique tracks. Export JSON for complete track list.
              </div>
            )}
          </div>
        </section>
      ) : (
        !isRunning && (
          <EmptyState
            title="Select a video and start an analysis session"
            description="Upload MP4/AVI/MOV traffic footage or select an existing uploaded video above, choose YOLO11n or YOLO11s, and click Start Analysis Session."
          />
        )
      )}
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block space-y-1">
      <span className="text-[11px] font-medium text-[#A4B4CA]">{label}</span>
      {children}
    </label>
  );
}
