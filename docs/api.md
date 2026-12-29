# API reference

The API is versioned under `/api/v1`. Document endpoints use `/documents`, chat uses `/chat`, evaluation datasets use `/datasets`, evaluation runs use `/evaluations`, persisted background jobs use `/jobs`, and Ollama model discovery uses `/models`. OpenAPI is available at `/docs` while the backend is running.

The React client uses these APIs through a single configurable base URL. Set `VITE_API_BASE_URL` in `frontend/.env` (default `http://127.0.0.1:8000/api/v1`) when the API is hosted elsewhere. The client does not send credentials or infer AI provider configuration. See the README for page-to-endpoint integration and frontend startup instructions.

## Upload constraints

- Supported extensions: `.pdf`, `.docx`, `.txt`, and `.md` (case-insensitive).
- The upload is validated by file signature or UTF-8 decoding where applicable; the client-provided MIME type is not trusted.
- Maximum file size defaults to 25 MiB. `MAX_UPLOAD_SIZE_MB` configures the file limit; request-body middleware also rejects oversized multipart requests before parsing. Other JSON request bodies default to a 10 MiB limit controlled by `MAX_REQUEST_SIZE_MB`.
- Byte-identical files are duplicates and return HTTP 409.
- Stored filenames are UUID-based. Sanitized original filenames are retained for display; internal storage paths and content hashes are never returned.
- PDF text is extracted with PyMuPDF. DOCX paragraphs and table cells are extracted with `python-docx`. TXT and Markdown are decoded as UTF-8 (with an optional UTF-8 BOM).

## Endpoints

| Method and path | Success | Behavior |
| --- | --- | --- |
| `POST /api/v1/documents/upload` | `201` | Multipart form field `file`; creates a document in `uploaded` state. |
| `GET /api/v1/documents?offset=0&limit=20` | `200` | Returns `items`, `total`, `offset`, and `limit`; `limit` is 1–100. |
| `GET /api/v1/documents/{document_id}` | `200` | Returns public document metadata; storage paths and hashes are excluded. |
| `DELETE /api/v1/documents/{document_id}` | `204` | Removes the database record, its chunks, and stored file. Processing documents cannot be deleted. |
| `POST /api/v1/documents/{document_id}/process` | `200` | Backward-compatible synchronous extraction and indexing. Extraction status and `indexing_status` are reported independently; an AI outage does not undo successful text processing. |
| `GET /api/v1/documents/{document_id}/chunks?offset=0&limit=20` | `200` | Returns paginated chunks with content, page number when available, and source metadata. |
| `POST /api/v1/documents/{document_id}/index` | `200` | Force re-embeds and upserts the current chunks. A failed index is recorded for retry and returned with HTTP 200 and `status: "failed"`. |
| `GET /api/v1/documents/{document_id}/index` | `200` | Returns indexing state, embedding model, indexed chunk count, and a safe error message. |

Indexing states are `not_indexed`, `indexing`, `indexed`, `failed`, and `deleting`. Re-indexing reuses already-present chunk vectors unless explicitly forced. Deleting a document removes its vectors before deleting the SQLite record and stored file. If ChromaDB cannot remove vectors, deletion is rejected and the document remains available for retry.

The frontend queues document processing and indexing through `POST /api/v1/jobs/document-processing` and `POST /api/v1/jobs/document-indexing`; see the background-job API below.

## Chat

`POST /api/v1/chat/query` retrieves relevant chunks from processed and indexed documents, then asks the configured model to answer using those sources only.

Request:

```json
{
  "question": "What does the report say about reliability?",
  "top_k": 5,
  "similarity_threshold": 0.15,
  "document_ids": ["paste-document-uuid-here"],
  "model": "llama3.2",
  "retrieval_strategy": "hybrid",
  "rerank": true,
  "vector_weight": 0.5,
  "conversation_history": [
    {"role": "user", "content": "What does the report say about reliability?"},
    {"role": "assistant", "content": "It describes reliability testing [1]."}
  ]
}
```

