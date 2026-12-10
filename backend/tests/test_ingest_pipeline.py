"""Integration-style unit tests for Cohere batching and Qdrant upsert behavior."""

from types import SimpleNamespace

import pytest
from qdrant_client import QdrantClient

from backend.config import CONFIG
from backend.ingest import ProviderError, ingest_document


SESSION_A = "11111111-1111-4111-8111-111111111111"
SESSION_B = "22222222-2222-4222-8222-222222222222"


class FakeCohereClient:
    """Stub Cohere v2 client recording embed calls and returning 1024-d unit vectors."""

    def __init__(self, fail_with=None):
        self.calls = []
        self.fail_with = fail_with

    def embed(self, *, model, texts, input_type, output_dimension, embedding_types):
        if self.fail_with is not None:
            raise self.fail_with
        self.calls.append(
            {
                "model": model,
                "count": len(texts),
                "input_type": input_type,
                "output_dimension": output_dimension,
                "embedding_types": embedding_types,
            }
        )
        vectors = [[0.01] * output_dimension for _ in texts]
        return SimpleNamespace(embeddings=SimpleNamespace(float=vectors))


def test_ingest_creates_collection_indexes_and_is_idempotent():
    qdrant = QdrantClient(":memory:")
    cohere_stub = FakeCohereClient()

    doc = "# Overview\nEvidence Desk traces every claim.\n\n# Audit\nLogs retain 7 years."
    first = ingest_document(
        text=doc,
        source="policy.md",
        title="Policy",
        session_id=SESSION_A,
        cohere_client=cohere_stub,
        qdrant_client=qdrant,
    )
    second = ingest_document(
        text=doc,
        source="policy.md",
        title="Policy",
        session_id=SESSION_A,
        cohere_client=cohere_stub,
        qdrant_client=qdrant,
    )

    assert first.doc_id == second.doc_id
    assert first.chunk_count == 2
    assert cohere_stub.calls[0]["model"] == CONFIG.embedding_model
    assert cohere_stub.calls[0]["input_type"] == "search_document"
    assert cohere_stub.calls[0]["output_dimension"] == CONFIG.embedding_dimensions

    # Re-ingesting the same document overwrites rather than duplicating points.
    count_a = qdrant.count(collection_name=CONFIG.qdrant_collection).count
    assert count_a == 2

    # Different session gets separate isolated points.
    ingest_document(
        text=doc,
        source="policy.md",
        title="Policy",
        session_id=SESSION_B,
        cohere_client=cohere_stub,
        qdrant_client=qdrant,
    )
    count_total = qdrant.count(collection_name=CONFIG.qdrant_collection).count
    assert count_total == 4


def test_ingest_batches_over_96_chunks():
    qdrant = QdrantClient(":memory:")
    cohere_stub = FakeCohereClient()

    # 105 separate heading sections guarantees 105 chunks (> 96 embed batch and > 64 upsert batch).
    doc = "\n\n".join(f"# Section {i}\nClause {i} compliance evidence text." for i in range(105))
    result = ingest_document(
        text=doc,
        source="large.md",
        title="Large Doc",
        session_id=SESSION_A,
        cohere_client=cohere_stub,
        qdrant_client=qdrant,
    )

    assert result.chunk_count == 105
    assert [c["count"] for c in cohere_stub.calls] == [96, 9]
    assert qdrant.count(collection_name=CONFIG.qdrant_collection).count == 105


def test_ingest_maps_cohere_rate_limit_to_429():
    from cohere.core.api_error import ApiError

    qdrant = QdrantClient(":memory:")
    rate_err = ApiError(status_code=429, body={"message": "Too many requests"})
    cohere_stub = FakeCohereClient(fail_with=rate_err)

    with pytest.raises(ProviderError) as exc_info:
        ingest_document(
            text="Some policy text.",
            source="pasted",
            title="Test",
            session_id=SESSION_A,
            cohere_client=cohere_stub,
            qdrant_client=qdrant,
        )

    assert exc_info.value.status_code == 429
    assert exc_info.value.provider == "cohere"
