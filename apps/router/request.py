"""Bounded parsing and minimal validation for OpenAI Chat Completions requests.

The helpers are transport-independent and use only the Python standard library.
They deliberately preserve unknown request fields for upstream compatibility.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any, BinaryIO


DEFAULT_MAX_BODY_BYTES = 1_048_576
MAX_MESSAGES = 256
MAX_TOOLS = 128
_ALLOWED_ROLES = frozenset({"system", "developer", "user", "assistant", "tool"})


def _reject_duplicate_object_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate object names at every nesting level."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object member")
        result[key] = value
    return result


def _reject_non_finite_constant(value: str) -> None:
    """Reject Python json's non-standard NaN and Infinity extensions."""
    raise ValueError("non-standard JSON numeric constant")


def _parse_finite_float(value: str) -> float:
    """Reject valid JSON exponents that overflow Python's finite float range."""
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("JSON number is outside the supported finite range")
    return number


@dataclass(frozen=True)
class RequestValidationError(Exception):
    status: int
    code: str
    message: str

    def __str__(self) -> str:
        return self.message


def read_json_body(
    stream: BinaryIO,
    content_length: str | int | None,
    max_bytes: int = DEFAULT_MAX_BODY_BYTES,
) -> dict[str, Any]:
    """Read one bounded Content-Length body and parse strict JSON object data."""
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive")
    if content_length is None:
        raise RequestValidationError(411, "CONTENT_LENGTH_REQUIRED", "Content-Length is required")
    try:
        if isinstance(content_length, str):
            if not content_length or not content_length.isascii() or not content_length.isdecimal():
                raise ValueError
            length = int(content_length)
        elif type(content_length) is int:
            length = content_length
        else:
            raise TypeError
    except (TypeError, ValueError):
        raise RequestValidationError(
            400,
            "INVALID_CONTENT_LENGTH",
            "Content-Length must be a decimal integer",
        )
    if length < 0:
        raise RequestValidationError(400, "INVALID_CONTENT_LENGTH", "Content-Length cannot be negative")
    if length > max_bytes:
        raise RequestValidationError(413, "REQUEST_TOO_LARGE", "Request body exceeds configured limit")

    raw = stream.read(length)
    if len(raw) != length:
        raise RequestValidationError(400, "INCOMPLETE_REQUEST_BODY", "Request body is shorter than Content-Length")
    try:
        payload = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_object_keys,
            parse_constant=_reject_non_finite_constant,
            parse_float=_parse_finite_float,
        )
    except UnicodeDecodeError:
        raise RequestValidationError(400, "INVALID_UTF8", "Request body must be UTF-8")
    except (ValueError, RecursionError):
        # The standard parser accepts duplicate names and non-finite constants
        # by default, and can raise RecursionError on deeply nested input.
        # Treat all of these as invalid client JSON at the HTTP boundary.
        raise RequestValidationError(400, "INVALID_JSON", "Request body must contain valid JSON")
    if not isinstance(payload, dict):
        raise RequestValidationError(400, "INVALID_REQUEST", "Request body must be a JSON object")
    return payload


def validate_chat_completion_request(
    payload: dict[str, Any],
    max_messages: int = MAX_MESSAGES,
    max_tools: int = MAX_TOOLS,
) -> dict[str, Any]:
    """Validate only the envelope required by the router; preserve other fields."""
    if not isinstance(payload, dict):
        raise RequestValidationError(400, "INVALID_REQUEST", "Request body must be a JSON object")

    messages = payload.get("messages")
    if not isinstance(messages, list) or not messages:
        raise RequestValidationError(400, "INVALID_MESSAGES", "messages must be a non-empty array")
    if len(messages) > max_messages:
        raise RequestValidationError(413, "TOO_MANY_MESSAGES", "Request contains too many messages")

    for index, message in enumerate(messages):
        if not isinstance(message, dict):
            raise RequestValidationError(400, "INVALID_MESSAGE", f"messages[{index}] must be an object")
        role = message.get("role")
        if not isinstance(role, str) or role not in _ALLOWED_ROLES:
            raise RequestValidationError(400, "INVALID_MESSAGE_ROLE", f"messages[{index}].role is unsupported")
        if "content" in message and message["content"] is not None and not isinstance(message["content"], (str, list)):
            raise RequestValidationError(400, "INVALID_MESSAGE_CONTENT", f"messages[{index}].content must be a string, array or null")
        if "tool_calls" in message and not isinstance(message["tool_calls"], list):
            raise RequestValidationError(400, "INVALID_TOOL_CALLS", f"messages[{index}].tool_calls must be an array")

    if "tools" in payload:
        tools = payload["tools"]
        if not isinstance(tools, list):
            raise RequestValidationError(400, "INVALID_TOOLS", "tools must be an array")
        if len(tools) > max_tools:
            raise RequestValidationError(413, "TOO_MANY_TOOLS", "Request contains too many tool definitions")
        for index, tool in enumerate(tools):
            if not isinstance(tool, dict) or not isinstance(tool.get("function"), dict):
                raise RequestValidationError(400, "INVALID_TOOL", f"tools[{index}] must contain a function object")
            if not isinstance(tool["function"].get("name"), str) or not tool["function"]["name"]:
                raise RequestValidationError(400, "INVALID_TOOL", f"tools[{index}].function.name is required")

    if "stream" in payload and not isinstance(payload["stream"], bool):
        raise RequestValidationError(400, "INVALID_STREAM_FLAG", "stream must be a boolean")
    if "model" in payload and not isinstance(payload["model"], str):
        raise RequestValidationError(400, "INVALID_MODEL", "model must be a string")
    return payload
