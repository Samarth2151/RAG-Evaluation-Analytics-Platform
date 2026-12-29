import asyncio
import json

from app.core.config import settings
from app.services.documents.request_size_limit import UploadSizeLimitMiddleware


def _request_headers(scope: dict[str, object], headers: list[tuple[bytes, bytes]]):
    messages: list[dict[str, object]] = []

    async def app(inner_scope, receive, send) -> None:
        del inner_scope, receive
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        messages.append(message)

    scope["headers"] = headers
    asyncio.run(UploadSizeLimitMiddleware(app)(scope, receive, send))
    return messages


def test_json_request_limit_returns_a_safe_413(monkeypatch) -> None:
    monkeypatch.setattr(settings, "max_request_size_mb", 1)
    response = _request_headers(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/jobs/evaluations",
        },
        [(b"content-length", str(1_048_577).encode("ascii"))],
    )

    assert response[0]["status"] == 413
    body = json.loads(response[1]["body"])
    assert body["error"]["code"] == "request_too_large"
    assert "stack" not in str(body).lower()


def test_upload_limit_keeps_its_specific_error_code(monkeypatch) -> None:
    monkeypatch.setattr(settings, "max_upload_size_mb", 1)
    response = _request_headers(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/documents/upload",
        },
        [(b"content-length", str(1_048_576 + 128 * 1024 + 1).encode("ascii"))],
    )

    assert response[0]["status"] == 413
    assert json.loads(response[1]["body"])["error"]["code"] == "file_too_large"
