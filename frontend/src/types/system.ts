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
