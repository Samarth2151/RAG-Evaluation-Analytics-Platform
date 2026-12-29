# Phase 6: comparisons, experiments, analytics, and reports

Phase 6 extends the existing evaluation pipeline without replacing document ingestion, retrieval, chat, or RAGAS evaluation. All displayed scores, trends, performance values, and downloads come from persisted API results; unavailable values are not filled with synthetic data.

## Model comparison

`POST /api/v1/comparisons/run` accepts one dataset, 2-10 distinct provider/model pairs, and a shared configuration:

```json
{
  "dataset_id": "00000000-0000-0000-0000-000000000000",
  "models": [
    {"provider": "ollama", "model_name": "llama3.2"},
    {"provider": "gemini", "model_name": "gemini-2.0-flash"}
  ],
  "configuration": {
    "metrics": ["faithfulness", "answer_relevancy", "context_precision", "context_recall"],
    "top_k": 5,
    "similarity_threshold": 0.15,
    "evaluation_provider": "ollama",
    "evaluation_model": "llama3.2"
  }
}
```

Every selected model is evaluated against the same dataset and retrieval/metric/judge settings, with its own persisted evaluation run. The comparison response preserves the selected-model order and contains aggregate RAGAS scores, sample outcomes, and available performance values for each pair. Model discovery is not available: users enter model identifiers, and provider/model failures are persisted as failures rather than being represented as successful scores. Provider credentials are not part of the request or report.

`GET /api/v1/comparisons` lists paginated runs; `GET /api/v1/comparisons/{comparison_id}` returns details. Comparisons execute synchronously, so the run endpoint returns after all selected model runs have finished.

## Experiment lifecycle

Experiments store a name, optional description, dataset, selected provider/model pairs, shared configuration, lifecycle timestamps, status, and linked model results. The frontend supports creating, listing, viewing, running, and deleting experiments.

1. `POST /api/v1/experiments` validates and persists an experiment with `created` status.
2. `POST /api/v1/experiments/{experiment_id}/run` atomically claims it and executes the selected models.
3. `GET /api/v1/experiments/{experiment_id}` or `/results` returns configuration and ordered outcomes.
4. `DELETE /api/v1/experiments/{experiment_id}` removes a non-running experiment and its result links.

Statuses are `created`, `running`, `completed`, `partial`, `failed`, and `cancelled`. Duplicate execution is rejected. `POST /api/v1/experiments/{experiment_id}/cancel` only cancels an experiment that has not started; synchronous in-flight model/provider calls cannot be safely interrupted. A failure for one model is recorded without discarding other model outcomes.

## Analytics and performance semantics

The Analytics UI uses these persisted-data endpoints:

- `GET /api/v1/analytics/overview`: evaluation/sample counts, available overall metric averages, and comparison/experiment counts.
- `GET /api/v1/analytics/trends`: per-run metric history, optionally filtered by `start_date` and `end_date`.
- `GET /api/v1/analytics/models`: per-model run/sample totals, metric averages, response times, and available tokens.
- `GET /api/v1/analytics/datasets`: per-dataset sample/run outcomes and metric averages.
- `GET /api/v1/analytics/performance`: aggregate/per-model request counts, failure/partial counts, stage timings, and available token totals/averages.

Date filters use ISO dates (`YYYY-MM-DD`); invalid dates and reversed ranges return `422`. List endpoints are paginated. Metric averages exclude null scores. Averages and token values with no provider-reported data are null and shown as unavailable.

`PerformanceRecord` stores available retrieval, generation, evaluation, and total durations per evaluation sample and chat request. Token counts are read only from model-provider usage metadata; they are not estimated. Failed and partial operations keep their corresponding status, and a stage that did not run has no duration. Timing values are in seconds.

## Evaluation reliability

The RAGAS adapter uses the supported RAGAS collections API with Instructor JSON structured-output mode. Each selected metric runs with the configured `EVALUATION_TIMEOUT_SECONDS`. Instructor structured-output retry exhaustion and transient connection, timeout, server, or rate-limit errors receive a bounded number of retries controlled by:

| Variable | Default | Allowed range |
| --- | ---: | ---: |
| `EVALUATION_METRIC_RETRIES` | `1` | `0-3` retries |
| `EVALUATION_METRIC_RETRY_DELAY_SECONDS` | `0.25` | `0-5` seconds; exponential backoff |

Other failures are not retried. Exhausted or non-retryable failures are recorded against the affected metric/sample. Successful metrics remain persisted; failed or inapplicable metrics remain `null`, never a fabricated zero. The result includes a safe metric-specific error message, and an evaluation run becomes partial when only some samples or metrics succeed.

## Report exports

Use the resource ID and requested format:

- `GET /api/v1/reports/evaluations/{id}/{csv|json|pdf}`
- `GET /api/v1/reports/comparisons/{id}/{csv|json|pdf}`
- `GET /api/v1/reports/experiments/{id}/{csv|json|pdf}`

CSV (`text/csv`) includes per-sample evaluation data and comparison/experiment model columns. JSON (`application/json`) includes dataset/resource metadata, model configuration, aggregate metrics, available performance, and individual sample results. PDF (`application/pdf`) is a professional summary with dataset details, available metrics, model comparison tables, and performance figures. CSV and JSON sample results are streamed in pages; PDF is generated with ReportLab. All downloads use attachment headers and UUID-based filenames.

Null scores, timings, and token usage remain null/unavailable. Exports include only public provider/model names and evaluation settings, never API keys or private runtime configuration. CSV/JSON exports can return empty result collections for an execution with no persisted samples, while the persisted failed status remains explicit.

## Persistence and limitations

Phase 6 adds tables for comparisons, experiments, model execution links, and performance records. The existing SQLite schema and records are not destructively recreated or altered. Current startup uses additive SQLAlchemy `create_all()` for newly registered tables; it does not migrate changed columns. Future schema changes require a migration system.

Comparison and experiment runs are synchronous and are not resumable after process termination. A process interrupted during evaluation can leave its evaluation run marked `running`; no background worker or recovery scheduler is included. The experiment cancellation endpoint cannot interrupt an active synchronous provider call. Model identifiers are manually specified because provider model discovery is not implemented.

For the full endpoint contract and request/response status codes, see [api.md](api.md). The overall system boundaries are described in [architecture.md](architecture.md).
