"""Pure routing planner derived from the audited Goose router behavior.

No classifier, backend, cloud provider or process is called here. The caller
supplies a classifier result and the timestamp of the last agentic request.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable


DEFAULT_ROUTE = "chat"
AGENT_ROUTE = "coding"
CLOUD_ROUTE = "cloud"
KNOWN_LOCAL_ROUTES = frozenset({"agenda", "coding", "chat"})
CLOUD_MAIN_TOOL = "subagent__execute_task"
UTILITY_PREFIXES = ("Here are the first few user messages",)
ROUTE_CONFIDENCE_THRESHOLD = 0.35
AGENT_STICKY_SECONDS = 300.0


@dataclass(frozen=True)
class RouteDecision:
    route: str
    reason: str
    agentic: bool
    main_agent: bool
    utility: bool
    intent: str | None
    confidence: float | None


def last_user_text(messages: Any) -> str:
    """Extract the latest user text while tolerating multimodal content parts."""
    if not isinstance(messages, list):
        return ""
    for message in reversed(messages):
        if not isinstance(message, dict) or message.get("role") != "user":
            continue
        content = message.get("content", "")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = [
                item.get("text", "")
                for item in content
                if isinstance(item, dict) and isinstance(item.get("text"), str)
            ]
            return " ".join(parts)
        return ""
    return ""


def _tool_names(tools: Any) -> set[str]:
    if not isinstance(tools, list):
        return set()
    names: set[str] = set()
    for tool in tools:
        if not isinstance(tool, dict):
            continue
        function = tool.get("function")
        if isinstance(function, dict) and isinstance(function.get("name"), str):
            names.add(function["name"])
    return names


def plan_route(
    messages: Any,
    tools: Any = None,
    *,
    classifier_choice: str | None = None,
    classifier_confidence: float | None = None,
    cloud_enabled: bool = False,
    last_agent_at: float | None = None,
    now: float = 0.0,
) -> RouteDecision:
    """Choose cloud, agentic local, sticky utility or classifier-selected route."""
    text = last_user_text(messages)
    names = _tool_names(tools)
    agentic = bool(tools) or (
        isinstance(messages, list)
        and bool(messages)
        and isinstance(messages[-1], dict)
        and messages[-1].get("role") == "tool"
    )
    main_agent = CLOUD_MAIN_TOOL in names

    if agentic and main_agent and cloud_enabled:
        return RouteDecision(CLOUD_ROUTE, "cloud_main_agent", True, True, False, None, None)
    if agentic:
        return RouteDecision(AGENT_ROUTE, "agentic_local", True, main_agent, False, None, None)

    utility = any(text.lstrip().startswith(prefix) for prefix in UTILITY_PREFIXES)
    if utility:
        return RouteDecision(AGENT_ROUTE, "utility_prefix", False, False, True, None, None)

    if last_agent_at is not None:
        elapsed = now - last_agent_at
        if 0 <= elapsed < AGENT_STICKY_SECONDS:
            return RouteDecision(AGENT_ROUTE, "agent_sticky_window", False, False, False, None, None)

    confidence_valid = (
        isinstance(classifier_confidence, (int, float))
        and not isinstance(classifier_confidence, bool)
        and 0.0 <= float(classifier_confidence) <= 1.0
    )
    intent = classifier_choice if isinstance(classifier_choice, str) else None
    confidence = float(classifier_confidence) if confidence_valid else None

    if intent in KNOWN_LOCAL_ROUTES and confidence is not None and confidence >= ROUTE_CONFIDENCE_THRESHOLD:
        return RouteDecision(intent, "classifier_confident", False, False, False, intent, confidence)

    reason = "classifier_low_confidence"
    if intent is None or confidence is None:
        reason = "classifier_unavailable"
    elif intent not in KNOWN_LOCAL_ROUTES:
        reason = "classifier_unknown_route"
    return RouteDecision(DEFAULT_ROUTE, reason, False, False, False, intent, confidence)
