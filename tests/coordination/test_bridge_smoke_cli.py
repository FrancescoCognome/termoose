from __future__ import annotations

import os
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from coordination.worker import bridge_smoke_cli as smoke
from coordination.worker.pr_worktree import PrWorktreeError


APPROVED = b'import sys\nprint("TERMOOSE_SMOKE_OK", sys.argv[1], sys.platform)\n'
NONCE = "a" * 32
HEAD = "b" * 40


class FakeManager:
    def __init__(self, content):
        self.content = content
        self.calls = []

    def _git(self, *args):
        self.calls.append(args)
        return self.content


class ApprovedSmokeBlobTests(unittest.TestCase):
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
            return "missing", None

        def _request(self, method, path, payload=None):
            self.requests.append((method, path, payload))
            if method == "GET" and path.endswith("/pulls/12"):
                return self.current_pr, {}
            if method == "POST" and path.endswith("/comments"):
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
        publisher = self.FakePublisher([True, True], delete_error=PrQueueError("cleanup denied"))
        result = self._publish(publisher)
        self.assertTrue(result["comment_url"].endswith("#issuecomment-123"))
        self.assertEqual(result["label_removal"]["status"], "failed")
        self.assertEqual(result["label_removal"]["error"], "cleanup denied")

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


if __name__ == "__main__":
    unittest.main()
