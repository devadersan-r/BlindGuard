export type WarningState =
  | 'MONITORING'
  | 'CAUTION'
  | 'WARNING'
  | 'CRITICAL'
  | 'INSUFFICIENT_DATA';

export type VisibilityState =
  | 'VISIBLE'
  | 'POTENTIALLY_RIDER_OCCLUDED'
  | 'CAMERA_TRACK_LOST'
  | 'UNKNOWN';

export type PerspectiveMode =
  | 'roadside'
  | 'rider'
  | 'analysis'
  | 'compare';

export interface ScenarioInfo {
  scenario_id: string;
  title: string;
  description: string;
  expected_outcome: string;
  calibrated: boolean;
  duration_s: number;
  fps: number;
}

export interface SimulationRun {
  id: string;
  session_id: string | null;
  scenario_identifier: string;
  scenario_name: string;
  expected_behaviour: string;
  observed_behaviour: string;
  result_status: 'PASS' | 'FAIL';
  total_events: number;
  blind_spot_events: number;
  processing_duration_s: number;
  video_url: string | null;
  source_type: string;
  label: string;
  created_at: string;
}

export interface SimObject {
  track_id: number;
  class_name: string;
  person_role: string | null;
  associated_vehicle_track_id: number | null;
  position_m: [number, number];
  dimensions_m: { length_m: number; width_m: number };
  velocity_m_s: [number, number];
  speed_m_s: number | null;
  heading_deg: number;
  state: 'observed' | 'lost' | 'exited';
  is_estimated_position: boolean;
  observed_trail_m: [number, number][];
  estimated_trail_m: [number, number][];
  predicted_trajectory_m: [number, number][] | null;
  prediction_reliable: boolean;
}

export interface SimObstruction {
  obstruction_id: string;
  track_id: number | null;
  vehicle_class: string;
  position_xy: [number, number];
  position_units: string;
  stationary_duration_s: number;
  footprint_polygon: [number, number][];
  footprint_source: string;
  footprint_uncertain: boolean;
  tracking_reliability: number;
  last_observed_timestamp_s: number;
  state: string;
}

export interface SimVisibility {
  motorcycle_track_id: number;
  pedestrian_track_id: number;
  visibility_state: VisibilityState;
  obstruction_id: string | null;
  rider_pos_m: [number, number] | null;
  pedestrian_pos_m: [number, number] | null;
  intersection_point_m: [number, number] | null;
  blind_region_polygon_m: [number, number][] | null;
  explanation: string;
}

export interface SimWarning {
  motorcycle_track_id: number;
  pedestrian_track_id: number;
  timestamp_s: number;
  state: WarningState;
  is_blind_spot_warning: boolean;
  reason_code: string;
  explanation: string;
  obstruction_id: string | null;
  visibility_state: VisibilityState;
  calibration_status: string;
  predicted_time_to_contact_s: number | null;
  time_to_closest_approach_s: number | null;
  min_predicted_separation_m: number | null;
  track_reliability: number;
  conflict_location_m: [number, number] | null;
}

export interface SimFrame {
  frame_index: number;
  timestamp_s: number;
  calibration_status: string;
  active_warning_state: WarningState;
  top_explanation: string;
  top_warning: SimWarning | null;
  active_event_ids: string[];
  objects: SimObject[];
  obstructions: SimObstruction[];
  visibilities: SimVisibility[];
  warnings: SimWarning[];
}

export interface TimelineMarker {
  type: string;
  label: string;
  timestamp_s: number;
  frame_index: number;
}

export interface RoadGeometry {
  world_width_m: number;
  world_height_m: number;
  road_top_y_m: number;
  road_bottom_y_m: number;
  lane_divider_y_m: number;
  traffic_direction: string;
  bus_stop_bay: { x_min_m: number; x_max_m: number; y_min_m: number; y_max_m: number };
  zebra_crossing: { x_min_m: number; x_max_m: number; y_min_m: number; y_max_m: number };
}

export interface SimulationFramesPayload {
  schema_version: string;
  label: string;
  scenario_id: string;
  title: string;
  description: string;
  expected_outcome: string;
  coordinate_system: string;
  calibration_status: string;
  duration_s: number;
  fps: number;
  prediction_horizon_s: number;
  total_frames: number;
  road_geometry: RoadGeometry;
  timeline_markers: TimelineMarker[];
  events_summary: Array<Record<string, unknown>>;
  frames: SimFrame[];
}
