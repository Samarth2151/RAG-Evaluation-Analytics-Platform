from pathlib import Path

import pymupdf

from app.core.config import settings
from app.services.documents.errors import InvalidDocumentError
from app.services.documents.extraction.base import (
    ExtractedPage,
    ensure_extractable_text,
)


class PDFExtractor:
    def extract(self, path: Path) -> list[ExtractedPage]:
        pages: list[ExtractedPage] = []
        extracted_chars = 0
        try:
            with pymupdf.open(path) as document:
                if document.needs_pass:
                    raise InvalidDocumentError("Password-protected PDFs are not supported.")
                if document.page_count > settings.max_pdf_pages:
                    raise InvalidDocumentError(
                        "The PDF exceeds the configured page limit."
                    )
                for page_index, page in enumerate(document, start=1):
                    text = page.get_text("text")
                    extracted_chars += len(text)
                    if extracted_chars > settings.max_extracted_text_chars:
                        raise InvalidDocumentError(
                            "The extracted document exceeds the configured text limit."
                        )
                    pages.append(ExtractedPage(text=text, page_number=page_index))
        except InvalidDocumentError:
            raise
        except (
            pymupdf.FileDataError,
            pymupdf.EmptyFileError,
            RuntimeError,
            ValueError,
        ) as exc:
            raise InvalidDocumentError(
                "The PDF file is corrupted or cannot be read."
            ) from exc

        ensure_extractable_text(pages)
        return pages
