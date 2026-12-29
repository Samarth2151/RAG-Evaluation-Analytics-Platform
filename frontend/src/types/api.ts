export interface PageResponse<T> {
  items: T[];
  total: number;
  offset: number;
  limit: number;
}

export type DocumentStatus = "uploaded" | "processing" | "processed" | "failed";
export type IndexStatus =
  | "not_indexed"
  | "indexing"
  | "indexed"
  | "failed"
  | "deleting";

export interface DocumentRecord {
  id: string;
  filename: string;
  original_filename: string;
  file_type: "pdf" | "docx" | "txt" | "md";
  file_size: number;
  status: DocumentStatus;
  total_pages: number | null;
  total_chunks: number;
  created_at: string;
  updated_at: string;
  error_message: string | null;
  indexing_status: IndexStatus;
}

export interface DocumentChunk {
  id: string;
  document_id: string;
  chunk_index: number;
  content: string;
  page_number: number | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface DocumentIndex {
  document_id: string;
  status: IndexStatus;
  embedding_model: string | null;
  indexed_chunk_count: number;
  error_message: string | null;
  updated_at: string | null;
}

export interface RetrievedChunk {
  chunk_id: string;
  document_id: string;
  filename: string;
  page_number: number | null;
  content: string;
  similarity: number;
}

export interface ChatSource {
  citation: string;
  chunk_id: string;
  document_id: string;
  filename: string;
  page_number: number | null;
  similarity: number;
}

export interface ChatResponse {
  answer: string;
  sources: ChatSource[];
  retrieved_chunks: RetrievedChunk[];
  model: string;
  provider: "ollama" | "gemini";
  response_time: number;
  retrieval_seconds?: number | null;
  generation_seconds?: number | null;
  input_tokens?: number | null;
  output_tokens?: number | null;
}

export interface ConversationMessage {
  role: "user" | "assistant";
  content: string;
}

export interface ChatRequest {
  question: string;
  top_k?: number;
  similarity_threshold?: number;
  document_ids?: string[];
  model?: string;
  retrieval_strategy?: "vector" | "hybrid" | "bm25";
  rerank?: boolean;
  vector_weight?: number;
  conversation_history?: ConversationMessage[];
}

export interface EvaluationDataset {
  id: string;
  name: string;
  description: string | null;
  sample_count: number;
  created_at: string;
  updated_at: string;
}

export interface EvaluationSample {
  id: string;
  dataset_id: string;
  question: string;
  ground_truth: string | null;
  expected_context: string[] | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface SampleRequest {
  question: string;
  ground_truth?: string | null;
  expected_context?: string[] | null;
  metadata?: Record<string, unknown>;
}

export type EvaluationMetric =
  | "faithfulness"
  | "answer_relevancy"
  | "context_precision"
  | "context_recall"
  | "answer_correctness"
  | "context_relevance"
  | "citation_accuracy"
  | "retrieval_hit_rate"
  | "retrieval_mrr";

export type EvaluationStatus = "running" | "completed" | "partial" | "failed";

export interface EvaluationRun {
  id: string;
  dataset_id: string;
  status: EvaluationStatus;
  model_provider: "ollama" | "gemini";
  model_name: string;
  evaluator_provider: "ollama" | "gemini";
  evaluator_model: string;
  selected_metrics: EvaluationMetric[];
  total_samples: number;
  completed_samples: number;
  failed_samples: number;
  started_at: string;
  completed_at: string | null;
  error_message: string | null;
  created_at: string;
}

export interface EvaluationResult {
  id: string;
  evaluation_run_id: string;
  sample_id: string | null;
  question: string;
  generated_answer: string | null;
  reference_answer: string | null;
  retrieved_contexts: string[];
  faithfulness_score: number | null;
  answer_relevancy_score: number | null;
  context_precision_score: number | null;
  context_recall_score: number | null;
  answer_correctness_score?: number | null;
  custom_metrics?: Record<string, number | null>;
  execution_time: number | null;
  status: "completed" | "partial" | "failed";
  error_message: string | null;
  created_at: string;
}

export interface EvaluationSummary {
  evaluation_id: string;
  status: EvaluationStatus;
  total_samples: number;
  completed_samples: number;
  failed_samples: number;
  average_faithfulness: number | null;
  average_answer_relevancy: number | null;
  average_context_precision: number | null;
  average_context_recall: number | null;
  average_answer_correctness?: number | null;
  average_custom_metrics?: Record<string, number | null>;
  average_execution_time: number | null;
}

export interface HealthStatus {
  status: "ok" | "degraded";
  api_version: string;
  database: "connected" | "disconnected";
  ollama: "available" | "unavailable";
}

export interface ReadinessStatus {
  status: "ready" | "not_ready";
  api_version: string;
  database: "connected" | "disconnected";
  ollama: "available" | "unavailable";
}

export interface ApplicationInfo {
  name: string;
  version: string;
  api_version: string;
}

export interface ConfigurationStatus {
  status: "configured";
  name: string;
  version: string;
  api_version: string;
  environment: "development" | "test" | "production";
  log_level: string;
  database_engine: "sqlite";
  custom_database_url: boolean;
  cors_origin_count: number;
}
