import {
  ChevronLeft,
  ChevronRight,
  Maximize2,
  Minimize2,
  Pause,
  Play,
  RotateCcw,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { PLAYBACK_SPEEDS, type PlaybackSpeed } from '../hooks/useSimulationPlayback';

interface SimulationControlsProps {
  isPlaying: boolean;
  speed: PlaybackSpeed;
  frameIndex: number;
  totalFrames: number;
  isFullscreen: boolean;
  audioEnabled: boolean;
  showFootprint: boolean;
  onTogglePlay: () => void;
  onRestart: () => void;
  onReplay: () => void;
  onStep: (deltaFrames: number) => void;
  onSpeedChange: (speed: PlaybackSpeed) => void;
  onToggleFullscreen: () => void;
  onToggleAudio: () => void;
  onToggleFootprint: () => void;
  presentationMode?: boolean;
}

export function SimulationControls({
  isPlaying,
  speed,
  frameIndex,
  totalFrames,
  isFullscreen,
  audioEnabled,
  showFootprint,
  onTogglePlay,
  onRestart,
  onReplay,
  onStep,
  onSpeedChange,
  onToggleFullscreen,
  onToggleAudio,
  onToggleFootprint,
  presentationMode = false,
}: SimulationControlsProps) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-700/80 bg-[#101B2D] px-3 py-2">
      <div className="flex flex-wrap items-center gap-1.5">
        <button
          type="button"
          onClick={onTogglePlay}
          className="inline-flex items-center gap-1.5 rounded-md bg-[#22D3EE] px-3 py-1.5 text-xs font-semibold text-[#080F1C] transition hover:bg-cyan-300"
        >
          {isPlaying ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
          {isPlaying ? 'Pause' : 'Play'}
        </button>
        <button
          type="button"
          onClick={onReplay}
          title="Replay from start"
          className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-[#17243A] px-2.5 py-1.5 text-xs text-[#F1F5F9] hover:border-slate-500"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Replay
        </button>
        <button
          type="button"
          onClick={onRestart}
          title="Reset to t=0"
          className="rounded-md border border-slate-700 bg-[#17243A] px-2 py-1.5 text-xs text-[#A4B4CA] hover:border-slate-500 hover:text-[#F1F5F9]"
        >
          Reset
        </button>
        <div className="mx-1 h-4 w-px bg-slate-700" />
        <button
          type="button"
          aria-label="Previous frame"
          onClick={() => onStep(-1)}
          className="rounded-md border border-slate-700 bg-[#17243A] p-1.5 text-[#A4B4CA] hover:border-slate-500 hover:text-[#F1F5F9]"
        >
          <ChevronLeft className="h-3.5 w-3.5" />
        </button>
        <span className="px-1 font-mono text-[11px] text-[#A4B4CA]">
          F{Math.min(totalFrames, frameIndex + 1)}/{totalFrames}
        </span>
        <button
          type="button"
          aria-label="Next frame"
          onClick={() => onStep(1)}
          className="rounded-md border border-slate-700 bg-[#17243A] p-1.5 text-[#A4B4CA] hover:border-slate-500 hover:text-[#F1F5F9]"
        >
          <ChevronRight className="h-3.5 w-3.5" />
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <div className="inline-flex items-center rounded-md border border-slate-700 bg-[#080F1C] p-0.5">
          {PLAYBACK_SPEEDS.map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => onSpeedChange(s)}
              className={`rounded px-2 py-1 font-mono text-[11px] transition ${
                speed === s
                  ? 'bg-[#22D3EE] font-semibold text-[#080F1C]'
                  : 'text-[#A4B4CA] hover:text-[#F1F5F9]'
              }`}
            >
              {s}x
            </button>
          ))}
        </div>

        {!presentationMode && (
          <button
            type="button"
            onClick={onToggleFootprint}
            className={`rounded-md border px-2 py-1.5 text-[11px] transition ${
              showFootprint
                ? 'border-[#22D3EE] bg-cyan-500/10 text-[#22D3EE]'
                : 'border-slate-700 bg-[#17243A] text-[#A4B4CA] hover:text-[#F1F5F9]'
            }`}
          >
            Footprint
          </button>
        )}

        <button
          type="button"
          onClick={onToggleAudio}
          title={audioEnabled ? 'Mute alert chime' : 'Enable demo alert chime (muted by default)'}
          className={`rounded-md border p-1.5 transition ${
            audioEnabled
              ? 'border-amber-500/60 bg-amber-500/10 text-amber-400'
              : 'border-slate-700 bg-[#17243A] text-[#A4B4CA] hover:text-[#F1F5F9]'
          }`}
        >
          {audioEnabled ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5" />}
        </button>

        <button
          type="button"
          onClick={onToggleFullscreen}
          title={isFullscreen ? 'Exit fullscreen' : 'Fullscreen'}
          className="rounded-md border border-slate-700 bg-[#17243A] p-1.5 text-[#A4B4CA] hover:border-slate-500 hover:text-[#F1F5F9]"
        >
          {isFullscreen ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
        </button>
      </div>
    </div>
  );
}
