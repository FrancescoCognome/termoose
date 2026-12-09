"""Strict, read-only protocol contract for an optional Android bridge transport.

This module deliberately contains no Android, shell, subprocess or network
transport. Production transport work belongs in a separately reviewed adapter.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
import secrets
import time
import uuid
from typing import Any, Protocol


PROTOCOL_VERSION = 1
DEFAULT_TIMEOUT_SECONDS = 10.0
MAX_TIMEOUT_SECONDS = 10.0
DEFAULT_TTL_SECONDS = 30
MAX_REQUEST_BYTES = 1024
MAX_RESPONSE_BYTES = 4096
_ALLOWED_OPERATIONS = frozenset({"status", "isolated_probe"})


class AndroidBridgeError(RuntimeError):
    """Base class for bounded Android bridge failures."""


class AndroidBridgeProtocolError(AndroidBridgeError):
    """The peer response does not satisfy the versioned protocol."""


class AndroidBridgeTransportError(AndroidBridgeError):
    """The injected transport failed or returned an unsupported value."""


class AndroidBridgeTimeoutError(AndroidBridgeError):
    """The transport did not complete within its declared timeout."""


class AndroidBridgeRemoteError(AndroidBridgeError):
    """The peer explicitly rejected the read-only request."""


class AndroidBridgeTransport(Protocol):
    """Injected transport contract; implementations must enforce timeout."""

    def exchange(self, request: bytes, *, timeout_seconds: float) -> bytes:
        """Exchange one bounded request and return one bounded response."""
        ...


@dataclass(frozen=True, slots=True)
class AndroidBridgeResult:
    operation: str
    bridge_state: str | None = None
    host_uid: int | None = None
    isolated_uid: int | None = None
    isolated_pid: int | None = None
    service_protocol_version: int | None = None


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise AndroidBridgeProtocolError("duplicate JSON object key")
        result[key] = value
    return result


def _decode_object(payload: bytes, *, maximum: int) -> dict[str, Any]:
    if type(payload) is not bytes:
        raise AndroidBridgeTransportError("transport must return bytes")
    if len(payload) > maximum:
        raise AndroidBridgeProtocolError("bridge message exceeds the size limit")
    try:
        value = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_object)
    except AndroidBridgeProtocolError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AndroidBridgeProtocolError("bridge message is not valid UTF-8 JSON") from exc
    if not isinstance(value, dict):
        raise AndroidBridgeProtocolError("bridge message must be a JSON object")
    return value


def _encode_request(value: dict[str, Any]) -> bytes:
    payload = json.dumps(
        value, ensure_ascii=True, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    if len(payload) > MAX_REQUEST_BYTES:
        raise AndroidBridgeProtocolError("bridge request exceeds the size limit")
    return payload


def _exact_keys(value: dict[str, Any], expected: set[str], label: str) -> None:
    if set(value) != expected:
        raise AndroidBridgeProtocolError(f"{label} has missing or unknown fields")


class AndroidBridgeClient:
    """Issue only bounded status and isolated-process metadata requests."""

    def __init__(
        self,
        transport: AndroidBridgeTransport,
        *,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
        host_uid: int | None = None,
    ) -> None:
        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
                or not 0 < timeout_seconds <= MAX_TIMEOUT_SECONDS):
            raise ValueError("timeout_seconds must be in the range (0, 10]")
        if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= DEFAULT_TTL_SECONDS:
            raise ValueError("ttl_seconds must be an integer in the range 1..30")
        if not callable(getattr(transport, "exchange", None)):
            raise TypeError("transport must implement exchange(request, timeout_seconds=...)")
        if host_uid is None:
            if not hasattr(os, "getuid"):
                raise ValueError("current host UID is unavailable")
            host_uid = os.getuid()
        if type(host_uid) is not int or host_uid < 0:
            raise ValueError("host_uid must be a non-negative integer")
        self._transport = transport
        self._timeout_seconds = float(timeout_seconds)
        self._ttl_seconds = ttl_seconds
        self._host_uid = host_uid

    def request(self, operation: str) -> AndroidBridgeResult:
        """Perform one allowlisted read-only request; never accepts task data."""
        if not isinstance(operation, str) or operation not in _ALLOWED_OPERATIONS:
            raise AndroidBridgeProtocolError("operation is not allowlisted")

        now = int(time.time())
        expires_at = now + self._ttl_seconds
        request_id = uuid.uuid4().hex
        nonce = secrets.token_hex(32)
        request = {
            "protocol_version": PROTOCOL_VERSION,
            "request_id": request_id,
            "nonce": nonce,
            "operation": operation,
            "expires_at": expires_at,
        }
        encoded = _encode_request(request)

        try:
            response_bytes = self._transport.exchange(
                encoded, timeout_seconds=self._timeout_seconds
            )
        except TimeoutError as exc:
            raise AndroidBridgeTimeoutError("Android bridge request timed out") from exc
        except AndroidBridgeError:
            raise
        except Exception as exc:
            raise AndroidBridgeTransportError("Android bridge transport failed") from exc

        if int(time.time()) >= expires_at:
            raise AndroidBridgeTimeoutError("Android bridge response arrived after request expiry")

        response = _decode_object(response_bytes, maximum=MAX_RESPONSE_BYTES)
        _exact_keys(
            response,
            {"protocol_version", "request_id", "nonce", "status", "result"},
            "response",
        )
        if type(response["protocol_version"]) is not int or response["protocol_version"] != PROTOCOL_VERSION:
            raise AndroidBridgeProtocolError("unsupported bridge protocol version")
        if response["request_id"] != request_id or not isinstance(response["request_id"], str):
            raise AndroidBridgeProtocolError("bridge response request ID mismatch")
        if response["nonce"] != nonce or not isinstance(response["nonce"], str):
            raise AndroidBridgeProtocolError("bridge response nonce mismatch")
        if response["status"] == "error":
            raise AndroidBridgeRemoteError("Android bridge rejected the request")
        if response["status"] != "ok":
            raise AndroidBridgeProtocolError("invalid bridge response status")
        result = response["result"]
        if not isinstance(result, dict):
            raise AndroidBridgeProtocolError("bridge result must be a JSON object")

        if operation == "status":
            _exact_keys(result, {"bridge_state"}, "status result")
            if result["bridge_state"] != "ready":
                raise AndroidBridgeRemoteError("Android bridge is not ready")
            return AndroidBridgeResult(operation=operation, bridge_state="ready")

        _exact_keys(
            result,
            {"isolated_uid", "isolated_pid", "service_protocol_version"},
            "isolated probe result",
        )
        isolated_uid = result["isolated_uid"]
        isolated_pid = result["isolated_pid"]
        service_version = result["service_protocol_version"]
        if (type(isolated_uid) is not int or isolated_uid <= 0
                or type(isolated_pid) is not int or isolated_pid <= 0
                or type(service_version) is not int or service_version != PROTOCOL_VERSION):
            raise AndroidBridgeProtocolError("isolated process identity is invalid")
        if self._host_uid == isolated_uid:
            raise AndroidBridgeProtocolError("isolated process UID is not distinct")
        return AndroidBridgeResult(
            operation=operation,
            host_uid=self._host_uid,
            isolated_uid=isolated_uid,
            isolated_pid=isolated_pid,
            service_protocol_version=service_version,
        )
