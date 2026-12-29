import { LoaderCircle } from "lucide-react";

export default function LoadingState({ label = "Loading..." }: { label?: string }) {
  return (
    <div role="status" className="flex items-center justify-center gap-2 px-5 py-12 text-xs text-slate-400">
      <LoaderCircle size={16} className="animate-spin text-indigo-300" aria-hidden="true" />
      {label}
    </div>
  );
}
