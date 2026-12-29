from pathlib import Path

from app.core.config import settings
from app.services.documents.errors import InvalidDocumentError
from app.services.documents.extraction.base import (
    ExtractedPage,
    ensure_extractable_text,
)


class TextExtractor:
    def extract(self, path: Path) -> list[ExtractedPage]:
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            raise InvalidDocumentError(
                "The text file is not valid UTF-8 or cannot be read."
            ) from exc
        if len(text) > settings.max_extracted_text_chars:
            raise InvalidDocumentError(
                "The extracted document exceeds the configured text limit."
            )
        pages = [ExtractedPage(text=text)]
        ensure_extractable_text(pages)
        return pages


class UTF8TextExtractor(TextExtractor):
    pass
