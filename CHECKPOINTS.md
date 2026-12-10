# Checkpoints Log

Git tags are created only after explicit user approval of each step. History is never rewritten.

| Checkpoint | Tag | Status | Summary |
| --- | --- | --- | --- |
| Step 1 | `checkpoint-1` | Tagged & pushed (`cd9ec57`) | Repo layout, React + Vite + FastAPI scaffold, centralized config, Vercel `services` routing, initial chunker/ingest foundation |
| Step 2 | `checkpoint-2` | Pending approval | Replaced Qdrant with Pinecone Starter (`evidence-chunks`, AWS `us-east-1`, 1024-d cosine, single namespace `evidence` filtered by `session_id`), added post-upsert search-visibility polling, updated chunker/ingestion tests |
| Step 3 | `checkpoint-3` | Pending | Plain-Python MMR (`40 -> 20`, `diversity=0.3`), Cohere `rerank-v5.0-fast` (`top_n=4`), `MIN_SCORE` gate, Gemini `gemini-3.5-flash-lite` (`google-genai`, `MAX_TOKENS` error guard), server-side citation validation |
| Step 4 | `checkpoint-4` | Pending | Unbranded React + Vite UI with upload/paste, trace view, clickable citations, timings, rough token/cost estimate |
| Step 5 | `checkpoint-5` | Pending | Gold-set evaluation (5 answerable + 2 unanswerable), `MIN_SCORE` calibration, `recall@4` / `precision@4` / refusal metrics, final `README.md` |
| Step 6 | `checkpoint-6` | Pending | Final Vercel deployment and live URL verification |