`question` is required. `top_k` (1–100), `similarity_threshold` (0–1), `document_ids`, `model`, `retrieval_strategy`, `rerank`, `vector_weight`, and up to eight recent conversation messages are optional. Strategies are `vector` (backward-compatible default), `hybrid` (Chroma cosine similarity and SQLite-backed BM25), and `bm25`. Hybrid vector weight is configurable from 0 to 1; `RETRIEVAL_VECTOR_WEIGHT` is the server default. Optional reranking is a lightweight local BM25 relevance pass, not a separately downloaded cross-encoder. Contextual history is used to enrich retrieval and preserve prior turns in generation. Similarity/relevance values are normalized to 0–1 and remain ranking signals, not answer confidence.

Response:

```json
{
  "answer": "The indexed source describes ... [1]",
  "sources": [
    {
      "citation": "[1]",
      "chunk_id": "chunk-uuid",
      "document_id": "document-uuid",
      "filename": "report.pdf",
      "page_number": 4,
      "similarity": 0.82
    }
  ],
  "retrieved_chunks": [
    {
      "chunk_id": "chunk-uuid",
      "document_id": "document-uuid",
      "filename": "report.pdf",
      "page_number": 4,
      "content": "Relevant source text...",
      "similarity": 0.82
    }
  ],
  "model": "llama3.2",
  "provider": "ollama",
  "response_time": 1.42
}
```

If there are no indexed chunks above the similarity threshold, the API returns a clear no-context answer and does not call the LLM. The response still includes empty `sources` and `retrieved_chunks`. Provider and vector-store errors use HTTP 503 with safe error messages; request validation uses the shared HTTP 422 response.

## AI configuration

Set values in `backend/.env` (see `backend/.env.example`):

| Variable | Default | Description |
| --- | --- | --- |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama service URL |
| `EMBEDDING_MODEL` | `nomic-embed-text` | Ollama embedding model |
| `EMBEDDING_BATCH_SIZE` | `32` | Maximum texts sent per embedding call |
| `EMBEDDING_DIMENSIONS` | `768` | Required output vector dimension |
| `CHAT_MODEL` | `llama3.2` | Provider chat model |
| `LLM_PROVIDER` | `ollama` | `ollama` or `gemini` |
| `GEMINI_API_KEY` | unset | Required only for the Gemini provider; never returned or logged |
| `CHROMADB_PERSIST_DIRECTORY` | `storage/chroma` | Local persistent vector database |
| `RETRIEVAL_TOP_K` | `5` | Default maximum retrieved chunks |
| `RETRIEVAL_VECTOR_WEIGHT` | `0.5` | Semantic weight for hybrid retrieval (0–1) |
| `SIMILARITY_THRESHOLD` | `0.15` | Default minimum normalized similarity |
| `GENERATION_TEMPERATURE` | `0.0` | Chat generation temperature |
| `AI_TIMEOUT_SECONDS` | `60` | Provider request timeout |

Install and run Ollama on Windows, then pull the default models:

```powershell
ollama pull llama3.2
ollama pull nomic-embed-text
```

Start the backend as described in the README. For Gemini, set `LLM_PROVIDER=gemini` and a local `GEMINI_API_KEY`; the embedding provider remains Ollama.

Document status progresses through `uploaded` → `processing` → `processed` or `failed`. A processing request that races another active request returns HTTP 409. A processing failure is persisted on the document and does not replace any existing chunk set.

Other error responses use the shared API shape:

```json
{
  "error": {
    "code": "duplicate_document",
    "message": "A document with identical content already exists.",
    "details": null
  }
}
```

Common upload errors are 413 (size limit), 415 (unsupported extension), 422 (invalid content), and 409 (duplicate). Missing documents return 404. Validation errors never include the submitted file bytes.

## Windows PowerShell example

From a PowerShell terminal with the backend running:

```powershell
curl.exe -X POST -F "file=@D:\path\to\report.pdf" http://127.0.0.1:8000/api/v1/documents/upload
Invoke-RestMethod http://127.0.0.1:8000/api/v1/documents
```

Copy the returned `id` to process or inspect a document:

```powershell
$documentId = "paste-document-id-here"
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/api/v1/documents/$documentId/process"
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/documents/$documentId/chunks"
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/documents/$documentId/index"
```

Send a chat query:

```powershell
$body = @{ question = "Summarize the key points"; top_k = 5 } | ConvertTo-Json
Invoke-RestMethod -Method Post -ContentType "application/json" `
  -Body $body http://127.0.0.1:8000/api/v1/chat/query
