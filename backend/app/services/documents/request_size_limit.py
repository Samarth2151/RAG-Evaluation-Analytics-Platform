import json

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings
from app.core.errors import ApplicationError, RequestTooLargeError
from app.services.documents.errors import UploadTooLargeError

MAX_MULTIPART_OVERHEAD_BYTES = 128 * 1024


class UploadSizeLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http" or scope["method"] not in {
            "POST",
            "PUT",
            "PATCH",
        }:
            await self.app(scope, receive, send)
            return

        is_document_upload = (
            scope["method"] == "POST"
            and scope["path"] == f"{settings.api_prefix}/documents/upload"
        )
        max_request_bytes = (
            settings.max_upload_size_bytes + MAX_MULTIPART_OVERHEAD_BYTES
            if is_document_upload
            else settings.max_request_size_mb * 1024 * 1024
        )
        content_length = next(
            (
                value
                for name, value in scope.get("headers", [])
                if name.lower() == b"content-length"
            ),
            None,
        )
        if content_length is not None:
            try:
                if int(content_length) > max_request_bytes:
                    await _send_too_large(send, is_document_upload)
                    return
            except ValueError:
                pass

        received_bytes = 0

        async def limited_receive() -> Message:
            nonlocal received_bytes
            message = await receive()
            if message["type"] == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > max_request_bytes:
                    raise _RequestTooLarge
            return message

        try:
            await self.app(scope, limited_receive, send)
        except _RequestTooLarge:
            await _send_too_large(send, is_document_upload)


class _RequestTooLarge(Exception):
    pass


async def _send_too_large(send: Send, is_document_upload: bool) -> None:
    error: ApplicationError = (
        UploadTooLargeError() if is_document_upload else RequestTooLargeError()
    )
    body = json.dumps(
        {
            "error": {
                "code": error.code,
                "message": error.public_message,
                "details": None,
            }
        }
    ).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": error.status_code,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
