import type {
  EvaluationMetric,
  EvaluationStatus,
  EvaluationSummary,
  PageResponse
} from "./api";

export type AIProvider = "ollama" | "gemini";
export type ExperimentStatus =
  | "created"
  | "running"
  | "completed"
  | "partial"
  | "failed"
  | "cancelled";
export type ExecutionStatus = "completed" | "partial" | "failed";

export interface ModelSelection {
  provider: AIProvider;
  model_name: string;
}

export interface ExperimentConfiguration {
  metrics: EvaluationMetric[];
  top_k?: number;
  similarity_threshold?: number;
  retrieval_strategy?: "vector" | "hybrid" | "bm25";
  rerank?: boolean;
  vector_weight?: number;
  evaluation_provider?: AIProvider;
  evaluation_model?: string;
}
export type EvaluationConfiguration = ExperimentConfiguration;

export interface ModelExecutionResult {
  id: string;
  model_provider: AIProvider;
  model_name: string;
  evaluation_run_id: string | null;
  status: ExecutionStatus;
  error_message: string | null;
  summary: EvaluationSummary | null;
  performance: ExecutionPerformance | null;
}

export interface ExecutionPerformance {
  sample_count: number;
  average_retrieval_seconds: number | null;
  average_generation_seconds: number | null;
  average_evaluation_seconds: number | null;
  average_total_seconds: number | null;
  average_input_tokens: number | null;
  average_output_tokens: number | null;
}

export interface ModelComparison {
  id: string;
  dataset_id: string;
  selected_models: ModelSelection[];
  configuration: ExperimentConfiguration;
  status: ExecutionStatus;
  created_at: string;
  completed_at: string | null;
  results: ModelExecutionResult[];
}

export interface ModelComparisonListItem {
  id: string;
  dataset_id: string;
  selected_models: ModelSelection[];
  status: ExecutionStatus;
  created_at: string;
  completed_at: string | null;
}

export type ModelComparisonPage = PageResponse<ModelComparisonListItem>;

export interface Experiment {
  id: string;
  name: string;
  description: string | null;
  dataset_id: string;
  selected_models: ModelSelection[];
  configuration: ExperimentConfiguration;
  status: ExperimentStatus;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  error_message: string | null;
  results: ModelExecutionResult[];
}

export interface ExperimentListItem extends Omit<Experiment, "results" | "configuration"> {}
export type ExperimentPage = PageResponse<ExperimentListItem>;

export interface AnalyticsOverview {
  total_evaluation_runs: number;
  completed_evaluation_runs: number;
  partial_evaluation_runs: number;
  failed_evaluation_runs: number;
  total_samples: number;
  completed_samples: number;
  failed_samples: number;
  average_faithfulness: number | null;
  average_answer_relevancy: number | null;
  average_context_precision: number | null;
  average_context_recall: number | null;
  comparison_count: number;
  experiment_count: number;
}

export interface EvaluationTrend {
  evaluation_id: string;
  dataset_id: string;
  model_provider: AIProvider;
  model_name: string;
  status: EvaluationStatus;
  created_at: string;
  total_samples: number;
  completed_samples: number;
  failed_samples: number;
  average_faithfulness: number | null;
  average_answer_relevancy: number | null;
  average_context_precision: number | null;
  average_context_recall: number | null;
}

export interface EvaluationTrends {
  items: EvaluationTrend[];
  total: number;
  start_date: string | null;
  end_date: string | null;
}

export interface ModelAnalytics {
  model_provider: AIProvider;
  model_name: string;
  evaluation_runs: number;
  total_samples: number;
  average_faithfulness: number | null;
  average_answer_relevancy: number | null;
  average_context_precision: number | null;
  average_context_recall: number | null;
  average_response_seconds: number | null;
  average_input_tokens: number | null;
  average_output_tokens: number | null;
}

export interface ModelAnalyticsPage {
  items: ModelAnalytics[];
  total: number;
  offset: number;
  limit: number;
}

export interface DatasetAnalytics {
  dataset_id: string;
  dataset_name: string;
  evaluation_runs: number;
  total_samples: number;
  completed_samples: number;
  failed_samples: number;
  average_faithfulness: number | null;
  average_answer_relevancy: number | null;
  average_context_precision: number | null;
  average_context_recall: number | null;
}

export interface DatasetAnalyticsPage {
  items: DatasetAnalytics[];
  total: number;
  offset: number;
  limit: number;
}

export interface PerformanceModel {
  model_provider: AIProvider;
  model_name: string;
  request_count: number;
  failure_count: number;
  partial_count: number;
  average_retrieval_seconds: number | null;
  average_generation_seconds: number | null;
  average_evaluation_seconds: number | null;
  average_total_seconds: number | null;
  average_input_tokens: number | null;
  average_output_tokens: number | null;
}

export interface PerformanceAnalytics {
  request_count: number;
  failure_count: number;
  partial_count: number;
  average_retrieval_seconds: number | null;
  average_generation_seconds: number | null;
  average_evaluation_seconds: number | null;
  average_total_seconds: number | null;
  average_input_tokens: number | null;
  average_output_tokens: number | null;
  models: PerformanceModel[];
  model_total: number;
  offset: number;
  limit: number;
}
