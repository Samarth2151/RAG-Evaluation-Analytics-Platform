import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";
import { GitCompareArrows, Play, RefreshCw } from "lucide-react";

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
import { useToast } from "../hooks/useToast";
import { comparisonsApi } from "../services/comparisons";
import { datasetsApi } from "../services/datasets";
import type {
  ExperimentConfiguration,
  ModelComparison,
  ModelComparisonListItem,
  ModelSelection
} from "../types/advanced";
import type { EvaluationDataset } from "../types/api";
import { evaluationMetricDefinitions, formatDate, metricValue } from "../utils/format";

interface ComparisonHome {
  datasets: EvaluationDataset[];
  comparisons: ModelComparisonListItem[];
}

const fieldClass =
  "w-full rounded-lg border border-line bg-ink/70 px-3 py-2.5 text-xs text-slate-200 outline-none placeholder:text-slate-600 focus:border-indigo-400/50";
const initialModels: ModelSelection[] = [
  { provider: "ollama", model_name: "" },
  { provider: "gemini", model_name: "" }
];
const defaultMetrics = evaluationMetricDefinitions.slice(0, 4).map(({ key }) => key);
const chartColors = ["#818cf8", "#38bdf8", "#34d399", "#fbbf24", "#fb7185"];

export default function ModelComparisonPage() {
  const { notify } = useToast();
  const loadHome = useCallback(async (): Promise<ComparisonHome> => {
    const [datasets, comparisons] = await Promise.all([
      datasetsApi.listAll(),
      comparisonsApi.listAll()
    ]);
    return { datasets, comparisons };
  }, []);
  const { data, loading, error, refresh } = useAsyncResource(loadHome);
  const [datasetId, setDatasetId] = useState("");
  const [models, setModels] = useState<ModelSelection[]>(initialModels);
  const [configuration, setConfiguration] = useState<ExperimentConfiguration>({
    metrics: defaultMetrics
  });
  const [running, setRunning] = useState(false);
  const [selectedId, setSelectedId] = useState("");

  useEffect(() => {
    if (data?.datasets.length && !data.datasets.some(({ id }) => id === datasetId)) {
      setDatasetId(data.datasets[0].id);
    }
    if (!data?.datasets.length) setDatasetId("");
    if (!selectedId && data?.comparisons.length) {
      setSelectedId(data.comparisons[0].id);
    }
  }, [data, datasetId, selectedId]);

  const loadSelected = useCallback(
    () => selectedId ? comparisonsApi.get(selectedId) : Promise.resolve(null),
    [selectedId]
  );
  const {
    data: selected,
    loading: detailLoading,
    error: detailError,
    refresh: refreshSelected
  } = useAsyncResource(loadSelected, [selectedId]);

  const chartData = useMemo(() => {
    if (!selected) return [];
    return evaluationMetricDefinitions.map(({ key, label }) => {
      const point: Record<string, string | number | null> = { metric: label };
      selected.results.forEach((result, index) => {
        point[`model${index}`] = result.summary
          ? metricValue(result.summary, key)
          : null;
      });
      return point;
    });
  }, [selected]);

  const runComparison = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!datasetId || running) return;
    if (!configuration.metrics.length) {
      notify("error", "Select at least one evaluation metric.");
      return;
    }
    setRunning(true);
    try {
      const comparison: ModelComparison = await comparisonsApi.run({
        dataset_id: datasetId,
        models: models.map((model) => ({ ...model, model_name: model.model_name.trim() })),
        configuration
      });
      setSelectedId(comparison.id);
      refresh();
      notify(
        comparison.status === "completed" ? "success" : "info",
        `Comparison finished with status: ${comparison.status}.`
      );
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Comparison could not be run.");
    } finally {
      setRunning(false);
    }
  };

  const datasets = data?.datasets ?? [];

  return (
    <>
      <PageHeader
        eyebrow="Compare real model runs"
        title="Model comparison"
        description="Run selected Ollama or Gemini models against one dataset with the same retrieval and judge configuration."
        actions={
          <Button onClick={refresh} aria-label="Refresh comparisons">
            <RefreshCw size={13} aria-hidden="true" /> Refresh
          </Button>
        }
      />

      <Panel
        className="mb-5"
        title="Configure a comparison"
        description="Each selected model receives a separate persisted evaluation run. Provider errors remain visible per model."
      >
        {loading ? (
          <LoadingState label="Loading datasets and comparisons..." />
        ) : error ? (
          <ErrorState message={error} onRetry={refresh} />
        ) : (
          <form onSubmit={(event) => void runComparison(event)} className="space-y-5 p-4 sm:p-5">
            {!datasets.length ? (
              <EmptyState
                icon={GitCompareArrows}
                title="Create a dataset first"
                description="Model comparisons use the same saved evaluation samples for every selected model."
                compact
              />
            ) : (
              <>
                <label className="block max-w-xl text-[11px] font-medium text-slate-300">
                  Evaluation dataset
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
                <ModelSelectionEditor models={models} onChange={setModels} />
                <EvaluationConfigurationFields
                  value={configuration}
                  onChange={setConfiguration}
                />
                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
                  <p className="max-w-2xl text-[10px] leading-relaxed text-slate-500">
                    Provider model discovery is not exposed by the current backend. The selected identifiers are verified by the real run; unavailable models produce failed results rather than fabricated scores.
                  </p>
                  <Button type="submit" variant="primary" loading={running}>
                    <Play size={13} aria-hidden="true" />
                    {running ? "Comparison running..." : "Run comparison"}
                  </Button>
                </div>
              </>
            )}
          </form>
        )}
      </Panel>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,0.8fr)_minmax(0,1.4fr)]">
        <Panel title="Comparison history" description="Persisted model comparisons">
          {loading ? (
            <LoadingState label="Loading comparison history..." />
          ) : error ? (
            <ErrorState message={error} onRetry={refresh} />
          ) : !data?.comparisons.length ? (
            <EmptyState
              icon={GitCompareArrows}
              title="No comparisons yet"
              description="Configure at least two models and run a comparison to see real persisted results."
              compact
            />
          ) : (
            <ul className="divide-y divide-line/80">
              {data.comparisons.map((comparison) => (
                <li key={comparison.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(comparison.id)}
                    className={`flex w-full items-start justify-between gap-3 px-4 py-3 text-left ${
                      selectedId === comparison.id ? "bg-indigo-500/[0.07]" : "hover:bg-white/[0.025]"
                    }`}
                  >
                    <span className="min-w-0">
                      <span className="block truncate text-xs font-medium text-slate-200">
                        {comparison.selected_models.map((model) => model.model_name).join(" vs ")}
                      </span>
                      <span className="mt-1 block text-[10px] text-slate-500">
                        {formatDate(comparison.created_at)}
                      </span>
                    </span>
                    <StatusBadge status={comparison.status} />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel
          title="Comparison results"
          description={selected ? `Dataset ${data?.datasets.find(({ id }) => id === selected.dataset_id)?.name ?? selected.dataset_id}` : "Select a saved comparison"}
          action={selected && <ReportDownloads resource="comparisons" id={selected.id} />}
        >
          {!selectedId ? (
            <EmptyState
              icon={GitCompareArrows}
              title="Select a comparison"
              description="Metric scores, latency and token usage will appear when available."
              compact
            />
          ) : detailLoading ? (
            <LoadingState label="Loading comparison results..." />
          ) : detailError ? (
            <ErrorState message={detailError} onRetry={refreshSelected} />
          ) : selected ? (
            <div className="space-y-4 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <StatusBadge status={selected.status} />
                  <span className="text-[10px] text-slate-500">
                    {selected.results.length} model results · {formatDate(selected.created_at)}
                  </span>
                </div>
                <Button onClick={refreshSelected} aria-label="Refresh comparison details">
                  <RefreshCw size={13} aria-hidden="true" />
                </Button>
              </div>
              {selected.results.length ? (
                <>
                  <div className="h-[280px] rounded-lg border border-line bg-white/[0.015] p-2 sm:p-4">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={chartData} margin={{ top: 8, right: 8, left: -20, bottom: 8 }}>
                        <CartesianGrid stroke="#1b263b" strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="metric" tick={{ fill: "#8793aa", fontSize: 9 }} axisLine={false} tickLine={false} />
                        <YAxis domain={[0, 1]} tick={{ fill: "#64748b", fontSize: 9 }} axisLine={false} tickLine={false} />
                        <Tooltip contentStyle={{ background: "#0d1527", border: "1px solid #26334a", borderRadius: 10, fontSize: 11 }} />
                        <Legend wrapperStyle={{ fontSize: 10, color: "#8793aa" }} />
                        {selected.results.map((result, index) => (
                          <Bar
                            key={result.id}
                            dataKey={`model${index}`}
                            name={`${result.model_provider} · ${result.model_name}`}
                            fill={chartColors[index % chartColors.length]}
                            radius={[4, 4, 0, 0]}
                            maxBarSize={24}
                          />
                        ))}
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <ModelResultsTable results={selected.results} />
                </>
              ) : (
                <EmptyState
                  icon={GitCompareArrows}
                  title="No model result records"
                  description="The comparison has not produced any model evaluations."
                  compact
                />
              )}
            </div>
          ) : null}
        </Panel>
      </div>
    </>
  );
}
