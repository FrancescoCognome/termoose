"""Offline tests for the HTTP adapter's dispatch and response guard boundary."""
from __future__ import annotations

import json
import socket
import threading
import unittest

from apps.router.http import UpstreamResponse, create_server, process_chat_request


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
        }).encode("utf-8") + b"\n\ndata: [DONE]\n\n"
        result = process_chat_request(
            {"stream": True, "messages": [{"role": "user", "content": "clean"}]},
            lambda _: UpstreamResponse(200, {"Content-Type": "text/event-stream"}, raw),
        )
        self.assertEqual(result.status, 502)
        self.assertIn(b"UPSTREAM_FAILURE", result.body)
        self.assertNotIn(b"rm -rf /tmp/deep", result.body)

class HTTPRequestFramingTests(unittest.TestCase):
    def _request(self, body: bytes, headers: list[str], *, followup_status: bool = True) -> bytes:
        header_lines = [
            "POST /v1/chat/completions HTTP/1.1",
            "Host: 127.0.0.1",
            "Authorization: Bearer test-token",
            *headers,
            "",
            "",
        ]
        request = "\r\n".join(header_lines).encode("ascii") + body
        if followup_status:
            request += b"GET /status HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n"
        return request

    def _exchange(self, request: bytes, *, max_body_bytes: int = 1_048_576):
        dispatched = []

        def dispatch(payload):
            dispatched.append(payload)
            return UpstreamResponse(200, {"Content-Type": "application/json"}, completion())

        server = create_server(
            dispatch,
            host="127.0.0.1",
            port=0,
            max_body_bytes=max_body_bytes,
            auth_token_provider=lambda: "test-token",
        )
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with socket.create_connection(server.server_address, timeout=2) as client:
                client.settimeout(2)
                client.sendall(request)
                client.shutdown(socket.SHUT_WR)
                chunks = []
                while True:
                    try:
                        chunk = client.recv(4096)
                    except socket.timeout:
                        break
                    if not chunk:
                        break
                    chunks.append(chunk)
            return b"".join(chunks), dispatched
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)

    def test_unsupported_post_path_closes_unread_body_connection(self) -> None:
        body = json.dumps({"messages": [{"role": "user", "content": "hello"}]}).encode()
        response, dispatched = self._exchange(
            self._request(body, [f"Content-Length: {len(body)}"]).replace(
                b"POST /v1/chat/completions", b"POST /unsupported"
            )
        )
        self.assertIn(b"404 Not Found", response)
        self.assertIn(b"Connection: close", response)
        self.assertEqual(response.count(b"HTTP/1.1 "), 1)
        self.assertEqual(dispatched, [])

    def test_duplicate_content_length_is_rejected_and_connection_closed(self) -> None:
        body = json.dumps({"messages": [{"role": "user", "content": "hello"}]}).encode()
        request = self._request(
            body,
            [f"Content-Length: {len(body)}", f"Content-Length: {len(body)}"],
        )
        response, dispatched = self._exchange(request)
        self.assertIn(b"400 Bad Request", response)
        self.assertIn(b"INVALID_REQUEST_FRAMING", response)
        self.assertIn(b"Connection: close", response)
        self.assertEqual(response.count(b"HTTP/1.1 "), 1)
        self.assertNotIn(b"200 OK", response)
        self.assertEqual(dispatched, [])

    def test_transfer_encoding_is_rejected_and_connection_closed(self) -> None:
        body = json.dumps({"messages": [{"role": "user", "content": "hello"}]}).encode()
        chunked = f"{len(body):X}\r\n".encode() + body + b"\r\n0\r\n\r\n"
        response, dispatched = self._exchange(
            self._request(chunked, ["Transfer-Encoding: chunked"])
        )
        self.assertIn(b"400 Bad Request", response)
        self.assertIn(b"INVALID_REQUEST_FRAMING", response)
        self.assertIn(b"Connection: close", response)
        self.assertEqual(response.count(b"HTTP/1.1 "), 1)
        self.assertEqual(dispatched, [])

    def test_missing_content_length_is_rejected_and_connection_closed(self) -> None:
        body = json.dumps({"messages": [{"role": "user", "content": "hello"}]}).encode()
        response, dispatched = self._exchange(self._request(body, []))
        self.assertIn(b"411 Length Required", response)
        self.assertIn(b"Connection: close", response)
        self.assertEqual(response.count(b"HTTP/1.1 "), 1)
        self.assertEqual(dispatched, [])

    def test_non_decimal_content_length_is_rejected_and_connection_closed(self) -> None:
        body = json.dumps({"messages": [{"role": "user", "content": "hello"}]}).encode()
        response, dispatched = self._exchange(
            self._request(body, [f"Content-Length: +{len(body)}"])
        )
        self.assertIn(b"400 Bad Request", response)
        self.assertIn(b"INVALID_CONTENT_LENGTH", response)
        self.assertIn(b"Connection: close", response)
        self.assertEqual(response.count(b"HTTP/1.1 "), 1)
        self.assertEqual(dispatched, [])

    def test_oversized_body_is_rejected_without_keep_alive_reuse(self) -> None:
        body = b"x" * 32
        response, dispatched = self._exchange(
            self._request(body, [f"Content-Length: {len(body)}"]),
            max_body_bytes=16,
        )
        self.assertIn(b"HTTP/1.1 413 ", response)
        self.assertIn(b"Connection: close", response)
        self.assertEqual(response.count(b"HTTP/1.1 "), 1)
        self.assertEqual(dispatched, [])

    def test_valid_content_length_request_preserves_keep_alive(self) -> None:
        body = json.dumps({"messages": [{"role": "user", "content": "hello"}]}).encode()
        response, dispatched = self._exchange(
            self._request(body, [f"Content-Length: {len(body)}"])
        )
        self.assertEqual(response.count(b"HTTP/1.1 200 OK"), 2)
        self.assertEqual(len(dispatched), 1)

    def test_duplicate_json_keys_are_rejected_before_dispatch(self) -> None:
        body = b'{"messages":[{"role":"user","content":"hello"}],"model":"first","model":"second"}'
        response, dispatched = self._exchange(
            self._request(body, [f"Content-Length: {len(body)}"], followup_status=False)
        )
        self.assertIn(b"400 Bad Request", response)
        self.assertIn(b"INVALID_JSON", response)
        self.assertEqual(dispatched, [])

    def test_non_finite_json_number_is_rejected_before_dispatch(self) -> None:
        body = b'{"messages":[{"role":"user","content":"hello"}],"temperature":NaN}'
        response, dispatched = self._exchange(
            self._request(body, [f"Content-Length: {len(body)}"], followup_status=False)
        )
        self.assertIn(b"400 Bad Request", response)
        self.assertIn(b"INVALID_JSON", response)
        self.assertEqual(dispatched, [])

    def test_get_with_content_length_body_closes_unread_connection(self) -> None:
        body = b"unread-body"
        request = (
            f"GET /status HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: {len(body)}\r\n\r\n".encode()
            + body
            + b"GET /status HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n"
        )
        response, dispatched = self._exchange(request)
        self.assertIn(b"400 Bad Request", response)
        self.assertIn(b"INVALID_REQUEST_FRAMING", response)
        self.assertIn(b"Connection: close", response)
        self.assertEqual(response.count(b"HTTP/1.1 "), 1)
        self.assertEqual(dispatched, [])


if __name__ == "__main__":
    unittest.main()
