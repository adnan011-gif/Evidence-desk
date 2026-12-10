"""API validation and error-handling tests for POST /api/ingest."""

from fastapi.testclient import TestClient

from backend.config import CONFIG
from backend.ingest import IngestResult, ProviderError
import backend.main as main_module


client = TestClient(main_module.app)
VALID_SESSION = "11111111-1111-4111-8111-111111111111"


def test_ingest_rejects_invalid_session_id():
    res = client.post(
        "/api/ingest",
        json={"text": "Some content.", "source": "pasted", "title": "Doc", "session_id": "not-a-uuid"},
    )
    assert res.status_code == 400
    assert "session_id" in res.json()["detail"]


def test_ingest_rejects_empty_text():
    res = client.post(
        "/api/ingest",
        json={"text": "   \n  ", "source": "pasted", "title": "Doc", "session_id": VALID_SESSION},
    )
    assert res.status_code == 400
    assert "empty" in res.json()["detail"].lower()


def test_ingest_rejects_oversized_text():
    oversized = "a" * (CONFIG.max_input_chars + 1)
    res = client.post(
        "/api/ingest",
        json={"text": oversized, "source": "pasted", "title": "Big", "session_id": VALID_SESSION},
    )
    assert res.status_code == 413
    assert "200,000" in res.json()["detail"]


def test_ingest_returns_counts_visibility_and_timings(monkeypatch):
    def fake_ingest_document(text, source, title, session_id):
        return IngestResult(
            doc_id="a" * 64,
            title=title or "Untitled Document",
            source=source,
            chunk_count=3,
            token_count=1250,
            visibility_confirmed=True,
            timings={
                "chunk_ms": 1.2,
                "embed_ms": 120.5,
                "pinecone_ms": 45.1,
                "visibility_ms": 18.0,
                "total_ms": 184.8,
            },
        )

    monkeypatch.setattr(main_module, "ingest_document", fake_ingest_document)
    res = client.post(
        "/api/ingest",
        json={"text": "Valid compliance text.", "source": "policy.md", "title": "Policy", "session_id": VALID_SESSION},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["doc_id"] == "a" * 64
    assert body["chunk_count"] == 3
    assert body["token_count"] == 1250
    assert body["visibility_confirmed"] is True
    assert set(body["timings"].keys()) == {
        "chunk_ms",
        "embed_ms",
        "pinecone_ms",
        "visibility_ms",
        "total_ms",
    }


def test_ingest_surfaces_provider_rate_limit(monkeypatch):
    def fake_rate_limited(text, source, title, session_id):
        raise ProviderError(
            status_code=429,
            provider="cohere",
            message="Cohere embedding rate limit reached. Please wait and retry.",
        )

    monkeypatch.setattr(main_module, "ingest_document", fake_rate_limited)
    res = client.post(
        "/api/ingest",
        json={"text": "Valid compliance text.", "source": "pasted", "title": "Policy", "session_id": VALID_SESSION},
    )
    assert res.status_code == 429
    body = res.json()
    assert body["provider"] == "cohere"
    assert "rate limit" in body["detail"].lower()
