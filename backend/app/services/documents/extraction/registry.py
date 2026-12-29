from app.services.documents.extraction.base import DocumentExtractor
from app.services.documents.extraction.docx import DOCXExtractor
from app.services.documents.extraction.markdown import MarkdownExtractor
from app.services.documents.extraction.pdf import PDFExtractor
from app.services.documents.extraction.txt import TXTExtractor

_EXTRACTORS: dict[str, DocumentExtractor] = {
    "pdf": PDFExtractor(),
    "docx": DOCXExtractor(),
    "txt": TXTExtractor(),
    "md": MarkdownExtractor(),
}


def get_extractor(file_type: str) -> DocumentExtractor:
    try:
        return _EXTRACTORS[file_type]
    except KeyError as exc:
        raise ValueError(f"No extractor registered for {file_type!r}.") from exc
