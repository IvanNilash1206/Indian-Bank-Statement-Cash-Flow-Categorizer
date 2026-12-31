"""Synthetic ASGI tests for the statement upload body cap."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.api.upload_limit import UploadBodyLimitMiddleware  # noqa: E402


class UploadBodyLimitMiddlewareTests(unittest.IsolatedAsyncioTestCase):
    async def test_chunked_body_is_rejected_before_downstream_parsing(self) -> None:
        chunks = [
            {"type": "http.request", "body": b"123", "more_body": True},
            {"type": "http.request", "body": b"456", "more_body": True},
            {"type": "http.request", "body": b"", "more_body": False},
        ]
        sent: list[dict[str, object]] = []
        accepted = False

        async def receive() -> dict[str, object]:
            return chunks.pop(0)

        async def send(message: dict[str, object]) -> None:
            sent.append(message)

        async def downstream(scope, limited_receive, downstream_send) -> None:
            nonlocal accepted
            while True:
                message = await limited_receive()
                if not message.get("more_body", False):
                    break
            accepted = True
            await downstream_send({"type": "http.response.start", "status": 200, "headers": []})
            await downstream_send({"type": "http.response.body", "body": b"accepted"})

        middleware = UploadBodyLimitMiddleware(
            downstream,
            max_file_bytes=5,
            overhead_bytes=0,
        )
        scope = {
            "type": "http",
            "method": "POST",
            "path": "/api/v1/statements",
            "headers": [],
        }
        await middleware(scope, receive, send)

        self.assertEqual(sent[0]["status"], 413)
        body = json.loads(sent[1]["body"])
        self.assertEqual(body["code"], "PAYLOAD_TOO_LARGE")
        self.assertTrue(body["request_id"])
        self.assertFalse(accepted, "An oversized body must never reach import acceptance.")


if __name__ == "__main__":
    unittest.main()
