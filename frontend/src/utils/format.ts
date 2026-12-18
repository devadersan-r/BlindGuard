import type { SimulationFramesPayload } from '../features/simulation/types/simulation';

export function formatNullableNumber(
  value: number | null | undefined,
  unit = '',
  digits = 2,
): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return 'Unavailable';
  }
  return unit ? `${value.toFixed(digits)} ${unit}` : value.toFixed(digits);
}

export function formatFileSize(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined || bytes < 0) return 'Unavailable';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KiB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MiB`;
}

export function formatVideoTime(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds)) return 'Unavailable';
  if (seconds < 60) return `${seconds.toFixed(2)}s`;
  const mins = Math.floor(seconds / 60);
  const rem = seconds - mins * 60;
  return `${mins}m ${rem.toFixed(1)}s`;
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return 'Unavailable';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return 'Unavailable';
  return dt.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export interface ScenarioLeadTimeSummary {
  generalWarningTimeS: number | null;
  blindSpotWarningTimeS: number | null;
  visibilityRestoredTimeS: number | null;
  criticalWarningTimeS: number | null;
  estimatedConflictTimeS: number | null;
  visibilityAdvantageS: number | null;
  leadTimeBeforeConflictS: number | null;
}

/**
 * Compute scenario timing strictly from actual frame-level simulation records.
 * Predicted conflict time is captured strictly from the prediction available
 * when the blind-spot warning activates (falling back to general warning only
 * if no blind-spot warning exists). Zero future ground-truth leakage.
 */
export function computeScenarioLeadTimeSummary(
  payload: SimulationFramesPayload | null,
): ScenarioLeadTimeSummary {
  if (!payload || payload.frames.length === 0) {
    return {
      generalWarningTimeS: null,
      blindSpotWarningTimeS: null,
      visibilityRestoredTimeS: null,
      criticalWarningTimeS: null,
      estimatedConflictTimeS: null,
      visibilityAdvantageS: null,
      leadTimeBeforeConflictS: null,
    };
  }

  let generalWarningTimeS: number | null = null;
  let blindSpotWarningTimeS: number | null = null;
  let visibilityRestoredTimeS: number | null = null;
  let criticalWarningTimeS: number | null = null;
  let generalEstimatedConflictTimeS: number | null = null;
  let blindSpotEstimatedConflictTimeS: number | null = null;
  let sawBlindSpot = false;

  for (const frame of payload.frames) {
    const activeWarning = frame.warnings.find(
      (w) => w.state === 'WARNING' || w.state === 'CRITICAL',
    );
    if (generalWarningTimeS === null && activeWarning) {
      generalWarningTimeS = frame.timestamp_s;
      if (activeWarning.predicted_time_to_contact_s !== null) {
        generalEstimatedConflictTimeS =
          frame.timestamp_s + activeWarning.predicted_time_to_contact_s;
      }
    }
    const blindSpotWarning = frame.warnings.find((w) => w.is_blind_spot_warning);
    if (blindSpotWarningTimeS === null && blindSpotWarning) {
      blindSpotWarningTimeS = frame.timestamp_s;
      if (blindSpotWarning.predicted_time_to_contact_s !== null) {
        blindSpotEstimatedConflictTimeS =
          frame.timestamp_s + blindSpotWarning.predicted_time_to_contact_s;
      }
    }
    if (frame.visibilities.some((v) => v.visibility_state === 'POTENTIALLY_RIDER_OCCLUDED')) {
      sawBlindSpot = true;
    } else if (
      sawBlindSpot &&
      visibilityRestoredTimeS === null &&
      frame.visibilities.length > 0 &&
      frame.visibilities.every((v) => v.visibility_state === 'VISIBLE')
    ) {
      visibilityRestoredTimeS = frame.timestamp_s;
    }
    if (criticalWarningTimeS === null && frame.active_warning_state === 'CRITICAL') {
      criticalWarningTimeS = frame.timestamp_s;
    }
  }

  const visibilityAdvantageS =
    blindSpotWarningTimeS !== null && visibilityRestoredTimeS !== null
      ? Math.max(0, visibilityRestoredTimeS - blindSpotWarningTimeS)
      : null;

  const firstWarn = blindSpotWarningTimeS ?? generalWarningTimeS;
  const estimatedConflictTimeS =
    blindSpotWarningTimeS !== null
      ? blindSpotEstimatedConflictTimeS
      : generalEstimatedConflictTimeS;
  const leadTimeBeforeConflictS =
    firstWarn !== null && estimatedConflictTimeS !== null
      ? Math.max(0, estimatedConflictTimeS - firstWarn)
      : null;

  return {
    generalWarningTimeS,
    blindSpotWarningTimeS,
    visibilityRestoredTimeS,
    criticalWarningTimeS,
    estimatedConflictTimeS,
    visibilityAdvantageS,
    leadTimeBeforeConflictS,
  };
}

/**
 * Convert click coordinates on a rendered letterboxed/resized image element back into
 * exact original image pixel coordinates (u, v).
 */
export function displayClickToImageCoords(
  clientX: number,
  clientY: number,
  rect: DOMRect,
  naturalWidth: number,
  naturalHeight: number,
): [number, number] | null {
  if (rect.width <= 0 || rect.height <= 0 || naturalWidth <= 0 || naturalHeight <= 0) {
    return null;
  }
  const containerAspect = rect.width / rect.height;
  const imageAspect = naturalWidth / naturalHeight;

  let renderW = rect.width;
  let renderH = rect.height;
  let offsetX = 0;
  let offsetY = 0;

  if (imageAspect > containerAspect) {
    renderH = rect.width / imageAspect;
    offsetY = (rect.height - renderH) * 0.5;
  } else {
    renderW = rect.height * imageAspect;
    offsetX = (rect.width - renderW) * 0.5;
  }

  const localX = clientX - rect.left - offsetX;
  const localY = clientY - rect.top - offsetY;
  if (localX < 0 || localY < 0 || localX > renderW || localY > renderH) {
    return null;
  }

  const u = (localX / renderW) * naturalWidth;
  const v = (localY / renderH) * naturalHeight;
  return [Math.round(u * 10) / 10, Math.round(v * 10) / 10];
}
