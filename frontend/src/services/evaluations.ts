import type {
  EvaluationMetric,
  EvaluationResult,
  EvaluationRun,
  EvaluationSummary,
  PageResponse
} from "../types/api";
import type { BackgroundJob } from "../types/jobs";
import { apiRequest } from "./http";

export interface EvaluationRequest {
  dataset_id: string;
  metrics: EvaluationMetric[];
  top_k?: number;
  similarity_threshold?: number;
  retrieval_strategy?: "vector" | "hybrid" | "bm25";
  rerank?: boolean;
  vector_weight?: number;
  model?: string;
  model_provider?: "ollama" | "gemini";
  evaluation_provider?: "ollama" | "gemini";
  evaluation_model?: string;
}

export const evaluationsApi = {
  list: (offset = 0, limit = 100) =>
    apiRequest<PageResponse<EvaluationRun>>(`/evaluations?offset=${offset}&limit=${limit}`),
  async listAll(): Promise<EvaluationRun[]> {
    const items: EvaluationRun[] = [];
    let total = 1;
    while (items.length < total) {
      const page = await this.list(items.length);
      items.push(...page.items);
      total = page.total;
      if (page.items.length === 0) break;
    }
    return items;
  },
  get: (id: string) => apiRequest<EvaluationRun>(`/evaluations/${id}`),
  run: (request: EvaluationRequest) =>
    apiRequest<EvaluationRun>("/evaluations/run", {
      method: "POST",
      body: JSON.stringify(request)
    }),
  queue: (request: EvaluationRequest) =>
    apiRequest<BackgroundJob>("/jobs/evaluations", {
      method: "POST",
      body: JSON.stringify(request)
    }),
  results: (id: string, offset = 0, limit = 100) =>
    apiRequest<PageResponse<EvaluationResult>>(
      `/evaluations/${id}/results?offset=${offset}&limit=${limit}`
    ),
  async resultsAll(id: string): Promise<EvaluationResult[]> {
    const items: EvaluationResult[] = [];
    let total = 1;
    while (items.length < total) {
      const page = await this.results(id, items.length);
      items.push(...page.items);
      total = page.total;
      if (page.items.length === 0) break;
    }
    return items;
  },
  summary: (id: string) => apiRequest<EvaluationSummary>(`/evaluations/${id}/summary`)
};
