import type { EvaluationStatus, DocumentStatus, IndexStatus } from "../../types/api";
import type { ExperimentStatus } from "../../types/advanced";
import type { JobStatus } from "../../types/jobs";

type StatusValue = EvaluationStatus | ExperimentStatus | DocumentStatus | IndexStatus | JobStatus | "ok" | "degraded" | "ready" | "not_ready" | "connected" | "disconnected";

const colors: Record<string, string> = {
  completed: "border-emerald-400/15 bg-emerald-400/10 text-emerald-300",
  indexed: "border-emerald-400/15 bg-emerald-400/10 text-emerald-300",
  processed: "border-emerald-400/15 bg-emerald-400/10 text-emerald-300",
  ok: "border-emerald-400/15 bg-emerald-400/10 text-emerald-300",
  ready: "border-emerald-400/15 bg-emerald-400/10 text-emerald-300",
  connected: "border-emerald-400/15 bg-emerald-400/10 text-emerald-300",
  partial: "border-amber-400/15 bg-amber-400/10 text-amber-300",
  created: "border-slate-500/20 bg-slate-500/10 text-slate-300",
  cancelled: "border-slate-500/20 bg-slate-500/10 text-slate-300",
  uploaded: "border-slate-500/20 bg-slate-500/10 text-slate-300",
  not_indexed: "border-slate-500/20 bg-slate-500/10 text-slate-300",
  running: "border-indigo-400/15 bg-indigo-400/10 text-indigo-200",
  pending: "border-indigo-400/15 bg-indigo-400/10 text-indigo-200",
  processing: "border-indigo-400/15 bg-indigo-400/10 text-indigo-200",
  indexing: "border-indigo-400/15 bg-indigo-400/10 text-indigo-200",
  failed: "border-rose-400/15 bg-rose-400/10 text-rose-300",
  degraded: "border-rose-400/15 bg-rose-400/10 text-rose-300",
  not_ready: "border-rose-400/15 bg-rose-400/10 text-rose-300",
  disconnected: "border-rose-400/15 bg-rose-400/10 text-rose-300",
  deleting: "border-amber-400/15 bg-amber-400/10 text-amber-300"
};

export default function StatusBadge({ status }: { status: StatusValue }) {
  const label = status.replace(/_/g, " ");
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-1 text-[10px] font-medium capitalize ${colors[status] ?? colors.uploaded}`}
    >
      {label}
    </span>
  );
}
