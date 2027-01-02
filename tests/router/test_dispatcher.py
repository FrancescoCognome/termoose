"""Offline composition tests for RouterDispatcher with fake dependencies."""
from __future__ import annotations

import copy
import json
import threading
import unittest

from apps.router.classifier import ClassifierError, ClassifierResult
from apps.router.dispatcher import RouterDispatcher
from apps.router.http import UpstreamResponse


def tool(name: str) -> dict:
    return {"type": "function", "function": {"name": name, "parameters": {"type": "object"}}}


def payload(text: str, tools=None) -> dict:
    value = {"messages": [{"role": "user", "content": text}]}
    if tools is not None:
        value["tools"] = tools
    return value


class FakeClassifier:
    def __init__(self, results=None, fail=False) -> None:
        self.results = list(results or [])
        self.fail = fail
        self.calls = []

    def classify(self, text):
        self.calls.append(text)
        if self.fail or not self.results:
            raise ClassifierError("unavailable")
        return self.results.pop(0)


class FakeBackends:
    def __init__(self, available=None) -> None:
        self.available = available or {"agenda": True, "coding": True, "chat": True}
        self.ensure_calls = []
        self.dispatch_calls = []

    def ensure(self, route):
        self.ensure_calls.append(route)
        return self.available.get(route, False)

    def dispatch(self, route, body):
        self.dispatch_calls.append((route, body))
        return UpstreamResponse(200, {"Content-Type": "application/json"}, b'{"choices":[{"message":{"role":"assistant","content":"ok"},"finish_reason":"stop"}]}')


