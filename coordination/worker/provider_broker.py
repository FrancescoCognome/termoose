"""Loopback-only OpenAI-compatible provider broker for a supervised TAB run.

The broker keeps the upstream router credential in this trusted process and
gives Goose only a short-lived, per-instance session token. It reads no files
and no environment variables. The caller must inject the upstream token from
an independently trusted source; the token is never written to disk or logged.
"""
from __future__ import annotations

import hmac
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import secrets
import threading
from typing import Any
from urllib.parse import urlsplit


MAX_REQUEST_BYTES = 1 * 1024 * 1024
MAX_RESPONSE_BYTES = 10 * 1024 * 1024
_MODEL_ID = re.compile(r"[A-Za-z0-9._-]{1,128}\Z")

_ROUTER_ERROR_TYPES = frozenset({"termoose_router_error", "termoose_dispatch_error"})
_ROUTER_ERROR_CODES = frozenset({
    "AUTH_UNAVAILABLE",
    "BACKEND_UNAVAILABLE",
    "CLOUD_UNAVAILABLE",
    "INVALID_UPSTREAM_RESPONSE",
    "INVALID_UPSTREAM_STREAM",
    "UPSTREAM_FAILURE",
    "UPSTREAM_RESPONSE_TOO_LARGE",
})


def _safe_router_error_code(payload: bytes) -> str | None:
    """Extract only a known router error code; never retain arbitrary error text."""
    try:
        document = json.loads(payload.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(document, dict):
        return None
    error = document.get("error")
    if not isinstance(error, dict) or error.get("type") not in _ROUTER_ERROR_TYPES:
        return None
    code = error.get("code")
    return code if isinstance(code, str) and code in _ROUTER_ERROR_CODES else None


class ProviderBrokerError(RuntimeError):
    """Provider broker configuration or lifecycle failure."""


def _no_duplicate_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _upstream_port(base_url: str) -> int:
    if not isinstance(base_url, str) or len(base_url) > 256:
        raise ProviderBrokerError("upstream URL is invalid")
    try:
        parsed = urlsplit(base_url)
        port = parsed.port
    except ValueError as exc:
        raise ProviderBrokerError("upstream URL is invalid") from exc
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1"
            or parsed.username is not None or parsed.password is not None
            or parsed.path not in {"", "/"} or parsed.query or parsed.fragment
            or port is None or not 1 <= port <= 65535):
        raise ProviderBrokerError("upstream must be an explicit HTTP loopback origin")
    return port


class _BrokerHTTPServer(ThreadingHTTPServer):
    daemon_threads = False
    block_on_close = True
    allow_reuse_address = False

    def __init__(self, address: tuple[str, int], broker: "ProviderSessionBroker") -> None:
        self.broker = broker
        self._request_slots = threading.BoundedSemaphore(4)
        super().__init__(address, _BrokerRequestHandler)

    def process_request(self, request: Any, client_address: Any) -> None:
        if not self._request_slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._request_slots.release()
            raise

    def process_request_thread(self, request: Any, client_address: Any) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._request_slots.release()


