import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from coordination.worker.android_bridge import AndroidBridgeTransportError
from coordination.worker.android_bridge_cli import main


class AndroidBridgeCliTests(unittest.TestCase):
    def test_default_operation_runs_read_only_isolated_probe(self):
        result = SimpleNamespace(
            operation="isolated_probe",
            bridge_state=None,
            host_uid=10243,
            isolated_uid=99120,
            isolated_pid=31153,
            service_protocol_version=1,
        )
        output = StringIO()
        with (
            patch("coordination.worker.android_bridge_cli.TermuxActivityTransport") as transport,
            patch("coordination.worker.android_bridge_cli.AndroidBridgeClient") as client,
            redirect_stdout(output),
        ):
            client.return_value.request.return_value = result
            code = main([])

        self.assertEqual(0, code)
        transport.assert_called_once_with()
        client.assert_called_once_with(transport.return_value)
        client.return_value.request.assert_called_once_with("isolated_probe")
        payload = json.loads(output.getvalue())
        self.assertEqual("ok", payload["status"])
        self.assertEqual(10243, payload["result"]["host_uid"])
        self.assertEqual(99120, payload["result"]["isolated_uid"])
        self.assertEqual("not-performed", payload["execution"])
        self.assertEqual("not-invoked", payload["goose"])
        self.assertEqual("not-used", payload["network"])

    def test_status_operation_is_explicit_and_read_only(self):
        result = SimpleNamespace(
            operation="status",
            bridge_state="ready",
            host_uid=None,
            isolated_uid=None,
            isolated_pid=None,
            service_protocol_version=None,
        )
        output = StringIO()
        with (
            patch("coordination.worker.android_bridge_cli.TermuxActivityTransport"),
            patch("coordination.worker.android_bridge_cli.AndroidBridgeClient") as client,
            redirect_stdout(output),
        ):
            client.return_value.request.return_value = result
            code = main(["status"])
        self.assertEqual(0, code)
        client.return_value.request.assert_called_once_with("status")
        self.assertEqual("ready", json.loads(output.getvalue())["result"]["bridge_state"])

    def test_transport_failure_returns_bounded_error_without_success_payload(self):
        error = StringIO()
        with (
            patch("coordination.worker.android_bridge_cli.TermuxActivityTransport"),
            patch("coordination.worker.android_bridge_cli.AndroidBridgeClient") as client,
            redirect_stderr(error),
        ):
            client.return_value.request.side_effect = AndroidBridgeTransportError(
                "Android Activity could not be launched"
            )
            code = main([])
        self.assertEqual(2, code)
        self.assertIn("TAB BRIDGE ERROR:", error.getvalue())
        self.assertNotIn('"status": "ok"', error.getvalue())


if __name__ == "__main__":
    unittest.main()
