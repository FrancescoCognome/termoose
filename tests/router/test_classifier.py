"""Offline tests for the d1 systemone classifier client."""
from __future__ import annotations

import json
import os
import threading
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from apps.router.classifier import (
    DEFAULT_D1_ENDPOINT,
    ClassifierError,
    D1Classifier,
)


class FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload
        self.closed = False

    def read(self, size: int = -1) -> bytes:
        return self.payload[:size]

    def close(self) -> None:
        self.closed = True


class ClassifierTests(unittest.TestCase):
    def test_builds_expected_systemone_payload(self) -> None:
        payload = D1Classifier.build_payload("crea un evento")
        self.assertIn("crea un evento", payload["state"])
        self.assertEqual(payload["questions"]["intent"]["type"], "choice")
        self.assertIn("agenda", payload["questions"]["intent"]["criteria"])

    def test_parses_choice_and_probability(self) -> None:
        response = FakeResponse(json.dumps({
            "answers": {"intent": {"choice": "agenda", "probabilities": {"agenda": 0.91, "chat": 0.09}}}
        }).encode())
        seen = {}

        def opener(request, timeout):
            seen["url"] = request.full_url
            seen["timeout"] = timeout
            seen["body"] = json.loads(request.data.decode())
            return response

        result = D1Classifier(opener=opener).classify("crea un evento")
        self.assertEqual(result.choice, "agenda")
        self.assertAlmostEqual(result.confidence, 0.91)
        self.assertEqual(seen["url"], DEFAULT_D1_ENDPOINT)
        self.assertEqual(seen["timeout"], 120.0)
        self.assertTrue(response.closed)

    def test_rejects_bad_response_shape(self) -> None:
        for raw in (b"not-json", b'{"answers":{}}'):
            classifier = D1Classifier(opener=lambda *_args, **_kwargs: FakeResponse(raw))
            with self.subTest(raw=raw):
                with self.assertRaises(ClassifierError):
                    classifier.classify("hello")

    def test_rejects_invalid_probability(self) -> None:
        raw = json.dumps({
            "answers": {"intent": {"choice": "agenda", "probabilities": {"agenda": 1.5}}}
        }).encode()
        with self.assertRaises(ClassifierError):
            D1Classifier(opener=lambda *_args, **_kwargs: FakeResponse(raw)).classify("hello")

    def test_network_failure_is_normalized(self) -> None:
        def fail(*_args, **_kwargs):
            raise TimeoutError("secret details")

        with self.assertRaisesRegex(ClassifierError, "request failed"):
            D1Classifier(opener=fail).classify("hello")

    def test_root_endpoint_gets_systemone_path(self) -> None:
        classifier = D1Classifier(endpoint="http://127.0.0.1:8083")
        self.assertEqual(classifier.endpoint, DEFAULT_D1_ENDPOINT)

    def test_only_loopback_endpoint_is_accepted(self) -> None:
        for endpoint in (
            "https://127.0.0.1:8083/v1/systemone",
            "http://example.com:8083/v1/systemone",
            "http://127.0.0.1:8083/other",
            "http://user:pass@127.0.0.1:8083/v1/systemone",
        ):
            with self.subTest(endpoint=endpoint):
                with self.assertRaises(ValueError):
                    D1Classifier(endpoint=endpoint)

    def test_default_opener_bypasses_environment_proxy(self) -> None:
        target_hits: list[bytes] = []
        proxy_hits: list[bytes] = []
        response_body = json.dumps({
            "answers": {
                "intent": {
                    "choice": "agenda",
                    "probabilities": {"agenda": 0.9},
                }
            }
        }).encode("utf-8")

        class ClassifierHandler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                target_hits.append(self.rfile.read(length))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response_body)))
                self.end_headers()
                self.wfile.write(response_body)

            def log_message(self, *_args) -> None:
                pass

        class ProxyHandler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                proxy_hits.append(self.rfile.read(length))
                self.send_response(502)
                self.end_headers()

            def log_message(self, *_args) -> None:
                pass

        target = HTTPServer(("127.0.0.1", 0), ClassifierHandler)
        proxy = HTTPServer(("127.0.0.1", 0), ProxyHandler)
        servers = (target, proxy)
        threads = [
            threading.Thread(target=server.serve_forever, daemon=True)
            for server in servers
        ]
        for thread in threads:
            thread.start()
        try:
            proxy_url = f"http://127.0.0.1:{proxy.server_port}"
            with (
                patch.dict(os.environ, {
                    "http_proxy": proxy_url,
                    "HTTP_PROXY": proxy_url,
                    "no_proxy": "",
                    "NO_PROXY": "",
                }),
                patch.object(urllib.request, "_opener", None),
            ):
                classifier = D1Classifier(
                    endpoint=f"http://127.0.0.1:{target.server_port}/v1/systemone"
                )
                result = classifier.classify("test prompt")

            self.assertEqual(result.choice, "agenda")
            self.assertEqual(len(target_hits), 1)
            self.assertIn(b"test prompt", target_hits[0])
            self.assertEqual(proxy_hits, [])
        finally:
            for server in servers:
                server.shutdown()
                server.server_close()
            for thread in threads:
                thread.join(timeout=2)

    def test_truncates_input_to_documented_context_window(self) -> None:
        payload = D1Classifier.build_payload("x" * 1000)
        self.assertLessEqual(len(payload["state"]), 620)


if __name__ == "__main__":
    unittest.main()
