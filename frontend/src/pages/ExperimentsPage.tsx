import { useCallback, useEffect, useState, type FormEvent } from "react";
import { FlaskConical, Play, RefreshCw, Trash2 } from "lucide-react";

import EmptyState from "../components/EmptyState";
import EvaluationConfigurationFields from "../components/advanced/EvaluationConfigurationFields";
import ModelResultsTable from "../components/advanced/ModelResultsTable";
import ModelSelectionEditor from "../components/advanced/ModelSelectionEditor";
import ReportDownloads from "../components/advanced/ReportDownloads";
import PageHeader from "../components/PageHeader";
import Button from "../components/ui/Button";
import ErrorState from "../components/ui/ErrorState";
import LoadingState from "../components/ui/LoadingState";
import Panel from "../components/ui/Panel";
import StatusBadge from "../components/ui/StatusBadge";
import { useAsyncResource } from "../hooks/useAsyncResource";
import { useJobStatus } from "../hooks/useJobStatus";
import { useToast } from "../hooks/useToast";
import { datasetsApi } from "../services/datasets";
import { experimentsApi } from "../services/experiments";
import type {
  Experiment,
  ExperimentConfiguration,
  ExperimentListItem,
  ModelSelection
} from "../types/advanced";
import type { EvaluationDataset } from "../types/api";
import { formatDate, metricDefinitions } from "../utils/format";

interface ExperimentHome {
  datasets: EvaluationDataset[];
  experiments: ExperimentListItem[];
}

const fieldClass =
  "w-full rounded-lg border border-line bg-ink/70 px-3 py-2.5 text-xs text-slate-200 outline-none placeholder:text-slate-600 focus:border-indigo-400/50";
const initialModels: ModelSelection[] = [
  { provider: "ollama", model_name: "" },
  { provider: "gemini", model_name: "" }
];
const defaultMetrics = metricDefinitions.map(({ key }) => key);

