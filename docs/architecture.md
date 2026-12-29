# Architecture

## Scope and boundaries

Phase 0 provides the initial API application and frontend shell. Phase 1 strengthens the backend foundation with readiness, public application information, sanitized runtime status, consistent error responses, request logging, and organized repository/service/schema layers.

Phase 2 adds document upload, extraction, chunking, persistence, and document lifecycle APIs. Phase 3 adds Ollama embeddings, persistent ChromaDB indexing, semantic retrieval, and source-grounded chat. Phase 4 adds SQLite-backed evaluation datasets, per-sample evaluation runs, and RAGAS metrics. Phase 5 connects these APIs to the React application. Phase 6 adds model comparisons, reusable experiments, persisted performance records, advanced analytics, and downloadable reports. Phase 7 adds Alembic migrations, durable in-process background jobs, model discovery, request limits, structured job observability, and container deployment.

## Backend

`app.main` creates the FastAPI application, configures CORS and request logging, registers centralized exception handlers and versioned routers, and initializes the database during application lifespan. Settings are loaded from environment variables and `backend/.env`; validated defaults keep runtime data under the project-level `storage/` directory. CORS accepts explicit HTTP(S) origins; wildcard origins are rejected.

### System API

- `GET /api/v1/health` reports database and Ollama availability; database failure returns HTTP 503.
- `GET /api/v1/ready` reports database and Ollama availability; database failure returns HTTP 503. Ollama is optional and its outage alone does not block API readiness.
- `GET /api/v1/info` returns the configured public application name and versions.
- `GET /api/v1/status` returns environment, log level, database engine, whether a custom database URL is configured, and the number of CORS origins. It never returns the database URL or credentials.

Errors share a JSON shape with stable error codes and safe messages. Validation responses omit raw submitted values. Request logs contain a generated request ID, route template (not the raw URL or query string), status, and duration. Unhandled exception logs include the exception type, not exception text or traceback that could contain secrets.

The SQLAlchemy engine uses pre-ping, SQLite foreign-key enforcement, configurable busy timeout, and a session factory with request-scoped cleanup through `get_db`. Database startup applies Alembic migrations. Compatible unversioned Phase 0–6 `create_all` databases are column-validated, stamped at the Phase 6 baseline, and upgraded additively; existing data is not dropped or rebuilt. A fresh database upgrades from the empty schema. The baseline downgrade deliberately refuses to drop application tables; the jobs-table downgrade refuses while job records exist. `Base` defines stable constraint naming conventions. `Document`, `DocumentChunk`, and `DocumentIndex` persist source documents, chunks, and vector-index state. `EvaluationDatasetRecord` and `EvaluationSample` persist curated evaluation inputs. `EvaluationRun` and `EvaluationResult` preserve run configuration, per-sample generated answers, retrieved contexts, nullable metric values, and safe failure messages. Dataset deletion is restricted while runs reference the dataset; deleting a sample preserves prior result snapshots and clears the optional sample foreign key.

### Document ingestion

`DocumentService` coordinates document storage, `DocumentRepository`, format-specific extractors, and configurable text chunking. Uploads stream from FastAPI's spooled file to a generated temporary file while enforcing a byte limit and computing SHA-256; a UUID-based filename is atomically moved into `storage/documents/` before its database record is committed. Database uniqueness on the digest prevents duplicate uploads, including concurrent attempts. If database persistence fails, the newly stored file is removed.

The upload route checks allowed extensions, PDF signatures, DOCX ZIP structure and expanded size, and UTF-8 text validity. Original names are normalized and stripped of path components and unsafe characters. API schemas intentionally omit `file_path` and the content digest.

PDF, DOCX, TXT, and Markdown extractors return page-aware text; PDF page numbers are retained, while formats without stable page boundaries use `null`. Empty or corrupt documents fail processing. Chunking is character-size configurable, prefers paragraph/line/sentence/word boundaries, supports overlap, avoids empty chunks, and stores source filename/type metadata with each unique chunk ID.

Documents transition through `uploaded` → `processing` → `processed` or `failed`. Processing uses an atomic database claim, so competing requests cannot process the same document concurrently; a completed document is returned idempotently. Extracted chunks and processed status commit together, preserving existing chunks on failure. Failed processing records a safe error message. Deletion first moves a file to a private trash directory, removes the record and cascading chunks, then purges the staged file; database failure restores the file.

The configured maximum upload size is enforced both against file bytes and at the ASGI request-body layer before multipart parsing. Other request bodies have a configurable byte cap. PDF page count, DOCX expanded archive size, and extracted text length also have limits. Existing synchronous process/index routes remain available; the frontend uses persisted background jobs to avoid holding requests open for long-running work.

### Retrieval-augmented generation

`DocumentService` first commits extracted chunks and the `processed` state, then attempts indexing. `DocumentIndexingService` persists its independent state transitions (`indexing` → `indexed` or `failed`), computes embeddings in configurable batches using LangChain's `OllamaEmbeddings`, and upserts stable chunk IDs into ChromaDB. Existing vector IDs are reused on ordinary retries; the explicit re-index endpoint forces updates. Failed indexing never changes a successfully processed document to `failed`. Vector deletion is attempted before database/file deletion; failed vector cleanup prevents the document delete and leaves an index failure that can be retried.

