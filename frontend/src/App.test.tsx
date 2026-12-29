import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";

const apiMocks = vi.hoisted(() => ({
  listDocuments: vi.fn(),
  uploadDocument: vi.fn(),
  processDocument: vi.fn(),
  queueDocumentProcessing: vi.fn(),
  reindexDocument: vi.fn(),
  queueDocumentIndexing: vi.fn(),
  getDocument: vi.fn(),
  listChunks: vi.fn(),
  deleteDocument: vi.fn(),
  chatQuery: vi.fn(),
  listDatasets: vi.fn(),
  listSamples: vi.fn(),
  createDataset: vi.fn(),
  updateDataset: vi.fn(),
  deleteDataset: vi.fn(),
  addSample: vi.fn(),
  updateSample: vi.fn(),
  deleteSample: vi.fn(),
  importSamples: vi.fn(),
  listEvaluations: vi.fn(),
  getEvaluation: vi.fn(),
  runEvaluation: vi.fn(),
  queueEvaluation: vi.fn(),
  listResults: vi.fn(),
  getSummary: vi.fn(),
  listComparisons: vi.fn(),
  getComparison: vi.fn(),
  runComparison: vi.fn(),
  listExperiments: vi.fn(),
  createExperiment: vi.fn(),
  getExperiment: vi.fn(),
  runExperiment: vi.fn(),
  queueExperiment: vi.fn(),
  cancelExperiment: vi.fn(),
  listExperimentResults: vi.fn(),
  deleteExperiment: vi.fn(),
  analyticsOverview: vi.fn(),
  analyticsTrends: vi.fn(),
  analyticsModels: vi.fn(),
  analyticsDatasets: vi.fn(),
  analyticsPerformance: vi.fn(),
  downloadReport: vi.fn(),
  health: vi.fn(),
  readiness: vi.fn(),
  info: vi.fn(),
  status: vi.fn(),
  listJobs: vi.fn(),
  getJob: vi.fn(),
  cancelJob: vi.fn(),
  ollamaModels: vi.fn()
}));

vi.mock("./services/documents", () => ({
  documentsApi: {
    listAll: apiMocks.listDocuments,
    upload: apiMocks.uploadDocument,
    process: apiMocks.processDocument,
    queueProcessing: apiMocks.queueDocumentProcessing,
    reindex: apiMocks.reindexDocument,
    queueReindex: apiMocks.queueDocumentIndexing,
    get: apiMocks.getDocument,
    chunks: apiMocks.listChunks,
    remove: apiMocks.deleteDocument
  }
}));

vi.mock("./services/chat", () => ({
  chatApi: { query: apiMocks.chatQuery }
}));

vi.mock("./services/datasets", () => ({
  datasetsApi: {
    listAll: apiMocks.listDatasets,
    samplesAll: apiMocks.listSamples,
    create: apiMocks.createDataset,
    update: apiMocks.updateDataset,
    remove: apiMocks.deleteDataset,
    addSample: apiMocks.addSample,
    updateSample: apiMocks.updateSample,
    removeSample: apiMocks.deleteSample,
    import: apiMocks.importSamples
  }
}));

vi.mock("./services/evaluations", () => ({
  evaluationsApi: {
    listAll: apiMocks.listEvaluations,
    get: apiMocks.getEvaluation,
    run: apiMocks.runEvaluation,
    queue: apiMocks.queueEvaluation,
    resultsAll: apiMocks.listResults,
    summary: apiMocks.getSummary
  }
}));

vi.mock("./services/comparisons", () => ({
  comparisonsApi: {
    listAll: apiMocks.listComparisons,
    get: apiMocks.getComparison,
    run: apiMocks.runComparison
  }
}));

vi.mock("./services/experiments", () => ({
  experimentsApi: {
    listAll: apiMocks.listExperiments,
    create: apiMocks.createExperiment,
    get: apiMocks.getExperiment,
    run: apiMocks.runExperiment,
    queueRun: apiMocks.queueExperiment,
    cancel: apiMocks.cancelExperiment,
    results: apiMocks.listExperimentResults,
    remove: apiMocks.deleteExperiment
  }
}));

