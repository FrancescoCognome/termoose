"""Offline tests for bounded request parsing and Chat Completions validation."""
from __future__ import annotations

import io
import unittest

from apps.router.request import (
    RequestValidationError,
    read_json_body,
    validate_chat_completion_request,
)


class RequestParsingTests(unittest.TestCase):
    def test_reads_valid_json_object(self) -> None:
        raw = b'{"messages":[{"role":"user","content":"hello"}]}'
        self.assertEqual(read_json_body(io.BytesIO(raw), str(len(raw))), {
            "messages": [{"role": "user", "content": "hello"}]
        })

    def test_requires_content_length(self) -> None:
        with self.assertRaises(RequestValidationError) as caught:
            read_json_body(io.BytesIO(b"{}"), None)
        self.assertEqual(caught.exception.status, 411)

    def test_rejects_body_over_limit_before_reading(self) -> None:
        with self.assertRaises(RequestValidationError) as caught:
            read_json_body(io.BytesIO(b"{}"), 3, max_bytes=2)
        self.assertEqual(caught.exception.status, 413)

    def test_rejects_non_decimal_content_length_values(self) -> None:
        for value in ("+2", "2_0", " 2", "２", "2, 2"):
            with self.subTest(value=value):
                with self.assertRaises(RequestValidationError) as caught:
                    read_json_body(io.BytesIO(b"{}"), value)
                self.assertEqual(caught.exception.code, "INVALID_CONTENT_LENGTH")

    def test_rejects_incomplete_body(self) -> None:
        with self.assertRaises(RequestValidationError) as caught:
            read_json_body(io.BytesIO(b"{"), 2)
        self.assertEqual(caught.exception.code, "INCOMPLETE_REQUEST_BODY")

    def test_rejects_invalid_json_and_non_object(self) -> None:
        for raw in (b"{", b"[]"):
            with self.subTest(raw=raw):
                with self.assertRaises(RequestValidationError):
                    read_json_body(io.BytesIO(raw), len(raw))

    def test_accepts_goose_style_tools_and_tool_messages(self) -> None:
        payload = {
            "model": "kai-router",
            "stream": True,
            "messages": [
                {"role": "user", "content": "inspect"},
                {"role": "assistant", "content": None, "tool_calls": [
                    {"id": "call-1", "type": "function", "function": {"name": "developer__shell", "arguments": "{}"}}
                ]},
                {"role": "tool", "tool_call_id": "call-1", "content": "ok"},
            ],
            "tools": [{"type": "function", "function": {"name": "developer__shell", "parameters": {"type": "object"}}}],
            "temperature": 0,
        }
        self.assertIs(validate_chat_completion_request(payload), payload)

    def test_rejects_missing_messages_and_bad_role(self) -> None:
        for payload in ({}, {"messages": [{"role": "systematic", "content": "x"}]}):
            with self.subTest(payload=payload):
                with self.assertRaises(RequestValidationError):
                    validate_chat_completion_request(payload)

    def test_rejects_non_string_roles_and_message_limit(self) -> None:
        for payload in (
            {"messages": [{"role": ["user"], "content": "x"}]},
            {"messages": [{"role": "user", "content": "x"}] * 3},
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(RequestValidationError):
                    validate_chat_completion_request(payload, max_messages=2)

    def test_rejects_tool_count_limit(self) -> None:
        payload = {
            "messages": [{"role": "user", "content": "hi"}],
            "tools": [
                {"type": "function", "function": {"name": f"tool_{i}"}}
                for i in range(2)
            ],
        }
        with self.assertRaises(RequestValidationError) as caught:
            validate_chat_completion_request(payload, max_tools=1)
        self.assertEqual(caught.exception.status, 413)

    def test_rejects_bad_tool_definitions_and_stream_flag(self) -> None:
        base = {"messages": [{"role": "user", "content": "hi"}]}
        for payload in (
            {**base, "tools": [{"type": "function"}]},
            {**base, "stream": "yes"},
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(RequestValidationError):
                    validate_chat_completion_request(payload)

    def test_rejects_duplicate_object_keys_at_any_depth(self) -> None:
        raw_bodies = (
            b'{"messages":[{"role":"user","content":"hello"}],"stream":false,"stream":true}',
            b'{"messages":[{"role":"user","content":"first","content":"second"}]}',
            b'{"messages":[{"role":"user","content":"hello"}],"metadata":{"a":1,"\\u0061":2}}',
        )
        for raw in raw_bodies:
            with self.subTest(raw=raw):
                with self.assertRaises(RequestValidationError) as caught:
                    read_json_body(io.BytesIO(raw), len(raw))
                self.assertEqual(caught.exception.code, "INVALID_JSON")

    def test_rejects_non_finite_json_numbers(self) -> None:
        for constant in (b"NaN", b"Infinity", b"-Infinity"):
            raw = (
                b'{"messages":[{"role":"user","content":"hello"}],"temperature":'
                + constant
                + b"}"
            )
            with self.subTest(constant=constant):
                with self.assertRaises(RequestValidationError) as caught:
                    read_json_body(io.BytesIO(raw), len(raw))
                self.assertEqual(caught.exception.code, "INVALID_JSON")

    def test_rejects_json_numbers_that_overflow_to_infinity(self) -> None:
        for number in (b"1e9999", b"-1e9999"):
            raw = (
                b'{"messages":[{"role":"user","content":"hello"}],"temperature":'
                + number
                + b"}"
            )
            with self.subTest(number=number):
                with self.assertRaises(RequestValidationError) as caught:
                    read_json_body(io.BytesIO(raw), len(raw))
                self.assertEqual(caught.exception.code, "INVALID_JSON")

    def test_maps_parser_recursion_error_to_invalid_json(self) -> None:
        nested = b"[" * 10_000 + b"0" + b"]" * 10_000
        raw = (
            b'{"messages":[{"role":"user","content":"hello"}],"metadata":'
            + nested
            + b"}"
        )
        with self.assertRaises(RequestValidationError) as caught:
            read_json_body(io.BytesIO(raw), len(raw))
        self.assertEqual(caught.exception.status, 400)
        self.assertEqual(caught.exception.code, "INVALID_JSON")

    def test_preserves_unknown_fields(self) -> None:
        payload = {"messages": [{"role": "user", "content": "hi"}], "chat_template_kwargs": {"enable_thinking": False}}
        self.assertIn("chat_template_kwargs", validate_chat_completion_request(payload))


if __name__ == "__main__":
    unittest.main()
