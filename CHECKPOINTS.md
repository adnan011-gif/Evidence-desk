# Checkpoints Log

Git tags are created only after explicit user approval of each step. History is never rewritten.

| Checkpoint | Tag | Status | Summary |
| --- | --- | --- | --- |
| Step 1 | `checkpoint-1` | Tagged & pushed (`cd9ec57`) | Repo layout, React + Vite + FastAPI scaffold, centralized config, Vercel `services` routing, initial chunker/ingest foundation |
| Step 2 | `checkpoint-2` | Tagged & pushed (`e20443c`) | Replaced Qdrant with Pinecone Starter (`evidence-chunks`, AWS `us-east-1`, 1024-d cosine, single namespace `evidence` filtered by `session_id`), post-upsert visibility polling, Gemini `gemini-3.5-flash-lite` config. **Chunking note:** chunking is section-aware, so `800` tokens is a maximum and `100`-token overlap applies when a section has to be split across multiple chunks (covered by `test_positions_and_overlap_across_long_section` in `backend/tests/test_chunker.py`). |
| Step 3 | `checkpoint-3` | Tagged & pushed (`8f98ca4`) | Plain-Python MMR (`40 -> 20`, `diversity=0.3`), Cohere `rerank-v5.0-fast` (`top_n=4`), provisional `MIN_SCORE` gate (uncalibrated), Gemini `gemini-3.5-flash-lite` (`google-genai`, `MAX_TOKENS` error guard), server-side citation validation & renumbering, token/cost estimation, warm SDK client/index handle caching, 3,802-token 13-section sample policy |
| Step 4 | `checkpoint-4` | Tagged & pushed (`ce2c365`) | Unbranded React + Vite UI with upload/paste, sample loader, session isolation, clickable citations, collapsible trace, stage timings & estimated cost. **Browser check:** manual check completed and approved. |
| Step 5 | `checkpoint-5` | Tagged & pushed (`fef3571`) | Gold-set evaluation (`eval/gold.json`, `eval/run_eval.py`, `eval/results.md` with 5 answerable + 2 unanswerable cases), `MIN_SCORE` review, and final `README.md` |
| Step 6 | `checkpoint-6` | Pending live URL check | Verified `vercel.json` (`services`, `regions: ["iad1"]`), git history secret scan, deployment prep. Tag after user confirms live Vercel URL works. |
