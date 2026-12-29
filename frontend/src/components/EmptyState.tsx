import type { LucideIcon } from "lucide-react";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  compact?: boolean;
}

export default function EmptyState({
  icon: Icon,
  title,
  description,
  compact = false
}: EmptyStateProps) {
  return (
    <div
      className={`flex flex-col items-center text-center ${
        compact ? "px-5 py-8" : "px-6 py-14 sm:py-20"
      }`}
    >
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-indigo-400/15 bg-indigo-500/[0.08] text-indigo-300">
        <Icon size={21} strokeWidth={1.7} aria-hidden="true" />
      </div>
      <h2 className="text-sm font-semibold text-slate-200">{title}</h2>
      <p className="mt-2 max-w-md text-xs leading-relaxed text-slate-500">
        {description}
      </p>
    </div>
  );
}
