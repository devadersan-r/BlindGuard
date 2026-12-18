import type { SimObject } from '../types/simulation';
import type { WorldToCanvas } from './roadRenderer';

function roundRectPath(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
): void {
  const rad = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.arcTo(x + w, y, x + w, y + h, rad);
  ctx.arcTo(x + w, y + h, x, y + h, rad);
  ctx.arcTo(x, y + h, x, y, rad);
  ctx.arcTo(x, y, x + w, y, rad);
  ctx.closePath();
}

export function drawBus(
  ctx: CanvasRenderingContext2D,
  bus: SimObject,
  toCanvas: WorldToCanvas,
  scale: number,
  showAnalyticalFootprint: boolean,
): void {
  const [cx, cy] = toCanvas(bus.position_m[0], bus.position_m[1]);
  const L = bus.dimensions_m.length_m * scale;
  const W = bus.dimensions_m.width_m * scale;
  const rad = (bus.heading_deg * Math.PI) / 180;

  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(rad);

  // Drop shadow
  ctx.fillStyle = 'rgba(0, 0, 0, 0.42)';
  roundRectPath(ctx, -L / 2 + 4, -W / 2 + 6, L, W, 6);
  ctx.fill();

  // Wheels (4 outer tires peeking slightly)
  ctx.fillStyle = '#0f172a';
  const wheelPositions: Array<[number, number]> = [
    [-L * 0.30, -W / 2 - 2],
    [L * 0.28, -W / 2 - 2],
    [-L * 0.30, W / 2 - 2],
    [L * 0.28, W / 2 - 2],
  ];
  for (const [wx, wy] of wheelPositions) {
    ctx.fillRect(wx - 7, wy, 14, 4);
  }

  // Side mirrors (front right & left)
  ctx.fillStyle = '#334155';
  ctx.fillRect(L * 0.43, -W / 2 - 5, 6, 5);
  ctx.fillRect(L * 0.43, W / 2, 6, 5);

  // Main Indian city bus body (red base with cream roof)
  ctx.fillStyle = '#b91c1c';
  roundRectPath(ctx, -L / 2, -W / 2, L, W, 7);
  ctx.fill();

  // Side windows strip
  ctx.fillStyle = '#0f172a';
  ctx.fillRect(-L * 0.40, -W / 2 + 2.5, L * 0.78, 3);
  ctx.fillRect(-L * 0.40, W / 2 - 5.5, L * 0.78, 3);

  // Cream roof panel
  ctx.fillStyle = '#f5efe2';
  roundRectPath(ctx, -L * 0.43, -W * 0.38, L * 0.84, W * 0.76, 5);
  ctx.fill();

  // Roof HVAC / ventilation hatches
  ctx.strokeStyle = 'rgba(100, 116, 139, 0.45)';
  ctx.lineWidth = 1.2;
  ctx.fillStyle = '#e5dcc8';
  for (const hx of [-L * 0.24, 0, L * 0.22]) {
    roundRectPath(ctx, hx - L * 0.08, -W * 0.24, L * 0.16, W * 0.48, 3);
    ctx.fill();
    ctx.stroke();
  }

  // Front windshield (+x)
  ctx.fillStyle = '#1e293b';
  roundRectPath(ctx, L * 0.40, -W * 0.42, L * 0.085, W * 0.84, 3);
  ctx.fill();
  ctx.fillStyle = 'rgba(148, 163, 184, 0.22)';
  ctx.fillRect(L * 0.42, -W * 0.38, L * 0.03, W * 0.34);

  // Rear windshield (-x)
  ctx.fillStyle = '#1e293b';
  roundRectPath(ctx, -L * 0.485, -W * 0.40, L * 0.05, W * 0.80, 2);
  ctx.fill();

  // Headlights (+x)
  ctx.fillStyle = '#fef08a';
  ctx.fillRect(L / 2 - 2.5, -W * 0.36, 3, 6);
  ctx.fillRect(L / 2 - 2.5, W * 0.36 - 6, 3, 6);

  // Tail lights (-x)
  ctx.fillStyle = '#f87171';
  ctx.fillRect(-L / 2 - 0.5, -W * 0.36, 2.5, 6);
  ctx.fillRect(-L / 2 - 0.5, W * 0.36 - 6, 2.5, 6);

  // Subtle amber identification border & direction chevron
  ctx.strokeStyle = 'rgba(245, 158, 11, 0.85)';
  ctx.lineWidth = 1.6;
  roundRectPath(ctx, -L / 2, -W / 2, L, W, 7);
  ctx.stroke();

  if (showAnalyticalFootprint) {
    ctx.save();
    ctx.strokeStyle = '#22d3ee';
    ctx.lineWidth = 1.5;
    ctx.setLineDash([4, 4]);
    ctx.strokeRect(-L / 2, -W / 2, L, W);
    ctx.restore();
  }

  ctx.restore();

  // Upright readable label
  const idStr = String(bus.track_id).padStart(2, '0');
  const label = `BUS ${idStr}`;
  ctx.font = `700 ${Math.max(10, Math.round(0.45 * scale))}px Inter, system-ui, sans-serif`;
  const tw = ctx.measureText(label).width;
  ctx.fillStyle = 'rgba(8, 15, 28, 0.85)';
  roundRectPath(ctx, cx - tw / 2 - 6, cy - 9, tw + 12, 18, 4);
  ctx.fill();
  ctx.fillStyle = '#fbbf24';
  ctx.fillText(label, cx - tw / 2, cy + 4);
}