```

## Evaluation datasets

Datasets and samples are stored in SQLite. Dataset names are required; descriptions and sample ground truth/expected contexts are optional. Sample `metadata` must be a JSON object. Dataset and sample lists are paginated with `offset` and `limit`.

| Method and path | Success | Behavior |
| --- | --- | --- |
| `POST /api/v1/datasets` | `201` | Create a dataset from `name` and optional `description`. |
| `GET /api/v1/datasets?offset=0&limit=20` | `200` | List datasets and sample counts. |
| `GET /api/v1/datasets/{dataset_id}` | `200` | Retrieve dataset metadata and current sample count. |
| `PUT /api/v1/datasets/{dataset_id}` | `200` | Update `name` and/or `description`. |
| `DELETE /api/v1/datasets/{dataset_id}` | `204` | Delete a dataset and its samples; a dataset with evaluation runs returns `409` to preserve run history. |
| `POST /api/v1/datasets/{dataset_id}/samples` | `201` | Add one sample or a `{"samples":[...]}` batch. A dataset is limited to `MAX_EVALUATION_SAMPLES`. |
| `GET /api/v1/datasets/{dataset_id}/samples?offset=0&limit=20` | `200` | List samples, including ground truth, expected contexts, and metadata. |
| `PUT /api/v1/datasets/{dataset_id}/samples/{sample_id}` | `200` | Update a sample. Ground truth and expected contexts may be cleared with `null`. |
| `DELETE /api/v1/datasets/{dataset_id}/samples/{sample_id}` | `204` | Delete a sample; saved results remain, with their sample reference cleared. |
| `POST /api/v1/datasets/{dataset_id}/import` | `201` | Multipart `file` upload of a validated `.csv` or `.json` sample set. |

Sample request:

```json
{
  "question": "When did the archive open?",
  "ground_truth": "The archive opened in 2018.",
  "expected_context": ["The archive opened in 2018 and serves the Northwind team."],
  "metadata": {"source": "curated"}
}
```

Imports accept either a JSON array or an object with a `samples` array:

```json
{
  "samples": [
    {
      "question": "When did the archive open?",
      "ground_truth": "The archive opened in 2018.",
      "expected_context": ["The archive opened in 2018."],
      "metadata": {"source": "qa"}
    }
  ]
}
```

CSV imports require a `question` header. Optional columns are `ground_truth`, `expected_context`, and `metadata`; the latter two use JSON values in the cell, for example:

```csv
question,ground_truth,expected_context,metadata
"When did the archive open?","The archive opened in 2018.","[""The archive opened in 2018.""]","{""source"":""qa""}"
```

Imports are UTF-8 (a BOM is accepted), capped by `EVALUATION_IMPORT_MAX_SIZE_MB`, and validated completely before insertion. Invalid rows return HTTP `422` with a row and field description; raw sample contents are not echoed. Unsupported extensions return `422`; oversized uploads return `413`.

## Evaluation runs

`POST /api/v1/evaluations/run` executes synchronously and returns a persisted run (`201`) for backward compatibility. The frontend uses `POST /api/v1/jobs/evaluations` to perform the same operation with durable progress tracking. Both use the existing RAG pipeline and RAGAS 0.4.4 collections API.

```json
{
  "dataset_id": "paste-dataset-uuid-here",
  "metrics": ["faithfulness", "answer_relevancy", "context_precision", "context_recall"],
  "top_k": 5,
  "similarity_threshold": 0.15,
  "model": "llama3.2",
  "evaluation_provider": "ollama",
  "evaluation_model": "llama3.2"
}
```

`metrics` defaults to the four existing RAGAS metrics and may select any unique combination of `faithfulness`, `answer_relevancy`, `context_precision`, `context_recall`, `answer_correctness`, `context_relevance`, `citation_accuracy`, `retrieval_hit_rate`, and `retrieval_mrr`. `answer_correctness` is a RAGAS metric and requires a ground-truth answer. `context_relevance` measures non-stopword query-term coverage in retrieved context. `citation_accuracy` is the fraction of `[n]` citation markers that point to returned sources. Retrieval hit rate and MRR use expected contexts and mark missing references unavailable. `top_k`, `similarity_threshold`, `retrieval_strategy`, `rerank`, `vector_weight`, and `model` configure the RAG query. `evaluation_provider` and `evaluation_model` configure the RAGAS judge independently of the generation model. If omitted, they use `EVALUATION_PROVIDER` / `EVALUATION_MODEL`, then fall back to the configured chat provider/model. Supported providers are `ollama` and `gemini`.

| Method and path | Success | Behavior |
| --- | --- | --- |
| `POST /api/v1/evaluations/run` | `201` | Create a run and evaluate every dataset sample. Empty datasets return `422`. |
| `GET /api/v1/evaluations?offset=0&limit=20` | `200` | List run states and sample counts. |
| `GET /api/v1/evaluations/{evaluation_id}` | `200` | Retrieve run configuration, state, and timestamps. |
| `GET /api/v1/evaluations/{evaluation_id}/results?offset=0&limit=20` | `200` | Retrieve per-sample answers, retrieved contexts, metric scores, and safe error messages. |
| `GET /api/v1/evaluations/{evaluation_id}/summary` | `200` | Aggregate available scores and execution times; missing scores are excluded from averages. |

Run states are `running`, `completed`, `partial`, or `failed`; sample result states are `completed`, `partial`, or `failed`. Each generated answer, retrieved context, score, and safe error is committed as the sample is processed. A provider or metric error does not erase successful results. Context precision and context recall are skipped when a ground-truth answer is absent; faithfulness and context metrics are skipped when no context was retrieved. These unavailable scores remain `null`. Expected contexts are preserved as sample data but are not substituted for ground-truth answers.

RAGAS and application-level scores are persisted separately and returned on a 0–1 scale. Custom scores are stored under `custom_metrics`; answer correctness has its own score field. Values outside the range are clamped; non-finite RAGAS values are treated as metric failures. `completed_samples` counts samples with at least one successfully computed selected metric (including partial results), while `failed_samples` counts samples for which no selected metric was scored.

### Evaluation configuration

| Variable | Default | Description |
| --- | --- | --- |
| `EVALUATION_PROVIDER` | unset | Evaluator provider override: `ollama` or `gemini`; otherwise uses `LLM_PROVIDER`. |
| `EVALUATION_MODEL` | unset | Judge model override; otherwise uses `CHAT_MODEL`. |
| `EVALUATION_TIMEOUT_SECONDS` | `120` | Timeout per RAGAS metric call (1–600 seconds). |
| `EVALUATION_IMPORT_MAX_SIZE_MB` | `5` | Maximum CSV/JSON import size (1–100 MiB). |
| `MAX_EVALUATION_SAMPLES` | `1000` | Maximum samples in a dataset and in one evaluation. |
| `GEMINI_API_KEY` | unset | Required when Gemini is selected. Never returned or logged. |

Ollama evaluation uses its OpenAI-compatible `/v1` endpoint with RAGAS's Instructor adapter. Gemini evaluation uses Google's OpenAI-compatible Gemini endpoint with the configured Gemini API key. Evaluation prompts, answers, references, and retrieved contexts are not included in application logs. The legacy endpoint is synchronous; queued evaluations persist progress and results.

PowerShell dataset and evaluation example:

```powershell
$dataset = Invoke-RestMethod -Method Post `
  -ContentType "application/json" `
  -Body (@{ name = "Release checks" } | ConvertTo-Json) `
  http://127.0.0.1:8000/api/v1/datasets

$sample = @{
  question = "When did the archive open?"
  ground_truth = "The archive opened in 2018."
  expected_context = @("The archive opened in 2018.")
} | ConvertTo-Json
Invoke-RestMethod -Method Post -ContentType "application/json" `
  -Body $sample "http://127.0.0.1:8000/api/v1/datasets/$($dataset.id)/samples"

