"""Centralized fixed configuration for Evidence Desk."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class PipelineConfig:
    """Fixed pipeline parameters shared across ingestion, retrieval, and generation."""

    # Vector DB (Pinecone Starter serverless)
    pinecone_index_name: str = "evidence-chunks"
    pinecone_namespace: str = "evidence"
    pinecone_cloud: str = "aws"
    pinecone_region: str = "us-east-1"
    vector_metric: str = "cosine"
    pinecone_index_ready_timeout_s: int = 120
    pinecone_visibility_timeout_s: float = 20.0
    pinecone_visibility_poll_s: float = 0.5

    # Ingestion limits & batching
    max_input_chars: int = 200_000
    embed_batch_size: int = 96
    pinecone_upsert_batch_size: int = 64

    # Embeddings (Cohere)
    embedding_model: str = "embed-v5.0-pro"
    embedding_dimensions: int = 1024

    # Chunking (tiktoken approximation)
    tiktoken_encoding: str = "cl100k_base"
    chunk_size_tokens: int = 800
    chunk_overlap_tokens: int = 100

    # Retrieval (plain-Python MMR over Pinecone candidates)
    mmr_top_k: int = 20
    mmr_candidates_limit: int = 40
    mmr_diversity: float = 0.3

    # Reranking (Cohere)
    rerank_model: str = "rerank-v5.0-fast"
    rerank_top_n: int = 4
    # Provisional threshold for the no-answer gate (UNCALIBRATED; calibrated in Step 5).
    min_score: float = 0.25
    min_score_calibrated: bool = False

    # Generation (Google Gemini via google-genai)
    llm_model: str = "gemini-3.5-flash-lite"
    llm_thinking_level: str = "LOW"
    llm_include_thoughts: bool = False
    max_answer_tokens: int = 800
    # Includes internal thinking tokens plus visible candidate tokens.
    max_output_tokens: int = 1500
    max_question_chars: int = 4_000

    # Pricing rates (USD per 1M tokens, verified 2026-12-10)
    pricing_verified_date: str = "2026-12-10"
    cohere_embed_pro_per_1m_usd: float = 0.12
    cohere_rerank_fast_per_1m_usd: float = 0.02
    gemini_flash_lite_input_per_1m_usd: float = 0.30
    gemini_flash_lite_output_per_1m_usd: float = 2.50


CONFIG = PipelineConfig()


def get_pinecone_index_name() -> str:
    """Return configured Pinecone index name, defaulting to evidence-chunks."""
    return os.getenv("PINECONE_INDEX_NAME", "").strip() or CONFIG.pinecone_index_name


def get_env_status() -> dict[str, bool]:
    """Return boolean presence flags for required server-side secrets without exposing values."""
    return {
        "pinecone_api_key": bool(os.getenv("PINECONE_API_KEY")),
        "pinecone_index_name": bool(get_pinecone_index_name()),
        "cohere_api_key": bool(os.getenv("COHERE_API_KEY")),
        "gemini_api_key": bool(os.getenv("GEMINI_API_KEY")),
    }
