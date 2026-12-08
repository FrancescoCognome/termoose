"""Offline tests for the one-shot provider-backed smoke path."""
from __future__ import annotations
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from coordination.worker.goose_executor import GooseExecutionError
from coordination.worker.provider_smoke import (
    PROVIDER_SMOKE_MARKER, provider_smoke_router_config, run_provider_backed_synthetic_smoke,
    run_smoke_on_application,
)

class ProviderBackedSmokeTests(unittest.TestCase):

    def test_smoke_routes_tool_bearing_requests_to_preflighted_chat_backend(self):
        config = provider_smoke_router_config()
        self.assertEqual(config.local_endpoints["coding"], config.local_endpoints["chat"])
        self.assertEqual(config.local_endpoints["chat"], "http://127.0.0.1:8087/v1/chat/completions")
        self.assertFalse(config.cloud_enabled)
    def _app(self, calls):
        class App:
            _state_lock = threading.Lock()
            _closed = False
            _serving = True
            _trusted_router_credential_provider = staticmethod(lambda: calls.append("credential") or "K" * 40)
            server = type("Server", (), {"server_address": ("127.0.0.1", 9000)})()
            backends = type("Backends", (), {"ensure": staticmethod(lambda _route: True)})()
        return App()

    def test_smoke_checks_grant_before_reading_router_credential(self):
        calls = []
        with self.assertRaises(GooseExecutionError):
            run_smoke_on_application(self._app(calls), goose_bin="/unused",
                authorize_provider_smoke=False, acknowledge_unconfined_risk=True)
        self.assertEqual(calls, [])

    def test_smoke_passes_credential_to_broker_path_without_task_gate(self):
        calls = []
        with (
            patch("coordination.worker.provider_smoke.require_goose_invocation_gate"),
            patch("coordination.worker.provider_smoke.run_provider_backed_synthetic_smoke",
                  return_value={"status": "passed"}) as smoke,
        ):
            result = run_smoke_on_application(self._app(calls), goose_bin="/pinned",
                authorize_provider_smoke=True, acknowledge_unconfined_risk=True)
        self.assertEqual(result["status"], "passed")
        self.assertEqual(calls, ["credential"])
        self.assertEqual(smoke.call_args.kwargs["upstream_token"], "K" * 40)
        self.assertEqual(smoke.call_args.kwargs["upstream_base_url"], "http://127.0.0.1:9000")

    def test_provider_smoke_uses_fixed_prompt_and_releases_broker(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary) / "home"
            prefix = Path(temporary) / "prefix"
            home.mkdir(mode=0o700)
            prefix.mkdir(mode=0o700)
            captured = {}
            class FakeBroker:
                def __init__(self, **kwargs):
                    self.kwargs = kwargs
                    self._closed = False
                    self.session_token = "temporary-session-token"
                    self.upstream_token = kwargs["upstream_token"]
                    self.completion_requests = 0
                    self.diagnostics = {
                        "model_list_attempts": 0,
                        "model_list_requests": 0,
                        "model_list_rejections": {},
                        "other_get_routes": 0,
                        "completion_attempts": 0,
                        "completion_requests": 0,
                        "completion_rejections": {},
                        "other_post_routes": 0,
                    }
                def __enter__(self): return self
                def __exit__(self, *_args):
                    self._closed = True
                    self.session_token = ""
                    self.upstream_token = ""
                def provider_config(self): return {"base_url": "http://127.0.0.1:1/v1/chat/completions"}
                def goose_environment(self): return {"TAB_PROVIDER_SESSION_TOKEN": self.session_token}
            def fake_run(**kwargs):
                captured["prompt"] = kwargs["prompt"]
                captured["workspace"] = kwargs["workspace"]
                kwargs["provider_broker"].completion_requests += 1
                return 0, 10, len(PROVIDER_SMOKE_MARKER), PROVIDER_SMOKE_MARKER.encode()
            with (
                patch("coordination.worker.provider_smoke.android_user_id", return_value=0),
                patch("coordination.worker.provider_smoke.preflight_goose_metadata", return_value=("1.60.2", "--no-session --max-turns")),
                patch("coordination.worker.provider_smoke._validate_home_and_binary",
                      return_value=(home, prefix, home / "goose-official-staging-v1.60.2-retry/payload/goose")),
                patch("coordination.worker.provider_smoke.ProviderSessionBroker", FakeBroker),
                patch("coordination.worker.provider_smoke._run_goose_process", side_effect=fake_run),
            ):
                result = run_provider_backed_synthetic_smoke(
                    goose_bin=home / "goose-official-staging-v1.60.2-retry/payload/goose",
                    upstream_base_url="http://127.0.0.1:8080", upstream_token="U" * 40,
                    authorize_provider_smoke=True, acknowledge_unconfined_risk=True)
            self.assertEqual(result["status"], "passed")
            self.assertEqual(result["completion_requests"], 1)
            self.assertFalse(result["execution_gate_opened"])
            self.assertFalse(result["task_fetched_or_executed"])
            self.assertFalse(result["upstream_credential_passed_to_goose"])
            self.assertIn("Do not call tools", captured["prompt"])

if __name__ == "__main__":
    unittest.main()
