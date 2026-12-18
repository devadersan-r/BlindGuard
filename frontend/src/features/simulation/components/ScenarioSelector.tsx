import { CheckCircle2, Columns2, ListChecks, Play, RotateCcw, XCircle } from 'lucide-react';
import type { ScenarioInfo, SimulationRun } from '../types/simulation';

interface ScenarioSelectorProps {
  scenarios: ScenarioInfo[];
  runs: SimulationRun[];
  selectedScenarioId: string;
  runningScenarioId: string | null;
  onRunScenario: (scenarioId: string) => void;
  onRunAll: () => void;
  onSelectRun: (run: SimulationRun, compare?: boolean) => void;
}

export function ScenarioSelector({
  scenarios,
  runs,
  selectedScenarioId,
  runningScenarioId,
  onRunScenario,
  onRunAll,
  onSelectRun,
}: ScenarioSelectorProps) {
  const latestByScenario = new Map<string, SimulationRun>();
  for (const r of runs) {
    if (!latestByScenario.has(r.scenario_identifier)) {
      latestByScenario.set(r.scenario_identifier, r);
    }
  }

  return (
    <section className="rounded-lg border border-slate-700/80 bg-[#101B2D] p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="flex items-center gap-2 text-sm font-semibold text-[#F1F5F9]">
            <ListChecks className="h-4 w-4 text-[#22D3EE]" />
            Deterministic Validation Scenarios ({scenarios.length})
          </h2>
          <p className="text-xs text-[#A4B4CA]">
            Executed live by BlindGuard&apos;s production Python occlusion, prediction, and warning engines.
          </p>
        </div>

        <button
          type="button"
          onClick={onRunAll}
          disabled={runningScenarioId !== null}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#22D3EE]/50 bg-[#22D3EE]/10 px-3 py-1.5 text-xs font-semibold text-[#22D3EE] transition hover:bg-[#22D3EE]/20 disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" />
          {runningScenarioId === 'all' ? 'Running all 10…' : 'Run All 10 Scenarios'}
        </button>
      </div>

      <div className="grid gap-2.5 md:grid-cols-2 xl:grid-cols-3">
        {scenarios.map((sc) => {
          const latest = latestByScenario.get(sc.scenario_id);
          const isSelected = sc.scenario_id === selectedScenarioId;
          const isRunning = runningScenarioId === sc.scenario_id || runningScenarioId === 'all';
          return (
            <div
              key={sc.scenario_id}
              className={`flex flex-col rounded-lg border p-3 transition ${
                isSelected
                  ? 'border-[#22D3EE]/70 bg-[#17243A]'
                  : 'border-slate-800 bg-[#080F1C]/60 hover:border-slate-600'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <h3 className="text-xs font-semibold leading-snug text-[#F1F5F9]">
                  {sc.title}
                </h3>
                {latest && (
                  <span
                    className={`inline-flex shrink-0 items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                      latest.result_status === 'PASS'
                        ? 'bg-teal-500/15 text-[#14B8A6]'
                        : 'bg-red-500/15 text-[#EF4444]'
                    }`}
                  >
                    {latest.result_status === 'PASS' ? (
                      <CheckCircle2 className="h-3 w-3" />
                    ) : (
                      <XCircle className="h-3 w-3" />
                    )}
                    {latest.result_status}
                  </span>
                )}
              </div>

              <p className="mt-1 text-[11px] leading-relaxed text-[#A4B4CA]">
                {sc.description}
              </p>

              <div className="mt-2 space-y-0.5 text-[11px]">
                <div className="text-slate-400">
                  <span className="font-medium text-slate-300">Expected:</span> {sc.expected_outcome}
                </div>
                {latest && (
                  <div className="flex flex-wrap gap-x-3 font-mono text-[10px] text-[#A4B4CA]">
                    <span>Duration: {sc.duration_s.toFixed(1)}s</span>
                    <span>Events: {latest.total_events}</span>
                    <span>Blind-spot: {latest.blind_spot_events}</span>
                  </div>
                )}
              </div>

              <div className="mt-3 flex flex-wrap gap-1.5 pt-1">
                <button
                  type="button"
                  disabled={isRunning}
                  onClick={() => onRunScenario(sc.scenario_id)}
                  className="inline-flex items-center gap-1 rounded bg-[#22D3EE] px-2.5 py-1 text-[11px] font-semibold text-[#080F1C] hover:bg-cyan-300 disabled:opacity-50"
                >
                  <Play className="h-3 w-3" />
                  {isRunning ? 'Running…' : 'Run scenario'}
                </button>
                {latest && (
                  <>
                    <button
                      type="button"
                      onClick={() => onSelectRun(latest, false)}
                      className="inline-flex items-center gap-1 rounded border border-slate-700 bg-[#101B2D] px-2 py-1 text-[11px] text-[#F1F5F9] hover:border-slate-500"
                    >
                      <RotateCcw className="h-3 w-3" />
                      Replay
                    </button>
                    <button
                      type="button"
                      onClick={() => onSelectRun(latest, true)}
                      className="inline-flex items-center gap-1 rounded border border-slate-700 bg-[#101B2D] px-2 py-1 text-[11px] text-[#A4B4CA] hover:border-slate-500 hover:text-[#F1F5F9]"
                    >
                      <Columns2 className="h-3 w-3" />
                      Compare
                    </button>
                  </>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
