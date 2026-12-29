import { useCallback, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";
import { BarChart3, FlaskConical, Gauge, TrendingUp } from "lucide-react";

import EmptyState from "../components/EmptyState";
import PageHeader from "../components/PageHeader";
import ErrorState from "../components/ui/ErrorState";
import LoadingState from "../components/ui/LoadingState";
import Panel from "../components/ui/Panel";
import StatusBadge from "../components/ui/StatusBadge";
import { useAsyncResource } from "../hooks/useAsyncResource";
import { analyticsApi } from "../services/analytics";
import { experimentsApi } from "../services/experiments";
import type {
  AnalyticsOverview,
  DatasetAnalytics,
  EvaluationTrend,
  ExperimentListItem,
  ModelAnalytics,
  PerformanceAnalytics
} from "../types/advanced";
import { formatDate, metricDefinitions } from "../utils/format";

interface AnalyticsData {
  overview: AnalyticsOverview;
  trends: EvaluationTrend[];
  trendTotal: number;
  models: ModelAnalytics[];
  datasets: DatasetAnalytics[];
  performance: PerformanceAnalytics;
  experiments: ExperimentListItem[];
}

const chartColors = ["#818cf8", "#38bdf8", "#34d399", "#fbbf24", "#fb7185"];
const chartStyle = {
  contentStyle: {
    background: "#0d1527",
    border: "1px solid #26334a",
    borderRadius: 10,
    fontSize: 11
  }
};

export default function AnalyticsPage() {
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const loadAnalytics = useCallback(async (): Promise<AnalyticsData> => {
    const filters = {
      ...(startDate ? { start_date: startDate } : {}),
      ...(endDate ? { end_date: endDate } : {})
    };
    const [overview, trends, models, datasets, performance, experiments] =
      await Promise.all([
        analyticsApi.overview(),
        analyticsApi.trends(filters),
        analyticsApi.models(filters),
        analyticsApi.datasets(filters),
        analyticsApi.performance(filters),
        experimentsApi.listAll()
      ]);
    return {
      overview,
      trends: trends.items,
      trendTotal: trends.total,
      models: models.items,
      datasets: datasets.items,
      performance,
      experiments
    };
  }, [startDate, endDate]);
  const { data, loading, error, refresh } = useAsyncResource(loadAnalytics);

  const trendData = useMemo(
    () =>
      (data?.trends ?? []).map((item) => ({
        label: new Date(item.created_at).toLocaleDateString(undefined, {
          month: "short",
          day: "numeric"
        }),
        id: item.evaluation_id,
        faithfulness: item.average_faithfulness,
        answerRelevancy: item.average_answer_relevancy,
        contextPrecision: item.average_context_precision,
        contextRecall: item.average_context_recall,
        completed: item.completed_samples,
        failed: item.failed_samples
      })),
    [data?.trends]
  );

  const modelScoreData = useMemo(
    () =>
      (data?.models ?? []).map((item) => ({
        model: `${item.model_provider} · ${item.model_name}`,
        faithfulness: item.average_faithfulness,
        answerRelevancy: item.average_answer_relevancy,
        contextPrecision: item.average_context_precision,
        contextRecall: item.average_context_recall
      })),
    [data?.models]
  );

  const performanceData = useMemo(
    () =>
      (data?.performance.models ?? []).map((item) => ({
        model: `${item.model_provider} · ${item.model_name}`,
        retrieval: item.average_retrieval_seconds,
        generation: item.average_generation_seconds,
        evaluation: item.average_evaluation_seconds
      })),
    [data?.performance.models]
  );

  const hasMetricTrend = trendData.some(
    (item) =>
      item.faithfulness != null ||
      item.answerRelevancy != null ||
      item.contextPrecision != null ||
      item.contextRecall != null
  );
  const hasModelScores = modelScoreData.some(
    (item) =>
      item.faithfulness != null ||
      item.answerRelevancy != null ||
      item.contextPrecision != null ||
      item.contextRecall != null
  );
  const hasStageTimings = performanceData.some(
    (item) =>
      item.retrieval != null || item.generation != null || item.evaluation != null
  );

  return (
    <>
      <PageHeader
        eyebrow="Persisted quality and performance"
        title="Analytics"
        description="Explore saved evaluation metrics, model behavior, performance stages, datasets and experiment history."
        actions={
          <button
            type="button"
            onClick={refresh}
            className="rounded-lg border border-line bg-white/[0.035] px-3 py-2 text-xs text-slate-300 hover:bg-white/[0.06]"
          >
            Refresh data
          </button>
        }
      />

      <Panel className="mb-5" title="Date range" description="Filters historical trend, model, dataset and performance records. Summary cards show all-time persisted totals.">
        <div className="grid gap-3 p-4 sm:grid-cols-2 sm:max-w-xl">
          <label className="text-[10px] font-medium text-slate-400">
            From
            <input
              type="date"
              value={startDate}
              max={endDate || undefined}
              onChange={(event) => setStartDate(event.target.value)}
              className="mt-1.5 w-full rounded-lg border border-line bg-ink/70 px-3 py-2 text-xs text-slate-200"
            />
          </label>
          <label className="text-[10px] font-medium text-slate-400">
            Through
            <input
              type="date"
              value={endDate}
              min={startDate || undefined}
              onChange={(event) => setEndDate(event.target.value)}
              className="mt-1.5 w-full rounded-lg border border-line bg-ink/70 px-3 py-2 text-xs text-slate-200"
            />
          </label>
        </div>
      </Panel>

      {error ? (
        <Panel><ErrorState message={error} onRetry={refresh} /></Panel>
      ) : loading || !data ? (
        <Panel><LoadingState label="Loading persisted analytics and experiment data..." /></Panel>
      ) : (
        <div className="space-y-5">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Evaluation runs" value={data.overview.total_evaluation_runs} note={`${data.overview.partial_evaluation_runs} partial · ${data.overview.failed_evaluation_runs} failed`} />
            <StatCard label="Evaluation samples" value={data.overview.total_samples} note={`${data.overview.completed_samples} completed · ${data.overview.failed_samples} failed`} />
            <StatCard label="Model comparisons" value={data.overview.comparison_count} note="Persisted multi-model runs" />
            <StatCard label="Experiments" value={data.overview.experiment_count} note={`${data.experiments.filter((item) => item.status === "completed").length} completed`} />
          </div>

          <div className="grid gap-5 xl:grid-cols-2">
            <Panel
              title="Evaluation score trends"
              description={`Saved run averages · ${data.trends.length} of ${data.trendTotal} runs in the selected range · score scale 0–1`}
            >
              {!hasMetricTrend ? (
                <EmptyState icon={TrendingUp} title="No metric trend data" description="Scores will appear after evaluation runs persist valid metric results." compact />
              ) : (
                <div className="h-[300px] p-3 sm:p-4">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={trendData} margin={{ top: 8, right: 12, left: -18, bottom: 8 }}>
                      <CartesianGrid stroke="#1b263b" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="label" tick={{ fill: "#8793aa", fontSize: 10 }} axisLine={false} tickLine={false} />
                      <YAxis domain={[0, 1]} tick={{ fill: "#64748b", fontSize: 10 }} axisLine={false} tickLine={false} />
                      <Tooltip {...chartStyle} formatter={(value) => [value == null ? "Unavailable" : Number(value).toFixed(3)]} />
                      <Legend wrapperStyle={{ fontSize: 10, color: "#8793aa" }} />
                      <Line dataKey="faithfulness" name="Faithfulness" stroke={chartColors[0]} strokeWidth={2} dot={{ r: 3 }} connectNulls={false} />
                      <Line dataKey="answerRelevancy" name="Answer relevancy" stroke={chartColors[1]} strokeWidth={2} dot={{ r: 3 }} connectNulls={false} />
                      <Line dataKey="contextPrecision" name="Context precision" stroke={chartColors[2]} strokeWidth={2} dot={{ r: 3 }} connectNulls={false} />
                      <Line dataKey="contextRecall" name="Context recall" stroke={chartColors[3]} strokeWidth={2} dot={{ r: 3 }} connectNulls={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Panel>

            <Panel
              title="Model performance comparison"
              description="Per-sample metric averages grouped by the actual provider and model recorded for each run."
            >
              {!hasModelScores ? (
                <EmptyState icon={BarChart3} title="No comparable model scores" description="Available persisted model averages will be charted here." compact />
              ) : (
                <div className="h-[300px] p-3 sm:p-4">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={modelScoreData} margin={{ top: 8, right: 12, left: -18, bottom: 36 }}>
                      <CartesianGrid stroke="#1b263b" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="model" interval={0} angle={-15} textAnchor="end" height={48} tick={{ fill: "#8793aa", fontSize: 9 }} axisLine={false} tickLine={false} />
                      <YAxis domain={[0, 1]} tick={{ fill: "#64748b", fontSize: 10 }} axisLine={false} tickLine={false} />
                      <Tooltip {...chartStyle} formatter={(value) => [value == null ? "Unavailable" : Number(value).toFixed(3)]} />
                      <Legend wrapperStyle={{ fontSize: 9, color: "#8793aa" }} />
                      <Bar dataKey="faithfulness" name="Faithfulness" fill={chartColors[0]} maxBarSize={18} />
                      <Bar dataKey="answerRelevancy" name="Answer relevancy" fill={chartColors[1]} maxBarSize={18} />
                      <Bar dataKey="contextPrecision" name="Context precision" fill={chartColors[2]} maxBarSize={18} />
                      <Bar dataKey="contextRecall" name="Context recall" fill={chartColors[3]} maxBarSize={18} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Panel>
          </div>

          <div className="grid gap-5 xl:grid-cols-2">
            <Panel
              title="Execution stages"
              description={`Persisted average stage times · ${data.performance.request_count} tracked requests and evaluation samples · token usage remains unavailable unless reported by a provider.`}
            >
              {!hasStageTimings ? (
                <EmptyState icon={Gauge} title="No stage timing data" description="Retrieval, generation and judge timing will appear when captured from real requests." compact />
              ) : (
                <div className="h-[290px] p-3 sm:p-4">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={performanceData} margin={{ top: 8, right: 12, left: -18, bottom: 36 }}>
                      <CartesianGrid stroke="#1b263b" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="model" interval={0} angle={-15} textAnchor="end" height={48} tick={{ fill: "#8793aa", fontSize: 9 }} axisLine={false} tickLine={false} />
                      <YAxis tick={{ fill: "#64748b", fontSize: 10 }} axisLine={false} tickLine={false} />
                      <Tooltip {...chartStyle} formatter={(value) => [value == null ? "Unavailable" : `${Number(value).toFixed(2)}s`]} />
                      <Legend wrapperStyle={{ fontSize: 9, color: "#8793aa" }} />
                      <Bar dataKey="retrieval" name="Retrieval" fill={chartColors[0]} maxBarSize={20} />
                      <Bar dataKey="generation" name="LLM generation" fill={chartColors[1]} maxBarSize={20} />
                      <Bar dataKey="evaluation" name="Metric scoring" fill={chartColors[2]} maxBarSize={20} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
              <div className="grid grid-cols-2 gap-2 border-t border-line p-4 sm:grid-cols-4">
                <SmallStat label="Avg total" value={formatSeconds(data.performance.average_total_seconds)} />
                <SmallStat label="Avg retrieval" value={formatSeconds(data.performance.average_retrieval_seconds)} />
                <SmallStat label="Avg generation" value={formatSeconds(data.performance.average_generation_seconds)} />
                <SmallStat label="Avg judge" value={formatSeconds(data.performance.average_evaluation_seconds)} />
              </div>
            </Panel>

            <Panel title="Sample success and failure" description="Completed and failed sample counts from saved evaluations.">
              {!trendData.length ? (
                <EmptyState icon={BarChart3} title="No sample history" description="Sample outcomes are available after an evaluation run." compact />
              ) : (
                <div className="h-[290px] p-3 sm:p-4">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={trendData} margin={{ top: 8, right: 12, left: -18, bottom: 8 }}>
                      <CartesianGrid stroke="#1b263b" strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="label" tick={{ fill: "#8793aa", fontSize: 9 }} axisLine={false} tickLine={false} />
                      <YAxis allowDecimals={false} tick={{ fill: "#64748b", fontSize: 10 }} axisLine={false} tickLine={false} />
                      <Tooltip {...chartStyle} />
                      <Legend wrapperStyle={{ fontSize: 10, color: "#8793aa" }} />
                      <Bar dataKey="completed" name="Completed" stackId="samples" fill="#34d399" />
                      <Bar dataKey="failed" name="Failed" stackId="samples" fill="#fb7185" radius={[5, 5, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </Panel>
          </div>

          <Panel title="Dataset performance" description="Historical metric averages grouped by dataset; missing scores remain unavailable.">
            {!data.datasets.length ? (
              <EmptyState icon={BarChart3} title="No dataset evaluations" description="Evaluate datasets to compare persisted quality results." compact />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[720px] text-left">
                  <thead className="border-b border-line text-[10px] uppercase tracking-wider text-slate-600">
                    <tr>
                      <th className="px-4 py-3 font-medium">Dataset</th>
                      <th className="px-3 py-3 font-medium">Runs</th>
                      <th className="px-3 py-3 font-medium">Samples · complete/failed</th>
                      {metricDefinitions.map(({ key, label }) => <th key={key} className="px-3 py-3 font-medium">{label}</th>)}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line/80">
                    {data.datasets.map((dataset) => (
                      <tr key={dataset.dataset_id} className="text-xs">
                        <td className="px-4 py-3 text-slate-200">{dataset.dataset_name}</td>
                        <td className="px-3 py-3 text-slate-400">{dataset.evaluation_runs}</td>
                        <td className="px-3 py-3 text-slate-400">{dataset.completed_samples}/{dataset.total_samples} · {dataset.failed_samples} failed</td>
                        <td className="px-3 py-3 text-slate-400">{formatScore(dataset.average_faithfulness)}</td>
                        <td className="px-3 py-3 text-slate-400">{formatScore(dataset.average_answer_relevancy)}</td>
                        <td className="px-3 py-3 text-slate-400">{formatScore(dataset.average_context_precision)}</td>
                        <td className="px-3 py-3 text-slate-400">{formatScore(dataset.average_context_recall)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>

          <Panel title="Experiment history" description="Persisted experiment runs and completion state.">
            {!data.experiments.length ? (
              <EmptyState icon={FlaskConical} title="No experiment history" description="Saved experiments and their persisted status will appear here." compact />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[640px] text-left">
                  <thead className="border-b border-line text-[10px] uppercase tracking-wider text-slate-600">
                    <tr>
                      <th className="px-4 py-3 font-medium">Experiment</th>
                      <th className="px-3 py-3 font-medium">Models</th>
                      <th className="px-3 py-3 font-medium">Created</th>
                      <th className="px-3 py-3 font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line/80">
                    {data.experiments.slice(0, 20).map((experiment) => (
                      <tr key={experiment.id} className="text-xs">
                        <td className="px-4 py-3 text-slate-200">{experiment.name}</td>
                        <td className="px-3 py-3 text-slate-400">{experiment.selected_models.map(({ model_name }) => model_name).join(", ")}</td>
                        <td className="px-3 py-3 text-slate-500">{formatDate(experiment.created_at)}</td>
                        <td className="px-3 py-3"><StatusBadge status={experiment.status} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>

          <Panel title="All-time metric averages" description="Actual persisted sample scores · values use the 0–1 scale.">
            <div className="grid gap-3 p-4 sm:grid-cols-2 xl:grid-cols-4">
              {metricDefinitions.map(({ key, label }) => (
                <div key={key} className="rounded-lg border border-line bg-white/[0.02] p-3">
                  <p className="text-[10px] text-slate-500">{label}</p>
                  <p className="mt-1 text-lg font-semibold text-slate-200">
                    {formatScore(
                      key === "faithfulness"
                        ? data.overview.average_faithfulness
                        : key === "answer_relevancy"
                          ? data.overview.average_answer_relevancy
                          : key === "context_precision"
                            ? data.overview.average_context_precision
                            : data.overview.average_context_recall
                    )}
                  </p>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      )}
    </>
  );
}

function StatCard({ label, value, note }: { label: string; value: number; note: string }) {
  return (
    <div className="rounded-xl border border-line bg-panel/80 p-4">
      <p className="text-[10px] font-medium text-slate-500">{label}</p>
      <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-100">{value.toLocaleString()}</p>
      <p className="mt-1 text-[10px] text-slate-500">{note}</p>
    </div>
  );
}

function SmallStat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-[9px] text-slate-600">{label}</p>
      <p className="mt-1 text-xs font-medium text-slate-300">{value}</p>
    </div>
  );
}

function formatScore(value: number | null): string {
  return value == null ? "Unavailable" : value.toFixed(3);
}

function formatSeconds(value: number | null): string {
  return value == null ? "Unavailable" : `${value.toFixed(2)}s`;
}
