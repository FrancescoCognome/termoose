from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import unittest

from coordination.worker.pr_cluster_handoff import (
    PrepareAuditHandoffError,
    prepared_worktree_from_result,
)
from coordination.worker.pr_cluster_prepare import (
    OPERATION_ID,
    PREPARE_AUDIT_SCHEMA,
    PrepareAuditResult,
)


_OWNER = "FrancescoCognome"
_REPO = "termoose"
_REPOSITORY_ID = 1473002773
_NUMBER = 12
_BASE_REF = "main"
_BASE_SHA = "b" * 40
_HEAD_REF = "feat/chatgpt/test-feature"
_HEAD_SHA = "a" * 40


def _result(**changes) -> PrepareAuditResult:
    result = PrepareAuditResult(
        schema=PREPARE_AUDIT_SCHEMA,
        operation_id=OPERATION_ID,
        status="prepared",
        repository=f"{_OWNER}/{_REPO}",
        repository_id=_REPOSITORY_ID,
        pull_request_number=_NUMBER,
        base_ref=_BASE_REF,
        base_sha=_BASE_SHA,
        head_ref=_HEAD_REF,
        head_sha=_HEAD_SHA,
        tree_sha="d" * 40,
        tree_entry_count=3,
        tree_file_count=2,
        tree_total_file_bytes=128,
        tree_max_file_bytes=96,
        tree_max_path_depth=2,
        auditor_preflight="passed",
        workspace_name=f"pr-{_NUMBER}-{_HEAD_SHA[:12]}",
        workspace_head_sha=_HEAD_SHA,
        workspace_detached=True,
        workspace_private=True,
        github_mutations="none",
        fetch_credential="discarded-after-fetch",
        reason=None,
    )
    return replace(result, **changes)


