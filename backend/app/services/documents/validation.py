import codecs
import zipfile
from pathlib import Path
from zlib import error as ZlibError

from app.core.config import settings
from app.services.documents.errors import InvalidDocumentError

_DOCX_REQUIRED_MEMBERS = {"[Content_Types].xml", "word/document.xml"}


def validate_upload_content(path: Path, file_type: str) -> None:
    if file_type == "pdf":
        with path.open("rb") as uploaded_file:
            if not uploaded_file.read(5).startswith(b"%PDF-"):
                raise InvalidDocumentError("The uploaded file is not a valid PDF.")
        return

    if file_type == "docx":
        _validate_docx_archive(path)
        return

    _validate_utf8_text(path)


def _validate_docx_archive(path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
            if not _DOCX_REQUIRED_MEMBERS.issubset(
                {member.filename for member in members}
            ):
                raise InvalidDocumentError("The uploaded file is not a valid DOCX.")
            if sum(member.file_size for member in members) > (
                settings.max_docx_uncompressed_size_bytes
            ):
                raise InvalidDocumentError(
                    "The DOCX archive exceeds the configured expanded-size limit."
                )
            if archive.testzip() is not None:
                raise InvalidDocumentError("The DOCX archive is corrupted.")
    except InvalidDocumentError:
        raise
    except (
        zipfile.BadZipFile,
        OSError,
        RuntimeError,
        NotImplementedError,
        ZlibError,
    ) as exc:
        raise InvalidDocumentError("The DOCX archive is corrupted.") from exc


def _validate_utf8_text(path: Path) -> None:
    decoder = codecs.getincrementaldecoder("utf-8-sig")()
    try:
        with path.open("rb") as uploaded_file:
            while chunk := uploaded_file.read(64 * 1024):
                decoder.decode(chunk)
            decoder.decode(b"", final=True)
    except (OSError, UnicodeDecodeError) as exc:
        raise InvalidDocumentError(
            "The text file is not valid UTF-8 or cannot be read."
        ) from exc
