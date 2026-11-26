"""HTTP adapter boundary for the maintained router.

The dispatcher is injected by the application composition root. This module
owns HTTP parsing, request validation, response safety checks and status
serialization; it does not select models or launch subprocesses.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable

from .request import (
    DEFAULT_MAX_BODY_BYTES,
    RequestValidationError,
    read_json_body,
    validate_chat_completion_request,
)
from .responses import ChatResponseGuardError, guard_chat_completion_response
from .sse import DEFAULT_MAX_SSE_BYTES, SSEGuardError, guard_sse_body


@dataclass(frozen=True)
class UpstreamResponse:
    status: int
    headers: dict[str, str]
    body: bytes


@dataclass(frozen=True)
class RouterHTTPResponse:
    status: int
    headers: dict[str, str]
    body: bytes


ChatDispatcher = Callable[[dict[str, Any]], UpstreamResponse]
DEFAULT_MAX_UPSTREAM_RESPONSE_BYTES = 8 * 1024 * 1024


def _json_response(status: int, code: str, message: str) -> RouterHTTPResponse:
    body = json.dumps(
        {"error": {"message": message, "type": "termoose_router_error", "code": code}},
        ensure_ascii=False,
    ).encode("utf-8")
    return RouterHTTPResponse(status, {"Content-Type": "application/json"}, body)


def process_chat_request(
    payload: dict[str, Any],
    dispatcher: ChatDispatcher,
    max_sse_bytes: int = DEFAULT_MAX_SSE_BYTES,
    max_response_bytes: int = DEFAULT_MAX_UPSTREAM_RESPONSE_BYTES,
) -> RouterHTTPResponse:
    """Dispatch one validated request and guard its response before release."""
    try:
        upstream = dispatcher(payload)
        if not isinstance(upstream, UpstreamResponse):
            raise TypeError("dispatcher must return UpstreamResponse")
        if not 100 <= upstream.status <= 599 or not isinstance(upstream.body, bytes):
            raise TypeError("dispatcher returned an invalid upstream response")

        if max_response_bytes <= 0 or len(upstream.body) > max_response_bytes:
            return _json_response(502, "UPSTREAM_RESPONSE_TOO_LARGE", "Upstream response exceeds configured limit")

        allowed_headers = {
            "content-type": "Content-Type",
            "cache-control": "Cache-Control",
            "x-route": "X-Route",
        }
        headers: dict[str, str] = {}
        for key, value in upstream.headers.items():
            canonical = allowed_headers.get(key.lower())
            if canonical and isinstance(value, str) and "\r" not in value and "\n" not in value:
                headers[canonical] = value

        if upstream.status >= 400:
            return RouterHTTPResponse(upstream.status, headers, upstream.body)

        if payload.get("stream") is True:
            content_type = headers.get("Content-Type", "text/event-stream")
            if not content_type.lower().startswith("text/event-stream"):
                return _json_response(502, "INVALID_UPSTREAM_STREAM", "Upstream did not return an SSE stream")
            guarded = guard_sse_body(upstream.body, max_bytes=max_sse_bytes)
            headers["Content-Type"] = "text/event-stream; charset=utf-8"
            headers["Cache-Control"] = "no-cache"
            return RouterHTTPResponse(upstream.status, headers, guarded.body)

        guarded = guard_chat_completion_response(upstream.body)
        headers.setdefault("Content-Type", "application/json")
        return RouterHTTPResponse(upstream.status, headers, guarded.body)

    except (SSEGuardError, ChatResponseGuardError) as exc:
        return _json_response(502, "INVALID_UPSTREAM_RESPONSE", str(exc))
    except Exception:
        # Never echo exception strings: they may contain credentials or payloads.
        return _json_response(502, "UPSTREAM_FAILURE", "Router upstream request failed")


def make_handler(
    dispatcher: ChatDispatcher,
    max_body_bytes: int = DEFAULT_MAX_BODY_BYTES,
    max_sse_bytes: int = DEFAULT_MAX_SSE_BYTES,
    max_response_bytes: int = DEFAULT_MAX_UPSTREAM_RESPONSE_BYTES,
) -> type[BaseHTTPRequestHandler]:
    """Build a standard-library HTTP handler around an injected dispatcher."""

    class RouterHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            # Payloads and user text are deliberately not written to access logs.
            return

        def _write(self, response: RouterHTTPResponse) -> None:
            self.send_response(response.status)
            for key, value in response.headers.items():
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(response.body)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(response.body)

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/status":
                body = json.dumps({"status": "ok"}).encode("utf-8")
                self._write(RouterHTTPResponse(200, {"Content-Type": "application/json"}, body))
            elif path == "/v1/models":
                body = json.dumps({
                    "object": "list",
                    "data": [{"id": "kai-router", "object": "model"}],
                }).encode("utf-8")
                self._write(RouterHTTPResponse(200, {"Content-Type": "application/json"}, body))
            else:
                self._write(_json_response(404, "NOT_FOUND", "Not found"))

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            if path != "/v1/chat/completions":
                self._write(_json_response(404, "NOT_FOUND", "Not found"))
                return
            try:
                payload = read_json_body(
                    self.rfile,
                    self.headers.get("Content-Length"),
                    max_bytes=max_body_bytes,
                )
                validate_chat_completion_request(payload)
            except RequestValidationError as exc:
                self._write(_json_response(exc.status, exc.code, exc.message))
                return
            self._write(process_chat_request(
                payload,
                dispatcher,
                max_sse_bytes=max_sse_bytes,
                max_response_bytes=max_response_bytes,
            ))

    return RouterHandler


def create_server(
    dispatcher: ChatDispatcher,
    host: str = "127.0.0.1",
    port: int = 8080,
    max_body_bytes: int = DEFAULT_MAX_BODY_BYTES,
    max_sse_bytes: int = DEFAULT_MAX_SSE_BYTES,
    max_response_bytes: int = DEFAULT_MAX_UPSTREAM_RESPONSE_BYTES,
) -> ThreadingHTTPServer:
    """Create, but do not start, the HTTP server."""
    handler = make_handler(dispatcher, max_body_bytes, max_sse_bytes, max_response_bytes)
    return ThreadingHTTPServer((host, port), handler)
