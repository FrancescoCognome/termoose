import json
import unittest
from unittest.mock import patch

from coordination.worker.android_bridge import (
    AndroidBridgeClient,
    AndroidBridgeProtocolError,
    AndroidBridgeRemoteError,
    AndroidBridgeTimeoutError,
    AndroidBridgeTransportError,
    MAX_RESPONSE_BYTES,
    PROTOCOL_VERSION,
)


class FakeTransport:
    def __init__(self, response_factory=None, error=None):
        self.response_factory = response_factory
        self.error = error
        self.request = None
        self.timeout_seconds = None
        self.calls = 0

    def exchange(self, request, *, timeout_seconds):
        self.calls += 1
        self.request = request
        self.timeout_seconds = timeout_seconds
        if self.error is not None:
            raise self.error
        message = json.loads(request.decode("utf-8"))
        return self.response_factory(message)


def response_for(request, *, result=None, **overrides):
    response = {
        "protocol_version": PROTOCOL_VERSION,
        "request_id": request["request_id"],
        "nonce": request["nonce"],
        "status": "ok",
        "result": result or {"bridge_state": "ready"},
    }
    response.update(overrides)
    return json.dumps(response, sort_keys=True, separators=(",", ":")).encode()


class AndroidBridgeProtocolTests(unittest.TestCase):
    def test_status_request_is_bounded_and_contains_no_task_or_command_payload(self):
        transport = FakeTransport(lambda request: response_for(request))
        result = AndroidBridgeClient(transport).request("status")

        self.assertEqual("ready", result.bridge_state)
        request = json.loads(transport.request.decode("utf-8"))
        self.assertEqual(
            {"protocol_version", "request_id", "nonce", "operation", "expires_at"},
            set(request),
        )
        self.assertEqual("status", request["operation"])
        self.assertEqual(PROTOCOL_VERSION, request["protocol_version"])
        self.assertEqual(32, len(request["request_id"]))
        self.assertEqual(64, len(request["nonce"]))
        self.assertTrue(all(c in "0123456789abcdef" for c in request["nonce"]))
        self.assertEqual(3.0, transport.timeout_seconds)

    def test_isolated_probe_returns_only_validated_process_metadata(self):
        transport = FakeTransport(
            lambda request: response_for(
                request,
                result={
                    "host_uid": 10243,
                    "isolated_uid": 99120,
                    "isolated_pid": 31153,
                    "service_protocol_version": PROTOCOL_VERSION,
                },
            )
        )
        result = AndroidBridgeClient(transport).request("isolated_probe")
        self.assertEqual(10243, result.host_uid)
        self.assertEqual(99120, result.isolated_uid)
        self.assertEqual(31153, result.isolated_pid)

    def test_arbitrary_operation_is_rejected_before_transport(self):
        transport = FakeTransport(lambda request: response_for(request))
        with self.assertRaises(AndroidBridgeProtocolError):
            AndroidBridgeClient(transport).request("execute")
        self.assertEqual(0, transport.calls)

    def test_response_request_id_must_match_current_request(self):
        def factory(request):
            return response_for(request, request_id="0" * 32)
        with self.assertRaises(AndroidBridgeProtocolError):
            AndroidBridgeClient(FakeTransport(factory)).request("status")

    def test_response_nonce_must_match_current_one_shot_nonce(self):
        def factory(request):
            return response_for(request, nonce="0" * 64)
        with self.assertRaises(AndroidBridgeProtocolError):
            AndroidBridgeClient(FakeTransport(factory)).request("status")

    def test_protocol_version_mismatch_is_rejected(self):
        def factory(request):
            return response_for(request, protocol_version=2)
        with self.assertRaises(AndroidBridgeProtocolError):
            AndroidBridgeClient(FakeTransport(factory)).request("status")

    def test_unknown_response_fields_are_rejected(self):
        def factory(request):
            return response_for(request, debug_dump="must-not-be-accepted")
        with self.assertRaises(AndroidBridgeProtocolError):
            AndroidBridgeClient(FakeTransport(factory)).request("status")

    def test_duplicate_json_keys_are_rejected(self):
        def factory(request):
            return (
                '{"protocol_version":1,"request_id":"' + request["request_id"]
                + '","nonce":"' + request["nonce"]
                + '","status":"ok","status":"error","result":{"bridge_state":"ready"}}'
            ).encode()
        with self.assertRaises(AndroidBridgeProtocolError):
            AndroidBridgeClient(FakeTransport(factory)).request("status")

    def test_oversized_response_is_rejected(self):
        transport = FakeTransport(lambda request: b" " * (MAX_RESPONSE_BYTES + 1))
        with self.assertRaises(AndroidBridgeProtocolError):
            AndroidBridgeClient(transport).request("status")

    def test_isolated_identity_rejects_same_uid_and_boolean_values(self):
        same_uid = FakeTransport(
            lambda request: response_for(
                request,
                result={
                    "host_uid": 99120,
                    "isolated_uid": 99120,
                    "isolated_pid": 31153,
                    "service_protocol_version": 1,
                },
            )
        )
        with self.assertRaises(AndroidBridgeProtocolError):
            AndroidBridgeClient(same_uid).request("isolated_probe")

        boolean_uid = FakeTransport(
            lambda request: response_for(
                request,
                result={
                    "host_uid": True,
                    "isolated_uid": 99120,
                    "isolated_pid": 31153,
                    "service_protocol_version": 1,
                },
            )
        )
        with self.assertRaises(AndroidBridgeProtocolError):
            AndroidBridgeClient(boolean_uid).request("isolated_probe")

    def test_remote_rejection_is_not_reported_as_success(self):
        def factory(request):
            return response_for(request, status="error")
        with self.assertRaises(AndroidBridgeRemoteError):
            AndroidBridgeClient(FakeTransport(factory)).request("status")

    def test_transport_timeout_is_normalized(self):
        transport = FakeTransport(error=TimeoutError())
        with self.assertRaises(AndroidBridgeTimeoutError):
            AndroidBridgeClient(transport).request("status")

    def test_transport_receives_bounded_timeout(self):
        transport = FakeTransport(lambda request: response_for(request))
        AndroidBridgeClient(transport, timeout_seconds=4.5).request("status")
        self.assertEqual(4.5, transport.timeout_seconds)

    def test_response_after_capability_expiry_is_rejected(self):
        transport = FakeTransport(lambda request: response_for(request))
        with patch("coordination.worker.android_bridge.time.time", side_effect=[100, 131]):
            with self.assertRaises(AndroidBridgeTimeoutError):
                AndroidBridgeClient(transport, ttl_seconds=30).request("status")

    def test_non_bytes_transport_result_is_rejected(self):
        transport = FakeTransport(lambda request: "{not bytes}")
        with self.assertRaises(AndroidBridgeTransportError):
            AndroidBridgeClient(transport).request("status")

    def test_invalid_timeout_and_ttl_are_rejected(self):
        transport = FakeTransport(lambda request: response_for(request))
        with self.assertRaises(ValueError):
            AndroidBridgeClient(transport, timeout_seconds=0)
        with self.assertRaises(ValueError):
            AndroidBridgeClient(transport, timeout_seconds=11)
        with self.assertRaises(ValueError):
            AndroidBridgeClient(transport, ttl_seconds=31)


if __name__ == "__main__":
    unittest.main()