vi.mock("./services/analytics", () => ({
  analyticsApi: {
    overview: apiMocks.analyticsOverview,
    trends: apiMocks.analyticsTrends,
    models: apiMocks.analyticsModels,
    datasets: apiMocks.analyticsDatasets,
    performance: apiMocks.analyticsPerformance
  }
}));

vi.mock("./services/reports", () => ({
  reportsApi: {
    download: apiMocks.downloadReport,
    evaluation: apiMocks.downloadReport,
    comparison: apiMocks.downloadReport,
    experiment: apiMocks.downloadReport
  }
}));

vi.mock("./services/system", () => ({
  systemApi: {
    health: apiMocks.health,
    readiness: apiMocks.readiness,
    info: apiMocks.info,
    status: apiMocks.status
  }
}));

vi.mock("./services/jobs", () => ({
  jobsApi: {
    list: apiMocks.listJobs,
    get: apiMocks.getJob,
    cancel: apiMocks.cancelJob
  }
}));

vi.mock("./services/models", () => ({
  modelsApi: { ollama: apiMocks.ollamaModels }
}));

const documentRecord = {
  id: "doc-1",
  filename: "stored-report.pdf",
  original_filename: "report.pdf",
  file_type: "pdf",
  file_size: 4096,
  status: "processed",
  total_pages: 3,
  total_chunks: 2,
  created_at: "2026-01-10T10:00:00Z",
  updated_at: "2026-01-10T10:00:00Z",
  error_message: null,
  indexing_status: "indexed"
} as const;

const datasetRecord = {
  id: "dataset-1",
  name: "Support questions",
  description: "Curated references",
  sample_count: 1,
  created_at: "2026-01-10T10:00:00Z",
  updated_at: "2026-01-10T10:00:00Z"
} as const;

const sampleRecord = {
  id: "sample-1",
  dataset_id: "dataset-1",
  question: "Where is the support team based?",
  ground_truth: "The support team is based in London.",
  expected_context: null,
  metadata: {},
  created_at: "2026-01-10T10:00:00Z"
} as const;

const runRecord = {
  id: "run-1",
  dataset_id: "dataset-1",
  status: "completed",
  model_provider: "ollama",
  model_name: "llama3.2",
  evaluator_provider: "ollama",
  evaluator_model: "llama3.2",
  selected_metrics: ["faithfulness", "answer_relevancy", "context_precision", "context_recall"],
  total_samples: 1,
  completed_samples: 1,
  failed_samples: 0,
  started_at: "2026-01-10T10:00:00Z",
  completed_at: "2026-01-10T10:00:02Z",
  error_message: null,
  created_at: "2026-01-10T10:00:00Z"
} as const;

const summaryRecord = {
  evaluation_id: "run-1",
  status: "completed",
  total_samples: 1,
  completed_samples: 1,
  failed_samples: 0,
  average_faithfulness: 0.81,
  average_answer_relevancy: 0.72,
  average_context_precision: 0.63,
  average_context_recall: 0.54,
  average_execution_time: 2.5
} as const;

const resultRecord = {
  id: "result-1",
  evaluation_run_id: "run-1",
  sample_id: "sample-1",
  question: sampleRecord.question,
  generated_answer: "The support team is based in London.",
  reference_answer: sampleRecord.ground_truth,
  retrieved_contexts: ["The London team handles customer support."],
  faithfulness_score: 0.81,
  answer_relevancy_score: 0.72,
  context_precision_score: 0.63,
  context_recall_score: 0.54,
  execution_time: 2.5,
  status: "completed",
  error_message: null,
  created_at: "2026-01-10T10:00:02Z"
} as const;

