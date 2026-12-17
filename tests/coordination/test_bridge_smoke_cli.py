from __future__ import annotations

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
        return self.comment_state

    def _request(self, method, path, payload=None):
        self.requests.append((method, path, payload))
        body = payload["body"]
        return {
            "id": 99,
            "body": body,
            "html_url": f"https://github.com/FrancescoCognome/termoose/pull/12#issuecomment-99",
        }, {}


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

    def test_publishes_one_receipt_bound_to_exact_pr_and_shas(self):
        publisher = FakePublisher()
        self.assertEqual(self._publish(publisher), COMMENT_URL)
        self.assertEqual(len(publisher.requests), 1)
        method, path, payload = publisher.requests[0]
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/repos/FrancescoCognome/termoose/issues/12/comments")
        body = payload["body"]
        self.assertIn(f"pr=12 head={HEAD} base={BASE}", body)
        self.assertIn("f42fc4630badf6df64906644c733737524ac0e88", body)
        self.assertIn("Run nonce: " + NONCE, body)
        self.assertEqual(len(publisher.verify_calls), 2)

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

    def test_pr_change_after_post_does_not_return_success(self):
        publisher = FakePublisher(
            verifications=(True, PrQueueError("PR head changed after POST")),
        )
        with self.assertRaisesRegex(smoke.SmokeError, "publication failed closed"):
            self._publish(publisher)
        self.assertEqual(len(publisher.requests), 1)

    def test_lost_ready_label_after_post_does_not_return_success(self):
        publisher = FakePublisher(verifications=(True, False))
        with self.assertRaisesRegex(smoke.SmokeError, "lost its tab:ready label"):
            self._publish(publisher)
        self.assertEqual(len(publisher.requests), 1)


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
               publisher_token_error=False):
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
             patch.object(smoke, "publish_smoke_result", return_value=COMMENT_URL) as publish, \
             redirect_stdout(output):
            client_type.return_value.list_ready.return_value = snapshot
            args = [
                "--repository", "FrancescoCognome/termoose",
                "--pr-number", "12",
                "--head-sha", requested_sha,
                "--token-file", str(self.home + "/read.token"),
                "--publisher-token-file", str(self.home + "/publisher.token"),
            ]
            status = smoke.main(args)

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

    def test_main_runs_only_selected_sha_and_publishes_receipt(self):
        result = self.invoke()
        self.assertEqual(result["status"], 0)
        self.assertEqual(result["result"]["status"], "passed")
        self.assertEqual(result["result"]["head_sha"], HEAD)
        self.assertEqual(result["result"]["publication"], "published")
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
        second["manager_type"].assert_not_called()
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


if __name__ == "__main__":
    unittest.main()
