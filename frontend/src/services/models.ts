import type { OllamaModelDiscovery } from "../types/models";
import { apiRequest } from "./http";

export const modelsApi = {
  ollama: () => apiRequest<OllamaModelDiscovery>("/models/ollama")
};
