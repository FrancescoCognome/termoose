"""HTTP adapter boundary for the maintained router.

The dispatcher is injected by the application composition root. This module
owns HTTP parsing, request validation, response safety checks and status
serialization; it does not select models or launch subprocesses.
"""
from __future__ import annotations

import hmac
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
    auth_token_provider: Callable[[], str | None] | None = None,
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

        def _authorize_api_request(self) -> RouterHTTPResponse | None:
            try:
                expected_token = auth_token_provider() if auth_token_provider is not None else None
            except Exception:
                expected_token = None
            if (
                not isinstance(expected_token, str)
                or not expected_token
                or not expected_token.isascii()
            ):
                return RouterHTTPResponse(
                    503,
                    {"Content-Type": "application/json"},
                    _json_response(503, "AUTH_UNAVAILABLE", "Router authentication is unavailable").body,
                )

            authorization_values = self.headers.get_all("Authorization", [])
            if len(authorization_values) != 1:
                return RouterHTTPResponse(
                    401,
                    {"Content-Type": "application/json", "WWW-Authenticate": "Bearer"},
                    _json_response(401, "UNAUTHORIZED", "A valid Bearer token is required").body,
                )
            scheme, separator, supplied_token = authorization_values[0].partition(" ")
            if (
                scheme.lower() != "bearer"
                or not separator
                or not supplied_token
                or not supplied_token.isascii()
                or any(character.isspace() for character in supplied_token)
                or not hmac.compare_digest(supplied_token, expected_token)
            ):
                return RouterHTTPResponse(
                    401,
                    {"Content-Type": "application/json", "WWW-Authenticate": "Bearer"},
                    _json_response(401, "UNAUTHORIZED", "A valid Bearer token is required").body,
                )
            return None

        def do_GET(self) -> None:
            content_lengths = self.headers.get_all("Content-Length", [])
            transfer_encodings = self.headers.get_all("Transfer-Encoding", [])
            if content_lengths or transfer_encodings:
                self.close_connection = True
                response = _json_response(
                    400,
                    "INVALID_REQUEST_FRAMING",
                    "GET request bodies are not supported",
                )
                response.headers["Connection"] = "close"
                self._write(response)
                return
            path = self.path.split("?", 1)[0]
            if path == "/status":
                body = json.dumps({"status": "ok"}).encode("utf-8")
                self._write(RouterHTTPResponse(200, {"Content-Type": "application/json"}, body))
            elif path == "/v1/models":
                denied = self._authorize_api_request()
                if denied is not None:
                    self._write(denied)
                    return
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
                # Unsupported POST bodies are not consumed; never reuse this socket.
                self.close_connection = True
                response = _json_response(404, "NOT_FOUND", "Not found")
                response.headers["Connection"] = "close"
                self._write(response)
                return
            denied = self._authorize_api_request()
            if denied is not None:
                # Do not leave an unread, unauthenticated POST body on a keep-alive connection.
                self.close_connection = True
                denied.headers["Connection"] = "close"
                self._write(denied)
                return
            content_lengths = self.headers.get_all("Content-Length", [])
            transfer_encodings = self.headers.get_all("Transfer-Encoding", [])
            if transfer_encodings or len(content_lengths) > 1:
                self.close_connection = True
                response = _json_response(
                    400,
                    "INVALID_REQUEST_FRAMING",
                    "Transfer-Encoding and duplicate Content-Length are not supported",
                )
                response.headers["Connection"] = "close"
                self._write(response)
                return
            content_length = content_lengths[0] if content_lengths else None
            try:
                payload = read_json_body(
                    self.rfile,
                    content_length,
                    max_bytes=max_body_bytes,
                )
                validate_chat_completion_request(payload)
            except RequestValidationError as exc:
                response = _json_response(exc.status, exc.code, exc.message)
                if exc.code in {
                    "CONTENT_LENGTH_REQUIRED",
                    "INVALID_CONTENT_LENGTH",
                    "REQUEST_TOO_LARGE",
                    "INCOMPLETE_REQUEST_BODY",
                }:
                    # These failures can leave request bytes unread. Do not let
                    # them become a subsequent HTTP/1.1 request on this socket.
                    self.close_connection = True
                    response.headers["Connection"] = "close"
                self._write(response)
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
    auth_token_provider: Callable[[], str | None] | None = None,
) -> ThreadingHTTPServer:
    """Create, but do not start, the HTTP server."""
    handler = make_handler(
        dispatcher, max_body_bytes, max_sse_bytes, max_response_bytes,
        auth_token_provider=auth_token_provider,
    )
    return ThreadingHTTPServer((host, port), handler)
