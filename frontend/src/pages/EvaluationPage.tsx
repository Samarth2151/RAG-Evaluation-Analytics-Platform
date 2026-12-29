import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { Boxes, ExternalLink, Play, RefreshCw } from "lucide-react";
import { Link } from "react-router-dom";

import EmptyState from "../components/EmptyState";
import ReportDownloads from "../components/advanced/ReportDownloads";
import PageHeader from "../components/PageHeader";
import Button from "../components/ui/Button";
import ErrorState from "../components/ui/ErrorState";
import LoadingState from "../components/ui/LoadingState";
import MetricScore from "../components/ui/MetricScore";
import Panel from "../components/ui/Panel";
import StatusBadge from "../components/ui/StatusBadge";
import { useAsyncResource } from "../hooks/useAsyncResource";
import { useJobStatus } from "../hooks/useJobStatus";
import { useOllamaModels } from "../hooks/useOllamaModels";
import { useToast } from "../hooks/useToast";
import { datasetsApi } from "../services/datasets";
import { evaluationsApi, type EvaluationRequest } from "../services/evaluations";
import type {
  EvaluationDataset,
  EvaluationMetric,
  EvaluationResult,
  EvaluationRun,
  EvaluationSummary
} from "../types/api";
import { evaluationMetricDefinitions, formatDate, metricValue } from "../utils/format";

interface EvaluationHomeData {
  datasets: EvaluationDataset[];
  runs: EvaluationRun[];
}
interface SelectedEvaluation {
  run: EvaluationRun;
  summary: EvaluationSummary;
  results: EvaluationResult[];
}

const metrics = evaluationMetricDefinitions;
const defaultMetrics = metrics.slice(0, 4).map(({ key }) => key);

