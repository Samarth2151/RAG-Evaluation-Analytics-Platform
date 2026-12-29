import { useCallback } from "react";
import { Activity, ArrowRight, Database, FileText, Gauge, Layers3 } from "lucide-react";
import { Link } from "react-router-dom";

import EmptyState from "../components/EmptyState";
import PageHeader from "../components/PageHeader";
import ErrorState from "../components/ui/ErrorState";
import LoadingState from "../components/ui/LoadingState";
import MetricScore from "../components/ui/MetricScore";
import Panel from "../components/ui/Panel";
import StatusBadge from "../components/ui/StatusBadge";
import { useAsyncResource } from "../hooks/useAsyncResource";
import { documentsApi } from "../services/documents";
import { evaluationsApi } from "../services/evaluations";
import { systemApi } from "../services/system";
import type { EvaluationRun, EvaluationSummary, HealthStatus } from "../types/api";
import { formatDate, metricDefinitions, metricValue } from "../utils/format";

interface DashboardData {
  documents: Awaited<ReturnType<typeof documentsApi.listAll>>;
  runs: EvaluationRun[];
  health: HealthStatus | null;
  latestSummary: EvaluationSummary | null;
}

export default function DashboardPage() {
  const loadDashboard = useCallback(async (): Promise<DashboardData> => {
    const [documents, runs, health] = await Promise.all([
      documentsApi.listAll(),
      evaluationsApi.listAll(),
      systemApi.health().catch(() => null)
    ]);
    const orderedRuns = [...runs].sort(
      (left, right) =>
        new Date(right.created_at).getTime() - new Date(left.created_at).getTime()
    );
    const latestSummary = orderedRuns[0]
      ? await evaluationsApi.summary(orderedRuns[0].id).catch(() => null)
      : null;
    return { documents, runs: orderedRuns, health, latestSummary };
  }, []);
  const { data, loading, error, refresh } = useAsyncResource(loadDashboard);

  return (
    <>
      <PageHeader
        eyebrow="Workspace overview"
        title="Good to have you here."
        description="A live view of your documents, evaluation activity, and service health."
        actions={
          <button
            type="button"
            onClick={refresh}
            className="rounded-lg border border-line bg-white/[0.035] px-3 py-2 text-xs text-slate-300 hover:bg-white/[0.06]"
          >
            Refresh
          </button>
        }
      />
      {error ? (
        <Panel>
          <ErrorState message={error} onRetry={refresh} />
        </Panel>
      ) : loading || !data ? (
        <Panel>
          <LoadingState label="Loading workspace data..." />
        </Panel>
      ) : (
        <>
          <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <OverviewCard
              icon={FileText}
              label="Documents"
              value={data.documents.length}
              hint={`${data.documents.filter((document) => document.status === "processed").length} processed`}
              href="/documents"
            />
            <OverviewCard
              icon={Layers3}
              label="Indexed documents"
              value={data.documents.filter((document) => document.indexing_status === "indexed").length}
              hint="Ready for grounded chat"
              href="/documents"
            />
            <OverviewCard
              icon={Database}
              label="Evaluation runs"
              value={data.runs.length}
              hint={`${data.runs.filter((run) => run.status === "completed").length} completed`}
              href="/evaluation"
            />
            <article className="rounded-xl border border-line bg-panel/80 p-4">
              <div className="flex items-center justify-between">
                <p className="text-[11px] font-medium text-slate-400">Backend health</p>
                <Gauge size={16} className="text-indigo-300" aria-hidden="true" />
              </div>
              <div className="mt-3">
                {data.health ? (
                  <StatusBadge status={data.health.status} />
                ) : (
                  <span className="text-lg font-semibold text-slate-200">Unavailable</span>
                )}
              </div>
              <p className="mt-2 text-[10px] text-slate-600">
                Database {data.health?.database ?? "status unavailable"}
              </p>
            </article>
          </section>

          <section className="mt-5 grid gap-5 xl:grid-cols-[1.4fr_1fr]">
            <Panel
              title="Latest evaluation"
              description={
                data.runs[0]
                  ? `${data.runs[0].model_provider} · ${data.runs[0].model_name} · ${formatDate(data.runs[0].created_at)}`
                  : "Scores from the most recent persisted run"
              }
              action={
                <Link
                  to="/evaluation"
                  className="inline-flex items-center gap-1 text-[11px] text-indigo-300 hover:text-indigo-200"
                >
                  Evaluation history <ArrowRight size={13} aria-hidden="true" />
                </Link>
              }
            >
              {!data.runs.length ? (
                <EmptyState
                  icon={Activity}
                  title="No evaluation scores yet"
                  description="Create a dataset and run an evaluation to see real quality metrics here."
                  compact
                />
              ) : !data.latestSummary ? (
                <EmptyState
                  icon={Activity}
                  title="Latest summary unavailable"
                  description="An evaluation run exists, but its summary endpoint did not return data. Review the run history for its persisted results."
                  compact
                />
              ) : (
                <div className="grid grid-cols-2 gap-3 p-4 sm:grid-cols-4">
                  {metricDefinitions.map(({ key, label }) => (
                    <MetricScore
                      key={key}
                      label={label}
                      score={metricValue(data.latestSummary!, key)}
                    />
                  ))}
                </div>
              )}
            </Panel>

            <Panel title="Recent evaluation activity" description="Latest runs reported by the API">
              {data.runs.length === 0 ? (
                <EmptyState
                  icon={Activity}
                  title="Nothing to show just yet"
                  description="Persisted evaluation runs will appear here after an evaluation is completed."
                  compact
                />
              ) : (
                <ul className="divide-y divide-line/80">
                  {data.runs.slice(0, 5).map((run) => (
                    <li key={run.id} className="flex items-center justify-between gap-3 px-4 py-3.5">
                      <div className="min-w-0">
                        <p className="truncate text-xs font-medium text-slate-200">{run.model_name}</p>
                        <p className="mt-1 text-[10px] text-slate-500">
                          {run.completed_samples}/{run.total_samples} samples · {formatDate(run.created_at)}
                        </p>
                      </div>
                      <StatusBadge status={run.status} />
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </section>

          <div className="mt-5 rounded-xl border border-indigo-400/10 bg-indigo-500/[0.035] px-4 py-3 text-[11px] leading-relaxed text-slate-500">
            Dashboard values are loaded from the configured API. Provider details and secrets are not inferred or displayed.
          </div>
        </>
      )}
    </>
  );
}

function OverviewCard({
  icon: Icon,
  label,
  value,
  hint,
  href
}: {
  icon: typeof FileText;
  label: string;
  value: number;
  hint: string;
  href: string;
}) {
  return (
    <Link
      to={href}
      className="group rounded-xl border border-line bg-panel/80 p-4 transition hover:border-slate-700"
    >
      <div className="flex items-center justify-between">
        <p className="text-[11px] font-medium text-slate-400">{label}</p>
        <Icon size={16} className="text-indigo-300" aria-hidden="true" />
      </div>
      <p className="mt-3 text-2xl font-semibold tracking-tight text-slate-100">{value}</p>
      <div className="mt-2 flex items-center justify-between">
        <p className="text-[10px] text-slate-600">{hint}</p>
        <ArrowRight
          size={13}
          className="text-slate-600 transition group-hover:translate-x-0.5 group-hover:text-indigo-300"
          aria-hidden="true"
        />
      </div>
    </Link>
  );
}
