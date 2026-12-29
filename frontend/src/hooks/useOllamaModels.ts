import { useCallback } from "react";

import { modelsApi } from "../services/models";
import { useAsyncResource } from "./useAsyncResource";

export function useOllamaModels() {
  const load = useCallback(() => modelsApi.ollama(), []);
  const resource = useAsyncResource(load);
  return {
    ...resource,
    error:
      resource.error ??
      (resource.data?.status === "unavailable"
        ? resource.data.error_message ?? "Ollama model discovery is unavailable."
        : null),
    models: resource.data?.models ?? [],
    availableModels: resource.data?.models.filter((model) => model.available) ?? []
  };
}
