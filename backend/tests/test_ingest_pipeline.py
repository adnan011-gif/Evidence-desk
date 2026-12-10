"""Unit tests for Cohere batching, Pinecone index setup, upsert, and visibility polling."""

from types import SimpleNamespace

import pytest
from cohere.core.api_error import ApiError as CohereApiError
from pinecone.exceptions import PineconeApiException

from backend.config import CONFIG
from backend.ingest import (
    ProviderError,
    get_pinecone_index,
    ingest_document,
    invalidate_pinecone_index_cache,
    wait_for_visibility,
)


SESSION_A = "11111111-1111-4111-8111-111111111111"
SESSION_B = "22222222-2222-4222-8222-222222222222"


class FakeCohereClient:
    """Stub Cohere v2 client recording embed calls and returning 1024-d vectors."""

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


class FakePineconeIndex:
    """In-memory stub for a Pinecone data-plane Index."""

    def __init__(self, empty_queries_before_visible=0, fail_upsert_with=None):
        self.records_by_ns = {}
        self.upsert_batches = []
        self.query_calls = 0
        self.empty_queries_before_visible = empty_queries_before_visible
        self.fail_upsert_with = fail_upsert_with

    def upsert(self, *, vectors, namespace="", show_progress=False):
        if self.fail_upsert_with is not None:
            raise self.fail_upsert_with
        self.upsert_batches.append((namespace, len(vectors)))
        store = self.records_by_ns.setdefault(namespace, {})
        for rec in vectors:
            store[rec["id"]] = rec

    def query(
        self,
        *,
        namespace="",
        vector,
        top_k,
        filter=None,
        include_values=False,
        include_metadata=False,
    ):
        self.query_calls += 1
        if self.query_calls <= self.empty_queries_before_visible:
            return SimpleNamespace(matches=[])

        store = self.records_by_ns.get(namespace, {})
        sess_eq = (filter or {}).get("session_id", {}).get("$eq")
        doc_eq = (filter or {}).get("doc_id", {}).get("$eq")
        matches = []
        for rec_id, rec in store.items():
            meta = rec["metadata"]
            if sess_eq and meta.get("session_id") != sess_eq:
                continue
            if doc_eq and meta.get("doc_id") != doc_eq:
                continue
            matches.append(SimpleNamespace(id=rec_id, score=0.99))
            if len(matches) >= top_k:
                break
        return SimpleNamespace(matches=matches)


class FakeIndexesControlPlane:
    """Stub for Pinecone.indexes control-plane operations."""

    def __init__(self, initially_exists=False, ready_after_describes=1):
        self.created_calls = []
        self.exists_flag = initially_exists
        self.describe_calls = 0
        self.ready_after_describes = ready_after_describes

    def exists(self, name):
        return self.exists_flag

    def create(self, **kwargs):
        self.created_calls.append(kwargs)
        self.exists_flag = True

    def describe(self, name):
        self.describe_calls += 1
        is_ready = self.describe_calls >= self.ready_after_describes
        return SimpleNamespace(
            name=name,
            host=f"https://{name}-abc.svc.us-east-1-aws.pinecone.io",
            status=SimpleNamespace(ready=is_ready),
        )


class FakePineconeClient:
    """Stub for Pinecone client returning FakeIndexesControlPlane and FakePineconeIndex."""

    def __init__(self, initially_exists=False, empty_queries_before_visible=0, fail_upsert_with=None):
        self.indexes = FakeIndexesControlPlane(initially_exists=initially_exists)
        self.fake_index = FakePineconeIndex(
            empty_queries_before_visible=empty_queries_before_visible,
            fail_upsert_with=fail_upsert_with,
        )
        self.index_calls = []

    def index(self, *, name="", host=""):
        self.index_calls.append((name, host))
        return self.fake_index


def test_ingest_creates_index_if_missing_and_is_idempotent(monkeypatch):
    monkeypatch.setattr("backend.ingest.time.sleep", lambda _: None)
    pc_stub = FakePineconeClient(initially_exists=False)
    cohere_stub = FakeCohereClient()

    doc = "# Overview\nEvidence Desk traces every claim.\n\n# Audit\nLogs retain 7 years."
    first = ingest_document(
        text=doc,
        source="policy.md",
        title="Policy",
        session_id=SESSION_A,
        cohere_client=cohere_stub,
        pinecone_client=pc_stub,
    )
    second = ingest_document(
        text=doc,
        source="policy.md",
        title="Policy",
        session_id=SESSION_A,
        cohere_client=cohere_stub,
        pinecone_client=pc_stub,
    )

    assert len(pc_stub.indexes.created_calls) == 1
    created = pc_stub.indexes.created_calls[0]
    assert created["name"] == CONFIG.pinecone_index_name
    assert created["schema"]["fields"]["_values"]["dimension"] == 1024
    assert created["schema"]["fields"]["_values"]["metric"] == "cosine"
    assert created["deployment"]["cloud"] == "aws"
    assert created["deployment"]["region"] == "us-east-1"

    assert first.doc_id == second.doc_id
    assert first.chunk_count == 2
    assert first.visibility_confirmed is True
    assert cohere_stub.calls[0]["input_type"] == "search_document"
    assert cohere_stub.calls[0]["output_dimension"] == 1024

    # Single namespace, re-ingest overwrites the same 2 points.
    ns_store = pc_stub.fake_index.records_by_ns[CONFIG.pinecone_namespace]
    assert len(ns_store) == 2

    # Different session writes isolated records into the same single namespace.
    ingest_document(
        text=doc,
        source="policy.md",
        title="Policy",
        session_id=SESSION_B,
        cohere_client=cohere_stub,
        pinecone_client=pc_stub,
    )
    assert len(ns_store) == 4


