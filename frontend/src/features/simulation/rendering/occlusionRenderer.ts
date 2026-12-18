import type { SimVisibility } from '../types/simulation';
import type { WorldToCanvas } from './roadRenderer';

let hatchPattern: CanvasPattern | null = null;

function getHatchPattern(ctx: CanvasRenderingContext2D): CanvasPattern | null {
  if (hatchPattern) return hatchPattern;
  const tile = document.createElement('canvas');
  tile.width = 14;
  tile.height = 14;
  const tctx = tile.getContext('2d');
  if (!tctx) return null;

  tctx.fillStyle = 'rgba(245, 158, 11, 0.20)';
  tctx.fillRect(0, 0, 14, 14);
  tctx.strokeStyle = 'rgba(251, 191, 36, 0.36)';
  tctx.lineWidth = 1;
  tctx.beginPath();
  tctx.moveTo(0, 14);
  tctx.lineTo(14, 0);
  tctx.moveTo(-7, 7);
  tctx.lineTo(7, -7);
  tctx.moveTo(7, 21);
  tctx.lineTo(21, 7);
  tctx.stroke();

  hatchPattern = ctx.createPattern(tile, 'repeat');
  return hatchPattern;
}

export function drawOcclusionOverlays(
  ctx: CanvasRenderingContext2D,
  visibilities: SimVisibility[],
  toCanvas: WorldToCanvas,
  showSightlines: boolean,
  showBlindRegion: boolean,
): void {
  const pattern = getHatchPattern(ctx);

  // 1. Rider-specific geometric blind-spot polygon
  if (showBlindRegion) {
    for (const vis of visibilities) {
      if (
        vis.visibility_state !== 'POTENTIALLY_RIDER_OCCLUDED' ||
        !vis.blind_region_polygon_m ||
        vis.blind_region_polygon_m.length < 3
      ) {
        continue;
      }

      const pts = vis.blind_region_polygon_m.map(([x, y]) => toCanvas(x, y));
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(pts[0][0], pts[0][1]);
      for (let i = 1; i < pts.length; i++) {
        ctx.lineTo(pts[i][0], pts[i][1]);
      }
      ctx.closePath();
      ctx.fillStyle = pattern ?? 'rgba(245, 158, 11, 0.22)';
      ctx.fill();
      ctx.strokeStyle = 'rgba(245, 158, 11, 0.78)';
      ctx.lineWidth = 1.6;
      ctx.stroke();
      ctx.restore();

      // Label inside blind region centroid
      const cx = pts.reduce((acc, p) => acc + p[0], 0) / pts.length;
      const cy = pts.reduce((acc, p) => acc + p[1], 0) / pts.length;
      const label = 'Estimated rider blind spot';
      ctx.font = '600 10px Inter, system-ui, sans-serif';
      const tw = ctx.measureText(label).width;
      ctx.fillStyle = 'rgba(8, 15, 28, 0.78)';
      ctx.fillRect(cx - tw / 2 - 6, cy - 8, tw + 12, 16);
      ctx.fillStyle = '#fbbf24';
      ctx.fillText(label, cx - tw / 2, cy + 3);
    }
  }

  // 2. Actual rider-to-pedestrian sightline + emphasized bus intersection point
  if (showSightlines) {
    for (const vis of visibilities) {
      if (!vis.rider_pos_m || !vis.pedestrian_pos_m) continue;
      const [rx, ry] = toCanvas(vis.rider_pos_m[0], vis.rider_pos_m[1]);
      const [px, py] = toCanvas(vis.pedestrian_pos_m[0], vis.pedestrian_pos_m[1]);

      ctx.save();
      if (vis.visibility_state === 'POTENTIALLY_RIDER_OCCLUDED') {
        ctx.strokeStyle = '#f59e0b';
        ctx.lineWidth = 2;
        ctx.setLineDash([7, 5]);
      } else if (vis.visibility_state === 'VISIBLE') {
        ctx.strokeStyle = 'rgba(20, 184, 166, 0.8)';
        ctx.lineWidth = 1.6;
      } else {
        ctx.strokeStyle = 'rgba(148, 163, 184, 0.65)';
        ctx.lineWidth = 1.5;
        ctx.setLineDash([4, 4]);
      }
      ctx.beginPath();
      ctx.moveTo(rx, ry);
      ctx.lineTo(px, py);
      ctx.stroke();
      ctx.restore();

      // Intersection point marker on bus footprint
      if (vis.intersection_point_m && vis.visibility_state === 'POTENTIALLY_RIDER_OCCLUDED') {
        const [ix, iy] = toCanvas(vis.intersection_point_m[0], vis.intersection_point_m[1]);
        ctx.save();
        ctx.fillStyle = '#f59e0b';
        ctx.strokeStyle = '#080f1c';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(ix, iy, 5.5, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
        ctx.restore();
      }
    }
  }
}
