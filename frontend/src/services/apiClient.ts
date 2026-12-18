import type {
  AnalyticsEvents,
  AnalyticsOverview,
  AnalyticsPerformance,
  AnalyticsTimeline,
  AnalyticsTraffic,
  CalibrationCreateRequest,
  CalibrationItem,
  CalibrationValidationResponse,
  HealthResponse,
  RiskEventItem,
  RiskEventListResponse,
  SessionExportPayload,
  SessionItem,
  SessionListResponse,
  SessionProgress,
  SessionStartRequest,
  SettingsPayload,
  SourceFilter,
  SystemInfoResponse,
  TrackedObjectItem,
  VideoItem,
  VideoListResponse,
} from '../types/api';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || 'http://127.0.0.1:8000';

export function buildWsUrl(path: string): string {
  const base = API_BASE_URL.replace(/^http/i, 'ws');
  return `${base}${path}`;
}

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code = 'API_ERROR') {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      Accept: 'application/json',
      ...(init?.body && !(init.body instanceof FormData)
        ? { 'Content-Type': 'application/json' }
        : {}),
      ...(init?.headers || {}),
    },
  });

  if (!res.ok) {
    let message = `HTTP ${res.status} ${res.statusText}`;
    let code = 'HTTP_ERROR';
    try {
      const payload = (await res.json()) as {
        error?: { code?: string; message?: string };
        detail?: string;
      };
      if (payload.error?.message) {
        message = payload.error.message;
        code = payload.error.code || code;
      } else if (typeof payload.detail === 'string') {
        message = payload.detail;
      }
    } catch {
      // Keep HTTP status message
    }
    throw new ApiError(message, res.status, code);
  }
  return (await res.json()) as T;
}

function buildQuery(params: Record<string, string | number | boolean | null | undefined>): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') {
      qs.set(k, String(v));
    }
  }
  const str = qs.toString();
  return str ? `?${str}` : '';
}

