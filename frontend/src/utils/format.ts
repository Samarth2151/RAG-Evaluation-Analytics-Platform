import type { EvaluationMetric, EvaluationSummary } from "../types/api";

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

export const evaluationMetricDefinitions: {
  key: EvaluationMetric;
  label: string;
  description: string;
  kind: "RAGAS" | "Application";
}[] = [
  ...metricDefinitions.map((metric) => ({
    ...metric,
    description: {
      faithfulness: "Whether claims in the answer are supported by retrieved context.",
      answer_relevancy: "How relevant the generated answer is to the question.",
      context_precision: "Whether retrieved context is relevant to the reference answer.",
      context_recall: "Whether retrieved context covers the reference answer."
    }[metric.key],
    kind: "RAGAS" as const
  })),
  {
    key: "answer_correctness",
    label: "Answer correctness",
    description: "RAGAS score comparing the generated answer with ground truth.",
    kind: "RAGAS"
  },
  {
    key: "context_relevance",
    label: "Context relevance",
    description: "Fraction of non-stopword query terms represented in retrieved context.",
    kind: "Application"
  },
  {
    key: "citation_accuracy",
    label: "Citation accuracy",
    description: "Share of answer citation markers that refer to returned sources.",
    kind: "Application"
  },
  {
    key: "retrieval_hit_rate",
    label: "Retrieval hit rate",
    description: "Whether any retrieved context overlaps an expected context by at least 50%.",
    kind: "Application"
  },
  {
    key: "retrieval_mrr",
    label: "Retrieval MRR",
    description: "Reciprocal rank of the first retrieved context matching expected context.",
    kind: "Application"
  }
];

export function metricValue(
  summary: EvaluationSummary,
  key: EvaluationMetric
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
    case "answer_correctness":
      return summary.average_answer_correctness ?? null;
    default:
      return summary.average_custom_metrics?.[key] ?? null;
  }
}
