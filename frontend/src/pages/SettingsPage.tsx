import { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Cpu,
  Database,
  RefreshCw,
  Save,
  ShieldAlert,
  Sliders,
} from 'lucide-react';
import { ErrorBanner, LoadingState } from '../components/ui/States';
import type { BackendStatusState } from '../hooks/useBackendStatus';
import { API_BASE_URL, api } from '../services/apiClient';
import type { SettingsPayload } from '../types/api';

interface SettingsPageProps {
  backendStatus: BackendStatusState;
  onOpenDiagnostics: () => void;
}

export function SettingsPage({ backendStatus, onOpenDiagnostics }: SettingsPageProps) {
  const [settings, setSettings] = useState<SettingsPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    api
      .getSettings(ctrl.signal)
      .then((res) => {
        if (!ctrl.signal.aborted) {
          setSettings(res);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!ctrl.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Unable to load settings.');
        }
      })
      .finally(() => {
        if (!ctrl.signal.aborted) setLoading(false);
      });
    return () => ctrl.abort();
  }, []);

  const update = <K extends keyof SettingsPayload>(key: K, value: SettingsPayload[K]) => {
    setSavedMsg(null);
    setSettings((prev) => (prev ? { ...prev, [key]: value } : prev));
  };

  const handleSave = async () => {
    if (!settings) return;
    setSaving(true);
    setError(null);
    setSavedMsg(null);
    try {
      const saved = await api.updateSettings(settings);
      setSettings(saved);
      setSavedMsg('Settings saved to SQLite database.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      {error && <ErrorBanner message={error} />}

      {loading ? (
        <LoadingState message="Loading application settings…" />
      ) : settings ? (
        <div className="grid gap-5 xl:grid-cols-3">
          {/* Editable Settings (2 cols) */}
          <div className="space-y-4 xl:col-span-2">
            {/* A. Inference Configuration */}
            <section className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#F1F5F9]">
                <Cpu className="h-4 w-4 text-[#22D3EE]" />
                Inference Configuration
              </div>
              <div className="mt-3 grid gap-4 sm:grid-cols-2">
                <Field label="Default YOLO Model">
                  <select
                    value={settings.model_name}
                    onChange={(e) =>
                      update('model_name', e.target.value as SettingsPayload['model_name'])
                    }
                    className="w-full rounded border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
                  >
                    <option value="yolo11n.pt">YOLO11n (Fast baseline)</option>
                    <option value="yolo11s.pt">YOLO11s (Higher capacity)</option>
                  </select>
                </Field>
                <Field label="Device Preference">
                  <select
                    value={settings.device_preference}
                    onChange={(e) =>
                      update(
                        'device_preference',
                        e.target.value as SettingsPayload['device_preference'],
                      )
                    }
                    className="w-full rounded border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
                  >
                    <option value="auto">Auto (Prefer CUDA with CPU fallback)</option>
                    <option value="cuda">CUDA GPU</option>
                    <option value="cpu">CPU Only</option>
                  </select>
                </Field>
                <Field label={`Confidence Threshold (${settings.confidence_threshold.toFixed(2)})`}>
                  <input
                    type="range"
                    min="0.1"
                    max="0.95"
                    step="0.05"
                    value={settings.confidence_threshold}
                    onChange={(e) => update('confidence_threshold', Number(e.target.value))}
                    className="w-full accent-[#22D3EE]"
                  />
                </Field>
                <Field label="Inference Resolution (px)">
                  <select
                    value={settings.imgsz}
                    onChange={(e) => update('imgsz', Number(e.target.value))}
                    className="w-full rounded border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
                  >
                    <option value={320}>320 px</option>
                    <option value={480}>480 px</option>
                    <option value={640}>640 px</option>
                    <option value={960}>960 px</option>
                  </select>
                </Field>
              </div>
            </section>

            {/* B. Prediction & Conflict Thresholds */}
            <section className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#F1F5F9]">
                <Sliders className="h-4 w-4 text-[#F59E0B]" />
                Experimental Prediction &amp; Warning Thresholds
              </div>
              <p className="mt-1 text-[11px] text-[#8192AA]">
                These are experimental research parameters, not certified road safety limits.
              </p>
              <div className="mt-3 grid gap-4 sm:grid-cols-3">
                <NumberField
                  label="Prediction Horizon (s)"
                  value={settings.prediction_horizon_s}
                  step="0.5"
                  onChange={(v) => update('prediction_horizon_s', v)}
                />
                <NumberField
                  label="Confirm Frames"
                  value={settings.min_confirm_frames}
                  step="1"
                  onChange={(v) => update('min_confirm_frames', v)}
                />
                <NumberField
                  label="Caution TCA (s)"
                  value={settings.caution_tca_s}
                  step="0.1"
                  onChange={(v) => update('caution_tca_s', v)}
                />
                <NumberField
                  label="Warning TTC (s)"
                  value={settings.warning_ttc_s}
                  step="0.1"
                  onChange={(v) => update('warning_ttc_s', v)}
                />
                <NumberField
                  label="Critical TTC (s)"
                  value={settings.critical_ttc_s}
                  step="0.1"
                  onChange={(v) => update('critical_ttc_s', v)}
                />
                <NumberField
                  label="Safety Buffer (m)"
                  value={settings.safety_buffer_m}
                  step="0.1"
                  onChange={(v) => update('safety_buffer_m', v)}
                />
                <NumberField
                  label="Motorcycle Radius (m)"
                  value={settings.motorcycle_radius_m}
                  step="0.1"
                  onChange={(v) => update('motorcycle_radius_m', v)}
                />
                <NumberField
                  label="Pedestrian Radius (m)"
                  value={settings.pedestrian_radius_m}
                  step="0.1"
                  onChange={(v) => update('pedestrian_radius_m', v)}
                />
              </div>
            </section>

            {/* C. Output Configuration */}
            <section className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#F1F5F9]">
                <Database className="h-4 w-4 text-[#14B8A6]" />
                Output Video Configuration
              </div>
              <div className="mt-3 max-w-sm">
                <Field label="Default Video Output Mode">
                  <select
                    value={settings.output_video_mode}
                    onChange={(e) =>
                      update(
                        'output_video_mode',
                        e.target.value as SettingsPayload['output_video_mode'],
                      )
                    }
                    className="w-full rounded border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 text-xs text-[#F1F5F9]"
                  >
                    <option value="combined">Combined annotated risk video (recommended)</option>
                    <option value="detection_only">Detection &amp; tracking only</option>
                    <option value="both">Both videos (slower)</option>
                  </select>
                </Field>
              </div>

              <div className="mt-4 flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => void handleSave()}
                  className="inline-flex items-center gap-1.5 rounded-md bg-[#22D3EE] px-4 py-2 text-xs font-semibold text-[#080F1C] hover:bg-cyan-300 disabled:opacity-50"
                >
                  <Save className="h-3.5 w-3.5" />
                  {saving ? 'Saving…' : 'Save Settings'}
                </button>
                {savedMsg && (
                  <span className="inline-flex items-center gap-1 text-xs text-[#14B8A6]">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    {savedMsg}
                  </span>
                )}
              </div>
            </section>
          </div>

          {/* Live System Diagnostics & About */}
          <div className="space-y-4">
            <section className="rounded-lg border border-[#25364D] bg-[#111D2E] p-4">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-[#F1F5F9]">Live System Diagnostics</h3>
                <button
                  type="button"
                  onClick={backendStatus.refresh}
                  className="rounded border border-[#25364D] p-1 text-[#A4B4CA] hover:text-[#F1F5F9]"
                  aria-label="Refresh system status"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                </button>
              </div>

              <dl className="mt-3 space-y-2 text-xs">
                <DiagRow label="API Endpoint" value={API_BASE_URL} />
                <DiagRow
                  label="Connection"
                  value={backendStatus.connected ? 'Connected' : 'Disconnected'}
                />
                <DiagRow
                  label="SQLite Database"
                  value={
                    backendStatus.health
                      ? backendStatus.health.database_connected
                        ? 'Connected'
                        : 'Unavailable'
                      : 'Unavailable'
                  }
                />
                <DiagRow
                  label="Inference Device"
                  value={backendStatus.systemInfo?.selected_device ?? 'Unavailable'}
                />
                <DiagRow
                  label="GPU"
                  value={backendStatus.systemInfo?.gpu_name ?? 'None detected'}
                />
                <DiagRow
                  label="CUDA"
                  value={
                    backendStatus.systemInfo
                      ? backendStatus.systemInfo.cuda_available
                        ? `Yes (${backendStatus.systemInfo.cuda_version ?? 'unknown'})`
                        : 'No (CPU fallback)'
                      : 'Unavailable'
                  }
                />
                <DiagRow
                  label="PyTorch"
                  value={backendStatus.systemInfo?.pytorch_version ?? 'Unavailable'}
                />
                <DiagRow
                  label="OpenCV"
                  value={backendStatus.systemInfo?.opencv_version ?? 'Unavailable'}
                />
                <DiagRow
                  label="Python"
                  value={backendStatus.systemInfo?.python_version ?? 'Unavailable'}
                />
              </dl>

              <button
                type="button"
                onClick={onOpenDiagnostics}
                className="mt-4 w-full rounded-md border border-[#25364D] bg-[#17243A] px-3 py-1.5 text-xs font-medium text-[#22D3EE] hover:bg-[#1C2C43]"
              >
                Open Full Diagnostics View
              </button>
            </section>

            <section className="rounded-lg border border-amber-500/40 bg-amber-950/15 p-4 text-xs text-amber-100">
              <div className="flex items-center gap-2 font-semibold text-[#F59E0B]">
                <ShieldAlert className="h-4 w-4" />
                About BlindGuard
              </div>
              <p className="mt-2 leading-relaxed text-[#A4B4CA]">
                BlindGuard is an AI-powered roadside blind-spot collision warning research prototype built for the{' '}
                <strong className="text-[#F1F5F9]">
                  IIT Madras Road Safety Innovation Challenge 2027
                </strong>
                .
              </p>
              <p className="mt-2 leading-relaxed text-[#A4B4CA]">
                It is <strong className="text-amber-200">not a certified road safety system</strong> and makes no claim of verified accident prevention, injury reduction, or real-world validation on Indian bus-stop footage.
              </p>
            </section>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block space-y-1">
      <span className="text-[11px] text-[#A4B4CA]">{label}</span>
      {children}
    </label>
  );
}

function NumberField({
  label,
  value,
  step,
  onChange,
}: {
  label: string;
  value: number;
  step: string;
  onChange: (value: number) => void;
}) {
  return (
    <Field label={label}>
      <input
        type="number"
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full rounded border border-[#25364D] bg-[#080F1C] px-2.5 py-1.5 font-mono text-xs text-[#F1F5F9]"
      />
    </Field>
  );
}

function DiagRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-2 border-b border-[#25364D]/50 pb-1.5">
      <dt className="text-[#8192AA]">{label}</dt>
      <dd className="truncate font-mono text-[#F1F5F9]">{value}</dd>
    </div>
  );
}
