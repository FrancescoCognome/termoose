"""OpenAI Chat Completions response validation and tool-call safety guard."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from .policy import DangerousToolCall, inspect_tool_calls


BLOCKED_RESPONSE_MESSAGE = (
    "[Router] Comando potenzialmente distruttivo bloccato e non inoltrato. "
    "È necessaria una conferma esplicita legata al comando esatto."
)


class ChatResponseGuardError(ValueError):
    """Raised when an upstream non-streaming response is malformed."""


@dataclass(frozen=True)
class ChatResponseGuardResult:
    blocked: bool
    body: bytes
    findings: tuple[DangerousToolCall, ...]


def guard_chat_completion_response(raw: bytes) -> ChatResponseGuardResult:
    """Validate a JSON completion and remove dangerous tool calls before release."""
    if not isinstance(raw, bytes):
        raise TypeError("raw response must be bytes")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ChatResponseGuardError("upstream completion is not valid UTF-8 JSON") from exc
    if not isinstance(payload, dict):
        raise ChatResponseGuardError("upstream completion must be a JSON object")

    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ChatResponseGuardError("upstream completion must contain choices")

    findings: list[DangerousToolCall] = []
    for choice_index, choice in enumerate(choices):
        if not isinstance(choice, dict):
            raise ChatResponseGuardError("upstream completion choice must be an object")
        message = choice.get("message") or {}
        if not isinstance(message, dict):
            raise ChatResponseGuardError("upstream completion message must be an object")
        tool_calls = message.get("tool_calls") or []
        if not isinstance(tool_calls, list):
            raise ChatResponseGuardError("upstream completion tool_calls must be an array")
        for tool_call in tool_calls:
            if not isinstance(tool_call, dict) or not isinstance(tool_call.get("function"), dict):
                raise ChatResponseGuardError("upstream completion contains a malformed tool call")
            function = tool_call["function"]
            if not isinstance(function.get("name"), str) or not function["name"]:
                raise ChatResponseGuardError("upstream completion tool call has no function name")
            if not isinstance(function.get("arguments"), str):
                raise ChatResponseGuardError("upstream completion tool call arguments must be a string")
        for finding in inspect_tool_calls(tool_calls):
            findings.append(DangerousToolCall(
                index=choice_index * 1000 + finding.index,
                tool_name=finding.tool_name,
                reasons=finding.reasons,
            ))

    if not findings:
        return ChatResponseGuardResult(False, raw, ())

    for choice in choices:
        message = choice.get("message")
        if isinstance(message, dict):
            message.pop("tool_calls", None)
            message["content"] = BLOCKED_RESPONSE_MESSAGE
            choice["finish_reason"] = "stop"

    return ChatResponseGuardResult(
        True,
        json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        tuple(findings),
    )
