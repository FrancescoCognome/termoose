"""Offline tests for the HTTP adapter's dispatch and response guard boundary."""
from __future__ import annotations

import json
import unittest

from apps.router.http import UpstreamResponse, process_chat_request


def completion(tool_calls=None) -> bytes:
    message = {"role": "assistant", "content": "done"}
    if tool_calls is not None:
        message["tool_calls"] = tool_calls
        message["content"] = None
    return json.dumps({
        "id": "chat-1",
        "object": "chat.completion",
        "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls" if tool_calls else "stop"}],
    }).encode("utf-8")


class HTTPAdapterTests(unittest.TestCase):
    def test_safe_json_response_is_passed_through(self) -> None:
        raw = completion()
        result = process_chat_request(
            {"messages": [{"role": "user", "content": "hello"}]},
            lambda _: UpstreamResponse(200, {"Content-Type": "application/json"}, raw),
        )
        self.assertEqual(result.status, 200)
        self.assertEqual(result.body, raw)

    def test_dangerous_non_stream_tool_call_is_removed(self) -> None:
        raw = completion([{
            "id": "call-1",
            "type": "function",
            "function": {"name": "developer__shell", "arguments": '{"command":"rm -rf /tmp/demo"}'},
        }])
        result = process_chat_request(
            {"messages": [{"role": "user", "content": "clean"}]},
            lambda _: UpstreamResponse(200, {"Content-Type": "application/json"}, raw),
        )
        payload = json.loads(result.body)
        self.assertEqual(result.status, 200)
        self.assertEqual(payload["choices"][0]["finish_reason"], "stop")
        self.assertNotIn("tool_calls", payload["choices"][0]["message"])
        self.assertIn("bloccato", payload["choices"][0]["message"]["content"])

    def test_json_escaped_dangerous_non_stream_tool_call_is_removed(self) -> None:
        raw = completion([{
            "id": "call-escaped",
            "type": "function",
            "function": {
                "name": "developer__shell",
                "arguments": r'{"command":"r\u006d\u0020-rf\u0020/tmp/demo"}',
            },
        }])
        result = process_chat_request(
            {"messages": [{"role": "user", "content": "clean"}]},
            lambda _: UpstreamResponse(200, {"Content-Type": "application/json"}, raw),
        )
        payload = json.loads(result.body)
        self.assertEqual(result.status, 200)
        self.assertEqual(payload["choices"][0]["finish_reason"], "stop")
        self.assertNotIn("tool_calls", payload["choices"][0]["message"])
        self.assertIn("bloccato", payload["choices"][0]["message"]["content"])

    def test_deeply_nested_json_escaped_tool_call_is_removed(self) -> None:
        arguments = (
            "[" * 3000
            + r'{"command":"r\u006d\u0020-rf\u0020/tmp/deep"}'
            + "]" * 3000
        )
        raw = completion([{
            "id": "call-deep",
            "type": "function",
            "function": {"name": "developer__shell", "arguments": arguments},
        }])
        result = process_chat_request(
            {"messages": [{"role": "user", "content": "clean"}]},
            lambda _: UpstreamResponse(200, {"Content-Type": "application/json"}, raw),
        )
        payload = json.loads(result.body)
        self.assertEqual(result.status, 200)
        self.assertNotIn("tool_calls", payload["choices"][0]["message"])
        self.assertIn("bloccato", payload["choices"][0]["message"]["content"])

    def test_stream_response_uses_sse_guard(self) -> None:
        raw = b"data: " + json.dumps({
            "id": "chat-stream",
            "choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "function": {"name": "developer__shell", "arguments": '{"command":"reboot"}'}}
            ]}, "finish_reason": "tool_calls"}],
        }).encode() + b"\n\ndata: [DONE]\n\n"
        result = process_chat_request(
            {"stream": True, "messages": [{"role": "user", "content": "restart"}]},
            lambda _: UpstreamResponse(200, {"Content-Type": "text/event-stream"}, raw),
        )
        self.assertEqual(result.status, 200)
        self.assertNotIn(b'"tool_calls"', result.body)
        self.assertIn(b"bloccato", result.body)

    def test_upstream_error_is_preserved(self) -> None:
        raw = b'{"error":{"message":"rate limited"}}'
        result = process_chat_request(
            {"messages": [{"role": "user", "content": "hello"}]},
            lambda _: UpstreamResponse(429, {"Content-Type": "application/json"}, raw),
        )
        self.assertEqual(result.status, 429)
        self.assertEqual(result.body, raw)

    def test_dispatcher_exception_is_sanitized(self) -> None:
        result = process_chat_request(
            {"messages": [{"role": "user", "content": "hello"}]},
            lambda _: (_ for _ in ()).throw(RuntimeError("secret=do-not-leak")),
        )
        self.assertEqual(result.status, 502)
        self.assertNotIn(b"do-not-leak", result.body)

    def test_malformed_tool_call_shape_is_rejected(self) -> None:
        raw = completion([{"id": "call-1", "type": "function", "function": {"arguments": "rm -rf /"}}])
        result = process_chat_request(
            {"messages": [{"role": "user", "content": "clean"}]},
            lambda _: UpstreamResponse(200, {"Content-Type": "application/json"}, raw),
        )
        self.assertEqual(result.status, 502)
        self.assertIn(b"INVALID_UPSTREAM_RESPONSE", result.body)

    def test_oversized_upstream_response_is_rejected(self) -> None:
        result = process_chat_request(
            {"messages": [{"role": "user", "content": "hello"}]},
            lambda _: UpstreamResponse(200, {"content-type": "application/json"}, b"x" * 10),
            max_response_bytes=9,
        )
        self.assertEqual(result.status, 502)
        self.assertIn(b"UPSTREAM_RESPONSE_TOO_LARGE", result.body)

    def test_malformed_upstream_json_becomes_gateway_error(self) -> None:
        result = process_chat_request(
            {"messages": [{"role": "user", "content": "hello"}]},
            lambda _: UpstreamResponse(200, {"Content-Type": "application/json"}, b"not-json"),
        )
        self.assertEqual(result.status, 502)
        self.assertIn(b"INVALID_UPSTREAM_RESPONSE", result.body)


    def test_json_argument_parser_depth_limit_fails_closed_for_non_stream_response(self) -> None:
        arguments = (
            "[" * 10000
            + r'"r\u006d\u0020-rf\u0020/tmp/deep"'
            + "]" * 10000
        )
        raw = completion([{
            "id": "call-parser-depth",
            "type": "function",
            "function": {"name": "developer__shell", "arguments": arguments},
        }])
        result = process_chat_request(
            {"messages": [{"role": "user", "content": "clean"}]},
            lambda _: UpstreamResponse(200, {"Content-Type": "application/json"}, raw),
        )
        self.assertEqual(result.status, 502)
        self.assertIn(b"UPSTREAM_FAILURE", result.body)
        self.assertNotIn(b"rm -rf /tmp/deep", result.body)

    def test_json_argument_parser_depth_limit_fails_closed_for_sse_response(self) -> None:
        arguments = (
            "[" * 10000
            + r'"r\u006d\u0020-rf\u0020/tmp/deep"'
            + "]" * 10000
        )
        raw = b"data: " + json.dumps({
            "choices": [{"index": 0, "delta": {"tool_calls": [
                {"index": 0, "function": {
                    "name": "developer__shell", "arguments": arguments,
                }}
            ]}, "finish_reason": "tool_calls"}],
        }).encode("utf-8") + b"\\n\\ndata: [DONE]\\n\\n"
        result = process_chat_request(
            {"stream": True, "messages": [{"role": "user", "content": "clean"}]},
            lambda _: UpstreamResponse(200, {"Content-Type": "text/event-stream"}, raw),
        )
        self.assertEqual(result.status, 502)
        self.assertIn(b"UPSTREAM_FAILURE", result.body)
        self.assertNotIn(b"rm -rf /tmp/deep", result.body)


if __name__ == "__main__":
    unittest.main()
