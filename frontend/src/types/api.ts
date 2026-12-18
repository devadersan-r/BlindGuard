/**
 * Complete TypeScript contracts matching docs/openapi.json (BlindGuard Backend v0.4.0).
 * No invented fields; nullable measurements stay explicitly nullable.
 */

export type SourceType = 'REAL_VIDEO' | 'SIMULATION' | 'WEBCAM';
export type SourceFilter = SourceType | 'ALL';
export type ProcessingStatus =
  | 'QUEUED'
  | 'INITIALIZING'
  | 'PROCESSING'
  | 'COMPLETED'
  | 'FAILED'
  | 'CANCELLED';

export type WarningState =
  | 'MONITORING'
  | 'CAUTION'
  | 'WARNING'
  | 'CRITICAL'
  | 'INSUFFICIENT_DATA';

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  database_connected: boolean;
  timestamp_utc: string;
}

export interface SystemInfoResponse {
  application_name: string;
  application_version: string;
  environment: string;
  python_version: string;
  pytorch_version: string | null;
  cuda_available: boolean;
  cuda_version: string | null;
  gpu_name: string | null;
  gpu_memory_total_mb: number | null;
  selected_device: string;
  device_reason: string;
  opencv_version: string | null;
  os_platform: string;
  timestamp_utc: string;
  notice: string;
}

export interface VideoItem {
  id: string;
  original_filename: string;
  file_size: number;
  format: string;
  resolution_width: number;
  resolution_height: number;
  source_fps: number;
  total_frames: number | null;
  duration_seconds: number | null;
  uploaded_at: string;
  processing_status: string;
  stream_url: string;
  reference_frame_url: string;
}

export interface VideoListResponse {
  total: number;
  items: VideoItem[];
}

export interface SessionStartRequest {
  video_id: string;
  model_name: 'yolo11n.pt' | 'yolo11s.pt';
  calibration_id?: string | null;
  imgsz: number;
  confidence_threshold: number;
  device_preference: 'auto' | 'cuda' | 'cpu';
  output_video_mode: 'combined' | 'detection_only' | 'both';
  prediction_horizon_s: number;
  max_frames?: number | null;
}

export interface SessionItem {
  id: string;
  video_id: string | null;
  source_type: SourceType;
  source_name: string;
  model_name: string;
  inference_device: string;
  calibration_id: string | null;
  calibration_status: string;
  processing_status: ProcessingStatus;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  processed_frames: number;
  total_frames: number | null;
  progress_percentage: number;
  average_processing_fps: number | null;
  avg_inference_time_ms: number | null;
  peak_gpu_memory_mib: number | null;
  total_detections: number;
  unique_tracks: number;
  total_risk_events: number;
  blind_spot_events: number;
  output_codec: string | null;
  browser_compatible_h264: boolean;
  encoding_note: string | null;
  failure_reason: string | null;
  configuration_snapshot: Record<string, unknown>;
  video_url: string | null;
}

export interface SessionListResponse {
  total: number;
  items: SessionItem[];
}

export interface SessionProgress {
  session_id: string;
  processing_status: ProcessingStatus;
  processed_frames: number;
  total_frames: number | null;
  progress_percentage: number;
  processing_fps: number | null;
  eta_seconds: number | null;
  failure_reason: string | null;
}

export interface TrackedObjectItem {
  id: number;
  session_id: string;
  tracking_id: number;
  object_class: string;
  first_seen_timestamp: number;
  last_seen_timestamp: number;
  observation_count: number;
  average_confidence: number | null;
  motion_summary: Record<string, unknown>;
  association_status: string | null;
  associated_vehicle_track_id: number | null;
}

export interface RiskEventItem {
  id: string;
  session_id: string;
  original_event_id: string;
  motorcycle_track_id: number;
  pedestrian_track_id: number;
  obstruction_track_id: string | null;
  warning_state: string;
  peak_warning_state: string;
  visibility_state: string;
  warning_reason_code: string;
  warning_reason: string;
  calibration_status: string;
  is_blind_spot: boolean;
  predicted_minimum_separation: number | null;
  time_to_closest_approach: number | null;
  predicted_time_to_contact: number | null;
  track_reliability: number | null;
  event_start_timestamp: number;
  event_end_timestamp: number;
  event_duration: number;
  source_type: SourceType;
  thumbnail_url: string | null;
  state_transitions: Array<{
    timestamp_s: number;
    from: string;
    to: string;
    reason_code: string;
  }>;
  created_at: string;
}

