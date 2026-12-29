import { useCallback, useEffect } from "react";

import { jobsApi } from "../services/jobs";
import type { BackgroundJob } from "../types/jobs";
import { useAsyncResource } from "./useAsyncResource";

export function useJobStatus(jobId: string | null) {
  const load = useCallback(
    () => (jobId ? jobsApi.get(jobId) : Promise.resolve(null)),
    [jobId]
  );
  const resource = useAsyncResource<BackgroundJob | null>(load, [jobId]);

  useEffect(() => {
    if (!jobId || !resource.data || isTerminal(resource.data.status)) return;
    const interval = window.setInterval(resource.refresh, 1500);
    return () => window.clearInterval(interval);
  }, [jobId, resource.data, resource.refresh]);

  return resource;
}

function isTerminal(status: BackgroundJob["status"]): boolean {
  return status === "completed" || status === "failed" || status === "cancelled";
}
