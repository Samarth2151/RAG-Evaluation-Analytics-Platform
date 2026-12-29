import type { ChatRequest, ChatResponse } from "../types/api";
import { apiRequest } from "./http";

export const chatApi = {
  query: (request: ChatRequest) =>
    apiRequest<ChatResponse>("/chat/query", {
      method: "POST",
      body: JSON.stringify(request)
    })
};
