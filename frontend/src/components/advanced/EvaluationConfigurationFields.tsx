import type { EvaluationConfiguration } from "../../types/advanced";
import { evaluationMetricDefinitions } from "../../utils/format";

const fieldClass =
  "w-full rounded-lg border border-line bg-ink/70 px-3 py-2.5 text-xs text-slate-200 outline-none placeholder:text-slate-600 focus:border-indigo-400/50";

interface EvaluationConfigurationFieldsProps {
  value: EvaluationConfiguration;
  onChange: (value: EvaluationConfiguration) => void;
}

export default function EvaluationConfigurationFields({
  value,
  onChange
}: EvaluationConfigurationFieldsProps) {
  const toggleMetric = (metric: EvaluationConfiguration["metrics"][number]) => {
    const metrics = value.metrics.includes(metric)
      ? value.metrics.filter((item) => item !== metric)
      : [...value.metrics, metric];
    onChange({ ...value, metrics });
  };

  return (
    <div className="space-y-4">
      <fieldset>
        <legend className="mb-2 text-[11px] font-medium text-slate-300">Evaluation metrics</legend>
        <div className="grid gap-2 sm:grid-cols-2">
          {evaluationMetricDefinitions.map(({ key, label, description, kind }) => (
            <label
              key={key}
              title={description}
              className="flex cursor-pointer items-center gap-2 rounded-lg border border-line bg-white/[0.02] px-3 py-2.5 text-xs text-slate-300"
            >
              <input
                type="checkbox"
                checked={value.metrics.includes(key)}
                onChange={() => toggleMetric(key)}
                className="accent-indigo-400"
              />
              {label} <span className="text-[9px] text-slate-600">· {kind}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block text-[10px] text-slate-500">
          Retrieval top-k
          <input
            type="number"
            min={1}
            max={100}
            value={value.top_k ?? ""}
            onChange={(event) => onChange({
              ...value,
              top_k: event.target.value ? Number(event.target.value) : undefined
            })}
            placeholder="Use configured value"
            className={`mt-1.5 ${fieldClass}`}
          />
        </label>
        <label className="block text-[10px] text-slate-500">
          Similarity threshold · 0–1
          <input
            type="number"
            min={0}
            max={1}
            step={0.01}
            value={value.similarity_threshold ?? ""}
            onChange={(event) => onChange({
              ...value,
              similarity_threshold: event.target.value ? Number(event.target.value) : undefined
            })}
            placeholder="Use configured value"
            className={`mt-1.5 ${fieldClass}`}
          />
        </label>
      </div>
      {value.retrieval_strategy === "hybrid" && (
        <label className="block text-[10px] text-slate-500">
          Semantic vector weight · {value.vector_weight ?? 0.5}
          <input
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={value.vector_weight ?? 0.5}
            onChange={(event) => onChange({
              ...value,
              vector_weight: Number(event.target.value)
            })}
            className="mt-2 w-full accent-indigo-400"
          />
        </label>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block text-[10px] text-slate-500">
          Retrieval strategy
          <select
            value={value.retrieval_strategy ?? "vector"}
            onChange={(event) => onChange({
              ...value,
              retrieval_strategy: event.target.value as "vector" | "hybrid" | "bm25"
            })}
            className={`mt-1.5 ${fieldClass}`}
          >
            <option value="vector">Semantic vector</option>
            <option value="hybrid">Hybrid · vector + BM25</option>
            <option value="bm25">BM25 keyword</option>
          </select>
        </label>
        <label className="flex items-center gap-2 pt-4 text-[10px] text-slate-500">
          <input
            type="checkbox"
            checked={value.rerank ?? false}
            onChange={(event) => onChange({ ...value, rerank: event.target.checked })}
            className="accent-indigo-400"
          />
          Apply local BM25 relevance reranking
        </label>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block text-[10px] text-slate-500">
          Evaluation judge provider
          <select
            value={value.evaluation_provider ?? ""}
            onChange={(event) => onChange({
              ...value,
              evaluation_provider: event.target.value
                ? event.target.value as "ollama" | "gemini"
                : undefined
            })}
            className={`mt-1.5 ${fieldClass}`}
          >
            <option value="">Use configured judge</option>
            <option value="ollama">Ollama</option>
            <option value="gemini">Google Gemini</option>
          </select>
        </label>
        <label className="block text-[10px] text-slate-500">
          Evaluation judge model
          <input
            value={value.evaluation_model ?? ""}
            onChange={(event) => onChange({
              ...value,
              evaluation_model: event.target.value || undefined
            })}
            maxLength={255}
            placeholder="Use configured model"
            className={`mt-1.5 ${fieldClass}`}
          />
        </label>
      </div>
    </div>
  );
}
