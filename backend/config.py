"""Centralized fixed configuration for Evidence Desk."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class PipelineConfig:
    """Fixed pipeline parameters shared across ingestion, retrieval, and generation."""

    # Vector DB (Qdrant Cloud)
    qdrant_collection: str = "evidence_chunks"
    vector_distance: str = "cosine"

    # Ingestion limits & batching
    max_input_chars: int = 200_000
    embed_batch_size: int = 96
    qdrant_upsert_batch_size: int = 64

    # Embeddings (Cohere)
    embedding_model: str = "embed-v5.0-pro"
    embedding_dimensions: int = 1024

    # Chunking (tiktoken approximation)
    tiktoken_encoding: str = "cl100k_base"
    chunk_size_tokens: int = 800
    chunk_overlap_tokens: int = 100

    # Retrieval (Qdrant MMR)
    mmr_top_k: int = 20
    mmr_candidates_limit: int = 40
    mmr_diversity: float = 0.3

    # Reranking (Cohere)
    rerank_model: str = "rerank-v5.0-fast"
    rerank_top_n: int = 4
    # Initial threshold for the no-answer gate; calibrated during evaluation.
    min_score: float = 0.25

    # Generation (Groq)
    llm_model: str = "openai/gpt-oss-120b"
    llm_reasoning_effort: str = "low"
    llm_include_reasoning: bool = False
    max_answer_tokens: int = 800
    # Includes internal reasoning tokens plus visible answer tokens.
    max_completion_tokens: int = 1500


CONFIG = PipelineConfig()


def get_env_status() -> dict[str, bool]:
    """Return boolean presence flags for required server-side secrets without exposing values."""
    return {
        "qdrant_url": bool(os.getenv("QDRANT_URL")),
        "qdrant_api_key": bool(os.getenv("QDRANT_API_KEY")),
        "cohere_api_key": bool(os.getenv("COHERE_API_KEY")),
        "groq_api_key": bool(os.getenv("GROQ_API_KEY")),
    }