export default function EvaluationPage() {
  const { notify } = useToast();
  const loadHome = useCallback(
    async (): Promise<EvaluationHomeData> => {
      const [datasets, runs] = await Promise.all([
        datasetsApi.listAll(),
        evaluationsApi.listAll()
      ]);
      return {
        datasets,
        runs: runs.sort(
          (left, right) =>
            new Date(right.created_at).getTime() - new Date(left.created_at).getTime()
        )
      };
    },
    []
  );
  const { data: home, loading, error, refresh } = useAsyncResource(loadHome);
  const [datasetId, setDatasetId] = useState("");
  const [selectedMetrics, setSelectedMetrics] = useState<EvaluationMetric[]>(defaultMetrics);
  const [judgeProvider, setJudgeProvider] = useState<"" | "ollama" | "gemini">("");
  const [judgeModel, setJudgeModel] = useState("");
  const [answerModel, setAnswerModel] = useState("");
  const [running, setRunning] = useState(false);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const { data: activeJob } = useJobStatus(activeJobId);
  const { availableModels, error: modelDiscoveryError } = useOllamaModels();

  useEffect(() => {
    if (!activeJobId || activeJob?.id !== activeJobId) return;
    if (activeJob.status === "pending" || activeJob.status === "running") return;
    if (activeJob.result?.resource_type === "evaluation") {
      setSelectedRunId(activeJob.result.resource_id);
      notify(
        activeJob.status === "failed" ? "error" : "success",
        `Evaluation job finished with status: ${activeJob.result.resource_status ?? activeJob.status}.`
      );
    } else if (activeJob.status === "failed") {
      notify("error", activeJob.error_message ?? "Evaluation job failed.");
    } else {
      notify("info", `Evaluation job ${activeJob.status}.`);
    }
    refresh();
    setActiveJobId(null);
  }, [activeJobId, activeJob, notify, refresh]);

  useEffect(() => {
    if (home?.datasets.length && !home.datasets.some((dataset) => dataset.id === datasetId)) {
      setDatasetId(home.datasets[0].id);
    }
    if (!home?.datasets.length) setDatasetId("");
    if (home?.runs.length && !home.runs.some((run) => run.id === selectedRunId)) {
      setSelectedRunId(home.runs[0].id);
    }
  }, [home, datasetId, selectedRunId]);

  const loadSelected = useCallback(async (): Promise<SelectedEvaluation | null> => {
    if (!selectedRunId) return null;
    const [run, summary, results] = await Promise.all([
      evaluationsApi.get(selectedRunId),
      evaluationsApi.summary(selectedRunId),
      evaluationsApi.resultsAll(selectedRunId)
    ]);
    return { run, summary, results };
  }, [selectedRunId]);
  const {
    data: selected,
    loading: detailLoading,
    error: detailError,
    refresh: refreshSelected
  } = useAsyncResource(loadSelected, [selectedRunId]);

  const toggleMetric = (metric: EvaluationMetric) => {
    setSelectedMetrics((current) =>
      current.includes(metric)
        ? current.filter((selectedMetric) => selectedMetric !== metric)
        : [...current, metric]
    );
  };

  const runEvaluation = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!datasetId || selectedMetrics.length === 0 || running) return;
    const request: EvaluationRequest = {
      dataset_id: datasetId,
      metrics: selectedMetrics,
      ...(answerModel.trim() ? { model: answerModel.trim() } : {}),
      ...(judgeProvider ? { evaluation_provider: judgeProvider } : {}),
      ...(judgeModel.trim() ? { evaluation_model: judgeModel.trim() } : {})
    };
    setRunning(true);
    try {
      const job = await evaluationsApi.queue(request);
      setActiveJobId(job.id);
      notify("info", "Evaluation queued. Progress and results will appear in background activity.");
      refresh();
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Evaluation could not be run.");
    } finally {
      setRunning(false);
    }
  };

  const datasetNameById = useMemo(
    () => new Map((home?.datasets ?? []).map((dataset) => [dataset.id, dataset.name])),
    [home?.datasets]
  );

  return (
    <>
      <PageHeader
        eyebrow="Measure quality"
        title="Evaluation"
        description="Run RAGAS and application-level metrics against a real dataset and inspect persisted per-sample results."
        actions={
          <Button onClick={refresh} aria-label="Refresh evaluations">
            <RefreshCw size={13} aria-hidden="true" /> Refresh
          </Button>
        }
      />

      <Panel
        className="mb-5"
        title="Run an evaluation"
        description="Evaluation runs execute in the background and persist progress and results."
      >
        {loading ? (
          <LoadingState label="Loading datasets..." />
        ) : error ? (
          <ErrorState message={error} onRetry={refresh} />
        ) : (
          <form onSubmit={(event) => void runEvaluation(event)} className="p-4 sm:p-5">
            {!home?.datasets.length ? (
              <div className="flex flex-col items-start gap-3 rounded-xl border border-line bg-white/[0.02] p-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <p className="text-xs font-medium text-slate-200">An evaluation dataset is required</p>
                  <p className="mt-1 text-[11px] text-slate-500">Add samples with questions and reference answers first.</p>
                </div>
                <Link to="/datasets" className="text-xs text-indigo-300 hover:text-indigo-200">
                  Manage datasets <ExternalLink size={12} className="ml-1 inline" />
                </Link>
              </div>
            ) : (
              <div className="grid gap-5 lg:grid-cols-[1.05fr_1fr]">
                <div className="space-y-4">
                  <label className="block">
                    <span className="mb-1.5 block text-[11px] font-medium text-slate-300">Dataset</span>
                    <select
                      value={datasetId}
                      onChange={(event) => setDatasetId(event.target.value)}
                      required
                      className={inputClass}
                    >
                      {home.datasets.map((dataset) => (
                        <option key={dataset.id} value={dataset.id}>
                          {dataset.name} · {dataset.sample_count} samples
                        </option>
                      ))}
                    </select>
                  </label>
                  <fieldset>
                    <legend className="mb-2 text-[11px] font-medium text-slate-300">Metrics to execute</legend>
                    <div className="grid gap-2 sm:grid-cols-2">
                      {metrics.map(({ key, label, description, kind }) => (
                        <label
                          key={key}
                          className="flex cursor-pointer items-center gap-2.5 rounded-lg border border-line bg-white/[0.02] px-3 py-2.5 text-xs text-slate-300 hover:bg-white/[0.04]"
                        >
                          <input
                            type="checkbox"
                            checked={selectedMetrics.includes(key)}
                            onChange={() => toggleMetric(key)}
                            className="accent-indigo-400"
                          />
                          <span title={description}>
                            {label} <span className="text-[9px] text-slate-600">· {kind}</span>
                          </span>
                        </label>
                      ))}
                    </div>
                  </fieldset>
                </div>

                <div className="space-y-3 rounded-xl border border-line bg-white/[0.02] p-4">
                  <h3 className="text-[11px] font-semibold text-slate-300">Optional model overrides</h3>
                  <label className="block">
                    <span className="mb-1 block text-[10px] text-slate-500">RAG answer model</span>
                    <input
                      value={answerModel}
                      onChange={(event) => setAnswerModel(event.target.value)}
                      list="evaluation-model-options"
                      placeholder="Use configured chat model"
                      className={inputClass}
                    />
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-[10px] text-slate-500">Evaluation judge provider</span>
                    <select
                      value={judgeProvider}
                      onChange={(event) => setJudgeProvider(event.target.value as "" | "ollama" | "gemini")}
                      className={inputClass}
                    >
                      <option value="">Use configured evaluation provider</option>
                      <option value="ollama">Ollama</option>
                      <option value="gemini">Google Gemini</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-[10px] text-slate-500">Evaluation judge model</span>
                    <input
                      value={judgeModel}
                      onChange={(event) => setJudgeModel(event.target.value)}
                      list={judgeProvider === "gemini" ? undefined : "evaluation-model-options"}
                      placeholder="Use configured evaluation model"
                      className={inputClass}
                    />
                  </label>
                  <datalist id="evaluation-model-options">
                    {availableModels.map((model) => (
                      <option key={model.name} value={model.name} />
                    ))}
                  </datalist>
                  <p role="status" className="text-[10px] text-slate-500">
                    {modelDiscoveryError
                      ? "Ollama discovery is unavailable; model identifiers can be entered manually."
                      : "Ollama suggestions are discovered automatically; model identifiers can still be entered manually."}
                  </p>
                </div>
              </div>
            )}
            {!!home?.datasets.length && (
              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
                <p className="text-[10px] leading-relaxed text-slate-600">
                  Scores not returned by the backend remain unavailable. The selected metrics run against each dataset question.
                </p>
                <Button
                  type="submit"
                  variant="primary"
                  loading={running}
                  disabled={selectedMetrics.length === 0}
                >
                  <Play size={13} aria-hidden="true" />
                  {running ? "Queuing evaluation..." : "Queue evaluation"}
                </Button>
              </div>
            )}
          </form>
        )}
      </Panel>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
        <Panel title="Evaluation history" description="Select a persisted run to inspect its scores and samples.">
          {loading ? (
            <LoadingState label="Loading evaluation history..." />
          ) : error ? (
            <ErrorState message={error} onRetry={refresh} />
          ) : !home?.runs.length ? (
            <EmptyState
              icon={Boxes}
              title="No evaluation runs yet"
              description="Run an evaluation to see its status and results here."
              compact
            />
          ) : (
            <div className="max-h-[520px] overflow-y-auto">
              <ul className="divide-y divide-line/80">
                {home.runs.map((run) => (
                  <li key={run.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedRunId(run.id)}
                      className={`flex w-full items-center justify-between gap-3 px-4 py-3.5 text-left transition ${
                        selectedRunId === run.id ? "bg-indigo-500/[0.07]" : "hover:bg-white/[0.02]"
                      }`}
                    >
                      <span className="min-w-0">
                        <span className="block truncate text-xs font-medium text-slate-200">
                          {datasetNameById.get(run.dataset_id) ?? "Dataset"}
                        </span>
                        <span className="mt-1 block truncate text-[10px] text-slate-500">
                          {run.model_provider} · {run.model_name} · {formatDate(run.created_at)}
                        </span>
                        <span className="mt-1 block text-[10px] text-slate-600">
                          {run.completed_samples}/{run.total_samples} samples
                        </span>
                      </span>
                      <StatusBadge status={run.status} />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </Panel>

        <Panel
          title="Run details"
          description={selected?.run ? `Judge ${selected.run.evaluator_provider} · ${selected.run.evaluator_model}` : "Summary and per-sample results"}
          action={
            selected && (
              <div className="flex flex-wrap items-center gap-2">
                <ReportDownloads resource="evaluations" id={selected.run.id} />
                <Button onClick={refreshSelected} aria-label="Refresh selected evaluation">
                  <RefreshCw size={13} aria-hidden="true" />
                </Button>
              </div>
            )
          }
        >
          {!selectedRunId ? (
            <EmptyState
              icon={Boxes}
              title="Select an evaluation"
              description="Run details and individual results will appear here."
              compact
            />
          ) : detailLoading ? (
            <LoadingState label="Loading run details..." />
          ) : detailError ? (
            <ErrorState message={detailError} onRetry={refreshSelected} />
          ) : selected ? (
            <div className="space-y-4 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <StatusBadge status={selected.summary.status} />
                  <span className="text-[10px] text-slate-500">
                    {selected.summary.completed_samples} completed · {selected.summary.failed_samples} failed · {selected.summary.total_samples} total
                  </span>
                </div>
                <span className="text-[10px] text-slate-600">
                  {selected.summary.average_execution_time == null
                    ? "Execution time unavailable"
                    : `Avg ${selected.summary.average_execution_time.toFixed(2)}s / sample`}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-2">
                {metrics.map(({ key, label, description, kind }) => (
                  <MetricScore
                    key={key}
                    label={`${label} · ${kind}`}
                    score={metricValue(selected.summary, key)}
                    description={description}
                  />
                ))}
              </div>
              {selected.run.error_message && (
                <p className="rounded-lg border border-rose-400/15 bg-rose-400/[0.04] p-3 text-xs text-rose-200">
                  {selected.run.error_message}
                </p>
              )}
              <div>
                <h3 className="mb-2 text-[11px] font-semibold text-slate-300">
                  Sample results · {selected.results.length}
                </h3>
                {selected.results.length === 0 ? (
                  <p className="rounded-lg border border-line p-3 text-xs text-slate-500">
                    The API has not returned individual results for this run.
                  </p>
                ) : (
                  <div className="max-h-[310px] space-y-2 overflow-y-auto">
                    {selected.results.map((result) => (
                      <details key={result.id} className="rounded-lg border border-line bg-ink/40">
                        <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-3 py-2.5">
                          <span className="line-clamp-1 text-[11px] text-slate-300">{result.question}</span>
                          <StatusBadge status={result.status} />
                        </summary>
                        <div className="space-y-3 border-t border-line px-3 py-3 text-xs">
                          {result.error_message && (
                            <p className="text-rose-200">{result.error_message}</p>
                          )}
                          <SampleText label="Generated answer" value={result.generated_answer} />
                          <SampleText label="Reference answer" value={result.reference_answer} />
                          <div>
                            <p className="mb-1 text-[10px] font-medium text-slate-500">Retrieved contexts ({result.retrieved_contexts.length})</p>
                            {result.retrieved_contexts.length ? (
                              <ul className="list-inside list-disc space-y-1 text-slate-400">
                                {result.retrieved_contexts.map((context, index) => (
                                  <li key={`${result.id}-${index}`} className="line-clamp-3">{context}</li>
                                ))}
                              </ul>
                            ) : <p className="text-slate-600">No retrieved contexts recorded.</p>}
                          </div>
                          <div className="flex flex-wrap gap-x-4 gap-y-1 text-[10px] text-slate-500">
                            {metrics.map(({ key, label }) => (
                              <span key={key}>{label}: {resultScore(result, key)}</span>
                            ))}
                            <span>Time: {result.execution_time == null ? "—" : `${result.execution_time.toFixed(2)}s`}</span>
                          </div>
                        </div>
                      </details>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ) : null}
        </Panel>
      </div>
    </>
  );
}

const inputClass =
  "mt-1 w-full rounded-lg border border-line bg-ink/70 px-3 py-2.5 text-xs text-slate-200 outline-none placeholder:text-slate-600 focus:border-indigo-400/50";

function SampleText({ label, value }: { label: string; value: string | null }) {
  return (
    <div>
      <p className="mb-1 text-[10px] font-medium text-slate-500">{label}</p>
      <p className="whitespace-pre-wrap leading-relaxed text-slate-400">{value || "Unavailable"}</p>
    </div>
  );
}

function resultScore(
  result: EvaluationResult,
  key: EvaluationMetric
): string {
  const score =
    key === "faithfulness"
      ? result.faithfulness_score
      : key === "answer_relevancy"
        ? result.answer_relevancy_score
        : key === "context_precision"
          ? result.context_precision_score
          : key === "context_recall"
          ? result.context_recall_score
          : key === "answer_correctness"
            ? result.answer_correctness_score
            : result.custom_metrics?.[key];
  return score == null ? "—" : score.toFixed(3);
}
