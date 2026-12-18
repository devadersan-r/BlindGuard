import type { SimObject, SimWarning } from '../types/simulation';
import type { WorldToCanvas } from './roadRenderer';

export function drawTrajectoriesAndConflict(
  ctx: CanvasRenderingContext2D,
  objects: SimObject[],
  warnings: SimWarning[],
  toCanvas: WorldToCanvas,
  showPredicted: boolean,
  pulsePhase: number,
): void {
  // 1. Observed historical solid trails & predicted dashed paths
  for (const obj of objects) {
    const color =
      obj.class_name === 'person'
        ? '#14b8a6'
        : obj.class_name === 'motorcycle'
          ? '#22d3ee'
          : '#f59e0b';

    if (obj.observed_trail_m.length >= 2) {
      ctx.save();
      ctx.strokeStyle = color;
      ctx.globalAlpha = 0.72;
      ctx.lineWidth = 2.2;
      ctx.beginPath();
      const [sx, sy] = toCanvas(obj.observed_trail_m[0][0], obj.observed_trail_m[0][1]);
      ctx.moveTo(sx, sy);
      for (let i = 1; i < obj.observed_trail_m.length; i++) {
        const [x, y] = toCanvas(obj.observed_trail_m[i][0], obj.observed_trail_m[i][1]);
        ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.restore();
    }

    if (showPredicted && obj.prediction_reliable && obj.predicted_trajectory_m && obj.predicted_trajectory_m.length > 0) {
      ctx.save();
      ctx.strokeStyle = 'rgba(241, 245, 249, 0.85)';
      ctx.lineWidth = 1.8;
      ctx.setLineDash([7, 6]);
      ctx.beginPath();
      const [px0, py0] = toCanvas(obj.position_m[0], obj.position_m[1]);
      ctx.moveTo(px0, py0);
      for (const [wx, wy] of obj.predicted_trajectory_m) {
        const [x, y] = toCanvas(wx, wy);
        ctx.lineTo(x, y);
      }
      ctx.stroke();
      ctx.restore();
    }
  }

  // 2. Restrained predicted conflict zone marker
  if (showPredicted) {
    for (const w of warnings) {
      if (!w.conflict_location_m || (w.state !== 'CAUTION' && w.state !== 'WARNING' && w.state !== 'CRITICAL')) {
        continue;
      }
      const [cx, cy] = toCanvas(w.conflict_location_m[0], w.conflict_location_m[1]);
      const baseColor =
        w.state === 'CRITICAL'
          ? '#ef4444'
          : w.state === 'WARNING'
            ? '#f97316'
            : '#f59e0b';
      const isNow = w.predicted_time_to_contact_s !== null && w.predicted_time_to_contact_s <= 0.05;
      const ringR = 16 + (w.state === 'CRITICAL' ? Math.sin(pulsePhase) * 3 : 0);

      ctx.save();
      ctx.fillStyle = isNow ? 'rgba(239, 68, 68, 0.25)' : 'rgba(245, 158, 11, 0.14)';
      ctx.strokeStyle = baseColor;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(cx, cy, ringR, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      // Subtle crosshair
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.moveTo(cx - 8, cy);
      ctx.lineTo(cx + 8, cy);
      ctx.moveTo(cx, cy - 8);
      ctx.lineTo(cx, cy + 8);
      ctx.stroke();
      ctx.restore();

      const pill =
        w.predicted_time_to_contact_s !== null
          ? isNow
            ? 'Footprint overlap'
            : `Est. TTC ${w.predicted_time_to_contact_s.toFixed(2)}s`
          : w.min_predicted_separation_m !== null
            ? `Min sep ${w.min_predicted_separation_m.toFixed(2)}m`
            : 'Conflict zone';

      ctx.font = '700 10px Inter, system-ui, sans-serif';
      const tw = ctx.measureText(pill).width;
      ctx.fillStyle = 'rgba(8, 15, 28, 0.88)';
      ctx.fillRect(cx - tw / 2 - 5, cy - ringR - 19, tw + 10, 15);
      ctx.fillStyle = baseColor;
      ctx.fillText(pill, cx - tw / 2, cy - ringR - 8);
    }
  }
}
