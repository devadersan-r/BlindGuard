import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AnalyticsPage } from './AnalyticsPage';
import { RiskEventsPage } from './RiskEventsPage';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('Phase 5 Analytics & Risk Events Integration', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('AnalyticsPage defaults to REAL_VIDEO and keeps simulations strictly separated', async () => {
    const requestedSources: string[] = [];
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      const sourceMatch = url.match(/source_type=([A-Z_]+)/);
      const src = sourceMatch ? sourceMatch[1] : 'REAL_VIDEO';
      requestedSources.push(src);

      if (url.includes('/api/analytics/overview')) {
        return jsonResponse({
          source_filter: src,
          risk_metrics_status:
            src === 'REAL_VIDEO' ? 'INSUFFICIENT_DATA_UNCALIBRATED' : 'AVAILABLE',
          total_processed_videos: src === 'REAL_VIDEO' ? 1 : 0,
          total_analysis_sessions: 1,
          completed_sessions: 1,
          total_processed_frames: src === 'REAL_VIDEO' ? 300 : 50,
          total_detections: src === 'REAL_VIDEO' ? 3536 : 150,
          unique_tracked_objects: src === 'REAL_VIDEO' ? 69 : 3,
          motorcycle_tracks: 1,
          pedestrian_candidates: 1,
          bus_tracks: 1,
          truck_tracks: 0,
          total_predicted_conflict_events: src === 'REAL_VIDEO' ? null : 1,
          blind_spot_conflict_events: src === 'REAL_VIDEO' ? null : 1,
          average_processing_fps: 9.89,
          calibration_coverage: {
            calibrated_sessions: src === 'REAL_VIDEO' ? 0 : 1,
            uncalibrated_sessions: src === 'REAL_VIDEO' ? 1 : 0,
          },
          disclaimer: 'Research prototype only.',
        });
      }
      if (url.includes('/api/analytics/events')) {
        return jsonResponse({
          source_filter: src,
          total_events: src === 'REAL_VIDEO' ? 0 : 1,
          blind_spot_events: src === 'REAL_VIDEO' ? 0 : 1,
          severity_distribution: src === 'REAL_VIDEO' ? {} : { CRITICAL: 1 },
          visibility_distribution: {},
          reason_code_distribution: {},
          tracking_uncertainty_events: 0,
        });
      }
      if (url.includes('/api/analytics/traffic')) {
        return jsonResponse({
          source_filter: src,
          detections_by_class: {},
          unique_tracks_by_class: {},
          person_association_breakdown: {},
        });
      }
      if (url.includes('/api/analytics/performance')) {
        return jsonResponse({
          source_filter: src,
          model_distribution: {},
          device_distribution: {},
          sessions: [],
        });
      }
      if (url.includes('/api/analytics/timeline')) {
        return jsonResponse({
          source_filter: src,
          bucket_seconds: 1,
          timeline: [],
        });
      }
      return jsonResponse({}, 404);
    });

    render(<AnalyticsPage />);

    await waitFor(() => {
      expect(screen.getAllByText(/Unavailable/i).length).toBeGreaterThan(0);
    });
    expect(requestedSources.every((s) => s === 'REAL_VIDEO')).toBe(true);

    // Explicitly switch to Simulations Only
    fireEvent.click(screen.getByRole('button', { name: 'Simulations Only' }));
    await waitFor(() => {
      expect(
        screen.getByText(/SIMULATED DATA ONLY — NOT REAL-WORLD VALIDATION/i),
      ).toBeInTheDocument();
    });
  });

  it('AnalyticsPage displays error banner when API returns invalid error response', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () =>
      jsonResponse({ error: { code: 'DB_ERROR', message: 'Database unavailable' } }, 500),
    );

    render(<AnalyticsPage />);
    await waitFor(() => {
      expect(screen.getByText('Database unavailable')).toBeInTheDocument();
    });
  });

  it('RiskEventsPage defaults to REAL_VIDEO and opens EventDetailDrawer with Unavailable nulls', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes('source_type=REAL_VIDEO')) {
        return jsonResponse({ total: 0, page: 1, page_size: 20, items: [] });
      }
      return jsonResponse({
        total: 1,
        page: 1,
        page_size: 20,
        items: [
          {
            id: 'evt_db_1',
            session_id: 'sess_sim_1',
            original_event_id: 'EVT-001',
            motorcycle_track_id: 2,
            pedestrian_track_id: 1,
            obstruction_track_id: 'BUS_03',
            warning_state: 'CRITICAL',
            peak_warning_state: 'CRITICAL',
            visibility_state: 'POTENTIALLY_RIDER_OCCLUDED',
            warning_reason_code: 'BLIND_SPOT_CRITICAL_CONFLICT',
            warning_reason: 'Bus obstructs rider line of sight during converging paths.',
            calibration_status: 'CALIBRATED',
            is_blind_spot: true,
            predicted_minimum_separation: null,
            time_to_closest_approach: 1.4,
            predicted_time_to_contact: null,
            track_reliability: 0.9,
            event_start_timestamp: 0.7,
            event_end_timestamp: 2.0,
            event_duration: 1.3,
            source_type: 'SIMULATION',
            thumbnail_url: null,
            state_transitions: [],
            created_at: '2026-12-18T18:00:00Z',
          },
        ],
      });
    });

    render(<RiskEventsPage onOpenSession={vi.fn()} />);

    await waitFor(() => {
      expect(
        screen.getByText(/No predicted conflict events match these filters/i),
      ).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Source filter'), {
      target: { value: 'SIMULATION' },
    });

    await waitFor(() => {
      expect(screen.getByText('EVT-001')).toBeInTheDocument();
    });
    expect(screen.getAllByText('Unavailable').length).toBeGreaterThanOrEqual(2);
  });
});
