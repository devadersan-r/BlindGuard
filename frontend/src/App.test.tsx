import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('BlindGuard Phase 5 Application Shell & Routing', () => {
  beforeEach(() => {
    window.history.pushState({}, '', '/');
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders AppShell navigation, live API status, and empty dashboard state', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/api/health')) {
        return jsonResponse({
          status: 'ok',
          service: 'BlindGuard',
          version: '0.4.0',
          environment: 'development',
          database_connected: true,
          timestamp_utc: '2026-12-18T17:30:00Z',
        });
      }
      if (url.endsWith('/api/system/info')) {
        return jsonResponse({
          application_name: 'BlindGuard',
          application_version: '0.4.0',
          environment: 'development',
          python_version: '3.11.15',
          pytorch_version: '2.14.1+cu130',
          cuda_available: true,
          cuda_version: '13.0',
          gpu_name: 'NVIDIA GeForce RTX 3050 6GB Laptop GPU',
          gpu_memory_total_mb: 6144,
          selected_device: 'cuda:0',
          device_reason: 'CUDA GPU detected and selected for inference',
          opencv_version: '5.1.0',
          os_platform: 'Windows',
          timestamp_utc: '2026-12-18T17:30:00Z',
          notice: 'Research and hackathon prototype only. Not a certified road safety system.',
        });
      }
      if (url.includes('/api/analytics/overview')) {
        return jsonResponse({
          source_filter: 'REAL_VIDEO',
          risk_metrics_status: 'NO_DATA',
          total_processed_videos: 0,
          total_analysis_sessions: 0,
          completed_sessions: 0,
          total_processed_frames: 0,
          total_detections: 0,
          unique_tracked_objects: 0,
          motorcycle_tracks: 0,
          pedestrian_candidates: 0,
          bus_tracks: 0,
          truck_tracks: 0,
          total_predicted_conflict_events: null,
          blind_spot_conflict_events: null,
          average_processing_fps: null,
          calibration_coverage: { calibrated_sessions: 0, uncalibrated_sessions: 0 },
          disclaimer: 'Research prototype only.',
        });
      }
      if (url.includes('/api/analytics/events')) {
        return jsonResponse({
          source_filter: 'REAL_VIDEO',
          total_events: 0,
          blind_spot_events: 0,
          severity_distribution: {},
          visibility_distribution: {},
          reason_code_distribution: {},
          tracking_uncertainty_events: 0,
        });
      }
      if (url.includes('/api/analytics/traffic')) {
        return jsonResponse({
          source_filter: 'REAL_VIDEO',
          detections_by_class: {},
          unique_tracks_by_class: {},
          person_association_breakdown: {},
        });
      }
      if (url.includes('/api/sessions')) {
        return jsonResponse({ total: 0, items: [] });
      }
      if (url.includes('/api/events')) {
        return jsonResponse({ total: 0, page: 1, page_size: 20, items: [] });
      }
      if (url.includes('/api/settings')) {
        return jsonResponse({
          model_name: 'yolo11s.pt',
          confidence_threshold: 0.25,
          imgsz: 640,
          device_preference: 'auto',
          output_video_mode: 'combined',
          prediction_horizon_s: 3.0,
          min_confirm_frames: 2,
          warning_ttc_s: 2.5,
          critical_ttc_s: 1.2,
          caution_tca_s: 3.0,
          motorcycle_radius_m: 1.0,
          pedestrian_radius_m: 0.45,
          safety_buffer_m: 0.5,
        });
      }
      return jsonResponse({ error: { message: 'Not mocked' } }, 404);
    });

    render(<App />);

    expect(screen.getByText('BlindGuard')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Monitoring Dashboard' })).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText('API Connected')).toBeInTheDocument();
    });
    expect(screen.getAllByText('cuda:0').length).toBeGreaterThan(0);

    // Navigate to Settings -> Open Full Diagnostics View
    fireEvent.click(screen.getAllByRole('button', { name: 'Settings' })[0]);
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Settings & Diagnostics' })).toBeInTheDocument();
    });
  });

  it('shows disconnected API status when backend is unreachable', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'));

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('API Disconnected')).toBeInTheDocument();
    });
  });
});
