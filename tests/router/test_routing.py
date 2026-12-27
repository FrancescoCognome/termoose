"""Offline tests for the pure router decision planner."""
from __future__ import annotations

import unittest

from apps.router.routing import plan_route


def user(text: str) -> list[dict]:
    return [{"role": "user", "content": text}]


def tool(name: str) -> dict:
    return {"type": "function", "function": {"name": name, "parameters": {"type": "object"}}}


class RoutingPlannerTests(unittest.TestCase):
    def test_confident_classifier_route_is_used(self) -> None:
        decision = plan_route(user("create an event"), classifier_choice="agenda", classifier_confidence=0.9)
        self.assertEqual(decision.route, "agenda")
        self.assertEqual(decision.reason, "classifier_confident")

    def test_low_confidence_defaults_to_chat(self) -> None:
        decision = plan_route(user("maybe"), classifier_choice="agenda", classifier_confidence=0.34)
        self.assertEqual(decision.route, "chat")
        self.assertEqual(decision.reason, "classifier_low_confidence")

    def test_unknown_classifier_route_defaults_to_chat(self) -> None:
        decision = plan_route(user("translate"), classifier_choice="traduzione", classifier_confidence=0.99)
        self.assertEqual(decision.route, "chat")
        self.assertEqual(decision.reason, "classifier_unknown_route")

    def test_classifier_unavailable_defaults_to_chat(self) -> None:
        decision = plan_route(user("hello"))
        self.assertEqual(decision.route, "chat")
        self.assertEqual(decision.reason, "classifier_unavailable")

    def test_any_tool_request_uses_local_agent_route(self) -> None:
        decision = plan_route(user("inspect"), tools=[tool("developer__shell")], cloud_enabled=True)
        self.assertEqual(decision.route, "coding")
        self.assertTrue(decision.agentic)
        self.assertFalse(decision.main_agent)

    def test_main_agent_uses_cloud_only_when_enabled(self) -> None:
        tools = [tool("dynamic_task__create_task"), tool("subagent__execute_task")]
        cloud = plan_route(user("delegate"), tools=tools, cloud_enabled=True)
        local = plan_route(user("delegate"), tools=tools, cloud_enabled=False)
        self.assertEqual(cloud.route, "cloud")
        self.assertEqual(cloud.reason, "cloud_main_agent")
        self.assertEqual(local.route, "coding")
        self.assertTrue(local.main_agent)

    def test_tool_message_continuation_is_agentic(self) -> None:
        decision = plan_route([{"role": "tool", "content": "result"}])
        self.assertEqual(decision.route, "coding")
        self.assertTrue(decision.agentic)

    def test_utility_prefix_and_sticky_window_use_agent_route(self) -> None:
        utility = plan_route(user("  Here are the first few user messages in this session"))
        sticky = plan_route(user("hello"), last_agent_at=100, now=250)
        expired = plan_route(user("hello"), last_agent_at=100, now=401, classifier_choice="chat", classifier_confidence=0.9)
        self.assertEqual(utility.reason, "utility_prefix")
        self.assertEqual(sticky.reason, "agent_sticky_window")
        self.assertEqual(expired.route, "chat")
        self.assertEqual(expired.reason, "classifier_confident")

    def test_last_user_text_handles_text_parts_and_missing_user(self) -> None:
        from apps.router.routing import last_user_text
        messages = [
            {"role": "user", "content": "older"},
            {"role": "user", "content": [{"type": "text", "text": "latest"}, {"type": "image"}]},
        ]
        self.assertEqual(last_user_text(messages), "latest")
        self.assertEqual(last_user_text([{"role": "assistant", "content": "x"}]), "")

    def test_invalid_confidence_is_not_trusted(self) -> None:
        for confidence in (-0.1, 1.1, float("nan"), True, "0.9"):
            with self.subTest(confidence=confidence):
                decision = plan_route(user("hello"), classifier_choice="agenda", classifier_confidence=confidence)
                self.assertEqual(decision.route, "chat")


if __name__ == "__main__":
    unittest.main()