def test_ingest_batches_over_96_chunks_and_64_records(monkeypatch):
    monkeypatch.setattr("backend.ingest.time.sleep", lambda _: None)
    pc_stub = FakePineconeClient(initially_exists=True)
    cohere_stub = FakeCohereClient()

    doc = "\n\n".join(f"# Section {i}\nClause {i} compliance evidence text." for i in range(105))
    result = ingest_document(
        text=doc,
        source="large.md",
        title="Large Doc",
        session_id=SESSION_A,
        cohere_client=cohere_stub,
        pinecone_client=pc_stub,
    )

    assert result.chunk_count == 105
    assert [c["count"] for c in cohere_stub.calls] == [96, 9]
    assert pc_stub.fake_index.upsert_batches == [("evidence", 64), ("evidence", 41)]
    assert len(pc_stub.fake_index.records_by_ns["evidence"]) == 105


def test_visibility_polling_retries_and_times_out_honestly(monkeypatch):
    monkeypatch.setattr("backend.ingest.time.sleep", lambda _: None)

    # Case 1: Becomes visible on the 3rd query poll.
    pc_stub = FakePineconeClient(initially_exists=True, empty_queries_before_visible=2)
    cohere_stub = FakeCohereClient()
    result = ingest_document(
        text="Retention period is 7 years.",
        source="pasted",
        title="Retention",
        session_id=SESSION_A,
        cohere_client=cohere_stub,
        pinecone_client=pc_stub,
    )
    assert result.visibility_confirmed is True
    assert pc_stub.fake_index.query_calls == 3

    # Case 2: Never becomes visible before timeout -> raises honest 504 ProviderError.
    never_visible_index = FakePineconeIndex(empty_queries_before_visible=999)
    fake_chunk = SimpleNamespace(point_id="pt-1")
    with pytest.raises(ProviderError) as exc_info:
        wait_for_visibility(
            index=never_visible_index,
            chunks=[fake_chunk],
            vectors=[[0.01] * 1024],
            session_id=SESSION_A,
            doc_id="doc-1",
            timeout_s=0.0,
            poll_s=0.0,
        )
    assert exc_info.value.status_code == 504
    assert exc_info.value.provider == "pinecone"


def test_ingest_maps_cohere_and_pinecone_rate_limits_to_429():
    pc_stub = FakePineconeClient(initially_exists=True)
    cohere_rate_err = CohereApiError(status_code=429, body={"message": "Too many requests"})

    with pytest.raises(ProviderError) as exc_info:
        ingest_document(
            text="Some policy text.",
            source="pasted",
            title="Test",
            session_id=SESSION_A,
            cohere_client=FakeCohereClient(fail_with=cohere_rate_err),
            pinecone_client=pc_stub,
        )
    assert exc_info.value.status_code == 429
    assert exc_info.value.provider == "cohere"

    pc_rate_err = PineconeApiException(message="Rate limit", status_code=429)
    pc_failing = FakePineconeClient(initially_exists=True, fail_upsert_with=pc_rate_err)
    with pytest.raises(ProviderError) as pc_exc:
        ingest_document(
            text="Some policy text.",
            source="pasted",
            title="Test",
            session_id=SESSION_A,
            cohere_client=FakeCohereClient(),
            pinecone_client=pc_failing,
        )
    assert pc_exc.value.status_code == 429
    assert pc_exc.value.provider == "pinecone"


def test_get_pinecone_index_reuses_warm_handle(monkeypatch):
    invalidate_pinecone_index_cache()
    pc_stub = FakePineconeClient(initially_exists=True)
    monkeypatch.setenv("PINECONE_API_KEY", "test-key-warm-cache")
    monkeypatch.setattr("backend.ingest.get_pinecone_client", lambda: pc_stub)

    idx1 = get_pinecone_index(create_if_missing=False)
    idx2 = get_pinecone_index(create_if_missing=False)

    assert idx1 is idx2
    assert pc_stub.indexes.describe_calls == 1
    assert len(pc_stub.index_calls) == 1

    invalidate_pinecone_index_cache()
    idx3 = get_pinecone_index(create_if_missing=False)
    assert idx3 is pc_stub.fake_index
    assert pc_stub.indexes.describe_calls == 2
    invalidate_pinecone_index_cache()
