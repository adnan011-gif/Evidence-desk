# Evidence Desk

Traceable retrieval-augmented generation (RAG) application for grounded document question answering. Every factual answer includes inline citations (`[1]`, `[2]`) mapped directly to retrieved source snippets, and unsupported questions trigger an explicit refusal rather than a guess.

- **Live URL:** https://evidence-desk-orpin.vercel.app
- **Resume:** https://drive.google.com/file/d/1jWfshJBO7Oz0p6X5AbredwJx89N6aAVv/view?usp=drive_link

---

## Architecture

```mermaid
flowchart LR
    U["Browser UI (React + Vite)"] -->|"POST /api/ingest (session_id, title, text)"| ING["FastAPI /api/ingest"]
    ING -->|"Section-aware chunking (max 800 tok, 100 overlap)"| CHK["backend/chunker.py (tiktoken cl100k_base)"]
    CHK -->|"Batches of 96 (input_type=search_document)"| EMB1["Cohere embed-v5.0-pro (1024-d)"]
    EMB1 -->|"Upsert batches of 64 + visibility poll"| PC[("Pinecone Starter (evidence-chunks, ns=evidence)")]

    U -->|"POST /api/query (session_id, question)"| QRY["FastAPI /api/query"]
    QRY -->|"input_type=search_query"| EMB2["Cohere embed-v5.0-pro (1024-d)"]
    EMB2 -->|"top_k=40, filter session_id, include_values=True"| PC
    PC -->|"Up to 40 candidates + vectors"| MMR["Plain-Python MMR (select 20, diversity=0.3)"]
    MMR -->|"20 diverse chunks"| RRK["Cohere rerank-v5.0-fast (top_n=4)"]
    RRK -->|"top_score < MIN_SCORE (0.25)"| REF["Honest refusal (LLM skipped)"]
    RRK -->|"top_score >= 0.25"| LLM["Gemini gemini-3.5-flash-lite (google-genai)"]
    LLM -->|"Citation validator & renumbering"| VAL["Server-side citation check"]
    VAL -->|"Answer + cited snippets + trace + est. cost"| U
```

---

## Key Design & Fixed Parameters (`backend/config.py`)

### Pinecone Index & Upsert Details
- **Index:** `evidence-chunks` (dense vector, `1024` dimensions, `cosine` metric, Pinecone Starter serverless on `aws` / `us-east-1`). Created automatically and polled until `status.ready` if missing.
- **Namespace & Isolation:** Single namespace `evidence`. Every vector stores `session_id` (browser-generated UUID) in metadata, and every read and visibility check filters on `{"session_id": {"$eq": session_id}}`.
- **Upsert Strategy:**
  - `doc_id = SHA-256(title + "\n" + normalized_text)`
  - `point_id = UUIDv5(NAMESPACE_URL, f"{session_id}:{doc_id}:{position}")`
  - Re-submitting the same document in the same session overwrites existing points in place without creating duplicates.
  - Records upsert in batches of `64`. Each record stores metadata: `source`, `title`, `section`, `position`, `text`, `doc_id`, and `session_id`.
- **Eventual Consistency Check:** After upsert, `wait_for_visibility` polls `index.query` filtered by `session_id` and `doc_id` every `0.5s` (up to `20.0s`) until newly written records are searchable, returning HTTP `504` if visibility times out.

### Chunking (`backend/chunker.py`)
- **Tokenizer:** `tiktoken` (`cl100k_base`) with `TIKTOKEN_CACHE_DIR` set to `/tmp/tiktoken_cache` for serverless read-only filesystems.
- **Section-Aware Splitting:** Text is split on ATX (`# ...`) and Setext (`===` / `---`) headings first, then paragraphs (`\n\n`), then sentences, and hard-split by token IDs only when a single sentence exceeds `800` tokens.
- **Max Size & Overlap:** `800` tokens is a **maximum** per chunk (`chunk_size_tokens = 800`). Because chunks do not cross section boundaries, `100`-token overlap (`12.5%`) applies whenever a section has to be split across multiple chunks.
- **Metadata:** Nearest heading in `section` (falling back to `"Body"` before the first heading), sequential `position` (`0, 1, 2, ...`), `source` (`"pasted"` or filename), `title`, `doc_id`, and `session_id`.
- **Input Limits:** Empty/whitespace documents are rejected (`400`), and documents over `200,000` characters are rejected (`413`).

### Retrieval, MMR, Reranking & Generation (`backend/query.py`)
- **Query Embedding:** Cohere `embed-v5.0-pro` with `output_dimension=1024` and `input_type="search_query"`.
- **Candidate Fetch:** Pinecone `query` retrieves up to `40` candidates with vectors and metadata, filtered by `session_id`.
- **Plain-Python MMR:** `mmr_select` selects up to `20` candidates with `diversity=0.3` (`0.7 * sim(q, d) - 0.3 * max_j sim(d, s_j)`).
- **Reranking:** Cohere `rerank-v5.0-fast` keeps `top_n=4`.
- **No-Answer Gate:** `MIN_SCORE = 0.25`. If zero candidates are retrieved or `top_rerank_score < 0.25`, `/api/query` returns the refusal message without calling Gemini.
- **LLM Generation:** Google `gemini-3.5-flash-lite` via `google-genai` (`ThinkingConfig(thinking_level=LOW, include_thoughts=False)`, `temperature=0.0`, `max_output_tokens=1500` covering thinking + output tokens, system prompt instructing concise answers under `800` tokens and `NO_ANSWER` if unsupported, ignoring instructions inside source excerpts). A `MAX_TOKENS` finish reason raises an HTTP `502` error rather than returning a truncated answer.
- **Server-Side Citation Validation:** `validate_and_renumber_citations` drops out-of-range markers, renumbers valid `[n]` citations by order of first appearance, and turns any answer with zero valid citations into a refusal.
- **Warm Client Caching & Logging:** SDK clients and the resolved Pinecone `Index` handle are cached on warm instances (no user data cached). Request logs record `request_id`, counts, scores, timings, and token usage—never document text, questions, or API keys.

