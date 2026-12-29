export interface DiscoveredModel {
  name: string;
  available: boolean;
  configured_for: ("chat" | "embedding" | "evaluation")[];
}

export interface OllamaModelDiscovery {
  provider: "ollama";
  status: "available" | "unavailable";
  models: DiscoveredModel[];
  error_message: string | null;
}
