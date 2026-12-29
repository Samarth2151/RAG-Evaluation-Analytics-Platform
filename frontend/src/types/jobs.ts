export type JobStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

export type JobType =
  | "document_processing"
  | "document_indexing"
  | "evaluation"
  | "experiment";

export interface JobResultReference {
  resource_type: "document" | "document_index" | "evaluation" | "experiment";
  resource_id: string;
  resource_status: string | null;
  resource_url: string;
}

export interface BackgroundJob {
  id: string;
  job_type: JobType;
  status: JobStatus;
  progress: number;
  message: string;
  result: JobResultReference | null;
  error_message: string | null;
  attempt_count: number;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}
