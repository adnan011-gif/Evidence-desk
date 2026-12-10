"""Ingestion pipeline: Cohere embeddings and Pinecone serverless batched upsert."""

from dataclasses import dataclass
import os
import time

import cohere
from cohere.core.api_error import ApiError as CohereApiError
from pinecone import Pinecone
from pinecone.exceptions import PineconeApiException, PineconeException

try:
    from .chunker import Chunk, chunk_document
    from .config import CONFIG, get_pinecone_index_name
except ImportError:
    from chunker import Chunk, chunk_document
    from config import CONFIG, get_pinecone_index_name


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
    visibility_confirmed: bool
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


# Warm-instance SDK client and index handle caches (never stores user data).
_COHERE_CLIENT_CACHE: dict[str, cohere.ClientV2] = {}
_PINECONE_CLIENT_CACHE: dict[str, Pinecone] = {}
_PINECONE_INDEX_CACHE: dict[tuple[str, str], object] = {}


def get_cohere_client() -> cohere.ClientV2:
    """Return a cached Cohere v2 client for the configured API key."""
    api_key = _require_env("COHERE_API_KEY")
    client = _COHERE_CLIENT_CACHE.get(api_key)
    if client is None:
        client = cohere.ClientV2(api_key=api_key)
        _COHERE_CLIENT_CACHE[api_key] = client
    return client


def get_pinecone_client() -> Pinecone:
    """Return a cached Pinecone client for the configured API key."""
    api_key = _require_env("PINECONE_API_KEY")
    client = _PINECONE_CLIENT_CACHE.get(api_key)
    if client is None:
        client = Pinecone(api_key=api_key)
        _PINECONE_CLIENT_CACHE[api_key] = client
    return client


def invalidate_pinecone_index_cache(index_name: str | None = None) -> None:
    """Drop cached Pinecone Index handles (e.g., if an index was deleted externally)."""
    target_name = index_name or get_pinecone_index_name()
    for key in [k for k in _PINECONE_INDEX_CACHE if k[1] == target_name]:
        _PINECONE_INDEX_CACHE.pop(key, None)


def get_pinecone_index(
    pc: Pinecone | None = None,
    index_name: str | None = None,
    create_if_missing: bool = False,
):
    """Return a warm-cached Pinecone Index handle, avoiding per-request describe lookups."""
    target_name = index_name or get_pinecone_index_name()
    if pc is not None:
        if create_if_missing:
            return ensure_index(pc, target_name)
        if not pc.indexes.exists(target_name):
            return None
        desc = pc.indexes.describe(target_name)
        if not (desc.status and desc.status.ready and desc.host):
            return None
        return pc.index(name=target_name, host=desc.host)

    api_key = _require_env("PINECONE_API_KEY")
    cache_key = (api_key, target_name)
    cached = _PINECONE_INDEX_CACHE.get(cache_key)
    if cached is not None:
        return cached

    client = get_pinecone_client()
    if create_if_missing:
        index = ensure_index(client, target_name)
        _PINECONE_INDEX_CACHE[cache_key] = index
        return index

    if not client.indexes.exists(target_name):
        return None
    desc = client.indexes.describe(target_name)
    if not (desc.status and desc.status.ready and desc.host):
        return None
    index = client.index(name=target_name, host=desc.host)
    _PINECONE_INDEX_CACHE[cache_key] = index
    return index


def ensure_index(pc: Pinecone, index_name: str | None = None):
    """Create the Pinecone serverless index if missing, wait until ready, and return Index client."""
    target_name = index_name or get_pinecone_index_name()
    timeout_s = CONFIG.pinecone_index_ready_timeout_s

    try:
        if not pc.indexes.exists(target_name):
            pc.indexes.create(
                name=target_name,
                schema={
                    "fields": {
                        "_values": {
                            "type": "dense_vector",
                            "dimension": CONFIG.embedding_dimensions,
                            "metric": CONFIG.vector_metric,
                        }
                    }
                },
                deployment={
                    "deployment_type": "managed",
                    "cloud": CONFIG.pinecone_cloud,
                    "region": CONFIG.pinecone_region,
                },
                timeout=timeout_s,
            )

        deadline = time.monotonic() + timeout_s
        desc = pc.indexes.describe(target_name)
        while not (desc.status and desc.status.ready and desc.host):
            if time.monotonic() >= deadline:
                raise ProviderError(
                    status_code=504,
                    provider="pinecone",
                    message=f"Pinecone index '{target_name}' did not become ready within {timeout_s}s.",
                )
            time.sleep(1.0)
            desc = pc.indexes.describe(target_name)

        return pc.index(name=target_name, host=desc.host)
    except ProviderError:
        raise
    except PineconeApiException as exc:
        status = 429 if exc.status_code == 429 else 502
        raise ProviderError(
            status_code=status,
            provider="pinecone",
            message=f"Pinecone index setup failed (HTTP {exc.status_code}).",
        ) from exc
    except PineconeException as exc:
        raise ProviderError(
            status_code=502,
            provider="pinecone",
            message="Pinecone index setup failed.",
        ) from exc
    except Exception as exc:
        raise ProviderError(
            status_code=502,
            provider="pinecone",
            message="Unable to connect to Pinecone.",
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
    index,
    chunks: list[Chunk],
    vectors: list[list[float]],
) -> None:
    """Upsert embedded chunks into a single Pinecone namespace in batches."""
    records = [
        {
            "id": chunk.point_id,
            "values": vector,
            "metadata": {
                "source": chunk.source,
                "title": chunk.title,
                "section": chunk.section,
                "position": chunk.position,
                "text": chunk.text,
                "doc_id": chunk.doc_id,
                "session_id": chunk.session_id,
            },
        }
        for chunk, vector in zip(chunks, vectors)
    ]

    batch_size = CONFIG.pinecone_upsert_batch_size
    for start in range(0, len(records), batch_size):
        batch = records[start : start + batch_size]
        try:
            index.upsert(
                vectors=batch,
                namespace=CONFIG.pinecone_namespace,
                show_progress=False,
            )
        except PineconeApiException as exc:
            status = 429 if exc.status_code == 429 else 502
            raise ProviderError(
                status_code=status,
                provider="pinecone",
                message=f"Pinecone upsert failed (HTTP {exc.status_code}).",
            ) from exc
        except PineconeException as exc:
            raise ProviderError(
                status_code=502,
                provider="pinecone",
                message="Pinecone upsert failed.",
            ) from exc
        except Exception as exc:
            raise ProviderError(
                status_code=502,
                provider="pinecone",
                message="Pinecone upsert failed due to a connection error.",
            ) from exc