$run = @{
  dataset_id = $dataset.id
  metrics = @("faithfulness", "answer_relevancy", "context_precision", "context_recall")
} | ConvertTo-Json
$evaluation = Invoke-RestMethod -Method Post -ContentType "application/json" `
  -Body $run http://127.0.0.1:8000/api/v1/evaluations/run
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/evaluations/$($evaluation.id)/summary"
```

## Model comparisons, experiments, and analytics

| Method and path | Success | Behavior |
| --- | --- | --- |
| `POST /api/v1/comparisons/run` | `201` | Evaluate 2–10 distinct provider/model pairs on the same dataset using one shared configuration. Execution is synchronous. |
| `GET /api/v1/comparisons?offset=0&limit=20` | `200` | Paginated comparison history. |
| `GET /api/v1/comparisons/{comparison_id}` | `200` | Comparison configuration, aggregate status, per-model results, metrics, and performance. |
| `POST /api/v1/experiments` | `201` | Persist a named dataset/model/configuration selection in `created` state. |
| `GET /api/v1/experiments?offset=0&limit=20` | `200` | Paginated experiment history. |
| `GET /api/v1/experiments/{experiment_id}` | `200` | Retrieve experiment configuration and results. |
| `POST /api/v1/experiments/{experiment_id}/run` | `200` | Execute a created experiment synchronously; duplicate or active execution is rejected. |
| `POST /api/v1/experiments/{experiment_id}/cancel` | `200` | Cancel only before execution starts. A running synchronous provider call cannot safely be interrupted. |
| `GET /api/v1/experiments/{experiment_id}/results` | `200` | Retrieve ordered per-model outcomes and nullable metric summaries. |
| `DELETE /api/v1/experiments/{experiment_id}` | `204` | Delete an experiment and its links; running experiments cannot be deleted. |
| `GET /api/v1/analytics/overview` | `200` | Aggregate evaluation/sample counts, nullable metric averages, and comparison/experiment counts. |
| `GET /api/v1/analytics/trends?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD&limit=200` | `200` | Date-filtered evaluation history and per-run metrics. |
| `GET /api/v1/analytics/models?start_date=...&end_date=...&offset=0&limit=100` | `200` | Per-model run/sample counts, metrics, available response timing, and available tokens. |
| `GET /api/v1/analytics/datasets?start_date=...&end_date=...&offset=0&limit=100` | `200` | Per-dataset evaluation/sample counts and available metric averages. |
| `GET /api/v1/analytics/performance?start_date=...&end_date=...&offset=0&limit=100` | `200` | Request/sample status counts, stage durations, and provider-reported token usage. |

