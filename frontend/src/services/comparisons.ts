import type {
  ModelComparison,
  ModelComparisonPage,
  ModelSelection,
  ExperimentConfiguration
} from "../types/advanced";
import { apiRequest } from "./http";

export interface ComparisonRequest {
  dataset_id: string;
  models: ModelSelection[];
  configuration: ExperimentConfiguration;
}

export const comparisonsApi = {
  list: (offset = 0, limit = 100) =>
    apiRequest<ModelComparisonPage>(`/comparisons?offset=${offset}&limit=${limit}`),
  async listAll() {
    const items: ModelComparisonPage["items"] = [];
    let total = 1;
    while (items.length < total) {
      const page = await this.list(items.length);
      items.push(...page.items);
      total = page.total;
      if (page.items.length === 0) break;
    }
    return items;
  },
  get: (id: string) => apiRequest<ModelComparison>(`/comparisons/${id}`),
  run: (request: ComparisonRequest) =>
    apiRequest<ModelComparison>("/comparisons/run", {
      method: "POST",
      body: JSON.stringify(request)
    })
};