class RouterDispatcherTests(unittest.TestCase):
    def setUp(self) -> None:
        self.clock = lambda: 1000.0
        self.backends = FakeBackends()

    def test_classifier_routes_agenda_and_wraps_json_plan(self) -> None:
        classifier = FakeClassifier([ClassifierResult("agenda", 0.9)])
        dispatcher = RouterDispatcher(classifier, self.backends, clock=self.clock)
        result = dispatcher(payload("domani alle 10 crea evento"))
        route, body = self.backends.dispatch_calls[0]
        self.assertEqual(route, "agenda")
        self.assertEqual(body["response_format"], {"type": "json_object"})
        self.assertEqual(body["temperature"], 0)
        self.assertGreaterEqual(body["max_tokens"], 1500)
        self.assertEqual(result.status, 200)

    def test_low_confidence_falls_back_to_chat(self) -> None:
        classifier = FakeClassifier([ClassifierResult("agenda", 0.2)])
        dispatcher = RouterDispatcher(classifier, self.backends, clock=self.clock)
        dispatcher(payload("maybe"))
        self.assertEqual(self.backends.dispatch_calls[0][0], "chat")

    def test_classifier_failure_defaults_to_chat(self) -> None:
        classifier = FakeClassifier(fail=True)
        dispatcher = RouterDispatcher(classifier, self.backends, clock=self.clock)
        dispatcher(payload("hello"))
        self.assertEqual(self.backends.dispatch_calls[0][0], "chat")

    def test_agentic_local_tools_are_filtered(self) -> None:
        classifier = FakeClassifier([ClassifierResult("coding", 0.9)])
        dispatcher = RouterDispatcher(classifier, self.backends, clock=self.clock)
        request = payload("inspect", [tool("developer__shell"), tool("unexpected__tool")])
        dispatcher(request)
        route, body = self.backends.dispatch_calls[0]
        self.assertEqual(route, "coding")
        self.assertEqual([x["function"]["name"] for x in body["tools"]], ["developer__shell"])
        self.assertEqual(len(classifier.calls), 1)
        self.assertEqual(body["messages"][0]["role"], "system")
        self.assertIn("agente esecutore", body["messages"][0]["content"])

    def test_subtask_agenda_intent_restricts_tools_to_shell(self) -> None:
        classifier = FakeClassifier([ClassifierResult("agenda", 0.95)])
        dispatcher = RouterDispatcher(classifier, self.backends, clock=self.clock)
        request = payload("aggiungi un task", [tool("developer__shell"), tool("developer__text_editor")])
        dispatcher(request)
        body = self.backends.dispatch_calls[0][1]
        self.assertEqual([x["function"]["name"] for x in body["tools"]], ["developer__shell"])

    def test_task_intent_cache_does_not_collide_on_shared_prefix(self) -> None:
        prefix = "x" * 300
        coding_text = prefix + " coding request"
        agenda_text = prefix + " agenda request"
        classifier = FakeClassifier([
            ClassifierResult("coding", 0.95),
            ClassifierResult("agenda", 0.95),
        ])
        dispatcher = RouterDispatcher(classifier, self.backends, clock=self.clock)
        tools = [tool("developer__shell"), tool("developer__text_editor")]

        dispatcher(payload(coding_text, tools))
        dispatcher(payload(agenda_text, tools))

        first_body = self.backends.dispatch_calls[0][1]
        second_body = self.backends.dispatch_calls[1][1]
        self.assertEqual(
            [item["function"]["name"] for item in first_body["tools"]],
            ["developer__shell", "developer__text_editor"],
        )
        self.assertEqual(
            [item["function"]["name"] for item in second_body["tools"]],
            ["developer__shell"],
        )
        self.assertEqual(classifier.calls, [coding_text, agenda_text])

        dispatcher(payload(agenda_text, tools))
        self.assertEqual(len(classifier.calls), 2)

    def test_task_intent_cache_key_handles_lone_surrogate_text(self) -> None:
        text = "malformed unicode \ud800"
        classifier = FakeClassifier(fail=True)
        dispatcher = RouterDispatcher(classifier, self.backends, clock=self.clock)

        self.assertIsNone(dispatcher._classify_task_intent(text))
        self.assertEqual(classifier.calls, [text])

    def test_failed_task_intent_keeps_normal_coding_allowlist(self) -> None:
        classifier = FakeClassifier(fail=True)
        dispatcher = RouterDispatcher(classifier, self.backends, clock=self.clock)
        request = payload("refactor file", [tool("developer__shell"), tool("developer__text_editor")])
        dispatcher(request)
        body = self.backends.dispatch_calls[0][1]
        self.assertEqual(len(body["tools"]), 2)

    def test_main_agent_uses_cloud_allowlist(self) -> None:
        classifier = FakeClassifier()
        seen = {}
        def cloud(body):
            seen["body"] = body
            return UpstreamResponse(200, {"Content-Type": "application/json"}, b'{"choices":[{"message":{"role":"assistant","content":"delegated"},"finish_reason":"stop"}]}')
        dispatcher = RouterDispatcher(
            classifier,
            self.backends,
            cloud_enabled=True,
            cloud_dispatcher=cloud,
            allow_unprotected_cloud_egress=True,
            clock=self.clock,
        )
        request = payload("delegate", [tool("dynamic_task__create_task"), tool("subagent__execute_task"), tool("developer__shell")])
        request["tool_choice"] = {"type": "function", "function": {"name": "developer__shell"}}
        result = dispatcher(request)
        self.assertEqual(result.status, 200)
        self.assertEqual([x["function"]["name"] for x in seen["body"]["tools"]], ["dynamic_task__create_task", "subagent__execute_task"])
        self.assertEqual(seen["body"]["model"], "openai/gpt-oss-120b")
        self.assertEqual(seen["body"]["max_tokens"], 2000)
        self.assertEqual(seen["body"]["tool_choice"], "none")

    def test_cloud_without_pii_gate_fails_closed_without_provider_call(self) -> None:
        calls = []

        def cloud(body):
            calls.append(body)
            return UpstreamResponse(200, {"Content-Type": "application/json"}, b"{}")

        dispatcher = RouterDispatcher(
            FakeClassifier(),
            self.backends,
            cloud_enabled=True,
            cloud_dispatcher=cloud,
            clock=self.clock,
        )
        result = dispatcher(payload("delegate", [tool("subagent__execute_task")]))

        self.assertEqual(result.status, 503)
        self.assertEqual(json.loads(result.body)["error"]["code"], "PII_GATE_UNAVAILABLE")
        self.assertEqual(calls, [])

    def test_local_routes_remain_available_when_cloud_pii_gate_is_missing(self) -> None:
        cloud_calls = []
        dispatcher = RouterDispatcher(
            FakeClassifier(fail=True),
            self.backends,
            cloud_enabled=True,
            cloud_dispatcher=lambda body: cloud_calls.append(body) or UpstreamResponse(200, {}, b"{}"),
            clock=self.clock,
        )

        result = dispatcher(payload("hello"))

        self.assertEqual(result.status, 200)
        self.assertEqual(self.backends.dispatch_calls[0][0], "chat")
        self.assertEqual(cloud_calls, [])

    def test_cloud_pii_gate_sanitizes_request_and_restores_response(self) -> None:
        class FakePIIGate:
            def __init__(self):
                self.restored = False

            def prepare(self, body):
                body["messages"][-1]["content"] = "[FULLNAME_1]"

                def restore(response):
                    self.restored = True
                    return UpstreamResponse(
                        response.status,
                        response.headers,
                        response.body.replace(b"[FULLNAME_1]", b"Test Person"),
                    )

                return body, restore

        gate = FakePIIGate()
        seen = []
        cloud = lambda body: (
            seen.append(copy.deepcopy(body))
            or UpstreamResponse(
                200,
                {"Content-Type": "application/json"},
                b'{"choices":[{"message":{"content":"Hello [FULLNAME_1]"}}]}',
            )
        )
        request = payload("Hello Test Person", [tool("subagent__execute_task")])
        original = copy.deepcopy(request)
        dispatcher = RouterDispatcher(
            FakeClassifier(),
            self.backends,
            cloud_enabled=True,
            cloud_dispatcher=cloud,
            cloud_pii_gate=gate,
            clock=self.clock,
        )

        result = dispatcher(request)

        self.assertEqual(result.status, 200)
        self.assertEqual(seen[0]["messages"][-1]["content"], "[FULLNAME_1]")
        self.assertEqual(seen[0]["tools"][0]["function"]["name"], "subagent__execute_task")
        self.assertEqual(request, original)
        self.assertTrue(gate.restored)
        self.assertIn(b"Hello Test Person", result.body)

    def test_cloud_pii_gate_failure_blocks_provider(self) -> None:
        calls = []

        class BrokenPIIGate:
            def prepare(self, _body):
                raise RuntimeError("synthetic gate failure")

        dispatcher = RouterDispatcher(
            FakeClassifier(),
            self.backends,
            cloud_enabled=True,
            cloud_dispatcher=lambda body: calls.append(body) or UpstreamResponse(200, {}, b"{}"),
            cloud_pii_gate=BrokenPIIGate(),
            clock=self.clock,
        )
        result = dispatcher(payload("delegate", [tool("subagent__execute_task")]))

        self.assertEqual(result.status, 503)
        self.assertEqual(json.loads(result.body)["error"]["code"], "PII_GATE_FAILED")
        self.assertNotIn(b"synthetic gate failure", result.body)
        self.assertEqual(calls, [])

    def test_cloud_pii_restore_failure_does_not_release_unrestored_response(self) -> None:
        calls = []

        class BrokenRestoreGate:
            def prepare(self, body):
                body["messages"][-1]["content"] = "[FULLNAME_1]"

                def restore(_response):
                    raise RuntimeError("synthetic restore failure")

                return body, restore

        dispatcher = RouterDispatcher(
            FakeClassifier(),
            self.backends,
            cloud_enabled=True,
            cloud_dispatcher=lambda body: (
                calls.append(copy.deepcopy(body))
                or UpstreamResponse(200, {}, b'{"content":"[FULLNAME_1]"}')
            ),
            cloud_pii_gate=BrokenRestoreGate(),
            clock=self.clock,
        )
        result = dispatcher(payload("delegate", [tool("subagent__execute_task")]))

        self.assertEqual(result.status, 502)
        self.assertEqual(json.loads(result.body)["error"]["code"], "PII_RESTORE_FAILED")
        self.assertEqual(calls[0]["messages"][-1]["content"], "[FULLNAME_1]")
        self.assertNotIn(b"FULLNAME_1", result.body)

    def test_cloud_dispatch_is_serialized(self) -> None:
        first_started = threading.Event()
        release_first = threading.Event()
        second_started = threading.Event()
        state_lock = threading.Lock()
        calls = 0
        active = 0
        max_active = 0
        errors = []

        def cloud(_body):
            nonlocal calls, active, max_active
            with state_lock:
                calls += 1
                call_number = calls
                active += 1
                max_active = max(max_active, active)
            if call_number == 1:
                first_started.set()
                if not release_first.wait(2):
                    errors.append("first cloud call timed out")
            else:
                second_started.set()
            with state_lock:
                active -= 1
            return UpstreamResponse(
                200,
                {"Content-Type": "application/json"},
                b'{"choices":[{"message":{"role":"assistant","content":"ok"},"finish_reason":"stop"}]}',
            )

        dispatcher = RouterDispatcher(
            FakeClassifier(),
            self.backends,
            cloud_enabled=True,
            cloud_dispatcher=cloud,
            allow_unprotected_cloud_egress=True,
            clock=self.clock,
        )
        request = payload("delegate", [tool("subagent__execute_task")])
        first = threading.Thread(target=dispatcher, args=(request,))
        second = threading.Thread(target=dispatcher, args=(request,))
        first.start()
        self.assertTrue(first_started.wait(1))
        second.start()
        self.assertFalse(second_started.wait(0.1), "second cloud call entered before first completed")
        release_first.set()
        first.join(2)
        second.join(2)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(errors, [])
        self.assertTrue(second_started.is_set())
        self.assertEqual(max_active, 1)

    def test_main_agent_without_cloud_uses_local_coding(self) -> None:
        dispatcher = RouterDispatcher(FakeClassifier(), self.backends, cloud_enabled=False, clock=self.clock)
        dispatcher(payload("delegate", [tool("subagent__execute_task")]))
        self.assertEqual(self.backends.dispatch_calls[0][0], "coding")

    def test_backend_fallback_only_for_non_agentic_route(self) -> None:
        backends = FakeBackends({"agenda": False, "coding": True, "chat": True})
        dispatcher = RouterDispatcher(FakeClassifier([ClassifierResult("agenda", 0.9)]), backends, clock=self.clock)
        dispatcher(payload("create an event"))
        self.assertEqual(backends.ensure_calls, ["agenda", "chat"])
        self.assertEqual(backends.dispatch_calls[0][0], "chat")
        self.assertEqual(backends.dispatch_calls[0][1]["messages"][0]["content"], "create an event")

    def test_classifier_readiness_failure_falls_back_to_chat(self) -> None:
        classifier = FakeClassifier([ClassifierResult("agenda", 0.9)])
        dispatcher = RouterDispatcher(
            classifier,
            self.backends,
            ensure_classifier=lambda: False,
            clock=self.clock,
        )
        dispatcher(payload("create an event"))
        self.assertEqual(classifier.calls, [])
        self.assertEqual(self.backends.dispatch_calls[0][0], "chat")

    def test_agentic_backend_failure_does_not_fallback(self) -> None:
        backends = FakeBackends({"agenda": True, "coding": False, "chat": True})
        dispatcher = RouterDispatcher(FakeClassifier(), backends, clock=self.clock)
        result = dispatcher(payload("inspect", [tool("developer__shell")]))
        self.assertEqual(result.status, 503)
        self.assertEqual(backends.ensure_calls, ["coding"])

    def test_agentic_sticky_state_and_utility_prefix(self) -> None:
        dispatcher = RouterDispatcher(FakeClassifier(), self.backends, clock=self.clock)
        dispatcher(payload("inspect", [tool("developer__shell")]))
        dispatcher(payload("hello"))
        self.assertEqual(self.backends.dispatch_calls[-1][0], "coding")
        self.assertEqual(self.backends.dispatch_calls[-1][1]["chat_template_kwargs"], {"enable_thinking": False})


if __name__ == "__main__":
    unittest.main()
