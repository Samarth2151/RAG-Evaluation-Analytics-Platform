import type {
  Experiment,
  ExperimentListItem,
  ExperimentPage,
  ModelSelection,
  ExperimentConfiguration,
  ModelExecutionResult
} from "../types/advanced";
import type { BackgroundJob } from "../types/jobs";
import { apiRequest } from "./http";

export interface ExperimentCreateRequest {
  name: string;
  description: string | null;
  dataset_id: string;
  models: ModelSelection[];
  configuration: ExperimentConfiguration;
}

export const experimentsApi = {
  list: (offset = 0, limit = 100) =>
    apiRequest<ExperimentPage>(`/experiments?offset=${offset}&limit=${limit}`),
  async listAll(): Promise<ExperimentListItem[]> {
    const items: ExperimentListItem[] = [];
    let total = 1;
    while (items.length < total) {
      const page = await this.list(items.length);
      items.push(...page.items);
      total = page.total;
      if (page.items.length === 0) break;
    }
    return items;
  },
  create: (request: ExperimentCreateRequest) =>
    apiRequest<Experiment>("/experiments", {
      method: "POST",
      body: JSON.stringify(request)
    }),
  get: (id: string) => apiRequest<Experiment>(`/experiments/${id}`),
  run: (id: string) =>
    apiRequest<Experiment>(`/experiments/${id}/run`, { method: "POST" }),
  queueRun: (id: string) =>
    apiRequest<BackgroundJob>("/jobs/experiments", {
      method: "POST",
      body: JSON.stringify({ experiment_id: id })
    }),
  cancel: (id: string) =>
    apiRequest<Experiment>(`/experiments/${id}/cancel`, { method: "POST" }),
  results: (id: string) =>
    apiRequest<ModelExecutionResult[]>(`/experiments/${id}/results`),
  remove: (id: string) => apiRequest<void>(`/experiments/${id}`, { method: "DELETE" })
};
