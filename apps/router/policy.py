"""Fail-closed tool filtering and destructive-command detection.

This module is deliberately side-effect free. It does not execute commands,
authorize them, or provide a sandbox. Callers must enforce its decisions
before forwarding tool calls to a model or executor.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Iterable


# These patterns cover the destructive command families documented in the
# 2026-11-26 router audit. They are conservative heuristics, not a shell parser.
_DANGEROUS_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("recursive_or_force_remove", re.compile(
        r"\brm\s+(?:-[^\s;&|]*[rf][^\s;&|]*|--(?:recursive|force)\b)", re.I
    )),
    ("filesystem_format", re.compile(r"\bmkfs(?:\.[a-z0-9_-]+)?\b", re.I)),
    ("raw_disk_write", re.compile(r"\bdd\b[^;&|\n]*\bif\s*=", re.I)),
    ("device_redirection", re.compile(
        r"(?:>|>>|1>|1>>|2>)\s*/dev/(?:sd[a-z][0-9]*|nvme[0-9]+n[0-9]+p?[0-9]*|mmcblk[0-9]+p?[0-9]*|block/[^\s]+)",
        re.I,
    )),
    ("recursive_permissive_chmod", re.compile(
        r"\bchmod\s+(?:-[^\s]*R|--recursive)\s+(?:0?[0-7]*7[0-7]*|a=rwx)\b", re.I
    )),
    ("fork_bomb", re.compile(r":\s*\(\s*\)\s*\{", re.I)),
    ("shutdown", re.compile(r"\bshutdown\b", re.I)),
    ("reboot", re.compile(r"\breboot\b", re.I)),
)


@dataclass(frozen=True)
class DangerousToolCall:
    index: int
    tool_name: str
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class ToolPolicyResult:
    tools: list[dict[str, Any]]
    removed_names: tuple[str, ...]
    allowed_names: tuple[str, ...]


def _tool_name(tool: Any) -> str | None:
    if not isinstance(tool, dict):
        return None
    function = tool.get("function")
    if not isinstance(function, dict):
        return None
    name = function.get("name")
    return name if isinstance(name, str) and name else None


def filter_tool_definitions(
    tools: Any,
    allowed_names: Iterable[str],
) -> ToolPolicyResult:
    """Return only well-formed tool definitions explicitly present in allowlist.

    An empty match is intentionally an empty tool list: never fail open to the
    original tools. The input list is not mutated.
    """
    allowed = frozenset(name for name in allowed_names if isinstance(name, str) and name)
    if not isinstance(tools, list):
        return ToolPolicyResult([], (), tuple(sorted(allowed)))

    kept: list[dict[str, Any]] = []
    removed: list[str] = []
    for item in tools:
        name = _tool_name(item)
        if name is not None and name in allowed:
            kept.append(item)
        else:
            removed.append(name or "<invalid-tool-definition>")
    return ToolPolicyResult(kept, tuple(removed), tuple(sorted(allowed)))


def apply_tool_policy(
    body: dict[str, Any],
    allowed_names: Iterable[str],
    intent_allowed_names: Iterable[str] | None = None,
) -> ToolPolicyResult:
    """Apply route and optional intent allowlists to a Chat Completions body.

    When an intent allowlist is supplied, the effective set is the
    intersection with the route allowlist. An empty intersection fails closed.
    """
    allowed = {name for name in allowed_names if isinstance(name, str) and name}
    if intent_allowed_names is not None:
        allowed.intersection_update(intent_allowed_names)
    if not isinstance(body, dict) or "tools" not in body:
        return ToolPolicyResult([], (), tuple(sorted(allowed)))

    result = filter_tool_definitions(body.get("tools"), allowed)
    body["tools"] = result.tools
    if not result.tools:
        # A forced tool choice may now refer to a removed tool. Disable calls.
        body["tool_choice"] = "none"
    elif isinstance(body.get("tool_choice"), dict):
        chosen = _tool_name(body["tool_choice"])
        if chosen is None or chosen not in result.allowed_names:
            body["tool_choice"] = "none"
    return result


class ToolArgumentInspectionError(ValueError):
    """Raised when tool arguments cannot be inspected within parser limits."""


def _string_values(value: Any) -> Iterable[str]:
    """Yield nested strings iteratively so JSON depth cannot exhaust Python recursion."""
    pending = [value]
    while pending:
        current = pending.pop()
        if isinstance(current, str):
            yield current
        elif isinstance(current, dict):
            pending.extend(reversed(tuple(current.values())))
        elif isinstance(current, list):
            pending.extend(reversed(current))


def _argument_strings(arguments: Any) -> Iterable[str]:
    """Yield raw and JSON-decoded string values from tool arguments."""
    if isinstance(arguments, str):
        yield arguments
        try:
            decoded = json.loads(arguments)
        except json.JSONDecodeError:
            return
        except RecursionError as exc:
            # A valid but excessively nested argument must not bypass inspection.
            raise ToolArgumentInspectionError(
                "tool arguments JSON exceeds the inspection parser depth"
            ) from exc
        yield from _string_values(decoded)
        return
    yield from _string_values(arguments)


def dangerous_reasons(command_text: str) -> tuple[str, ...]:
    """Return matching destructive-operation categories for tool arguments."""
    if not isinstance(command_text, str) or not command_text:
        return ()
    return tuple(
        category
        for category, pattern in _DANGEROUS_PATTERNS
        if pattern.search(command_text)
    )


def inspect_tool_calls(tool_calls: Any) -> list[DangerousToolCall]:
    """Inspect OpenAI-style tool calls; malformed calls are ignored here.

    The executor must separately validate tool-call shape and arguments. This
    helper only flags destructive command text in arguments.
    """
    if not isinstance(tool_calls, list):
        return []
    findings: list[DangerousToolCall] = []
    for index, call in enumerate(tool_calls):
        if not isinstance(call, dict):
            continue
        function = call.get("function")
        if not isinstance(function, dict):
            continue
        name = function.get("name")
        arguments = function.get("arguments")
        if not isinstance(name, str) or not isinstance(arguments, (str, dict, list)):
            continue
        texts = list(_argument_strings(arguments))
        reasons = tuple(sorted({r for text in texts for r in dangerous_reasons(text)}))
        if reasons:
            findings.append(DangerousToolCall(index, name, reasons))
    return findings
