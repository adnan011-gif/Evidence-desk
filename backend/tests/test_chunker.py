"""Unit tests for the heading-aware token chunker and deterministic IDs."""

import uuid

from backend.chunker import (
    chunk_document,
    compute_doc_id,
    compute_point_id,
    count_tokens,
    normalize_text,
)


SESSION_ID = "11111111-1111-4111-8111-111111111111"


def test_empty_and_whitespace_input_returns_no_chunks():
    doc_id, token_count, chunks = chunk_document(
        text="   \n\n\t  ",
        source="pasted",
        title="Empty",
        session_id=SESSION_ID,
    )
    assert doc_id == ""
    assert token_count == 0
    assert chunks == []


def test_sections_preserve_nearest_heading_and_default_body():
    doc = (
        "Introductory paragraph before any heading.\n\n"
        "# Eligibility\n"
        "Applicants must submit verified identity records.\n\n"
        "## Retention Policy\n"
        "Records are retained for seven years."
    )
    doc_id, token_count, chunks = chunk_document(
        text=doc,
        source="policy.md",
        title="Compliance Policy",
        session_id=SESSION_ID,
    )
    assert doc_id
    assert token_count > 0
    assert [c.section for c in chunks] == ["Body", "Eligibility", "Retention Policy"]
    assert [c.position for c in chunks] == [0, 1, 2]
    assert all(c.source == "policy.md" for c in chunks)
    assert all(c.title == "Compliance Policy" for c in chunks)
    assert all(c.session_id == SESSION_ID for c in chunks)


def test_consecutive_headings_do_not_emit_empty_heading_chunks():
    doc = "# Master Title\n\n## Section One\nActual paragraph under section one."
    _, _, chunks = chunk_document(
        text=doc,
        source="doc.md",
        title="Master",
        session_id=SESSION_ID,
    )
    assert len(chunks) == 1
    assert chunks[0].section == "Section One"
    assert "# Master Title" in chunks[0].text
    assert "Actual paragraph" in chunks[0].text


def test_positions_and_overlap_across_long_section():
    # Generate > 1,500 tokens of distinct numbered sentences under one section.
    sentences = [
        f"Clause {i}: The compliance officer reviews audit log entry number {i} every quarter."
        for i in range(120)
    ]
    text = "# Audit Rules\n" + " ".join(sentences)

    doc_id, total_tokens, chunks = chunk_document(
        text=text,
        source="audit.txt",
        title="Audit Rules",
        session_id=SESSION_ID,
        max_tokens=800,
        overlap_tokens=100,
    )

    assert doc_id
    assert total_tokens > 1500
    assert len(chunks) >= 2
    assert [c.position for c in chunks] == list(range(len(chunks)))
    assert all(c.token_count <= 800 for c in chunks)
    assert all(c.section == "Audit Rules" for c in chunks)

    # Verify consecutive chunks share overlapping tail/head sentences.
    tail_of_first = chunks[0].text.split()[-12:]
    overlap_words = " ".join(tail_of_first)
    assert overlap_words in chunks[1].text


def test_hard_splits_single_oversized_sentence():
    # One continuous sentence with no punctuation breaks (> 800 tokens).
    long_sentence = " ".join(f"token{i}" for i in range(950))
    _, total_tokens, chunks = chunk_document(
        text=long_sentence,
        source="pasted",
        title="Long Sentence",
        session_id=SESSION_ID,
        max_tokens=800,
        overlap_tokens=100,
    )
    assert total_tokens > 800
    assert len(chunks) >= 2
    assert all(1 <= c.token_count <= 800 for c in chunks)
    assert [c.position for c in chunks] == list(range(len(chunks)))
    assert count_tokens(chunks[0].text) == chunks[0].token_count


def test_deterministic_doc_id_and_point_id():
    raw = "Line one\r\nLine two   \r\n"
    norm = normalize_text(raw)
    assert norm == "Line one\nLine two"
    d1 = compute_doc_id("Title", norm)
    d2 = compute_doc_id("Title", "Line one\nLine two")
    assert d1 == d2

    p0 = compute_point_id(SESSION_ID, d1, 0)
    p0_again = compute_point_id(SESSION_ID, d1, 0)
    p1 = compute_point_id(SESSION_ID, d1, 1)
    other_session_p0 = compute_point_id(
        "22222222-2222-4222-8222-222222222222", d1, 0
    )

    assert p0 == p0_again
    assert p0 != p1
    assert p0 != other_session_p0
    uuid.UUID(p0)  # Validates UUID format
