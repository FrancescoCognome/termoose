from __future__ import annotations

import io
import json
import unittest
from urllib.error import HTTPError
from unittest.mock import patch

from coordination.worker.pr_report_publisher import (
    GitHubPrReportPublisher,
    build_redacted_report_comment,
)
from coordination.worker.pr_queue import PrQueueError


OWNER = "FrancescoCognome"
REPO = "termoose"
NUMBER = 12
HEAD_REF = "feat/chatgpt/test-feature"
HEAD_SHA = "a" * 40
BASE_REF = "main"
BASE_SHA = "b" * 40
TOKEN = "github_pat_" + "A" * 40
REPORT_ID = "c" * 32


def report():
    return {
        "schema": "TAB-repository-audit-v1",
        "report_id": REPORT_ID,
        "status": "findings",
        "inventory": {"files": 4, "directories": 2, "bytes": 128, "skipped": 0},
        "checks": [{"check_id": "git", "status": "passed"},
                   {"check_id": "secret-scan", "status": "failed"}],
        "findings": [{"path": "private/credential.txt", "value": "DO_NOT_PUBLISH"}],
        "secret_scan": {"scanned_files": 4, "skipped_binary_files": 0,
                        "compressed_files_scanned": 1},
    }


def current_pr(*, head_sha=HEAD_SHA, labels=("tab:ready",)):
    repository = f"{OWNER}/{REPO}"
    return {
        "state": "open",
        "draft": True,
        "base": {"ref": BASE_REF, "sha": BASE_SHA, "repo": {"full_name": repository}},
        "head": {"ref": HEAD_REF, "sha": head_sha, "repo": {"full_name": repository}},
        "labels": [{"name": label} for label in labels],
    }


class FakeResponse:
    def __init__(self, body=b"", headers=None):
        self.body = body
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.body[:size]


class FakeOpener:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append(request)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def json_response(value, headers=None):
    return FakeResponse(json.dumps(value).encode("utf-8"), headers)


def publisher(opener):
    return GitHubPrReportPublisher(
        owner=OWNER, repo=REPO, token=TOKEN, opener=opener,
    )


class ReportCommentTests(unittest.TestCase):
    def test_comment_contains_only_redacted_counts_and_sha(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertIn(HEAD_SHA, body)
        self.assertIn("auditor=2026.12.14-r3.5.4", body)
        self.assertIn("4 file", body)
        self.assertNotIn("private/credential.txt", body)
        self.assertNotIn("DO_NOT_PUBLISH", body)
        self.assertLess(len(body.encode("utf-8")), 16 * 1024)

    def test_report_body_is_deterministic_for_same_commit_and_auditor(self):
        first = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        changed_report_id = report()
        changed_report_id["report_id"] = "d" * 32
        second = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=changed_report_id,
        )
        self.assertEqual(first, second)

    def test_comment_includes_redacted_devtools_summary_only(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
            devtools_result={
                "schema": "TAB-devtools-v1",
                "status": "failed",
                "profile_id": "ci-all",
                "checks": ({"check_id": "repo-validate", "status": "passed", "exit_code": 0,
                           "log_path": "/private/path/secret.log"},
                           {"check_id": "tab-worker-tests", "status": "failed", "exit_code": 1}),
            },
        )
        self.assertIn("profile=ci-all", body)
        self.assertIn("Test profile: ci-all — failed", body)
        self.assertIn("tab-worker-tests:failed(exit 1)", body)
        self.assertNotIn("/private/path/secret.log", body)
        self.assertNotIn("DO_NOT_PUBLISH", body)

    def test_rejects_unknown_devtools_profile(self):
        with self.assertRaises(PrQueueError):
            build_redacted_report_comment(
                owner=OWNER, repo=REPO, number=NUMBER,
                head_ref=HEAD_REF, head_sha=HEAD_SHA,
                base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
                devtools_result={"schema": "TAB-devtools-v1", "status": "passed",
                                 "profile_id": "arbitrary-shell", "checks": []},
            )

    def test_rejects_unsafe_base_ref(self):
        with self.assertRaises(PrQueueError):
            build_redacted_report_comment(
                owner=OWNER, repo=REPO, number=NUMBER,
                head_ref=HEAD_REF, head_sha=HEAD_SHA,
                base_ref="feat/../../main", base_sha=BASE_SHA, report=report(),
            )


