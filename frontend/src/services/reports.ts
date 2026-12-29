import { apiDownload } from "./http";

export type ReportFormat = "csv" | "json" | "pdf";
export type ReportResource = "evaluations" | "comparisons" | "experiments";

export const reportsApi = {
  download: (
    resource: ReportResource,
    id: string,
    format: ReportFormat
  ) => apiDownload(`/reports/${resource}/${id}/${format}`, `${resource}-${id}.${format}`),
  evaluation: (id: string, format: ReportFormat) =>
    apiDownload(`/reports/evaluations/${id}/${format}`, `evaluation-${id}.${format}`),
  comparison: (id: string, format: ReportFormat) =>
    apiDownload(`/reports/comparisons/${id}/${format}`, `comparison-${id}.${format}`),
  experiment: (id: string, format: ReportFormat) =>
    apiDownload(`/reports/experiments/${id}/${format}`, `experiment-${id}.${format}`)
};
