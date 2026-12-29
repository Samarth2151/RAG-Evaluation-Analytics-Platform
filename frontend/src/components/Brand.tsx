import { Orbit } from "lucide-react";

export default function Brand() {
  return (
    <div className="flex items-center gap-3 px-1">
      <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-400/20 bg-indigo-500/15 text-indigo-300 shadow-glow">
        <Orbit size={21} strokeWidth={1.8} aria-hidden="true" />
      </div>
      <div>
        <p className="text-sm font-semibold tracking-tight text-slate-100">
          Eval<span className="text-indigo-300">space</span>
        </p>
        <p className="mt-0.5 text-[11px] text-slate-500">RAG quality workspace</p>
      </div>
    </div>
  );
}
