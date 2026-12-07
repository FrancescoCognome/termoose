"""Offline tests for router application composition."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from coordination.worker.goose_executor import GooseExecutionError
from coordination.worker.policy import LocalPolicy

from apps.router.application import RouterRuntimeConfig, build_application
from apps.router.providers import GroqChatDispatcher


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

    def test_trusted_tab_launcher_checks_gate_before_reading_router_credential(self) -> None:
        calls = []
        app = build_application(
            RouterRuntimeConfig(port=0),
            router_auth_token_provider=lambda: calls.append("credential") or "K" * 40,
        )
        try:
            app._serving = True
            with self.assertRaises(GooseExecutionError):
                app.execute_tab_task(
                    object(), policy=object(), policy_path="/private/policy.json",
                    task_id="TAB-20261207-001", goose_bin="/private/goose",
                )
            self.assertEqual(calls, [])
        finally:
            app._serving = False
            app.shutdown()

    def test_trusted_tab_launcher_passes_router_credential_in_memory(self) -> None:
        app = build_application(
            RouterRuntimeConfig(port=0),
            router_auth_token_provider=lambda: "K" * 40,
        )
        try:
            app._serving = True
            with (
                patch("coordination.worker.goose_executor.require_goose_execution_gate"),
                patch("coordination.worker.execution.execute_task_once",
                      return_value={"status": "synthetic-mock"}) as execute,
            ):
                policy = LocalPolicy(
                    policy_id="test-tab-policy",
                    allowed_checks=("workspace-integrity", "path-scope", "secret-scan"),
                    allowed_include=("docs/**",),
                    required_checks=("workspace-integrity", "path-scope", "secret-scan"),
                    expected_android_user_id=0,
                    allow_goose_execution=True,
                )
                result = app.execute_tab_task(
                    object(), policy=policy, policy_path="/private/policy.json",
                    task_id="TAB-20261207-001", goose_bin="/private/goose",
                    supervisor_authorized=True, acknowledge_unconfined_risk=True,
                )
            self.assertEqual(result["status"], "synthetic-mock")
            kwargs = execute.call_args.kwargs
            self.assertEqual(kwargs["provider_credential"], "K" * 40)
            self.assertEqual(kwargs["provider_base_url"],
                             f"http://127.0.0.1:{app.server.server_address[1]}")
            self.assertEqual(kwargs["provider_model"], "kai-router")
            self.assertNotIn("K" * 40, repr(app))
        finally:
            app._serving = False
            app.shutdown()

    def test_trusted_tab_launcher_rejects_disabled_policy_before_reading_credential(self) -> None:
        calls = []
        app = build_application(
            RouterRuntimeConfig(port=0),
            router_auth_token_provider=lambda: calls.append("credential") or "K" * 40,
        )
        try:
            app._serving = True
            with patch("coordination.worker.goose_executor.require_goose_execution_gate"):
                with self.assertRaises(GooseExecutionError):
                    app.execute_tab_task(
                        object(), policy=object(), policy_path="/private/policy.json",
                        task_id="TAB-20261207-001", goose_bin="/private/goose",
                        supervisor_authorized=True, acknowledge_unconfined_risk=True,
                    )
            self.assertEqual(calls, [])
        finally:
            app._serving = False
            app.shutdown()

    def test_rejects_non_loopback_bind(self) -> None:
        with self.assertRaises(ValueError):
            RouterRuntimeConfig(host="0.0.0.0")

    def test_cloud_requires_explicit_credential_provider(self) -> None:
        with self.assertRaises(ValueError):
            build_application(RouterRuntimeConfig(port=0, cloud_enabled=True))

    def test_cloud_dispatcher_is_composed_when_enabled(self) -> None:
        app = build_application(
            RouterRuntimeConfig(port=0, cloud_enabled=True),
            api_key_provider=lambda: "test-key",
            opener=lambda *_args, **_kwargs: None,
        )
        try:
            self.assertIsInstance(app.dispatcher.cloud_dispatcher, GroqChatDispatcher)
        finally:
            app.shutdown()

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
