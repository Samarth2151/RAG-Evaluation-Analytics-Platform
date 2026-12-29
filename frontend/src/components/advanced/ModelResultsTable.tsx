import StatusBadge from "../ui/StatusBadge";
import type { ModelExecutionResult } from "../../types/advanced";
import { evaluationMetricDefinitions, metricValue } from "../../utils/format";

export default function ModelResultsTable({
  results
}: {
  results: ModelExecutionResult[];
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[940px] text-left">
        <thead className="border-b border-line text-[10px] uppercase tracking-wider text-slate-600">
          <tr>
            <th className="px-3 py-3 font-medium">Model</th>
            {evaluationMetricDefinitions.map(({ key, label, description, kind }) => (
              <th key={key} title={description} className="px-3 py-3 font-medium">{label} · {kind}</th>
            ))}
            <th className="px-3 py-3 font-medium">LLM latency</th>
            <th className="px-3 py-3 font-medium">Tokens · in/out</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line/80">
          {results.map((result) => (
            <tr key={result.id} className="align-top text-xs">
              <td className="px-3 py-3">
                <p className="font-medium text-slate-200">{result.model_name}</p>
                <p className="mt-1 text-[10px] text-slate-500">{result.model_provider}</p>
                <div className="mt-2"><StatusBadge status={result.status} /></div>
              </td>
              {evaluationMetricDefinitions.map(({ key }) => (
                <td key={key} className="px-3 py-3 text-slate-300">
                  {formatScore(result.summary ? metricValue(result.summary, key) : null)}
                </td>
              ))}
              <td className="px-3 py-3 text-slate-300">
                {formatSeconds(result.performance?.average_generation_seconds)}
              </td>
              <td className="px-3 py-3 text-slate-400">
                {formatTokens(result.performance?.average_input_tokens)} /{" "}
                {formatTokens(result.performance?.average_output_tokens)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {results.map((result) =>
        result.error_message ? (
          <p
            key={`${result.id}-error`}
            className="border-t border-line px-4 py-3 text-xs text-amber-200"
          >
            {result.model_provider} · {result.model_name}: {result.error_message}
          </p>
        ) : null
      )}
    </div>
  );
}

export function formatScore(value: number | null | undefined): string {
  return value == null || !Number.isFinite(value) ? "Unavailable" : value.toFixed(3);
}

function formatSeconds(value: number | null | undefined): string {
  return value == null ? "Unavailable" : `${value.toFixed(2)}s`;
}

function formatTokens(value: number | null | undefined): string {
  return value == null ? "—" : Math.round(value).toLocaleString();
}

