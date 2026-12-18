import { describe, expect, it } from 'vitest';
import type { SimulationFramesPayload } from '../features/simulation/types/simulation';
import {
  computeScenarioLeadTimeSummary,
  displayClickToImageCoords,
  formatDateTime,
  formatFileSize,
  formatNullableNumber,
  formatVideoTime,
} from './format';

describe('format utilities (data integrity)', () => {
  it('never converts null, undefined, or NaN into zero', () => {
    expect(formatNullableNumber(null, 'm')).toBe('Unavailable');
    expect(formatNullableNumber(undefined, 's')).toBe('Unavailable');
    expect(formatNullableNumber(Number.NaN, 'fps')).toBe('Unavailable');
    expect(formatNullableNumber(0, 'm')).toBe('0.00 m');
    expect(formatNullableNumber(1.346, 's', 2)).toBe('1.35 s');
  });

  it('formats file sizes, video times, and invalid dates safely', () => {
    expect(formatFileSize(null)).toBe('Unavailable');
    expect(formatFileSize(512)).toBe('512 B');
    expect(formatFileSize(2048)).toBe('2.0 KiB');
    expect(formatFileSize(1024 * 1024 * 2)).toBe('2.00 MiB');

    expect(formatVideoTime(null)).toBe('Unavailable');
    expect(formatVideoTime(4.2)).toBe('4.20s');
    expect(formatVideoTime(65.4)).toBe('1m 5.4s');

    expect(formatDateTime(null)).toBe('Unavailable');
    expect(formatDateTime('not-a-date')).toBe('Unavailable');
  });
});

describe('computeScenarioLeadTimeSummary', () => {
  it('returns null timings when frames are absent', () => {
    const empty = computeScenarioLeadTimeSummary(null);
    expect(empty.generalWarningTimeS).toBeNull();
    expect(empty.blindSpotWarningTimeS).toBeNull();
    expect(empty.visibilityRestoredTimeS).toBeNull();
    expect(empty.leadTimeBeforeConflictS).toBeNull();
  });

  it('computes timings strictly from actual frame records', () => {
    const payload = {
      frames: [
        {
          frame_index: 0,
          timestamp_s: 0.2,
          active_warning_state: 'MONITORING',
          visibilities: [{ visibility_state: 'VISIBLE' }],
          warnings: [],
        },
        {
          frame_index: 1,
          timestamp_s: 0.4,
          active_warning_state: 'WARNING',
          visibilities: [{ visibility_state: 'VISIBLE' }],
          warnings: [
            {
              state: 'WARNING',
              is_blind_spot_warning: false,
              predicted_time_to_contact_s: 2.439,
            },
          ],
        },
        {
          frame_index: 2,
          timestamp_s: 0.7,
          active_warning_state: 'WARNING',
          visibilities: [{ visibility_state: 'POTENTIALLY_RIDER_OCCLUDED' }],
          warnings: [
            {
              state: 'WARNING',
              is_blind_spot_warning: true,
              predicted_time_to_contact_s: 2.139,
            },
          ],
        },
        {
          frame_index: 3,
          timestamp_s: 1.5,
          active_warning_state: 'CRITICAL',
          visibilities: [{ visibility_state: 'POTENTIALLY_RIDER_OCCLUDED' }],
          warnings: [
            {
              state: 'CRITICAL',
              is_blind_spot_warning: true,
              predicted_time_to_contact_s: 1.339,
            },
          ],
        },
        {
          frame_index: 4,
          timestamp_s: 2.0,
          active_warning_state: 'MONITORING',
          visibilities: [{ visibility_state: 'VISIBLE' }],
          warnings: [],
        },
      ],
    } as unknown as SimulationFramesPayload;

    const result = computeScenarioLeadTimeSummary(payload);
    expect(result.generalWarningTimeS).toBe(0.4);
    expect(result.blindSpotWarningTimeS).toBe(0.7);
    expect(result.criticalWarningTimeS).toBe(1.5);
    expect(result.visibilityRestoredTimeS).toBe(2.0);
    expect(result.visibilityAdvantageS).toBeCloseTo(1.3, 5);
    // Strictly derived at blind-spot activation: 0.7 + 2.139 = 2.839s
    expect(result.estimatedConflictTimeS).toBeCloseTo(2.839, 5);
    expect(result.leadTimeBeforeConflictS).toBeCloseTo(2.139, 5);
  });
});

describe('displayClickToImageCoords', () => {
  it('maps direct un-letterboxed image clicks to natural pixels', () => {
    const rect = { left: 100, top: 50, width: 480, height: 270 } as DOMRect;
    const coords = displayClickToImageCoords(340, 185, rect, 960, 540);
    expect(coords).toEqual([480, 270]);
  });

  it('accounts for vertical letterboxing and rejects clicks outside the image', () => {
    // 16:9 image inside a square 400x400 box -> rendered height 225, top offset 87.5
    const rect = { left: 0, top: 0, width: 400, height: 400 } as DOMRect;
    expect(displayClickToImageCoords(200, 20, rect, 1600, 900)).toBeNull();
    const center = displayClickToImageCoords(200, 200, rect, 1600, 900);
    expect(center).toEqual([800, 450]);
  });

  it('accounts for horizontal letterboxing', () => {
    // 4:3 image inside a wide 800x300 box -> rendered width 400, left offset 200
    const rect = { left: 0, top: 0, width: 800, height: 300 } as DOMRect;
    expect(displayClickToImageCoords(50, 150, rect, 800, 600)).toBeNull();
    const rightEdge = displayClickToImageCoords(600, 150, rect, 800, 600);
    expect(rightEdge).toEqual([800, 300]);
  });
});
