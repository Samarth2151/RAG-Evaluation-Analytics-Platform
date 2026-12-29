from io import BytesIO

import pytest
import pymupdf
from docx import Document as WordDocument

from app.core.config import settings
from app.services.documents.chunking import chunk_pages
from app.services.documents.errors import InvalidDocumentError
from app.services.documents.extraction.base import ExtractedPage
from app.services.documents.extraction.docx import DOCXExtractor
from app.services.documents.extraction.markdown import MarkdownExtractor
from app.services.documents.extraction.pdf import PDFExtractor
from app.services.documents.extraction.txt import TXTExtractor


def _make_pdf(text: str) -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    if text:
        page.insert_text((72, 72), text)
    content = document.tobytes()
    document.close()
    return content


def _make_docx(text: str) -> bytes:
    document = WordDocument()
    if text:
        document.add_paragraph(text)
    output = BytesIO()
    document.save(output)
    return output.getvalue()


@pytest.mark.parametrize(
    ("extractor", "content", "expected"),
    [
        (PDFExtractor(), _make_pdf("PDF extraction works"), "PDF extraction works"),
        (DOCXExtractor(), _make_docx("DOCX extraction works"), "DOCX extraction works"),
    ],
    ids=["pdf", "docx"],
)
def test_binary_extractors_return_text_and_page_information(
    tmp_path,
    extractor,
    content: bytes,
    expected: str,
) -> None:
    path = tmp_path / "source"
    path.write_bytes(content)

    pages = extractor.extract(path)

    assert expected in pages[0].text
    assert pages[0].page_number == (1 if isinstance(extractor, PDFExtractor) else None)


@pytest.mark.parametrize(
    ("extractor", "suffix", "content"),
    [
        (TXTExtractor(), ".txt", b"\xef\xbb\xbfCaf\xc3\xa9 text"),
        (MarkdownExtractor(), ".md", b"# Notes\n\nMarkdown content"),
    ],
    ids=["txt", "markdown"],
)
def test_text_extractors_support_unicode_and_markdown(
    tmp_path,
    extractor,
    suffix: str,
    content: bytes,
) -> None:
    path = tmp_path / f"source{suffix}"
    path.write_bytes(content)

    pages = extractor.extract(path)

    if suffix == ".txt":
        assert "Café" in pages[0].text
    else:
        assert "Markdown content" in pages[0].text
    assert pages[0].page_number is None


@pytest.mark.parametrize(
    ("extractor", "content"),
    [
        (PDFExtractor(), b"%PDF-corrupt"),
        (DOCXExtractor(), b"not a zip archive"),
    ],
    ids=["pdf", "docx"],
)
def test_corrupted_binary_documents_raise_safe_processing_error(
    tmp_path,
    extractor,
    content: bytes,
) -> None:
    path = tmp_path / "corrupt"
    path.write_bytes(content)

    with pytest.raises(InvalidDocumentError):
        extractor.extract(path)


@pytest.mark.parametrize("extractor", [TXTExtractor(), MarkdownExtractor()])
@pytest.mark.parametrize("content", ["", " \n\t "])
def test_empty_text_documents_are_rejected(
    tmp_path,
    extractor,
    content: str,
) -> None:
    path = tmp_path / "empty"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(InvalidDocumentError, match="no extractable text"):
        extractor.extract(path)


def test_invalid_utf8_text_is_rejected(tmp_path) -> None:
    path = tmp_path / "invalid.txt"
    path.write_bytes(b"\xff\xfe\xfa")

    with pytest.raises(InvalidDocumentError, match="valid UTF-8"):
        TXTExtractor().extract(path)


def test_pdf_page_limit_is_enforced(tmp_path, monkeypatch) -> None:
    document = pymupdf.open()
    document.new_page()
    document.new_page()
    path = tmp_path / "many-pages.pdf"
    document.save(path)
    document.close()
    monkeypatch.setattr(settings, "max_pdf_pages", 1)

    with pytest.raises(InvalidDocumentError, match="page limit"):
        PDFExtractor().extract(path)


def test_chunking_preserves_boundaries_overlap_and_page_numbers() -> None:
    text = (
        "First meaningful paragraph ends here. "
        "Second meaningful paragraph continues with useful content. "
        "Third paragraph finishes the source document."
    )

    chunks = chunk_pages(
        [ExtractedPage(text=text, page_number=3)],
        chunk_size=48,
        chunk_overlap=10,
    )

    assert len(chunks) > 1
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
    assert all(chunk.content.strip() and len(chunk.content) <= 48 for chunk in chunks)
    assert all(chunk.page_number == 3 for chunk in chunks)
    assert all(
        left.content.split()[-1] in right.content.split()
        for left, right in zip(chunks, chunks[1:])
    )
    assert "Third paragraph" in " ".join(chunk.content for chunk in chunks)


def test_chunking_skips_blank_pages_and_validates_overlap() -> None:
    chunks = chunk_pages(
        [
            ExtractedPage(text=" \n "),
            ExtractedPage(text="One real page.", page_number=2),
        ],
        chunk_size=100,
        chunk_overlap=0,
    )

    assert len(chunks) == 1
    assert chunks[0].page_number == 2
    with pytest.raises(ValueError):
        chunk_pages([], chunk_size=10, chunk_overlap=10)


def test_zero_overlap_does_not_repeat_source_words() -> None:
    source = "alpha beta gamma delta epsilon zeta eta theta iota kappa"
    chunks = chunk_pages(
        [ExtractedPage(text=source)],
        chunk_size=18,
        chunk_overlap=0,
    )

    assert " ".join(chunk.content for chunk in chunks).split() == source.split()
