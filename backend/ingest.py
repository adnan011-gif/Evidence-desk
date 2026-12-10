"""Ingestion pipeline: Cohere embeddings and Qdrant Cloud batched upsert."""

from dataclasses import dataclass
import os
import time

import cohere
from cohere.core.api_error import ApiError as CohereApiError
from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import UnexpectedResponse

try:
    from .chunker import Chunk, chunk_document
    from .config import CONFIG
except ImportError:
    from chunker import Chunk, chunk_document
    from config import CONFIG


class ProviderError(Exception):
    """Structured error raised when an external provider fails or rate-limits."""

    def __init__(self, status_code: int, provider: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.provider = provider
        self.message = message


@dataclass(frozen=True)
class IngestResult:
    """Result summary returned by POST /api/ingest."""

    doc_id: str
    title: str
    source: str
    chunk_count: int
    token_count: int
    timings: dict[str, float]


def _require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ProviderError(
            status_code=500,
            provider="config",
            message=f"Server configuration error: missing {name}.",
        )
    return value


def get_cohere_client() -> cohere.ClientV2:
    """Create a Cohere v2 client using the server-side API key."""
    return cohere.ClientV2(api_key=_require_env("COHERE_API_KEY"))


def get_qdrant_client() -> QdrantClient:
    """Create a Qdrant Cloud client using server-side credentials."""
    return QdrantClient(
        url=_require_env("QDRANT_URL"),
        api_key=_require_env("QDRANT_API_KEY"),
        timeout=30.0,
    )


def ensure_collection(client: QdrantClient) -> None:
    """Create the Qdrant collection and required keyword payload indexes if missing."""
    collection = CONFIG.qdrant_collection
    try:
        if not client.collection_exists(collection):
            client.create_collection(
                collection_name=collection,
                vectors_config=models.VectorParams(
                    size=CONFIG.embedding_dimensions,
                    distance=models.Distance.COSINE,
                ),
            )

        info = client.get_collection(collection)
        existing_schema = info.payload_schema or {}
        for field_name in ("session_id", "doc_id"):
            if field_name not in existing_schema:
                client.create_payload_index(
                    collection_name=collection,
                    field_name=field_name,
                    field_schema=models.PayloadSchemaType.KEYWORD,
                    wait=True,
                )
    except UnexpectedResponse as exc:
        status = 429 if exc.status_code == 429 else 502
        raise ProviderError(
            status_code=status,
            provider="qdrant",
            message=f"Qdrant collection setup failed (HTTP {exc.status_code}).",
        ) from exc
    except Exception as exc:
        raise ProviderError(
            status_code=502,
            provider="qdrant",
            message="Unable to connect to Qdrant Cloud.",
        ) from exc


def embed_chunks(co: cohere.ClientV2, chunks: list[Chunk]) -> list[list[float]]:
    """Embed document chunks in batches using Cohere embed-v5.0-pro."""
    vectors: list[list[float]] = []
    batch_size = CONFIG.embed_batch_size

    for start in range(0, len(chunks), batch_size):
        batch_texts = [c.text for c in chunks[start : start + batch_size]]
        try:
            response = co.embed(
                model=CONFIG.embedding_model,
                texts=batch_texts,
                input_type="search_document",
                output_dimension=CONFIG.embedding_dimensions,
                embedding_types=["float"],
            )
            batch_vectors = response.embeddings.float
            if not batch_vectors or len(batch_vectors) != len(batch_texts):
                raise ProviderError(
                    status_code=502,
                    provider="cohere",
                    message="Cohere returned an unexpected number of embeddings.",
                )
            vectors.extend(batch_vectors)
        except ProviderError:
            raise
        except CohereApiError as exc:
            status = getattr(exc, "status_code", None)
            if status == 429:
                raise ProviderError(
                    status_code=429,
                    provider="cohere",
                    message="Cohere embedding rate limit reached. Please wait and retry.",
                ) from exc
            raise ProviderError(
                status_code=502,
                provider="cohere",
                message=f"Cohere embedding request failed (HTTP {status or 'error'}).",
            ) from exc
        except Exception as exc:
            raise ProviderError(
                status_code=502,
                provider="cohere",
                message="Unable to reach Cohere embeddings API.",
            ) from exc

    return vectors


def upsert_chunks(
    client: QdrantClient,
    chunks: list[Chunk],
    vectors: list[list[float]],
) -> None:
    """Upsert embedded chunks into Qdrant in batches using deterministic point IDs."""
    ensure_collection(client)
    points = [
        models.PointStruct(
            id=chunk.point_id,
            vector=vector,
            payload={
                "source": chunk.source,
                "title": chunk.title,
                "section": chunk.section,
                "position": chunk.position,
                "text": chunk.text,
                "doc_id": chunk.doc_id,
                "session_id": chunk.session_id,
            },
        )
        for chunk, vector in zip(chunks, vectors)
    ]

    batch_size = CONFIG.qdrant_upsert_batch_size
    for start in range(0, len(points), batch_size):
        batch = points[start : start + batch_size]
        try:
            client.upsert(
                collection_name=CONFIG.qdrant_collection,
                points=batch,
                wait=True,
            )
        except UnexpectedResponse as exc:
            status = 429 if exc.status_code == 429 else 502
            raise ProviderError(
                status_code=status,
                provider="qdrant",
                message=f"Qdrant upsert failed (HTTP {exc.status_code}).",
            ) from exc
        except Exception as exc:
            raise ProviderError(
                status_code=502,
                provider="qdrant",
                message="Qdrant upsert failed due to a connection error.",
            ) from exc


def ingest_document(
    text: str,
    source: str,
    title: str,
    session_id: str,
    cohere_client: cohere.ClientV2 | None = None,
    qdrant_client: QdrantClient | None = None,
) -> IngestResult:
    """Chunk, embed, and upsert a document for the given session."""
    total_start = time.perf_counter()

    chunk_start = time.perf_counter()
    doc_id, token_count, chunks = chunk_document(
        text=text,
        source=source,
        title=title,
        session_id=session_id,
    )
    chunk_ms = round((time.perf_counter() - chunk_start) * 1000, 2)

    if not chunks:
        raise ValueError("Document contains no indexable text after normalization.")

    co = cohere_client or get_cohere_client()
    embed_start = time.perf_counter()
    vectors = embed_chunks(co, chunks)
    embed_ms = round((time.perf_counter() - embed_start) * 1000, 2)

    qdrant = qdrant_client or get_qdrant_client()
    qdrant_start = time.perf_counter()
    upsert_chunks(qdrant, chunks, vectors)
    qdrant_ms = round((time.perf_counter() - qdrant_start) * 1000, 2)

    total_ms = round((time.perf_counter() - total_start) * 1000, 2)
    return IngestResult(
        doc_id=doc_id,
        title=chunks[0].title,
        source=chunks[0].source,
        chunk_count=len(chunks),
        token_count=token_count,
        timings={
            "chunk_ms": chunk_ms,
            "embed_ms": embed_ms,
            "qdrant_ms": qdrant_ms,
            "total_ms": total_ms,
        },
    )
