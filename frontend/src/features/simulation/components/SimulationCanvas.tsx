import { useEffect, useRef } from 'react';
import { drawBus } from '../rendering/busRenderer';
import { drawMotorcycle } from '../rendering/motorcycleRenderer';
import { drawOcclusionOverlays } from '../rendering/occlusionRenderer';
import { drawPedestrian } from '../rendering/pedestrianRenderer';
import { drawRoadEnvironment } from '../rendering/roadRenderer';
import { drawTrajectoriesAndConflict } from '../rendering/trajectoryRenderer';
import { drawPerspectiveWatermark } from '../rendering/warningRenderer';
import type {
  PerspectiveMode,
  RoadGeometry,
  SimFrame,
  SimObject,
} from '../types/simulation';

interface SimulationCanvasProps {
  frames: SimFrame[];
  roadGeometry: RoadGeometry;
  currentTimeS: number;
  fps: number;
  mode: Exclude<PerspectiveMode, 'compare'>;
  showGrid?: boolean;
  showAnalyticalFootprint?: boolean;
  heightClass?: string;
}

function interpolateObjects(
  curr: SimFrame,
  next: SimFrame | null,
  alpha: number,
): SimObject[] {
  if (!next || alpha <= 0 || alpha >= 1) return curr.objects;
  const nextById = new Map(next.objects.map((o) => [o.track_id, o]));
  return curr.objects.map((obj) => {
    const nxt = nextById.get(obj.track_id);
    // Do NOT interpolate across observation loss transitions or teleported IDs
    if (!nxt || obj.state !== nxt.state || obj.is_estimated_position !== nxt.is_estimated_position) {
      return obj;
    }
    return {
      ...obj,
      position_m: [
        obj.position_m[0] + (nxt.position_m[0] - obj.position_m[0]) * alpha,
        obj.position_m[1] + (nxt.position_m[1] - obj.position_m[1]) * alpha,
      ],
    };
  });
}

function computeDisplacementM(obj: SimObject): number {
  const pts = obj.observed_trail_m;
  if (pts.length < 2) return 0;
  let dist = 0;
  for (let i = 1; i < pts.length; i++) {
    dist += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
  }
  return dist;
}

export function SimulationCanvas({
  frames,
  roadGeometry,
  currentTimeS,
  fps,
  mode,
  showGrid = true,
  showAnalyticalFootprint = false,
  heightClass = 'h-[400px]',
}: SimulationCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const wrapperRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const wrapper = wrapperRef.current;
    if (!canvas || !wrapper || frames.length === 0) return;

    const draw = () => {
      const rect = wrapper.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;

      const dpr = window.devicePixelRatio || 1;
      const cw = Math.floor(rect.width);
      const ch = Math.floor(rect.height);
      if (canvas.width !== Math.floor(cw * dpr) || canvas.height !== Math.floor(ch * dpr)) {
        canvas.width = Math.floor(cw * dpr);
        canvas.height = Math.floor(ch * dpr);
      }

      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      // Fit world cleanly while preserving true aspect ratio
      const scaleX = cw / roadGeometry.world_width_m;
      const scaleY = ch / roadGeometry.world_height_m;
      const scale = Math.min(scaleX, scaleY);
      const offsetX = (cw - roadGeometry.world_width_m * scale) * 0.5;
      const offsetY = (ch - roadGeometry.world_height_m * scale) * 0.5;

      const toCanvas = (xM: number, yM: number): [number, number] => [
        offsetX + xM * scale,
        offsetY + yM * scale,
      ];

      ctx.fillStyle = '#080f1c';
      ctx.fillRect(0, 0, cw, ch);

      // Discrete frame index (NEVER interpolate warning states!)
      const exactIdx = Math.max(0, Math.min(frames.length - 1, currentTimeS * fps));
      const baseIdx = Math.floor(exactIdx);
      const alpha = exactIdx - baseIdx;
      const curr = frames[baseIdx];
      const next = baseIdx + 1 < frames.length ? frames[baseIdx + 1] : null;
      const smoothObjects = interpolateObjects(curr, next, alpha);

      // 1. Road environment (matching exact world metres)
      drawRoadEnvironment(ctx, roadGeometry, toCanvas, scale, showGrid);

      // Determine occluded pedestrians for Rider Visibility mode
      const occludedPedIds = new Set<number>();
      let isBlindSpot = false;
      for (const vis of curr.visibilities) {
        if (vis.visibility_state === 'POTENTIALLY_RIDER_OCCLUDED') {
          occludedPedIds.add(vis.pedestrian_track_id);
          isBlindSpot = true;
        }
      }
      const activeBlindSpotWarning = curr.warnings.some((w) => w.is_blind_spot_warning);

      // 2. Blind-spot polygon & sightlines
      if (mode === 'analysis') {
        drawOcclusionOverlays(ctx, curr.visibilities, toCanvas, true, true);
      } else if (mode === 'rider') {
        drawOcclusionOverlays(ctx, curr.visibilities, toCanvas, false, true);
      }

      // 3. Observed trails, predicted trajectories & conflict marker
      if (mode === 'analysis') {
        drawTrajectoriesAndConflict(
          ctx,
          smoothObjects,
          curr.warnings,
          toCanvas,
          true,
          currentTimeS * 4.5,
        );
      } else if (mode === 'roadside') {
        drawTrajectoriesAndConflict(ctx, smoothObjects, [], toCanvas, false, 0);
      }

      // 4. Draw vehicles & pedestrians sorted cleanly (pedestrians -> motorcycles -> buses)
      for (const obj of smoothObjects) {
        if (obj.class_name === 'person') {
          const dispM = computeDisplacementM(obj);
          const stridePhase = dispM * 5.2;
          const hideForRider = mode === 'rider' && occludedPedIds.has(obj.track_id);
          drawPedestrian(ctx, obj, toCanvas, scale, stridePhase, hideForRider, true);
        }
      }
      for (const obj of smoothObjects) {
        if (obj.class_name === 'motorcycle' || obj.class_name === 'bicycle') {
          drawMotorcycle(ctx, obj, toCanvas, scale, true);
        }
      }
      for (const obj of smoothObjects) {
        if (obj.class_name === 'bus' || obj.class_name === 'truck') {
          drawBus(ctx, obj, toCanvas, scale, showAnalyticalFootprint && mode === 'analysis');
        }
      }

      // 5. Watermark & perspective disclosure
      drawPerspectiveWatermark(
        ctx,
        cw,
        ch,
        mode,
        curr.active_warning_state,
        activeBlindSpotWarning || isBlindSpot,
      );
    };

    draw();
    const ro = new ResizeObserver(draw);
    ro.observe(wrapper);
    return () => ro.disconnect();
  }, [frames, roadGeometry, currentTimeS, fps, mode, showGrid, showAnalyticalFootprint]);

  return (
    <div
      ref={wrapperRef}
      className={`relative w-full overflow-hidden rounded-lg border border-slate-700/80 bg-[#080F1C] ${heightClass}`}
    >
      <canvas ref={canvasRef} className="block h-full w-full" />
    </div>
  );
}
