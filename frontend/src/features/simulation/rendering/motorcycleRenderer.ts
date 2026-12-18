import type { SimObject } from '../types/simulation';
import type { WorldToCanvas } from './roadRenderer';

export function drawMotorcycle(
  ctx: CanvasRenderingContext2D,
  moto: SimObject,
  toCanvas: WorldToCanvas,
  scale: number,
  showLabel: boolean,
): void {
  const [cx, cy] = toCanvas(moto.position_m[0], moto.position_m[1]);
  const L = Math.max(26, moto.dimensions_m.length_m * scale);
  const W = Math.max(12, moto.dimensions_m.width_m * scale);
  const rad = (moto.heading_deg * Math.PI) / 180;
  const lost = moto.state === 'lost' || moto.is_estimated_position;

  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(rad);
  if (lost) ctx.globalAlpha = 0.55;

  // Shadow
  ctx.fillStyle = 'rgba(0, 0, 0, 0.42)';
  ctx.beginPath();
  ctx.ellipse(2, 4, L * 0.52, W * 0.45, 0, 0, Math.PI * 2);
  ctx.fill();

  // Rear & front wheels
  ctx.fillStyle = '#0f172a';
  ctx.fillRect(-L * 0.48, -3, L * 0.28, 6);
  ctx.fillRect(L * 0.20, -2.5, L * 0.28, 5);

  // Subtle headlight beam cone (+x)
  const grad = ctx.createLinearGradient(L * 0.45, 0, L * 1.9, 0);
  grad.addColorStop(0, 'rgba(254, 240, 138, 0.28)');
  grad.addColorStop(1, 'rgba(254, 240, 138, 0.0)');
  ctx.fillStyle = grad;
  ctx.beginPath();
  ctx.moveTo(L * 0.45, -3);
  ctx.lineTo(L * 1.9, -W * 1.2);
  ctx.lineTo(L * 1.9, W * 1.2);
  ctx.lineTo(L * 0.45, 3);
  ctx.closePath();
  ctx.fill();

  // Motorcycle body chassis (cyan/blue accent)
  ctx.fillStyle = '#0e7490';
  ctx.beginPath();
  ctx.roundRect(-L * 0.36, -W * 0.32, L * 0.72, W * 0.64, 5);
  ctx.fill();
  ctx.strokeStyle = '#22d3ee';
  ctx.lineWidth = 1.4;
  ctx.stroke();

  // Handlebars
  ctx.strokeStyle = '#cbd5e1';
  ctx.lineWidth = 2.4;
  ctx.beginPath();
  ctx.moveTo(L * 0.22, -W * 0.58);
  ctx.lineTo(L * 0.22, W * 0.58);
  ctx.stroke();

  // Rider shoulders
  ctx.fillStyle = '#1e293b';
  ctx.beginPath();
  ctx.ellipse(-L * 0.02, 0, L * 0.16, W * 0.46, 0, 0, Math.PI * 2);
  ctx.fill();

  // Rider helmet
  ctx.fillStyle = '#e2e8f0';
  ctx.beginPath();
  ctx.arc(L * 0.04, 0, Math.max(5.5, W * 0.30), 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = '#22d3ee';
  ctx.lineWidth = 1.3;
  ctx.stroke();
  // Visor stripe facing forward
  ctx.fillStyle = '#0f172a';
  ctx.beginPath();
  ctx.arc(L * 0.09, 0, Math.max(3.2, W * 0.16), -0.9, 0.9);
  ctx.fill();

  // Headlight & tail light
  ctx.fillStyle = '#fef08a';
  ctx.fillRect(L * 0.43, -2.5, 3, 5);
  ctx.fillStyle = '#ef4444';
  ctx.fillRect(-L * 0.49, -2.5, 2.5, 5);

  ctx.restore();

  if (showLabel) {
    const idStr = String(moto.track_id).padStart(2, '0');
    const tag = lost ? `MOTO ${idStr} (LOST)` : `MOTO ${idStr}`;
    ctx.font = `700 10px Inter, system-ui, sans-serif`;
    const tw = ctx.measureText(tag).width;
    ctx.fillStyle = 'rgba(8, 15, 28, 0.88)';
    ctx.fillRect(cx - tw / 2 - 4, cy - W - 20, tw + 8, 14);
    ctx.fillStyle = lost ? '#94a3b8' : '#22d3ee';
    ctx.fillText(tag, cx - tw / 2, cy - W - 9);
  }
}
