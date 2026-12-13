from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from threading import Barrier, Lock
from types import SimpleNamespace
from unittest.mock import Mock, patch

from coordination.worker.git_adapter import GitAdapterError, GitTransport
from coordination.worker.orchestrator_cli import main
from coordination.worker.recovery import RecoveryInspectionError, inspect_claim_recovery

TASK_ID = "TAB-20261204-001"
CLAIM_SHA = "a" * 40
OTHER_SHA = "b" * 40
CLAIM_REF = f"refs/heads/tab/claims/{TASK_ID}"


class FakeTransport:
    def __init__(self, repo: Path, remote_commit: str | None = None):
        self.repo = repo
        self.remote_commit = remote_commit
        self.inspect_calls: list[str] = []
        self.failure: Exception | None = None
        self.remote_sequence: list[str | None] | None = None

    def inspect_claim_ref(self, task_id: str) -> str | None:
        self.inspect_calls.append(task_id)
        if self.failure is not None:
            raise self.failure
        if self.remote_sequence is not None:
            if not self.remote_sequence:
                raise AssertionError("remote observation sequence exhausted")
            return self.remote_sequence.pop(0)
        return self.remote_commit


class RecoveryInspectionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.repo = Path(self.temporary.name) / "repo"
        (self.repo / ".git").mkdir(parents=True)
        os.chmod(self.repo / ".git", 0o700)
        self.transport = FakeTransport(self.repo)

    def tearDown(self):
        self.temporary.cleanup()

    def _write_state(self, *, claim_commit: str = CLAIM_SHA, status: str = "claimed") -> Path:
        state_dir = self.repo / ".git" / "tab-state"
        state_dir.mkdir(mode=0o700, exist_ok=True)
        os.chmod(state_dir, 0o700)
        state_path = state_dir / f"{TASK_ID}.json"
        state_path.write_text(json.dumps({
            "task_id": TASK_ID,
            "status": status,
            "claim_commit": claim_commit,
        }) + "\n", encoding="utf-8")
        os.chmod(state_path, 0o600)
        return state_path

    def test_no_claim_is_read_only_and_does_not_create_state_directory(self):
        result = inspect_claim_recovery(self.transport, task_id=TASK_ID)
        self.assertEqual(result["classification"], "no-claim")
        self.assertFalse(result["action_required"])
        self.assertEqual(result["mutations"], "none")
        self.assertEqual(result["takeover"], "not-attempted")
        self.assertFalse((self.repo / ".git" / "tab-state").exists())
        self.assertEqual(self.transport.inspect_calls, [TASK_ID, TASK_ID])

    def test_matching_local_receipt_and_remote_claim_are_consistent(self):
        self._write_state()
        self.transport.remote_commit = CLAIM_SHA
        result = inspect_claim_recovery(self.transport, task_id=TASK_ID)
        self.assertEqual(result["classification"], "consistent")
        self.assertEqual(result["local_status"], "claimed")
        self.assertEqual(result["remote_claim_commit"], CLAIM_SHA)
        self.assertFalse(result["action_required"])

    def test_remote_claim_without_local_receipt_is_orphaned_not_taken_over(self):
        self.transport.remote_commit = CLAIM_SHA
        result = inspect_claim_recovery(self.transport, task_id=TASK_ID)
        self.assertEqual(result["classification"], "orphaned-remote-claim")
        self.assertTrue(result["action_required"])
        self.assertEqual(result["automatic_recovery"], "not-performed")
        self.assertEqual(result["takeover"], "not-attempted")

    def test_local_receipt_without_remote_claim_requires_manual_review(self):
        self._write_state()
        result = inspect_claim_recovery(self.transport, task_id=TASK_ID)
        self.assertEqual(result["classification"], "local-state-without-remote-claim")
        self.assertTrue(result["action_required"])

    def test_mismatched_remote_claim_commit_requires_manual_review(self):
        self._write_state()
        self.transport.remote_commit = OTHER_SHA
        result = inspect_claim_recovery(self.transport, task_id=TASK_ID)
        self.assertEqual(result["classification"], "claim-ref-mismatch")
        self.assertTrue(result["action_required"])

    def test_symlink_state_file_is_invalid_and_target_is_not_used(self):
        state_dir = self.repo / ".git" / "tab-state"
        state_dir.mkdir(mode=0o700)
        os.chmod(state_dir, 0o700)
        target = Path(self.temporary.name) / "outside.json"
        target.write_text(json.dumps({
            "task_id": TASK_ID, "status": "claimed", "claim_commit": CLAIM_SHA,
        }), encoding="utf-8")
        (state_dir / f"{TASK_ID}.json").symlink_to(target)
        self.transport.remote_commit = CLAIM_SHA
        result = inspect_claim_recovery(self.transport, task_id=TASK_ID)
        self.assertEqual(result["classification"], "local-state-invalid")
        self.assertEqual(result["local_state"], "invalid")
        self.assertTrue(result["action_required"])

    def test_state_directory_symlink_swap_is_rejected_without_following_target(self):
        state_path = self._write_state()
        state_dir = state_path.parent
        outside_dir = Path(self.temporary.name) / "outside-state"
        outside_dir.mkdir(mode=0o700)
        outside_state = outside_dir / f"{TASK_ID}.json"
        outside_state.write_text(json.dumps({
            "task_id": TASK_ID,
            "status": "claimed",
            "claim_commit": OTHER_SHA,
        }) + "\n", encoding="utf-8")
        os.chmod(outside_state, 0o600)
        moved_dir = self.repo / ".git" / "tab-state-original"
        real_open = os.open
        swapped = False

        def swap_parent_before_open(path, flags, *args, **kwargs):
            nonlocal swapped
            if path == "tab-state" and kwargs.get("dir_fd") is not None and not swapped:
                os.rename(state_dir, moved_dir)
                os.symlink(outside_dir, state_dir, target_is_directory=True)
                swapped = True
            return real_open(path, flags, *args, **kwargs)

        self.transport.remote_commit = OTHER_SHA

        supported_dir_fd = set(os.supports_dir_fd)
        with patch("coordination.worker.recovery.os.open", side_effect=swap_parent_before_open) as patched_open:
            with patch("coordination.worker.recovery.os.supports_dir_fd", supported_dir_fd | {patched_open}):
                result = inspect_claim_recovery(self.transport, task_id=TASK_ID)

        self.assertTrue(swapped)
        self.assertEqual(result["classification"], "local-state-invalid")
        self.assertEqual(result["local_state"], "invalid")
        self.assertTrue(result["action_required"])
        self.assertEqual(result["automatic_recovery"], "not-performed")
        self.assertEqual(result["takeover"], "not-attempted")
        self.assertEqual(
            outside_state.read_text(encoding="utf-8"),
            json.dumps({
                "task_id": TASK_ID,
                "status": "claimed",
                "claim_commit": OTHER_SHA,
            }) + "\n",
        )

    def test_remote_inspection_failure_is_not_misclassified_as_no_claim(self):
        self.transport.failure = GitAdapterError("private diagnostic must not be echoed")
        result = inspect_claim_recovery(self.transport, task_id=TASK_ID)
        self.assertEqual(result["classification"], "remote-inspection-unavailable")
        self.assertEqual(result["remote_claim"], "unavailable")
        self.assertTrue(result["action_required"])

    def test_invalid_task_id_is_rejected_before_remote_access(self):
        with self.assertRaises(RecoveryInspectionError):
            inspect_claim_recovery(self.transport, task_id="../TAB-20261204-001")
        self.assertEqual(self.transport.inspect_calls, [])

    def test_git_transport_reads_exact_claim_ref_without_mutating_refs(self):
        transport = object.__new__(GitTransport)
        transport.remote = "origin"
        transport._git = Mock(return_value=SimpleNamespace(
            returncode=0, stdout=f"{CLAIM_SHA}\t{CLAIM_REF}\n"
        ))
        self.assertEqual(transport.inspect_claim_ref(TASK_ID), CLAIM_SHA)
        transport._git.assert_called_once_with(
            "ls-remote", "--heads", "origin", CLAIM_REF, check=False
        )

    def test_git_transport_reads_bare_remote_claim_without_fetch_head(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bare = root / "remote.git"
            repo = root / "checkout"
            subprocess.run(["git", "init", "--bare", str(bare)], check=True,
                           capture_output=True, text=True)
            subprocess.run(["git", "init", str(repo)], check=True,
                           capture_output=True, text=True)
            for key, value in (("user.name", "TAB Test"), ("user.email", "tab-test@localhost")):
                subprocess.run(["git", "config", key, value], cwd=repo, check=True,
                               capture_output=True, text=True)
            (repo / "seed.txt").write_text("synthetic claim fixture\\n", encoding="utf-8")
            subprocess.run(["git", "add", "seed.txt"], cwd=repo, check=True,
                           capture_output=True, text=True)
            subprocess.run(["git", "commit", "-m", "seed claim fixture"], cwd=repo, check=True,
                           capture_output=True, text=True)
            commit = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=repo, check=True,
                capture_output=True, text=True,
            ).stdout.strip()
            subprocess.run(["git", "remote", "add", "origin", str(bare)], cwd=repo, check=True,
                           capture_output=True, text=True)
            subprocess.run(
                ["git", "push", "origin", f"HEAD:{CLAIM_REF}"], cwd=repo, check=True,
                capture_output=True, text=True,
            )

            transport = GitTransport(repo)
            fetch_head = repo / ".git" / "FETCH_HEAD"
            self.assertFalse(fetch_head.exists())
            self.assertEqual(transport.inspect_claim_ref(TASK_ID), commit)
            self.assertIsNone(transport.inspect_claim_ref("TAB-20261204-002"))
            self.assertFalse(fetch_head.exists())

    def test_git_transport_rejects_ambiguous_claim_ref_output(self):
        transport = object.__new__(GitTransport)
        transport.remote = "origin"
        transport._git = Mock(return_value=SimpleNamespace(
            returncode=0,
            stdout=f"{CLAIM_SHA}\t{CLAIM_REF}\n{OTHER_SHA}\t{CLAIM_REF}\n",
        ))
        with self.assertRaisesRegex(GitAdapterError, "ambiguous"):
            transport.inspect_claim_ref(TASK_ID)

    def test_cli_inspect_recovery_does_not_load_policy_and_returns_manual_review_status(self):
        fake_transport = object()
        expected = {
            "task_id": TASK_ID,
            "classification": "orphaned-remote-claim",
            "action_required": True,
            "mutations": "none",
            "takeover": "not-attempted",
        }
        output = __import__("io").StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.GitTransport", return_value=fake_transport),
            patch("coordination.worker.orchestrator_cli.load_local_policy") as load_policy,
            patch("coordination.worker.orchestrator_cli.inspect_claim_recovery", return_value=expected) as inspect,
            patch("sys.stdout", output),
        ):
            result = main([
                "--repo", "/unused/repo",
                "inspect-recovery", TASK_ID,
            ])
        self.assertEqual(result, 1)
        load_policy.assert_not_called()
        inspect.assert_called_once_with(fake_transport, task_id=TASK_ID)
        self.assertEqual(json.loads(output.getvalue()), expected)


    def test_cli_inspect_recovery_is_read_only_against_real_bare_remote(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bare = root / "remote.git"
            repo = root / "checkout"
            subprocess.run(
                ["git", "init", "--bare", "--initial-branch=main", str(bare)],
                check=True, capture_output=True, text=True,
            )
            subprocess.run(
                ["git", "init", "--initial-branch=main", str(repo)],
                check=True, capture_output=True, text=True,
            )
            for key, value in (("user.name", "TAB Test"), ("user.email", "tab-test@localhost")):
                subprocess.run(
                    ["git", "config", key, value], cwd=repo, check=True,
                    capture_output=True, text=True,
                )
            (repo / "seed.txt").write_text("synthetic recovery fixture\\n", encoding="utf-8")
            subprocess.run(["git", "add", "seed.txt"], cwd=repo, check=True,
                           capture_output=True, text=True)
            subprocess.run(["git", "commit", "-m", "seed recovery fixture"], cwd=repo, check=True,
                           capture_output=True, text=True)
            commit = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=repo, check=True,
                capture_output=True, text=True,
            ).stdout.strip()
            subprocess.run(["git", "remote", "add", "origin", str(bare)], cwd=repo, check=True,
                           capture_output=True, text=True)
            subprocess.run(["git", "push", "origin", "main"], cwd=repo, check=True,
                           capture_output=True, text=True)
            subprocess.run(
                ["git", "push", "origin", f"{commit}:{CLAIM_REF}"], cwd=repo, check=True,
                capture_output=True, text=True,
            )

            def git_output(*args):
                return subprocess.run(
                    ["git", *args], cwd=repo, check=True,
                    capture_output=True, text=True,
                ).stdout

            before_local_refs = git_output("for-each-ref", "--format=%(refname) %(objectname)")
            before_remote_refs = git_output("ls-remote", "--heads", "origin")
            before_status = git_output("status", "--porcelain", "--untracked-files=all")
            fetch_head = repo / ".git" / "FETCH_HEAD"
            state_dir = repo / ".git" / "tab-state"
            self.assertFalse(fetch_head.exists())
            self.assertFalse(state_dir.exists())

            output = __import__("io").StringIO()
            with (
                patch("coordination.worker.orchestrator_cli.load_local_policy") as load_policy,
                patch("sys.stdout", output),
            ):
                result = main([
                    "--repo", str(repo),
                    "inspect-recovery", TASK_ID,
                ])

            payload = json.loads(output.getvalue())
            self.assertEqual(result, 1)
            self.assertEqual(payload["classification"], "orphaned-remote-claim")
            self.assertEqual(payload["remote_claim"], "present")
            self.assertEqual(payload["remote_claim_commit"], commit)
            self.assertEqual(payload["automatic_recovery"], "not-performed")
            self.assertEqual(payload["takeover"], "not-attempted")
            self.assertEqual(payload["mutations"], "none")
            self.assertEqual(payload["execution"], "not-performed")
            self.assertEqual(payload["goose"], "not-invoked")
            load_policy.assert_not_called()
            self.assertFalse(fetch_head.exists())
            self.assertFalse(state_dir.exists())
            self.assertEqual(git_output("for-each-ref", "--format=%(refname) %(objectname)"),
                             before_local_refs)
            self.assertEqual(git_output("ls-remote", "--heads", "origin"), before_remote_refs)
            self.assertEqual(git_output("status", "--porcelain", "--untracked-files=all"),
                             before_status)
            self.assertEqual(before_status, "")


    def test_remote_claim_ref_change_between_observations_requires_manual_review(self):
        receipt = self._write_state()
        before_receipt = receipt.read_bytes()
        self.transport.remote_sequence = [CLAIM_SHA, OTHER_SHA]

        result = inspect_claim_recovery(self.transport, task_id=TASK_ID)

        self.assertEqual(result["classification"], "remote-claim-changed-during-inspection")
        self.assertEqual(result["remote_claim"], "unstable")
        self.assertIsNone(result["remote_claim_commit"])
        self.assertTrue(result["action_required"])
        self.assertEqual(result["automatic_recovery"], "not-performed")
        self.assertEqual(result["takeover"], "not-attempted")
        self.assertEqual(result["mutations"], "none")
        self.assertEqual(self.transport.inspect_calls, [TASK_ID, TASK_ID])
        self.assertEqual(receipt.read_bytes(), before_receipt)

    def test_two_concurrent_recovery_inspections_remain_read_only(self):
        receipt = self._write_state()
        before_receipt = receipt.read_bytes()

        class BarrierTransport(FakeTransport):
            def __init__(self, repo: Path):
                super().__init__(repo, remote_commit=CLAIM_SHA)
                self.barrier = Barrier(2)
                self.call_lock = Lock()

            def inspect_claim_ref(self, task_id: str) -> str | None:
                with self.call_lock:
                    self.inspect_calls.append(task_id)
                self.barrier.wait(timeout=5)
                return self.remote_commit

        transport = BarrierTransport(self.repo)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(
                lambda _: inspect_claim_recovery(transport, task_id=TASK_ID),
                range(2),
            ))

        self.assertEqual(len(transport.inspect_calls), 4)
        for result in results:
            self.assertEqual(result["classification"], "consistent")
            self.assertFalse(result["action_required"])
            self.assertEqual(result["mutations"], "none")
            self.assertEqual(result["takeover"], "not-attempted")
            self.assertEqual(result["automatic_recovery"], "not-performed")
        self.assertEqual(receipt.read_bytes(), before_receipt)
        self.assertEqual(sorted(path.name for path in receipt.parent.iterdir()), [receipt.name])


if __name__ == "__main__":
    unittest.main()