class _BrokerRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "TABProviderBroker"
    sys_version = ""

    def setup(self) -> None:
        self.request.settimeout(10)
        super().setup()

    @property
    def broker(self) -> "ProviderSessionBroker":
        return self.server.broker  # type: ignore[attr-defined]

    def log_message(self, _format: str, *_args: Any) -> None:
        # Never log headers, prompts, model output or credentials.
        return

    def _respond(self, status: int, payload: bytes, content_type: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            self.wfile.write(payload)
        except OSError:
            pass
        self.close_connection = True

    def _error(self, status: int, code: str) -> None:
        self._respond(status, json.dumps({"error": code}, separators=(",", ":")).encode("utf-8"))

    def handle_expect_100(self) -> bool:
        self._error(417, "expect_continue_not_supported")
        return False

    def _authorized(self) -> bool:
        values = self.headers.get_all("Authorization", [])
        if len(values) != 1:
            return False
        return hmac.compare_digest(values[0], f"Bearer {self.broker.session_token}")

    def do_GET(self) -> None:
        # The broker's own readiness probe is deliberately excluded from client diagnostics.
        if self.path == "/__tab_provider_ready__":
            self._error(404, "not_found")
            return
        if self.path != "/v1/models":
            self.broker._record_other_get_route()
            self._error(404, "not_found")
            return
        self.broker._record_model_list_attempt()
        if not self._authorized():
            self.broker._record_model_list_rejection("unauthorized")
            self._error(401, "unauthorized")
            return
        self.broker._record_model_list_accepted()
        payload = {
            "object": "list",
            "data": [{"id": self.broker.model, "object": "model", "owned_by": "termoose-tab"}],
        }
        self._respond(200, json.dumps(payload, separators=(",", ":")).encode("utf-8"))

    def do_POST(self) -> None:
        if self.path != "/v1/chat/completions":
            self.broker._record_other_post_route()
            self._error(404, "not_found")
            return
        self.broker._record_completion_attempt()
        if not self._authorized():
            self.broker._record_completion_rejection("unauthorized")
            self._error(401, "unauthorized")
            return
        if self.headers.get("Transfer-Encoding") is not None:
            self.broker._record_completion_rejection("transfer_encoding_not_supported")
            self._error(400, "transfer_encoding_not_supported")
            return
        content_types = self.headers.get_all("Content-Type", [])
        if (len(content_types) != 1
                or content_types[0].split(";", 1)[0].strip().lower() != "application/json"):
            self.broker._record_completion_rejection("application_json_required")
            self._error(415, "application_json_required")
            return
        content_encodings = self.headers.get_all("Content-Encoding", [])
        if any(value.lower() != "identity" for value in content_encodings):
            self.broker._record_completion_rejection("content_encoding_not_supported")
            self._error(415, "content_encoding_not_supported")
            return
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or not lengths[0].isdigit() or len(lengths[0]) > 10:
            self.broker._record_completion_rejection("content_length_required")
            self._error(411, "content_length_required")
            return
        length = int(lengths[0])
        if length < 1 or length > MAX_REQUEST_BYTES:
            self.broker._record_completion_rejection("request_too_large")
            self._error(413, "request_too_large")
            return
        raw = self.rfile.read(length)
        if len(raw) != length:
            self.broker._record_completion_rejection("incomplete_request_body")
            self._error(400, "incomplete_request_body")
            return
        try:
            body = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_no_duplicate_pairs)
        except (UnicodeError, json.JSONDecodeError, ValueError):
            self.broker._record_completion_rejection("invalid_json")
            self._error(400, "invalid_json")
            return
        if not isinstance(body, dict):
            self.broker._record_completion_rejection("invalid_request_shape")
            self._error(400, "unsupported_chat_request")
            return
        if body.get("model") != self.broker.model:
            self.broker._record_completion_rejection("model_mismatch")
            self._error(400, "unsupported_chat_request")
            return
        if not isinstance(body.get("messages"), list):
            self.broker._record_completion_rejection("messages_not_array")
            self._error(400, "unsupported_chat_request")
            return
        if body.get("stream") is True:
            self.broker._record_completion_rejection("streaming_unsupported")
            self._error(400, "unsupported_chat_request")
            return
        self.broker._record_completion_accepted(body)
        self._forward_chat(raw)

    def _forward_chat(self, raw: bytes) -> None:
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.broker.upstream_port, timeout=self.broker.timeout_seconds
        )
        try:
            connection.request(
                "POST", "/v1/chat/completions", body=raw,
                headers={
                    "Authorization": f"Bearer {self.broker.upstream_token}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "Accept-Encoding": "identity",
                    "Connection": "close",
                },
            )
            response = connection.getresponse()
            if 300 <= response.status < 400:
                self.broker._record_upstream_completion_outcome("redirect_blocked")
                self._error(502, "upstream_redirect_blocked")
                return
            content_encoding = response.getheader("Content-Encoding", "identity").lower()
            content_type = response.getheader("Content-Type", "")
            media_type = content_type.split(";", 1)[0].strip().lower()
            if content_encoding not in {"", "identity"} or media_type != "application/json":
                self.broker._record_upstream_completion_outcome("unsupported_response")
                self._error(502, "unsupported_upstream_response")
                return
            payload = response.read(MAX_RESPONSE_BYTES + 1)
            if len(payload) > MAX_RESPONSE_BYTES:
                self.broker._record_upstream_completion_outcome("response_too_large")
                self._error(502, "upstream_response_too_large")
                return
            if not 200 <= response.status < 300:
                # Keep only a finite status class; never expose upstream diagnostics or headers.
                outcome = ("http_4xx" if 400 <= response.status < 500 else
                           "http_5xx" if 500 <= response.status < 600 else "http_other")
                self.broker._record_upstream_completion_outcome(outcome)
                self.broker._record_upstream_completion_http_error(response.status, payload)
                self._error(502, "upstream_provider_error")
                return
            self.broker._record_upstream_completion_outcome("success")
            self._respond(200, payload)
        except (OSError, http.client.HTTPException, TimeoutError):
            self.broker._record_upstream_completion_outcome("transport_error")
            self._error(502, "upstream_unavailable")
        finally:
            connection.close()

    def do_PUT(self) -> None:
        self._error(404, "not_found")

    def do_PATCH(self) -> None:
        self._error(404, "not_found")

    def do_DELETE(self) -> None:
        self._error(404, "not_found")

    def do_OPTIONS(self) -> None:
        self._error(404, "not_found")


