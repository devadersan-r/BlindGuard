import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { RiskInformationPanel } from './RiskInformationPanel';
import type { SimFrame } from '../types/simulation';

describe('RiskInformationPanel', () => {
  it('displays Unavailable for null metrics and never says SAFE on monitoring', () => {
    const monitoringFrame: SimFrame = {
      frame_index: 10,
      timestamp_s: 1.0,
      calibration_status: 'CALIBRATED',
      active_warning_state: 'MONITORING',
      top_explanation: 'No qualifying predicted conflict.',
      top_warning: null,
      active_event_ids: [],
      objects: [],
      obstructions: [],
      visibilities: [],
      warnings: [],
    };

    render(
      <RiskInformationPanel
        scenarioTitle="Scenario 2"
        frame={monitoringFrame}
        predictionHorizonS={3.0}
        eventCount={0}
      />,
    );

    expect(screen.getByText('Monitoring')).toBeInTheDocument();
    expect(screen.queryByText(/SAFE/i)).not.toBeInTheDocument();
    expect(screen.getAllByText('Unavailable').length).toBeGreaterThanOrEqual(4);
  });

  it('shows Blind Spot badge and exact calculated TTC on blind-spot critical frame', () => {
    const criticalFrame: SimFrame = {
      frame_index: 16,
      timestamp_s: 1.6,
      calibration_status: 'CALIBRATED',
      active_warning_state: 'CRITICAL',
      top_explanation: 'Motorcycle #1 and pedestrian #2 overlap in 1.24s.',
      top_warning: {
        motorcycle_track_id: 1,
        pedestrian_track_id: 2,
        timestamp_s: 1.6,
        state: 'CRITICAL',
        is_blind_spot_warning: true,
        reason_code: 'BLIND_SPOT_CRITICAL_CONFLICT',
        explanation: 'Motorcycle #1 and pedestrian #2 overlap in 1.24s.',
        obstruction_id: 'obs_bus_3',
        visibility_state: 'POTENTIALLY_RIDER_OCCLUDED',
        calibration_status: 'CALIBRATED',
        predicted_time_to_contact_s: 1.24,
        time_to_closest_approach_s: 1.32,
        min_predicted_separation_m: 0.05,
        track_reliability: 0.95,
        conflict_location_m: [32.0, 11.2],
      },
      active_event_ids: ['evt_1'],
      objects: [],
      obstructions: [],
      visibilities: [],
      warnings: [],
    };

    render(
      <RiskInformationPanel
        scenarioTitle="Scenario 1"
        frame={criticalFrame}
        predictionHorizonS={3.0}
        eventCount={1}
      />,
    );

    expect(screen.getByText('Critical Conflict')).toBeInTheDocument();
    expect(screen.getByText('Blind Spot')).toBeInTheDocument();
    expect(screen.getByText('1.24 s')).toBeInTheDocument();
    expect(screen.getByText('0.05 m')).toBeInTheDocument();
    expect(screen.getByText('Potentially occluded')).toBeInTheDocument();
  });
});
