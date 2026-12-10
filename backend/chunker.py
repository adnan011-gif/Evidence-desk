"""Document normalization, heading-aware chunking, and deterministic ID helpers."""

from dataclasses import dataclass
import hashlib
import os
import re
import uuid

# Ensure tiktoken uses a writable directory on serverless read-only filesystems (e.g., Vercel).
_CACHE_DIR = os.environ.setdefault("TIKTOKEN_CACHE_DIR", "/tmp/tiktoken_cache")
os.makedirs(_CACHE_DIR, exist_ok=True)

import tiktoken  # noqa: E402

try:
    from .config import CONFIG
except ImportError:
    from config import CONFIG


_ATX_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
_SETEXT_UNDERLINE_RE = re.compile(r"^\s*(=+|-+)\s*$")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Chunk:
    """Single text chunk ready for embedding and vector upsert."""

    source: str
    title: str
    section: str
    position: int
    text: str
    token_count: int
    doc_id: str
    session_id: str
    point_id: str


def get_encoder():
    """Return the configured tiktoken encoding."""
    return tiktoken.get_encoding(CONFIG.tiktoken_encoding)


def count_tokens(text: str, encoder=None) -> int:
    """Count approximate tokens using tiktoken cl100k_base."""
    if not text:
        return 0
    enc = encoder or get_encoder()
    return len(enc.encode(text))


def normalize_text(text: str) -> str:
    """Normalize line endings and trailing line whitespace deterministically."""
    unified = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in unified.split("\n")]
    return "\n".join(lines).strip()


def compute_doc_id(title: str, normalized_text: str) -> str:
    """Compute SHA-256 hex digest of title + normalized text."""
    payload = f"{title.strip()}\n{normalized_text}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def compute_point_id(session_id: str, doc_id: str, position: int) -> str:
    """Compute deterministic UUIDv5 point ID for idempotent Qdrant upserts."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{session_id}:{doc_id}:{position}"))


def _split_into_sections(text: str) -> list[tuple[str, str]]:
    """Split normalized text into (section_name, section_text) pairs using headings."""
    lines = text.split("\n")
    sections: list[tuple[str, list[str]]] = []
    current_section = "Body"
    current_lines: list[str] = []
    has_body = False

    def flush_or_carry() -> list[str]:
        if has_body:
            sections.append((current_section, current_lines))
            return []
        # Carry heading-only prelude into the next section so we don't emit empty heading chunks.
        return [ln for ln in current_lines if ln.strip()]

    i = 0
    while i < len(lines):
        line = lines[i]
        atx_match = _ATX_HEADING_RE.match(line)
        if atx_match:
            carried = flush_or_carry()
            current_section = atx_match.group(2).strip() or "Body"
            current_lines = carried + [line]
            has_body = False
            i += 1
            continue

        if (
            i + 1 < len(lines)
            and line.strip()
            and not line.lstrip().startswith(("-", "*", ">", "|", "`"))
            and _SETEXT_UNDERLINE_RE.match(lines[i + 1])
        ):
            carried = flush_or_carry()
            current_section = line.strip()
            current_lines = carried + [line, lines[i + 1]]
            has_body = False
            i += 2
            continue

        if line.strip():
            has_body = True
        current_lines.append(line)
        i += 1

    if any(ln.strip() for ln in current_lines):
        sections.append((current_section, current_lines))

    return [(sec, "\n".join(sec_lines).strip()) for sec, sec_lines in sections if sec_lines]


def _hard_split_tokens(text: str, max_tokens: int, overlap_tokens: int, enc) -> list[str]:
    """Hard-split an oversized single sentence so packing can prepend overlap cleanly."""
    tokens = enc.encode(text)
    if len(tokens) <= max_tokens:
        return [text]

    # First slice can fill max_tokens; subsequent slices leave room for overlap + separator.
    subsequent_size = max(1, max_tokens - overlap_tokens - 4)
    pieces: list[str] = []
    first_piece = enc.decode(tokens[:max_tokens]).strip()
    if first_piece:
        pieces.append(first_piece)

    for start in range(max_tokens, len(tokens), subsequent_size):
        piece = enc.decode(tokens[start : start + subsequent_size]).strip()
        if piece:
            pieces.append(piece)
    return pieces


def _split_section_to_units(
    section_text: str,
    max_tokens: int,
    overlap_tokens: int,
    enc,
) -> list[str]:
    """Split a section into atomic units (paragraphs -> sentences -> hard token slices)."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", section_text) if p.strip()]
    units: list[str] = []

    for para in paragraphs:
        if len(enc.encode(para)) <= max_tokens:
            units.append(para)
            continue

        sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(para) if s.strip()]
        for sent in sentences:
            if len(enc.encode(sent)) <= max_tokens:
                units.append(sent)
            else:
                units.extend(_hard_split_tokens(sent, max_tokens, overlap_tokens, enc))

    return units


