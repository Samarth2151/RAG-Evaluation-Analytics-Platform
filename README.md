# RAG Evaluation & Analytics Platform

An advanced, locally hosted Retrieval-Augmented Generation (RAG) platform for building, testing, evaluating, and comparing RAG applications using LLMs, vector search, and evaluation metrics.

The platform allows users to upload documents, ask questions using retrieved knowledge, evaluate answer quality, experiment with retrieval configurations, and analyze system performance through an interactive dashboard.

## Key Features

### 1. Document Management
- Upload PDF, DOCX, TXT, and Markdown documents.
- Automatic text extraction and document processing.
- Document chunking and embedding generation.
- Persistent document storage and indexing.
- Document lifecycle and indexing status management.

### 2. RAG Chat
- Ask questions against uploaded and indexed documents.
- Context-aware answer generation.
- Source citations and retrieved document chunks.
- Configurable Top-K retrieval.
- Similarity threshold configuration.
- Multiple retrieval strategies:
  - Vector Search
  - BM25 Keyword Search
  - Hybrid Search
- Optional local BM25 relevance reranking.

### 3. RAG Evaluation
Evaluate RAG application quality using the following metrics:

**RAGAS Metrics**
- Faithfulness
- Answer Relevancy
- Context Precision
- Context Recall
- Answer Correctness

**Application-Level Metrics**
- Context Relevance
- Citation Accuracy
- Retrieval Hit Rate
- Mean Reciprocal Rank (MRR)

### 4. Dataset Management
- Create and manage evaluation datasets.
- Import datasets using CSV and JSON.
- Manage questions, ground-truth answers, and expected contexts.
- Reuse datasets across evaluations and experiments.

### 5. Experiments & Model Comparison
- Configure and execute RAG experiments.
- Compare retrieval strategies and reranking configurations.
- Compare evaluation results side by side.
- Visualize experiment results using charts.
- View experiment leaderboards based on saved evaluation scores.

### 6. Performance Monitoring
- Track retrieval latency.
- Monitor LLM generation time.
- Track evaluation execution time.
- Display available token usage.
- Monitor background job status and failures.
- Analyze stored application performance data.

### 7. Local Docker Deployment
- Separate frontend and backend containers.
- Docker Compose orchestration.
- Health checks and service restart configuration.
- Persistent storage for application data.
- Local Ollama integration.

## Technology Stack

| Category | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| RAG Framework | LangChain |
| LLM | Ollama, Llama 3.2 |
| Embeddings | Ollama, nomic-embed-text |
| Vector Database | ChromaDB |
| Retrieval | Vector Search, BM25, Hybrid Search |
| Evaluation | RAGAS |
| Database | SQLite, SQLAlchemy |
| Migrations | Alembic |
| Testing | Pytest, Frontend Testing |
| Deployment | Docker, Docker Compose, Nginx |

## System Architecture

```text
                  USER
                    |
                    v
           REACT FRONTEND
           (TypeScript + Vite)
                    |
                    v
             FASTAPI BACKEND
                    |
          +---------+---------+
          |         |         |
          v         v         v
      Document    RAG       Evaluation
      Processing  Pipeline  Engine
          |         |         |
          v         v         v
       Chunking  Retrieval   RAGAS
          |         |
          v         v
      Embeddings  Hybrid Search
          |       + Reranking
          |         |
          v         v
       CHROMADB   OLLAMA
                  Llama 3.2
                    |
                    v
              GENERATED ANSWER
                    |
                    v
             SOURCE CITATIONS
```

## RAG Pipeline

The platform follows a Retrieval-Augmented Generation workflow:

1. Upload a document.
2. Extract text from the document.
3. Split extracted text into smaller chunks.
4. Generate embeddings using `nomic-embed-text`.
5. Store embeddings in ChromaDB.
6. Receive a user query.
7. Retrieve relevant document chunks using the selected retrieval strategy.
8. Optionally rerank retrieved chunks using BM25.
9. Pass retrieved context to the LLM.
10. Generate a grounded response with source citations.

## Installation and Setup

### Prerequisites

Install the following:

- Python 3.10+
- Node.js and npm
- Docker Desktop
- Ollama

### 1. Clone the repository

```bash
git clone https://github.com/Samarth2151/RAG-Evaluation-Analytics-Platform.git

cd RAG-Evaluation-Analytics-Platform
```

### 2. Install and configure Ollama

Download Ollama:

https://ollama.com/

Pull the required models:

```bash
ollama pull llama3.2
ollama pull nomic-embed-text
```

Ensure Ollama is running before starting the application.

### 3. Configure environment variables

Review the provided `.env.example` and configure the required environment variables for your local setup.

Do not commit actual secrets or private API keys.

### 4. Run using Docker Compose

From the project root:

```bash
docker compose up --build
```

To run containers in the background:

```bash
docker compose up -d
```

Check container status:

```bash
docker compose ps
```

View logs:

```bash
docker compose logs -f
```

Stop the application:

```bash
docker compose down
```

## Application URLs

| Service | URL |
|---|---|
| Frontend | http://127.0.0.1:5173 |
| Backend API | http://127.0.0.1:8000 |
| API Documentation | http://127.0.0.1:8000/docs |

**Note:** The backend must be configured with an Ollama endpoint reachable from its Docker container. The default local Docker setup uses `host.docker.internal` to reach Ollama running on the host.

## Evaluation Metrics Explained

| Metric | Description |
|---|---|
| Faithfulness | Measures whether generated answers are supported by retrieved context. |
| Answer Relevancy | Measures how relevant the generated answer is to the user's question. |
| Context Precision | Measures whether relevant retrieved context is ranked higher. |
| Context Recall | Measures how much relevant information is retrieved. |
| Answer Correctness | Evaluates generated answer correctness against ground truth. |
| Context Relevance | Application-level measurement of retrieved context relevance. |
| Citation Accuracy | Checks the validity of citation markers. |
| Retrieval Hit Rate | Measures whether relevant information was retrieved. |
| MRR | Measures the ranking position of the first relevant result. |

## Testing

Run backend tests:

```bash
cd backend
pytest -q
```

Run frontend tests:

```bash
cd frontend
npm test
```

Run frontend type checking and production build using the scripts configured in `package.json`.

## Current Limitations

- Authentication and user management are not implemented.
- Reranking currently uses lightweight lexical BM25 rather than a neural cross-encoder.
- Experiment comparisons do not yet support embedding-model and chunk-size/overlap comparisons.
- Citation Accuracy validates citation markers but does not establish whether cited passages entail every answer claim.
- Context Relevance and Retrieval Hit Rate/MRR are application-level lexical metrics.
- Monitoring uses existing stored performance and job records rather than a dedicated time-series telemetry system.
- Background job processing uses an in-process worker rather than a distributed job queue.
- OCR is not currently implemented.

## Project Highlights

- End-to-end RAG application development.
- Hybrid information retrieval and relevance reranking.
- LLM-based response generation using local models.
- RAG evaluation using RAGAS and custom application-level metrics.
- Experiment tracking and performance comparison.
- REST API development with FastAPI.
- Vector database integration using ChromaDB.
- Containerization and local deployment using Docker Compose.

## Repository

GitHub: https://github.com/Samarth2151/RAG-Evaluation-Analytics-Platform

---

**Built as a hands-on Generative AI and RAG engineering project.**