const comparisonRecord = {
  id: "comparison-1",
  dataset_id: "dataset-1",
  selected_models: [
    { provider: "ollama", model_name: "llama3.2" },
    { provider: "gemini", model_name: "gemini-test" }
  ],
  configuration: {
    metrics: ["faithfulness"],
    top_k: 5,
    similarity_threshold: 0.15
  },
  status: "completed",
  created_at: "2026-01-10T10:00:00Z",
  completed_at: "2026-01-10T10:00:05Z",
  results: [
    {
      id: "comparison-result-1",
      model_provider: "ollama",
      model_name: "llama3.2",
      evaluation_run_id: "run-1",
      status: "completed",
      error_message: null,
      summary: summaryRecord,
      performance: {
        sample_count: 1,
        average_retrieval_seconds: 0.1,
        average_generation_seconds: 0.8,
        average_evaluation_seconds: 1.2,
        average_total_seconds: 2.5,
        average_input_tokens: null,
        average_output_tokens: null
      }
    }
  ]
} as const;

const experimentRecord = {
  id: "experiment-1",
  name: "Baseline comparison",
  description: null,
  dataset_id: "dataset-1",
  selected_models: comparisonRecord.selected_models,
  configuration: comparisonRecord.configuration,
  status: "created",
  created_at: "2026-01-10T10:00:00Z",
  started_at: null,
  completed_at: null,
  error_message: null,
  results: []
} as const;

const jobRecord = {
  id: "job-1",
  job_type: "evaluation",
  status: "pending",
  progress: 0,
  message: "Queued",
  result: null,
  error_message: null,
  attempt_count: 0,
  created_at: "2026-01-10T10:00:00Z",
  started_at: null,
  completed_at: null
} as const;

