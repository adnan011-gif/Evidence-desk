"""FastAPI entrypoint for Evidence Desk."""

import logging
import os
import time
import uuid

# Configure writable tiktoken cache before importing chunker/ingest modules.
os.environ.setdefault("TIKTOKEN_CACHE_DIR", "/tmp/tiktoken_cache")
os.makedirs(os.environ["TIKTOKEN_CACHE_DIR"], exist_ok=True)

from dotenv import load_dotenv  # noqa: E402
from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

try:
    from .config import CONFIG, get_env_status, get_pinecone_index_name
    from .ingest import ProviderError, ingest_document
    from .query import query_documents
except ImportError:  # When Vercel executes from backend/ with entrypoint main:app
    from config import CONFIG, get_env_status, get_pinecone_index_name
    from ingest import ProviderError, ingest_document
    from query import query_documents

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("evidence_desk")

app = FastAPI(title="Evidence Desk API", version="0.1.0")


class IngestRequest(BaseModel):
    """Request payload for document ingestion."""

    text: str = Field(..., description="Raw document text or markdown.")
    source: str = Field(default="pasted", description="'pasted' or uploaded filename.")
    title: str = Field(default="", description="Optional document title.")
    session_id: str = Field(..., description="Browser-generated UUID isolating visitor data.")


class QueryRequest(BaseModel):
    """Request payload for grounded question answering."""

    question: str = Field(..., description="User question to answer from session documents.")
    session_id: str = Field(..., description="Browser-generated UUID isolating visitor data.")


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


@app.exception_handler(ProviderError)
async def provider_error_handler(request: Request, exc: ProviderError):
    """Return structured provider error responses without leaking secrets or stack traces."""
    request_id = getattr(request.state, "request_id", "unknown")
    logger.warning(
        "request_id=%s provider=%s status=%s message=%s",
        request_id,
        exc.provider,
        exc.status_code,
        exc.message,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.message,
            "provider": exc.provider,
            "request_id": request_id,
        },
    )


@app.get("/api/health")
def health_check() -> dict:
    """Return service status and non-secret pipeline parameters."""
    return {
        "status": "ok",
        "service": "evidence-desk-api",
        "config": {
            "index": get_pinecone_index_name(),
            "namespace": CONFIG.pinecone_namespace,
            "cloud": CONFIG.pinecone_cloud,
            "region": CONFIG.pinecone_region,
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
            "min_score_calibrated": CONFIG.min_score_calibrated,
            "llm_model": CONFIG.llm_model,
            "llm_thinking_level": CONFIG.llm_thinking_level,
            "max_answer_tokens": CONFIG.max_answer_tokens,
            "max_output_tokens": CONFIG.max_output_tokens,
        },
        "env_configured": get_env_status(),
    }


def _validate_uuid(value: str, field_name: str) -> str:
    try:
        return str(uuid.UUID(value.strip()))
    except (ValueError, AttributeError) as exc:
        raise HTTPException(
            status_code=400,
            detail=f"{field_name} must be a valid UUID.",
        ) from exc


@app.post("/api/ingest")
def ingest_endpoint(payload: IngestRequest, request: Request) -> dict:
    """Chunk, embed, upsert, and confirm search visibility for a session-scoped document."""
    session_id = _validate_uuid(payload.session_id, "session_id")

    if not payload.text or not payload.text.strip():
        raise HTTPException(status_code=400, detail="Document text cannot be empty.")

    if len(payload.text) > CONFIG.max_input_chars:
        raise HTTPException(
            status_code=413,
            detail=f"Document exceeds maximum length of {CONFIG.max_input_chars:,} characters.",
        )

    try:
        result = ingest_document(
            text=payload.text,
            source=payload.source,
            title=payload.title,
            session_id=session_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    request_id = getattr(request.state, "request_id", "unknown")
    logger.info(
        "request_id=%s stage=ingest doc_id=%s chunk_count=%s token_count=%s visibility_confirmed=%s timings=%s",
        request_id,
        result.doc_id[:12],
        result.chunk_count,
        result.token_count,
        result.visibility_confirmed,
        result.timings,
    )

    return {
        "doc_id": result.doc_id,
        "title": result.title,
        "source": result.source,
        "chunk_count": result.chunk_count,
        "token_count": result.token_count,
        "visibility_confirmed": result.visibility_confirmed,
        "timings": result.timings,
        "request_id": request_id,
    }


@app.post("/api/query")
def query_endpoint(payload: QueryRequest, request: Request) -> dict:
    """Retrieve, MMR-diversify, rerank, gate, and answer with validated citations."""
    session_id = _validate_uuid(payload.session_id, "session_id")

    if not payload.question or not payload.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    if len(payload.question) > CONFIG.max_question_chars:
        raise HTTPException(
            status_code=413,
            detail=f"Question exceeds maximum length of {CONFIG.max_question_chars:,} characters.",
        )

    result = query_documents(question=payload.question, session_id=session_id)
    request_id = getattr(request.state, "request_id", "unknown")
    logger.info(
        "request_id=%s stage=query answered=%s reason=%s fetched=%s before_rerank=%s after_rerank=%s cited=%s top_score=%s timings=%s token_usage=%s",
        request_id,
        result["answered"],
        result["reason"],
        result["candidate_order"]["pinecone_fetched"],
        len(result["candidate_order"]["before_rerank"]),
        len(result["candidate_order"]["after_rerank"]),
        len(result["cited_sources"]),
        result["gate"]["top_rerank_score"],
        result["timings"],
        result["token_usage"],
    )
    return {
        **result,
        "request_id": request_id,
    }
