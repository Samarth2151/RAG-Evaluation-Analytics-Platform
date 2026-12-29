# RAG Evaluation & Analytics Platform

A modular platform for evaluating retrieval-augmented generation systems. Phases 0–6 provide document ingestion, RAG, RAGAS evaluations, comparisons, experiments, analytics, and reports. Phase 7 adds Alembic migrations, durable background jobs, Ollama model discovery, request limits, structured job monitoring, and container deployment foundations.

## Technology stack

- **Backend:** Python 3.12+, FastAPI, Pydantic Settings, SQLAlchemy 2, Alembic, SQLite, LangChain, Ollama, ChromaDB, RAGAS 0.4.4, optional Google Gemini
- **Reports:** ReportLab for PDF; Python standard library for streamed CSV and JSON
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, React Router, Recharts, Lucide, React Markdown
- **Tests:** Pytest, Vitest, Testing Library

## Prerequisites

- Python 3.12 or newer (Python 3.13 is supported)
- Node.js 20 or newer and npm
- Docker Desktop / Docker Compose (optional, for container deployment)
- Windows PowerShell (commands below use PowerShell syntax)

## Setup

From the project root:

```powershell
Copy-Item backend\.env.example backend\.env
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
npm --prefix frontend install
```

If the Python 3.12 launcher is unavailable, use an installed Python 3.12+ executable to create the virtual environment.

## Run the backend

```powershell
.\.venv\Scripts\Activate.ps1
Set-Location backend
uvicorn app.main:app --reload
```

The API is served at `http://127.0.0.1:8000`; interactive API documentation is at `/docs`. Startup safely adopts an unversioned legacy SQLite database and applies Alembic upgrades before serving requests.

