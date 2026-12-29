import type { EvaluationSummary } from "../types/api";

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "—"
    : new Intl.DateTimeFormat(undefined, {
        dateStyle: "medium",
        timeStyle: "short"
      }).format(date);
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export const metricDefinitions = [
  { key: "faithfulness", label: "Faithfulness" },
  { key: "answer_relevancy", label: "Answer relevancy" },
  { key: "context_precision", label: "Context precision" },
  { key: "context_recall", label: "Context recall" }
] as const;

export function metricValue(
  summary: EvaluationSummary,
  key: (typeof metricDefinitions)[number]["key"]
): number | null {
  switch (key) {
    case "faithfulness":
      return summary.average_faithfulness;
    case "answer_relevancy":
      return summary.average_answer_relevancy;
    case "context_precision":
      return summary.average_context_precision;
    case "context_recall":
      return summary.average_context_recall;
  }
}