Comparison and experiment request models use `provider` (`ollama` or `gemini`) and `model_name`. The shared `configuration` accepts unique metric names, optional `top_k`, `similarity_threshold`, retrieval strategy, BM25 reranking, hybrid vector weight, and evaluator provider/model. Models within an experiment or comparison use the same saved evaluation dataset and shared configuration; separate saved experiments can compare configurations. Dates must be valid ISO calendar dates; an end date earlier than the start date returns `422`. Missing averages and unavailable provider usage remain `null`. Ollama model choices can be discovered through `GET /api/v1/models/ollama`; manual identifiers and Gemini model identifiers remain supported.

See [phase-6.md](phase-6.md) for request examples, status/error behavior, persistence semantics, and metric retry details.

## Report downloads

| Method and path | Success | MIME type | Content |
| --- | --- | --- | --- |
| `GET /api/v1/reports/evaluations/{evaluation_id}/csv` | `200` | `text/csv` | Evaluation metadata columns plus streamed sample answers, references, contexts, scores, status, and errors. |
| `GET /api/v1/reports/evaluations/{evaluation_id}/json` | `200` | `application/json` | Evaluation/dataset metadata, aggregates, performance, and streamed sample results. |
| `GET /api/v1/reports/evaluations/{evaluation_id}/pdf` | `200` | `application/pdf` | Summary of evaluation, dataset, metric scores, and available performance. |
| `GET /api/v1/reports/comparisons/{comparison_id}/{csv\|json\|pdf}` | `200` | Format-specific | Per-model comparison results and available metrics/performance. |
| `GET /api/v1/reports/experiments/{experiment_id}/{csv\|json\|pdf}` | `200` | Format-specific | Experiment metadata, model outcomes, and available metrics/performance. |

Successful downloads set `Content-Disposition: attachment` and UUID-derived filenames. Unsupported formats and malformed UUIDs fail validation; missing resources return `404`. Null metric and usage values remain unavailable, not zero. Exported configuration is limited to provider/model and evaluation parameters; API keys and private runtime settings are not included. CSV and JSON sample rows are streamed in pages; PDF is a summary report.

