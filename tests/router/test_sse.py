"""Offline tests for complete-stream tool-call inspection."""
from __future__ import annotations

import json
import unittest

from apps.router.sse import SSEGuardError, guard_sse_body


def event(payload: dict) -> bytes:
    return b"data: " + json.dumps(payload).encode("utf-8") + b"\n\n"


class SSEGuardTests(unittest.TestCase):
    def test_safe_stream_is_returned_byte_for_byte(self) -> None:
        raw = (
            event({"id": "chat-1", "object": "chat.completion.chunk", "created": 10, "model": "kai-router",
                   "choices": [{"index": 0, "delta": {"content": "hello"}, "finish_reason": None}]})
            + b"data: [DONE]\n\n"
        )
        result = guard_sse_body(raw)
        self.assertFalse(result.blocked)
        self.assertEqual(result.body, raw)

    def test_fragmented_destructive_tool_arguments_are_blocked(self) -> None:
        raw = (
            event({"id": "chat-2", "created": 20, "model": "kai-router",
                   "choices": [{"index": 0, "delta": {"tool_calls": [
                       {"index": 0, "id": "call-1", "type": "function",
                        "function": {"name": "developer__shell", "arguments": '{"command":"rm -'}}
                   ]}, "finish_reason": None}]})
            + event({"choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "function": {"arguments": 'rf /tmp/demo"}'}}
            ]}, "finish_reason": None}]})
            + b"data: [DONE]\n\n"
        )
        result = guard_sse_body(raw)
        self.assertTrue(result.blocked)
        self.assertNotIn(b"rm -rf /tmp/demo", result.body)
        self.assertIn(b"bloccato", result.body)
        self.assertEqual(result.findings[0].tool_name, "developer__shell")

    def test_json_escaped_dangerous_tool_arguments_are_blocked(self) -> None:
        raw = (
            event({"id": "chat-escaped", "created": 21, "model": "kai-router",
                   "choices": [{"index": 0, "delta": {"tool_calls": [
                       {"index": 0, "id": "call-escaped", "type": "function",
                        "function": {"name": "developer__shell",
                                     "arguments": r'{"command":"r\u006d\u0020-rf\u0020/tmp/demo"}'}}
                   ]}, "finish_reason": "tool_calls"}]})
            + b"data: [DONE]\n\n"
        )
        result = guard_sse_body(raw)
        self.assertTrue(result.blocked)
        self.assertNotIn(b"rm -rf /tmp/demo", result.body)
        self.assertIn(b"bloccato", result.body)
        self.assertEqual(result.findings[0].tool_name, "developer__shell")

    def test_deeply_nested_json_escaped_tool_arguments_are_blocked(self) -> None:
        arguments = (
            "[" * 3000
            + r'{"command":"r\u006d\u0020-rf\u0020/tmp/deep"}'
            + "]" * 3000
        )
        raw = (
            event({"choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "function": {
                    "name": "developer__shell", "arguments": arguments,
                }}
            ]}, "finish_reason": "tool_calls"}]})
            + b"data: [DONE]\n\n"
        )
        result = guard_sse_body(raw)
        self.assertTrue(result.blocked)
        self.assertIn(b"bloccato", result.body)
        self.assertEqual(result.findings[0].tool_name, "developer__shell")

    def test_json_escaped_safe_tool_arguments_are_preserved_byte_for_byte(self) -> None:
        raw = (
            event({"choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "function": {"name": "developer__shell",
                                          "arguments": r'{"command":"ls\u0020-la"}'}}
            ]}, "finish_reason": "tool_calls"}]})
            + b"data: [DONE]\n\n"
        )
        result = guard_sse_body(raw)
        self.assertFalse(result.blocked)
        self.assertEqual(result.body, raw)

    def test_malformed_json_event_is_rejected(self) -> None:
        with self.assertRaises(SSEGuardError):
            guard_sse_body(b"data: {not-json}\n\n")

    def test_oversized_stream_is_rejected(self) -> None:
        with self.assertRaises(SSEGuardError):
            guard_sse_body(b"x" * 10, max_bytes=9)

    def test_safe_tool_call_is_preserved(self) -> None:
        raw = (
            event({"choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "function": {"name": "developer__shell", "arguments": '{"command":"ls -la"}'}}
            ]}, "finish_reason": "tool_calls"}]})
            + b"data: [DONE]\n\n"
        )
        result = guard_sse_body(raw)
        self.assertFalse(result.blocked)
        self.assertEqual(result.body, raw)


if __name__ == "__main__":
    unittest.main()
