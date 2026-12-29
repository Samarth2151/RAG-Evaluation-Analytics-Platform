from io import BytesIO
from uuid import UUID

import pytest
import pymupdf
from docx import Document as WordDocument

from app.core.config import settings


def _make_pdf(text: str = "A real PDF source for extraction.") -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    if text:
        page.insert_text((72, 72), text)
    content = document.tobytes()
    document.close()
    return content


def _make_docx(text: str = "A real DOCX source for extraction.") -> bytes:
    document = WordDocument()
    if text:
        document.add_paragraph(text)
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def _upload(client, filename: str, content: bytes):
    return client.post(
        "/api/v1/documents/upload",
        files={"file": (filename, content, "application/octet-stream")},
    )


@pytest.mark.parametrize(
    ("filename", "content", "expected_text"),
    [
        ("report.pdf", _make_pdf(), "real PDF source"),
        ("report.docx", _make_docx(), "real DOCX source"),
        ("report.txt", "Café text source.".encode("utf-8"), "Café text source"),
        ("report.md", b"# Notes\n\nMarkdown source text.", "Markdown source text"),
    ],
    ids=["pdf", "docx", "txt", "markdown"],
)
def test_upload_process_and_retrieve_chunks_for_supported_formats(
    document_client,
    filename: str,
    content: bytes,
    expected_text: str,
) -> None:
    uploaded = _upload(document_client, filename, content)

    assert uploaded.status_code == 201
    document = uploaded.json()
    assert UUID(document["id"])
    assert document["status"] == "uploaded"
    assert document["file_type"] == filename.rsplit(".", 1)[1]
    assert "file_path" not in document
    assert "content_sha256" not in document

    processed = document_client.post(
        f"/api/v1/documents/{document['id']}/process"
    )
    assert processed.status_code == 200
    assert processed.json()["status"] == "processed"
    assert processed.json()["total_chunks"] >= 1

    chunks_response = document_client.get(
        f"/api/v1/documents/{document['id']}/chunks"
    )
    assert chunks_response.status_code == 200
    chunks = chunks_response.json()
    assert chunks["total"] == processed.json()["total_chunks"]
    assert expected_text in " ".join(chunk["content"] for chunk in chunks["items"])
    assert all(chunk["metadata"]["file_type"] == document["file_type"] for chunk in chunks["items"])
    assert len({chunk["id"] for chunk in chunks["items"]}) == chunks["total"]
    if document["file_type"] == "pdf":
        assert processed.json()["total_pages"] == 1
        assert chunks["items"][0]["page_number"] == 1
    else:
        assert processed.json()["total_pages"] is None


def test_upload_listing_and_get_are_persisted_and_paginated(document_client) -> None:
    first = _upload(document_client, "first.txt", b"First file.")
    second = _upload(document_client, "second.md", b"Second file.")
    assert first.status_code == second.status_code == 201

    listed = document_client.get("/api/v1/documents?offset=0&limit=1")
    assert listed.status_code == 200
    assert listed.json()["total"] == 2
    assert len(listed.json()["items"]) == 1

    document_id = first.json()["id"]
    retrieved = document_client.get(f"/api/v1/documents/{document_id}")
    assert retrieved.status_code == 200
    assert retrieved.json()["original_filename"] == "first.txt"


def test_upload_rejects_path_traversal_filename_and_duplicate_content(
    document_client,
) -> None:
    response = _upload(document_client, r"..\..\private\safe.txt", b"Unique content.")

    assert response.status_code == 201
    assert response.json()["original_filename"] == "safe.txt"
    assert "\\" not in response.json()["filename"]

    duplicate = _upload(document_client, "another-name.txt", b"Unique content.")
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "duplicate_document"


def test_upload_rejects_unsupported_types_mismatched_signatures_and_invalid_utf8(
    document_client,
) -> None:
    unsupported = _upload(document_client, "script.exe", b"not executable")
    invalid_pdf = _upload(document_client, "not-really.pdf", b"not a PDF")
    invalid_text = _upload(document_client, "invalid.txt", b"\xff")

    assert unsupported.status_code == 415
    assert invalid_pdf.status_code == invalid_text.status_code == 422
    assert unsupported.json()["error"]["code"] == "unsupported_file_type"


def test_upload_enforces_configured_size_limit_and_removes_partial_file(
    document_client,
    monkeypatch,
    tmp_path,
) -> None:
    monkeypatch.setattr(settings, "max_upload_size_mb", 1)
    response = _upload(
        document_client,
        "large.txt",
        b"a" * (1024 * 1024 + 1),
    )

    assert response.status_code == 413
    assert not list((tmp_path / "storage" / "documents" / ".tmp").glob("*.part"))


def test_upload_request_body_limit_rejects_before_multipart_parsing(
    document_client,
    monkeypatch,
    tmp_path,
) -> None:
    monkeypatch.setattr(settings, "max_upload_size_mb", 1)
    response = _upload(
        document_client,
        "oversized.txt",
        b"a" * (2 * 1024 * 1024),
    )

    assert response.status_code == 413
    assert response.headers["x-request-id"]
    assert not (tmp_path / "storage" / "documents" / ".tmp").exists()


def test_empty_and_corrupt_documents_transition_to_failed(document_client) -> None:
    empty = _upload(document_client, "empty.txt", b" \n ")
    corrupt = _upload(document_client, "corrupt.pdf", b"%PDF-not-a-real-file")
    assert empty.status_code == corrupt.status_code == 201

    for uploaded in (empty, corrupt):
        document_id = uploaded.json()["id"]
        processed = document_client.post(
            f"/api/v1/documents/{document_id}/process"
        )
        assert processed.status_code == 200
        assert processed.json()["status"] == "failed"
        assert processed.json()["error_message"]
        assert processed.json()["total_chunks"] == 0
        persisted = document_client.get(f"/api/v1/documents/{document_id}")
        assert persisted.json()["status"] == "failed"


def test_processing_is_idempotent_and_delete_removes_file_and_chunks(
    document_client,
    tmp_path,
) -> None:
    uploaded = _upload(document_client, "delete-me.txt", b"Delete this processed document.")
    document_id = uploaded.json()["id"]
    first_process = document_client.post(
        f"/api/v1/documents/{document_id}/process"
    )
    second_process = document_client.post(
        f"/api/v1/documents/{document_id}/process"
    )
    assert first_process.json()["status"] == "processed"
    assert second_process.json()["total_chunks"] == first_process.json()["total_chunks"]
    assert len(
        document_client.get(f"/api/v1/documents/{document_id}/chunks").json()["items"]
    ) == first_process.json()["total_chunks"]

    deleted = document_client.delete(f"/api/v1/documents/{document_id}")
    assert deleted.status_code == 204
    assert not list((tmp_path / "storage" / "documents").glob("*.txt"))
    assert document_client.get(f"/api/v1/documents/{document_id}").status_code == 404
    assert document_client.get(f"/api/v1/documents/{document_id}/chunks").status_code == 404


def test_processing_conflict_and_invalid_document_id(document_client) -> None:
    uploaded = _upload(document_client, "in-progress.txt", b"Processing.")
    document_id = uploaded.json()["id"]

    from app.database.session import SessionLocal
    from app.models.document import Document

    with SessionLocal() as session:
        document = session.get(Document, document_id)
        assert document is not None
        document.status = "processing"
        session.commit()

    processing = document_client.post(
        f"/api/v1/documents/{document_id}/process"
    )
    invalid_id = document_client.get("/api/v1/documents/not-a-uuid")

    assert processing.status_code == 409
    assert invalid_id.status_code == 422