ChromaDB uses a persistent local client under `CHROMADB_PERSIST_DIRECTORY`, with telemetry disabled and cosine distance. Embeddings are supplied directly, so ChromaDB does not invoke a second embedding provider. Collections are isolated by embedding model and dimension. Only chunk text and the minimum retrieval metadata (document ID, original filename, chunk index, and page number when available) are stored in Chroma.

`RetrievalService` supports Chroma cosine search, SQLite-backed BM25, and normalized weighted hybrid ranking over indexed chunks. It applies document filters and a configurable similarity threshold while retaining chunk/page/file metadata. Optional BM25 reranking is dependency-free and locally executable; it is a lexical ranker, not a cross-encoder. `RAGPipeline` enriches retrieval with recent user-turn context and constructs a JSON-encoded source context and a prompt that treats retrieved text as untrusted data, requires evidence-based answers, and requests `[n]` citations. With no relevant context it returns a no-context response without invoking the LLM. `LLMService` uses LangChain's Ollama chat integration by default and supports the Gemini Developer API when configured. Secrets and prompt content are not logged. Chat remains synchronous and has no streaming endpoint. Document processing/indexing, evaluation, and experiment work can run through persisted background jobs; the backward-compatible synchronous API routes remain available.

### Evaluation datasets and RAGAS

`EvaluationDatasetService` validates sample requests and complete CSV/JSON imports before writing them through `EvaluationDatasetRepository`. Imports accept UTF-8 (including BOM), require a `question`, and allow `ground_truth`, `expected_context`, and JSON-object `metadata`. `MAX_EVALUATION_SAMPLES` and `EVALUATION_IMPORT_MAX_SIZE_MB` bound dataset work. Sample mutations are scoped to their dataset; evaluation results retain the exact reference, generated answer, and retrieved text used by the run.

`EvaluationService` snapshots the dataset samples, records a `running` row, and sends each question through the existing `RAGPipeline`. It maps the resulting question, answer, retrieved contexts, ground-truth reference, and optional expected contexts into RAGAS `SingleTurnSample` / `EvaluationDataset` values. RAGAS 0.4.4 collection metrics run individually through `.ascore(...)`: `Faithfulness`, `AnswerRelevancy`, `ContextPrecision`, `ContextRecall`, and `AnswerCorrectness`. Context relevance, citation accuracy, retrieval hit rate, and MRR are deterministic application-level metrics and are persisted separately from RAGAS scores. Reference-dependent values remain unavailable when required ground truth or expected contexts are missing. An adapter provides the application's validated Ollama `EmbeddingService` to RAGAS and builds the evaluator LLM through RAGAS `llm_factory` with Instructor structured output. Ollama uses `/v1` on `OLLAMA_BASE_URL`; Gemini uses Google's OpenAI-compatible endpoint with `GEMINI_API_KEY`. Evaluator provider/model may be configured independently from the generation model.

Reference-dependent context metrics are left unavailable if a sample lacks `ground_truth`; faithfulness is unavailable when retrieval yields no contexts. `expected_context` is retained as curated data but is not treated as a reference answer. Individual score failures and metric timeouts leave their score fields null and do not discard other sample scores. Scores are clamped to the documented 0–1 output range and non-finite outputs become failures. Available score averages exclude nulls; execution-time average includes recorded sample attempts. A run is `partial` if any sample has unavailable metrics or fails, and `failed` if no sample produced a score. No ground truth or score is fabricated.

Evaluation runs commit each sample result as it completes. The existing synchronous endpoint remains for API compatibility; an additive job endpoint queues the same evaluation service and reports sample progress. Concurrent dataset edits do not alter the in-memory sample snapshot for an active run. RAG generation uses the existing `AI_TIMEOUT_SECONDS`; each RAGAS metric has an `EVALUATION_TIMEOUT_SECONDS` timeout. External LLM and embedding calls are not logged with their prompt or payload.

### Comparisons, experiments, analytics, and reports

Alembic manages the model comparison, experiment, performance, and background-job tables. Existing evaluation and document rows are not rebuilt or altered.

A comparison executes one persisted evaluation run per selected provider/model pair. All variants use the same dataset snapshot and shared metrics, retrieval settings, and evaluator configuration. Experiments persist that configuration and selected model pairs before execution, then reuse the same comparison execution service. Existing execution endpoints remain synchronous; the UI queues experiments as durable jobs. Jobs are atomically claimed, use a unique key for active-work deduplication, store progress and linked results, and heartbeat while provider calls run. A pending job can be cancelled; a claimed synchronous provider operation is not reported cancelled because it cannot be safely interrupted. Pending jobs resume after restart. Expired running leases are marked failed with an outcome-uncertain message instead of being replayed, since external or database side effects may already exist. A model/provider failure is recorded for that selection without fabricating scores.

