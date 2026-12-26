"""Mock/offline tests for the fixed-endpoint receipt-only POST transport."""
from __future__ import annotations

import io
import json
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError

from jsonschema import Draft202012Validator, FormatChecker

from coordination.worker.pr_cluster_receipt_publisher import (
    GitHubReceiptCommentPublisher,
    ReceiptPostResult,
    ReceiptPublisherError,
)

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "packages" / "contracts" / "v1"


def load_validator(stem: str):
    schema = json.loads(
        (CONTRACTS / f"{stem}-v1.schema.json").read_text(encoding="utf-8")
    )
    return Draft202012Validator(schema, format_checker=FormatChecker())


def load_example(stem: str) -> dict:
    return json.loads(
        (CONTRACTS / "examples" / "valid" / f"{stem}.json").read_text(encoding="utf-8")
    )


class FakeResponse:
    def __init__(self, raw: bytes, *, status: int = 201):
        self.raw = raw
        self.status = status
        self.read_limit = None

    def read(self, size=-1):
        self.read_limit = size
        return self.raw[:size]

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class FakeOpener:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.request = None
        self.timeout = None
        self.calls = 0

    def open(self, request, timeout):
        self.calls += 1
        self.request = request
        self.timeout = timeout
        if self.error is not None:
            raise self.error
        return self.response


