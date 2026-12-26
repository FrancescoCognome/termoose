from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from coordination.worker import bridge_smoke_cli as smoke
from coordination.worker.pr_queue import PrQueueError, PrQueueSnapshot, ReadyPullRequest
from coordination.worker.pr_worktree import PrWorktreeError
from coordination.worker.pr_cluster_operator_auth import OperatorAuthError


APPROVED = b'import sys\nprint("TERMOOSE_SMOKE_OK", sys.argv[1], sys.platform)\n'
NONCE = "a" * 32
HEAD = "b" * 40
BASE = "c" * 40
COMMENT_URL = "https://github.com/FrancescoCognome/termoose/pull/12#issuecomment-99"


class FakeManager:
    def __init__(self, content):
        self.content = content
        self.calls = []

    def _git(self, *args):
        self.calls.append(args)
        return self.content


class FakePublisher:
    def __init__(self, *, verifications=(True, True), comment_state=("missing", None)):
        self.owner = "FrancescoCognome"
        self.repo = "termoose"
        self.repository = "FrancescoCognome/termoose"
        self.verifications = list(verifications)
        self.comment_state = comment_state
        self.verify_calls = []
        self.find_calls = []
        self.requests = []

    def _verify_current_pr(self, **kwargs):
        self.verify_calls.append(kwargs)
        value = self.verifications.pop(0)
        if isinstance(value, Exception):
            raise value
        return value

    def _find_comment(self, number, marker, expected_body):
        self.find_calls.append((number, marker, expected_body))
        if self.comment_state[0] == "found":
            return self.comment_state
        if self.requests and self.requests[-1][0] == "POST":
            self.comment_state = ("found", COMMENT_URL)
            return self.comment_state
        return self.comment_state

    def _request(self, method, path, payload=None):
        self.requests.append((method, path, payload))
        body = payload["body"]
        return {
            "id": 99,
            "body": body,
            "html_url": f"https://github.com/FrancescoCognome/termoose/pull/12#issuecomment-99",
        }, {}


class SmokePublicationPreflightTests(unittest.TestCase):
    def _publish(self, publisher):
        return smoke.publish_smoke_result(
            publisher,
            number=12,
            head_ref="feat/approved-smoke",
            head_sha=HEAD,
            base_ref="main",
            base_sha=BASE,
            smoke={
                "status": "passed",
                "platform": "android",
                "nonce": NONCE,
                "output_bytes": 64,
            },
        )

    def test_receipt_is_bound_to_exact_pr_and_shas(self):
        publisher = FakePublisher(verifications=(True, False))
        result = self._publish(publisher)
        self.assertEqual(result["comment_url"], COMMENT_URL)
        self.assertEqual(result["label_removal"], {"status": "already_absent"})
        self.assertEqual(len(publisher.requests), 1)
        method, path, payload = publisher.requests[0]
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/repos/FrancescoCognome/termoose/issues/12/comments")
        body = payload["body"]
        self.assertIn(f"pr=12 head={HEAD} base={BASE}", body)
        self.assertIn("f42fc4630badf6df64906644c733737524ac0e88", body)
        self.assertIn("Run nonce: " + NONCE, body)
        self.assertEqual(len(publisher.verify_calls), 2)
        self.assertEqual(len(publisher.find_calls), 2)
        self.assertEqual(publisher.find_calls[-1][2], publisher.requests[0][2]["body"])

    def test_ambiguous_receipt_post_is_reconciled_without_retry(self):
        class LostPostPublisher(FakePublisher):
            def _request(inner_self, method, path, payload=None):
                inner_self.requests.append((method, path, payload))
                if method == "POST":
                    inner_self.comment_state = ("found", COMMENT_URL)
                    raise PrQueueError("POST response timed out after server commit")
                raise AssertionError("unexpected mutation or retry")

        publisher = LostPostPublisher(verifications=(True, False))
        result = self._publish(publisher)
        self.assertEqual(result["comment_url"], COMMENT_URL)
        self.assertEqual(result["label_removal"]["status"], "already_absent")
        self.assertEqual([item[0] for item in publisher.requests], ["POST"])
        self.assertEqual(len(publisher.find_calls), 2)

    def test_changed_pr_sha_blocks_publication_before_post(self):
        publisher = FakePublisher(verifications=(PrQueueError("PR head changed"),))
        with self.assertRaisesRegex(smoke.SmokeError, "publication failed closed"):
            self._publish(publisher)
        self.assertEqual(publisher.requests, [])

    def test_existing_receipt_blocks_a_second_publication(self):
        publisher = FakePublisher(comment_state=("found", COMMENT_URL))
        with self.assertRaisesRegex(smoke.SmokeError, "already exists"):
            self._publish(publisher)
        self.assertEqual(publisher.requests, [])

    def test_conflicting_receipt_marker_blocks_publication(self):
        publisher = FakePublisher(comment_state=("conflict", None))
        with self.assertRaisesRegex(smoke.SmokeError, "already exists"):
            self._publish(publisher)
        self.assertEqual(publisher.requests, [])

    def test_pr_drift_after_receipt_is_reported_without_invalidating_receipt(self):
        publisher = FakePublisher(
            verifications=(True, PrQueueError("PR head changed after POST")),
        )
        result = self._publish(publisher)
        self.assertEqual(result["comment_url"], COMMENT_URL)
        self.assertEqual(result["label_removal"]["status"], "failed")
        self.assertIn("could not be verified", result["label_removal"]["error"])
        self.assertNotIn("refs changed", result["label_removal"]["error"])
        self.assertEqual(len(publisher.requests), 1)