class ProviderSessionBroker:
    """One-run provider proxy; no persistent credential or configuration storage."""

    def __init__(
        self,
        *,
        upstream_base_url: str,
        upstream_token: str,
        model: str,
        timeout_seconds: int = 120,
    ) -> None:
        self.upstream_port = _upstream_port(upstream_base_url)
        if (not isinstance(upstream_token, str) or len(upstream_token) < 32
                or not upstream_token.isascii() or any(char.isspace() for char in upstream_token)):
            raise ProviderBrokerError("upstream token must be at least 32 non-whitespace ASCII characters")
        if not isinstance(model, str) or not _MODEL_ID.fullmatch(model):
            raise ProviderBrokerError("provider model ID is invalid")
        if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 300:
            raise ProviderBrokerError("provider timeout must be in 1..300 seconds")
        self.upstream_token = upstream_token
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.session_token = secrets.token_urlsafe(32)
        self._server = _BrokerHTTPServer(("127.0.0.1", 0), self)
        self._thread: threading.Thread | None = None
        self._started = False
        self._closed = False
        self._metrics_lock = threading.Lock()
        self._completion_attempts = 0
        self._completion_requests = 0
        self._completion_rejections: dict[str, int] = {}
        self._other_post_routes = 0
        self._completion_request_shapes: dict[str, int] = {}
        self._upstream_completion_outcomes: dict[str, int] = {}
        self._upstream_completion_http_statuses: dict[str, int] = {}
        self._upstream_completion_error_codes: dict[str, int] = {}
        self._model_list_attempts = 0
        self._model_list_requests = 0
        self._model_list_rejections: dict[str, int] = {}
        self._other_get_routes = 0

    def _record_completion_attempt(self) -> None:
        with self._metrics_lock:
            self._completion_attempts += 1

    def _record_completion_rejection(self, reason: str) -> None:
        with self._metrics_lock:
            self._completion_rejections[reason] = self._completion_rejections.get(reason, 0) + 1

    def _record_completion_accepted(self, body: dict[str, Any]) -> None:
        messages = body["messages"]
        role_counts = {role: 0 for role in ("system", "developer", "user", "assistant", "tool", "other")}
        assistant_tool_calls = 0
        tool_count = len(body["tools"]) if isinstance(body.get("tools"), list) else 0
        for message in messages:
            if not isinstance(message, dict):
                role_counts["other"] += 1
                continue
            role = message.get("role")
            normalized_role = role if isinstance(role, str) and role in role_counts and role != "other" else "other"
            role_counts[normalized_role] += 1
            calls = message.get("tool_calls")
            if role == "assistant" and isinstance(calls, list):
                assistant_tool_calls += len(calls)
        choice = body.get("tool_choice")
        choice_kind = ("absent" if "tool_choice" not in body else
                       "string" if isinstance(choice, str) else
                       "object" if isinstance(choice, dict) else "other")
        shape = json.dumps({
            "message_count": len(messages),
            "role_counts": role_counts,
            "assistant_tool_calls": assistant_tool_calls,
            "tool_count": tool_count,
            "tool_choice_kind": choice_kind,
            "stream": "true" if body.get("stream") is True else
                      "false" if body.get("stream") is False else "absent_or_other",
        }, sort_keys=True, separators=(",", ":"))
        with self._metrics_lock:
            self._completion_requests += 1
            self._completion_request_shapes[shape] = self._completion_request_shapes.get(shape, 0) + 1

    def _record_upstream_completion_outcome(self, outcome: str) -> None:
        with self._metrics_lock:
            self._upstream_completion_outcomes[outcome] = (
                self._upstream_completion_outcomes.get(outcome, 0) + 1
            )

    def _record_upstream_completion_http_error(self, status: int, payload: bytes) -> None:
        status_key = str(status) if 400 <= status <= 599 else "other"
        error_code = _safe_router_error_code(payload)
        with self._metrics_lock:
            self._upstream_completion_http_statuses[status_key] = (
                self._upstream_completion_http_statuses.get(status_key, 0) + 1
            )
            if error_code is not None:
                self._upstream_completion_error_codes[error_code] = (
                    self._upstream_completion_error_codes.get(error_code, 0) + 1
                )

    def _record_other_post_route(self) -> None:
        with self._metrics_lock:
            self._other_post_routes += 1

    def _record_model_list_attempt(self) -> None:
        with self._metrics_lock:
            self._model_list_attempts += 1

    def _record_model_list_rejection(self, reason: str) -> None:
        with self._metrics_lock:
            self._model_list_rejections[reason] = self._model_list_rejections.get(reason, 0) + 1

    def _record_model_list_accepted(self) -> None:
        with self._metrics_lock:
            self._model_list_requests += 1

    def _record_other_get_route(self) -> None:
        with self._metrics_lock:
            self._other_get_routes += 1

    @property
    def completion_requests(self) -> int:
        with self._metrics_lock:
            return self._completion_requests

    @property
    def diagnostics(self) -> dict[str, Any]:
        """Return aggregate counters only; never includes request or credential data."""
        with self._metrics_lock:
            return {
                "model_list_attempts": self._model_list_attempts,
                "model_list_requests": self._model_list_requests,
                "model_list_rejections": dict(sorted(self._model_list_rejections.items())),
                "other_get_routes": self._other_get_routes,
                "completion_attempts": self._completion_attempts,
                "completion_requests": self._completion_requests,
                "completion_rejections": dict(sorted(self._completion_rejections.items())),
                "completion_request_shapes": dict(sorted(self._completion_request_shapes.items())),
                "upstream_completion_outcomes": dict(sorted(self._upstream_completion_outcomes.items())),
                "upstream_completion_http_statuses": dict(sorted(self._upstream_completion_http_statuses.items())),
                "upstream_completion_error_codes": dict(sorted(self._upstream_completion_error_codes.items())),
                "other_post_routes": self._other_post_routes,
            }

    @property
    def host(self) -> str:
        return "127.0.0.1"

    @property
    def port(self) -> int:
        return int(self._server.server_address[1])

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/v1/chat/completions"

    def provider_config(self) -> dict[str, Any]:
        return {
            "name": "tab_session_broker",
            "engine": "openai",
            "display_name": "TAB session broker",
            "base_url": self.base_url,
            "requires_auth": True,
            "api_key_env": "TAB_PROVIDER_SESSION_TOKEN",
            "supports_streaming": False,
            "models": [{"name": self.model}],
        }

    def goose_environment(self) -> dict[str, str]:
        return {
            "GOOSE_PROVIDER": "tab_session_broker",
            "GOOSE_MODEL": self.model,
            "TAB_PROVIDER_SESSION_TOKEN": self.session_token,
        }

    def start(self) -> "ProviderSessionBroker":
        if self._closed:
            raise ProviderBrokerError("provider broker is closed")
        if self._thread is not None:
            return self
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            kwargs={"poll_interval": 0.1},
            name="tab-provider-session-broker",
            daemon=True,
        )
        self._thread.start()
        probe = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            probe.request("GET", "/__tab_provider_ready__")
            response = probe.getresponse()
            response.read()
            if response.status != 404:
                raise ProviderBrokerError("provider broker readiness check returned an unexpected response")
        except (OSError, http.client.HTTPException, TimeoutError, ProviderBrokerError) as exc:
            self._closed = True
            self._server.server_close()
            self._thread.join(timeout=5)
            self.session_token = ""
            self.upstream_token = ""
            if isinstance(exc, ProviderBrokerError):
                raise
            raise ProviderBrokerError("provider broker failed its loopback readiness check") from exc
        finally:
            probe.close()
        self._started = True
        return self

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._started and self._thread is not None and self._thread.is_alive():
            self._server.shutdown()
        self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
        # Drop references to credentials as soon as the listener is stopped.
        self.session_token = ""
        self.upstream_token = ""

    def __enter__(self) -> "ProviderSessionBroker":
        return self.start()

    def __exit__(self, *_args: Any) -> None:
        self.close()
