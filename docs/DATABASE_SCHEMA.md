# BlindGuard SQLite Database Schema

SQLite database located at `data/blindguard.db` (excluded from Git via `.gitignore`).
Configured with `PRAGMA foreign_keys=ON`, `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=NORMAL`, and `PRAGMA busy_timeout=5000`.

All creation/completion timestamps are stored in **UTC**; all event/track timestamps are **video-relative seconds**.

## Tables

### `videos`
- `id` (PK, `VARCHAR(64)`), `original_filename`, `stored_filename` (UNIQUE, indexed), `file_size`, `format`, `resolution_width`, `resolution_height`, `source_fps`, `total_frames` (nullable), `duration_seconds` (nullable), `uploaded_at` (UTC, indexed), `processing_status` (indexed), `storage_reference`

### `calibrations`
- `id` (PK), `name`, `camera_identifier` (indexed), `source_width`, `source_height`, `image_points` (JSON), `ground_points` (JSON), `homography_matrix` (JSON), `reprojection_error`, `independent_validation_error` (nullable), `manual_obstructions` (JSON), `calibration_status`, `notes`, `created_at` (UTC, indexed)

### `analysis_sessions`
- `id` (PK), `video_id` (FK → `videos.id`, `ON DELETE SET NULL`, indexed), `source_type` (`REAL_VIDEO|SIMULATION|WEBCAM`, indexed), `source_name`, `model_name`, `inference_device`, `calibration_id` (FK → `calibrations.id`, `ON DELETE SET NULL`), `calibration_status` (indexed), `processing_status` (`QUEUED|INITIALIZING|PROCESSING|COMPLETED|FAILED|CANCELLED`, indexed), `created_at`, `started_at`, `completed_at`, `processed_frames`, `total_frames`, `progress_percentage`, `average_processing_fps`, `avg_inference_time_ms`, `peak_gpu_memory_mib`, `total_detections`, `unique_tracks`, `total_risk_events`, `blind_spot_events`, `output_video_reference`, `output_dir_reference`, `output_codec`, `browser_compatible_h264`, `encoding_note`, `failure_reason`, `configuration_snapshot` (JSON), `detections_by_class` (JSON), `confidence_distribution` (JSON)

### `tracked_objects`
- `id` (PK, autoincrement), `session_id` (FK → `analysis_sessions.id`, `ON DELETE CASCADE`, indexed), `tracking_id`, `object_class` (indexed), `first_seen_timestamp`, `last_seen_timestamp`, `observation_count`, `average_confidence`, `motion_summary` (JSON), `association_status`, `associated_vehicle_track_id`
- UNIQUE(`session_id`, `tracking_id`)

### `risk_events`
- `id` (PK), `session_id` (FK → `analysis_sessions.id`, `ON DELETE CASCADE`, indexed), `original_event_id`, `motorcycle_track_id`, `pedestrian_track_id`, `obstruction_track_id` (nullable), `warning_state` (indexed), `peak_warning_state` (indexed), `visibility_state` (indexed), `warning_reason_code`, `warning_reason`, `calibration_status` (indexed), `is_blind_spot` (indexed), `predicted_minimum_separation` (nullable — NEVER zeroed), `time_to_closest_approach` (nullable), `predicted_time_to_contact` (nullable), `track_reliability` (nullable), `event_start_timestamp` (indexed), `event_end_timestamp`, `event_duration`, `source_type` (indexed), `thumbnail_reference` (nullable), `state_transitions` (JSON), `created_at` (UTC, indexed)
- UNIQUE(`session_id`, `original_event_id`)

### `simulation_runs`
- `id` (PK), `session_id` (FK → `analysis_sessions.id`, `ON DELETE SET NULL`), `scenario_identifier` (indexed), `scenario_name`, `expected_behaviour`, `observed_behaviour`, `result_status` (`PASS|FAIL`, indexed), `total_events`, `blind_spot_events`, `processing_duration_s`, `generated_video_reference`, `summary_json` (JSON), `created_at` (UTC)

### `app_settings`
- `key` (PK), `value_json` (JSON), `updated_at` (UTC)
