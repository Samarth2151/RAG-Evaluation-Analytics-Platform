from dataclasses import dataclass

from app.core.config import settings
from app.services.documents.extraction.base import ExtractedPage

_BOUNDARIES = ("\n\n", "\n", ". ", "? ", "! ", " ")


@dataclass(frozen=True)
class TextChunk:
    content: str
    page_number: int | None
    chunk_index: int


def chunk_pages(
    pages: list[ExtractedPage],
    *,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[TextChunk]:
    size = settings.chunk_size if chunk_size is None else chunk_size
    overlap = settings.chunk_overlap if chunk_overlap is None else chunk_overlap
    if size < 1 or overlap < 0 or overlap >= size:
        raise ValueError("chunk_size must be positive and chunk_overlap smaller than it")

    chunks: list[TextChunk] = []
    for page in pages:
        text = page.text.strip()
        start = 0
        while start < len(text):
            hard_end = min(start + size, len(text))
            end = hard_end
            if hard_end < len(text):
                minimum_boundary = start + max(1, size // 2)
                for boundary in _BOUNDARIES:
                    position = text.rfind(boundary, minimum_boundary, hard_end)
                    if position >= minimum_boundary:
                        end = position + len(boundary)
                        break

            content = text[start:end].strip()
            if content:
                chunks.append(
                    TextChunk(
                        content=content,
                        page_number=page.page_number,
                        chunk_index=len(chunks),
                    )
                )
            if end >= len(text):
                break

            next_start = end
            if overlap:
                next_start = max(start + 1, end - overlap)
                while next_start > start and not text[next_start - 1].isspace():
                    next_start -= 1
                while next_start < end and text[next_start].isspace():
                    next_start += 1
                if next_start <= start:
                    next_start = end
            start = next_start

    return chunks