beforeEach(() => {
  vi.resetAllMocks();
  apiMocks.listDocuments.mockResolvedValue([documentRecord]);
  apiMocks.uploadDocument.mockResolvedValue(documentRecord);
  apiMocks.processDocument.mockResolvedValue(documentRecord);
  apiMocks.queueDocumentProcessing.mockResolvedValue(jobRecord);
  apiMocks.reindexDocument.mockResolvedValue({
    document_id: documentRecord.id,
    status: "indexed",
    embedding_model: "nomic-embed-text",
    indexed_chunk_count: 2,
    error_message: null,
    updated_at: documentRecord.updated_at
  });
  apiMocks.queueDocumentIndexing.mockResolvedValue({
    ...jobRecord,
    job_type: "document_indexing"
  });
  apiMocks.getDocument.mockResolvedValue(documentRecord);
  apiMocks.listChunks.mockResolvedValue({
    items: [
      {
        id: "chunk-1",
        document_id: documentRecord.id,
        chunk_index: 0,
        content: "The source text from the report.",
        page_number: 1,
        metadata: {},
        created_at: documentRecord.created_at
      }
    ],
    total: 1,
    offset: 0,
    limit: 100
  });
  apiMocks.deleteDocument.mockResolvedValue(undefined);
  apiMocks.chatQuery.mockResolvedValue({
    answer: "The report says **service uptime is 99.9%**.",
    sources: [
      {
        citation: "[1]",
        chunk_id: "chunk-1",
        document_id: documentRecord.id,
        filename: documentRecord.original_filename,
        page_number: 1,
        similarity: 0.91
      }
    ],
    retrieved_chunks: [
      {
        chunk_id: "chunk-1",
        document_id: documentRecord.id,
        filename: documentRecord.original_filename,
        page_number: 1,
        content: "The report records 99.9% uptime.",
        similarity: 0.91
      }
    ],
    model: "llama3.2",
    provider: "ollama",
    response_time: 1.25
  });
  apiMocks.listDatasets.mockResolvedValue([datasetRecord]);
  apiMocks.listSamples.mockResolvedValue([sampleRecord]);
  apiMocks.createDataset.mockResolvedValue({ ...datasetRecord, id: "dataset-2" });
  apiMocks.updateDataset.mockResolvedValue(datasetRecord);
  apiMocks.deleteDataset.mockResolvedValue(undefined);
  apiMocks.addSample.mockResolvedValue({
    items: [sampleRecord],
    total: 1,
    offset: 0,
    limit: 1
  });
  apiMocks.updateSample.mockResolvedValue(sampleRecord);
  apiMocks.deleteSample.mockResolvedValue(undefined);
  apiMocks.importSamples.mockResolvedValue({
    items: [sampleRecord],
    total: 1,
    offset: 0,
    limit: 1
  });
  apiMocks.listEvaluations.mockResolvedValue([runRecord]);
  apiMocks.getEvaluation.mockResolvedValue(runRecord);
  apiMocks.runEvaluation.mockResolvedValue(runRecord);
  apiMocks.queueEvaluation.mockResolvedValue(jobRecord);
  apiMocks.listResults.mockResolvedValue([resultRecord]);
  apiMocks.getSummary.mockResolvedValue(summaryRecord);
  apiMocks.listComparisons.mockResolvedValue([]);
  apiMocks.getComparison.mockResolvedValue(comparisonRecord);
  apiMocks.runComparison.mockResolvedValue(comparisonRecord);
  apiMocks.listExperiments.mockResolvedValue([]);
  apiMocks.createExperiment.mockResolvedValue(experimentRecord);
  apiMocks.getExperiment.mockResolvedValue(experimentRecord);
  apiMocks.runExperiment.mockResolvedValue({
    ...experimentRecord,
    status: "completed",
    results: comparisonRecord.results
  });
  apiMocks.queueExperiment.mockResolvedValue({
    ...jobRecord,
    job_type: "experiment"
  });
  apiMocks.cancelExperiment.mockResolvedValue({
    ...experimentRecord,
    status: "cancelled"
  });
  apiMocks.listExperimentResults.mockResolvedValue([]);
  apiMocks.deleteExperiment.mockResolvedValue(undefined);
  apiMocks.analyticsOverview.mockResolvedValue({
    total_evaluation_runs: 1,
    completed_evaluation_runs: 1,
    partial_evaluation_runs: 0,
    failed_evaluation_runs: 0,
    total_samples: 1,
    completed_samples: 1,
    failed_samples: 0,
    average_faithfulness: 0.81,
    average_answer_relevancy: 0.72,
    average_context_precision: 0.63,
    average_context_recall: 0.54,
    comparison_count: 0,
    experiment_count: 0
  });
  apiMocks.analyticsTrends.mockResolvedValue({
    items: [
      {
        evaluation_id: "run-1",
        dataset_id: "dataset-1",
        model_provider: "ollama",
        model_name: "llama3.2",
        status: "completed",
        created_at: runRecord.created_at,
        total_samples: 1,
        completed_samples: 1,
        failed_samples: 0,
        average_faithfulness: 0.81,
        average_answer_relevancy: 0.72,
        average_context_precision: 0.63,
        average_context_recall: 0.54
      }
    ],
    total: 1,
    start_date: null,
    end_date: null
  });
  apiMocks.analyticsModels.mockResolvedValue({
    items: [
      {
        model_provider: "ollama",
        model_name: "llama3.2",
        evaluation_runs: 1,
        total_samples: 1,
        average_faithfulness: 0.81,
        average_answer_relevancy: 0.72,
        average_context_precision: 0.63,
        average_context_recall: 0.54,
        average_response_seconds: 0.8,
        average_input_tokens: null,
        average_output_tokens: null
      }
    ],
    total: 1,
    offset: 0,
    limit: 100
  });
  apiMocks.analyticsDatasets.mockResolvedValue({
    items: [
      {
        dataset_id: "dataset-1",
        dataset_name: "Support questions",
        evaluation_runs: 1,
        total_samples: 1,
        completed_samples: 1,
        failed_samples: 0,
        average_faithfulness: 0.81,
        average_answer_relevancy: 0.72,
        average_context_precision: 0.63,
        average_context_recall: 0.54
      }
    ],
    total: 1,
    offset: 0,
    limit: 100
  });
  apiMocks.analyticsPerformance.mockResolvedValue({
    request_count: 1,
    failure_count: 0,
    partial_count: 0,
    average_retrieval_seconds: 0.1,
    average_generation_seconds: 0.8,
    average_evaluation_seconds: 1.2,
    average_total_seconds: 2.5,
    average_input_tokens: null,
    average_output_tokens: null,
    models: [
      {
        model_provider: "ollama",
        model_name: "llama3.2",
        request_count: 1,
        failure_count: 0,
        partial_count: 0,
        average_retrieval_seconds: 0.1,
        average_generation_seconds: 0.8,
        average_evaluation_seconds: 1.2,
        average_total_seconds: 2.5,
        average_input_tokens: null,
        average_output_tokens: null
      }
    ],
    model_total: 1,
    offset: 0,
    limit: 100
  });
  apiMocks.downloadReport.mockResolvedValue(undefined);
  apiMocks.listJobs.mockResolvedValue({
    items: [],
    total: 0,
    offset: 0,
    limit: 5
  });
  apiMocks.getJob.mockResolvedValue(jobRecord);
  apiMocks.cancelJob.mockResolvedValue({ ...jobRecord, status: "cancelled" });
  apiMocks.ollamaModels.mockResolvedValue({
    provider: "ollama",
    status: "available",
    models: [
      { name: "llama3.2", available: true, configured_for: ["chat"] },
      { name: "nomic-embed-text", available: true, configured_for: ["embedding"] }
    ],
    error_message: null
  });
  apiMocks.health.mockResolvedValue({
    status: "ok",
    api_version: "v1",
    database: "connected",
    ollama: "available"
  });
  apiMocks.readiness.mockResolvedValue({
    status: "ready",
    api_version: "v1",
    database: "connected",
    ollama: "available"
  });
  apiMocks.info.mockResolvedValue({
    name: "RAG Evaluation Platform",
    version: "0.1.0",
    api_version: "v1"
  });
  apiMocks.status.mockResolvedValue({
    status: "configured",
    name: "RAG Evaluation Platform",
    version: "0.1.0",
    api_version: "v1",
    environment: "test",
    log_level: "INFO",
    database_engine: "sqlite",
    custom_database_url: false,
    cors_origin_count: 1
  });
});