def wait_for_visibility(
    index,
    chunks: list[Chunk],
    vectors: list[list[float]],
    session_id: str,
    doc_id: str,
    timeout_s: float = CONFIG.pinecone_visibility_timeout_s,
    poll_s: float = CONFIG.pinecone_visibility_poll_s,
) -> bool:
    """Poll Pinecone query until upserted records are searchable under session_id + doc_id."""
    if not chunks or not vectors:
        return True

    expected_top_k = min(len(chunks), 20)
    probe_id = chunks[0].point_id
    deadline = time.monotonic() + timeout_s

    while True:
        try:
            res = index.query(
                namespace=CONFIG.pinecone_namespace,
                vector=vectors[0],
                top_k=expected_top_k,
                filter={
                    "session_id": {"$eq": session_id},
                    "doc_id": {"$eq": doc_id},
                },
                include_values=False,
                include_metadata=False,
            )
            matches = getattr(res, "matches", None) or []
            matched_ids = {getattr(m, "id", None) for m in matches}
            if probe_id in matched_ids and len(matches) >= expected_top_k:
                return True
        except PineconeApiException as exc:
            status = 429 if exc.status_code == 429 else 502
            raise ProviderError(
                status_code=status,
                provider="pinecone",
                message=f"Pinecone visibility check failed (HTTP {exc.status_code}).",
            ) from exc
        except PineconeException as exc:
            raise ProviderError(
                status_code=502,
                provider="pinecone",
                message="Pinecone visibility check failed.",
            ) from exc
        except Exception as exc:
            raise ProviderError(
                status_code=502,
                provider="pinecone",
                message="Pinecone visibility check failed due to a connection error.",
            ) from exc

        if time.monotonic() >= deadline:
            raise ProviderError(
                status_code=504,
                provider="pinecone",
                message=(
                    f"Records were upserted to Pinecone, but did not become searchable "
                    f"within {timeout_s:.0f}s. Please retry your query shortly."
                ),
            )
        time.sleep(poll_s)


def ingest_document(
    text: str,
    source: str,
    title: str,
    session_id: str,
    cohere_client: cohere.ClientV2 | None = None,
    pinecone_client: Pinecone | None = None,
) -> IngestResult:
    """Chunk, embed, upsert, and confirm search visibility for a session-scoped document."""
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

    pinecone_start = time.perf_counter()
    index = get_pinecone_index(pc=pinecone_client, create_if_missing=True)
    upsert_chunks(index, chunks, vectors)
    pinecone_ms = round((time.perf_counter() - pinecone_start) * 1000, 2)

    visibility_start = time.perf_counter()
    visibility_confirmed = wait_for_visibility(
        index=index,
        chunks=chunks,
        vectors=vectors,
        session_id=session_id,
        doc_id=doc_id,
    )
    visibility_ms = round((time.perf_counter() - visibility_start) * 1000, 2)

    total_ms = round((time.perf_counter() - total_start) * 1000, 2)
    return IngestResult(
        doc_id=doc_id,
        title=chunks[0].title,
        source=chunks[0].source,
        chunk_count=len(chunks),
        token_count=token_count,
        visibility_confirmed=visibility_confirmed,
        timings={
            "chunk_ms": chunk_ms,
            "embed_ms": embed_ms,
            "pinecone_ms": pinecone_ms,
            "visibility_ms": visibility_ms,
            "total_ms": total_ms,
        },
    )
