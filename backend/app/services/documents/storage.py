import hashlib
import logging
import os
import unicodedata
from pathlib import Path, PurePosixPath
from typing import BinaryIO
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.document import Document
from app.repositories.documents import DocumentRepository
from app.services.documents.errors import (
    DocumentError,
    DocumentStorageError,
    DuplicateDocumentError,
    UnsupportedFileTypeError,
    UploadTooLargeError,
)
from app.services.documents.validation import validate_upload_content

logger = logging.getLogger(__name__)

SUPPORTED_FILE_TYPES = {"pdf", "docx", "txt", "md"}
_COPY_BLOCK_SIZE = 64 * 1024


class DocumentStorage:
    def __init__(self, repository: DocumentRepository) -> None:
        self.repository = repository

    def store_upload(
        self,
        session: Session,
        source: BinaryIO,
        original_filename: str | None,
    ) -> Document:
        file_type = _get_file_type(original_filename)
        safe_original_filename = _safe_filename(original_filename or "", file_type)
        document_id = str(uuid4())
        storage_root = _get_storage_root()
        temporary_directory = _ensure_child_directory(storage_root, ".tmp")
        temporary_path = temporary_directory / f"{uuid4().hex}.part"
        storage_filename = f"{document_id}.{file_type}"
        stored_path = storage_root / storage_filename
        file_size, content_sha256 = 0, hashlib.sha256()
        persisted = False
        temporary_created = False
        stored_created = False

        try:
            source.seek(0)
            with temporary_path.open("xb") as target:
                temporary_created = True
                while block := source.read(_COPY_BLOCK_SIZE):
                    file_size += len(block)
                    if file_size > settings.max_upload_size_bytes:
                        raise UploadTooLargeError()
                    content_sha256.update(block)
                    target.write(block)

            validate_upload_content(temporary_path, file_type)
            if self.repository.get_by_hash(session, content_sha256.hexdigest()):
                raise DuplicateDocumentError()

            os.replace(temporary_path, stored_path)
            temporary_created = False
            stored_created = True
            document = Document(
                id=document_id,
                filename=storage_filename,
                original_filename=safe_original_filename,
                file_type=file_type,
                file_size=file_size,
                file_path=str(stored_path),
                content_sha256=content_sha256.hexdigest(),
                status="uploaded",
                total_chunks=0,
            )
            try:
                self.repository.create(session, document)
            except IntegrityError as exc:
                session.rollback()
                if self.repository.get_by_hash(
                    session, content_sha256.hexdigest()
                ):
                    raise DuplicateDocumentError() from exc
                raise
            persisted = True
            return document
        except DocumentError:
            raise
        except OSError as exc:
            logger.error(
                "Document upload storage operation failed",
                extra={"document_id": document_id, "exception_type": type(exc).__name__},
            )
            raise DocumentStorageError() from exc
        finally:
            source.seek(0)
            if temporary_created:
                _cleanup_path(temporary_path)
            if stored_created and not persisted:
                _cleanup_path(stored_path)


def _get_file_type(filename: str | None) -> str:
    if not filename:
        raise UnsupportedFileTypeError()
    extension = PurePosixPath(filename.replace("\\", "/")).suffix.lower().lstrip(".")
    if extension not in SUPPORTED_FILE_TYPES:
        raise UnsupportedFileTypeError()
    return extension


def _safe_filename(filename: str, file_type: str) -> str:
    basename = PurePosixPath(filename.replace("\\", "/")).name
    normalized = unicodedata.normalize("NFKC", basename)
    safe = "".join(
        character
        for character in normalized
        if character.isprintable() and character not in '<>:"/\\|?*'
    ).strip(" .")
    suffix = f".{file_type}"
    if not safe:
        safe = f"document{suffix}"
    elif not safe.lower().endswith(suffix):
        safe = f"{safe[: 255 - len(suffix)]}{suffix}"
    if len(safe) > 255:
        stem = safe[: -len(suffix)]
        safe = f"{stem[: 255 - len(suffix)]}{suffix}"
    return safe


def _get_storage_root() -> Path:
    storage_dir = settings.storage_dir.expanduser().resolve()
    storage_dir.mkdir(parents=True, exist_ok=True)
    document_root = storage_dir / "documents"
    document_root.mkdir(exist_ok=True)
    resolved_root = document_root.resolve()
    try:
        resolved_root.relative_to(storage_dir)
    except ValueError as exc:
        raise DocumentStorageError() from exc
    return resolved_root


def _ensure_child_directory(parent: Path, name: str) -> Path:
    child = parent / name
    child.mkdir(exist_ok=True)
    resolved = child.resolve()
    try:
        resolved.relative_to(parent)
    except ValueError as exc:
        raise DocumentStorageError() from exc
    return resolved


def _cleanup_path(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        logger.error(
            "Unable to clean up temporary document storage",
            extra={"exception_type": type(exc).__name__},
        )


def resolve_managed_file(file_path: str) -> Path:
    storage_root = _get_storage_root()
    candidate = Path(file_path)
    if candidate.is_symlink():
        raise DocumentStorageError()
    resolved = candidate.resolve()
    if resolved.parent != storage_root:
        raise DocumentStorageError()
    return resolved


def move_to_trash(document: Document) -> tuple[Path, Path] | None:
    source = resolve_managed_file(document.file_path)
    if not source.exists():
        return None
    trash_directory = _ensure_child_directory(_get_storage_root(), ".trash")
    trash_path = trash_directory / f"{document.id}.{uuid4().hex}.pending"
    try:
        os.replace(source, trash_path)
    except OSError as exc:
        raise DocumentStorageError() from exc
    return source, trash_path


def restore_from_trash(paths: tuple[Path, Path] | None) -> None:
    if paths is None:
        return
    source, trash_path = paths
    try:
        if trash_path.exists():
            os.replace(trash_path, source)
    except OSError as exc:
        logger.error(
            "Unable to restore a document after a failed delete",
            extra={"exception_type": type(exc).__name__},
        )
        raise DocumentStorageError() from exc


def purge_trash(paths: tuple[Path, Path] | None, document_id: str) -> None:
    if paths is None:
        return
    _, trash_path = paths
    try:
        trash_path.unlink(missing_ok=True)
    except OSError as exc:
        logger.error(
            "Unable to purge deleted document storage",
            extra={
                "document_id": document_id,
                "exception_type": type(exc).__name__,
            },
        )