## Model discovery

| Method and path | Success | Behavior |
| --- | --- | --- |
| `GET /api/v1/models/ollama` | `200` | Returns available Ollama model identifiers and configured chat/embedding/evaluation model identifiers, with per-model availability. |

The response status is `available` or `unavailable`. An unavailable Ollama service returns a safe message and any manually configured identifiers; it does not expose credentials or connection details. The endpoint has a bounded timeout (`MODEL_DISCOVERY_TIMEOUT_SECONDS`, default 3). Gemini discovery is not supported; Gemini remains manually configured.

## Background jobs

| Method and path | Success | Behavior |
| --- | --- | --- |
| `POST /api/v1/jobs/document-processing` | `202` | Queue document extraction and indexing. Body: `{"document_id":"<uuid>"}`. |
| `POST /api/v1/jobs/document-indexing` | `202` | Queue incremental document indexing. Body: `{"document_id":"<uuid>"}`. |
| `POST /api/v1/jobs/evaluations` | `202` | Queue an `EvaluationRunRequest`; returns immediately with the job record. |
| `POST /api/v1/jobs/experiments` | `202` | Queue execution of a saved `created` experiment. Body: `{"experiment_id":"<uuid>"}`. |
| `GET /api/v1/jobs?offset=0&limit=20` | `200` | Paginated job history; `limit` is 1–100. |
| `GET /api/v1/jobs/{job_id}` | `200` | Retrieve persisted state, progress, timestamps, and safe error information. |
| `GET /api/v1/jobs/{job_id}/result` | `200` | Retrieve the linked resource reference after a result is persisted. |
| `POST /api/v1/jobs/{job_id}/cancel` | `200` | Cancel a pending job only. A running synchronous operation returns `409` and is not falsely marked cancelled. |

States are `pending`, `running`, `completed`, `failed`, and `cancelled`. Duplicate active document/evaluation/experiment work is deduplicated where possible. One in-process worker runs per application process; an atomic SQLite claim and unique active-job key prevent multiple workers from claiming the same job. Pending jobs resume after restart. A running job with an expired heartbeat is marked `failed` on startup with an outcome-uncertain warning; it is not automatically replayed because the operation may have partially persisted results. Cancellation is supported only before the worker claims the job.

Evaluation progress reports completed sample count; experiment progress reports completed model count; document jobs report extraction, embedding, and indexing phases. Jobs store only operation identifiers and validated evaluation configuration, never document content or provider credentials. Completed job records are retained in SQLite and are not auto-pruned.

## Migrations, limits, and security boundary

Run `python -m alembic upgrade head` from `backend\` to apply schema migrations explicitly; application startup also applies pending upgrades. A compatible unversioned Phase 0–6 SQLite database is validated, stamped at the baseline, and upgraded additively. Back up the database before migration. The latest migration adds answer-correctness and custom-metric storage to evaluation results. Downgrading to the Phase 6 baseline removes the extended metric fields and the Phase 7 jobs table only when job records are absent. Downgrading below the Phase 6 baseline is intentionally refused to protect user data.

`MAX_REQUEST_SIZE_MB` limits non-document JSON bodies (default 10 MiB); document uploads use `MAX_UPLOAD_SIZE_MB` plus bounded multipart overhead. CSV exports escape formula-leading text. CORS uses explicit `CORS_ORIGINS`; wildcard origins are rejected. There is no authentication: bind local development and Compose ports to localhost, and deploy behind a properly secured network boundary if remote access is required. Do not expose Ollama or SQLite storage through the frontend.

The Compose setup runs the app and frontend only. Both containers have health checks; the frontend waits for backend database readiness and both restart unless explicitly stopped. SQLite, uploaded documents, and Chroma vectors persist in the `rag-storage` named volume mounted at `/app/storage`. Ollama must be reachable at the configured `OLLAMA_BASE_URL` from the backend container; on Docker Desktop the default uses `host.docker.internal`. Verify with `docker compose ps` and `Invoke-RestMethod http://127.0.0.1:8000/api/v1/ready`. Google Gemini requires `GEMINI_API_KEY` in the backend environment. Neither provider is bundled or assumed to exist inside a production container.
