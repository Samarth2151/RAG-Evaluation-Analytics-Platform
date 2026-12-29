import type { PageResponse } from "../types/api";
import type { BackgroundJob } from "../types/jobs";
import type { EvaluationRequest } from "./evaluations";
import { apiRequest } from "./http";

export const jobsApi = {
  list: (offset = 0, limit = 10) =>
    apiRequest<PageResponse<BackgroundJob>>(`/jobs?offset=${offset}&limit=${limit}`),
  get: (id: string) => apiRequest<BackgroundJob>(`/jobs/${id}`),
  processDocument: (documentId: string) =>
    apiRequest<BackgroundJob>("/jobs/document-processing", {
      method: "POST",
      body: JSON.stringify({ document_id: documentId })
    }),
  indexDocument: (documentId: string) =>
    apiRequest<BackgroundJob>("/jobs/document-indexing", {
      method: "POST",
      body: JSON.stringify({ document_id: documentId })
    }),
  evaluation: (request: EvaluationRequest) =>
    apiRequest<BackgroundJob>("/jobs/evaluations", {
      method: "POST",
      body: JSON.stringify(request)
    }),
  experiment: (experimentId: string) =>
    apiRequest<BackgroundJob>("/jobs/experiments", {
      method: "POST",
      body: JSON.stringify({ experiment_id: experimentId })
    }),
  cancel: (id: string) =>
    apiRequest<BackgroundJob>(`/jobs/${id}/cancel`, { method: "POST" })
};
