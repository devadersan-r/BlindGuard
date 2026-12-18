import type { PerspectiveMode, WarningState } from '../types/simulation';

export function drawPerspectiveWatermark(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  mode: Exclude<PerspectiveMode, 'compare'>,
  warningState: WarningState,
  isBlindSpot: boolean,
): void {
  // Subtle perimeter border emphasis for CRITICAL warning (no flashing)
  if (warningState === 'CRITICAL' && mode === 'analysis') {
    ctx.save();
    ctx.strokeStyle = 'rgba(239, 68, 68, 0.55)';
    ctx.lineWidth = 4;
    ctx.strokeRect(2, 2, width - 4, height - 4);
    ctx.restore();
  }

  // Top-left perspective pill
  const label =
    mode === 'rider'
      ? 'Estimated rider visibility — 2D geometric model'
      : mode === 'roadside'
        ? 'Roadside overview — elevated camera view'
        : isBlindSpot
          ? 'BlindGuard analysis — Rider blind-spot conflict'
          : 'BlindGuard analysis — Full overlays';

  ctx.font = '600 11px Inter, system-ui, sans-serif';
  const tw = ctx.measureText(label).width;
  ctx.fillStyle = 'rgba(8, 15, 28, 0.84)';
  ctx.strokeStyle = mode === 'rider' ? 'rgba(245, 158, 11, 0.55)' : 'rgba(34, 211, 238, 0.45)';
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.roundRect(10, 10, tw + 18, 24, 5);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = mode === 'rider' ? '#fbbf24' : '#e2e8f0';
  ctx.fillText(label, 19, 26);

  // Bottom-right persistent SIMULATED SCENARIO disclosure
  const simBadge = 'SIMULATED SCENARIO';
  ctx.font = '700 10px Inter, system-ui, sans-serif';
  const bw = ctx.measureText(simBadge).width;
  ctx.fillStyle = 'rgba(8, 15, 28, 0.86)';
  ctx.fillRect(width - bw - 22, height - 28, bw + 14, 19);
  ctx.fillStyle = '#94a3b8';
  ctx.fillText(simBadge, width - bw - 15, height - 15);
}