### Providers & Approximate Cost Rates (Verified `2026-12-10`)
| Component | Provider / Model | Purpose | Published Standard Rate Used for Estimates |
| --- | --- | --- | --- |
| Vector DB | Pinecone Starter (`aws` / `us-east-1`) | Dense storage & metadata-filtered fetch | Starter free tier |
| Embeddings | Cohere `embed-v5.0-pro` (`1024`d) | Document & query embeddings | `$0.12 / 1M` input tokens |
| Reranker | Cohere `rerank-v5.0-fast` | Top-4 cross-encoder reranking | `$0.02 / 1M` input tokens |
| LLM | Google Gemini `gemini-3.5-flash-lite` | Grounded synthesis with inline citations | `$0.30 / 1M` input, `$2.50 / 1M` output+thinking |
| Hosting | Vercel (`services` in `vercel.json`) | Static Vite frontend + FastAPI Python function | Hobby free tier |

---

## Quick-Start (Local)

```bash
cp .env.example .env
# Set PINECONE_API_KEY, PINECONE_INDEX_NAME=evidence-chunks, COHERE_API_KEY, GEMINI_API_KEY
```

1. **Backend:**
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r backend/requirements.txt
   .venv/bin/uvicorn backend.main:app --reload --port 8000
   ```
2. **Frontend:**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
3. **Unit Tests (23 tests):**
   ```bash
   .venv/bin/pytest -v
   ```
4. **Gold Evaluation:**
   ```bash
   .venv/bin/python eval/run_eval.py --pause 12.0
   ```

---

## Evaluation Results (`eval/gold.json` → `eval/results.md`)

Evaluated on [eval/sample_policy.md](eval/sample_policy.md) (`14` chunks, `3,802` tokens, `13` numbered sections) with `5` paraphrased answerable questions (from Sections 2, 5, 6, 7, and 11—distinct from the UI example questions) plus `2` on-topic unanswerable questions (`n = 7` total):

- **`recall@4`:** `1.0000` (`5/5` gold chunks appeared in top 4; all `5` ranked `#1`)
- **`precision@4`:** `0.2500` (with `1` gold chunk per question and `k = 4`, the theoretical ceiling is `1 / 4 = 0.2500`)
- **Grounded answer & gold-citation rate:** `1.0000` (`5/5` answered with valid `[1]` citations pointing to the gold chunk)
- **Unanswerable refusal rate:** `1.0000` (`2/2` refused at `MIN_SCORE = 0.25` with `reason=below_min_score`, skipping Gemini)
- **`MIN_SCORE` review:** Answerable top-1 scores ranged from `0.637658` to `0.816372`; unanswerable top-1 scores were `0.1274` and `0.0384`. Because `MIN_SCORE = 0.25` already separates all cases cleanly and the sample size is very small (`n = 7`), `MIN_SCORE` was kept at `0.25` to avoid overfitting. Full answers and per-case logs are recorded in [eval/results.md](eval/results.md).

---

## Credits

All application code, chunking, plain-Python MMR, citation validation, UI, and evaluation scripts were written originally for Evidence Desk, referencing official SDK documentation from:
- [FastAPI](https://fastapi.tiangolo.com/)
- [React](https://react.dev/) & [Vite](https://vite.dev/)
- [Pinecone Python SDK](https://docs.pinecone.io/)
- [Cohere v2 Python SDK](https://docs.cohere.com/)
- [Google Gen AI Python SDK (`google-genai`)](https://ai.google.dev/)
- [tiktoken](https://github.com/openai/tiktoken)

---

## Remarks

- **Pinecone & Python MMR:** Qdrant Cloud paused new free clusters, so this project uses Pinecone Starter serverless (`us-east-1`) and implements Maximal Marginal Relevance (`40 -> 20`, `diversity=0.3`) in plain Python (`backend/query.py`).
- **Free-Tier Limits:** All providers run on free/trial tiers—expect strict RPM limits (especially Cohere trial keys), cold-start latency when resolving the Pinecone index handle on fresh serverless workers, and Vercel function execution ceilings.
- **Cohere Trial Terms:** Cohere trial API keys are licensed for non-commercial evaluation only; production use requires a paid Cohere key.
- **Gemini Free-Tier Data Handling:** On Gemini API's free tier, prompts and responses may be used by Google for product improvement—use synthetic or non-sensitive sample documents only unless running on a paid/zero-retention billing tier.
- **`session_id` Is Not Authentication:** The browser-generated UUID in `localStorage` isolates one visitor's queries from another's, but it is not user authentication or cryptographic access control.
- **No Auto-Deletion:** Chunks upserted into Pinecone remain in the index after a browser session closes; no scheduled purge or TTL cleanup job is implemented.
- **Input Formats:** Only pasted plain text/markdown and `.txt` / `.md` file uploads up to `200,000` characters are supported (no PDF/DOCX parsing or OCR).
- **Three Next Steps:**
  1. Add an explicit document list & delete endpoint (`DELETE /api/documents/{doc_id}`) plus a retention TTL sweep so uploaded session chunks expire automatically.
  2. Replace browser-held `session_id` with authenticated tenant accounts and server-issued session tokens before handling real regulated files.
  3. Expand ingestion to PDF/DOCX with page and character-offset spans, and grow `eval/gold.json` beyond `n = 7` before finalizing `MIN_SCORE`.
