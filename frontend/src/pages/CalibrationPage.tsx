import { useEffect, useRef, useState, type MouseEvent } from 'react';
import {
  CheckCircle2,
  Crosshair,
  Info,
  RotateCcw,
  Trash2,
  Undo2,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { CalibrationBadge } from '../components/ui/Badges';
import { ConfirmDialog } from '../components/ui/ConfirmDialog';
import { EmptyState, ErrorBanner, LoadingState } from '../components/ui/States';
import { API_BASE_URL, api } from '../services/apiClient';
import type {
  CalibrationItem,
  CalibrationValidationResponse,
  VideoItem,
} from '../types/api';
import { displayClickToImageCoords, formatNullableNumber } from '../utils/format';

interface GroundPointRow {
  id: number;
  u: number;
  v: number;
  xM: string;
  yM: string;
}

export function CalibrationPage() {
  const [videos, setVideos] = useState<VideoItem[]>([]);
  const [calibrations, setCalibrations] = useState<CalibrationItem[]>([]);
  const [selectedVideoId, setSelectedVideoId] = useState<string>('');
  const [points, setPoints] = useState<GroundPointRow[]>([]);
  const [nextId, setNextId] = useState(1);
  const [name, setName] = useState('');
  const [cameraId, setCameraId] = useState('');
  const [notes, setNotes] = useState('');
  const [zoom, setZoom] = useState(1);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [validationResult, setValidationResult] = useState<CalibrationValidationResponse | null>(
    null,
  );
  const [savedCal, setSavedCal] = useState<CalibrationItem | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<CalibrationItem | null>(null);

  const imgRef = useRef<HTMLImageElement | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    Promise.all([api.listVideos(ctrl.signal), api.listCalibrations(ctrl.signal)])
      .then(([vRes, cRes]) => {
        if (ctrl.signal.aborted) return;
        setVideos(vRes.items);
        setCalibrations(cRes);
        if (vRes.items.length > 0) {
          setSelectedVideoId((prev) => prev || vRes.items[0].id);
        }
        setError(null);
      })
      .catch((err: unknown) => {
        if (!ctrl.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Unable to load calibration data.');
        }
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setLoading(false);
      });
    return () => ctrl.abort();
  }, []);

  const selectedVideo = videos.find((v) => v.id === selectedVideoId) ?? null;

  const handleImageClick = (ev: MouseEvent<HTMLImageElement>) => {
    const img = imgRef.current;
    if (!img || !selectedVideo) return;
    const rect = img.getBoundingClientRect();
    const natW = img.naturalWidth || selectedVideo.resolution_width;
    const natH = img.naturalHeight || selectedVideo.resolution_height;
    const coords = displayClickToImageCoords(ev.clientX, ev.clientY, rect, natW, natH);
    if (!coords) return;
    setPoints((prev) => [
      ...prev,
      { id: nextId, u: coords[0], v: coords[1], xM: '', yM: '' },
    ]);
    setNextId((n) => n + 1);
  };

  const updatePointGround = (id: number, field: 'xM' | 'yM', value: string) => {
    setPoints((prev) => prev.map((p) => (p.id === id ? { ...p, [field]: value } : p)));
  };

  const handleSave = async () => {
    if (!selectedVideo) {
      setError('Select a video reference frame first.');
      return;
    }
    if (!name.trim() || !cameraId.trim()) {
      setError('Provide both a calibration name and camera identifier.');
      return;
    }
    if (points.length < 4) {
      setError('Select at least 4 non-collinear ground reference points.');
      return;
    }
    const groundPoints: Array<[number, number]> = [];
    for (const p of points) {
      const x = Number(p.xM);
      const y = Number(p.yM);
      if (p.xM.trim() === '' || p.yM.trim() === '' || Number.isNaN(x) || Number.isNaN(y)) {
        setError(`Enter known ground coordinates in metres for point #${p.id}.`);
        return;
      }
      groundPoints.push([x, y]);
    }

    setSubmitting(true);
    setError(null);
    setValidationResult(null);
    try {
      const created = await api.createCalibration({
        name: name.trim(),
        camera_identifier: cameraId.trim(),
        source_width: selectedVideo.resolution_width,
        source_height: selectedVideo.resolution_height,
        image_points: points.map((p) => [p.u, p.v]),
        ground_points: groundPoints,
        notes: notes.trim(),
      });
      setSavedCal(created);
      setCalibrations((prev) => [created, ...prev]);
      const validated = await api.validateCalibration(created.id, selectedVideo.id);
      setValidationResult(validated);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Calibration creation failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleValidateExisting = async (cal: CalibrationItem) => {
    setError(null);
    try {
      const res = await api.validateCalibration(cal.id, selectedVideo?.id);
      setValidationResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Validation check failed.');
    }
  };

  const handleDeleteConfirmed = async () => {
    if (!deleteTarget) return;
    try {
      await api.deleteCalibration(deleteTarget.id);
      setCalibrations((prev) => prev.filter((c) => c.id !== deleteTarget.id));
      if (savedCal?.id === deleteTarget.id) setSavedCal(null);
      setDeleteTarget(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to delete calibration.');
      setDeleteTarget(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-start gap-2.5 rounded-lg border border-[#25364D] bg-[#17243A] px-4 py-3 text-xs text-[#A4B4CA]">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#22D3EE]" />
        <span>
          Ground-plane homography calibration requires <strong className="text-[#F1F5F9]">known physical distances in metres</strong>{' '}
          and a <strong className="text-[#F1F5F9]">fixed camera viewpoint</strong>. Never invent metre values or apply a calibration saved for a different camera resolution.
        </span>
      </div>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <LoadingState message="Loading uploaded videos and saved calibrations…" />
      ) : (
        <div className="grid gap-5 xl:grid-cols-3">
          {/* Reference Frame Picker (2 cols) */}
          <div className="space-y-4 xl:col-span-2">
            <div className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <label htmlFor="cal-video" className="text-xs font-medium text-[#A4B4CA]">
                    Reference Video:
                  </label>
                  <select
                    id="cal-video"
                    value={selectedVideoId}
                    onChange={(e) => {
                      setSelectedVideoId(e.target.value);
                      setPoints([]);
                      setValidationResult(null);
                      setSavedCal(null);
                    }}
                    className="rounded-md border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
                  >
                    {videos.length === 0 && <option value="">No uploaded videos</option>}
                    {videos.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.original_filename} ({v.resolution_width}×{v.resolution_height})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    aria-label="Zoom out"
                    onClick={() => setZoom((z) => Math.max(1, Number((z - 0.25).toFixed(2))))}
                    className="rounded border border-[#25364D] bg-[#17243A] p-1.5 text-[#A4B4CA] hover:text-[#F1F5F9]"
                  >
                    <ZoomOut className="h-3.5 w-3.5" />
                  </button>
                  <span className="w-12 text-center font-mono text-[11px] text-[#A4B4CA]">
                    {Math.round(zoom * 100)}%
                  </span>
                  <button
                    type="button"
                    aria-label="Zoom in"
                    onClick={() => setZoom((z) => Math.min(2.5, Number((z + 0.25).toFixed(2))))}
                    className="rounded border border-[#25364D] bg-[#17243A] p-1.5 text-[#A4B4CA] hover:text-[#F1F5F9]"
                  >
                    <ZoomIn className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    disabled={points.length === 0}
                    onClick={() => setPoints((prev) => prev.slice(0, -1))}
                    className="inline-flex items-center gap-1 rounded border border-[#25364D] bg-[#17243A] px-2.5 py-1.5 text-[11px] text-[#F1F5F9] disabled:opacity-40"
                  >
                    <Undo2 className="h-3.5 w-3.5" />
                    Undo
                  </button>
                  <button
                    type="button"
                    disabled={points.length === 0}
                    onClick={() => setPoints([])}
                    className="inline-flex items-center gap-1 rounded border border-[#25364D] bg-[#17243A] px-2.5 py-1.5 text-[11px] text-[#F1F5F9] disabled:opacity-40"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Reset
                  </button>
                </div>
              </div>

              {!selectedVideo ? (
                <div className="mt-4">
                  <EmptyState
                    title="No videos available for calibration"
                    description="Upload a roadside traffic video in Video Analysis first so BlindGuard can extract its reference frame."
                  />
                </div>
              ) : (
                <div className="mt-4 overflow-auto rounded-md border border-[#25364D] bg-[#080F1C]">
                  <div
                    className="relative inline-block min-w-full origin-top-left"
                    style={{ width: `${zoom * 100}%` }}
                  >
                    <img
                      ref={imgRef}
                      src={`${API_BASE_URL}${selectedVideo.reference_frame_url}`}
                      alt={`Reference frame for ${selectedVideo.original_filename}`}
                      onClick={handleImageClick}
                      className="block w-full cursor-crosshair select-none object-contain"
                    />
                    {/* Overlay selected reference points */}
                    {points.map((p, idx) => (
                      <div
                        key={p.id}
                        style={{
                          left: `${(p.u / selectedVideo.resolution_width) * 100}%`,
                          top: `${(p.v / selectedVideo.resolution_height) * 100}%`,
                        }}
                        className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2"
                      >
                        <div className="flex h-5 w-5 items-center justify-center rounded-full border-2 border-[#080F1C] bg-[#22D3EE] text-[10px] font-bold text-[#080F1C] shadow">
                          {idx + 1}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <p className="mt-2 text-[11px] text-[#8192AA]">
                Click at least 4 ground-plane landmarks on the road surface (e.g., lane corners or measured markers). Clicks map accurately to original pixel dimensions ({selectedVideo ? `${selectedVideo.resolution_width}×${selectedVideo.resolution_height}` : 'Unavailable'}).
              </p>
            </div>

            {/* Validation results card */}
            {validationResult && (
              <div
                className={`rounded-lg border p-4 text-xs ${
                  validationResult.is_valid && validationResult.compatible
                    ? 'border-teal-500/40 bg-teal-950/20 text-teal-100'
                    : 'border-amber-500/50 bg-amber-950/20 text-amber-100'
                }`}
              >
                <div className="flex items-center gap-2 font-semibold">
                  <CheckCircle2 className="h-4 w-4" />
                  Calibration Validation:{' '}
                  {validationResult.is_valid ? 'Valid Homography' : 'Invalid'}{' '}
                  ({validationResult.compatible ? 'Compatible Resolution' : 'Resolution Mismatch'})
                </div>
                <dl className="mt-3 grid gap-2 sm:grid-cols-3">
                  <div>
                    <dt className="text-[10px] uppercase text-[#8192AA]">Reprojection RMSE</dt>
                    <dd className="font-mono text-sm">
                      {formatNullableNumber(validationResult.reprojection_error_m, 'm', 4)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[10px] uppercase text-[#8192AA]">Validation Error</dt>
                    <dd className="font-mono text-sm">
                      {formatNullableNumber(validationResult.independent_validation_error_m, 'm', 4)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[10px] uppercase text-[#8192AA]">Expected / Checked</dt>
                    <dd className="font-mono text-sm">
                      {validationResult.expected_resolution.join('×')} /{' '}
                      {validationResult.checked_resolution
                        ? validationResult.checked_resolution.join('×')
                        : 'N/A'}
                    </dd>
                  </div>
                </dl>
                {validationResult.warnings.length > 0 && (
                  <ul className="mt-2 list-disc pl-4 text-[11px] text-amber-200">
                    {validationResult.warnings.map((w) => (
                      <li key={w}>{w}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </div>

          {/* Right Form & Saved Calibrations */}
          <div className="space-y-4">
            <div className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#F1F5F9]">
                <Crosshair className="h-4 w-4 text-[#22D3EE]" />
                New Ground Calibration
              </div>

              <div className="mt-3 space-y-2.5">
                <div>
                  <label htmlFor="cal-name" className="text-[11px] text-[#A4B4CA]">
                    Calibration Name
                  </label>
                  <input
                    id="cal-name"
                    type="text"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g., Bus Stop North Pole"
                    className="mt-1 w-full rounded border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
                  />
                </div>
                <div>
                  <label htmlFor="cal-cam" className="text-[11px] text-[#A4B4CA]">
                    Camera Identifier
                  </label>
                  <input
                    id="cal-cam"
                    type="text"
                    value={cameraId}
                    onChange={(e) => setCameraId(e.target.value)}
                    placeholder="e.g., CAM_01_FIXED"
                    className="mt-1 w-full rounded border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
                  />
                </div>
                <div>
                  <label htmlFor="cal-notes" className="text-[11px] text-[#A4B4CA]">
                    Notes (optional)
                  </label>
                  <input
                    id="cal-notes"
                    type="text"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Survey source / date"
                    className="mt-1 w-full rounded border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
                  />
                </div>
              </div>

              <div className="mt-4">
                <div className="mb-2 flex items-center justify-between text-[11px] text-[#A4B4CA]">
                  <span>Reference Points ({points.length} / min 4)</span>
                </div>
                {points.length === 0 ? (
                  <p className="rounded border border-dashed border-[#25364D] p-3 text-[11px] text-[#8192AA]">
                    Click on the reference frame to add image-to-ground pairs.
                  </p>
                ) : (
                  <div className="overflow-x-auto rounded border border-[#25364D]">
                    <table className="w-full text-left text-[11px]">
                      <thead className="bg-[#0B1322] text-[10px] uppercase text-[#8192AA]">
                        <tr>
                          <th className="px-2 py-1.5">#</th>
                          <th className="px-2 py-1.5">Pixel (u, v)</th>
                          <th className="px-2 py-1.5">X (m)</th>
                          <th className="px-2 py-1.5">Y (m)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#25364D]/60">
                        {points.map((p, idx) => (
                          <tr key={p.id}>
                            <td className="px-2 py-1 font-mono text-[#22D3EE]">{idx + 1}</td>
                            <td className="px-2 py-1 font-mono text-[#A4B4CA]">
                              {p.u}, {p.v}
                            </td>
                            <td className="px-1 py-1">
                              <input
                                type="number"
                                step="any"
                                aria-label={`Ground X in metres for point ${idx + 1}`}
                                value={p.xM}
                                onChange={(e) => updatePointGround(p.id, 'xM', e.target.value)}
                                className="w-16 rounded border border-[#25364D] bg-[#080F1C] px-1.5 py-0.5 text-[11px] text-[#F1F5F9]"
                              />
                            </td>
                            <td className="px-1 py-1">
                              <input
                                type="number"
                                step="any"
                                aria-label={`Ground Y in metres for point ${idx + 1}`}
                                value={p.yM}
                                onChange={(e) => updatePointGround(p.id, 'yM', e.target.value)}
                                className="w-16 rounded border border-[#25364D] bg-[#080F1C] px-1.5 py-0.5 text-[11px] text-[#F1F5F9]"
                              />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              <button
                type="button"
                disabled={submitting || !selectedVideo || points.length < 4}
                onClick={() => void handleSave()}
                className="mt-4 w-full rounded-md bg-[#22D3EE] px-3 py-2 text-xs font-semibold text-[#080F1C] hover:bg-cyan-300 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {submitting ? 'Computing & Saving…' : 'Compute & Save Calibration'}
              </button>
              {savedCal && (
                <p className="mt-2 text-[11px] text-[#14B8A6]">
                  Saved <span className="font-mono">{savedCal.id}</span> (RMSE{' '}
                  {formatNullableNumber(savedCal.reprojection_error, 'm', 4)}).
                </p>
              )}
            </div>

            {/* Saved calibrations list */}
            <div className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
              <h3 className="text-sm font-semibold text-[#F1F5F9]">Saved Calibrations</h3>
              {calibrations.length === 0 ? (
                <p className="mt-2 text-xs text-[#8192AA]">No calibrations saved yet.</p>
              ) : (
                <div className="mt-3 space-y-2">
                  {calibrations.map((cal) => (
                    <div
                      key={cal.id}
                      className="rounded border border-[#25364D] bg-[#0B1322] p-2.5 text-xs"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="font-medium text-[#F1F5F9]">{cal.name}</div>
                          <div className="font-mono text-[10px] text-[#8192AA]">
                            {cal.camera_identifier} · {cal.source_width}×{cal.source_height}
                          </div>
                        </div>
                        <CalibrationBadge status={cal.calibration_status} />
                      </div>
                      <div className="mt-2 flex items-center justify-between text-[11px] text-[#A4B4CA]">
                        <span>
                          RMSE: {formatNullableNumber(cal.reprojection_error, 'm', 3)}
                        </span>
                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => void handleValidateExisting(cal)}
                            className="rounded border border-[#25364D] px-2 py-0.5 text-[10px] text-[#22D3EE] hover:bg-[#17243A]"
                          >
                            Validate
                          </button>
                          <button
                            type="button"
                            aria-label={`Delete calibration ${cal.name}`}
                            onClick={() => setDeleteTarget(cal)}
                            className="rounded border border-red-500/30 p-1 text-[#EF4444] hover:bg-red-500/10"
                          >
                            <Trash2 className="h-3 w-3" />
                          </button>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete camera calibration?"
        description={`Remove "${deleteTarget?.name ?? ''}" from SQLite? Existing completed sessions retain their historical snapshots.`}
        confirmLabel="Delete Calibration"
        onConfirm={() => void handleDeleteConfirmed()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