class ReceiptPublisherTransportTests(unittest.TestCase):
    def setUp(self):
        self.request = load_example("tab-pr-cluster-request")
        self.receipt = load_example("tab-pr-cluster-receipt")
        self.request_validator = load_validator("tab-pr-cluster-request")
        self.receipt_validator = load_validator("tab-pr-cluster-receipt")
        self.owner = "FrancescoCognome"
        self.repo = "termoose"
        self.number = self.request["pull_request"]["number"]
        self.token = "synthetic-publisher-token"
        self.url = (
            f"https://github.com/{self.owner}/{self.repo}/pull/{self.number}"
            "#issuecomment-123456"
        )

    def make_client(self, opener, *, owner=None, repo=None, token=None):
        return GitHubReceiptCommentPublisher(
            owner=self.owner if owner is None else owner,
            repo=self.repo if repo is None else repo,
            token=self.token if token is None else token,
            timeout_seconds=9,
            opener=opener,
        )

    def post(self, client, *, request=None, receipt=None):
        return client.post_receipt(
            request=self.request if request is None else request,
            receipt=self.receipt if receipt is None else receipt,
            request_validator=self.request_validator,
            receipt_validator=self.receipt_validator,
        )

    def test_posts_only_one_canonical_comment_to_fixed_endpoint(self):
        response = FakeResponse(json.dumps({
            "id": 123456,
            "html_url": self.url,
        }).encode("utf-8"))
        opener = FakeOpener(response)
        client = self.make_client(opener)
        result = self.post(client)

        self.assertIsInstance(result, ReceiptPostResult)
        self.assertEqual(result.status, "accepted")
        self.assertEqual(result.http_status, 201)
        self.assertEqual(result.comment_url, self.url)
        self.assertEqual(opener.calls, 1)
        self.assertEqual(opener.timeout, 9)
        self.assertEqual(opener.request.get_method(), "POST")
        self.assertEqual(
            opener.request.full_url,
            f"https://api.github.com/repos/{self.owner}/{self.repo}/issues/{self.number}/comments",
        )
        self.assertEqual(
            opener.request.get_header("Authorization"),
            f"Bearer {self.token}",
        )
        payload = json.loads(opener.request.data.decode("utf-8"))
        self.assertEqual(set(payload), {"body"})
        self.assertIn(f"request={self.request['request_id']}", payload["body"])
        self.assertIsNone(client._token)

    def test_transport_is_one_shot_and_exposes_no_generic_or_label_methods(self):
        opener = FakeOpener(FakeResponse(b"{}", status=201))
        client = self.make_client(opener)
        self.post(client)
        with self.assertRaisesRegex(ReceiptPublisherError, "no longer available"):
            self.post(client)
        self.assertEqual(opener.calls, 1)
        self.assertFalse(hasattr(client, "request"))
        self.assertFalse(hasattr(client, "delete_label"))
        self.assertFalse(hasattr(client, "remove_ready_label"))

    def test_comment_url_must_match_the_returned_comment_id(self):
        mismatched_url = (
            f"https://github.com/{self.owner}/{self.repo}/pull/{self.number}"
            "#issuecomment-654321"
        )
        opener = FakeOpener(FakeResponse(json.dumps({
            "id": 123456,
            "html_url": mismatched_url,
        }).encode("utf-8")))
        result = self.post(self.make_client(opener))
        self.assertEqual(result.status, "accepted")
        self.assertIsNone(result.comment_url)
        self.assertIn("read-back", result.reason)

    def test_local_repository_mismatch_is_rejected_before_network(self):
        opener = FakeOpener(FakeResponse(b"{}"))
        client = self.make_client(opener, owner="other-owner")
        with self.assertRaisesRegex(ReceiptPublisherError, "repository"):
            self.post(client)
        self.assertEqual(opener.calls, 0)

    def test_invalid_request_or_receipt_is_rejected_before_network(self):
        opener = FakeOpener(FakeResponse(b"{}"))
        client = self.make_client(opener)
        invalid_request = dict(self.request)
        invalid_request["repository"] = "attacker/repo"
        with self.assertRaises(ReceiptPublisherError):
            self.post(client, request=invalid_request)
        self.assertEqual(opener.calls, 0)

    def test_token_with_header_control_characters_is_rejected(self):
        for token in ("synthetic\r\nInjected: yes", "synthetic\x00token", "synthetic token", "synthetic-é"):
            with self.subTest(token=repr(token)), self.assertRaises(ReceiptPublisherError):
                self.make_client(FakeOpener(), token=token)

    def test_ordinary_http_client_rejection_is_classified_as_rejected(self):
        error = HTTPError(
            f"https://api.github.com/repos/{self.owner}/{self.repo}/issues/{self.number}/comments",
            403, "forbidden", {}, io.BytesIO(b"secret response body"),
        )
        opener = FakeOpener(error=error)
        client = self.make_client(opener)
        result = self.post(client)
        self.assertEqual(result.status, "rejected")
        self.assertEqual(result.http_status, 403)
        self.assertNotIn(self.token, repr(result))
        self.assertNotIn("secret response body", repr(result))
        self.assertIsNone(client._token)

    def test_rate_limit_and_server_errors_are_ambiguous(self):
        for code in (408, 429, 500, 502):
            with self.subTest(code=code):
                error = HTTPError(
                    "https://api.github.com/comments", code, "ambiguous", {}, io.BytesIO(b"")
                )
                opener = FakeOpener(error=error)
                result = self.post(self.make_client(opener))
                self.assertEqual(result.status, "uncertain")
                self.assertEqual(result.http_status, code)

    def test_network_timeout_is_ambiguous(self):
        opener = FakeOpener(error=URLError("synthetic timeout"))
        result = self.post(self.make_client(opener))
        self.assertEqual(result.status, "uncertain")
        self.assertIsNone(result.http_status)

    def test_unexpected_status_is_ambiguous(self):
        opener = FakeOpener(FakeResponse(b"{}", status=202))
        result = self.post(self.make_client(opener))
        self.assertEqual(result.status, "uncertain")
        self.assertEqual(result.http_status, 202)

    def test_oversized_or_invalid_success_response_still_requires_readback(self):
        for raw in (b"x" * (64 * 1024 + 1), b"not-json"):
            with self.subTest(length=len(raw)):
                result = self.post(self.make_client(FakeOpener(FakeResponse(raw))))
                self.assertEqual(result.status, "accepted")
                self.assertIsNone(result.comment_url)
                self.assertIn("read-back", result.reason)


if __name__ == "__main__":
    unittest.main()
