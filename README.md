# Evidence Desk

Traceable RAG application for grounded question answering with inline citations `[1]`, `[2]` mapped directly to source snippets, honest no-answer refusals, and session-scoped isolation.

> Status: Step 2 (Chunking & Pinecone serverless ingestion) implemented. Retrieval/MMR, reranking, grounded generation, UI, evaluation, and live Vercel deployment follow in Steps 3–6.

## Repository Layout

- `frontend/` — React + Vite client (plain CSS)
- `backend/` — FastAPI Python service (`config.py`, `chunker.py`, `ingest.py`, `main.py`, `tests/`)
- `eval/` — Gold Q/A evaluation set and `MIN_SCORE` calibration
- `CHECKPOINTS.md` — Milestone and tag log
- `vercel.json` — Vercel `services` configuration routing `/api/:path*` to `backend/` and `/(.*)` to `frontend/`
- `.env.example` — Required server-side environment variables

## Fixed Parameters (`backend/config.py`)

- Vector DB: Pinecone Starter serverless (`aws` / `us-east-1`), index `evidence-chunks` (`1024` dimensions, `cosine` metric), single namespace `evidence` filtered by `session_id`
- Chunking: `800` tokens max, `100` tokens overlap (`tiktoken` `cl100k_base`, cache in `/tmp/tiktoken_cache`)
- Embeddings: Cohere `embed-v5.0-pro` (`output_dimension=1024`, `input_type="search_document"` for chunks)
- Upsert IDs: `doc_id = SHA-256(title + normalized text)`, `point_id = UUIDv5(session_id:doc_id:position)`
- Max input size: `200,000` characters

## Local Setup

```bash
cp .env.example .env
# Fill in PINECONE_API_KEY, PINECONE_INDEX_NAME, COHERE_API_KEY, GEMINI_API_KEY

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
