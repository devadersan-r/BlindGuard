import type { SimObject } from '../types/simulation';
import type { WorldToCanvas } from './roadRenderer';

export function drawPedestrian(
  ctx: CanvasRenderingContext2D,
  ped: SimObject,
  toCanvas: WorldToCanvas,
  scale: number,
  stridePhaseRad: number,
  maskedAsOccluded: boolean,
  showLabel: boolean,
): void {
  const [cx, cy] = toCanvas(ped.position_m[0], ped.position_m[1]);
  const r = Math.max(7.5, 0.36 * scale);
  const rad = (ped.heading_deg * Math.PI) / 180;
  const speed = ped.speed_m_s ?? 0;
  const moving = speed > 0.15 && !ped.is_estimated_position;
  const swing = moving ? Math.sin(stridePhaseRad) * r * 0.72 : 0;
  const lost = ped.state === 'lost' || ped.is_estimated_position;

  ctx.save();
  ctx.translate(cx, cy);

  if (maskedAsOccluded) {
    // Rider-visibility mode: do NOT leak occluded pedestrian's position via
    // circles, labels, shadows, or trails. The hatched blind-spot wedge alone
    // indicates the region hidden from the rider.
    ctx.restore();
    return;
  }

  ctx.rotate(rad);
  if (lost) ctx.globalAlpha = 0.42;

  // Shadow
  ctx.fillStyle = 'rgba(0,0,0,0.38)';
  ctx.beginPath();
  ctx.ellipse(2, 3, r * 0.9, r * 1.15, 0, 0, Math.PI * 2);
  ctx.fill();

  // Legs (synchronized strictly to real displacement phase)
  ctx.fillStyle = '#0f172a';
  ctx.beginPath();
  ctx.ellipse(swing, -r * 0.42, r * 0.42, r * 0.24, 0, 0, Math.PI * 2);
  ctx.ellipse(-swing, r * 0.42, r * 0.42, r * 0.24, 0, 0, Math.PI * 2);
  ctx.fill();

  // Arms (opposite swing)
  ctx.fillStyle = '#0f766e';
  ctx.beginPath();
  ctx.ellipse(-swing * 0.6, -r * 0.88, r * 0.36, r * 0.22, 0, 0, Math.PI * 2);
  ctx.ellipse(swing * 0.6, r * 0.88, r * 0.36, r * 0.22, 0, 0, Math.PI * 2);
  ctx.fill();

  // Shoulders / torso (green/teal accent)
  ctx.fillStyle = '#14b8a6';
  ctx.beginPath();
  ctx.ellipse(0, 0, r * 0.56, r * 0.95, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = '#5eead4';
  ctx.lineWidth = 1.2;
  ctx.stroke();

  // Head
  ctx.fillStyle = '#f8fafc';
  ctx.beginPath();
  ctx.arc(r * 0.08, 0, r * 0.48, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = '#0d9488';
  ctx.lineWidth = 1.1;
  ctx.stroke();

  ctx.restore();

  if (showLabel) {
    const idStr = String(ped.track_id).padStart(2, '0');
    const role = ped.person_role === 'rider_candidate' ? 'RIDER' : 'PED';
    const tag = lost ? `${role} ${idStr} (LOST)` : `${role} ${idStr}`;
    ctx.font = `700 10px Inter, system-ui, sans-serif`;
    const tw = ctx.measureText(tag).width;
    ctx.fillStyle = 'rgba(8, 15, 28, 0.88)';
    ctx.fillRect(cx - tw / 2 - 4, cy + r + 5, tw + 8, 14);
    ctx.fillStyle = lost ? '#94a3b8' : '#2dd4bf';
    ctx.fillText(tag, cx - tw / 2, cy + r + 15);
  }
}
