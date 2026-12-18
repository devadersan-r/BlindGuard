import { API_BASE_URL } from '../../../services/api';
import type {
  ScenarioInfo,
  SimulationFramesPayload,
  SimulationRun,
} from '../types/simulation';

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: { Accept: 'application/json', ...(init?.headers || {}) },
  });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status} ${res.statusText} (${path})`);
  }
  return (await res.json()) as T;
}

export function listScenarios(): Promise<ScenarioInfo[]> {
  return fetchJson<ScenarioInfo[]>('/api/simulations');
}

export function listSimulationRuns(): Promise<SimulationRun[]> {
  return fetchJson<SimulationRun[]>('/api/simulations/runs');
}

export function executeScenario(scenarioId: string, saveVideo = true): Promise<SimulationRun> {
  return fetchJson<SimulationRun>(
    `/api/simulations/${encodeURIComponent(scenarioId)}/run?save_video=${saveVideo}`,
    { method: 'POST' },
  );
}

export function executeAllScenarios(saveVideo = true): Promise<SimulationRun[]> {
  return fetchJson<SimulationRun[]>(
    `/api/simulations/run-all?save_video=${saveVideo}`,
    { method: 'POST' },
  );
}

export function getSimulationFrames(runId: string): Promise<SimulationFramesPayload> {
  return fetchJson<SimulationFramesPayload>(
    `/api/simulations/runs/${encodeURIComponent(runId)}/frames`,
  );
}
