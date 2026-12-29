import type {
  ApplicationInfo,
  ConfigurationStatus,
  HealthStatus,
  ReadinessStatus
} from "../types/api";
import { apiRequest } from "./http";

export const systemApi = {
  health: () => apiRequest<HealthStatus>("/health"),
  readiness: () => apiRequest<ReadinessStatus>("/ready"),
  info: () => apiRequest<ApplicationInfo>("/info"),
  status: () => apiRequest<ConfigurationStatus>("/status")
};