export interface RiskEventListResponse {
  total: number;
  page: number;
  page_size: number;
  items: RiskEventItem[];
}

export interface AnalyticsOverview {
  source_filter: string;
  risk_metrics_status: 'AVAILABLE' | 'INSUFFICIENT_DATA_UNCALIBRATED' | 'NO_DATA';
  total_processed_videos: number;
  total_analysis_sessions: number;
  completed_sessions: number;
  total_processed_frames: number;
  total_detections: number;
  unique_tracked_objects: number;
  motorcycle_tracks: number;
  pedestrian_candidates: number;
  bus_tracks: number;
  truck_tracks: number;
  total_predicted_conflict_events: number | null;
  blind_spot_conflict_events: number | null;
  average_processing_fps: number | null;
  calibration_coverage: {
    calibrated_sessions: number;
    uncalibrated_sessions: number;
  };
  disclaimer: string;
}

export interface AnalyticsEvents {
  source_filter: string;
  total_events: number;
  blind_spot_events: number;
  severity_distribution: Record<string, number>;
  visibility_distribution: Record<string, number>;
  reason_code_distribution: Record<string, number>;
  tracking_uncertainty_events: number;
}

export interface AnalyticsTraffic {
  source_filter: string;
  detections_by_class: Record<string, number>;
  unique_tracks_by_class: Record<string, number>;
  person_association_breakdown: Record<string, number>;
}

export interface AnalyticsPerformance {
  source_filter: string;
  model_distribution: Record<string, number>;
  device_distribution: Record<string, number>;
  sessions: Array<{
    session_id: string;
    model_name: string;
    device: string;
    frames_processed: number;
    average_processing_fps: number | null;
    avg_inference_time_ms: number | null;
    peak_gpu_memory_mib: number | null;
  }>;
}

export interface AnalyticsTimeline {
  source_filter: string;
  bucket_seconds: number;
  timeline: Array<{
    window_start_s: number;
    window_end_s: number;
    event_count: number;
    blind_spot_count: number;
  }>;
}

export interface CalibrationItem {
  id: string;
  name: string;
  camera_identifier: string;
  source_width: number;
  source_height: number;
  image_points: number[][];
  ground_points: number[][];
  homography_matrix: number[][];
  reprojection_error: number;
  independent_validation_error: number | null;
  manual_obstructions: Array<Record<string, unknown>>;
  calibration_status: string;
  notes: string;
  created_at: string;
}

export interface CalibrationCreateRequest {
  name: string;
  camera_identifier: string;
  source_width: number;
  source_height: number;
  image_points: Array<[number, number]>;
  ground_points: Array<[number, number]>;
  validation_image_points?: Array<[number, number]> | null;
  validation_ground_points?: Array<[number, number]> | null;
  manual_obstructions?: Array<Record<string, unknown>>;
  max_rmse_m?: number;
  notes?: string;
}

export interface CalibrationValidationResponse {
  calibration_id: string;
  is_valid: boolean;
  compatible: boolean;
  expected_resolution: [number, number];
  checked_resolution: [number, number] | null;
  reprojection_error_m: number;
  independent_validation_error_m: number | null;
  warnings: string[];
}

export interface SettingsPayload {
  model_name: 'yolo11n.pt' | 'yolo11s.pt';
  confidence_threshold: number;
  imgsz: number;
  device_preference: 'auto' | 'cuda' | 'cpu';
  output_video_mode: 'combined' | 'detection_only' | 'both';
  prediction_horizon_s: number;
  min_confirm_frames: number;
  warning_ttc_s: number;
  critical_ttc_s: number;
  caution_tca_s: number;
  motorcycle_radius_m: number;
  pedestrian_radius_m: number;
  safety_buffer_m: number;
  updated_at?: string | null;
}

export interface WsMessage {
  type:
    | 'SESSION_STARTED'
    | 'PROCESSING_PROGRESS'
    | 'DETECTION_UPDATE'
    | 'RISK_EVENT'
    | 'WARNING_STATE_CHANGED'
    | 'SESSION_COMPLETED'
    | 'SESSION_FAILED'
    | 'SESSION_CANCELLED';
  session_id: string;
  timestamp: string;
  source_type: string;
  payload: Record<string, unknown>;
}

export interface SessionExportPayload {
  session: Record<string, unknown>;
  tracks: Array<Record<string, unknown>>;
  risk_events: Array<Record<string, unknown>>;
  limitations: string[];
}
