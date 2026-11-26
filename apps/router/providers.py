"""OpenAI-compatible HTTP transports and local backend manager.

No credentials are read from disk or environment here. Callers inject a
secret provider; process start/stop behavior is injected separately.
"""
from __future__ import annotations

import ipaddress
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

from .http import UpstreamResponse


DEFAULT_LOCAL_ENDPOINTS = {
    "agenda": "http://127.0.0.1:8090/v1/chat/completions",
    "coding": "http://127.0.0.1:8086/v1/chat/completions",
    "chat": "http://127.0.0.1:8087/v1/chat/completions",
}
DEFAULT_TIMEOUT_SECONDS = 3600.0
DEFAULT_MAX_REQUEST_BYTES = 1 * 1024 * 1024
DEFAULT_MAX_RESPONSE_BYTES = 8 * 1024 * 1024
GROQ_CHAT_COMPLETIONS_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"


class ProviderTransportError(RuntimeError):
    """Raised when a provider transport cannot complete a request."""


def validate_chat_endpoint(endpoint: str) -> str:
    parsed = urllib.parse.urlparse(endpoint)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("provider endpoint must be an HTTP(S) URL")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("provider endpoint cannot contain credentials, query or fragment")
    if not parsed.path.rstrip("/").endswith("/v1/chat/completions"):
        raise ValueError("provider endpoint path must end in /v1/chat/completions")
    if parsed.scheme == "http":
        hostname = parsed.hostname.lower()
        loopback = hostname == "localhost"
        try:
            loopback = loopback or ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            pass
        if not loopback:
            raise ValueError("unencrypted provider endpoints must use loopback")
    return endpoint.rstrip("/")


def _response_headers(response: Any) -> dict[str, str]:
    headers = getattr(response, "headers", {})
    content_type = headers.get("Content-Type", "application/json")
    cache_control = headers.get("Cache-Control")
    result = {"Content-Type": content_type}
    if isinstance(cache_control, str):
        result["Cache-Control"] = cache_control
    return result


class OpenAIChatClient:
    """Synchronous OpenAI Chat Completions transport with bounded responses."""

    def __init__(
        self,
        endpoint: str,
        *,
        api_key_provider: Callable[[], str | None] | None = None,
        require_api_key: bool = False,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        max_request_bytes: int = DEFAULT_MAX_REQUEST_BYTES,
        max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
        opener: Callable[..., Any] = urllib.request.urlopen,
    ) -> None:
        if not math.isfinite(timeout) or timeout <= 0 or max_request_bytes <= 0 or max_response_bytes <= 0:
            raise ValueError("timeout must be finite and all byte limits must be positive")
        self.endpoint = validate_chat_endpoint(endpoint)
        self.api_key_provider = api_key_provider
        self.require_api_key = require_api_key
        self.timeout = timeout
        self.max_request_bytes = max_request_bytes
        self.max_response_bytes = max_response_bytes
        self._opener = opener

    def complete(self, payload: dict[str, Any]) -> UpstreamResponse:
        if not isinstance(payload, dict):
            raise TypeError("Chat Completions payload must be an object")
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if len(raw) > self.max_request_bytes:
            return UpstreamResponse(
                413,
                {"Content-Type": "application/json"},
                b'{"error":{"message":"Request body exceeds provider client limit"}}',
            )

        headers = {
            "Content-Type": "application/json",
            "Accept": "text/event-stream" if payload.get("stream") is True else "application/json",
            "User-Agent": "termoose-router/0.1",
        }
        if self.api_key_provider is not None:
            try:
                api_key = self.api_key_provider()
            except Exception as exc:
                raise ProviderTransportError("provider credential lookup failed") from exc
            if api_key is not None:
                if not isinstance(api_key, str):
                    raise ProviderTransportError("provider credential provider returned an invalid value")
                api_key = api_key.strip()
                if api_key:
                    headers["Authorization"] = "Bearer " + api_key
        if self.require_api_key and "Authorization" not in headers:
            raise ProviderTransportError("provider credential is not configured")

        request = urllib.request.Request(
            self.endpoint,
            data=raw,
            headers=headers,
            method="POST",
        )
        response = None
        try:
            response = self._opener(request, timeout=self.timeout)
            body = response.read(self.max_response_bytes + 1)
            status = response.getcode()
            response_headers = _response_headers(response)
        except urllib.error.HTTPError as exc:
            try:
                body = exc.read(self.max_response_bytes + 1)
                status = exc.code
                response_headers = _response_headers(exc)
            finally:
                exc.close()
        except Exception as exc:
            raise ProviderTransportError("provider HTTP request failed") from exc
        finally:
            if response is not None:
                close = getattr(response, "close", None)
                if callable(close):
                    close()

        if not isinstance(body, bytes):
            raise ProviderTransportError("provider returned a non-byte response body")
        if len(body) > self.max_response_bytes:
            return UpstreamResponse(
                502,
                {"Content-Type": "application/json"},
                b'{"error":{"message":"Provider response exceeds configured limit"}}',
            )
        return UpstreamResponse(status, response_headers, body)

    def health(self, timeout: float = 2.0) -> bool:
        health_url = self.endpoint.rsplit("/v1/chat/completions", 1)[0] + "/health"
        request = urllib.request.Request(health_url, method="GET")
        response = None
        try:
            response = self._opener(request, timeout=timeout)
            return 200 <= response.getcode() < 300
        except Exception:
            return False
        finally:
            if response is not None:
                close = getattr(response, "close", None)
                if callable(close):
                    close()


class LocalBackendManager:
    """Route-to-client adapter; process lifecycle is delegated to ensure_callback."""

    def __init__(
        self,
        clients: dict[str, OpenAIChatClient] | None = None,
        ensure_callback: Callable[[str], bool] | None = None,
    ) -> None:
        self.clients = clients or {
            route: OpenAIChatClient(endpoint)
            for route, endpoint in DEFAULT_LOCAL_ENDPOINTS.items()
        }
        self.ensure_callback = ensure_callback

    def ensure(self, route: str) -> bool:
        client = self.clients.get(route)
        if client is None:
            return False
        if self.ensure_callback is not None:
            try:
                if not self.ensure_callback(route):
                    return False
            except Exception:
                return False
        return client.health()

    def dispatch(self, route: str, payload: dict[str, Any]) -> UpstreamResponse:
        client = self.clients.get(route)
        if client is None:
            return UpstreamResponse(
                503,
                {"Content-Type": "application/json"},
                b'{"error":{"message":"Unknown local route"}}',
            )
        return client.complete(payload)


class GroqChatDispatcher:
    """Callable cloud dispatcher; credential lookup is supplied by the caller."""

    def __init__(
        self,
        api_key_provider: Callable[[], str | None],
        endpoint: str = GROQ_CHAT_COMPLETIONS_ENDPOINT,
        timeout: float = 300.0,
        opener: Callable[..., Any] = urllib.request.urlopen,
    ) -> None:
        self.client = OpenAIChatClient(
            endpoint,
            api_key_provider=api_key_provider,
            require_api_key=True,
            timeout=timeout,
            opener=opener,
        )

    def __call__(self, payload: dict[str, Any]) -> UpstreamResponse:
        return self.client.complete(payload)
