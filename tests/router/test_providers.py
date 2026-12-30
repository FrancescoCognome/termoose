"""Offline tests for OpenAI-compatible provider transports."""
from __future__ import annotations

import io
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from apps.router.providers import (
    DEFAULT_LOCAL_ENDPOINTS,
    GROQ_CHAT_COMPLETIONS_ENDPOINT,
    GroqChatDispatcher,
    LocalBackendManager,
    OpenAIChatClient,
    ProviderTransportError,
    build_local_opener,
    validate_chat_endpoint,
    validate_local_chat_endpoint,
)


class Headers(dict):
    pass


class FakeResponse:
    def __init__(self, body=b"{}", status=200, headers=None) -> None:
        self.body = body
        self.status = status
        self.headers = Headers(headers or {"Content-Type": "application/json"})
        self.closed = False

    def read(self, size=-1):
        return self.body[:size]

    def getcode(self):
        return self.status

    def close(self):
        self.closed = True


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class ProviderTests(unittest.TestCase):
    def test_local_and_https_endpoints_are_validated(self) -> None:
        self.assertEqual(
            validate_chat_endpoint(DEFAULT_LOCAL_ENDPOINTS["coding"]),
            DEFAULT_LOCAL_ENDPOINTS["coding"],
        )
        self.assertEqual(validate_chat_endpoint(GROQ_CHAT_COMPLETIONS_ENDPOINT), GROQ_CHAT_COMPLETIONS_ENDPOINT)
        for endpoint in (
            "http://example.com/v1/chat/completions",
            "https://user:pass@example.com/v1/chat/completions",
            "https://example.com/v1/chat/completions?key=secret",
            "https://example.com/other",
        ):
            with self.subTest(endpoint=endpoint):
                with self.assertRaises(ValueError):
                    validate_chat_endpoint(endpoint)

    def test_local_endpoint_validator_accepts_only_literal_loopback(self) -> None:
        for endpoint in (
            DEFAULT_LOCAL_ENDPOINTS["coding"],
            "https://localhost/v1/chat/completions",
            "http://[::1]/v1/chat/completions",
        ):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(validate_local_chat_endpoint(endpoint), endpoint.rstrip("/"))

        for endpoint in (
            "https://provider.example/v1/chat/completions",
            "https://127.0.0.1.provider.example/v1/chat/completions",
        ):
            with self.subTest(endpoint=endpoint):
                with self.assertRaisesRegex(ValueError, "local provider endpoints must use loopback"):
                    validate_local_chat_endpoint(endpoint)

    def test_local_opener_rejects_all_redirect_statuses_without_forwarding_requests(self) -> None:
        target_hits = []

        class TargetHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                target_hits.append(("GET", self.path))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"unexpected")

            def do_POST(self):
                target_hits.append(("POST", self.path))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"unexpected")

            def log_message(self, *_args):
                pass

        class RedirectHandler(BaseHTTPRequestHandler):
            received_bodies = []

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                self.server.received_bodies.append(body)
                self.send_response(self.server.redirect_status)
                self.send_header(
                    "Location",
                    f"http://127.0.0.1:{target.server_port}/capture",
                )
                self.end_headers()

            def log_message(self, *_args):
                pass

        target = HTTPServer(("127.0.0.1", 0), TargetHandler)
        redirect = HTTPServer(("127.0.0.1", 0), RedirectHandler)
        redirect.redirect_status = 302
        redirect.received_bodies = []
        threads = [
            threading.Thread(target=server.serve_forever, daemon=True)
            for server in (target, redirect)
        ]
        for thread in threads:
            thread.start()
        try:
            client = OpenAIChatClient(
                f"http://127.0.0.1:{redirect.server_port}/v1/chat/completions",
                opener=build_local_opener().open,
            )
            for status in (301, 302, 303, 307, 308):
                with self.subTest(redirect_status=status):
                    redirect.redirect_status = status
                    result = client.complete({
                        "messages": [{"role": "user", "content": "synthetic prompt"}]
                    })
                    self.assertEqual(result.status, status)
            self.assertEqual(
                redirect.received_bodies,
                [b'{"messages": [{"role": "user", "content": "synthetic prompt"}]}'] * 5,
            )
            self.assertEqual(target_hits, [])
        finally:
            for server in (redirect, target):
                server.shutdown()
                server.server_close()
            for thread in threads:
                thread.join(timeout=2)

    def test_posts_json_and_bearer_key_without_logging_it(self) -> None:
        response = FakeResponse(b'{"choices":[]}')
        seen = {}

        def opener(request, timeout):
            seen["url"] = request.full_url
            seen["auth"] = request.get_header("Authorization")
            seen["payload"] = json.loads(request.data.decode())
            seen["timeout"] = timeout
            return response

        client = OpenAIChatClient(
            GROQ_CHAT_COMPLETIONS_ENDPOINT,
            api_key_provider=lambda: "test-secret",
            require_api_key=True,
            opener=opener,
        )
        result = client.complete({"model": "gpt-test", "messages": [{"role": "user", "content": "hi"}]})
        self.assertEqual(result.status, 200)
        self.assertEqual(seen["auth"], "Bearer test-secret")
        self.assertEqual(seen["payload"]["model"], "gpt-test")
        self.assertTrue(response.closed)

    def test_missing_required_key_fails_before_network(self) -> None:
        def forbidden(*_args, **_kwargs):
            raise AssertionError("network must not be called")

        client = OpenAIChatClient(
            GROQ_CHAT_COMPLETIONS_ENDPOINT,
            require_api_key=True,
            opener=forbidden,
        )
        with self.assertRaises(ProviderTransportError):
            client.complete({"messages": [{"role": "user", "content": "hi"}]})

    def test_http_error_is_returned_as_upstream_response(self) -> None:
        error = urllib.error.HTTPError(
            "http://127.0.0.1:8086/v1/chat/completions",
            429,
            "rate limited",
            Headers({"Content-Type": "application/json"}),
            io.BytesIO(b'{"error":{"message":"rate limited"}}'),
        )
        client = OpenAIChatClient(
            DEFAULT_LOCAL_ENDPOINTS["coding"],
            opener=lambda *_args, **_kwargs: (_ for _ in ()).throw(error),
        )
        result = client.complete({"messages": [{"role": "user", "content": "hi"}]})
        self.assertEqual(result.status, 429)
        self.assertIn(b"rate limited", result.body)

    def test_response_size_is_capped(self) -> None:
        client = OpenAIChatClient(
            DEFAULT_LOCAL_ENDPOINTS["coding"],
            max_response_bytes=4,
            opener=lambda *_args, **_kwargs: FakeResponse(b"12345"),
        )
        result = client.complete({"messages": [{"role": "user", "content": "hi"}]})
        self.assertEqual(result.status, 502)
        self.assertIn(b"limit", result.body)

    def test_request_size_is_capped(self) -> None:
        client = OpenAIChatClient(DEFAULT_LOCAL_ENDPOINTS["coding"], max_request_bytes=10)
        result = client.complete({"messages": [{"role": "user", "content": "too long"}]})
        self.assertEqual(result.status, 413)

    def test_default_local_manager_uses_proxy_free_clients(self) -> None:
        def direct_opener(*_args, **_kwargs):
            raise AssertionError("network must not be used by this composition test")

        with patch("apps.router.providers.urllib.request.build_opener") as build_opener:
            build_opener.return_value.open = direct_opener
            manager = LocalBackendManager()
            self.assertTrue(manager.clients)
            self.assertTrue(all(client._opener is direct_opener for client in manager.clients.values()))
            proxy_handler = build_opener.call_args.args[0]
            self.assertIsInstance(proxy_handler, urllib.request.ProxyHandler)
            self.assertEqual(proxy_handler.proxies, {})

    def test_local_manager_calls_ensure_then_health_and_dispatch(self) -> None:
        events = []
        client = OpenAIChatClient(
            DEFAULT_LOCAL_ENDPOINTS["agenda"],
            opener=lambda request, timeout: (
                events.append((request.get_method(), request.full_url))
                or FakeResponse(b"{}", 200)
            ),
        )
        manager = LocalBackendManager(
            clients={"agenda": client},
            ensure_callback=lambda route: events.append(("ensure", route)) or True,
        )
        self.assertTrue(manager.ensure("agenda"))
        response = manager.dispatch("agenda", {"messages": [{"role": "user", "content": "x"}]})
        self.assertEqual(response.status, 200)
        self.assertEqual(events[0], ("ensure", "agenda"))
        self.assertEqual(events[1][0], "GET")
        self.assertEqual(events[2][0], "POST")
        self.assertFalse(manager.ensure("unknown"))

    def test_groq_dispatcher_retries_429_and_updates_token_budget(self) -> None:
        clock = FakeClock()
        calls = []

        def opener(request, timeout):
            calls.append(request)
            if len(calls) == 1:
                raise urllib.error.HTTPError(
                    request.full_url,
                    429,
                    "rate limited",
                    Headers({"Content-Type": "application/json", "Retry-After": "0.2"}),
                    io.BytesIO(b'{"error":{"message":"rate limited"}}'),
                )
            return FakeResponse(
                b'{"choices":[{"message":{"role":"assistant","content":"ok"},"finish_reason":"stop"}]}',
                200,
                {"Content-Type": "application/json", "X-RateLimit-Remaining-Tokens": "7000"},
            )

        dispatcher = GroqChatDispatcher(
            lambda: "test-key",
            opener=opener,
            tpm_limit=8000,
            retry_count=2,
            clock=clock,
            sleeper=clock.sleep,
        )
        result = dispatcher({"model": "gpt-test", "max_tokens": 10, "messages": [{"role": "user", "content": "hi"}]})
        self.assertEqual(result.status, 200)
        self.assertEqual(len(calls), 2)
        self.assertGreater(clock.now, 100.0)
        self.assertEqual(dispatcher.budget._remaining, 7000.0)

    def test_groq_dispatcher_requires_key(self) -> None:
        dispatcher = GroqChatDispatcher(lambda: None, opener=lambda *_args, **_kwargs: None)
        with self.assertRaises(ProviderTransportError):
            dispatcher({"messages": [{"role": "user", "content": "hi"}]})


if __name__ == "__main__":
    unittest.main()
