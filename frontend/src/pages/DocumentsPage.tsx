import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  FileText,
  FileUp,
  FolderOpen,
  MoreHorizontal,
  RefreshCw,
  Search,
  Trash2
} from "lucide-react";

import EmptyState from "../components/EmptyState";
import PageHeader from "../components/PageHeader";
import Button from "../components/ui/Button";
import ConfirmDialog from "../components/ui/ConfirmDialog";
import ErrorState from "../components/ui/ErrorState";
import LoadingState from "../components/ui/LoadingState";
import Modal from "../components/ui/Modal";
import Panel from "../components/ui/Panel";
import StatusBadge from "../components/ui/StatusBadge";
import { useAsyncResource } from "../hooks/useAsyncResource";
import { useJobStatus } from "../hooks/useJobStatus";
import { useToast } from "../hooks/useToast";
import { documentsApi } from "../services/documents";
import type { DocumentChunk, DocumentRecord } from "../types/api";
import { formatBytes, formatDate } from "../utils/format";

const supportedExtensions = [".pdf", ".docx", ".txt", ".md"];

export default function DocumentsPage() {
  const { notify } = useToast();
  const fileInput = useRef<HTMLInputElement>(null);
  const loadDocuments = useCallback(() => documentsApi.listAll(), []);
  const { data: documents, loading, error, refresh } = useAsyncResource(loadDocuments);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [detailsId, setDetailsId] = useState<string | null>(null);
  const [detail, setDetail] = useState<DocumentRecord | null>(null);
  const [chunks, setChunks] = useState<DocumentChunk[]>([]);
  const [chunkTotal, setChunkTotal] = useState(0);
  const [detailsLoading, setDetailsLoading] = useState(false);
  const [detailsError, setDetailsError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<DocumentRecord | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [dragging, setDragging] = useState(false);
  const { data: activeJob } = useJobStatus(activeJobId);

  useEffect(() => {
    if (!activeJobId || activeJob?.id !== activeJobId) return;
    if (activeJob.status === "pending" || activeJob.status === "running") return;
    refresh();
    if (activeJob.result?.resource_type === "document" && detailsId === activeJob.result.resource_id) {
      setDetailsId(null);
    }
    setActiveJobId(null);
  }, [activeJobId, activeJob, detailsId, refresh]);

  const filteredDocuments = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    return (documents ?? []).filter((document) => {
      const matchesQuery =
        !normalized ||
        document.original_filename.toLowerCase().includes(normalized) ||
        document.filename.toLowerCase().includes(normalized);
      const matchesStatus =
        statusFilter === "all" ||
        document.status === statusFilter ||
        (statusFilter === "indexed" && document.indexing_status === "indexed");
      return matchesQuery && matchesStatus;
    });
  }, [documents, query, statusFilter]);

  useEffect(() => {
    if (!detailsId) return;
    let active = true;
    setDetailsLoading(true);
    setDetailsError(null);
    Promise.all([
      documentsApi.get(detailsId),
      documentsApi.chunks(detailsId, 0, 100)
    ])
      .then(([document, page]) => {
        if (!active) return;
        setDetail(document);
        setChunks(page.items);
        setChunkTotal(page.total);
      })
      .catch((reason: unknown) => {
        if (active) {
          setDetailsError(reason instanceof Error ? reason.message : "Could not load document details.");
        }
      })
      .finally(() => {
        if (active) setDetailsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [detailsId]);

  const upload = async (file: File) => {
    const extension = `.${file.name.split(".").pop()?.toLowerCase() ?? ""}`;
    if (!supportedExtensions.includes(extension)) {
      notify("error", "Choose a PDF, DOCX, TXT, or Markdown file.");
      return;
    }
    setUploading(true);
    setUploadProgress(0);
    try {
      await documentsApi.upload(file, setUploadProgress);
      notify("success", "Document uploaded. Process it to extract and index its content.");
      refresh();
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Document upload failed.");
    } finally {
      setUploading(false);
      setUploadProgress(null);
      if (fileInput.current) fileInput.current.value = "";
    }
  };

  const runDocumentAction = async (document: DocumentRecord, action: "process" | "reindex") => {
    setBusyId(document.id);
    try {
      const job =
        action === "process"
          ? await documentsApi.queueProcessing(document.id)
          : await documentsApi.queueReindex(document.id);
      setActiveJobId(job.id);
      notify(
        "info",
        action === "process"
          ? "Document processing queued."
          : "Document indexing queued."
      );
      refresh();
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Document action failed.");
      refresh();
    } finally {
      setBusyId(null);
    }
  };

  const removeDocument = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await documentsApi.remove(deleteTarget.id);
      notify("success", "Document deleted.");
      setDeleteTarget(null);
      refresh();
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Document could not be deleted.");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <>
      <PageHeader
        eyebrow="Knowledge sources"
        title="Documents"
        description="Upload source files, process their text, and review indexing status for retrieval."
      />

      <Panel className="mb-5">
        <button
          type="button"
          className={`flex w-full flex-col items-center justify-center rounded-xl border-2 border-dashed px-5 py-8 text-center transition ${
            dragging
              ? "border-indigo-300 bg-indigo-400/10"
              : "border-line hover:border-slate-600 hover:bg-white/[0.02]"
          }`}
          onClick={() => fileInput.current?.click()}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            const file = event.dataTransfer.files[0];
            if (file) void upload(file);
          }}
          aria-label="Upload document. Drop a file here or choose one."
        >
          <span className="mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/10 text-indigo-300">
            <FileUp size={19} aria-hidden="true" />
          </span>
          <span className="text-sm font-medium text-slate-200">
            {uploading ? "Uploading document..." : "Drop a document here or browse files"}
          </span>
          <span className="mt-1.5 text-[11px] text-slate-500">
            PDF, DOCX, TXT, or Markdown · processing and indexing run through the backend
          </span>
          {uploading && uploadProgress !== null && (
            <span className="mt-3 w-full max-w-xs">
              <span className="mb-1 block text-[10px] text-indigo-200">{uploadProgress}%</span>
              <span className="block h-1.5 overflow-hidden rounded-full bg-slate-800">
                <span
                  className="block h-full rounded-full bg-indigo-400 transition-all"
                  style={{ width: `${uploadProgress}%` }}
                />
              </span>
            </span>
          )}
        </button>
        <input
          ref={fileInput}
          type="file"
          accept=".pdf,.docx,.txt,.md"
          className="sr-only"
          aria-label="Choose a document file"
          disabled={uploading}
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) void upload(file);
          }}
        />
      </Panel>

      <Panel
        title={`Document library${documents ? ` · ${documents.length}` : ""}`}
        description="Search and filter the documents returned by your backend."
        action={
          <div className="flex gap-2">
            <label className="relative">
              <Search
                size={14}
                className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500"
                aria-hidden="true"
              />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search documents"
                aria-label="Search documents"
                className="h-9 w-40 rounded-lg border border-line bg-ink/70 pl-8 pr-3 text-xs text-slate-200 outline-none placeholder:text-slate-600 focus:border-indigo-400/50 sm:w-52"
              />
            </label>
            <select
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
              aria-label="Filter documents by status"
              className="h-9 rounded-lg border border-line bg-ink/70 px-2.5 text-xs text-slate-300 outline-none focus:border-indigo-400/50"
            >
              <option value="all">All status</option>
              <option value="uploaded">Uploaded</option>
              <option value="processed">Processed</option>
              <option value="failed">Failed</option>
              <option value="indexed">Indexed</option>
            </select>
            <Button
              aria-label="Refresh documents"
              onClick={refresh}
              className="px-2.5"
            >
              <RefreshCw size={14} aria-hidden="true" />
            </Button>
          </div>
        }
      >
        {loading ? (
          <LoadingState label="Loading documents..." />
        ) : error ? (
          <ErrorState message={error} onRetry={refresh} />
        ) : filteredDocuments.length === 0 ? (
          <EmptyState
            icon={documents?.length ? Search : FolderOpen}
            title={documents?.length ? "No matching documents" : "Your document space is clear"}
            description={
              documents?.length
                ? "Try another filename or status filter."
                : "Upload a PDF, DOCX, TXT, or Markdown file to get started."
            }
            compact
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left">
              <thead className="bg-white/[0.015] text-[10px] uppercase tracking-wider text-slate-600">
                <tr>
                  <th className="px-5 py-3 font-medium">Document</th>
                  <th className="px-4 py-3 font-medium">Processing</th>
                  <th className="px-4 py-3 font-medium">Indexing</th>
                  <th className="px-4 py-3 font-medium">Content</th>
                  <th className="px-4 py-3 font-medium">Added</th>
                  <th className="px-4 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/80">
                {filteredDocuments.map((document) => (
                  <tr key={document.id} className="hover:bg-white/[0.015]">
                    <td className="px-5 py-3.5">
                      <button
                        type="button"
                        className="flex max-w-[280px] items-center gap-3 text-left"
                        onClick={() => setDetailsId(document.id)}
                      >
                        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-500/10 text-indigo-300">
                          <FileText size={15} aria-hidden="true" />
                        </span>
                        <span className="min-w-0">
                          <span className="block truncate text-xs font-medium text-slate-200">
                            {document.original_filename}
                          </span>
                          <span className="mt-1 block text-[10px] uppercase text-slate-600">
                            {document.file_type} · {formatBytes(document.file_size)}
                          </span>
                        </span>
                      </button>
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={document.status} />
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusBadge status={document.indexing_status} />
                    </td>
                    <td className="px-4 py-3.5 text-xs text-slate-400">
                      {document.total_chunks} chunks
                      {document.total_pages !== null ? ` · ${document.total_pages} pages` : ""}
                    </td>
                    <td className="px-4 py-3.5 text-[11px] text-slate-500">
                      {formatDate(document.created_at)}
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex justify-end gap-1.5">
                        {document.status !== "processed" ? (
                          <Button
                            loading={busyId === document.id}
                            disabled={document.status === "processing"}
                            onClick={() => void runDocumentAction(document, "process")}
                            className="min-h-8 px-2.5 py-1.5"
                          >
                            Process
                          </Button>
                        ) : (
                          <Button
                            loading={busyId === document.id}
                            onClick={() => void runDocumentAction(document, "reindex")}
                            className="min-h-8 px-2.5 py-1.5"
                          >
                            <RefreshCw size={12} aria-hidden="true" />
                            Re-index
                          </Button>
                        )}
                        <Button
                          aria-label={`View details for ${document.original_filename}`}
                          onClick={() => setDetailsId(document.id)}
                          className="min-h-8 px-2 py-1.5"
                        >
                          <MoreHorizontal size={15} aria-hidden="true" />
                        </Button>
                        <Button
                          variant="ghost"
                          aria-label={`Delete ${document.original_filename}`}
                          onClick={() => setDeleteTarget(document)}
                          className="min-h-8 px-2 py-1.5 text-rose-300"
                        >
                          <Trash2 size={14} aria-hidden="true" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      {detailsId && (
        <Modal
          title={detail?.original_filename ?? "Document details"}
          onClose={() => setDetailsId(null)}
          size="max-w-3xl"
        >
          {detailsLoading ? (
            <LoadingState label="Loading document details..." />
          ) : detailsError ? (
            <ErrorState message={detailsError} />
          ) : detail ? (
            <div className="space-y-5">
              <div className="grid gap-3 sm:grid-cols-3">
                <DetailItem label="Processing status">
                  <StatusBadge status={detail.status} />
                </DetailItem>
                <DetailItem label="Indexing status">
                  <StatusBadge status={detail.indexing_status} />
                </DetailItem>
                <DetailItem label="File and chunks">
                  {formatBytes(detail.file_size)} · {detail.total_chunks} chunks
                </DetailItem>
                {detail.error_message && (
                  <p className="sm:col-span-3 rounded-lg border border-rose-400/15 bg-rose-400/[0.04] p-3 text-xs text-rose-200">
                    {detail.error_message}
                  </p>
                )}
              </div>
              <div>
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="text-xs font-semibold text-slate-200">Text chunks</h3>
                  <span className="text-[10px] text-slate-500">{chunkTotal} total</span>
                </div>
                {chunks.length === 0 ? (
                  <p className="rounded-lg border border-line p-4 text-xs text-slate-500">
                    No chunks are available. Process the document to extract text.
                  </p>
                ) : (
                  <div className="max-h-[45vh] space-y-2 overflow-y-auto">
                    {chunks.map((chunk) => (
                      <article key={chunk.id} className="rounded-lg border border-line bg-ink/50 p-3">
                        <p className="mb-2 text-[10px] font-medium text-indigo-200">
                          Chunk {chunk.chunk_index + 1}
                          {chunk.page_number !== null ? ` · page ${chunk.page_number}` : ""}
                        </p>
                        <p className="whitespace-pre-wrap text-xs leading-relaxed text-slate-400">
                          {chunk.content}
                        </p>
                      </article>
                    ))}
                    {chunkTotal > chunks.length && (
                      <p className="text-center text-[10px] text-slate-600">
                        Showing the first {chunks.length} of {chunkTotal} chunks.
                      </p>
                    )}
                  </div>
                )}
              </div>
            </div>
          ) : null}
        </Modal>
      )}

      {deleteTarget && (
        <ConfirmDialog
          title="Delete document?"
          description={`“${deleteTarget.original_filename}” and its indexed vectors will be deleted. This cannot be undone.`}
          onCancel={() => setDeleteTarget(null)}
          onConfirm={() => void removeDocument()}
          loading={deleting}
        />
      )}
    </>
  );
}

function DetailItem({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-line bg-white/[0.02] p-3">
      <p className="mb-2 text-[10px] uppercase tracking-wide text-slate-600">{label}</p>
      <div className="text-xs text-slate-300">{children}</div>
    </div>
  );
}
