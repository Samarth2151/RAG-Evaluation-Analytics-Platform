from app.core.errors import ApplicationError


class DocumentError(ApplicationError):
    status_code = 400
    code = "document_error"
    public_message = "The document request could not be completed."


class UnsupportedFileTypeError(DocumentError):
    status_code = 415
    code = "unsupported_file_type"
    public_message = "Only PDF, DOCX, TXT, and Markdown files are supported."


class UploadTooLargeError(DocumentError):
    status_code = 413
    code = "file_too_large"
    public_message = "The uploaded file exceeds the configured size limit."


class InvalidDocumentError(DocumentError):
    status_code = 422
    code = "invalid_document"
    public_message = "The file is invalid, corrupted, empty, or contains no extractable text."


class DuplicateDocumentError(DocumentError):
    status_code = 409
    code = "duplicate_document"
    public_message = "A document with identical content already exists."


class DocumentNotFoundError(DocumentError):
    status_code = 404
    code = "document_not_found"
    public_message = "The requested document was not found."


class DocumentConflictError(DocumentError):
    status_code = 409
    code = "document_conflict"
    public_message = "The document cannot be changed while processing is in progress."


class DocumentStorageError(DocumentError):
    status_code = 500
    code = "document_storage_error"
    public_message = "The document could not be stored or removed."
