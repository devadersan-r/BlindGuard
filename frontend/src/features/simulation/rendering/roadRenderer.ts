import type { RoadGeometry } from '../types/simulation';

export type WorldToCanvas = (xM: number, yM: number) => [number, number];

let asphaltPattern: CanvasPattern | null = null;

function getAsphaltPattern(ctx: CanvasRenderingContext2D): CanvasPattern | null {
  if (asphaltPattern) return asphaltPattern;
  const tile = document.createElement('canvas');
  tile.width = 64;
  tile.height = 64;
  const tctx = tile.getContext('2d');
  if (!tctx) return null;

  tctx.fillStyle = '#1d2430';
  tctx.fillRect(0, 0, 64, 64);

  // Subtle deterministic aggregate grain (no random flicker)
  for (let i = 0; i < 180; i++) {
    const x = (i * 29 + 7) % 64;
    const y = (i * 47 + 13) % 64;
    const bright = (i % 3 === 0) ? 'rgba(255,255,255,0.032)' : 'rgba(0,0,0,0.08)';
    tctx.fillStyle = bright;
    tctx.fillRect(x, y, 2, 2);
  }
  asphaltPattern = ctx.createPattern(tile, 'repeat');
  return asphaltPattern;
}

export function drawRoadEnvironment(
  ctx: CanvasRenderingContext2D,
  geo: RoadGeometry,
  toCanvas: WorldToCanvas,
  scale: number,
  showGrid: boolean,
): void {
  const [w0x, w0y] = toCanvas(0, 0);
  const [w1x, w1y] = toCanvas(geo.world_width_m, geo.world_height_m);
  const fullW = w1x - w0x;
  const fullH = w1y - w0y;

  // Roadside verge / urban ground
  ctx.fillStyle = '#0c1524';
  ctx.fillRect(w0x, w0y, fullW, fullH);

  const [, roadTop] = toCanvas(0, geo.road_top_y_m);
  const [, roadBot] = toCanvas(0, geo.road_bottom_y_m);
  const [, laneDiv] = toCanvas(0, geo.lane_divider_y_m);

  // North median / opposite footpath
  ctx.fillStyle = '#182436';
  ctx.fillRect(w0x, w0y, fullW, roadTop - w0y);

  // South pedestrian sidewalk
  ctx.fillStyle = '#1b283b';
  ctx.fillRect(w0x, roadBot, fullW, w1y - roadBot);

  // Subtle paving joints on south sidewalk
  ctx.strokeStyle = 'rgba(148, 163, 184, 0.08)';
  ctx.lineWidth = 1;
  for (let x = 0; x <= geo.world_width_m; x += 2.5) {
    const [px] = toCanvas(x, 0);
    ctx.beginPath();
    ctx.moveTo(px, roadBot);
    ctx.lineTo(px, w1y);
    ctx.stroke();
  }

  // Asphalt roadway surface
  const pattern = getAsphaltPattern(ctx);
  ctx.fillStyle = pattern ?? '#1d2430';
  ctx.fillRect(w0x, roadTop, fullW, roadBot - roadTop);

  // Subtle kerb bevels
  ctx.fillStyle = '#64748b';
  ctx.fillRect(w0x, roadTop - 4, fullW, 4);
  ctx.fillRect(w0x, roadBot, fullW, 4);

  // Indian-style alternating kerb blocks (yellow/slate) along bus stop sidewalk edge
  const blockLen = 1.6;
  for (let x = 0; x < geo.world_width_m; x += blockLen) {
    const [bx0] = toCanvas(x, 0);
    const [bx1] = toCanvas(Math.min(geo.world_width_m, x + blockLen), 0);
    const isYellow = Math.floor(x / blockLen) % 2 === 0;
    ctx.fillStyle = isYellow ? 'rgba(234, 179, 8, 0.6)' : 'rgba(203, 213, 225, 0.5)';
    ctx.fillRect(bx0, roadBot, bx1 - bx0, 3.5);
  }

  // Subtle coordinate grid (5m)
  if (showGrid) {
    ctx.strokeStyle = 'rgba(34, 211, 238, 0.07)';
    ctx.lineWidth = 1;
    for (let x = 0; x <= geo.world_width_m; x += 5) {
      const [px] = toCanvas(x, 0);
      ctx.beginPath();
      ctx.moveTo(px, roadTop);
      ctx.lineTo(px, roadBot);
      ctx.stroke();
    }
    for (let y = geo.road_top_y_m; y <= geo.road_bottom_y_m; y += 3) {
      const [, py] = toCanvas(0, y);
      ctx.beginPath();
      ctx.moveTo(w0x, py);
      ctx.lineTo(w1x, py);
      ctx.stroke();
    }
  }

  // Outer white road edge lines
  ctx.strokeStyle = 'rgba(226, 232, 240, 0.72)';
  ctx.lineWidth = Math.max(1.5, 0.1 * scale);
  ctx.beginPath();
  ctx.moveTo(w0x, roadTop + 5);
  ctx.lineTo(w1x, roadTop + 5);
  ctx.moveTo(w0x, roadBot - 5);
  ctx.lineTo(w1x, roadBot - 5);
  ctx.stroke();

  // Dashed lane divider
  ctx.save();
  ctx.strokeStyle = 'rgba(250, 204, 21, 0.68)';
  ctx.lineWidth = Math.max(1.5, 0.1 * scale);
  ctx.setLineDash([1.8 * scale, 1.4 * scale]);
  ctx.beginPath();
  ctx.moveTo(w0x, laneDiv);
  ctx.lineTo(w1x, laneDiv);
  ctx.stroke();
  ctx.restore();

  // Directional lane arrows (Indian left-hand travel direction eastbound ->)
  ctx.fillStyle = 'rgba(226, 232, 240, 0.24)';
  for (const ax of [10, 41]) {
    for (const ay of [9.0, 15.0]) {
      const [cx, cy] = toCanvas(ax, ay);
      const len = 1.4 * scale;
      const hw = 0.42 * scale;
      ctx.beginPath();
      ctx.moveTo(cx + len * 0.6, cy);
      ctx.lineTo(cx, cy - hw);
      ctx.lineTo(cx, cy - hw * 0.35);
      ctx.lineTo(cx - len * 0.6, cy - hw * 0.35);
      ctx.lineTo(cx - len * 0.6, cy + hw * 0.35);
      ctx.lineTo(cx, cy + hw * 0.35);
      ctx.lineTo(cx, cy + hw);
      ctx.closePath();
      ctx.fill();
    }
  }

  // Bus stop bay marking
  const bay = geo.bus_stop_bay;
  const [bx0, by0] = toCanvas(bay.x_min_m, bay.y_min_m);
  const [bx1, by1] = toCanvas(bay.x_max_m, bay.y_max_m);
  ctx.fillStyle = 'rgba(245, 158, 11, 0.08)';
  ctx.fillRect(bx0, by0, bx1 - bx0, by1 - by0);
  ctx.save();
  ctx.strokeStyle = 'rgba(245, 158, 11, 0.72)';
  ctx.lineWidth = 2;
  ctx.setLineDash([8, 6]);
  ctx.strokeRect(bx0, by0, bx1 - bx0, by1 - by0);
  ctx.restore();

  ctx.font = `600 ${Math.max(10, Math.round(0.55 * scale))}px Inter, system-ui, sans-serif`;
  ctx.fillStyle = 'rgba(251, 191, 36, 0.62)';
  ctx.fillText('BUS STOP', bx0 + 8, by1 - 8);

  // Decorative bus shelter on south sidewalk (purely visual — never affects geometry)
  const [sx0, sy0] = toCanvas(21.0, 18.6);
  const [sx1, sy1] = toCanvas(28.5, 20.8);
  ctx.fillStyle = 'rgba(0,0,0,0.35)';
  ctx.fillRect(sx0 + 4, sy0 + 5, sx1 - sx0, sy1 - sy0);
  ctx.fillStyle = '#24344c';
  ctx.fillRect(sx0, sy0, sx1 - sx0, sy1 - sy0);
  ctx.strokeStyle = '#64748b';
  ctx.lineWidth = 1.5;
  ctx.strokeRect(sx0, sy0, sx1 - sx0, sy1 - sy0);
  // Shelter roof ribs
  ctx.strokeStyle = 'rgba(148, 163, 184, 0.25)';
  for (let i = 1; i < 4; i++) {
    const rx = sx0 + ((sx1 - sx0) * i) / 4;
    ctx.beginPath();
    ctx.moveTo(rx, sy0);
    ctx.lineTo(rx, sy1);
    ctx.stroke();
  }
  ctx.font = `600 ${Math.max(9, Math.round(0.42 * scale))}px Inter, system-ui, sans-serif`;
  ctx.fillStyle = '#94a3b8';
  ctx.fillText('BUS SHELTER', sx0 + 8, sy0 + (sy1 - sy0) * 0.58);

  // Decorative roadside trees (subtle, low contrast, non-occluding)
  const trees: Array<[number, number, number]> = [
    [6.5, 21.0, 1.3],
    [14.0, 21.2, 1.5],
    [38.5, 21.0, 1.4],
    [45.0, 21.3, 1.2],
    [9.0, 2.8, 1.3],
    [24.0, 2.6, 1.6],
    [40.0, 2.8, 1.4],
  ];
  for (const [tx, ty, rM] of trees) {
    const [cx, cy] = toCanvas(tx, ty);
    const r = rM * scale;
    ctx.fillStyle = 'rgba(0,0,0,0.22)';
    ctx.beginPath();
    ctx.arc(cx + 3, cy + 4, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#1f3a34';
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#274d44';
    ctx.beginPath();
    ctx.arc(cx - r * 0.18, cy - r * 0.18, r * 0.65, 0, Math.PI * 2);
    ctx.fill();
  }

  // Pedestrian zebra crossing
  const zc = geo.zebra_crossing;
  const [zx0, zy0] = toCanvas(zc.x_min_m, zc.y_min_m);
  const [zx1, zy1] = toCanvas(zc.x_max_m, zc.y_max_m);
  const stripeCount = 8;
  const step = (zy1 - zy0) / stripeCount;
  ctx.fillStyle = 'rgba(226, 232, 240, 0.72)';
  for (let i = 0; i < stripeCount; i++) {
    ctx.fillRect(zx0, zy0 + i * step + step * 0.2, zx1 - zx0, step * 0.56);
  }
}
