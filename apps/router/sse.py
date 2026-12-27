"""Buffered SSE inspection wired into the maintained HTTP response boundary.

The guard buffers a bounded OpenAI-compatible stream, reconstructs fragmented
tool-call arguments, and only then releases the original bytes. The HTTP
adapter invokes it before returning a successful streaming response. This
trades time-to-first-token for a complete inspection point.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from .policy import DangerousToolCall, inspect_tool_calls


DEFAULT_MAX_SSE_BYTES = 8 * 1024 * 1024
BLOCKED_MESSAGE = (
    "[Router] Comando potenzialmente distruttivo bloccato e non inoltrato. "
    "È necessaria una conferma esplicita legata al comando esatto."
)


@dataclass(frozen=True)
class SSEGuardResult:
    blocked: bool
    body: bytes
    findings: tuple[DangerousToolCall, ...]


class SSEGuardError(ValueError):
    """Raised when an upstream SSE body exceeds limits or is malformed."""


def _blocked_stream(metadata: dict[str, Any]) -> bytes:
    completion_id = metadata.get("id")
    if not isinstance(completion_id, str):
        completion_id = "termoose-blocked"
    created = metadata.get("created")
    if not isinstance(created, int):
        created = 0
    model = metadata.get("model")
    if not isinstance(model, str):
        model = "kai-router"

    first = {
        "id": completion_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [{
            "index": 0,
            "delta": {"role": "assistant", "content": BLOCKED_MESSAGE},
            "finish_reason": None,
        }],
    }
    final = {
        "id": completion_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
    }
    return (
        b"data: " + json.dumps(first, ensure_ascii=False).encode("utf-8") + b"\n\n"
        + b"data: " + json.dumps(final, ensure_ascii=False).encode("utf-8") + b"\n\n"
        + b"data: [DONE]\n\n"
    )


def guard_sse_body(
    raw: bytes,
    max_bytes: int = DEFAULT_MAX_SSE_BYTES,
) -> SSEGuardResult:
    """Inspect a complete bounded OpenAI SSE body before allowing it downstream."""
    if not isinstance(raw, bytes):
        raise TypeError("raw SSE body must be bytes")
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive")
    if len(raw) > max_bytes:
        raise SSEGuardError("upstream SSE body exceeds configured limit")

    metadata: dict[str, Any] = {}
    calls: dict[tuple[int, int], dict[str, str]] = {}
    data_lines: list[str] = []

    def consume_event(lines: list[str]) -> None:
        if not lines:
            return
        data = "\n".join(lines)
        if data == "[DONE]":
            return
        try:
            event = json.loads(data)
        except json.JSONDecodeError as exc:
            raise SSEGuardError("upstream SSE contains invalid JSON data") from exc
        if not isinstance(event, dict):
            raise SSEGuardError("upstream SSE event must be a JSON object")
        for key in ("id", "created", "model"):
            if key in event and key not in metadata:
                metadata[key] = event[key]
        choices = event.get("choices", [])
        if not isinstance(choices, list):
            raise SSEGuardError("upstream SSE choices must be an array")
        for choice in choices:
            if not isinstance(choice, dict):
                raise SSEGuardError("upstream SSE choice must be an object")
            choice_index = choice.get("index", 0)
            if not isinstance(choice_index, int):
                choice_index = 0
            delta = choice.get("delta") or {}
            if not isinstance(delta, dict):
                continue
            tool_calls = delta.get("tool_calls") or []
            if not isinstance(tool_calls, list):
                raise SSEGuardError("upstream SSE tool_calls must be an array")
            for position, call in enumerate(tool_calls):
                if not isinstance(call, dict):
                    raise SSEGuardError("upstream SSE tool call must be an object")
                call_index = call.get("index", position)
                if not isinstance(call_index, int):
                    raise SSEGuardError("upstream SSE tool call index must be an integer")
                entry = calls.setdefault((choice_index, call_index), {"name": "", "arguments": ""})
                function = call.get("function") or {}
                if not isinstance(function, dict):
                    raise SSEGuardError("upstream SSE tool function must be an object")
                name_part = function.get("name")
                args_part = function.get("arguments")
                if name_part is not None and not isinstance(name_part, str):
                    raise SSEGuardError("upstream SSE tool function name fragment must be a string")
                if args_part is not None and not isinstance(args_part, str):
                    raise SSEGuardError("upstream SSE tool arguments fragment must be a string")
                if isinstance(name_part, str):
                    entry["name"] += name_part
                if isinstance(args_part, str):
                    entry["arguments"] += args_part

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SSEGuardError("upstream SSE must be UTF-8") from exc

    for line in text.splitlines():
        if line.startswith(":") or not line:
            if not line and data_lines:
                consume_event(data_lines)
                data_lines = []
            continue
        if line.startswith("data:"):
            value = line[5:]
            if value.startswith(" "):
                value = value[1:]
            data_lines.append(value)
    if data_lines:
        consume_event(data_lines)

    if any(not item["name"] or not item["arguments"] for item in calls.values()):
        raise SSEGuardError("upstream SSE contains an incomplete tool call")

    reconstructed = [
        {
            "id": f"stream-{choice_index}-{call_index}",
            "function": {
                "name": item["name"],
                "arguments": item["arguments"],
            },
        }
        for (choice_index, call_index), item in sorted(calls.items())
    ]
    findings = tuple(inspect_tool_calls(reconstructed))
    if findings:
        return SSEGuardResult(True, _blocked_stream(metadata), findings)
    return SSEGuardResult(False, raw, ())
