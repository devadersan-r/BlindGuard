import { useCallback, useEffect, useState } from 'react';
import {
  executeAllScenarios,
  executeScenario,
  getSimulationFrames,
  listScenarios,
  listSimulationRuns,
} from '../services/simulationApi';
import type {
  ScenarioInfo,
  SimulationFramesPayload,
  SimulationRun,
} from '../types/simulation';

export function useSimulationData() {
  const [scenarios, setScenarios] = useState<ScenarioInfo[]>([]);
  const [runs, setRuns] = useState<SimulationRun[]>([]);
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>('scenario_01_blind_spot_conflict');
  const [activeRun, setActiveRun] = useState<SimulationRun | null>(null);
  const [framesData, setFramesData] = useState<SimulationFramesPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [runningScenarioId, setRunningScenarioId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadRunFrames = useCallback(async (run: SimulationRun) => {
    setActiveRun(run);
    setSelectedScenarioId(run.scenario_identifier);
    setError(null);
    const payload = await getSimulationFrames(run.id);
    setFramesData(payload);
  }, []);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [scList, runList] = await Promise.all([listScenarios(), listSimulationRuns()]);
      setScenarios(scList);
      setRuns(runList);

      const preferred =
        runList.find((r) => r.scenario_identifier === 'scenario_01_blind_spot_conflict') ??
        runList[0];
      if (preferred) {
        try {
          await loadRunFrames(preferred);
        } catch {
          // Older run without frames.json — user can click Run scenario
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load simulations from backend.');
    } finally {
      setLoading(false);
    }
  }, [loadRunFrames]);

  useEffect(() => {
    let cancelled = false;
    void Promise.all([listScenarios(), listSimulationRuns()])
      .then(async ([scList, runList]) => {
        if (cancelled) return;
        setScenarios(scList);
        setRuns(runList);
        const preferred =
          runList.find((r) => r.scenario_identifier === 'scenario_01_blind_spot_conflict') ??
          runList[0];
        if (preferred) {
          try {
            const payload = await getSimulationFrames(preferred.id);
            if (!cancelled) {
              setActiveRun(preferred);
              setSelectedScenarioId(preferred.scenario_identifier);
              setFramesData(payload);
            }
          } catch {
            // Older run without frames.json — user can click Run scenario
          }
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Unable to load simulations from backend.');
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const runOne = useCallback(
    async (scenarioId: string) => {
      setRunningScenarioId(scenarioId);
      setSelectedScenarioId(scenarioId);
      setError(null);
      try {
        const run = await executeScenario(scenarioId, true);
        setRuns((prev) => [run, ...prev.filter((r) => r.id !== run.id)]);
        await loadRunFrames(run);
        return run;
      } catch (err) {
        setError(err instanceof Error ? err.message : `Failed to run ${scenarioId}.`);
        return null;
      } finally {
        setRunningScenarioId(null);
      }
    },
    [loadRunFrames],
  );

  const runAll = useCallback(async () => {
    setRunningScenarioId('all');
    setError(null);
    try {
      const newRuns = await executeAllScenarios(true);
      setRuns(newRuns.slice().reverse());
      const first =
        newRuns.find((r) => r.scenario_identifier === 'scenario_01_blind_spot_conflict') ??
        newRuns[0];
      if (first) await loadRunFrames(first);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to execute all scenarios.');
    } finally {
      setRunningScenarioId(null);
    }
  }, [loadRunFrames]);

  return {
    scenarios,
    runs,
    selectedScenarioId,
    setSelectedScenarioId,
    activeRun,
    framesData,
    loading,
    runningScenarioId,
    error,
    refresh,
    runOne,
    runAll,
    loadRunFrames,
  };
}
