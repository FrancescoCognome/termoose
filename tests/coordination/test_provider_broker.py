from __future__ import annotations

import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import unittest

from coordination.worker.provider_broker import (
    MAX_REQUEST_BYTES,
    ProviderBrokerError,
    ProviderSessionBroker,
)


class _FakeRouterHandler(BaseHTTPRequestHandler):
    def log_message(self, _format: str, *_args: object) -> None:
        return

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        self.server.received_auth = self.headers.get("Authorization")  # type: ignore[attr-defined]
        self.server.received_body = self.rfile.read(length)  # type: ignore[attr-defined]
        body = getattr(self.server, "response_body", b'{"id":"fake","choices":[]}')
        self.send_response(getattr(self.server, "response_status", 200))
        self.send_header("Content-Type", "application/json")
        if getattr(self.server, "response_status", 200) == 302:
            self.send_header("Location", "http://example.invalid/")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class ProviderSessionBrokerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.upstream = ThreadingHTTPServer(("127.0.0.1", 0), _FakeRouterHandler)
        self.upstream.daemon_threads = True
        self.upstream_thread = threading.Thread(target=self.upstream.serve_forever, daemon=True)
        self.upstream_thread.start()
        self.upstream_token = "U" * 40
        self.model = "kai-router"
        self.base_url = f"http://127.0.0.1:{self.upstream.server_address[1]}"

    def tearDown(self) -> None:
        self.upstream.shutdown()
        self.upstream_thread.join(timeout=5)
        self.upstream.server_close()

    def _broker(self) -> ProviderSessionBroker:
        return ProviderSessionBroker(
            upstream_base_url=self.base_url,
            upstream_token=self.upstream_token,
            model=self.model,
            timeout_seconds=5,
        )

    def test_readiness_probe_is_excluded_from_client_diagnostics(self) -> None:
        broker = self._broker()
        with broker:
            self.assertEqual(broker.diagnostics, {
                "model_list_attempts": 0,
                "model_list_requests": 0,
                "model_list_rejections": {},
                "other_get_routes": 0,
                "completion_attempts": 0,
                "completion_requests": 0,
                "completion_rejections": {},
                "completion_request_shapes": {},
                "upstream_completion_outcomes": {},
                "upstream_completion_http_statuses": {},
                "upstream_completion_error_codes": {},
                "other_post_routes": 0,
            })

    def test_forwards_only_fixed_chat_route_and_keeps_shared_token_out_of_goose(self) -> None:
        broker = self._broker()
        with broker:
            config = broker.provider_config()
            environment = broker.goose_environment()
            self.assertEqual(config["name"], "tab_session_broker")
            self.assertEqual(config["display_name"], "TAB session broker")
            self.assertEqual(config["api_key_env"], "TAB_PROVIDER_SESSION_TOKEN")
            self.assertEqual(environment["GOOSE_PROVIDER"], "tab_session_broker")
            self.assertEqual(environment["GOOSE_MODEL"], self.model)
            self.assertEqual(environment["TAB_PROVIDER_SESSION_TOKEN"], broker.session_token)
            self.assertNotIn(self.upstream_token, environment.values())
            self.assertNotIn(self.upstream_token, json.dumps(config))

            connection = http.client.HTTPConnection("127.0.0.1", broker.port, timeout=5)
            connection.request(
                "GET", "/v1/models",
                headers={"Authorization": f"Bearer {broker.session_token}"},
            )
            models = connection.getresponse()
            self.assertEqual(models.status, 200)
            model_data = json.loads(models.read())
            self.assertEqual(model_data["data"][0]["id"], self.model)

            body = json.dumps({
                "model": self.model,
                "messages": [{"role": "user", "content": "synthetic"}],
                "stream": False,
            }).encode("utf-8")
            connection.request(
                "POST", "/v1/chat/completions", body=body,
                headers={
                    "Authorization": f"Bearer {broker.session_token}",
                    "Content-Type": "application/json",
                },
            )
            response = connection.getresponse()
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read())["id"], "fake")
            connection.close()
            self.assertEqual(self.upstream.received_auth, f"Bearer {self.upstream_token}")
            self.assertEqual(self.upstream.received_body, body)
            self.assertEqual(broker.diagnostics, {
                "model_list_attempts": 1,
                "model_list_requests": 1,
                "model_list_rejections": {},
                "other_get_routes": 0,
                "completion_attempts": 1,
                "completion_requests": 1,
                "completion_rejections": {},
                "completion_request_shapes": {"{\"assistant_tool_calls\":0,\"message_count\":1,\"role_counts\":{\"assistant\":0,\"developer\":0,\"other\":0,\"system\":0,\"tool\":0,\"user\":1},\"stream\":\"false\",\"tool_choice_kind\":\"absent\",\"tool_count\":0}": 1},
                "upstream_completion_outcomes": {"success": 1},
                "upstream_completion_http_statuses": {},
                "upstream_completion_error_codes": {},
                "other_post_routes": 0,
            })
        self.assertEqual(broker.session_token, "")
        self.assertEqual(broker.upstream_token, "")

    def test_rejects_missing_or_invalid_session_auth_and_unknown_routes(self) -> None:
        broker = self._broker()
        with broker:
            connection = http.client.HTTPConnection("127.0.0.1", broker.port, timeout=5)
            connection.request("GET", "/v1/models")
            unauthorized = connection.getresponse()
            self.assertEqual(unauthorized.status, 401)
            unauthorized.read()
            connection.request(
                "GET", "/v1/models",
                headers={"Authorization": "Bearer invalid"},
            )
            invalid = connection.getresponse()
            self.assertEqual(invalid.status, 401)
            invalid.read()
            connection.request(
                "GET", "/admin",
                headers={"Authorization": f"Bearer {broker.session_token}"},
            )
            missing = connection.getresponse()
            self.assertEqual(missing.status, 404)
            missing.read()
            connection.close()
            self.assertEqual(broker.diagnostics, {
                "model_list_attempts": 2,
                "model_list_requests": 0,
                "model_list_rejections": {"unauthorized": 2},
                "other_get_routes": 1,
                "completion_attempts": 0,
                "completion_requests": 0,
                "completion_rejections": {},
                "completion_request_shapes": {},
                "upstream_completion_outcomes": {},
                "upstream_completion_http_statuses": {},
                "upstream_completion_error_codes": {},
                "other_post_routes": 0,
            })
        self.assertIsNone(getattr(self.upstream, "received_auth", None))

    def test_rejects_wrong_model_streaming_and_oversized_requests(self) -> None:
        broker = self._broker()
        with broker:
            connection = http.client.HTTPConnection("127.0.0.1", broker.port, timeout=5)
            headers = {
                "Authorization": f"Bearer {broker.session_token}",
                "Content-Type": "application/json",
            }
            for body in (
                {"model": "other-model", "messages": []},
                {"model": self.model, "messages": [], "stream": True},
            ):
                connection.request("POST", "/v1/chat/completions", body=json.dumps(body), headers=headers)
                response = connection.getresponse()
                self.assertEqual(response.status, 400)
                response.read()
            connection.putrequest("POST", "/v1/chat/completions")
            connection.putheader("Authorization", f"Bearer {broker.session_token}")
            connection.putheader("Content-Type", "application/json")
            connection.putheader("Content-Length", str(MAX_REQUEST_BYTES + 1))
            connection.endheaders()
            too_large = connection.getresponse()
            self.assertEqual(too_large.status, 413)
            too_large.read()
            connection.close()
            self.assertEqual(broker.diagnostics, {
                "model_list_attempts": 0,
                "model_list_requests": 0,
                "model_list_rejections": {},
                "other_get_routes": 0,
                "completion_attempts": 3,
                "completion_requests": 0,
                "completion_rejections": {
                    "model_mismatch": 1,
                    "request_too_large": 1,
                    "streaming_unsupported": 1,
                },
                "completion_request_shapes": {},
                "upstream_completion_outcomes": {},
                "upstream_completion_http_statuses": {},
                "upstream_completion_error_codes": {},
                "other_post_routes": 0,
            })
        self.assertIsNone(getattr(self.upstream, "received_auth", None))

    def test_hides_upstream_errors_and_blocks_redirects(self) -> None:
        broker = self._broker()
        body = json.dumps({
            "model": self.model, "messages": [{"role": "user", "content": "test"}],
        })
        headers = {
            "Authorization": f"Bearer {broker.session_token}",
            "Content-Type": "application/json",
        }
        try:
            broker.start()
            self.upstream.response_status = 503
            self.upstream.response_body = (
                b'{"error":{"type":"termoose_dispatch_error",'
                b'"code":"BACKEND_UNAVAILABLE","message":"upstream secret detail"}}'
            )
            connection = http.client.HTTPConnection("127.0.0.1", broker.port, timeout=5)
            connection.request("POST", "/v1/chat/completions", body=body, headers=headers)
            response = connection.getresponse()
            payload = response.read().decode("utf-8")
            self.assertEqual(response.status, 502)
            self.assertNotIn("upstream secret detail", payload)

            self.upstream.response_status = 302
            connection.request("POST", "/v1/chat/completions", body=body, headers=headers)
            response = connection.getresponse()
            self.assertEqual(response.status, 502)
            self.assertIn("upstream_redirect_blocked", response.read().decode("utf-8"))
            connection.close()
            self.assertEqual(broker.diagnostics["upstream_completion_outcomes"], {
                "http_5xx": 1, "redirect_blocked": 1,
            })
            self.assertEqual(broker.diagnostics["upstream_completion_http_statuses"], {"503": 1})
            self.assertEqual(broker.diagnostics["upstream_completion_error_codes"], {
                "BACKEND_UNAVAILABLE": 1,
            })
            self.assertEqual(sum(broker.diagnostics["completion_request_shapes"].values()), 2)
        finally:
            broker.close()

    def test_rejects_non_loopback_upstreams_invalid_tokens_and_models(self) -> None:
        with self.assertRaises(ProviderBrokerError):
            ProviderSessionBroker(
                upstream_base_url="http://example.com:8080",
                upstream_token=self.upstream_token,
                model=self.model,
            )
        with self.assertRaises(ProviderBrokerError):
            ProviderSessionBroker(
                upstream_base_url=self.base_url,
                upstream_token="short",
                model=self.model,
            )
        with self.assertRaises(ProviderBrokerError):
            ProviderSessionBroker(
                upstream_base_url=self.base_url,
                upstream_token=self.upstream_token,
                model="../model",
            )


if __name__ == "__main__":
    unittest.main()