export default function ExperimentsPage() {
  const { notify } = useToast();
  const loadHome = useCallback(async (): Promise<ExperimentHome> => {
    const [datasets, experiments] = await Promise.all([
      datasetsApi.listAll(),
      experimentsApi.listAll()
    ]);
    return { datasets, experiments };
  }, []);
  const { data, loading, error, refresh } = useAsyncResource(loadHome);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [datasetId, setDatasetId] = useState("");
  const [models, setModels] = useState<ModelSelection[]>(initialModels);
  const [configuration, setConfiguration] = useState<ExperimentConfiguration>({
    metrics: defaultMetrics
  });
  const [creating, setCreating] = useState(false);
  const [runningId, setRunningId] = useState("");
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState("");
  const [compareA, setCompareA] = useState("");
  const [compareB, setCompareB] = useState("");
  const [compared, setCompared] = useState<Experiment[] | null>(null);
  const [comparing, setComparing] = useState(false);
  const { data: activeJob } = useJobStatus(activeJobId);

  useEffect(() => {
    if (data?.datasets.length && !data.datasets.some(({ id }) => id === datasetId)) {
      setDatasetId(data.datasets[0].id);
    }
    if (!data?.datasets.length) setDatasetId("");
    if (!selectedId && data?.experiments.length) {
      setSelectedId(data.experiments[0].id);
    }
    const completed = data?.experiments.filter(({ status }) => status === "completed") ?? [];
    if (completed.length && !completed.some(({ id }) => id === compareA)) {
      setCompareA(completed[0].id);
    }
    if (completed.length > 1 && (!compareB || compareB === compareA || !completed.some(({ id }) => id === compareB))) {
      setCompareB(completed[1].id);
    }
  }, [data, datasetId, selectedId, compareA, compareB]);

  const loadSelected = useCallback(
    () => selectedId ? experimentsApi.get(selectedId) : Promise.resolve(null),
    [selectedId]
  );
  const {
    data: selected,
    loading: detailLoading,
    error: detailError,
    refresh: refreshSelected
  } = useAsyncResource(loadSelected, [selectedId]);

  useEffect(() => {
    if (!activeJobId || activeJob?.id !== activeJobId) return;
    if (activeJob.status === "pending" || activeJob.status === "running") return;
    if (activeJob.result?.resource_type === "experiment") {
      const resultId = activeJob.result.resource_id;
      setSelectedId(resultId);
      if (resultId === selectedId) refreshSelected();
      notify(
        activeJob.status === "failed" ? "error" : "success",
        `Experiment job finished with status: ${activeJob.result.resource_status ?? activeJob.status}.`
      );
    } else if (activeJob.status === "failed") {
      notify("error", activeJob.error_message ?? "Experiment job failed.");
    } else {
      notify("info", `Experiment job ${activeJob.status}.`);
    }
    refresh();
    setActiveJobId(null);
    setRunningId("");
  }, [activeJobId, activeJob, notify, refresh, refreshSelected, selectedId]);

  const createExperiment = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!datasetId || creating) return;
    if (!configuration.metrics.length) {
      notify("error", "Select at least one evaluation metric.");
      return;
    }
    setCreating(true);
    try {
      const experiment = await experimentsApi.create({
        name: name.trim(),
        description: description.trim() || null,
        dataset_id: datasetId,
        models: models.map((model) => ({ ...model, model_name: model.model_name.trim() })),
        configuration
      });
      setName("");
      setDescription("");
      setSelectedId(experiment.id);
      refresh();
      notify("success", "Experiment created.");
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Experiment could not be created.");
    } finally {
      setCreating(false);
    }
  };

  const runExperiment = async (id: string) => {
    if (runningId) return;
    setRunningId(id);
    try {
      const job = await experimentsApi.queueRun(id);
      setActiveJobId(job.id);
      refresh();
      notify("info", "Experiment queued. Progress and results will appear in background activity.");
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Experiment could not be run.");
    } finally {
      setRunningId("");
    }
  };

  const cancelExperiment = async (id: string) => {
    try {
      await experimentsApi.cancel(id);
      refresh();
      refreshSelected();
      notify("info", "Experiment cancelled before execution.");
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Experiment could not be cancelled.");
    }
  };

  const deleteExperiment = async (id: string) => {
    if (!window.confirm("Delete this experiment? Its saved evaluation runs will be retained.")) return;
    try {
      await experimentsApi.remove(id);
      if (selectedId === id) setSelectedId("");
      refresh();
      notify("success", "Experiment deleted.");
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Experiment could not be deleted.");
    }
  };

  const compareExperiments = async () => {
    if (!compareA || !compareB || compareA === compareB) {
      notify("error", "Choose two different completed experiments.");
      return;
    }
    setComparing(true);
    try {
      const results = await Promise.all([
        experimentsApi.get(compareA),
        experimentsApi.get(compareB)
      ]);
      if (results[0].dataset_id !== results[1].dataset_id) {
        notify("error", "Choose experiments that use the same dataset for an equivalent comparison.");
        setCompared(null);
        return;
      }
      setCompared(results);
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Experiment comparison failed.");
    } finally {
      setComparing(false);
    }
  };

  const datasets = data?.datasets ?? [];
  const completedExperiments = data?.experiments.filter(({ status }) => status === "completed") ?? [];

  return (
    <>
      <PageHeader
        eyebrow="Reusable evaluation plans"
        title="Experiments"
        description="Save model and evaluation configurations, run them in the background, and inspect persisted results."
        actions={
          <Button onClick={refresh} aria-label="Refresh experiments">
            <RefreshCw size={13} aria-hidden="true" /> Refresh
          </Button>
        }
      />

      <Panel
        className="mb-5"
        title="Create an experiment"
        description="Saved experiments retain the dataset, selected models and shared evaluation configuration."
      >
        {loading ? (
          <LoadingState label="Loading datasets..." />
        ) : error ? (
          <ErrorState message={error} onRetry={refresh} />
        ) : !datasets.length ? (
          <EmptyState
            icon={FlaskConical}
            title="An evaluation dataset is required"
            description="Create a dataset and add at least one sample before setting up an experiment."
            compact
          />
        ) : (
          <form onSubmit={(event) => void createExperiment(event)} className="space-y-5 p-4 sm:p-5">
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-[11px] font-medium text-slate-300">
                Experiment name
                <input
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  maxLength={255}
                  required
                  className={`mt-1.5 ${fieldClass}`}
                  placeholder="e.g. Retrieval configuration baseline"
                />
              </label>
              <label className="block text-[11px] font-medium text-slate-300">
                Dataset
                <select
                  value={datasetId}
                  onChange={(event) => setDatasetId(event.target.value)}
                  className={`mt-1.5 ${fieldClass}`}
                >
                  {datasets.map((dataset) => (
                    <option key={dataset.id} value={dataset.id}>
                      {dataset.name} · {dataset.sample_count} samples
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <label className="block text-[11px] font-medium text-slate-300">
              Description
              <textarea
                value={description}
                onChange={(event) => setDescription(event.target.value)}
                maxLength={4000}
                rows={2}
                className={`mt-1.5 ${fieldClass}`}
                placeholder="Optional context for this experiment"
              />
            </label>
            <ModelSelectionEditor models={models} onChange={setModels} />
            <EvaluationConfigurationFields value={configuration} onChange={setConfiguration} />
            <div className="flex justify-end border-t border-line pt-4">
              <Button type="submit" variant="primary" loading={creating}>
                <FlaskConical size={13} aria-hidden="true" />
                Save experiment
              </Button>
            </div>
          </form>
        )}
      </Panel>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,0.8fr)_minmax(0,1.4fr)]">
        <Panel title="Experiment history" description="Saved and executed experiment configurations">
          {loading ? (
            <LoadingState label="Loading experiment history..." />
          ) : error ? (
            <ErrorState message={error} onRetry={refresh} />
          ) : !data?.experiments.length ? (
            <EmptyState
              icon={FlaskConical}
              title="No experiments yet"
              description="Save an experiment to make its configuration reusable and results persistent."
              compact
            />
          ) : (
            <ul className="divide-y divide-line/80">
              {data.experiments.map((experiment) => (
                <li key={experiment.id}>
                  <div className={`flex items-center gap-2 px-3 py-3 ${selectedId === experiment.id ? "bg-indigo-500/[0.07]" : ""}`}>
                    <button
                      type="button"
                      onClick={() => setSelectedId(experiment.id)}
                      className="min-w-0 flex-1 text-left"
                    >
                      <span className="block truncate text-xs font-medium text-slate-200">{experiment.name}</span>
                      <span className="mt-1 block truncate text-[10px] text-slate-500">
                        {experiment.selected_models.map(({ model_name }) => model_name).join(" · ")}
                      </span>
                      <span className="mt-1 block text-[10px] text-slate-600">{formatDate(experiment.created_at)}</span>
                    </button>
                    <StatusBadge status={experiment.status} />
                    <button
                      type="button"
                      aria-label={`Delete ${experiment.name}`}
                      onClick={() => void deleteExperiment(experiment.id)}
                      className="rounded-md p-2 text-slate-600 hover:text-rose-300"
                    >
                      <Trash2 size={14} aria-hidden="true" />
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel
          title="Experiment details"
          description={selected?.name ?? "Select a saved experiment"}
          action={selected && selected.status !== "created" && (
            <ReportDownloads resource="experiments" id={selected.id} />
          )}
        >
          {!selectedId ? (
            <EmptyState
              icon={FlaskConical}
              title="Select an experiment"
              description="Configuration and persisted model results will appear here."
              compact
            />
          ) : detailLoading ? (
            <LoadingState label="Loading experiment details..." />
          ) : detailError ? (
            <ErrorState message={detailError} onRetry={refreshSelected} />
          ) : selected ? (
            <div className="space-y-4 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <StatusBadge status={selected.status} />
                  <span className="text-[10px] text-slate-500">
                    {selected.configuration.metrics.length} metrics · {selected.selected_models.length} models
                  </span>
                </div>
                <div className="flex flex-wrap gap-2">
                  {selected.status === "created" && (
                    <>
                      <Button
                        variant="danger"
                        onClick={() => void cancelExperiment(selected.id)}
                      >
                        Cancel
                      </Button>
                      <Button
                        variant="primary"
                        loading={runningId === selected.id || (activeJobId !== null && activeJob?.status !== "completed" && activeJob?.status !== "failed")}
                        disabled={runningId !== "" || activeJobId !== null}
                        onClick={() => void runExperiment(selected.id)}
                      >
                        <Play size={13} aria-hidden="true" />
                        Run experiment
                      </Button>
                    </>
                  )}
                  {selected.status === "running" && (
                    <p className="max-w-xs text-[10px] text-amber-200">
                      Experiment execution is a background job. A running provider request cannot be safely interrupted.
                    </p>
                  )}
                  <Button onClick={refreshSelected} aria-label="Refresh experiment details">
                    <RefreshCw size={13} aria-hidden="true" />
                  </Button>
                </div>
              </div>
              {selected.description && (
                <p className="text-xs leading-relaxed text-slate-400">{selected.description}</p>
              )}
              {selected.error_message && (
                <p className="rounded-lg border border-rose-400/15 bg-rose-400/[0.04] p-3 text-xs text-rose-200">
                  {selected.error_message}
                </p>
              )}
              {selected.results.length ? (
                <ModelResultsTable results={selected.results} />
              ) : (
                <EmptyState
                  icon={FlaskConical}
                  title="No execution results"
                  description={selected.status === "created" ? "Run this experiment to evaluate the selected models." : "No results were persisted for this experiment."}
                  compact
                />
              )}
            </div>
          ) : null}
        </Panel>
      </div>

      <Panel
        className="mt-5"
        title="Compare completed experiments"
        description="Only completed runs on the same dataset are compared; scores and unavailable values come from saved run summaries."
      >
        {completedExperiments.length < 2 ? (
          <EmptyState
            icon={FlaskConical}
            title="Two completed experiments are needed"
            description="Complete two experiments against the same dataset to compare their saved model metrics."
            compact
          />
        ) : (
          <div className="space-y-4 p-4">
            <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
              <ExperimentSelector
                label="Experiment A"
                experiments={completedExperiments}
                value={compareA}
                onChange={setCompareA}
              />
              <ExperimentSelector
                label="Experiment B"
                experiments={completedExperiments}
                value={compareB}
                onChange={setCompareB}
              />
              <Button loading={comparing} onClick={() => void compareExperiments()} className="self-end">
                Compare
              </Button>
            </div>
            {compared && (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[760px] text-left">
                  <thead className="text-[10px] uppercase tracking-wider text-slate-600">
                    <tr>
                      <th className="py-2 font-medium">Experiment · model</th>
                      {metricDefinitions.map(({ key, label }) => (
                        <th key={key} className="px-2 py-2 font-medium">{label}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line/80">
                    {compared.flatMap((experiment) =>
                      experiment.results.map((result) => (
                        <tr key={`${experiment.id}-${result.id}`} className="text-xs">
                          <td className="py-3 pr-3 text-slate-300">
                            {experiment.name} · {result.model_provider}/{result.model_name}
                          </td>
                          {metricDefinitions.map(({ key }) => (
                            <td key={key} className="px-2 py-3 text-slate-400">
                              {result.summary ? scoreFor(result.summary, key) : "Unavailable"}
                            </td>
                          ))}
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </Panel>
    </>
  );
}

function ExperimentSelector({
  label,
  experiments,
  value,
  onChange
}: {
  label: string;
  experiments: ExperimentListItem[];
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="block text-[10px] font-medium text-slate-400">
      {label}
      <select value={value} onChange={(event) => onChange(event.target.value)} className={`mt-1.5 ${fieldClass}`}>
        {experiments.map((experiment) => (
          <option key={experiment.id} value={experiment.id}>{experiment.name}</option>
        ))}
      </select>
    </label>
  );
}

function scoreFor(
  summary: NonNullable<Experiment["results"][number]["summary"]>,
  metric: (typeof metricDefinitions)[number]["key"]
): string {
  const value =
    metric === "faithfulness"
      ? summary.average_faithfulness
      : metric === "answer_relevancy"
        ? summary.average_answer_relevancy
        : metric === "context_precision"
          ? summary.average_context_precision
          : summary.average_context_recall;
  return value == null ? "Unavailable" : value.toFixed(3);
}