Each evaluation sample and chat request records available retrieval, generation, evaluation, and total durations. Input/output token counts are stored only when the provider returns usage metadata. Failed and partial operations are represented by explicit statuses; unsupported timing or usage values remain null. Analytics query these persisted records and evaluation results, optionally bounded by date for trends, models, datasets, and performance. Averages exclude null metric/token values. Job logs include job identifier/type and exception type only; document contents, prompts, request bodies, API keys, and provider error details are not logged.

`GET /api/v1/models/ollama` uses the configured Ollama SDK client with a bounded discovery timeout. It returns currently available model identifiers and manually configured chat/embedding/evaluation model names with availability flags. When Ollama is unavailable it returns a safe unavailable status; manual entry remains enabled. Gemini remains manually configured and no Gemini API key is exposed.

CSV and JSON exports stream sample rows in bounded pages. PDF exports are summary reports generated with ReportLab. All formats include real persisted values only; report filenames use generated resource UUIDs, and exported model metadata excludes credentials and private configuration.

RAGAS metrics use Instructor JSON mode. A configured, bounded retry applies only to Instructor structured-output failures and transient connection, timeout, server, or rate-limit errors. Retries do not convert failures to scores: after attempts are exhausted, the affected metric remains null with a metric-specific error while other successful metric values are retained. See [phase-6.md](phase-6.md) for endpoint contracts and operational details.

## Frontend

The React application uses React Router for the workspace sections and a shared responsive layout. `services/http.ts` centralizes the `VITE_API_BASE_URL`, JSON request handling, safe API error parsing, and multipart uploads; typed service modules match the document, chat, dataset, evaluation, system, comparison, experiment, job, model, analytics, and report APIs. `useAsyncResource` provides local loading/error/refresh state without a global data cache, and the toast provider reports mutation outcomes.

Documents, chat, evaluation, dataset management, dashboard, analytics, model comparison, experiment management, and settings pages display live backend responses only. A shared activity panel polls persisted job records, shows progress/failure details, and allows pending-job cancellation. Model selectors suggest discovered Ollama models while preserving free-text entry and Gemini selection. Recharts visualizations are built from saved evaluation summaries and analytics records; unavailable/null metric scores remain absent rather than becoming zero. Chat output uses `react-markdown` without raw HTML support, and source cards display returned chunk content and citation metadata. Upload and destructive operations are confirmed or report backend errors explicitly.

The browser API base defaults to `http://127.0.0.1:8000/api/v1` and can be changed with `frontend/.env` (`VITE_API_BASE_URL`). Health/readiness expose Ollama availability and the model-discovery endpoint exposes model identifiers, never credentials. Evaluation, document, and experiment jobs are polled from persisted job state; chat requests remain synchronous.

## Local data and configuration

Copy `backend/.env.example` to `backend/.env` for local overrides. Configuration validates log level, API prefix, SQLite URL, CORS origins, SQLite timeout, request/upload limits, chunk size/overlap, AI provider, model settings, evaluation limits/timeouts/retries, job lease timeout, and Gemini key requirements. `MAX_REQUEST_SIZE_MB` and `MAX_UPLOAD_SIZE_MB` bound API bodies; `BACKGROUND_JOB_LEASE_SECONDS` controls startup recovery of stale jobs; `MODEL_DISCOVERY_TIMEOUT_SECONDS` bounds Ollama discovery. `MAX_PDF_PAGES`, `MAX_DOCX_UNCOMPRESSED_SIZE_MB`, and `MAX_EXTRACTED_TEXT_CHARS` bound document ingestion; `CHUNK_SIZE` and `CHUNK_OVERLAP` configure chunking. RAG and RAGAS variables are documented in [api.md](api.md). The frontend's `VITE_API_BASE_URL` points to the versioned API and has no credentials. Never commit `.env` files or credentials. SQLite runtime data, uploaded files, evaluation datasets, and persistent Chroma vectors are stored below `storage/` or the ignored `evaluation_datasets/` workspace.

There is no authentication. Local development and the provided Compose configuration bind ports to localhost. Remote deployments must place the API behind an appropriate authentication/network boundary, configure explicit CORS origins, and mount a persistent writable data volume. Docker images contain neither Ollama nor Gemini; configure external providers using `OLLAMA_BASE_URL` and `GEMINI_API_KEY`. The frontend Vite API URL is embedded at image build time.

## Verification (Windows PowerShell)

From the project root:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest backend\tests -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
npm --prefix frontend run typecheck
npm --prefix frontend run test
npm --prefix frontend run build
```

In another terminal, call health and readiness endpoints with `Invoke-RestMethod` as shown in the README. The API reference is in [api.md](api.md); Phase 6 workflows and report details are in [phase-6.md](phase-6.md). Backend tests use temporary SQLite databases, temporary storage, mocked model providers, and isolated persistent Chroma directories. They cover extraction, upload limits, indexing, vector persistence, retrieval, provider failures, chat citations, dataset CRUD/import, evaluation persistence and aggregation, partial metric failures/retries, comparisons, experiments, analytics, performance records, and report exports. Live Ollama RAG/chat and RAGAS tests require the service plus `llama3.2` and `nomic-embed-text`.
