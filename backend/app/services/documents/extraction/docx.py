from pathlib import Path
from zipfile import BadZipFile

from docx import Document as WordDocument
from docx.opc.exceptions import PackageNotFoundError
from lxml.etree import XMLSyntaxError
from zlib import error as ZlibError

from app.core.config import settings
from app.services.documents.errors import InvalidDocumentError
from app.services.documents.extraction.base import (
    ExtractedPage,
    ensure_extractable_text,
)


class DOCXExtractor:
    def extract(self, path: Path) -> list[ExtractedPage]:
        try:
            document = WordDocument(path)
            text_parts = [
                paragraph.text
                for paragraph in document.paragraphs
                if paragraph.text.strip()
            ]
            for table in document.tables:
                text_parts.extend(
                    cell.text
                    for row in table.rows
                    for cell in row.cells
                    if cell.text.strip()
                )
            text = "\n".join(text_parts)
        except (
            PackageNotFoundError,
            XMLSyntaxError,
            BadZipFile,
            OSError,
            ValueError,
            KeyError,
            RuntimeError,
            ZlibError,
        ) as exc:
            raise InvalidDocumentError(
                "The DOCX file is corrupted or cannot be read."
            ) from exc

        if len(text) > settings.max_extracted_text_chars:
            raise InvalidDocumentError(
                "The extracted document exceeds the configured text limit."
            )
        pages = [ExtractedPage(text=text)]
        ensure_extractable_text(pages)
        return pages