To inspect or explicitly apply migrations from the backend directory:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m alembic current
..\.venv\Scripts\python.exe -m alembic upgrade head
```

### Document processing

The API accepts PDF, DOCX, UTF-8 TXT, and Markdown files. The default file limit is 25 MiB and can be changed with `MAX_UPLOAD_SIZE_MB`. Uploads are stored under `storage\documents\` using generated names; the API never returns internal storage paths. Duplicate content is rejected. Processing is explicit. The frontend queues durable document-processing/indexing jobs and displays persisted progress; the existing synchronous `/process` and `/index` routes remain available for API compatibility. Successful extraction persists text chunks and PDF page numbers when available, then attempts vector indexing.

Processing now indexes chunks in persistent ChromaDB using Ollama's `nomic-embed-text` model. A failed embedding or vector operation is tracked separately from document extraction, so successfully processed text remains available for retry. Chat retrieves only indexed chunks and instructs the selected LLM to answer from cited source context.

Chat supports semantic vector, BM25 keyword, and hybrid retrieval, configurable top-K and vector weight, optional local BM25 reranking, and recent conversation context. The reranker is a light lexical pass and does not download a separate model. Evaluation and experiment requests can save retrieval strategy, top-K, threshold, reranking, and hybrid weight with their results.

See [docs/api.md](docs/api.md) for the document-index and chat APIs, error responses, and Windows examples.

### Evaluation datasets and RAGAS

Evaluation datasets and samples are stored in SQLite. Samples contain a question, an optional ground-truth answer, optional expected contexts, and JSON metadata. CSV and JSON imports are validated before any sample is committed. The existing `/evaluations/run` endpoint remains synchronous for API compatibility. The frontend queues evaluations through the background-job API, which sends each dataset question through the same RAG pipeline and scores generated answers and retrieved contexts with the RAGAS 0.4.4 collections API.

The existing faithfulness, answer relevancy, context precision, and context recall metrics remain available. RAGAS Answer Correctness is added, plus application-level Context Relevance, Citation Accuracy, Retrieval Hit Rate, and MRR. Reference-dependent scores remain unavailable when ground truth or expected contexts are absent; no values are fabricated. Provider and individual metric failures are stored on the run or result, allowing partial runs to be inspected. Scores are clamped to the documented 0–1 response range. Configure an evaluator provider/model separately from the generation model with `EVALUATION_PROVIDER` and `EVALUATION_MODEL`; when omitted, the configured chat provider/model is used. Background jobs persist progress and results; if a worker stops mid-operation, startup marks an expired lease failed with an outcome-uncertain warning instead of replaying work automatically.

See [docs/api.md](docs/api.md) for dataset CRUD/import formats, evaluation endpoints, metrics, and PowerShell examples.

### Ollama and models

Install and start [Ollama](https://ollama.com/download), then download the default local models:

```powershell
ollama pull llama3.2
ollama pull nomic-embed-text
```

The default chat provider is Ollama. `OLLAMA_BASE_URL`, `CHAT_MODEL`, and `EMBEDDING_MODEL` can be changed in `backend\.env`. ChromaDB persists vectors under `storage\chroma` by default. To use Gemini chat instead, set `LLM_PROVIDER=gemini` and provide `GEMINI_API_KEY`; the key is not returned by the API or written to application logs.

RAGAS evaluations use the configured provider by default. Set `EVALUATION_PROVIDER` and `EVALUATION_MODEL` to choose an independent judge; for Ollama, pull the selected model locally. `EVALUATION_TIMEOUT_SECONDS` sets a per-metric timeout. Dataset imports default to a 5 MiB limit and datasets to 1,000 samples. See [docs/api.md](docs/api.md) for supported metrics, CSV/JSON formats, status behavior, and evaluation examples.

### API endpoints

All endpoints are under `/api/v1`:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Liveness and SQLite/Ollama availability |
| `GET` | `/ready` | Readiness with SQLite and Ollama availability; returns HTTP 503 when SQLite is unavailable |
| `GET` | `/info` | Public application and API version information |
| `GET` | `/status` | Sanitized runtime configuration status (never returns the database URL) |
| `GET` | `/models/ollama` | Discover Ollama models and report configured model identifiers |
| `POST` | `/jobs/document-processing` | Queue document extraction and indexing |
| `POST` | `/jobs/document-indexing` | Queue safe, non-forced document indexing |
| `POST` | `/jobs/evaluations` | Queue a dataset evaluation |
| `POST` | `/jobs/experiments` | Queue a saved experiment |
| `GET` | `/jobs` | Paginated persisted job status and progress |
| `GET` | `/jobs/{job_id}` | Retrieve job status |
| `GET` | `/jobs/{job_id}/result` | Retrieve a linked resource result |
| `POST` | `/jobs/{job_id}/cancel` | Cancel a pending job only |
| `POST` | `/documents/{document_id}/index` | Re-index a processed document |
| `GET` | `/documents/{document_id}/index` | Read its vector indexing status |
| `POST` | `/chat/query` | Retrieve indexed chunks and generate a cited answer |
| `POST` | `/datasets` | Create an evaluation dataset |
| `GET` | `/datasets` | List evaluation datasets |
| `GET` | `/datasets/{dataset_id}` | Retrieve dataset metadata |
| `PUT` | `/datasets/{dataset_id}` | Update dataset metadata |
| `DELETE` | `/datasets/{dataset_id}` | Delete a dataset without evaluation runs |
| `POST` | `/datasets/{dataset_id}/samples` | Add one or multiple evaluation samples |
| `GET` | `/datasets/{dataset_id}/samples` | List evaluation samples |
| `POST` | `/datasets/{dataset_id}/import` | Import validated CSV or JSON samples |
| `PUT` | `/datasets/{dataset_id}/samples/{sample_id}` | Update an evaluation sample |
| `DELETE` | `/datasets/{dataset_id}/samples/{sample_id}` | Delete an evaluation sample |
| `POST` | `/evaluations/run` | Synchronously run selected RAGAS metrics (legacy-compatible) |
| `GET` | `/evaluations` | List evaluation runs |
| `GET` | `/evaluations/{evaluation_id}` | Retrieve a run |
| `GET` | `/evaluations/{evaluation_id}/results` | List per-sample results |
| `GET` | `/evaluations/{evaluation_id}/summary` | Read aggregate scores |

Use PowerShell to inspect service health and readiness:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/ready
Invoke-RestMethod http://127.0.0.1:8000/api/v1/info
Invoke-RestMethod http://127.0.0.1:8000/api/v1/status
```

Errors use a consistent JSON `error` object with a stable code, safe message, and optional validation details. Request logs are JSON and include a generated request ID, route template, status, and duration; query strings, headers, and request bodies are not logged.

## Run the frontend

In a separate terminal from the project root, optionally configure the API base URL:

```powershell
Copy-Item frontend\.env.example frontend\.env
```

The default is `http://127.0.0.1:8000/api/v1`. Set `VITE_API_BASE_URL` in `frontend\.env` if the backend runs elsewhere. Restart Vite after changing frontend environment variables.

Start the app:

```powershell
npm --prefix frontend run dev
```

The frontend connects to the existing API for:

- **Dashboard:** live document, indexing, evaluation, and backend-health totals plus latest persisted scores.
- **Documents:** PDF, DOCX, TXT, and Markdown upload, progress, search/filter, processing, re-indexing, chunk details, and deletion.
- **RAG Chat:** question submission, configurable retrieval settings, safe Markdown rendering, answer copy, and returned source evidence.
- **Evaluation:** dataset/metric selection, optional provider/model overrides, run history, aggregate metrics, and per-sample results.
- **Datasets:** dataset and sample CRUD, CSV/JSON import, and reference/context editing.
- **Analytics:** actual saved evaluation summaries, historical metric and sample outcome charts, and run-to-run score comparison.
- **Model comparison:** run the same dataset and retrieval/evaluation configuration against multiple Ollama or Gemini model selections.
- **Experiments:** persist reusable model/dataset/configuration selections, run them on demand, and review comparable results.
- **Advanced analytics:** date-filtered evaluation trends, model and dataset summaries, sample success/failure, stage timings, and available token usage.
- **Reports:** download evaluation, comparison, and experiment summaries/results as CSV, JSON, or PDF.
- **Settings:** backend health, readiness, SQLite and Ollama availability, API version, and sanitized runtime configuration. Model selectors include discovered Ollama models while remaining editable when discovery is unavailable.