export const api = {
  // System
  getHealth: (signal?: AbortSignal) => request<HealthResponse>('/api/health', { signal }),
  getSystemInfo: (signal?: AbortSignal) => request<SystemInfoResponse>('/api/system/info', { signal }),

  // Videos
  listVideos: (signal?: AbortSignal) => request<VideoListResponse>('/api/videos', { signal }),
  getVideo: (videoId: string, signal?: AbortSignal) =>
    request<VideoItem>(`/api/videos/${encodeURIComponent(videoId)}`, { signal }),
  deleteVideo: (videoId: string) =>
    request<{ deleted_video_id: string }>(`/api/videos/${encodeURIComponent(videoId)}`, {
      method: 'DELETE',
    }),
  uploadVideoWithProgress: (
    file: File,
    onProgress?: (pct: number) => void,
  ): Promise<VideoItem> =>
    new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', `${API_BASE_URL}/api/videos/upload`);
      xhr.upload.onprogress = (ev) => {
        if (ev.lengthComputable && onProgress) {
          onProgress(Math.round((ev.loaded / ev.total) * 100));
        }
      };
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(JSON.parse(xhr.responseText) as VideoItem);
        } else {
          let message = `Upload failed (HTTP ${xhr.status})`;
          try {
            const parsed = JSON.parse(xhr.responseText) as { error?: { message?: string } };
            if (parsed.error?.message) message = parsed.error.message;
          } catch {
            // ignore
          }
          reject(new ApiError(message, xhr.status, 'UPLOAD_ERROR'));
        }
      };
      xhr.onerror = () => reject(new ApiError('Network error during video upload.', 0, 'NETWORK_ERROR'));
      const form = new FormData();
      form.append('file', file);
      xhr.send(form);
    }),

  // Sessions
  startSession: (payload: SessionStartRequest) =>
    request<SessionItem>('/api/sessions/start', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  listSessions: (
    params: { source_type?: string; status?: string } = {},
    signal?: AbortSignal,
  ) => request<SessionListResponse>(`/api/sessions${buildQuery(params)}`, { signal }),
  getSession: (sessionId: string, signal?: AbortSignal) =>
    request<SessionItem>(`/api/sessions/${encodeURIComponent(sessionId)}`, { signal }),
  getSessionProgress: (sessionId: string, signal?: AbortSignal) =>
    request<SessionProgress>(`/api/sessions/${encodeURIComponent(sessionId)}/progress`, {
      signal,
    }),
  cancelSession: (sessionId: string) =>
    request<SessionItem>(`/api/sessions/${encodeURIComponent(sessionId)}/cancel`, {
      method: 'POST',
    }),
  getSessionResults: (sessionId: string, signal?: AbortSignal) =>
    request<SessionExportPayload>(`/api/sessions/${encodeURIComponent(sessionId)}/results`, {
      signal,
    }),
  getSessionTracks: (sessionId: string, signal?: AbortSignal) =>
    request<TrackedObjectItem[]>(`/api/sessions/${encodeURIComponent(sessionId)}/tracks`, {
      signal,
    }),
  getSessionEvents: (sessionId: string, signal?: AbortSignal) =>
    request<RiskEventItem[]>(`/api/sessions/${encodeURIComponent(sessionId)}/events`, {
      signal,
    }),

  // Events
  listEvents: (
    params: {
      session_id?: string;
      severity?: string;
      blind_spot?: boolean | null;
      calibration_status?: string;
      source_type?: SourceFilter;
      start_time_s?: number;
      end_time_s?: number;
      page?: number;
      page_size?: number;
      sort_by?: string;
      sort_order?: 'asc' | 'desc';
    } = {},
    signal?: AbortSignal,
  ) => request<RiskEventListResponse>(`/api/events${buildQuery(params)}`, { signal }),
  getEvent: (eventId: string, signal?: AbortSignal) =>
    request<RiskEventItem>(`/api/events/${encodeURIComponent(eventId)}`, { signal }),

  // Analytics
  getAnalyticsOverview: (sourceType: SourceFilter = 'REAL_VIDEO', signal?: AbortSignal) =>
    request<AnalyticsOverview>(`/api/analytics/overview${buildQuery({ source_type: sourceType })}`, {
      signal,
    }),
  getAnalyticsEvents: (sourceType: SourceFilter = 'REAL_VIDEO', signal?: AbortSignal) =>
    request<AnalyticsEvents>(`/api/analytics/events${buildQuery({ source_type: sourceType })}`, {
      signal,
    }),
  getAnalyticsTraffic: (sourceType: SourceFilter = 'REAL_VIDEO', signal?: AbortSignal) =>
    request<AnalyticsTraffic>(`/api/analytics/traffic${buildQuery({ source_type: sourceType })}`, {
      signal,
    }),
  getAnalyticsPerformance: (sourceType: SourceFilter = 'REAL_VIDEO', signal?: AbortSignal) =>
    request<AnalyticsPerformance>(
      `/api/analytics/performance${buildQuery({ source_type: sourceType })}`,
      { signal },
    ),
  getAnalyticsTimeline: (
    sourceType: SourceFilter = 'REAL_VIDEO',
    bucketSeconds = 1.0,
    signal?: AbortSignal,
  ) =>
    request<AnalyticsTimeline>(
      `/api/analytics/timeline${buildQuery({ source_type: sourceType, bucket_seconds: bucketSeconds })}`,
      { signal },
    ),

  // Calibrations
  listCalibrations: (signal?: AbortSignal) =>
    request<CalibrationItem[]>('/api/calibrations', { signal }),
  createCalibration: (payload: CalibrationCreateRequest) =>
    request<CalibrationItem>('/api/calibrations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  validateCalibration: (calibrationId: string, videoId?: string) =>
    request<CalibrationValidationResponse>(
      `/api/calibrations/${encodeURIComponent(calibrationId)}/validate`,
      {
        method: 'POST',
        body: JSON.stringify({ video_id: videoId ?? null }),
      },
    ),
  deleteCalibration: (calibrationId: string) =>
    request<{ deleted_calibration_id: string }>(
      `/api/calibrations/${encodeURIComponent(calibrationId)}`,
      { method: 'DELETE' },
    ),

  // Settings
  getSettings: (signal?: AbortSignal) => request<SettingsPayload>('/api/settings', { signal }),
  updateSettings: (payload: SettingsPayload) =>
    request<SettingsPayload>('/api/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  // Export URLs
  exportUrls: (sessionId: string) => ({
    json: `${API_BASE_URL}/api/sessions/${encodeURIComponent(sessionId)}/export/json`,
    csv: `${API_BASE_URL}/api/sessions/${encodeURIComponent(sessionId)}/export/csv`,
    video: `${API_BASE_URL}/api/sessions/${encodeURIComponent(sessionId)}/export/video`,
    report: `${API_BASE_URL}/api/sessions/${encodeURIComponent(sessionId)}/export/report`,
  }),
};
