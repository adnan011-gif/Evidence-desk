"""Unit tests for plain-Python MMR, citation validation, MIN_SCORE gate, MAX_TOKENS error, and /api/query."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from google.genai import types

from backend.config import CONFIG
from backend.ingest import ProviderError
import backend.main as main_module
from backend.query import (
    CandidateChunk,
    NO_ANSWER_MESSAGE,
    mmr_select,
    query_documents,
    validate_and_renumber_citations,
)


SESSION_ID = "11111111-1111-4111-8111-111111111111"
client = TestClient(main_module.app)


def _make_candidate(idx: int, vector: list[float], score: float = 0.9) -> CandidateChunk:
    return CandidateChunk(
        id=f"pt-{idx}",
        vector=vector,
        vector_score=score,
        doc_id="doc-1",
        source="policy.md",
        title="Policy",
        section=f"Section {idx}",
        position=idx,
        text=f"Evidence snippet {idx}.",
    )


def test_mmr_select_diversifies_duplicates_and_caps_at_top_k():
    query = [1.0, 1.0, 0.0]
    # c0 and c1 cover the same facet (axis 0); c2 covers an orthogonal facet (axis 1) with slightly lower query sim.
    c0 = _make_candidate(0, [1.0, 0.0, 0.0], score=0.71)
    c1 = _make_candidate(1, [1.0, 0.0, 0.0], score=0.71)
    c2 = _make_candidate(2, [0.0, 0.9, 0.436], score=0.64)

    selected = mmr_select(query_vector=query, candidates=[c0, c1, c2], top_k=2, diversity=0.3)
    assert [c.id for c in selected] == ["pt-0", "pt-2"]
    assert [c.mmr_rank for c in selected] == [1, 2]

    # Verify selecting 20 from 40 candidates.
    pool = [_make_candidate(i, [1.0, i * 0.02, 0.0], score=0.9 - i * 0.001) for i in range(40)]
    selected_20 = mmr_select(query_vector=query, candidates=pool, top_k=20, diversity=0.3)
    assert len(selected_20) == 20
    assert [c.mmr_rank for c in selected_20] == list(range(1, 21))
    assert mmr_select(query_vector=query, candidates=[], top_k=20, diversity=0.3) == []


def test_citation_validation_drops_invalid_and_renumbers_in_order():
    sources = [
        _make_candidate(0, [1.0, 0.0], score=0.9),
        _make_candidate(1, [0.9, 0.1], score=0.8),
        _make_candidate(2, [0.8, 0.2], score=0.7),
    ]
    sources = [
        CandidateChunk(**{**s.__dict__, "rerank_rank": i + 1, "rerank_score": 0.9 - i * 0.1})
        for i, s in enumerate(sources)
    ]

    raw = "Audit logs last 7 years [3]. MFA is mandatory [1, 9] for staff [0] [5]."
    cleaned, cited = validate_and_renumber_citations(raw, sources)
    assert cleaned == "Audit logs last 7 years [1]. MFA is mandatory [2] for staff."
    assert [c["citation_number"] for c in cited] == [1, 2]
    assert [c["id"] for c in cited] == ["pt-2", "pt-0"]
    assert [c["rerank_score"] for c in cited] == [0.7, 0.9]


def test_citation_validation_turns_uncited_or_only_invalid_into_no_answer():
    sources = [_make_candidate(0, [1.0, 0.0], score=0.9)]
    cleaned_none, cited_none = validate_and_renumber_citations("Unsupported claim without markers.", sources)
    assert cleaned_none == ""
    assert cited_none == []

    cleaned_bad, cited_bad = validate_and_renumber_citations("Hallucinated [4] claim [0].", sources)
    assert cleaned_bad == ""
    assert cited_bad == []


class _StubCohere:
    def __init__(self, rerank_scores):
        self.rerank_scores = rerank_scores
        self.rerank_called = False
        self.embed_input_type = None

    def embed(self, *, model, texts, input_type, output_dimension, embedding_types):
        self.embed_input_type = input_type
        return SimpleNamespace(
            embeddings=SimpleNamespace(float=[[1.0] + [0.0] * (output_dimension - 1)]),
            meta=SimpleNamespace(billed_units=SimpleNamespace(input_tokens=6)),
        )

    def rerank(self, *, model, query, documents, top_n):
        self.rerank_called = True
        results = [
            SimpleNamespace(index=i, relevance_score=score)
            for i, score in enumerate(self.rerank_scores[:top_n])
        ]
        return SimpleNamespace(
            results=results,
            meta=SimpleNamespace(billed_units=SimpleNamespace(input_tokens=42)),
        )


class _StubPinecone:
    def __init__(self, matches):
        self._matches = matches

    @property
    def indexes(self):
        return SimpleNamespace(
            exists=lambda name: True,
            describe=lambda name: SimpleNamespace(
                host="https://stub.pinecone.io",
                status=SimpleNamespace(ready=True),
            ),
        )

    def index(self, *, name="", host=""):
        matches = self._matches
        return SimpleNamespace(query=lambda **kwargs: SimpleNamespace(matches=matches))


class _StubGemini:
    def __init__(self, text="Fact one [2].", finish_reason=types.FinishReason.STOP, fail_with=None):
        self.called = False
        self._text = text
        self._finish_reason = finish_reason
        self._fail_with = fail_with

    @property
    def models(self):
        parent = self

        def generate_content(*, model, contents, config):
            parent.called = True
            if parent._fail_with is not None:
                raise parent._fail_with
            part = SimpleNamespace(text=parent._text, thought=False)
            cand = SimpleNamespace(
                finish_reason=parent._finish_reason,
                content=SimpleNamespace(parts=[part]),
            )
            usage = SimpleNamespace(
                prompt_token_count=100,
                thoughts_token_count=20,
                candidates_token_count=12,
                total_token_count=132,
            )
            return SimpleNamespace(candidates=[cand], usage_metadata=usage, text=parent._text)

        return SimpleNamespace(generate_content=generate_content)


def _pinecone_match(idx: int):
    vec = [0.0] * CONFIG.embedding_dimensions
    vec[0] = 1.0
    vec[idx + 1] = 0.1
    return SimpleNamespace(
        id=f"pt-{idx}",
        score=0.9 - idx * 0.01,
        values=vec,
        metadata={
            "doc_id": "doc-1",
            "source": "policy.md",
            "title": "Policy",
            "section": f"Sec {idx}",
            "position": idx,
            "text": f"Policy rule {idx} applies here.",
            "session_id": SESSION_ID,
        },
    )


def test_query_returns_no_answer_without_llm_when_empty_or_below_min_score():
    co_empty = _StubCohere(rerank_scores=[])
    gem_empty = _StubGemini()
    res_empty = query_documents(
        question="What is the retention window?",
        session_id=SESSION_ID,
        cohere_client=co_empty,
        pinecone_client=_StubPinecone(matches=[]),
        gemini_client=gem_empty,
    )
    assert res_empty["answered"] is False
    assert res_empty["reason"] == "no_candidates"
    assert res_empty["answer"] == NO_ANSWER_MESSAGE
    assert co_empty.embed_input_type == "search_query"
    assert not co_empty.rerank_called
    assert not gem_empty.called

    co_low = _StubCohere(rerank_scores=[0.11, 0.05])
    gem_low = _StubGemini()
    res_low = query_documents(
        question="Unrelated question?",
        session_id=SESSION_ID,
        cohere_client=co_low,
        pinecone_client=_StubPinecone(matches=[_pinecone_match(0), _pinecone_match(1)]),
        gemini_client=gem_low,
    )
    assert res_low["answered"] is False
    assert res_low["reason"] == "below_min_score"
    assert not gem_low.called
    assert len(res_low["candidate_order"]["after_rerank"]) == 2


def test_query_treats_max_tokens_and_429_as_errors():
    co = _StubCohere(rerank_scores=[0.9, 0.8])
    pc = _StubPinecone(matches=[_pinecone_match(0), _pinecone_match(1)])

    with pytest.raises(ProviderError) as exc_max:
        query_documents(
            question="Summarize rules.",
            session_id=SESSION_ID,
            cohere_client=co,
            pinecone_client=pc,
            gemini_client=_StubGemini(text="Cut off...", finish_reason=types.FinishReason.MAX_TOKENS),
        )
    assert exc_max.value.status_code == 502
    assert "MAX_TOKENS" in exc_max.value.message

    rate_err = genai_errors.APIError(code=429, response_json={"error": {"message": "Quota"}})
    with pytest.raises(ProviderError) as exc_rate:
        query_documents(
            question="Summarize rules.",
            session_id=SESSION_ID,
            cohere_client=co,
            pinecone_client=pc,
            gemini_client=_StubGemini(fail_with=rate_err),
        )
    assert exc_rate.value.status_code == 429
    assert exc_rate.value.provider == "gemini"


def test_query_full_pipeline_renumbers_citations_and_computes_cost():
    co = _StubCohere(rerank_scores=[0.95, 0.82])
    pc = _StubPinecone(matches=[_pinecone_match(0), _pinecone_match(1)])
    gem = _StubGemini(text="Rule 1 applies [2] and Rule 0 is ignored [9].")

    res = query_documents(
        question="Which rule applies?",
        session_id=SESSION_ID,
        cohere_client=co,
        pinecone_client=pc,
        gemini_client=gem,
    )
    assert res["answered"] is True
    assert res["reason"] == "grounded"
    assert res["answer"] == "Rule 1 applies [1] and Rule 0 is ignored."
    assert len(res["cited_sources"]) == 1
    assert res["cited_sources"][0]["citation_number"] == 1
    assert res["cited_sources"][0]["id"] == "pt-1"
    assert res["cited_sources"][0]["rerank_score"] == 0.82
    assert res["token_usage"]["llm_thoughts_tokens"] == 20
    assert res["estimated_cost"]["total_usd"] > 0


def test_query_endpoint_validation():
    bad_sess = client.post("/api/query", json={"question": "Hello?", "session_id": "bad"})
    assert bad_sess.status_code == 400

    empty_q = client.post("/api/query", json={"question": "   ", "session_id": SESSION_ID})
    assert empty_q.status_code == 400
