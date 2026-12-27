import io
import json
import threading
from contextlib import redirect_stderr
from unittest.mock import patch
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from coordination.worker.goose_executor import (
    GOOSE_EXECUTION_GATE_PASSED,
    GOOSE_INVOCATION_GATE_PASSED,
    preflight_goose_metadata,
    GooseExecutionError,
    _validate_synthetic_openai_host,
    _synthetic_provider_environment,
)
from coordination.worker.goose_metadata_preflight import main as metadata_preflight_main
from coordination.worker.goose_synthetic_smoke import (
    main as synthetic_smoke_main,
    run_synthetic_smoke,
)
from coordination.worker.goose_synthetic_smoke import (
    SMOKE_MARKER,
    _SyntheticHandler,
)


class SyntheticProviderEnvironmentTests(unittest.TestCase):
    def test_pins_versionless_chat_path_and_drops_legacy_host_override(self):
        environment = _synthetic_provider_environment(
            {
                "GOOSE_DISABLE_KEYRING": "true",
                "OPENAI_HOST": "https://personal.example",
                "OPENAI_BASE_PATH": "v1/chat/completions",
            },
            "http://127.0.0.1:12345",
        )
        self.assertEqual(environment["OPENAI_BASE_URL"], "http://127.0.0.1:12345")
        self.assertNotIn("OPENAI_HOST", environment)
        self.assertEqual(environment["OPENAI_BASE_PATH"], "chat/completions")
        self.assertEqual(environment["GOOSE_PROVIDER"], "openai")
        self.assertEqual(environment["GOOSE_MODEL"], "tab-synthetic")
        self.assertEqual(environment["OPENAI_API_KEY"], "termoose-synthetic-no-secret")
        self.assertEqual(environment["GOOSE_DISABLE_KEYRING"], "true")

    def test_rejects_non_loopback_base_url(self):
        with self.assertRaises(GooseExecutionError):
            _synthetic_provider_environment({}, "http://example.com:12345")


class SyntheticOpenAIHostTests(unittest.TestCase):
    def test_accepts_only_bare_ipv4_loopback_origin(self):
        self.assertEqual(
            _validate_synthetic_openai_host("http://127.0.0.1:12345"),
            "http://127.0.0.1:12345",
        )
        self.assertEqual(
            _validate_synthetic_openai_host("http://127.0.0.1:12345/"),
            "http://127.0.0.1:12345",
        )

    def test_rejects_non_loopback_or_non_origin_urls(self):
        invalid = (
            "https://127.0.0.1:12345",
            "http://localhost:12345",
            "http://0.0.0.0:12345",
            "http://127.0.0.2:12345",
            "http://127.0.0.1",
            "http://127.0.0.1:12345/v1",
            "http://user@127.0.0.1:12345",
            "http://127.0.0.1:12345?api_key=x",
            "http://127.0.0.1:12345#fragment",
        )
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(GooseExecutionError):
                    _validate_synthetic_openai_host(value)


class SyntheticSmokeAuthorizationTests(unittest.TestCase):
    def test_requires_both_explicit_one_shot_authorizations(self):
        with self.assertRaisesRegex(GooseExecutionError, "separate one-shot supervisor authorization"):
            run_synthetic_smoke(
                goose_bin="/unused",
                authorize_synthetic_smoke=False,
                acknowledge_unconfined_risk=True,
            )

    def test_synthetic_smoke_does_not_open_task_execution_gate(self):
        self.assertIs(GOOSE_EXECUTION_GATE_PASSED, False)


    def test_synthetic_smoke_static_gate_blocks_before_any_goose_probe(self):
        self.assertIs(GOOSE_INVOCATION_GATE_PASSED, False)
        with patch("coordination.worker.goose_synthetic_smoke.preflight_goose_metadata") as preflight, patch(
            "coordination.worker.goose_synthetic_smoke.android_user_id"
        ) as user_id:
            with self.assertRaisesRegex(GooseExecutionError, "invocation gate closed"):
                run_synthetic_smoke(goose_bin="/unused", authorize_synthetic_smoke=True, acknowledge_unconfined_risk=True)
        preflight.assert_not_called()
        user_id.assert_not_called()

    def test_metadata_preflight_static_gate_blocks_before_uid_or_path_probe(self):
        with patch("coordination.worker.goose_executor.android_user_id") as user_id, patch(
            "coordination.worker.goose_executor._validate_home_and_binary"
        ) as validate_binary:
            with self.assertRaisesRegex(GooseExecutionError, "invocation gate closed"):
                preflight_goose_metadata(goose_bin="/unused", supervisor_authorized=True, acknowledge_unconfined_risk=True)
        user_id.assert_not_called()
        validate_binary.assert_not_called()

class SyntheticOpenAIHandlerTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _SyntheticHandler)
        self.server.daemon_threads = True
        self.server.synthetic_calls = 0
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/chat/completions"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, *, key="termoose-synthetic-no-secret", path=None):
        body = json.dumps({
            "model": "tab-synthetic",
            "stream": True,
            "messages": [{"role": "user", "content": "Reply exactly: " + SMOKE_MARKER}],
        }).encode("utf-8")
        request = Request(
            path or self.url,
            data=body,
            headers={
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urlopen(request, timeout=3) as response:
            return response.headers.get_content_type(), response.read().decode("utf-8")

    def test_returns_openai_compatible_sse_and_records_one_call(self):
        content_type, output = self.request()
        self.assertEqual(content_type, "text/event-stream")
        self.assertIn(SMOKE_MARKER, output)
        self.assertIn("data: [DONE]", output)
        self.assertEqual(self.server.synthetic_calls, 1)

    def test_rejects_any_non_synthetic_api_key(self):
        with self.assertRaises(HTTPError) as caught:
            self.request(key="real-looking-key")
        self.assertEqual(caught.exception.code, 401)
        self.assertEqual(self.server.synthetic_calls, 0)


class MetadataPreflightCliGateTests(unittest.TestCase):
    def test_explicit_cli_flags_still_cannot_bypass_closed_invocation_gate(self):
        stderr = io.StringIO()
        with (
            patch("coordination.worker.goose_executor.GOOSE_INVOCATION_GATE_PASSED", False),
            patch("coordination.worker.goose_executor.android_user_id") as user_id,
            patch("coordination.worker.goose_executor._validate_home_and_binary") as validate_binary,
            redirect_stderr(stderr),
        ):
            result = metadata_preflight_main([
                "--goose-bin", "/unused/goose",
                "--authorize-metadata-preflight",
                "--acknowledge-unconfined-risk",
            ])
        self.assertEqual(result, 2)
        self.assertIn("invocation gate closed", stderr.getvalue())
        user_id.assert_not_called()
        validate_binary.assert_not_called()

    def test_cli_requires_both_one_shot_acknowledgement_flags(self):
        stderr = io.StringIO()
        with (
            patch("coordination.worker.goose_metadata_preflight.preflight_goose_metadata") as preflight,
            redirect_stderr(stderr),
        ):
            with self.assertRaises(SystemExit) as caught:
                metadata_preflight_main(["--goose-bin", "/unused/goose"])
        self.assertEqual(caught.exception.code, 2)
        preflight.assert_not_called()


class SyntheticSmokeCliGateTests(unittest.TestCase):
    def test_explicit_cli_flags_do_not_bypass_closed_invocation_gate(self):
        stderr = io.StringIO()
        with (
            patch("coordination.worker.goose_executor.GOOSE_INVOCATION_GATE_PASSED", False),
            patch("coordination.worker.goose_synthetic_smoke.android_user_id") as user_id,
            patch("coordination.worker.goose_synthetic_smoke.preflight_goose_metadata") as preflight,
            patch("coordination.worker.goose_synthetic_smoke._run_goose_process") as runner,
            redirect_stderr(stderr),
        ):
            result = synthetic_smoke_main([
                "--goose-bin", "/unused/goose",
                "--authorize-synthetic-smoke",
                "--acknowledge-unconfined-risk",
            ])
        self.assertEqual(result, 2)
        self.assertIn("invocation gate closed", stderr.getvalue())
        user_id.assert_not_called()
        preflight.assert_not_called()
        runner.assert_not_called()

    def test_cli_requires_both_one_shot_acknowledgement_flags(self):
        stderr = io.StringIO()
        with (
            patch("coordination.worker.goose_synthetic_smoke.run_synthetic_smoke") as smoke,
            redirect_stderr(stderr),
        ):
            with self.assertRaises(SystemExit) as caught:
                synthetic_smoke_main(["--goose-bin", "/unused/goose"])
        self.assertEqual(caught.exception.code, 2)
        smoke.assert_not_called()


if __name__ == "__main__":
    unittest.main()
