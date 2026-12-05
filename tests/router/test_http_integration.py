"""Loopback-only end-to-end test of the composed HTTP router application."""
from __future__ import annotations

import http.client
import json
import threading
import unittest

from apps.router.application import RouterRuntimeConfig, build_application


class FakeResponse:
    def __init__(self, body: bytes, status: int = 200, headers=None) -> None:
        self.body = body
        self.status = status
        self.headers = headers or {"Content-Type": "application/json"}
        self.closed = False

    def read(self, size=-1):
        return self.body[:size]

    def getcode(self):
        return self.status

    def close(self):
        self.closed = True


class RouterHTTPIntegrationTests(unittest.TestCase):
    def test_composed_application_handles_chat_and_health_over_loopback(self) -> None:
        requests = []

        def opener(request, timeout):
            requests.append((request.get_method(), request.full_url))
            if request.full_url.endswith("/v1/systemone"):
                body = json.dumps({
                    "answers": {
                        "intent": {
                            "choice": "chat",
                            "probabilities": {"chat": 0.97},
                        }
                    }
                }).encode()
                return FakeResponse(body)
            if request.full_url.endswith("/health"):
                return FakeResponse(b'{"status":"ok"}')
            if request.full_url.endswith("/v1/chat/completions"):
                body = json.dumps({
                    "id": "chat-e2e",
                    "object": "chat.completion",
                    "choices": [{
                        "index": 0,
                        "message": {"role": "assistant", "content": "risposta di test"},
                        "finish_reason": "stop",
                    }],
                }).encode()
                return FakeResponse(body)
            raise AssertionError("unexpected URL")

        router_token = "test-router-token"
        app = build_application(
            RouterRuntimeConfig(port=0),
            router_auth_token_provider=lambda: router_token,
            opener=opener,
        )
        thread = threading.Thread(target=app.serve_forever, daemon=True)
        thread.start()
        connection = http.client.HTTPConnection("127.0.0.1", app.server.server_address[1], timeout=5)
        try:
            connection.request("GET", "/v1/models")
            unauthorized_models = connection.getresponse()
            self.assertEqual(unauthorized_models.status, 401)
            unauthorized_models.read()
            self.assertEqual(requests, [])

            connection.request("GET", "/v1/models", headers={"Authorization": "Bearer wrong-token"})
            invalid_models = connection.getresponse()
            self.assertEqual(invalid_models.status, 401)
            invalid_models.read()
            self.assertEqual(requests, [])

            connection.request("GET", "/v1/models", headers={"Authorization": f"Bearer {router_token}"})
            authorized_models = connection.getresponse()
            self.assertEqual(authorized_models.status, 200)
            self.assertEqual(json.loads(authorized_models.read())["data"][0]["id"], "kai-router")

            request_body = json.dumps({
                "model": "kai-router",
                "messages": [{"role": "user", "content": "ciao"}],
            })
            connection.request(
                "POST",
                "/v1/chat/completions",
                body=request_body,
                headers={"Content-Type": "application/json"},
            )
            unauthorized_chat = connection.getresponse()
            self.assertEqual(unauthorized_chat.status, 401)
            unauthorized_chat.read()
            self.assertEqual(requests, [])
            connection.close()
            connection = http.client.HTTPConnection(
                "127.0.0.1", app.server.server_address[1], timeout=5
            )

            connection.request(
                "POST",
                "/v1/chat/completions",
                body=request_body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {router_token}",
                },
            )
            response = connection.getresponse()
            body = json.loads(response.read().decode("utf-8"))
            self.assertEqual(response.status, 200)
            self.assertEqual(body["choices"][0]["message"]["content"], "risposta di test")
            self.assertIn(("POST", "http://127.0.0.1:8083/v1/systemone"), requests)
            self.assertIn(("GET", "http://127.0.0.1:8087/health"), requests)
            self.assertIn(("POST", "http://127.0.0.1:8087/v1/chat/completions"), requests)

            connection.request("GET", "/status")
            health = connection.getresponse()
            self.assertEqual(health.status, 200)
            self.assertEqual(json.loads(health.read()), {"status": "ok"})
        finally:
            connection.close()
            app.shutdown()
            thread.join(timeout=5)
            self.assertFalse(thread.is_alive())


    def test_api_fails_closed_when_token_provider_is_unavailable(self) -> None:
        def unavailable_token() -> str | None:
            raise RuntimeError("secret provider failure")

        app = build_application(
            RouterRuntimeConfig(port=0),
            router_auth_token_provider=unavailable_token,
            opener=lambda *_args, **_kwargs: None,
        )
        thread = threading.Thread(target=app.serve_forever, daemon=True)
        thread.start()
        connection = http.client.HTTPConnection("127.0.0.1", app.server.server_address[1], timeout=5)
        try:
            connection.request("GET", "/v1/models", headers={"Authorization": "Bearer any-token"})
            response = connection.getresponse()
            self.assertEqual(response.status, 503)
            payload = json.loads(response.read())
            self.assertEqual(payload["error"]["code"], "AUTH_UNAVAILABLE")

            connection.request("GET", "/status")
            health = connection.getresponse()
            self.assertEqual(health.status, 200)
        finally:
            connection.close()
            app.shutdown()
            thread.join(timeout=5)
            self.assertFalse(thread.is_alive())


if __name__ == "__main__":
    unittest.main()
