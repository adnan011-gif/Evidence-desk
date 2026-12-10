"""FastAPI entrypoint for Evidence Desk."""

import logging
import time
import uuid

from dotenv import load_dotenv
from fastapi import FastAPI, Request

try:
    from .config import CONFIG, get_env_status
except ImportError:  # When Vercel executes from backend/ with entrypoint main:app
    from config import CONFIG, get_env_status

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("evidence_desk")

app = FastAPI(title="Evidence Desk API", version="0.1.0")


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """Attach a request ID and log basic request timing without logging payloads or secrets."""
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Request-Id"] = request_id
    logger.info(
        "request_id=%s method=%s path=%s status=%s duration_ms=%s",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response


@app.get("/api/health")
def health_check() -> dict:
    """Return service status and non-secret pipeline parameters."""
    return {
        "status": "ok",
        "service": "evidence-desk-api",
        "config": {
            "collection": CONFIG.qdrant_collection,
            "embedding_model": CONFIG.embedding_model,
            "embedding_dimensions": CONFIG.embedding_dimensions,
            "chunk_size_tokens": CONFIG.chunk_size_tokens,
            "chunk_overlap_tokens": CONFIG.chunk_overlap_tokens,
            "mmr_top_k": CONFIG.mmr_top_k,
            "mmr_candidates_limit": CONFIG.mmr_candidates_limit,
            "mmr_diversity": CONFIG.mmr_diversity,
            "rerank_model": CONFIG.rerank_model,
            "rerank_top_n": CONFIG.rerank_top_n,
            "min_score": CONFIG.min_score,
            "llm_model": CONFIG.llm_model,
            "max_answer_tokens": CONFIG.max_answer_tokens,
            "max_completion_tokens": CONFIG.max_completion_tokens,
        },
        "env_configured": get_env_status(),
    }
