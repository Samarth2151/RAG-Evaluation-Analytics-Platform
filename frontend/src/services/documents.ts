import type {
  DocumentChunk,
  DocumentIndex,
  DocumentRecord,
  PageResponse
} from "../types/api";
import type { BackgroundJob } from "../types/jobs";
import { apiRequest, uploadFile } from "./http";

export const documentsApi = {
  list: (offset = 0, limit = 100) =>
    apiRequest<PageResponse<DocumentRecord>>(`/documents?offset=${offset}&limit=${limit}`),
  async listAll(): Promise<DocumentRecord[]> {
    const items: DocumentRecord[] = [];
    let total = 1;
    while (items.length < total) {
      const page = await this.list(items.length);
      items.push(...page.items);
      total = page.total;
      if (page.items.length === 0) break;
    }
    return items;
  },
  get: (id: string) => apiRequest<DocumentRecord>(`/documents/${id}`),
  upload: (file: File, onProgress?: (percentage: number) => void) =>
    uploadFile<DocumentRecord>("/documents/upload", file, onProgress),
  process: (id: string) =>
    apiRequest<DocumentRecord>(`/documents/${id}/process`, { method: "POST" }),
  queueProcessing: (id: string) =>
    apiRequest<BackgroundJob>("/jobs/document-processing", {
      method: "POST",
      body: JSON.stringify({ document_id: id })
    }),
  reindex: (id: string) =>
    apiRequest<DocumentIndex>(`/documents/${id}/index`, { method: "POST" }),
  queueReindex: (id: string) =>
    apiRequest<BackgroundJob>("/jobs/document-indexing", {
      method: "POST",
      body: JSON.stringify({ document_id: id })
    }),
  chunks: (id: string, offset = 0, limit = 100) =>
    apiRequest<PageResponse<DocumentChunk>>(
      `/documents/${id}/chunks?offset=${offset}&limit=${limit}`
    ),
  remove: (id: string) =>
    apiRequest<void>(`/documents/${id}`, { method: "DELETE" })
};
