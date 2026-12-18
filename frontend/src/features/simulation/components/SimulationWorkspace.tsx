import { useEffect, useMemo, useRef, useState } from 'react';
import { Download, MonitorPlay, Play } from 'lucide-react';
import { API_BASE_URL } from '../../../services/apiClient';
import { computeScenarioLeadTimeSummary } from '../../../utils/format';
import { useSimulationData } from '../hooks/useSimulationData';
import { useSimulationPlayback } from '../hooks/useSimulationPlayback';
import type { PerspectiveMode, WarningState } from '../types/simulation';
import { EventTimeline } from './EventTimeline';
import { PerspectiveSelector } from './PerspectiveSelector';
import { RiskInformationPanel } from './RiskInformationPanel';
import { ScenarioSelector } from './ScenarioSelector';
import { SimulationCanvas } from './SimulationCanvas';
import { SimulationControls } from './SimulationControls';
import { SimulationLegend } from './SimulationLegend';

function playWarningChime(state: WarningState): void {
  try {
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.value = state === 'CRITICAL' ? 880 : 587;
    gain.gain.value = 0.08;
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + (state === 'CRITICAL' ? 0.18 : 0.12));
  } catch {
    // ignore autoplay failures
  }
}

export function SimulationWorkspace() {
  const {
    scenarios,
    runs,
    selectedScenarioId,
    activeRun,
    framesData,
    loading,
    runningScenarioId,
    error,
    runOne,
    runAll,
    loadRunFrames,
  } = useSimulationData();

  const [perspective, setPerspective] = useState<PerspectiveMode>('compare');
  const [showFootprint, setShowFootprint] = useState(false);
  const [presentationMode, setPresentationMode] = useState(false);
  const [audioEnabled, setAudioEnabled] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [actionSource, setActionSource] = useState<string | null>(null);
  const stageRef = useRef<HTMLDivElement | null>(null);
  const lastAudioStateRef = useRef<WarningState | null>(null);

  const durationS = framesData?.duration_s ?? 5;
  const fps = framesData?.fps ?? 10;
  const playback = useSimulationPlayback({ durationS, fps, defaultSpeed: 0.5 });

  const currentFrame = framesData
    ? framesData.frames[
        Math.max(0, Math.min(framesData.frames.length - 1, Math.floor(playback.currentTimeS * fps)))
      ] ?? null
    : null;

  // Dynamically compute scenario timing strictly from real frame records
  const timing = useMemo(() => computeScenarioLeadTimeSummary(framesData), [framesData]);

  useEffect(() => {
    const currState = currentFrame?.active_warning_state ?? null;
    if (
      audioEnabled &&
      playback.isPlaying &&
      currState &&
      currState !== lastAudioStateRef.current &&
      (currState === 'WARNING' || currState === 'CRITICAL')
    ) {
      playWarningChime(currState);
    }
    lastAudioStateRef.current = currState;
  }, [audioEnabled, playback.isPlaying, currentFrame?.active_warning_state]);

  useEffect(() => {
    const onFs = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', onFs);
    return () => document.removeEventListener('fullscreenchange', onFs);
  }, []);

  const toggleFullscreen = () => {
    if (!document.fullscreenElement && stageRef.current) {
      void stageRef.current.requestFullscreen();
    } else if (document.fullscreenElement) {
      void document.exitFullscreen();
    }
  };

  const handleRunScenario = async (scenarioId: string) => {
    playback.restart();
    const run = await runOne(scenarioId);
    if (run) {
      setActionSource(`Executed live via backend (${run.id})`);
      playback.replay();
    }
  };

  const handleRunBlindSpotDemo = async () => {
    const existing = runs.find((r) => r.scenario_identifier === 'scenario_01_blind_spot_conflict');
    if (existing) {
      try {
        await loadRunFrames(existing);
        setActionSource(`Replaying verified run (${existing.id})`);
        playback.replay();
        return;
      } catch {
        // Fallback to live run if frames.json missing
      }
    }
    await handleRunScenario('scenario_01_blind_spot_conflict');
  };

  const fmtS = (v: number | null) => (v === null ? 'Unavailable' : `${v.toFixed(2)}s`);

  return (
    <div className="space-y-4">
      {/* Persistent Disclosure + Demo Actions Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-500/40 bg-[#111D2E] px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="rounded border border-amber-500/60 bg-amber-500/15 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-amber-300">
            SIMULATED SCENARIO
          </span>
          <span className="text-xs text-[#A4B4CA]">
            Controlled simulation using BlindGuard&apos;s prediction engine. Real-world effectiveness remains unverified.
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={runningScenarioId !== null}
            onClick={() => void handleRunBlindSpotDemo()}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#F59E0B] px-3 py-1.5 text-xs font-semibold text-[#080F1C] hover:bg-amber-400 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            Run Blind-Spot Scenario
          </button>
          <button
            type="button"
            onClick={() => setPresentationMode((p) => !p)}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#25364D] bg-[#17243A] px-3 py-1.5 text-xs font-medium text-[#F1F5F9] hover:border-[#22D3EE]"
          >
            <MonitorPlay className="h-3.5 w-3.5 text-[#22D3EE]" />
            {presentationMode ? 'Exit Presentation' : 'Presentation Mode'}
          </button>
        </div>
      </div>

      {actionSource && (
        <div className="text-[11px] text-[#8192AA]">Active source: {actionSource}</div>
      )}

      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-950/30 px-4 py-3 text-xs text-red-200">
          {error}
        </div>
      )}

      {/* Main Stage */}
      <div
        ref={stageRef}
        className={`grid gap-4 lg:grid-cols-[1fr_336px] ${isFullscreen ? 'bg-[#080F1C] p-4' : ''}`}
      >
        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <PerspectiveSelector mode={perspective} onChange={setPerspective} />
            {activeRun?.video_url && !presentationMode && (
              <a
                href={`${API_BASE_URL}${activeRun.video_url}`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 rounded-md border border-[#25364D] bg-[#111D2E] px-2.5 py-1.5 text-xs text-[#A4B4CA] hover:border-slate-500 hover:text-[#F1F5F9]"
              >
                <Download className="h-3.5 w-3.5" />
                H.264 MP4
              </a>
            )}
          </div>

          {loading ? (
            <div className="flex h-[400px] items-center justify-center rounded-lg border border-[#25364D] bg-[#111D2E] text-sm text-[#A4B4CA]">
              Loading simulation scenarios from backend…
            </div>
          ) : !framesData ? (
            <div className="flex h-[400px] flex-col items-center justify-center gap-3 rounded-lg border border-[#25364D] bg-[#111D2E] p-6 text-center">
              <p className="text-sm text-[#F1F5F9]">No frame-level simulation run loaded yet.</p>
              <button
                type="button"
                disabled={runningScenarioId !== null}
                onClick={() => void handleRunScenario('scenario_01_blind_spot_conflict')}
                className="rounded-md bg-[#22D3EE] px-4 py-2 text-xs font-semibold text-[#080F1C] hover:bg-cyan-300"
              >
                {runningScenarioId ? 'Executing…' : 'Execute Scenario 1'}
              </button>
            </div>
          ) : perspective === 'compare' ? (
            <div className="grid gap-3 xl:grid-cols-2">
              <SimulationCanvas
                frames={framesData.frames}
                roadGeometry={framesData.road_geometry}
                currentTimeS={playback.currentTimeS}
                fps={framesData.fps}
                mode="rider"
                showGrid={!presentationMode}
                heightClass={isFullscreen ? 'h-[52vh]' : 'h-[340px]'}
              />
              <SimulationCanvas
                frames={framesData.frames}
                roadGeometry={framesData.road_geometry}
                currentTimeS={playback.currentTimeS}
                fps={framesData.fps}
                mode="analysis"
                showGrid
                showAnalyticalFootprint={showFootprint}
                heightClass={isFullscreen ? 'h-[52vh]' : 'h-[340px]'}
              />
            </div>
          ) : (
            <SimulationCanvas
              frames={framesData.frames}
              roadGeometry={framesData.road_geometry}
              currentTimeS={playback.currentTimeS}
              fps={framesData.fps}
              mode={perspective}
              showGrid
              showAnalyticalFootprint={showFootprint}
              heightClass={isFullscreen ? 'h-[60vh]' : 'h-[400px]'}
            />
          )}

          {framesData && (
            <>
              <SimulationControls
                isPlaying={playback.isPlaying}
                speed={playback.speed}
                frameIndex={playback.frameIndex}
                totalFrames={framesData.total_frames}
                isFullscreen={isFullscreen}
                audioEnabled={audioEnabled}
                showFootprint={showFootprint}
                onTogglePlay={playback.togglePlay}
                onRestart={playback.restart}
                onReplay={playback.replay}
                onStep={playback.stepFrames}
                onSpeedChange={playback.setSpeed}
                onToggleFullscreen={toggleFullscreen}
                onToggleAudio={() => setAudioEnabled((a) => !a)}
                onToggleFootprint={() => setShowFootprint((f) => !f)}
                presentationMode={presentationMode}
              />

              <div className="rounded-lg border border-[#25364D] bg-[#111D2E] p-3">
                <EventTimeline
                  currentTimeS={playback.currentTimeS}
                  durationS={framesData.duration_s}
                  markers={framesData.timeline_markers}
                  onSeek={playback.seek}
                />
              </div>

              {/* Dynamic Lead-Time Summary Computed Strictly from Actual Frame Data */}
              <div className="grid gap-2 sm:grid-cols-3 lg:grid-cols-6">
                <TimingChip label="General Warning" value={fmtS(timing.generalWarningTimeS)} />
                <TimingChip label="Blind-Spot Warning" value={fmtS(timing.blindSpotWarningTimeS)} />
                <TimingChip label="Visibility Restored" value={fmtS(timing.visibilityRestoredTimeS)} />
                <TimingChip label="Visibility Advantage" value={fmtS(timing.visibilityAdvantageS)} highlight />
                <TimingChip label="Est. Conflict Time" value={fmtS(timing.estimatedConflictTimeS)} />
                <TimingChip label="Conflict Lead Time" value={fmtS(timing.leadTimeBeforeConflictS)} highlight />
              </div>
            </>
          )}

          {!presentationMode && <SimulationLegend />}
        </div>

        <RiskInformationPanel
          scenarioTitle={framesData?.title ?? 'Select a scenario'}
          frame={currentFrame}
          predictionHorizonS={framesData?.prediction_horizon_s ?? 3.0}
          eventCount={framesData?.events_summary.length ?? 0}
        />
      </div>

      {!presentationMode && (
        <ScenarioSelector
          scenarios={scenarios}
          runs={runs}
          selectedScenarioId={selectedScenarioId}
          runningScenarioId={runningScenarioId}
          onRunScenario={(id) => void handleRunScenario(id)}
          onRunAll={() => void runAll()}
          onSelectRun={(run, compare) => {
            if (compare) setPerspective('compare');
            setActionSource(`Replaying stored run (${run.id})`);
            playback.restart();
            void loadRunFrames(run).then(() => playback.replay());
          }}
        />
      )}
    </div>
  );
}

function TimingChip({
  label,
  value,
  highlight = false,
}: {
  label: string;
  value: string;
  highlight?: boolean;
}) {
  return (
    <div className="rounded-md border border-[#25364D] bg-[#111D2E] px-3 py-2">
      <div className="text-[10px] uppercase tracking-wide text-[#8192AA]">{label}</div>
      <div
        className={`mt-0.5 tabular-nums text-xs font-semibold ${
          value === 'Unavailable'
            ? 'text-[#8192AA]'
            : highlight
              ? 'text-[#22D3EE]'
              : 'text-[#F1F5F9]'
        }`}
      >
        {value}
      </div>
    </div>
  );
}
