"""Offline tests for router application composition."""
from __future__ import annotations

import unittest
import urllib.request
from unittest.mock import patch

from apps.router.application import RouterRuntimeConfig, build_application
from apps.router.providers import DEFAULT_LOCAL_ENDPOINTS, GroqChatDispatcher


class HealthResponse:
    def getcode(self):
        return 200

    def close(self):
        pass


class ApplicationCompositionTests(unittest.TestCase):
    def test_builds_loopback_http_application_without_starting_it(self) -> None:
        app = build_application(RouterRuntimeConfig(port=0), opener=lambda *_args, **_kwargs: None)
        try:
            self.assertEqual(app.server.server_address[0], "127.0.0.1")
            self.assertGreater(app.server.server_address[1], 0)
            self.assertIsNone(app.supervisor)
        finally:
            app.shutdown()

    def test_rejects_non_loopback_bind(self) -> None:
        with self.assertRaises(ValueError):
            RouterRuntimeConfig(host="0.0.0.0")

    def test_local_backend_endpoints_require_loopback_by_default(self) -> None:
        endpoints = dict(DEFAULT_LOCAL_ENDPOINTS)
        endpoints["coding"] = "https://provider.example/v1/chat/completions"
        with self.assertRaisesRegex(ValueError, "local provider endpoints must use loopback"):
            RouterRuntimeConfig(local_endpoints=endpoints)

    def test_local_endpoints_are_copied_and_immutable_after_validation(self) -> None:
        endpoints = dict(DEFAULT_LOCAL_ENDPOINTS)
        config = RouterRuntimeConfig(local_endpoints=endpoints)

        endpoints["coding"] = "https://provider.example/v1/chat/completions"
        self.assertEqual(config.local_endpoints["coding"], DEFAULT_LOCAL_ENDPOINTS["coding"])
        with self.assertRaises(TypeError):
            config.local_endpoints["coding"] = "https://provider.example/v1/chat/completions"

    def test_process_specs_are_copied_and_immutable_after_validation(self) -> None:
        from apps.router.processes import ProcessSpec

        specs = {}
        config = RouterRuntimeConfig(process_specs=specs)
        spec = ProcessSpec(
            route="coding",
            command=("/usr/bin/llama-server",),
            health_url="http://127.0.0.1:8086/health",
        )

        specs["coding"] = spec
        self.assertNotIn("coding", config.process_specs)
        with self.assertRaises(TypeError):
            config.process_specs["coding"] = spec

    def test_legacy_remote_local_endpoint_requires_explicit_opt_in(self) -> None:
        endpoints = dict(DEFAULT_LOCAL_ENDPOINTS)
        endpoints["coding"] = "https://provider.example/v1/chat/completions"
        config = RouterRuntimeConfig(
            local_endpoints=endpoints,
            allow_non_loopback_local_endpoints=True,
        )
        self.assertTrue(config.allow_non_loopback_local_endpoints)

    def test_cloud_requires_explicit_credential_provider(self) -> None:
        with self.assertRaises(ValueError):
            build_application(RouterRuntimeConfig(port=0, cloud_enabled=True))

    def test_cloud_dispatcher_is_composed_when_enabled(self) -> None:
        app = build_application(
            RouterRuntimeConfig(
                port=0,
                cloud_enabled=True,
                allow_unprotected_cloud_egress=True,
            ),
            api_key_provider=lambda: "test-key",
            opener=lambda *_args, **_kwargs: None,
        )
        try:
            self.assertIsInstance(app.dispatcher.cloud_dispatcher, GroqChatDispatcher)
        finally:
            app.shutdown()

    def test_default_local_clients_bypass_proxies_but_cloud_keeps_default_opener(self) -> None:
        def default_opener(*_args, **_kwargs):
            raise AssertionError("network must not be used by this composition test")

        def direct_opener(*_args, **_kwargs):
            raise AssertionError("network must not be used by this composition test")

        with (
            patch("apps.router.application.urllib.request.urlopen", default_opener),
            patch("apps.router.application.urllib.request.build_opener") as build_opener,
        ):
            build_opener.return_value.open = direct_opener
            app = build_application(
                RouterRuntimeConfig(
                    port=0,
                    cloud_enabled=True,
                    allow_unprotected_cloud_egress=True,
                ),
                api_key_provider=lambda: "test-key",
            )
            try:
                self.assertIs(app.backends.clients["coding"]._opener, direct_opener)
                self.assertIs(app.dispatcher.cloud_dispatcher.client._opener, default_opener)
                self.assertIs(app.dispatcher.classifier._opener, direct_opener)
                proxy_handler = build_opener.call_args.args[0]
                self.assertIsInstance(proxy_handler, urllib.request.ProxyHandler)
                self.assertEqual(proxy_handler.proxies, {})
            finally:
                app.shutdown()

    def test_explicit_local_opener_is_separate_from_external_opener(self) -> None:
        external_calls = []
        local_calls = []

        def external_opener(*args, **kwargs):
            external_calls.append((args, kwargs))
            return HealthResponse()

        def local_opener(*args, **kwargs):
            local_calls.append((args, kwargs))
            return HealthResponse()

        app = build_application(
            RouterRuntimeConfig(
                port=0,
                cloud_enabled=True,
                allow_unprotected_cloud_egress=True,
            ),
            api_key_provider=lambda: "test-key",
            opener=external_opener,
            local_opener=local_opener,
        )
        try:
            self.assertIs(app.backends.clients["coding"]._opener, local_opener)
            self.assertIs(app.dispatcher.cloud_dispatcher.client._opener, external_opener)
            self.assertIs(app.dispatcher.classifier._opener, local_opener)
        finally:
            app.shutdown()

    def test_cloud_pii_gate_is_injected_without_unprotected_bypass(self) -> None:
        class FakePIIGate:
            def prepare(self, body):
                return body, lambda response: response

        gate = FakePIIGate()
        app = build_application(
            RouterRuntimeConfig(port=0, cloud_enabled=True),
            api_key_provider=lambda: "test-key",
            cloud_pii_gate=gate,
        )
        try:
            self.assertIs(app.dispatcher.cloud_pii_gate, gate)
            self.assertFalse(app.dispatcher.allow_unprotected_cloud_egress)
        finally:
            app.shutdown()

    def test_unprotected_cloud_egress_flag_requires_boolean(self) -> None:
        with self.assertRaisesRegex(ValueError, "allow_unprotected_cloud_egress"):
            RouterRuntimeConfig(allow_unprotected_cloud_egress=1)

    def test_process_supervisor_is_composed_from_explicit_specs(self) -> None:
        from apps.router.processes import ProcessSpec
        spec = ProcessSpec(
            route="coding",
            command=("/usr/bin/llama-server", "--port", "8086"),
            health_url="http://127.0.0.1:8086/health",
        )
        app = build_application(
            RouterRuntimeConfig(port=0, process_specs={"coding": spec}),
            opener=lambda *_args, **_kwargs: HealthResponse(),
            health_check=lambda _url: True,
        )
        try:
            self.assertIsNotNone(app.supervisor)
            self.assertTrue(app.backends.ensure("coding"))
        finally:
            app.shutdown()


if __name__ == "__main__":
    unittest.main()