class ApprovedSmokeBlobTests(unittest.TestCase):
    def test_repository_contains_exact_approved_smoke_payload(self):
        path = Path(__file__).resolve().parents[2] / "tests" / "bridge_smoke" / "smoke.py"
        self.assertEqual(smoke._git_blob_sha(path.read_bytes()), smoke._APPROVED_BLOB_SHA)

    def test_reads_only_fixed_path_from_exact_commit_and_checks_git_blob_sha(self):
        manager = FakeManager(APPROVED)
        self.assertEqual(smoke.read_approved_smoke_blob(manager, HEAD), APPROVED)
        self.assertEqual(manager.calls, [("show", f"{HEAD}:tests/bridge_smoke/smoke.py")])

    def test_modified_blob_is_rejected(self):
        manager = FakeManager(APPROVED + b"# changed\n")
        with self.assertRaisesRegex(smoke.SmokeError, "approved bytes"):
            smoke.read_approved_smoke_blob(manager, HEAD)

    def test_missing_blob_is_blocked(self):
        manager = FakeManager(None)
        manager._git = lambda *args: (_ for _ in ()).throw(PrWorktreeError("missing"))
        with self.assertRaisesRegex(smoke.SmokeError, "unavailable"):
            smoke.read_approved_smoke_blob(manager, HEAD)


class SmokeExecutionTests(unittest.TestCase):
    def _result(self, stdout, *, returncode=0, stderr=b""):
        return SimpleNamespace(stdout=stdout, stderr=stderr, returncode=returncode)

    def test_executes_exact_bytes_with_isolated_python_and_no_credentials(self):
        expected = f"TERMOOSE_SMOKE_OK {NONCE} {sys.platform}\n".encode("ascii")
        with patch.object(smoke.subprocess, "run", return_value=self._result(expected)) as run:
            result = smoke.run_approved_smoke(APPROVED, nonce=NONCE)
        self.assertEqual(result["status"], "passed")
        self.assertIn(result["platform"], {"android", "linux"})
        args, kwargs = run.call_args
        self.assertEqual(args[0][1:4], ["-I", "-S", "-"])
        self.assertEqual(args[0][4], NONCE)
        self.assertEqual(kwargs["input"], APPROVED)
        self.assertNotIn("GITHUB_TOKEN", kwargs["env"])
        self.assertNotIn("KAI_ROUTER_KEY", kwargs["env"])
        self.assertNotIn("GROQ_API_KEY", kwargs["env"])
        self.assertEqual(kwargs["timeout"], 5)
        self.assertEqual(kwargs["cwd"], kwargs["env"]["HOME"])

    def test_altered_bytes_never_reach_subprocess(self):
        with patch.object(smoke.subprocess, "run") as run:
            with self.assertRaisesRegex(smoke.SmokeError, "outside the approved"):
                smoke.run_approved_smoke(APPROVED + b"# changed\n", nonce=NONCE)
        run.assert_not_called()

    def test_timeout_is_blocked(self):
        with patch.object(
            smoke.subprocess, "run",
            side_effect=subprocess.TimeoutExpired("python", 5),
        ):
            with self.assertRaisesRegex(smoke.SmokeError, "five-second timeout"):
                smoke.run_approved_smoke(APPROVED, nonce=NONCE)

    def test_unexpected_output_is_blocked(self):
        with patch.object(
            smoke.subprocess, "run",
            return_value=self._result(b"unexpected\n"),
        ):
            with self.assertRaisesRegex(smoke.SmokeError, "exact nonce/platform"):
                smoke.run_approved_smoke(APPROVED, nonce=NONCE)

    def test_nonzero_exit_or_stderr_is_blocked(self):
        expected = f"TERMOOSE_SMOKE_OK {NONCE} {sys.platform}\n".encode("ascii")
        with patch.object(
            smoke.subprocess, "run",
            return_value=self._result(expected, returncode=1),
        ):
            with self.assertRaises(smoke.SmokeError):
                smoke.run_approved_smoke(APPROVED, nonce=NONCE)
        with patch.object(
            smoke.subprocess, "run",
            return_value=self._result(expected, stderr=b"warning"),
        ):
            with self.assertRaises(smoke.SmokeError):
                smoke.run_approved_smoke(APPROVED, nonce=NONCE)

    def test_output_over_256_bytes_is_blocked(self):
        with patch.object(
            smoke.subprocess, "run",
            return_value=self._result(b"x" * 257),
        ):
            with self.assertRaises(smoke.SmokeError):
                smoke.run_approved_smoke(APPROVED, nonce=NONCE)


