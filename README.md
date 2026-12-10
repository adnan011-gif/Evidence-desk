# Evidence Desk

Traceable RAG application for grounded question answering with inline citations `[1]`, `[2]` mapped directly to source snippets, honest no-answer refusals, and session-scoped isolation.

> Status: Step 1 (Ingestion pipeline) implemented. Retrieval, reranking, grounded generation, UI, evaluation, and live verification will be added in subsequent steps.

## Repository Layout

- `frontend/` — React + Vite client (plain CSS)
- `backend/` — FastAPI Python service (`config.py`, `chunker.py`, `ingest.py`, `main.py`, `tests/`)
- `eval/` — Gold Q/A evaluation set and `MIN_SCORE` calibration
- `vercel.json` — Vercel `services` configuration routing `/api/:path*` to `backend/` and `/(.*)` to `frontend/`
- `.env.example` — Required server-side environment variables

## Fixed Parameters (`backend/config.py`)

- Collection: `evidence_chunks` (`1024` dimensions, cosine distance, indexed on `session_id` and `doc_id`)
- Chunking: `800` tokens max, `100` tokens overlap (`tiktoken` `cl100k_base`)
- Embeddings: Cohere `embed-v5.0-pro` (`input_type="search_document"` for chunks)
- Max input size: `200,000` characters

## Local Setup

```bash
cp .env.example .env
# Fill in QDRANT_URL, QDRANT_API_KEY, COHERE_API_KEY, GROQ_API_KEY

python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
.venv/bin/uvicorn backend.main:app --reload --port 8000
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```