class PublisherTests(unittest.TestCase):
    def test_posts_comment_then_removes_only_ready_label(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        comment_url = f"https://github.com/{OWNER}/{REPO}/pull/{NUMBER}#issuecomment-99"
        opener = FakeOpener([
            json_response(current_pr()),
            json_response([]),
            json_response({"id": 99, "html_url": comment_url, "body": body}),
            json_response([{"body": body, "html_url": comment_url}]),
            json_response(current_pr()),
            FakeResponse(b""),
            json_response(current_pr(labels=())),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "published")
        posted_body = json.loads(opener.requests[2].data.decode("utf-8"))["body"]
        self.assertEqual(posted_body.split("\n", 1)[0], body.split("\n", 1)[0])
        self.assertIn("auditor=2026.12.14-r3.5.4", posted_body.split("\n", 1)[0])
        self.assertTrue(result.ready_label_removed)
        self.assertEqual(result.comment_url, comment_url)
        methods = [request.get_method() for request in opener.requests]
        self.assertEqual(methods, ["GET", "GET", "POST", "GET", "GET", "DELETE", "GET"])
        self.assertNotIn(TOKEN, str(opener.requests))
        self.assertIn("/issues/12/comments", opener.requests[2].full_url)
        self.assertIn("tab%3Aready", opener.requests[5].full_url)

    def test_existing_exact_comment_is_idempotent(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        comment_url = f"https://github.com/{OWNER}/{REPO}/pull/{NUMBER}#issuecomment-99"
        opener = FakeOpener([
            json_response(current_pr()),
            json_response([{"body": body, "html_url": comment_url}]),
            json_response(current_pr()),
            FakeResponse(b""),
            json_response(current_pr(labels=())),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "already_published")
        self.assertTrue(result.ready_label_removed)
        self.assertEqual([r.get_method() for r in opener.requests], ["GET", "GET", "GET", "DELETE", "GET"])

    def test_head_change_before_publish_is_uncertain_without_mutation(self):
        opener = FakeOpener([json_response(current_pr(head_sha="d" * 40))])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "uncertain")
        self.assertFalse(result.ready_label_removed)
        self.assertEqual([r.get_method() for r in opener.requests], ["GET"])

    def test_head_change_after_comment_leaves_ready_label_untouched(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        comment_url = f"https://github.com/{OWNER}/{REPO}/pull/{NUMBER}#issuecomment-99"
        opener = FakeOpener([
            json_response(current_pr()),
            json_response([]),
            json_response({"id": 99, "html_url": comment_url, "body": body}),
            json_response([{"body": body, "html_url": comment_url}]),
            json_response(current_pr(head_sha="d" * 40)),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "partial")
        self.assertFalse(result.ready_label_removed)
        self.assertEqual([r.get_method() for r in opener.requests], ["GET", "GET", "POST", "GET", "GET"])

    def test_head_change_after_label_delete_requeues_pr(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        comment_url = f"https://github.com/{OWNER}/{REPO}/pull/{NUMBER}#issuecomment-99"
        opener = FakeOpener([
            json_response(current_pr()),
            json_response([]),
            json_response({"id": 99, "html_url": comment_url, "body": body}),
            json_response([{"body": body, "html_url": comment_url}]),
            json_response(current_pr()),
            FakeResponse(b""),
            json_response(current_pr(head_sha="d" * 40, labels=())),
            json_response(current_pr(head_sha="d" * 40, labels=())),
            json_response([{"name": "tab:ready"}]),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "partial")
        self.assertFalse(result.ready_label_removed)
        self.assertEqual([r.get_method() for r in opener.requests],
                         ["GET", "GET", "POST", "GET", "GET", "DELETE", "GET", "GET", "POST"])

    def test_conflicting_existing_marker_is_uncertain(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        marker = body.split("\n", 1)[0]
        opener = FakeOpener([
            json_response(current_pr()),
            json_response([{"body": marker + "\nforged", "html_url": "https://github.com/x"}]),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "uncertain")
        self.assertEqual([r.get_method() for r in opener.requests], ["GET", "GET"])

    def test_post_403_reports_safe_endpoint_message_and_request_id(self):
        opener = FakeOpener([
            json_response(current_pr()),
            json_response([]),
            HTTPError(
                "https://api.github.com/private-path",
                403,
                "Forbidden",
                {"X-GitHub-Request-Id": "REQ-403-EXAMPLE"},
                io.BytesIO(json.dumps({
                    "message": "Resource not accessible by personal access token"
                }).encode("utf-8")),
            ),
            json_response([]),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "uncertain")
        self.assertFalse(result.ready_label_removed)
        self.assertIn("POST issue-comments returned HTTP 403", result.error)
        self.assertIn("REQ-403-EXAMPLE", result.error)
        self.assertIn("Resource not accessible by personal access token", result.error)
        self.assertNotIn(TOKEN, result.error)
        self.assertEqual([r.get_method() for r in opener.requests], ["GET", "GET", "POST", "GET"])

    def test_http_error_message_redacts_token_and_never_exposes_raw_body(self):
        secret_echo = f"synthetic {TOKEN} and github_pat_" + ("Z" * 36)
        opener = FakeOpener([
            HTTPError(
                "https://api.github.com/anything",
                403,
                "Forbidden",
                {},
                io.BytesIO(json.dumps({"message": secret_echo}).encode("utf-8")),
            ),
        ])
        with self.assertRaises(PrQueueError) as caught:
            publisher(opener)._request("GET", "/repos/FrancescoCognome/termoose/pulls/12")
        message = str(caught.exception)
        self.assertIn("GET pull-request returned HTTP 403", message)
        self.assertIn("[REDACTED]", message)
        self.assertNotIn(TOKEN, message)
        self.assertNotIn("Z" * 36, message)
        self.assertNotIn("anything", message)

    def test_http_error_with_unstructured_body_uses_safe_fallback(self):
        opener = FakeOpener([
            HTTPError(
                "https://api.github.com/anything",
                403,
                "Forbidden",
                {},
                io.BytesIO(b"raw response body must not leak"),
            ),
        ])
        with self.assertRaises(PrQueueError) as caught:
            publisher(opener)._request("GET", "/repos/FrancescoCognome/termoose/pulls/12")
        self.assertIn("no structured GitHub error message", str(caught.exception))
        self.assertNotIn("raw response body", str(caught.exception))

    def test_post_timeout_is_uncertain_without_label_removal(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        opener = FakeOpener([
            json_response(current_pr()),
            json_response([]),
            HTTPError("https://api.github.com", 502, "failure", {}, None),
            json_response([]),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "uncertain")
        self.assertFalse(result.ready_label_removed)
        self.assertEqual([r.get_method() for r in opener.requests], ["GET", "GET", "POST", "GET"])


    def test_ambiguous_post_is_reconciled_by_exact_comment_readback(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        comment_url = f"https://github.com/{OWNER}/{REPO}/pull/{NUMBER}#issuecomment-99"
        opener = FakeOpener([
            json_response(current_pr()), json_response([]),
            HTTPError("https://api.github.com", 502, "lost response", {}, None),
            json_response([{"body": body, "html_url": comment_url}]),
            json_response(current_pr()), FakeResponse(b""),
            json_response(current_pr(labels=())),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "published")
        self.assertEqual(result.comment_url, comment_url)
        self.assertEqual([r.get_method() for r in opener.requests],
                         ["GET", "GET", "POST", "GET", "GET", "DELETE", "GET"])

    def test_report_requeue_does_not_restore_label_for_ineligible_pr(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        comment_url = f"https://github.com/{OWNER}/{REPO}/pull/{NUMBER}#issuecomment-99"
        closed = current_pr(head_sha="d" * 40, labels=())
        closed["state"] = "closed"
        opener = FakeOpener([
            json_response(current_pr()), json_response([]),
            json_response({"id": 99, "html_url": comment_url, "body": body}),
            json_response([{"body": body, "html_url": comment_url}]),
            json_response(current_pr()), FakeResponse(b""),
            json_response(closed),
            json_response(closed),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "partial")
        self.assertFalse(result.ready_label_removed)
        self.assertIn("no longer an eligible queue item", result.error)
        self.assertEqual([r.get_method() for r in opener.requests],
                         ["GET", "GET", "POST", "GET", "GET", "DELETE", "GET", "GET"])

    def test_report_requeue_is_limited_to_same_open_draft_repository_and_base(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        comment_url = f"https://github.com/{OWNER}/{REPO}/pull/{NUMBER}#issuecomment-99"
        new_head = current_pr(head_sha="d" * 40, labels=())
        opener = FakeOpener([
            json_response(current_pr()), json_response([]),
            json_response({"id": 99, "html_url": comment_url, "body": body}),
            json_response([{"body": body, "html_url": comment_url}]),
            json_response(current_pr()), FakeResponse(b""),
            json_response(new_head), json_response(new_head), json_response([{"name": "tab:ready"}]),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "partial")
        self.assertFalse(result.ready_label_removed)
        self.assertEqual([r.get_method() for r in opener.requests],
                         ["GET", "GET", "POST", "GET", "GET", "DELETE", "GET", "GET", "POST"])



    def test_ambiguous_requeue_readback_rejects_malformed_new_head_sha(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        comment_url = f"https://github.com/{OWNER}/{REPO}/pull/{NUMBER}#issuecomment-99"
        new_head = current_pr(head_sha="d" * 40, labels=())
        malformed = current_pr(head_sha="not-a-commit-sha", labels=("tab:ready",))
        opener = FakeOpener([
            json_response(current_pr()), json_response([]),
            json_response({"id": 99, "html_url": comment_url, "body": body}),
            json_response([{"body": body, "html_url": comment_url}]),
            json_response(current_pr()), FakeResponse(b""),
            json_response(new_head), json_response(new_head),
            HTTPError("https://api.github.com", 502, "lost requeue response", {}, None),
            json_response(malformed),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "partial")
        self.assertFalse(result.ready_label_removed)
        self.assertIn("restoration was not confirmed", result.error)
        self.assertEqual([r.get_method() for r in opener.requests],
                         ["GET", "GET", "POST", "GET", "GET", "DELETE", "GET", "GET", "POST", "GET"])



    def test_ambiguous_report_delete_after_effect_is_reconciled_as_removed(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        comment_url = f"https://github.com/{OWNER}/{REPO}/pull/{NUMBER}#issuecomment-99"
        opener = FakeOpener([
            json_response(current_pr()), json_response([]),
            json_response({"id": 99, "html_url": comment_url, "body": body}),
            json_response([{"body": body, "html_url": comment_url}]),
            json_response(current_pr()),
            HTTPError("https://api.github.com", 502, "lost DELETE response", {}, None),
            json_response(current_pr(labels=())),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "published")
        self.assertTrue(result.ready_label_removed)
        self.assertEqual([r.get_method() for r in opener.requests],
                         ["GET", "GET", "POST", "GET", "GET", "DELETE", "GET"])

    def test_ambiguous_report_delete_requeues_only_an_eligible_new_head(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        comment_url = f"https://github.com/{OWNER}/{REPO}/pull/{NUMBER}#issuecomment-99"
        new_head = current_pr(head_sha="d" * 40, labels=())
        opener = FakeOpener([
            json_response(current_pr()), json_response([]),
            json_response({"id": 99, "html_url": comment_url, "body": body}),
            json_response([{"body": body, "html_url": comment_url}]),
            json_response(current_pr()),
            HTTPError("https://api.github.com", 502, "lost DELETE response", {}, None),
            json_response(new_head),
            json_response([{"name": "tab:ready"}]),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "partial")
        self.assertFalse(result.ready_label_removed)
        self.assertIn("restored for the new eligible head", result.error)
        self.assertEqual([r.get_method() for r in opener.requests],
                         ["GET", "GET", "POST", "GET", "GET", "DELETE", "GET", "POST"])

    def test_ambiguous_report_delete_does_not_claim_removal_when_label_remains(self):
        body = build_redacted_report_comment(
            owner=OWNER, repo=REPO, number=NUMBER,
            head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        comment_url = f"https://github.com/{OWNER}/{REPO}/pull/{NUMBER}#issuecomment-99"
        opener = FakeOpener([
            json_response(current_pr()), json_response([]),
            json_response({"id": 99, "html_url": comment_url, "body": body}),
            json_response([{"body": body, "html_url": comment_url}]),
            json_response(current_pr()),
            HTTPError("https://api.github.com", 502, "lost DELETE response", {}, None),
            json_response(current_pr()),
        ])
        result = publisher(opener).publish(
            number=NUMBER, head_ref=HEAD_REF, head_sha=HEAD_SHA,
            base_ref=BASE_REF, base_sha=BASE_SHA, report=report(),
        )
        self.assertEqual(result.status, "partial")
        self.assertFalse(result.ready_label_removed)
        self.assertIn("tab:ready remains present", result.error)
        self.assertEqual([r.get_method() for r in opener.requests],
                         ["GET", "GET", "POST", "GET", "GET", "DELETE", "GET"])



class PublisherApiAllowlistTests(unittest.TestCase):
    def test_rejects_unapproved_methods_paths_queries_and_payloads(self):
        cases = [
            ("POST", f"/repos/{OWNER}/{REPO}/pulls/12", {"body": "not allowed"}),
            ("POST", f"/repos/{OWNER}/{REPO}/issues/12", {"title": "not allowed"}),
            ("DELETE", f"/repos/{OWNER}/{REPO}/issues/12/labels/bug", None),
            ("POST", f"/repos/{OWNER}/{REPO}/issues/12/labels", {"labels": ["bug"]}),
            ("GET", f"/repos/{OWNER}/{REPO}/issues/12/comments?per_page=100&page=6", None),
            ("GET", f"/repos/{OWNER}/{REPO}/issues/12/comments?per_page=100&page=1&extra=1", None),
            ("GET", "/repos/another-owner/another-repo/pulls/12", None),
            ("POST", f"/repos/{OWNER}/{REPO}/issues/12/comments", {"body": "ok", "title": "extra"}),
        ]
        for method, path, payload in cases:
            with self.subTest(method=method, path=path):
                opener = FakeOpener([])
                with self.assertRaises(PrQueueError):
                    publisher(opener)._request(method, path, payload)
                self.assertEqual(opener.requests, [])

    def test_rejects_unsupported_method_get_payload_and_oversized_comment(self):
        cases = [
            ("PATCH", f"/repos/{OWNER}/{REPO}/pulls/12", None),
            ("GET", f"/repos/{OWNER}/{REPO}/pulls/12", {"unexpected": True}),
            ("POST", f"/repos/{OWNER}/{REPO}/issues/12/comments", {"body": ""}),
            ("POST", f"/repos/{OWNER}/{REPO}/issues/12/comments",
             {"body": "x" * (16 * 1024 + 1)}),
        ]
        for method, path, payload in cases:
            with self.subTest(method=method, path=path):
                opener = FakeOpener([])
                with self.assertRaises(PrQueueError):
                    publisher(opener)._request(method, path, payload)
                self.assertEqual(opener.requests, [])

    def test_allows_only_tab_ready_requeue_payload(self):
        path = f"/repos/{OWNER}/{REPO}/issues/12/labels"
        opener = FakeOpener([json_response([{"name": "tab:ready"}])])
        payload, _ = publisher(opener)._request(
            "POST", path, {"labels": ["tab:ready"]},
        )
        self.assertEqual(payload, [{"name": "tab:ready"}])
        self.assertEqual(len(opener.requests), 1)


if __name__ == "__main__":
    unittest.main()