function renderAt(path = "/") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>
  );
}

describe("application shell and page integrations", () => {
  it("renders navigation and moves between workspace pages", async () => {
    const user = userEvent.setup();
    renderAt();

    expect(await screen.findByRole("heading", { name: "Good to have you here." })).toBeInTheDocument();
    for (const label of ["Dashboard", "Documents", "RAG Chat", "Evaluation", "Datasets", "Model comparison", "Experiments", "Analytics", "Settings"]) {
      expect(screen.getAllByRole("link", { name: label }).length).toBeGreaterThan(0);
    }
    await user.click(screen.getAllByRole("link", { name: "Settings" })[0]);
    expect(await screen.findByRole("heading", { name: "Settings" })).toBeInTheDocument();
  });

  it("shows dashboard counts and scores from API responses", async () => {
    apiMocks.listDocuments.mockResolvedValue([
      documentRecord,
      { ...documentRecord, id: "doc-2", status: "uploaded", indexing_status: "not_indexed" }
    ]);
    renderAt();

    expect(await screen.findByText("Indexed documents")).toBeInTheDocument();
    expect(screen.getByText("Evaluation runs")).toBeInTheDocument();
    expect(screen.getByText("0.810")).toBeInTheDocument();
    expect(screen.getByText("Backend health")).toBeInTheDocument();
  });

  it("shows persisted background job progress and failures", async () => {
    apiMocks.listJobs.mockResolvedValue({
      items: [
        {
          ...jobRecord,
          job_type: "document_processing",
          status: "running",
          progress: 35,
          message: "Extracting document text"
        },
        {
          ...jobRecord,
          id: "job-failed",
          status: "failed",
          error_message: "The provider is unavailable."
        }
      ],
      total: 2,
      offset: 0,
      limit: 5
    });
    renderAt();

    expect(await screen.findByRole("region", { name: "Background job activity" })).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "Document processing progress" })).toHaveAttribute("aria-valuenow", "35");
    expect(screen.getByText("The provider is unavailable.")).toBeInTheDocument();
  });

  it("lists documents and uploads a supported file", async () => {
    const user = userEvent.setup();
    renderAt("/documents");
    expect(await screen.findByText("report.pdf")).toBeInTheDocument();

    const file = new File(["report"], "new-report.txt", { type: "text/plain" });
    await user.upload(screen.getByLabelText("Choose a document file"), file);
    await waitFor(() => expect(apiMocks.uploadDocument).toHaveBeenCalledWith(file, expect.any(Function)));
    expect(await screen.findByText(/Document uploaded/)).toBeInTheDocument();
  });

  it("shows an actionable document API error", async () => {
    apiMocks.listDocuments.mockRejectedValue(new Error("Backend is unavailable."));
    renderAt("/documents");
    expect(await screen.findByRole("alert")).toHaveTextContent("Backend is unavailable.");
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("sends chat questions and renders Markdown with retrieved source citations", async () => {
    const user = userEvent.setup();
    renderAt("/rag-chat");
    const prompt = await screen.findByLabelText("Ask a question about your documents");
    await user.type(prompt, "What was the service uptime?");
    await user.click(screen.getByRole("button", { name: "Send question" }));

    expect(await screen.findByText(/The report says/)).toBeInTheDocument();
    expect(screen.getByText("service uptime is 99.9%")).toBeInTheDocument();
    expect(screen.getByText(/Retrieved sources · 1/)).toBeInTheDocument();
    expect(screen.getByText(/\[1\] report\.pdf · page 1/)).toBeInTheDocument();
    expect(apiMocks.chatQuery).toHaveBeenCalledWith(
      expect.objectContaining({ question: "What was the service uptime?", top_k: 5 })
    );
  });

  it("creates datasets and adds question/reference samples", async () => {
    const user = userEvent.setup();
    renderAt("/datasets");
    expect(await screen.findByText("Support questions")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "New dataset" }));
    await user.type(screen.getByLabelText(/Dataset name/), "New references");
    const datasetDialog = screen.getByRole("dialog", { name: "Create dataset" });
    await user.click(within(datasetDialog).getByRole("button", { name: "Create dataset" }));
    await waitFor(() =>
      expect(apiMocks.createDataset).toHaveBeenCalledWith({
        name: "New references",
        description: null
      })
    );
    expect(await screen.findByText("Dataset created.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Add sample" }));
    const sampleDialog = screen.getByRole("dialog", { name: "Add evaluation sample" });
    await user.click(within(sampleDialog).getByRole("button", { name: "Add sample" }));
    await user.type(screen.getByLabelText(/Question/), "When was the system launched?");
    await user.type(screen.getByLabelText(/Ground-truth answer/), "It launched in 2024.");
    await user.click(within(sampleDialog).getByRole("button", { name: "Add sample" }));
    await waitFor(() =>
      expect(apiMocks.addSample).toHaveBeenCalledWith(
        "dataset-1",
        expect.objectContaining({
          question: "When was the system launched?",
          ground_truth: "It launched in 2024."
        })
      )
    );
  });

  it("renders selected evaluation scores and individual sample results", async () => {
    const user = userEvent.setup();
    renderAt("/evaluation");
    expect(await screen.findByText("Run details")).toBeInTheDocument();
    expect(await screen.findByText("0.810")).toBeInTheDocument();
    expect(await screen.findAllByText("The support team is based in London.")).toHaveLength(2);
    expect(screen.getByText("0.720")).toBeInTheDocument();
    expect(screen.getByText(/Time: 2\.50s/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Queue evaluation" }));
    await waitFor(() =>
      expect(apiMocks.queueEvaluation).toHaveBeenCalledWith(
        expect.objectContaining({
          dataset_id: "dataset-1",
          metrics: ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]
        })
      )
    );
  });

  it("shows truthful empty analytics and unsupported settings values", async () => {
    const user = userEvent.setup();
    renderAt("/analytics");
    expect(await screen.findByText("Evaluation score trends")).toBeInTheDocument();
    expect(screen.getByText("Sample success and failure")).toBeInTheDocument();
    await user.click(screen.getAllByRole("link", { name: "Settings" })[0]);
    expect((await screen.findAllByText("Not exposed by API")).length).toBe(3);
    expect(screen.getByText("RAG Evaluation Platform")).toBeInTheDocument();
    expect(screen.getAllByText(/connected/).length).toBeGreaterThan(0);
  });

  it("runs a model comparison with selected provider model identifiers", async () => {
    const user = userEvent.setup();
    renderAt("/comparisons");
    expect(await screen.findByRole("heading", { name: "Model comparison" })).toBeInTheDocument();
    await user.type(screen.getByLabelText("Model 1 identifier"), "llama3.2");
    await user.type(screen.getByLabelText("Model 2 identifier"), "gemini-test");
    await user.click(screen.getByRole("button", { name: "Run comparison" }));

    await waitFor(() =>
      expect(apiMocks.runComparison).toHaveBeenCalledWith(
        expect.objectContaining({
          dataset_id: "dataset-1",
          models: [
            { provider: "ollama", model_name: "llama3.2" },
            { provider: "gemini", model_name: "gemini-test" }
          ]
        })
      )
    );
    expect(await screen.findByText("llama3.2")).toBeInTheDocument();
    expect(screen.getByText("LLM latency")).toBeInTheDocument();
  });

  it("keeps model identifiers editable when Ollama discovery is unavailable", async () => {
    apiMocks.ollamaModels.mockRejectedValue(new Error("Ollama is offline."));
    const user = userEvent.setup();
    renderAt("/comparisons");

    const modelInput = await screen.findByLabelText("Model 1 identifier");
    expect(await screen.findByText("Ollama discovery is unavailable. Enter model identifiers manually.")).toBeInTheDocument();
    await user.type(modelInput, "manual-model");
    expect(modelInput).toHaveValue("manual-model");
  });

  it("creates and executes a saved experiment", async () => {
    const user = userEvent.setup();
    renderAt("/experiments");
    expect(await screen.findByRole("heading", { name: "Experiments" })).toBeInTheDocument();
    await user.type(screen.getByLabelText("Experiment name"), "Baseline sweep");
    await user.type(screen.getByLabelText("Model 1 identifier"), "llama3.2");
    await user.type(screen.getByLabelText("Model 2 identifier"), "gemini-test");
    await user.click(screen.getByRole("button", { name: "Save experiment" }));

    await waitFor(() =>
      expect(apiMocks.createExperiment).toHaveBeenCalledWith(
        expect.objectContaining({
          name: "Baseline sweep",
          dataset_id: "dataset-1"
        })
      )
    );
    await user.click(await screen.findByRole("button", { name: "Run experiment" }));
    await waitFor(() => expect(apiMocks.queueExperiment).toHaveBeenCalledWith("experiment-1"));
  });

  it("downloads evaluation reports through the typed report service", async () => {
    const user = userEvent.setup();
    renderAt("/evaluation");
    await screen.findByText("Run details");
    await user.click(screen.getByRole("button", { name: "Download CSV report" }));
    await waitFor(() =>
      expect(apiMocks.downloadReport).toHaveBeenCalledWith(
        "evaluations",
        "run-1",
        "csv"
      )
    );
  });
});