class PrepareAuditHandoffTests(unittest.TestCase):
    def setUp(self):
        self.home = Path("/private/nonexistent/test-home")

    def _handoff(self, result=None, **overrides):
        args = {
            "home": self.home,
            "owner": _OWNER,
            "repo": _REPO,
            "repository_id": _REPOSITORY_ID,
            "number": _NUMBER,
            "base_ref": _BASE_REF,
            "base_sha": _BASE_SHA,
            "head_ref": _HEAD_REF,
            "head_sha": _HEAD_SHA,
        }
        args.update(overrides)
        return prepared_worktree_from_result(_result() if result is None else result, **args)

    def test_derives_typed_worktree_from_home_and_deterministic_name(self):
        prepared = self._handoff()
        self.assertEqual(prepared.number, _NUMBER)
        self.assertEqual(
            prepared.path,
            self.home / ".local/share/termoose/tab/worktrees"
            / f"pr-{_NUMBER}-{_HEAD_SHA[:12]}",
        )
        self.assertEqual(prepared.head_sha, _HEAD_SHA)
        self.assertEqual(prepared.base_sha, _BASE_SHA)
        self.assertEqual(prepared.head_ref, _HEAD_REF)
        self.assertEqual(prepared.base_ref, _BASE_REF)
        self.assertFalse(self.home.exists(), "handoff helper must not access the filesystem")

    def test_accepts_task_pipeline_agent_goose_branch(self):
        task_head = "agent/goose/TAB-20261229-001"
        prepared = self._handoff(
            _result(head_ref=task_head),
            head_ref=task_head,
        )
        self.assertEqual(prepared.head_ref, task_head)

    def test_rejects_malformed_task_publisher_branch(self):
        with self.assertRaisesRegex(PrepareAuditHandoffError, "fixed task ID format"):
            self._handoff(
                _result(head_ref="agent/goose/not-a-task"),
                head_ref="agent/goose/not-a-task",
            )

    def test_rejects_non_result_type(self):
        with self.assertRaises(PrepareAuditHandoffError):
            self._handoff(result={"status": "prepared"})

    def test_rejects_relative_home(self):
        with self.assertRaises(PrepareAuditHandoffError):
            self._handoff(home="relative/home")

    def test_rejects_home_path_traversal(self):
        with self.assertRaises(PrepareAuditHandoffError):
            self._handoff(home="/private/../outside/home")

    def test_rejects_invalid_schema(self):
        with self.assertRaises(PrepareAuditHandoffError):
            self._handoff(_result(schema="wrong"))

    def test_rejects_invalid_operation_id(self):
        with self.assertRaises(PrepareAuditHandoffError):
            self._handoff(_result(operation_id="tab.other.v1"))

    def test_rejects_blocked_or_non_prepared_status(self):
        for status in ("blocked", "findings", "passed", ""):
            with self.subTest(status=status), self.assertRaises(PrepareAuditHandoffError):
                self._handoff(_result(status=status))

    def test_rejects_repository_and_numeric_id_mismatch(self):
        for changes in (
            {"repository": "other/repo"},
            {"repository_id": _REPOSITORY_ID + 1},
            {"pull_request_number": _NUMBER + 1},
        ):
            with self.subTest(changes=changes), self.assertRaises(PrepareAuditHandoffError):
                self._handoff(_result(**changes))

    def test_rejects_base_and_head_ref_or_sha_mismatch(self):
        for changes in (
            {"base_ref": "release"},
            {"base_sha": "c" * 40},
            {"head_ref": "fix/other"},
            {"head_sha": "e" * 40},
        ):
            with self.subTest(changes=changes), self.assertRaises(PrepareAuditHandoffError):
                self._handoff(_result(**changes))

    def test_rejects_malformed_expected_identity(self):
        for changes in (
            {"repository_id": True},
            {"number": 0},
            {"base_sha": "short"},
            {"head_sha": "A" * 40},
            {"head_ref": "../escape"},
            {"base_ref": "other"},
        ):
            with self.subTest(changes=changes), self.assertRaises(PrepareAuditHandoffError):
                self._handoff(**changes)

    def test_rejects_workspace_name_mismatch_and_path_traversal(self):
        for name in ("pr-12-other", "../outside", "pr-12-aaaaaaaaaaaa/child", "pr-12-aaaaaaaaaaaa\\child"):
            with self.subTest(name=name), self.assertRaises(PrepareAuditHandoffError):
                self._handoff(_result(workspace_name=name))

    def test_rejects_workspace_head_mismatch(self):
        with self.assertRaises(PrepareAuditHandoffError):
            self._handoff(_result(workspace_head_sha="f" * 40))

    def test_rejects_false_detached_or_private_flags(self):
        for changes in (
            {"workspace_detached": False},
            {"workspace_private": False},
        ):
            with self.subTest(changes=changes), self.assertRaises(PrepareAuditHandoffError):
                self._handoff(_result(**changes))

    def test_rejects_github_mutation_claim(self):
        with self.assertRaises(PrepareAuditHandoffError):
            self._handoff(_result(github_mutations="performed"))

    def test_accepts_anonymous_fetch_without_reading_a_credential(self):
        prepared = self._handoff(_result(fetch_credential="not-read"))
        self.assertEqual(prepared.head_sha, _HEAD_SHA)

    def test_rejects_credential_not_discarded_after_fetch(self):
        for state in ("discarded", ""):
            with self.subTest(state=state), self.assertRaises(PrepareAuditHandoffError):
                self._handoff(_result(fetch_credential=state))

    def test_rejects_failed_preflight_or_reason(self):
        for changes in (
            {"auditor_preflight": "blocked"},
            {"reason": "unexpected"},
        ):
            with self.subTest(changes=changes), self.assertRaises(PrepareAuditHandoffError):
                self._handoff(_result(**changes))

    def test_rejects_incomplete_or_inconsistent_tree_snapshot(self):
        for changes in (
            {"tree_sha": None},
            {"tree_entry_count": None},
            {"tree_file_count": 4},
            {"tree_total_file_bytes": -1},
            {"tree_max_file_bytes": 6 * 1024 * 1024},
            {"tree_max_path_depth": 33},
        ):
            with self.subTest(changes=changes), self.assertRaises(PrepareAuditHandoffError):
                self._handoff(_result(**changes))


if __name__ == "__main__":
    unittest.main()