def _build_overlap_prefix(
    current_units: list[str],
    chunk_text: str,
    next_unit: str,
    max_tokens: int,
    overlap_tokens: int,
    enc,
) -> list[str]:
    """Carry up to overlap_tokens from the end of the emitted chunk into the next chunk."""
    if overlap_tokens <= 0:
        return []

    next_tokens = len(enc.encode(next_unit))
    max_allowed_overlap = min(overlap_tokens, max(0, max_tokens - next_tokens - 2))
    if max_allowed_overlap <= 0:
        return []

    tail_units: list[str] = []
    for unit in reversed(current_units):
        candidate = [unit] + tail_units
        if len(enc.encode("\n\n".join(candidate))) <= max_allowed_overlap:
            tail_units = candidate
        else:
            break

    if tail_units:
        return tail_units

    # Single last unit exceeded max_allowed_overlap; take trailing token slice.
    chunk_token_ids = enc.encode(chunk_text)
    if len(chunk_token_ids) <= max_allowed_overlap:
        return [chunk_text]
    tail_text = enc.decode(chunk_token_ids[-max_allowed_overlap:]).strip()
    return [tail_text] if tail_text else []


def _pack_units(
    units: list[str],
    max_tokens: int,
    overlap_tokens: int,
    enc,
) -> list[str]:
    """Pack atomic text units into chunks up to max_tokens with overlap_tokens."""
    if not units:
        return []

    chunks: list[str] = []
    current_units: list[str] = []

    for unit in units:
        if not current_units:
            current_units.append(unit)
            continue

        candidate_text = "\n\n".join(current_units + [unit])
        if len(enc.encode(candidate_text)) <= max_tokens:
            current_units.append(unit)
            continue

        emitted = "\n\n".join(current_units).strip()
        if emitted:
            chunks.append(emitted)

        overlap_seed = _build_overlap_prefix(
            current_units=current_units,
            chunk_text=emitted,
            next_unit=unit,
            max_tokens=max_tokens,
            overlap_tokens=overlap_tokens,
            enc=enc,
        )
        current_units = overlap_seed + [unit]
        if len(enc.encode("\n\n".join(current_units))) > max_tokens:
            current_units = [unit]

    final_text = "\n\n".join(current_units).strip()
    if final_text:
        chunks.append(final_text)

    return chunks


def chunk_document(
    text: str,
    source: str,
    title: str,
    session_id: str,
    max_tokens: int = CONFIG.chunk_size_tokens,
    overlap_tokens: int = CONFIG.chunk_overlap_tokens,
) -> tuple[str, int, list[Chunk]]:
    """
    Normalize and chunk a document into Chunk records with deterministic IDs.

    Returns (doc_id, total_document_tokens, chunks).
    """
    normalized = normalize_text(text)
    if not normalized:
        return "", 0, []

    clean_title = title.strip() or (source if source != "pasted" else "Untitled Document")
    clean_source = source.strip() or "pasted"
    doc_id = compute_doc_id(clean_title, normalized)

    enc = get_encoder()
    total_tokens = len(enc.encode(normalized))
    sections = _split_into_sections(normalized)

    chunks: list[Chunk] = []
    position = 0
    for section_name, section_text in sections:
        units = _split_section_to_units(section_text, max_tokens, overlap_tokens, enc)
        packed = _pack_units(units, max_tokens, overlap_tokens, enc)
        for chunk_text in packed:
            chunks.append(
                Chunk(
                    source=clean_source,
                    title=clean_title,
                    section=section_name,
                    position=position,
                    text=chunk_text,
                    token_count=len(enc.encode(chunk_text)),
                    doc_id=doc_id,
                    session_id=session_id,
                    point_id=compute_point_id(session_id, doc_id, position),
                )
            )
            position += 1

    return doc_id, total_tokens, chunks
