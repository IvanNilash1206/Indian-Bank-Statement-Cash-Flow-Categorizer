"""ASGI request-body limit for statement uploads, applied before multipart parsing."""

from __future__ import annotations

import json
from uuid import uuid4

from starlette.types import ASGIApp, Message, Receive, Scope, Send
from starlette.formparsers import MultiPartException


class UploadBodyLimitMiddleware:
    """Bound multipart request bytes before Starlette parses/spools an upload."""

    def __init__(self, app: ASGIApp, *, max_file_bytes: int, overhead_bytes: int = 64 * 1024) -> None:
        self.app = app
        self.max_body_bytes = max_file_bytes + overhead_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method") != "POST" or not str(scope.get("path", "")).rstrip("/").endswith("/statements"):
            await self.app(scope, receive, send)
            return

        limit = self.max_body_bytes
        request_id = dict(scope.get("headers", [])).get(b"x-request-id", b"").decode("latin-1")[:128]
        request_id = request_id or str(uuid4())
        raw_length = dict(scope.get("headers", [])).get(b"content-length")
        if raw_length is not None and raw_length.isdigit() and int(raw_length) > limit:
            await self._too_large(send, request_id)
            return

        total = 0
        exceeded = False

        async def limited_receive() -> Message:
            nonlocal total, exceeded
            if exceeded:
                raise MultiPartException("Upload body limit exceeded.")
            message = await receive()
            if message["type"] == "http.request":
                total += len(message.get("body", b""))
                if total > limit:
                    exceeded = True
                    # Abort parsing instead of presenting a truncated, potentially
                    # valid multipart body to the upload route. Starlette also
                    # closes spooled files on MultiPartException.
                    raise MultiPartException("Upload body limit exceeded.")
            return message

        async def guarded_send(message: Message) -> None:
            if exceeded:
                return
            await send(message)

        try:
            await self.app(scope, limited_receive, guarded_send)
        except Exception:
            if not exceeded:
                raise
        if exceeded:
            await self._too_large(send, request_id)

    @staticmethod
    async def _too_large(send: Send, request_id: str) -> None:
        payload = json.dumps({"code": "PAYLOAD_TOO_LARGE", "message": "Multipart request exceeds the configured upload limit.", "field": "file", "source_row_number": None, "request_id": request_id}).encode()
        await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(payload)).encode()), (b"x-request-id", request_id.encode())]})
        await send({"type": "http.response.body", "body": payload})