No dashboard or chart data is fabricated. Model discovery returns Ollama model identifiers and availability only; it never returns API keys. The frontend does not display secrets.

The application uses `react-markdown` with raw HTML disabled for chat answers. Long document, evaluation, and experiment operations run as persisted background jobs, so progress is available after navigation or reload.

For screenshots, run the app with your own document and evaluation data and capture the relevant workspace page in the browser. Empty states are intentional when the API has no records; the project does not seed demonstration data.

## Testing and checks

```powershell
# Backend tests
.\.venv\Scripts\python.exe -m pytest backend\tests -q
.\.venv\Scripts\python.exe -m pip check
Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m alembic current
Set-Location ..

# Frontend type-check, tests, and production build
npm --prefix frontend run typecheck
npm --prefix frontend run test
npm --prefix frontend run build
npm --prefix frontend audit
```

The backend suite mocks AI providers by default. Local Ollama document/chat and RAGAS evaluation checks run only when `llama3.2` and `nomic-embed-text` are available. RAGAS retries are bounded by `EVALUATION_METRIC_RETRIES` (0–3 retries, default 1) and `EVALUATION_METRIC_RETRY_DELAY_SECONDS` (default 0.25 seconds); metric failures remain visible and their scores remain unavailable.

## Project structure

```text
backend/
  app/
    api/v1/       Versioned system, documents, chat, datasets, and evaluation routes
    core/         Settings, JSON/request logging, middleware, exceptions
    database/     SQLAlchemy engine, metadata base, session, and safe migration adoption
    models/       Document, evaluation, comparison, experiment, performance, and job SQLAlchemy models
    repositories/ Database, document, dataset, evaluation, analytics, and advanced repositories
    schemas/      Typed system, document, chat, evaluation, comparison, analytics, and experiment schemas
    services/     System, document, RAG, dataset, evaluation, analytics, comparison, experiment, report, and job services
      documents/  Upload storage, extraction, validation, chunking
      rag/        Embeddings, ChromaDB, indexing, retrieval, and generation
      evaluations/ RAGAS adapter, metric runner, dataset import and validation
      advanced/    Model comparison, experiment orchestration, analytics, and reports
    utils/
    main.py       FastAPI application
  tests/
  requirements.txt
  .env.example
frontend/
  src/
    assets/       Global styles
    components/   Shared interface components and controls
    hooks/        Local async-resource state and notifications
    layouts/      Responsive application shell
    pages/        Dashboard, documents, chat, evaluation, datasets, analytics, experiments, model comparison, settings
    services/     Typed HTTP client and API modules
    types/        API and navigation contracts
    utils/        Date, file-size, and metric formatting
    types/
storage/           Local SQLite database and uploaded documents (ignored by Git)
evaluation_datasets/ Local dataset workspace (ignored by Git)
docs/              Architecture notes
```

See [docs/architecture.md](docs/architecture.md) for architecture, [docs/api.md](docs/api.md) for endpoint contracts, and [docs/phase-6.md](docs/phase-6.md) for comparison, experiment, analytics, reliability, and report details.

## Migrations, security, and deployment

Alembic is the schema source of truth. Startup adopts compatible unversioned `create_all` databases by validating their existing columns, stamping the Phase 6 baseline, and applying additive migrations. It does not recreate existing tables or delete records. Back up SQLite data before upgrades. Downgrading the jobs migration is allowed only when the jobs table is empty; the Phase 6 baseline intentionally refuses downgrade because it would remove application data.

There is no authentication. The default setup is intended for a trusted local-development machine; do not expose the API or frontend to an untrusted network. CORS origins, request/upload sizes, Ollama URL, and provider configuration are environment controlled. API errors and logs omit stack traces, prompts, document contents, API keys, and raw request bodies.

For local containers, copy `backend\.env.example` to `backend\.env` only for host-run backend configuration, then use:

```powershell
docker compose up --build
```

Compose binds both services to localhost and persists SQLite, uploaded files, and ChromaDB in a named volume. Ollama is **not** included in the containers; configure `OLLAMA_BASE_URL` to a reachable external Ollama service. Google Gemini requires `GEMINI_API_KEY` in the host environment. The frontend `VITE_API_BASE_URL` is a Vite build-time value (`--build-arg` for a standalone frontend image). See [docs/architecture.md](docs/architecture.md) and [docs/api.md](docs/api.md) for migration, job, security, and deployment details.
