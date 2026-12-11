import re
from dataclasses import dataclass


@dataclass(slots=True)
class TextChunk:
    """Single semantic chunk extracted from a document."""

    chunk_index: int
    content: str
    page_number: int | None = None


def clean_text(raw_text: str) -> str:
    """Normalize whitespace and strip noisy control characters while keeping meaning."""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", raw_text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def chunk_text(
    pages: list[tuple[int | None, str]],
    chunk_size_tokens: int = 500,
    overlap_ratio: float = 0.15,
) -> list[TextChunk]:
    """Split document pages into overlapping word/token chunks (400-600 tokens, 15% overlap)."""
    step_tokens = max(1, int(chunk_size_tokens * (1.0 - overlap_ratio)))
    chunks: list[TextChunk] = []
    chunk_idx = 0

    for page_num, raw_text in pages:
        cleaned = clean_text(raw_text)
        if not cleaned:
            continue

        words = cleaned.split()
        if len(words) <= chunk_size_tokens:
            chunks.append(
                TextChunk(
                    chunk_index=chunk_idx,
                    content=cleaned,
                    page_number=page_num,
                )
            )
            chunk_idx += 1
            continue

        start = 0
        while start < len(words):
            end = min(len(words), start + chunk_size_tokens)
            segment = " ".join(words[start:end])
            chunks.append(
                TextChunk(
                    chunk_index=chunk_idx,
                    content=segment,
                    page_number=page_num,
                )
            )
            chunk_idx += 1
            if end >= len(words):
                break
            start += step_tokens

    return chunks
