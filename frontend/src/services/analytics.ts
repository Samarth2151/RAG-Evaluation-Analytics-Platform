import type {
  AnalyticsOverview,
  DatasetAnalyticsPage,
  EvaluationTrends,
  ModelAnalyticsPage,
  PerformanceAnalytics
} from "../types/advanced";
import { apiRequest } from "./http";

export interface AnalyticsFilters {
  start_date?: string;
  end_date?: string;
}

function filterQuery(filters: AnalyticsFilters, limit: number): string {
  const query = new URLSearchParams();
  if (filters.start_date) query.set("start_date", filters.start_date);
  if (filters.end_date) query.set("end_date", filters.end_date);
  query.set("limit", String(limit));
  return `?${query.toString()}`;
}

export const analyticsApi = {
  overview: () => apiRequest<AnalyticsOverview>("/analytics/overview"),
  trends: (filters: AnalyticsFilters = {}) =>
    apiRequest<EvaluationTrends>(`/analytics/trends${filterQuery(filters, 500)}`),
  models: (filters: AnalyticsFilters = {}) =>
    apiRequest<ModelAnalyticsPage>(`/analytics/models${filterQuery(filters, 100)}`),
  datasets: (filters: AnalyticsFilters = {}) =>
    apiRequest<DatasetAnalyticsPage>(`/analytics/datasets${filterQuery(filters, 100)}`),
  performance: (filters: AnalyticsFilters = {}) =>
    apiRequest<PerformanceAnalytics>(`/analytics/performance${filterQuery(filters, 100)}`)
};
