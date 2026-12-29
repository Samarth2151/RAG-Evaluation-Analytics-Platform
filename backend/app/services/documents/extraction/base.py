from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.services.documents.errors import InvalidDocumentError


@dataclass(frozen=True)
class ExtractedPage:
    text: str
    page_number: int | None = None


class DocumentExtractor(Protocol):
    def extract(self, path: Path) -> list[ExtractedPage]: ...


def ensure_extractable_text(pages: list[ExtractedPage]) -> None:
    if not any(page.text.strip() for page in pages):
        raise InvalidDocumentError("The document contains no extractable text.")