class SmokePublicationTests(unittest.TestCase):
    class FakePublisher:
        owner = "FrancescoCognome"
        repo = "termoose"

        def __init__(self, verify_results, *, delete_error=None, current_pr=None):
            self.verify_results = iter(verify_results)
            self.delete_error = delete_error
            self.receipt_body = None
            self.current_pr = current_pr or {
                "state": "open", "draft": True,
                "base": {"ref": "main", "sha": "c" * 40,
                         "repo": {"full_name": "FrancescoCognome/termoose"}},
                "head": {"ref": "feature/smoke", "sha": "d" * 40,
                         "repo": {"full_name": "FrancescoCognome/termoose"}},
                "labels": [],
            }
            self.requests = []

        def _verify_current_pr(self, **kwargs):
            result = next(self.verify_results)
            if isinstance(result, Exception):
                raise result
            return result

        def _find_comment(self, number, marker, expected_body):
            if self.receipt_body is None:
                return "missing", None
            if marker not in self.receipt_body or self.receipt_body != expected_body:
                return "conflict", None
            return (
                "found",
                "https://github.com/FrancescoCognome/termoose/pull/12#issuecomment-123",
            )

        def _request(self, method, path, payload=None):
            self.requests.append((method, path, payload))
            if method == "GET" and path.endswith("/pulls/12"):
                return self.current_pr, {}
            if method == "POST" and path.endswith("/comments"):
                self.receipt_body = payload["body"]
                return {
                    "id": 123,
                    "body": payload["body"],
                    "html_url": "https://github.com/FrancescoCognome/termoose/pull/12#issuecomment-123",
                }, {}
            if method == "POST" and path.endswith("/labels"):
                return [{"name": "tab:ready"}], {}
            if method == "DELETE" and self.delete_error is not None:
                raise self.delete_error
            return None, {"status": 204}

    def _publish(self, publisher):
        return smoke.publish_smoke_result(
            publisher, number=12, head_ref="feature/smoke",
            head_sha=HEAD, base_ref="main", base_sha="c" * 40,
            smoke={"status": "passed", "platform": "linux", "nonce": NONCE,
                   "output_bytes": 64},
        )

    def test_receipt_is_published_before_ready_label_is_removed(self):
        publisher = self.FakePublisher([True, True, False])
        result = self._publish(publisher)
        self.assertEqual(result["comment_url"],
                         "https://github.com/FrancescoCognome/termoose/pull/12#issuecomment-123")
        self.assertEqual(result["label_removal"], {"status": "removed"})
        self.assertEqual([item[0] for item in publisher.requests], ["POST", "DELETE"])
        self.assertIn("/labels/tab%3Aready", publisher.requests[1][1])

    def test_cleanup_failure_does_not_invalidate_published_receipt(self):
        from coordination.worker.pr_queue import PrQueueError
        current_pr = {
            "state": "open", "draft": True,
            "base": {"ref": "main", "sha": "c" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "head": {"ref": "feature/smoke", "sha": HEAD,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "labels": [{"name": "tab:ready"}],
        }
        publisher = self.FakePublisher(
            [True, True], delete_error=PrQueueError("cleanup denied"),
            current_pr=current_pr,
        )
        result = self._publish(publisher)
        self.assertTrue(result["comment_url"].endswith("#issuecomment-123"))
        self.assertEqual(result["label_removal"]["status"], "failed")
        self.assertIn("tab:ready remains present", result["label_removal"]["error"])
        self.assertEqual([item[0] for item in publisher.requests], ["POST", "DELETE", "GET"])

    def test_ambiguous_delete_after_effect_is_reconciled_as_removed(self):
        from coordination.worker.pr_queue import PrQueueError
        current_pr = {
            "state": "open", "draft": True,
            "base": {"ref": "main", "sha": "c" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "head": {"ref": "feature/smoke", "sha": HEAD,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "labels": [],
        }
        publisher = self.FakePublisher(
            [True, True], delete_error=PrQueueError("DELETE response timed out"),
            current_pr=current_pr,
        )
        result = self._publish(publisher)
        self.assertEqual(result["label_removal"], {"status": "removed"})
        self.assertEqual([item[0] for item in publisher.requests], ["POST", "DELETE", "GET"])

    def test_ambiguous_delete_with_new_head_restores_queue_label(self):
        from coordination.worker.pr_queue import PrQueueError
        current_pr = {
            "state": "open", "draft": True,
            "base": {"ref": "main", "sha": "c" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "head": {"ref": "feature/smoke", "sha": "e" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "labels": [],
        }
        publisher = self.FakePublisher(
            [True, True], delete_error=PrQueueError("DELETE response timed out"),
            current_pr=current_pr,
        )
        result = self._publish(publisher)
        self.assertEqual(result["label_removal"], {"status": "requeued"})
        self.assertEqual([item[0] for item in publisher.requests], ["POST", "DELETE", "GET", "POST"])

    def test_ambiguous_requeue_post_is_verified_by_fresh_read(self):
        from coordination.worker.pr_queue import PrQueueError

        class LostRequeueResponsePublisher(self.FakePublisher):
            def _request(inner_self, method, path, payload=None):
                if method == "POST" and path.endswith("/labels"):
                    inner_self.requests.append((method, path, payload))
                    inner_self.current_pr = {
                        "state": "open", "draft": True,
                        "base": {"ref": "main", "sha": "c" * 40,
                                 "repo": {"full_name": "FrancescoCognome/termoose"}},
                        "head": {"ref": "feature/smoke", "sha": "e" * 40,
                                 "repo": {"full_name": "FrancescoCognome/termoose"}},
                        "labels": [{"name": "tab:ready"}],
                    }
                    raise PrQueueError("POST response timed out")
                return super(LostRequeueResponsePublisher, inner_self)._request(
                    method, path, payload,
                )

        new_head = {
            "state": "open", "draft": True,
            "base": {"ref": "main", "sha": "c" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "head": {"ref": "feature/smoke", "sha": "e" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "labels": [],
        }
        publisher = LostRequeueResponsePublisher(
            [True, True], delete_error=PrQueueError("DELETE response timed out"),
            current_pr=new_head,
        )
        result = self._publish(publisher)
        self.assertEqual(result["label_removal"], {"status": "requeued"})
        self.assertEqual(
            [item[0] for item in publisher.requests],
            ["POST", "DELETE", "GET", "POST", "GET"],
        )

    def test_ambiguous_delete_with_new_head_already_queued_does_not_duplicate_label(self):
        from coordination.worker.pr_queue import PrQueueError
        current_pr = {
            "state": "open", "draft": True,
            "base": {"ref": "main", "sha": "c" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "head": {"ref": "feature/smoke", "sha": "e" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "labels": [{"name": "tab:ready"}],
        }
        publisher = self.FakePublisher(
            [True, True], delete_error=PrQueueError("DELETE response timed out"),
            current_pr=current_pr,
        )
        result = self._publish(publisher)
        self.assertEqual(result["label_removal"], {"status": "requeued"})
        self.assertEqual([item[0] for item in publisher.requests], ["POST", "DELETE", "GET"])

    def test_post_delete_readback_error_reconciles_same_head(self):
        from coordination.worker.pr_queue import PrQueueError
        current_pr = {
            "state": "open", "draft": True,
            "base": {"ref": "main", "sha": "c" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "head": {"ref": "feature/smoke", "sha": HEAD,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "labels": [],
        }
        publisher = self.FakePublisher(
            [True, True, PrQueueError("post-delete read timed out")],
            current_pr=current_pr,
        )
        result = self._publish(publisher)
        self.assertEqual(result["label_removal"], {"status": "removed"})
        self.assertEqual([item[0] for item in publisher.requests], ["POST", "DELETE", "GET"])

    def test_new_head_after_delete_is_requeued(self):
        from coordination.worker.pr_queue import PrQueueError
        publisher = self.FakePublisher([True, True, PrQueueError("head changed")])
        result = self._publish(publisher)
        self.assertEqual(result["label_removal"], {"status": "requeued"})
        self.assertEqual([item[0] for item in publisher.requests], ["POST", "DELETE", "GET", "POST"])
        self.assertTrue(publisher.requests[3][1].endswith("/issues/12/labels"))

    def test_head_change_before_delete_keeps_receipt_published(self):
        from coordination.worker.pr_queue import PrQueueError
        publisher = self.FakePublisher([True, PrQueueError("head changed")])
        result = self._publish(publisher)
        self.assertTrue(result["comment_url"].endswith("#issuecomment-123"))
        self.assertEqual(result["label_removal"]["status"], "failed")
        self.assertEqual([item[0] for item in publisher.requests], ["POST"])

    def test_base_change_is_not_requeued_after_head_race(self):
        from coordination.worker.pr_queue import PrQueueError
        changed_base = {
            "state": "open", "draft": True,
            "base": {"ref": "release", "sha": "e" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "head": {"ref": "feature/smoke", "sha": "d" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "labels": [],
        }
        publisher = self.FakePublisher(
            [True, True, PrQueueError("head changed")], current_pr=changed_base,
        )
        result = self._publish(publisher)
        self.assertEqual(result["label_removal"]["status"], "failed")
        self.assertEqual([item[0] for item in publisher.requests], ["POST", "DELETE", "GET"])

    def test_non_draft_pr_is_not_requeued_after_head_race(self):
        from coordination.worker.pr_queue import PrQueueError
        ready_pr = {
            "state": "open", "draft": False,
            "base": {"ref": "main", "sha": "c" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "head": {"ref": "feature/smoke", "sha": "d" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "labels": [],
        }
        publisher = self.FakePublisher(
            [True, True, PrQueueError("head changed")], current_pr=ready_pr,
        )
        result = self._publish(publisher)
        self.assertEqual(result["label_removal"]["status"], "failed")
        self.assertEqual([item[0] for item in publisher.requests], ["POST", "DELETE", "GET"])

    def test_forked_head_is_not_requeued_after_head_race(self):
        from coordination.worker.pr_queue import PrQueueError
        forked_pr = {
            "state": "open", "draft": True,
            "base": {"ref": "main", "sha": "c" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "head": {"ref": "feature/smoke", "sha": "d" * 40,
                     "repo": {"full_name": "attacker/termoose-fork"}},
            "labels": [],
        }
        publisher = self.FakePublisher(
            [True, True, PrQueueError("head changed")], current_pr=forked_pr,
        )
        result = self._publish(publisher)
        self.assertEqual(result["label_removal"]["status"], "failed")
        self.assertEqual([item[0] for item in publisher.requests], ["POST", "DELETE", "GET"])

    def test_closed_pr_is_not_requeued_after_head_race(self):
        from coordination.worker.pr_queue import PrQueueError
        closed_pr = {
            "state": "closed", "draft": True,
            "base": {"ref": "main", "sha": "c" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "head": {"ref": "feature/smoke", "sha": "d" * 40,
                     "repo": {"full_name": "FrancescoCognome/termoose"}},
            "labels": [],
        }
        publisher = self.FakePublisher(
            [True, True, PrQueueError("head changed")], current_pr=closed_pr,
        )
        result = self._publish(publisher)
        self.assertEqual(result["label_removal"]["status"], "failed")
        self.assertEqual([item[0] for item in publisher.requests], ["POST", "DELETE", "GET"])

    def test_already_removed_label_is_reported_without_delete(self):
        publisher = self.FakePublisher([True, False])
        result = self._publish(publisher)
        self.assertEqual(result["label_removal"], {"status": "already_absent"})
        self.assertEqual([item[0] for item in publisher.requests], ["POST"])


class SmokeMainCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = self.temp.name
        self.candidate = ReadyPullRequest(
            number=12,
            title="Approved smoke fixture",
            url="https://github.com/FrancescoCognome/termoose/pull/12",
            head_ref="feat/approved-smoke",
            head_sha=HEAD,
            base_ref="main",
            base_sha=BASE,
            labels=("tab:ready",),
        )
        self.snapshot = PrQueueSnapshot(
            repository="FrancescoCognome/termoose",
            candidates=(self.candidate,),
            scanned=1,
            truncated=False,
        )

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, *, candidate=None, requested_sha=HEAD, truncated=False,
               comment_state=("missing", None), current_pr_ready=True,
               execution_pr_ready=True, publisher_token_error=False,
               prepare_error=False, publish_error=False,
               operator_authenticator=lambda _home: None):
        candidate = candidate or self.candidate
        snapshot = PrQueueSnapshot(
            repository="FrancescoCognome/termoose",
            candidates=(candidate,),
            scanned=1,
            truncated=truncated,
        )
        read_publisher = FakePublisher(comment_state=comment_state)
        read_publisher.token = "read-token"
        read_publisher._verify_current_pr = lambda **kwargs: current_pr_ready
        write_publisher = FakePublisher()
        write_publisher._verify_current_pr = lambda **kwargs: execution_pr_ready
        output = StringIO()
        token_reads = []

        def read_token(path):
            token_reads.append(str(path))
            if len(token_reads) == 1:
                return "read-token"
            if publisher_token_error:
                raise PrQueueError("publisher token unavailable")
            return "publisher-token"

        smoke_result = {
            "status": "passed", "platform": "android", "nonce": NONCE, "output_bytes": 64,
        }

        def run_smoke(*args, **kwargs):
            if read_publisher.token is not None:
                raise AssertionError("read PAT reference remained available during smoke")
            return smoke_result

        with patch.dict(os.environ, {"HOME": self.home}), \
             patch.object(smoke, "read_dedicated_token", side_effect=read_token), \
             patch.object(smoke, "GitHubPrQueueClient") as client_type, \
             patch.object(smoke, "GitHubPrReportPublisher", side_effect=[read_publisher, write_publisher]) as publisher_type, \
             patch.object(smoke, "PrWorktreeManager") as manager_type, \
             patch.object(smoke, "read_approved_smoke_blob", return_value=APPROVED) as read_blob, \
             patch.object(smoke, "run_approved_smoke", side_effect=run_smoke) as run_smoke, \
             patch.object(smoke, "publish_smoke_result", return_value={"comment_url": COMMENT_URL, "label_removal": {"status": "removed"}}) as publish, \
             redirect_stdout(output):
            client_type.return_value.list_ready.return_value = snapshot
            if prepare_error:
                manager_type.return_value.prepare.side_effect = smoke.PrWorktreeError(
                    "synthetic fetch failure",
                )
            if publish_error:
                publish.side_effect = smoke.SmokeError("synthetic publication failure")
            args = [
                "--repository", "FrancescoCognome/termoose",
                "--pr-number", "12",
                "--head-sha", requested_sha,
                "--token-file", str(self.home + "/read.token"),
                "--publisher-token-file", str(self.home + "/publisher.token"),
            ]
            status = smoke.main(args, operator_authenticator=operator_authenticator)

        import json
        return {
            "status": status,
            "result": json.loads(output.getvalue()),
            "client_type": client_type,
            "publisher_type": publisher_type,
            "manager_type": manager_type,
            "read_blob": read_blob,
            "run_smoke": run_smoke,
            "publish": publish,
            "token_reads": token_reads,
            "read_publisher": read_publisher,
        }

    def test_weekly_login_failure_blocks_before_token_reads(self):
        def reject(_home):
            raise OperatorAuthError("weekly login required")

        result = self.invoke(operator_authenticator=reject)
        self.assertEqual(result["status"], 2)
        self.assertEqual(result["token_reads"], [])
        self.assertEqual(result["result"]["stage"], "preflight")

    def test_main_runs_only_selected_sha_and_publishes_receipt(self):
        result = self.invoke()
        self.assertEqual(result["status"], 0)
        self.assertEqual(result["result"]["status"], "passed")
        self.assertEqual(result["result"]["head_sha"], HEAD)
        self.assertEqual(result["result"]["publication"], "published")
        self.assertEqual(result["result"]["stage"], "published")
        self.assertEqual(result["result"]["label_removal"], {"status": "removed"})
        result["manager_type"].return_value.prepare.assert_called_once()
        result["read_blob"].assert_called_once()
        result["run_smoke"].assert_called_once()
        smoke_args, smoke_kwargs = result["run_smoke"].call_args
        self.assertEqual(smoke_args, (APPROVED,))
        self.assertRegex(smoke_kwargs["nonce"], r"^[0-9a-f]{32}$")
        self.assertEqual(result["result"]["nonce"], smoke_kwargs["nonce"])
        result["publish"].assert_called_once()
        self.assertEqual(len(result["token_reads"]), 2)
        self.assertIsNone(result["read_publisher"].token)

    def test_prepare_failure_does_not_consume_persistent_reservation(self):
        result = self.invoke(prepare_error=True)
        self.assertEqual(result["status"], 2)
        self.assertEqual(result["result"]["stage"], "preflight")
        self.assertEqual(result["result"]["execution"], "not-started")
        self.assertFalse(
            (Path(self.home) / ".config" / "termoose" / "smoke-attempts").exists()
        )
        result["run_smoke"].assert_not_called()
        result["publish"].assert_not_called()

    def test_publication_failure_reports_that_smoke_was_executed(self):
        result = self.invoke(publish_error=True)
        self.assertEqual(result["status"], 2)
        self.assertEqual(result["result"]["stage"], "executed")
        self.assertEqual(result["result"]["execution"], "confirmed")
        self.assertTrue(
            (Path(self.home) / ".config" / "termoose" / "smoke-attempts").exists()
        )
        result["run_smoke"].assert_called_once()
        result["publish"].assert_called_once()

    def test_main_rejects_different_requested_head_sha_before_worktree(self):
        result = self.invoke(requested_sha="d" * 40)
        self.assertEqual(result["status"], 2)
        self.assertEqual(result["result"]["status"], "blocked")
        result["manager_type"].assert_not_called()
        result["run_smoke"].assert_not_called()
        result["publish"].assert_not_called()

    def test_main_rechecks_current_pr_before_execution(self):
        result = self.invoke(current_pr_ready=False)
        self.assertEqual(result["status"], 2)
        result["manager_type"].assert_not_called()
        result["run_smoke"].assert_not_called()
        result["publish"].assert_not_called()

    def test_main_revalidates_live_pr_after_fetch_before_execution(self):
        result = self.invoke(execution_pr_ready=False)
        self.assertEqual(result["status"], 2)
        self.assertEqual(result["result"]["stage"], "preflight")
        self.assertEqual(result["result"]["execution"], "not-started")
        result["manager_type"].return_value.prepare.assert_called_once()
        result["read_blob"].assert_called_once()
        result["run_smoke"].assert_not_called()
        result["publish"].assert_not_called()
        self.assertFalse(
            (Path(self.home) / ".config" / "termoose" / "smoke-attempts").exists()
        )

    def test_main_blocks_a_second_run_when_receipt_already_exists(self):
        result = self.invoke(comment_state=("found", COMMENT_URL))
        self.assertEqual(result["status"], 2)
        self.assertIn("already exists", result["result"]["error"])
        result["manager_type"].assert_not_called()
        result["run_smoke"].assert_not_called()
        result["publish"].assert_not_called()

    def test_main_blocks_repeated_attempt_after_prior_process_exit(self):
        first = self.invoke()
        self.assertEqual(first["status"], 0)
        second = self.invoke()
        self.assertEqual(second["status"], 2)
        self.assertIn("already has a reserved smoke attempt", second["result"]["error"])
        # The exact pinned worktree/blob is prepared before checking the
        # persistent reservation; the marker still prevents a second execution.
        second["manager_type"].assert_called_once()
        second["manager_type"].return_value.prepare.assert_called_once()
        second["run_smoke"].assert_not_called()
        second["publish"].assert_not_called()

    def test_main_blocks_truncated_pr_queue(self):
        result = self.invoke(truncated=True)
        self.assertEqual(result["status"], 2)
        result["manager_type"].assert_not_called()
        result["run_smoke"].assert_not_called()
        result["publish"].assert_not_called()

    def test_missing_publisher_token_does_not_claim_publication(self):
        result = self.invoke(publisher_token_error=True)
        self.assertEqual(result["status"], 2)
        self.assertEqual(result["result"]["status"], "blocked")
        self.assertEqual(result["result"]["publication"] if "publication" in result["result"] else "not-reported", "not-reported")
        result["manager_type"].assert_not_called()
        result["run_smoke"].assert_not_called()
        result["publish"].assert_not_called()

    def test_local_reservation_serializes_concurrent_processes(self):
        script = "\n".join([
            "from pathlib import Path",
            "import sys",
            "from coordination.worker.bridge_smoke_cli import reserve_smoke_attempt, SmokeError",
            "try:",
            "    with reserve_smoke_attempt(Path(sys.argv[1]), number=12, head_sha=sys.argv[2], base_sha=sys.argv[3]):",
            "        raise SystemExit(0)",
            "except SmokeError as exc:",
            "    print(str(exc))",
            "    raise SystemExit(2)",
        ])
        with smoke.reserve_smoke_attempt(
            Path(self.home), number=12, head_sha=HEAD, base_sha=BASE,
        ):
            result = subprocess.run(
                [sys.executable, "-c", script, self.home, HEAD, BASE],
                capture_output=True, text=True, timeout=5,
            )
        self.assertEqual(result.returncode, 2)
        self.assertIn("already in progress", result.stdout)

    def test_local_reservation_fsyncs_each_parent_directory(self):
        home = Path(self.home)
        with patch.object(smoke, "_fsync_directory", wraps=smoke._fsync_directory) as sync:
            with smoke.reserve_smoke_attempt(
                home, number=12, head_sha=HEAD, base_sha=BASE,
            ):
                pass
        synced = [call.args[0] for call in sync.call_args_list]
        self.assertEqual(
            synced,
            [
                home,
                home / ".config",
                home / ".config" / "termoose",
                home / ".config" / "termoose" / "smoke-attempts",
            ],
        )

    def test_local_reservation_survives_process_exit(self):
        home = Path(self.home)
        with smoke.reserve_smoke_attempt(
            home, number=12, head_sha=HEAD, base_sha=BASE,
        ):
            pass
        with self.assertRaisesRegex(smoke.SmokeError, "already has a reserved smoke attempt"):
            with smoke.reserve_smoke_attempt(
                home, number=12, head_sha=HEAD, base_sha=BASE,
            ):
                self.fail("persistent reservation unexpectedly allowed a retry")


    def test_local_reservation_rejects_insecure_home_permissions(self):
        home = Path(self.home)
        home.chmod(0o777)
        with self.assertRaisesRegex(smoke.SmokeError, "HOME is not a private directory"):
            with smoke.reserve_smoke_attempt(home, number=12, head_sha=HEAD, base_sha=BASE):
                self.fail("insecure HOME unexpectedly accepted")

    def test_local_reservation_rejects_symlink_attempt_directory(self):
        home = Path(self.home)
        config = home / ".config"
        config.mkdir(mode=0o700)
        termoose_dir = config / "termoose"
        termoose_dir.mkdir(mode=0o700)
        target = home / "outside"
        target.mkdir(mode=0o700)
        (termoose_dir / "smoke-attempts").symlink_to(target, target_is_directory=True)
        with self.assertRaisesRegex(smoke.SmokeError, "state directory is not private"):
            with smoke.reserve_smoke_attempt(home, number=12, head_sha=HEAD, base_sha=BASE):
                self.fail("symlink attempt directory unexpectedly accepted")

    def test_partial_marker_write_fails_closed_and_keeps_retry_blocked(self):
        home = Path(self.home)
        original_write = smoke.os.write
        calls = 0

        def partial_then_fail(fd, data):
            nonlocal calls
            calls += 1
            if calls == 1:
                return original_write(fd, data[:5])
            raise OSError("synthetic interrupted marker write")

        with patch.object(smoke.os, "write", side_effect=partial_then_fail):
            with self.assertRaisesRegex(smoke.SmokeError, "marker could not be persisted"):
                with smoke.reserve_smoke_attempt(home, number=12, head_sha=HEAD, base_sha=BASE):
                    self.fail("partial marker write unexpectedly reached execution")
        with self.assertRaisesRegex(smoke.SmokeError, "already has a reserved smoke attempt"):
            with smoke.reserve_smoke_attempt(home, number=12, head_sha=HEAD, base_sha=BASE):
                self.fail("partial marker unexpectedly allowed retry")



    def test_local_reservation_rejects_hardlinked_lock_file(self):
        home = Path(self.home)
        config = home / ".config"
        config.mkdir(mode=0o700)
        termoose_dir = config / "termoose"
        termoose_dir.mkdir(mode=0o700)
        attempts = termoose_dir / "smoke-attempts"
        attempts.mkdir(mode=0o700)
        identity = f"{smoke._REPOSITORY}\n12\n{HEAD}\n{BASE}".encode("ascii")
        key = hashlib.sha256(identity).hexdigest()
        lock = attempts / f"{key}.lock"
        lock.write_text("", encoding="ascii")
        os.link(lock, attempts / "lock-alias")
        with self.assertRaisesRegex(smoke.SmokeError, "lock failed private-file checks"):
            with smoke.reserve_smoke_attempt(home, number=12, head_sha=HEAD, base_sha=BASE):
                self.fail("hardlinked lock unexpectedly accepted")



    def test_local_reservation_rejects_symlink_home(self):
        home = Path(self.home)
        link_dir = Path(tempfile.mkdtemp(prefix="termoose-home-link-"))
        self.addCleanup(link_dir.rmdir)
        link = link_dir / "home-link"
        link.symlink_to(home, target_is_directory=True)
        self.addCleanup(link.unlink)
        with self.assertRaisesRegex(smoke.SmokeError, "HOME is not a private directory"):
            with smoke.reserve_smoke_attempt(link, number=12, head_sha=HEAD, base_sha=BASE):
                self.fail("symlink HOME unexpectedly accepted")



if __name__ == "__main__":
    unittest.main()
