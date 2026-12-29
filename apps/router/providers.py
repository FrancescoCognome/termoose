"""OpenAI-compatible HTTP transports and local backend manager.

No credentials are read from disk or environment here. Callers inject a
secret provider; process start/stop behavior is injected separately.
"""
from __future__ import annotations

import ipaddress
import json
import math
import re
import threading
import time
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


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects so local transports cannot escape their loopback target."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def build_local_opener() -> urllib.request.OpenerDirector:
    """Build a direct local opener: no environment proxy and no redirects."""
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _NoRedirectHandler(),
    )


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


def validate_local_chat_endpoint(endpoint: str) -> str:
    """Validate a local backend URL and require a literal loopback host."""
    normalized = validate_chat_endpoint(endpoint)
    hostname = urllib.parse.urlparse(normalized).hostname
    if hostname is None:
        raise ValueError("local provider endpoints must use loopback")
    hostname = hostname.lower()
    loopback = hostname == "localhost"
    try:
        loopback = loopback or ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        pass
    if not loopback:
        raise ValueError("local provider endpoints must use loopback")
    return normalized


def _response_headers(response: Any) -> dict[str, str]:
    headers = getattr(response, "headers", {})
    content_type = headers.get("Content-Type", "application/json")
    cache_control = headers.get("Cache-Control")
    result = {"Content-Type": content_type}
    if isinstance(cache_control, str):
        result["Cache-Control"] = cache_control
    for source, target in (
        ("X-RateLimit-Remaining-Tokens", "X-RateLimit-Remaining-Tokens"),
        ("Retry-After", "Retry-After"),
    ):
        value = next((v for k, v in headers.items() if k.lower() == source.lower()), None)
        if isinstance(value, str):
            result[target] = value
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
        if clients:
            self.clients = clients
        else:
            local_opener = build_local_opener().open
            self.clients = {
                route: OpenAIChatClient(endpoint, opener=local_opener)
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


class TokenBudget:
    """Thread-safe approximate TPM budget with time-based replenishment."""

    def __init__(
        self,
        limit: int = 8000,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        if limit <= 0:
            raise ValueError("token-per-minute limit must be positive")
        self.limit = limit
        self.clock = clock
        self.sleeper = sleeper
        self._remaining: float | None = None
        self._updated_at = clock()
        self._lock = threading.Lock()

    def update_remaining(self, remaining: float) -> None:
        if not isinstance(remaining, (int, float)) or isinstance(remaining, bool) or not math.isfinite(remaining):
            return
        with self._lock:
            self._remaining = min(float(self.limit), max(0.0, float(remaining)))
            self._updated_at = self.clock()

    def reserve(self, tokens: int) -> None:
        if tokens < 0:
            raise ValueError("token reservation cannot be negative")
        if tokens > self.limit:
            raise ProviderTransportError("estimated request exceeds the configured TPM budget")
        while True:
            now = self.clock()
            with self._lock:
                if self._remaining is None:
                    return
                elapsed = max(0.0, now - self._updated_at)
                self._remaining = min(
                    float(self.limit),
                    self._remaining + elapsed * self.limit / 60.0,
                )
                self._updated_at = now
                if self._remaining >= tokens:
                    self._remaining -= tokens
                    return
                wait_seconds = (tokens - self._remaining) * 60.0 / self.limit + 0.1
            self.sleeper(wait_seconds)


def estimate_groq_tokens(payload: dict[str, Any]) -> int:
    serialized = json.dumps(payload, ensure_ascii=False)
    prompt_estimate = int(len(serialized) / 3.3) + 300
    requested_output = payload.get("max_tokens") or payload.get("max_completion_tokens") or 0
    if isinstance(requested_output, bool) or not isinstance(requested_output, (int, float)):
        requested_output = 0
    return prompt_estimate + min(max(int(requested_output), 0), 600)


def _header_value(headers: dict[str, str], name: str) -> str | None:
    return next((value for key, value in headers.items() if key.lower() == name.lower()), None)


def _retry_after_seconds(response: UpstreamResponse) -> float:
    header = _header_value(response.headers, "Retry-After")
    if header:
        try:
            return max(0.0, float(header))
        except ValueError:
            pass
    try:
        text = response.body.decode("utf-8", errors="ignore")
    except Exception:
        text = ""
    match = re.search(r"try again in\s+([0-9]+(?:\.[0-9]+)?)\s*s", text, re.I)
    return float(match.group(1)) + 1.0 if match else 15.0


class GroqChatDispatcher:
    """Callable cloud dispatcher with TPM reservation and bounded 429 retries."""

    def __init__(
        self,
        api_key_provider: Callable[[], str | None],
        endpoint: str = GROQ_CHAT_COMPLETIONS_ENDPOINT,
        timeout: float = 300.0,
        opener: Callable[..., Any] = urllib.request.urlopen,
        *,
        tpm_limit: int = 8000,
        retry_count: int = 4,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        if retry_count < 1:
            raise ValueError("retry_count must be at least one")
        self.client = OpenAIChatClient(
            endpoint,
            api_key_provider=api_key_provider,
            require_api_key=True,
            timeout=timeout,
            opener=opener,
        )
        self.retry_count = retry_count
        self.sleeper = sleeper
        self.budget = TokenBudget(tpm_limit, clock=clock, sleeper=sleeper)

    def __call__(self, payload: dict[str, Any]) -> UpstreamResponse:
        reservation = estimate_groq_tokens(payload)
        for attempt in range(self.retry_count):
            self.budget.reserve(reservation)
            response = self.client.complete(payload)
            remaining = _header_value(response.headers, "X-RateLimit-Remaining-Tokens")
            if remaining is not None:
                try:
                    self.budget.update_remaining(float(remaining))
                except ValueError:
                    pass
            if response.status != 429 or attempt + 1 >= self.retry_count:
                return response
            self.budget.update_remaining(0.0)
            self.sleeper(_retry_after_seconds(response))
        raise ProviderTransportError("Groq retry loop ended unexpectedly")
