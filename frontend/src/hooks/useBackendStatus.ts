import { useEffect, useState } from 'react';
import { api } from '../services/apiClient';
import type { HealthResponse, SystemInfoResponse } from '../types/api';

export interface BackendStatusState {
  connected: boolean;
  checking: boolean;
  health: HealthResponse | null;
  systemInfo: SystemInfoResponse | null;
  activeJobs: number;
  error: string | null;
  refresh: () => void;
}

interface Snapshot {
  connected: boolean;
  checking: boolean;
  health: HealthResponse | null;
  systemInfo: SystemInfoResponse | null;
  activeJobs: number;
  error: string | null;
}

async function fetchBackendSnapshot(signal?: AbortSignal): Promise<Snapshot | null> {
  try {
    const [h, info, sessions] = await Promise.all([
      api.getHealth(signal),
      api.getSystemInfo(signal),
      api.listSessions({}, signal).catch(() => ({ total: 0, items: [] })),
    ]);
    if (signal?.aborted) return null;
    return {
      connected: h.status === 'ok',
      checking: false,
      health: h,
      systemInfo: info,
      activeJobs: sessions.items.filter(
        (s) =>
          s.processing_status === 'QUEUED' ||
          s.processing_status === 'INITIALIZING' ||
          s.processing_status === 'PROCESSING',
      ).length,
      error: null,
    };
  } catch (err) {
    if (signal?.aborted) return null;
    return {
      connected: false,
      checking: false,
      health: null,
      systemInfo: null,
      activeJobs: 0,
      error: err instanceof Error ? err.message : 'Backend unreachable',
    };
  }
}

export function useBackendStatus(pollIntervalMs = 15000): BackendStatusState {
  const [snapshot, setSnapshot] = useState<Snapshot>({
    connected: false,
    checking: true,
    health: null,
    systemInfo: null,
    activeJobs: 0,
    error: null,
  });
  const [refreshTick, setRefreshTick] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    let cancelled = false;
    void fetchBackendSnapshot(ctrl.signal).then((result) => {
      if (!cancelled && result) {
        setSnapshot(result);
      }
    });
    const id = window.setInterval(() => {
      void fetchBackendSnapshot().then((result) => {
        if (!cancelled && result) {
          setSnapshot(result);
        }
      });
    }, pollIntervalMs);
    return () => {
      cancelled = true;
      ctrl.abort();
      window.clearInterval(id);
    };
  }, [pollIntervalMs, refreshTick]);

  return {
    ...snapshot,
    refresh: () => {
      setSnapshot((prev) => ({ ...prev, checking: true }));
      setRefreshTick((t) => t + 1);
    },
  };
}
