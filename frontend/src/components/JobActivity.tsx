import { useCallback, useEffect, useState } from "react";
import { AlertCircle, RefreshCw, XCircle } from "lucide-react";

import { jobsApi } from "../services/jobs";
import type { BackgroundJob } from "../types/jobs";
import StatusBadge from "./ui/StatusBadge";

export default function JobActivity() {
  const [jobs, setJobs] = useState<BackgroundJob[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const refresh = useCallback(async () => {
    setRefreshing(true);
    try {
      const page = await jobsApi.list(0, 5);
      setJobs(page.items);
      setError(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Job status could not be loaded.");
    } finally {
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    const interval = window.setInterval(() => void refresh(), 4000);
    return () => window.clearInterval(interval);
  }, [refresh]);

  if (error && jobs.length === 0) {
    return (
      <div className="mx-5 mt-4 flex items-center justify-between gap-3 rounded-xl border border-amber-400/15 bg-amber-400/[0.04] px-3 py-2 sm:mx-8">
        <p role="status" className="flex items-center gap-2 text-[11px] text-amber-200">
          <AlertCircle size={13} aria-hidden="true" /> Job status unavailable: {error}
        </p>
        <button
          type="button"
          onClick={() => void refresh()}
          aria-label="Retry loading job status"
          className="rounded p-1 text-slate-400 hover:text-white"
        >
          <RefreshCw size={13} aria-hidden="true" />
        </button>
      </div>
    );
  }

  if (!jobs.length) return null;

  return (
    <section
      aria-label="Background job activity"
      className="mx-5 mt-4 rounded-xl border border-line bg-panel/80 sm:mx-8"
    >
      <div className="flex items-center justify-between border-b border-line px-3 py-2">
        <h2 className="text-[11px] font-semibold text-slate-300">Background activity</h2>
        <button
          type="button"
          onClick={() => void refresh()}
          disabled={refreshing}
          aria-label="Refresh background activity"
          className="rounded p-1 text-slate-500 hover:text-slate-200 disabled:opacity-50"
        >
          <RefreshCw size={12} aria-hidden="true" />
        </button>
      </div>
      <ul className="divide-y divide-line/70 sm:grid sm:grid-cols-2 sm:divide-x sm:divide-y-0 xl:grid-cols-3">
        {jobs.slice(0, 3).map((job) => (
          <li key={job.id} className="min-w-0 px-3 py-2.5">
            <div className="flex items-center justify-between gap-2">
              <p className="truncate text-[10px] font-medium text-slate-300">
                {jobTypeLabel(job.job_type)}
              </p>
              <StatusBadge status={job.status} />
            </div>
            <p className="mt-1 truncate text-[10px] text-slate-500">{job.message}</p>
            {job.status === "running" && (
              <div
                className="mt-2 h-1 overflow-hidden rounded-full bg-slate-800"
                role="progressbar"
                aria-label={`${jobTypeLabel(job.job_type)} progress`}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={job.progress}
              >
                <div
                  className="h-full rounded-full bg-indigo-400 transition-[width]"
                  style={{ width: `${job.progress}%` }}
                />
              </div>
            )}
            {job.error_message && (
              <p className="mt-1 line-clamp-2 text-[10px] text-rose-300">
                {job.error_message}
              </p>
            )}
            {job.status === "pending" && (
              <button
                type="button"
                onClick={() =>
                  void jobsApi
                    .cancel(job.id)
                    .then(() => refresh())
                    .catch((reason: unknown) =>
                      setError(
                        reason instanceof Error
                          ? reason.message
                          : "The queued job could not be cancelled."
                      )
                    )
                }
                className="mt-1 inline-flex items-center gap-1 text-[10px] text-slate-500 hover:text-rose-300"
              >
                <XCircle size={12} aria-hidden="true" /> Cancel pending job
              </button>
            )}
          </li>
        ))}
      </ul>
      {error && <p className="px-3 pb-2 text-[10px] text-amber-200">{error}</p>}
    </section>
  );
}

function jobTypeLabel(jobType: BackgroundJob["job_type"]): string {
  switch (jobType) {
    case "document_processing":
      return "Document processing";
    case "document_indexing":
      return "Document indexing";
    case "evaluation":
      return "Evaluation";
    case "experiment":
      return "Experiment";
  }
}
