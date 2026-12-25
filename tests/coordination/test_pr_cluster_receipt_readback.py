"""Mock/offline tests for bounded anonymous TAB receipt read-back."""
from __future__ import annotations

import copy
import io
import json
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler

from jsonschema import Draft202012Validator, FormatChecker

from coordination.worker.pr_cluster_receipt_readback import (
    GitHubReceiptReadbackClient,
    ReceiptReadbackResult,
    _NoRedirect,
    _MAX_COMMENT_PAGES,
    _MAX_RESPONSE_BYTES,
    readback_receipt,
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


def next_link(page: int, *, owner="FrancescoCognome", repo="termoose", number=216) -> str:
    return (
        f'<https://api.github.com/repos/{owner}/{repo}/issues/{number}/comments'
        f'?per_page=100&page={page}&sort=created&direction=desc>; rel="next"'
    )


class FakeClient:
    def __init__(self, pages, *, links=None, repository="FrancescoCognome/termoose", token=None):
        self.pages = pages
        self.links = links or {}
        self.repository = repository
        self.token = token
        self.calls = []

    def get_comments_page(self, *, number, page):
        self.calls.append((number, page))
        payload = self.pages.get(page, [])
        raw_size = len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        return payload, {"Link": self.links.get(page, "")}, raw_size


class FakeResponse:
    def __init__(self, raw, *, headers=None, status=200):
        self.raw = raw
        self.headers = headers or {}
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

    def open(self, request, timeout):
        self.request = request
        self.timeout = timeout
        if self.error is not None:
            raise self.error
        return self.response


class ReceiptReadbackTests(unittest.TestCase):
    def setUp(self):
        self.request = load_example("tab-pr-cluster-request")
        self.receipt = load_example("tab-pr-cluster-receipt")
        self.request_validator = load_validator("tab-pr-cluster-request")
        self.receipt_validator = load_validator("tab-pr-cluster-receipt")
        self.owner = "FrancescoCognome"
        self.repo = "termoose"
        self.number = self.request["pull_request"]["number"]
        from coordination.worker.pr_cluster_receipt_transport import serialize_receipt_comment
        self.comment = serialize_receipt_comment(
            self.request, self.receipt,
            request_validator=self.request_validator,
            receipt_validator=self.receipt_validator,
        )

    def run_readback(self, client, request=None):
        return readback_receipt(
            client=client, owner=self.owner, repo=self.repo, number=self.number,
            request=self.request if request is None else request,
            request_validator=self.request_validator,
            receipt_validator=self.receipt_validator,
        )

    def test_found_returns_validated_receipt_and_self_reported_provenance(self):
        client = FakeClient({1: [{"body": self.comment}]})
        result = self.run_readback(client)
        self.assertIsInstance(result, ReceiptReadbackResult)
        self.assertEqual(result.status, "found")
        self.assertEqual(result.receipt, self.receipt)
        self.assertEqual(result.provenance, "self-reported")
        self.assertEqual((result.pages_scanned, result.comments_scanned), (1, 1))
        self.assertEqual(client.calls, [(self.number, 1)])

    def test_complete_scan_without_marker_is_missing(self):
        result = self.run_readback(FakeClient({1: [{"body": "ordinary comment"}]}))
        self.assertEqual(result.status, "missing")
        self.assertIsNone(result.receipt)

    def test_duplicate_markers_in_same_page_are_conflict(self):
        result = self.run_readback(FakeClient(
            {1: [{"body": self.comment}, {"body": self.comment}]}
        ))
        self.assertEqual(result.status, "conflict")

    def test_duplicate_markers_across_pages_are_conflict(self):
        client = FakeClient(
            {1: [{"body": self.comment}], 2: [{"body": self.comment}]},
            links={1: next_link(2)},
        )
        result = self.run_readback(client)
        self.assertEqual(result.status, "conflict")
        self.assertEqual(result.pages_scanned, 2)

    def test_single_malformed_candidate_is_conflict_not_found(self):
        result = self.run_readback(FakeClient(
            {1: [{"body": self.comment + "\nextra"}]}
        ))
        self.assertEqual(result.status, "conflict")
        self.assertIsNone(result.receipt)

    def test_oversized_receipt_comment_is_conflict(self):
        result = self.run_readback(FakeClient(
            {1: [{"body": self.comment + ("x" * 17000)}]}
        ))
        self.assertEqual(result.status, "conflict")

    def test_receipt_identity_mismatch_is_conflict(self):
        candidate = copy.deepcopy(self.receipt)
        candidate["pull_request"]["head_sha"] = "c" * 40
        # Build a marker-correct but deliberately uncorrelated envelope without
        # using the validating serializer.
        payload = json.dumps(
            candidate, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        )
        comment = (
            f'<!-- termoose-tab-receipt-v1 request={self.request["request_id"]} -->\n'
            f'{chr(96) * 3}json\n{payload}\n{chr(96) * 3}'
        )
        result = self.run_readback(FakeClient({1: [{"body": comment}]}))
        self.assertEqual(result.status, "conflict")

    def test_pagination_is_followed_sequentially(self):
        client = FakeClient(
            {1: [{"body": "ordinary"}], 2: [{"body": self.comment}]},
            links={1: next_link(2)},
        )
        result = self.run_readback(client)
        self.assertEqual(result.status, "found")
        self.assertEqual(client.calls, [(self.number, 1), (self.number, 2)])

    def test_page_cap_is_incomplete_even_when_marker_was_seen(self):
        pages = {
            page: [{"body": self.comment if page == 1 else "ordinary"}]
            for page in range(1, _MAX_COMMENT_PAGES + 1)
        }
        links = {
            page: next_link(page + 1)
            for page in range(1, _MAX_COMMENT_PAGES + 1)
        }
        client = FakeClient(pages, links=links)
        result = self.run_readback(client)
        self.assertEqual(result.status, "incomplete")
        self.assertEqual(result.pages_scanned, _MAX_COMMENT_PAGES)
        self.assertIsNone(result.receipt)
        self.assertEqual(len(client.calls), _MAX_COMMENT_PAGES)

    def test_cross_host_next_link_is_blocked(self):
        hostile = '<https://attacker.example/comments?page=2>; rel="next"'
        result = self.run_readback(FakeClient(
            {1: [{"body": self.comment}]}, links={1: hostile}
        ))
        self.assertEqual(result.status, "blocked")

    def test_wrong_repository_next_link_is_blocked(self):
        hostile = next_link(2, owner="other", repo="repo", number=self.number)
        result = self.run_readback(FakeClient(
            {1: [{"body": self.comment}]}, links={1: hostile}
        ))
        self.assertEqual(result.status, "blocked")

    def test_nonsequential_next_page_is_blocked(self):
        result = self.run_readback(FakeClient({1: []}, links={1: next_link(3)}))
        self.assertEqual(result.status, "blocked")

    def test_duplicate_query_parameters_are_blocked(self):
        hostile = (
            f'<https://api.github.com/repos/{self.owner}/{self.repo}/issues/{self.number}/comments'
            '?per_page=100&page=2&page=3&sort=created&direction=desc>; rel="next"'
        )
        result = self.run_readback(FakeClient({1: []}, links={1: hostile}))
        self.assertEqual(result.status, "blocked")

    def test_malformed_pagination_header_is_blocked(self):
        result = self.run_readback(FakeClient({1: []}, links={1: "not a link"}))
        self.assertEqual(result.status, "blocked")

    def test_non_text_comment_body_is_blocked(self):
        result = self.run_readback(FakeClient({1: [{"body": None}]}))
        self.assertEqual(result.status, "blocked")

    def test_more_than_one_hundred_comments_is_blocked(self):
        result = self.run_readback(FakeClient({1: [{"body": "x"}] * 101}))
        self.assertEqual(result.status, "blocked")

    def test_oversized_response_count_is_blocked(self):
        client = FakeClient({1: []})
        client.get_comments_page = lambda **_kwargs: ([], {}, _MAX_RESPONSE_BYTES + 1)
        result = self.run_readback(client)
        self.assertEqual(result.status, "blocked")

    def test_client_repository_mismatch_blocks_before_network(self):
        client = FakeClient({1: []}, repository="other/repo")
        result = self.run_readback(client)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(client.calls, [])

    def test_client_with_token_is_rejected(self):
        client = FakeClient({1: []}, token="must-not-be-present")
        result = self.run_readback(client)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(client.calls, [])

    def test_invalid_request_is_rejected_before_network(self):
        request = copy.deepcopy(self.request)
        request["request_id"] = "not-a-uuid"
        client = FakeClient({1: []})
        result = self.run_readback(client, request=request)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(client.calls, [])

    def test_request_pr_number_must_match_local_selection(self):
        request = copy.deepcopy(self.request)
        request["pull_request"]["number"] += 1
        client = FakeClient({1: []})
        result = self.run_readback(client, request=request)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(client.calls, [])

    def test_request_repository_must_match_local_selection(self):
        request = copy.deepcopy(self.request)
        request["repository"] = "attacker/repository"
        client = FakeClient({1: []})
        result = self.run_readback(client, request=request)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(client.calls, [])

    def test_receipt_schema_validator_is_required_before_network(self):
        client = FakeClient({1: []})
        result = readback_receipt(
            client=client, owner=self.owner, repo=self.repo, number=self.number,
            request=self.request, request_validator=self.request_validator,
            receipt_validator=None,
        )
        self.assertEqual(result.status, "blocked")
        self.assertEqual(client.calls, [])

    def test_http_client_uses_only_anonymous_get_to_fixed_endpoint(self):
        response = FakeResponse(b"[]")
        opener = FakeOpener(response)
        client = GitHubReceiptReadbackClient(
            owner=self.owner, repo=self.repo, timeout_seconds=9, opener=opener
        )
        payload, _headers, size = client.get_comments_page(number=self.number, page=1)
        self.assertEqual(payload, [])
        self.assertEqual(size, 2)
        self.assertEqual(opener.request.get_method(), "GET")
        self.assertIsNone(opener.request.get_header("Authorization"))
        self.assertIn(f"/repos/{self.owner}/{self.repo}/issues/{self.number}/comments?", opener.request.full_url)
        self.assertIn("per_page=100", opener.request.full_url)
        self.assertEqual(opener.timeout, 9)
        self.assertEqual(response.read_limit, _MAX_RESPONSE_BYTES + 1)

    def test_default_opener_installs_only_the_no_redirect_handler(self):
        client = GitHubReceiptReadbackClient(
            owner=self.owner, repo=self.repo
        )
        handlers = [
            handler for handler in client.opener.handlers
            if isinstance(handler, HTTPRedirectHandler)
        ]
        self.assertEqual(len(handlers), 1)
        self.assertIsInstance(handlers[0], _NoRedirect)
        self.assertIsNone(handlers[0].redirect_request(None, None, 302, "", {}, "https://attacker.example/"))
        self.assertFalse(hasattr(client, "token"))

    def test_http_redirect_is_rejected(self):
        error = HTTPError(
            "https://api.github.com/repos/FrancescoCognome/termoose/issues/216/comments",
            302, "redirect", {}, io.BytesIO(b""),
        )
        client = GitHubReceiptReadbackClient(
            owner="FrancescoCognome", repo="termoose", opener=FakeOpener(error=error)
        )
        with self.assertRaises(Exception):
            client.get_comments_page(number=7, page=1)

    def test_http_error_is_rejected_without_exposing_response_body(self):
        error = HTTPError(
            "https://api.github.com/repos/FrancescoCognome/termoose/issues/216/comments",
            403, "forbidden", {}, io.BytesIO(b"private body"),
        )
        client = GitHubReceiptReadbackClient(
            owner="FrancescoCognome", repo="termoose", opener=FakeOpener(error=error)
        )
        with self.assertRaises(Exception) as caught:
            client.get_comments_page(number=7, page=1)
        self.assertNotIn("private body", str(caught.exception))

    def test_http_response_over_byte_limit_is_rejected(self):
        response = FakeResponse(b"x" * (_MAX_RESPONSE_BYTES + 1))
        client = GitHubReceiptReadbackClient(
            owner="FrancescoCognome", repo="termoose", opener=FakeOpener(response)
        )
        with self.assertRaises(Exception):
            client.get_comments_page(number=7, page=1)

    def test_invalid_json_and_timeout_are_blocked(self):
        invalid_json_client = GitHubReceiptReadbackClient(
            owner="FrancescoCognome", repo="termoose",
            opener=FakeOpener(FakeResponse(b"{")),
        )
        self.assertEqual(self.run_readback(invalid_json_client).status, "blocked")
        timeout_client = GitHubReceiptReadbackClient(
            owner="FrancescoCognome", repo="termoose",
            opener=FakeOpener(error=URLError("timeout")),
        )
        self.assertEqual(self.run_readback(timeout_client).status, "blocked")


if __name__ == "__main__":
    unittest.main()
