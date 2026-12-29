import type { ReactNode } from "react";

export default function MetricScore({
  label,
  score,
  caption,
  description
}: {
  label: string;
  score: number | null | undefined;
  caption?: ReactNode;
  description?: string;
}) {
  return (
    <div title={description} className="rounded-xl border border-line bg-white/[0.02] p-4">
      <p className="text-[11px] font-medium text-slate-400">{label}</p>
      <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-100">
        {score == null || !Number.isFinite(score) ? "—" : score.toFixed(3)}
      </p>
      <p className="mt-1 text-[10px] text-slate-600">
        {caption ?? (score == null ? "Unavailable" : "Score · 0–1")}
      </p>
    </div>
  );
}
