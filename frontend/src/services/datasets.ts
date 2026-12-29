import type {
  EvaluationDataset,
  EvaluationSample,
  PageResponse,
  SampleRequest
} from "../types/api";
import { apiRequest, uploadFile } from "./http";

export interface DatasetRequest {
  name: string;
  description: string | null;
}

export const datasetsApi = {
  list: (offset = 0, limit = 100) =>
    apiRequest<PageResponse<EvaluationDataset>>(`/datasets?offset=${offset}&limit=${limit}`),
  async listAll(): Promise<EvaluationDataset[]> {
    const items: EvaluationDataset[] = [];
    let total = 1;
    while (items.length < total) {
      const page = await this.list(items.length);
      items.push(...page.items);
      total = page.total;
      if (page.items.length === 0) break;
    }
    return items;
  },
  create: (request: DatasetRequest) =>
    apiRequest<EvaluationDataset>("/datasets", {
      method: "POST",
      body: JSON.stringify(request)
    }),
  update: (id: string, request: DatasetRequest) =>
    apiRequest<EvaluationDataset>(`/datasets/${id}`, {
      method: "PUT",
      body: JSON.stringify(request)
    }),
  remove: (id: string) =>
    apiRequest<void>(`/datasets/${id}`, { method: "DELETE" }),
  samples: (id: string, offset = 0, limit = 100) =>
    apiRequest<PageResponse<EvaluationSample>>(
      `/datasets/${id}/samples?offset=${offset}&limit=${limit}`
    ),
  async samplesAll(id: string): Promise<EvaluationSample[]> {
    const items: EvaluationSample[] = [];
    let total = 1;
    while (items.length < total) {
      const page = await this.samples(id, items.length);
      items.push(...page.items);
      total = page.total;
      if (page.items.length === 0) break;
    }
    return items;
  },
  addSample: (id: string, request: SampleRequest) =>
    apiRequest<PageResponse<EvaluationSample>>(`/datasets/${id}/samples`, {
      method: "POST",
      body: JSON.stringify(request)
    }),
  updateSample: (datasetId: string, sampleId: string, request: SampleRequest) =>
    apiRequest<EvaluationSample>(`/datasets/${datasetId}/samples/${sampleId}`, {
      method: "PUT",
      body: JSON.stringify(request)
    }),
  removeSample: (datasetId: string, sampleId: string) =>
    apiRequest<void>(`/datasets/${datasetId}/samples/${sampleId}`, { method: "DELETE" }),
  import: (datasetId: string, file: File) =>
    uploadFile<PageResponse<EvaluationSample>>(`/datasets/${datasetId}/import`, file)
};
