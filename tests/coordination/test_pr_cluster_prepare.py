"""Offline tests for the read-only TAB prepare_audit stage.

Fake-based tests verify orchestration, identity fail-closed behaviour, the
credential boundary and result sanitization. Real-git tests reuse the local
bare-remote pattern from test_pr_worktree to exercise the existing bounded
fetch, detached workspace and reuse/contention controls end to end offline.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from dataclasses import asdict, replace
from types import SimpleNamespace
from unittest.mock import patch

from coordination.worker.pr_audit import AuditorPreflightResult, PrAuditResult
from coordination.worker.pr_cluster_lock import pr_cluster_lock, pr_cluster_session_lock
from coordination.worker.pr_cluster_prepare import (
    OPERATION_ID,
    PREPARE_AUDIT_SCHEMA,
    materialize_prepared_workspace,
    preflight_pinned_request,
    prepare_audit_workspace,
)
from coordination.worker.pr_queue import PrQueueError, PrTreeSnapshot, ReadyPullRequest
from coordination.worker.pr_worktree import (
    PreparedPrWorktree,
    PrWorktreeError,
    PrWorktreeManager,
)
from coordination.worker.trusted_git import TrustedGit, TrustedGitError


_REPOSITORY_ID = 1473002773
_TOKEN = "github_pat_" + "Z" * 40


def _passed_preflight() -> AuditorPreflightResult:
    return AuditorPreflightResult(
        status="passed",
        doctor=PrAuditResult(
            status="completed", exit_code=0, duration_ms=5, output_bytes=80,
            report={"schema": "TAB-auditor-doctor-v1", "profile": "audit-only", "status": "passed"},
        ),
        self_test=PrAuditResult(
            status="completed", exit_code=0, duration_ms=10, output_bytes=90,
            report={"schema": "TAB-auditor-self-test-v1", "profile": "full", "status": "passed"},
        ),
    )


class FakeClient:
    """GET-only fake; any non-read endpoint call fails the test loudly."""

    def __init__(self, *, candidate, tree_snapshot, token=None):
        self.token = token
        self.calls: list[tuple[str, dict]] = []
        self._candidate = candidate
        self._tree_snapshot = tree_snapshot
        self.pinned_error: Exception | None = None
        self.tree_error: Exception | None = None

    def get_pinned_pr(self, **kwargs):
        self.calls.append(("get_pinned_pr", kwargs))
        if self.pinned_error is not None:
            raise self.pinned_error
        return self._candidate

    def get_tree_snapshot(self, **kwargs):
        self.calls.append(("get_tree_snapshot", kwargs))
        if self.tree_error is not None:
            raise self.tree_error
        return self._tree_snapshot

    def list_ready(self, **kwargs):
        self.calls.append(("list_ready", kwargs))
        raise AssertionError("automatic PR selection is forbidden in prepare_audit")


class FakeManager:
    """Duck-typed stand-in mirroring the real manager's credential discard."""

    def __init__(self, *, prepared, prepare_error=None, retain_token=False):
        self._prepared = prepared
        self._prepare_error = prepare_error
        self._retain_token = retain_token
        self.fetch_token: str | None = None
        self.constructor_kwargs: dict | None = None
        self.prepare_calls: list[dict] = []
        self.prepare_saw_credential = False

    def prepare(self, **kwargs):
        self.prepare_calls.append(kwargs)
        self.prepare_saw_credential = self.fetch_token is not None
        if self._prepare_error is not None:
            if not self._retain_token:
                self.fetch_token = None
            raise self._prepare_error
        if not self._retain_token:
            self.fetch_token = None
        return self._prepared


class PrepareAuditStageTests(unittest.TestCase):
    """Fake-based orchestration, identity, credential and sanitization tests."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir()
        self.home.chmod(0o700)
        self.candidate = ReadyPullRequest(
            number=12,
            title="Test feature",
            url="https://github.com/FrancescoCognome/termoose/pull/12",
            head_ref="feat/chatgpt/test-feature",
            head_sha="a" * 40,
            base_ref="main",
            base_sha="b" * 40,
            labels=("tab:ready",),
        )
        self.tree_snapshot = PrTreeSnapshot(
            commit_sha="a" * 40, tree_sha="d" * 40, entry_count=3, file_count=2,
            total_file_bytes=128, max_file_bytes=96, max_path_depth=2,
        )
        worktree_path = self.home / ".local/share/termoose/tab/worktrees/pr-12-aaaaaaaaaaaa"
        self.worktree = PreparedPrWorktree(
            number=12, path=worktree_path, head_sha="a" * 40, base_sha="b" * 40,
            head_ref="feat/chatgpt/test-feature", base_ref="main",
        )
        self.auditor_root = self.home / ".local/opt/termoose-auditor/2026.12.14-r3.5.4"
        self.token_file = self.home / ".config/termoose/github-pr-read.token"

    def tearDown(self):
        self.temp.cleanup()

    def invoke(
        self,
        *,
        candidate=None,
        tree_snapshot=None,
        client_token=None,
        pinned_error=None,
        tree_error=None,
        prepared=None,
        prepare_error=None,
        retain_token=False,
        factory_error=None,
        token_reader=None,
        token_reader_error=None,
        preflight=None,
        trusted_git_error=None,
        invocation_lock_error=None,
    ):
        client = FakeClient(
            candidate=candidate if candidate is not None else self.candidate,
            tree_snapshot=tree_snapshot if tree_snapshot is not None else self.tree_snapshot,
            token=client_token,
        )
        client.pinned_error = pinned_error
        client.tree_error = tree_error

        token_calls: list[object] = []

        def default_token_reader(path):
            token_calls.append(path)
            if token_reader_error is not None:
                raise token_reader_error
            return _TOKEN

        loader_calls: list[object] = []

        def trusted_git_loader(home):
            loader_calls.append(home)
            if trusted_git_error is not None:
                raise trusted_git_error
            return TrustedGit("/trusted/bin/git", "e" * 64, "git version 2.56.1")

        preflight_calls: list[dict] = []

        def preflight_runner(**kwargs):
            preflight_calls.append(kwargs)
            return preflight if preflight is not None else _passed_preflight()

        manager: FakeManager | None = None
        factory_calls: list[dict] = []

        def worktree_manager_factory(**kwargs):
            factory_calls.append(kwargs)
            if factory_error is not None:
                raise factory_error
            nonlocal manager
            manager = FakeManager(
                prepared=prepared if prepared is not None else self.worktree,
                prepare_error=prepare_error,
                retain_token=retain_token,
            )
            manager.constructor_kwargs = kwargs
            manager.fetch_token = kwargs.get("fetch_token")
            return manager

        class FailingInvocationLock:
            def __enter__(self):
                raise invocation_lock_error

            def __exit__(self, exc_type, exc, traceback):
                return False

        def invocation_lock(path):
            if invocation_lock_error is not None:
                return FailingInvocationLock()
            return pr_cluster_session_lock(path)

        result = prepare_audit_workspace(
            client=client,
            home=self.home,
            owner="FrancescoCognome",
            repo="termoose",
            repository_id=_REPOSITORY_ID,
            number=12,
            expected_base_sha="b" * 40,
            expected_head_sha="a" * 40,
            trusted_auditor_root=self.auditor_root,
            token_file=self.token_file,
            token_reader=token_reader if token_reader is not None else default_token_reader,
            trusted_git_loader=trusted_git_loader,
            auditor_preflight_runner=preflight_runner,
            worktree_manager_factory=worktree_manager_factory,
            invocation_lock=invocation_lock,
        )
        return SimpleNamespace(
            result=result, client=client, manager=manager, factory_calls=factory_calls,
            token_calls=token_calls, loader_calls=loader_calls,
            preflight_calls=preflight_calls,
        )

    # --- success and reuse of the existing chain ---

    def _run_preflight(self, *, preflight=None, report_store_required=True):
        client = FakeClient(candidate=self.candidate, tree_snapshot=self.tree_snapshot)
        calls = {"token": 0, "factory": 0}

        def token_reader(path):
            calls["token"] += 1
            return _TOKEN

        def manager_factory(**kwargs):
            calls["factory"] += 1
            return FakeManager(prepared=self.worktree)

        result = preflight_pinned_request(
            client=client,
            home=self.home,
            owner="FrancescoCognome",
            repo="termoose",
            repository_id=_REPOSITORY_ID,
            number=12,
            expected_base_sha="b" * 40,
            expected_head_sha="a" * 40,
            report_store_required=report_store_required,
            trusted_auditor_root=self.auditor_root,
            trusted_git_loader=lambda home: TrustedGit(
                "/trusted/bin/git", "e" * 64, "git version 2.56.1"
            ),
            auditor_preflight_runner=(
                (lambda **kwargs: preflight) if preflight is not None
                else (lambda **kwargs: _passed_preflight())
            ),
        )
        return result, client, calls, token_reader, manager_factory

    def test_preflight_has_no_token_fetch_or_workspace_effects(self):
        result, client, calls, _, _ = self._run_preflight()
        self.assertEqual(result.status, "passed")
        self.assertEqual(result.auditor_preflight, "passed")
        self.assertEqual([name for name, _ in client.calls],
                         ["get_pinned_pr", "get_tree_snapshot"])
        self.assertEqual(calls, {"token": 0, "factory": 0})
        self.assertFalse(self.worktree.path.exists())
        self.assertIsNone(result.reason)

    def test_preflight_accepts_task_pipeline_agent_goose_branch(self):
        self.candidate = replace(
            self.candidate,
            head_ref="agent/goose/TAB-20261229-001",
        )
        result, client, calls, _, _ = self._run_preflight()
        self.assertEqual(result.status, "passed")
        self.assertEqual(result.head_ref, "agent/goose/TAB-20261229-001")
        self.assertEqual([name for name, _ in client.calls],
                         ["get_pinned_pr", "get_tree_snapshot"])
        self.assertEqual(calls, {"token": 0, "factory": 0})

    def test_preflight_rejects_malformed_task_publisher_branch(self):
        self.candidate = replace(self.candidate, head_ref="agent/goose/not-a-task")
        result, client, calls, _, _ = self._run_preflight()
        self.assertEqual(result.status, "blocked")
        self.assertIn("fixed task ID format", result.reason)
        self.assertEqual([name for name, _ in client.calls], ["get_pinned_pr"])
        self.assertEqual(calls, {"token": 0, "factory": 0})

    def test_preflight_accepts_audit_only_self_test_when_report_persistence_is_disabled(self):
        preflight = replace(
            _passed_preflight(),
            self_test=PrAuditResult(
                status="completed", exit_code=0, duration_ms=10, output_bytes=90,
                report={"schema": "TAB-auditor-self-test-v1", "profile": "audit-only", "status": "passed"},
            ),
        )
        result, client, calls, _, _ = self._run_preflight(
            preflight=preflight, report_store_required=False
        )
        self.assertEqual(result.status, "passed")
        self.assertEqual(result.auditor_preflight, "passed")
        self.assertEqual([name for name, _ in client.calls],
                         ["get_pinned_pr", "get_tree_snapshot"])
        self.assertEqual(calls, {"token": 0, "factory": 0})
        self.assertFalse(self.worktree.path.exists())

    def test_materialization_accepts_audit_only_self_test_when_report_persistence_is_disabled(self):
        preflight = replace(
            _passed_preflight(),
            self_test=PrAuditResult(
                status="completed", exit_code=0, duration_ms=10, output_bytes=90,
                report={"schema": "TAB-auditor-self-test-v1", "profile": "audit-only", "status": "passed"},
            ),
        )
        result, _, calls, token_reader, manager_factory = self._run_preflight(
            preflight=preflight, report_store_required=False
        )
        materialized = materialize_prepared_workspace(
            result,
            home=self.home,
            owner="FrancescoCognome",
            repo="termoose",
            repository_id=_REPOSITORY_ID,
            number=12,
            expected_base_sha="b" * 40,
            expected_head_sha="a" * 40,
            token_file=None,
            report_store_required=False,
            token_reader=lambda path: self.fail("anonymous fetch must not read a token"),
            worktree_manager_factory=manager_factory,
        )
        self.assertEqual(materialized.status, "prepared")
        self.assertEqual(materialized.fetch_credential, "not-read")
        self.assertEqual(calls, {"token": 0, "factory": 1})

    def test_materialization_rejects_audit_only_profile_when_report_store_is_required(self):
        preflight = replace(
            _passed_preflight(),
            self_test=PrAuditResult(
                status="completed", exit_code=0, duration_ms=10, output_bytes=90,
                report={"schema": "TAB-auditor-self-test-v1", "profile": "audit-only", "status": "passed"},
            ),
        )
        result, _, calls, token_reader, manager_factory = self._run_preflight(
            preflight=preflight, report_store_required=False
        )
        materialized = materialize_prepared_workspace(
            result,
            home=self.home,
            owner="FrancescoCognome",
            repo="termoose",
            repository_id=_REPOSITORY_ID,
            number=12,
            expected_base_sha="b" * 40,
            expected_head_sha="a" * 40,
            token_file=self.token_file,
            report_store_required=True,
            token_reader=token_reader,
            worktree_manager_factory=manager_factory,
        )
        self.assertEqual(materialized.status, "blocked")
        self.assertIn("invalid or does not match", materialized.reason)
        self.assertEqual(calls, {"token": 0, "factory": 0})

    def test_preflight_rejects_audit_only_self_test_without_report_store_coverage(self):
        preflight = _passed_preflight()
        preflight = replace(
            preflight,
            self_test=PrAuditResult(
                status="completed", exit_code=0, duration_ms=10, output_bytes=90,
                report={"schema": "TAB-auditor-self-test-v1", "profile": "audit-only", "status": "passed"},
            ),
        )
        result, client, calls, _, _ = self._run_preflight(preflight=preflight)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.auditor_preflight, "blocked")
        self.assertEqual(calls, {"token": 0, "factory": 0})
        self.assertFalse(self.worktree.path.exists())

    def test_materialization_requires_matching_passed_preflight(self):
        result, _, calls, token_reader, manager_factory = self._run_preflight()
        altered = replace(result, head_sha="c" * 40)
        materialized = materialize_prepared_workspace(
            altered,
            home=self.home,
            owner="FrancescoCognome",
            repo="termoose",
            repository_id=_REPOSITORY_ID,
            number=12,
            expected_base_sha="b" * 40,
            expected_head_sha="a" * 40,
            token_file=self.token_file,
            token_reader=token_reader,
            worktree_manager_factory=manager_factory,
        )
        self.assertEqual(materialized.status, "blocked")
        self.assertEqual(calls, {"token": 0, "factory": 0})
        self.assertFalse(self.worktree.path.exists())

    def test_preflight_cannot_be_reused_under_another_home(self):
        result, _, calls, token_reader, manager_factory = self._run_preflight()
        other_home = self.home.parent / "other-home"
        other_home.mkdir(mode=0o700)
        materialized = materialize_prepared_workspace(
            result,
            home=other_home,
            owner="FrancescoCognome",
            repo="termoose",
            repository_id=_REPOSITORY_ID,
            number=12,
            expected_base_sha="b" * 40,
            expected_head_sha="a" * 40,
            token_file=self.token_file,
            token_reader=token_reader,
            worktree_manager_factory=manager_factory,
        )
        self.assertEqual(materialized.status, "blocked")
        self.assertEqual(calls, {"token": 0, "factory": 0})

    def test_failed_preflight_cannot_reach_materialization(self):
        blocked = replace(_passed_preflight(), status="blocked")
        result, _, calls, token_reader, manager_factory = self._run_preflight(preflight=blocked)
        self.assertEqual(result.status, "blocked")
        materialized = materialize_prepared_workspace(
            result,
            home=self.home,
            owner="FrancescoCognome",
            repo="termoose",
            repository_id=_REPOSITORY_ID,
            number=12,
            expected_base_sha="b" * 40,
            expected_head_sha="a" * 40,
            token_file=self.token_file,
            token_reader=token_reader,
            worktree_manager_factory=manager_factory,
        )
        self.assertEqual(materialized.status, "blocked")
        self.assertEqual(calls, {"token": 0, "factory": 0})
        self.assertFalse(self.worktree.path.exists())

    def test_materialization_uses_preflight_pin_then_discards_token(self):
        result, _, calls, token_reader, manager_factory = self._run_preflight()
        materialized = materialize_prepared_workspace(
            result,
            home=self.home,
            owner="FrancescoCognome",
            repo="termoose",
            repository_id=_REPOSITORY_ID,
            number=12,
            expected_base_sha="b" * 40,
            expected_head_sha="a" * 40,
            token_file=self.token_file,
            token_reader=token_reader,
            worktree_manager_factory=manager_factory,
        )
        self.assertEqual(materialized.status, "prepared")
        self.assertEqual(materialized.fetch_credential, "discarded-after-fetch")
        self.assertEqual(calls, {"token": 1, "factory": 1})

    def test_success_returns_sanitized_result_tied_to_expected_shas(self):
        run = self.invoke()
        result = run.result
        self.assertEqual(result.status, "prepared")
        self.assertEqual(result.schema, PREPARE_AUDIT_SCHEMA)
        self.assertEqual(result.operation_id, OPERATION_ID)
        self.assertEqual(result.repository, "FrancescoCognome/termoose")
        self.assertEqual(result.repository_id, _REPOSITORY_ID)
        self.assertEqual(result.pull_request_number, 12)
        self.assertEqual(result.base_ref, "main")
        self.assertEqual(result.base_sha, "b" * 40)
        self.assertEqual(result.head_ref, "feat/chatgpt/test-feature")
        self.assertEqual(result.head_sha, "a" * 40)
        self.assertEqual(result.tree_sha, "d" * 40)
        self.assertEqual(result.tree_entry_count, 3)
        self.assertEqual(result.tree_file_count, 2)
        self.assertEqual(result.tree_total_file_bytes, 128)
        self.assertEqual(result.tree_max_file_bytes, 96)
        self.assertEqual(result.tree_max_path_depth, 2)
        self.assertEqual(result.auditor_preflight, "passed")
        self.assertTrue(run.preflight_calls[0]["report_store_required"])
        self.assertEqual(result.workspace_name, "pr-12-aaaaaaaaaaaa")
        self.assertEqual(result.workspace_head_sha, "a" * 40)
        self.assertTrue(result.workspace_detached)
        self.assertTrue(result.workspace_private)
        self.assertEqual(result.github_mutations, "none")
        self.assertEqual(result.fetch_credential, "discarded-after-fetch")
        self.assertIsNone(result.reason)
        payload = json.dumps(asdict(result))
        self.assertNotIn(_TOKEN, payload)
        self.assertNotIn(str(self.home), payload)
        self.assertNotIn("/trusted/bin/git", payload)

    def test_reuses_existing_identity_chain_and_only_read_endpoints(self):
        run = self.invoke()
        self.assertEqual(
            run.client.calls,
            [
                ("get_pinned_pr", {
                    "number": 12,
                    "repository_id": _REPOSITORY_ID,
                    "expected_base_sha": "b" * 40,
                    "expected_head_sha": "a" * 40,
                    "allowed_base_refs": ("main",),
                }),
                ("get_tree_snapshot", {"commit_sha": "a" * 40}),
            ],
        )

    def test_token_flows_only_to_the_worktree_manager(self):
        run = self.invoke()
        self.assertEqual(run.token_calls, [self.token_file])
        self.assertEqual(len(run.factory_calls), 1)
        kwargs = run.factory_calls[0]
        self.assertEqual(kwargs["home"], self.home)
        self.assertEqual(kwargs["owner"], "FrancescoCognome")
        self.assertEqual(kwargs["repo"], "termoose")
        self.assertEqual(kwargs["git_executable"], "/trusted/bin/git")
        self.assertEqual(kwargs["timeout_seconds"], 30)
        self.assertEqual(kwargs["allowed_base_refs"], ("main",))
        self.assertEqual(kwargs["fetch_token"], _TOKEN)
        self.assertTrue(run.manager.prepare_saw_credential)
        self.assertIsNone(run.manager.fetch_token)
        for recorded in (run.client.calls, run.preflight_calls, run.loader_calls):
            self.assertNotIn(_TOKEN, json.dumps(recorded, default=str))

    # --- fail-closed before the fetch ---

    def test_client_with_credentials_is_rejected_before_any_github_call(self):
        run = self.invoke(client_token="github_pat_" + "Q" * 40)
        self.assertEqual(run.result.status, "blocked")
        self.assertIn("anonymous read-only GitHub client", run.result.reason)
        self.assertEqual(run.client.calls, [])
        self.assertEqual(run.token_calls, [])
        self.assertEqual(run.factory_calls, [])

    def test_snapshot_identity_mismatch_blocks_before_tree_or_token(self):
        run = self.invoke(pinned_error=PrQueueError(
            "live PR base/head SHA does not match the explicit pinned identity"
        ))
        self.assertEqual(run.result.status, "blocked")
        self.assertIn("does not match the explicit pinned identity", run.result.reason)
        self.assertEqual(len(run.client.calls), 1)
        self.assertEqual(run.token_calls, [])
        self.assertEqual(run.factory_calls, [])
        self.assertEqual(run.result.fetch_credential, "not-read")

    def test_snapshot_returning_foreign_identity_blocks_fail_closed(self):
        variants = {
            "number": {"number": 13},
            "head_sha": {"head_sha": "c" * 40},
            "base_sha": {"base_sha": "c" * 40},
            "base_ref": {"base_ref": "develop"},
            "hardening_head_ref": {"head_ref": "hardening/verifier-pinned-guard-20261224"},
            "protected_head_ref": {"head_ref": "main"},
        }
        for label, overrides in variants.items():
            with self.subTest(variant=label):
                candidate = ReadyPullRequest(
                    number=overrides.get("number", 12),
                    title=self.candidate.title,
                    url=self.candidate.url,
                    head_ref=overrides.get("head_ref", self.candidate.head_ref),
                    head_sha=overrides.get("head_sha", self.candidate.head_sha),
                    base_ref=overrides.get("base_ref", self.candidate.base_ref),
                    base_sha=overrides.get("base_sha", self.candidate.base_sha),
                    labels=(),
                )
                run = self.invoke(candidate=candidate)
                self.assertEqual(run.result.status, "blocked")
                self.assertIsNotNone(run.result.reason)
                self.assertEqual(len(run.client.calls), 1)
                self.assertEqual(run.token_calls, [])
                self.assertEqual(run.factory_calls, [])
                self.assertEqual(run.result.fetch_credential, "not-read")

    def test_malformed_or_out_of_budget_tree_blocks_before_token(self):
        cases = {
            "parser-rejects-aggregate-budget": dict(
                tree_error=PrQueueError(
                    "Git tree exceeds the aggregate file-count or byte limit"
                )),
            "tree-for-foreign-commit": dict(
                tree_snapshot=PrTreeSnapshot(
                    commit_sha="c" * 40, tree_sha="d" * 40, entry_count=3, file_count=2,
                    total_file_bytes=128, max_file_bytes=96, max_path_depth=2,
                )),
            "tree-metrics-out-of-budget": dict(
                tree_snapshot=PrTreeSnapshot(
                    commit_sha="a" * 40, tree_sha="d" * 40, entry_count=3, file_count=5001,
                    total_file_bytes=128, max_file_bytes=96, max_path_depth=2,
                )),
            "tree-metrics-inconsistent": dict(
                tree_snapshot=PrTreeSnapshot(
                    commit_sha="a" * 40, tree_sha="d" * 40, entry_count=1, file_count=2,
                    total_file_bytes=128, max_file_bytes=96, max_path_depth=2,
                )),
        }
        for label, kwargs in cases.items():
            with self.subTest(case=label):
                run = self.invoke(**kwargs)
                self.assertEqual(run.result.status, "blocked")
                self.assertIsNotNone(run.result.reason)
                self.assertEqual(run.token_calls, [])
                self.assertEqual(run.factory_calls, [])
                self.assertEqual(run.result.fetch_credential, "not-read")
                self.assertIsNone(run.result.tree_sha)

    def test_tree_with_symlink_or_submodule_entries_is_rejected_fail_closed(self):
        run = self.invoke(tree_error=PrQueueError(
            "Git tree contains a symlink, submodule or unsupported file mode"
        ))
        self.assertEqual(run.result.status, "blocked")
        self.assertIn("symlink, submodule or unsupported file mode", run.result.reason)
        self.assertEqual(run.token_calls, [])
        self.assertEqual(run.factory_calls, [])

    def test_missing_trusted_git_pin_blocks_before_preflight_and_token(self):
        run = self.invoke(trusted_git_error=TrustedGitError(
            "trusted Git SHA-256 does not match local configuration"
        ))
        self.assertEqual(run.result.status, "blocked")
        self.assertIn("trusted Git SHA-256", run.result.reason)
        self.assertEqual(run.preflight_calls, [])
        self.assertEqual(run.token_calls, [])
        self.assertEqual(run.factory_calls, [])

    def test_failed_auditor_preflight_blocks_before_token_read(self):
        run = self.invoke(preflight=AuditorPreflightResult(
            status="blocked",
            doctor=PrAuditResult(
                status="completed", exit_code=2, duration_ms=5, output_bytes=80,
                report={"schema": "TAB-auditor-doctor-v1", "profile": "audit-only", "status": "blocked"},
            ),
            self_test=PrAuditResult(
                status="not-run", exit_code=2, duration_ms=0, output_bytes=0,
                report=None, error="doctor did not pass",
            ),
        ))
        self.assertEqual(run.result.status, "blocked")
        self.assertEqual(run.result.auditor_preflight, "blocked")
        self.assertIn("preflight did not pass", run.result.reason)
        self.assertEqual(len(run.loader_calls), 1)
        self.assertEqual(run.token_calls, [])
        self.assertEqual(run.factory_calls, [])

    # --- fail-closed after the token read ---

    def test_manager_factory_failure_discards_token_without_claiming_a_fetch(self):
        run = self.invoke(factory_error=PrWorktreeError(
            "worktree manager construction failed locally"
        ))
        self.assertEqual(run.result.status, "blocked")
        self.assertIn("construction failed locally", run.result.reason)
        self.assertEqual(run.result.fetch_credential, "discarded")
        self.assertEqual(run.token_calls, [self.token_file])
        self.assertIsNone(run.manager)
        self.assertEqual(len(run.factory_calls), 1)
        payload = json.dumps(asdict(run.result))
        self.assertNotIn(_TOKEN, payload)

    def test_prefetch_layout_failure_discards_token_without_claiming_a_fetch(self):
        run = self.invoke(prepare_error=PrWorktreeError(
            "workspace layout or disk reserve preflight failed before the fetch"
        ))
        self.assertEqual(run.result.status, "blocked")
        self.assertIn("disk reserve preflight failed", run.result.reason)
        self.assertEqual(run.result.fetch_credential, "discarded")
        self.assertEqual(run.token_calls, [self.token_file])
        self.assertTrue(run.manager.prepare_saw_credential)
        self.assertIsNone(run.manager.fetch_token)
        payload = json.dumps(asdict(run.result))
        self.assertNotIn(_TOKEN, payload)

    def test_fetch_failure_or_timeout_blocks_with_credential_discarded(self):
        run = self.invoke(prepare_error=PrWorktreeError(
            "bounded Git operation failed or timed out"
        ))
        self.assertEqual(run.result.status, "blocked")
        self.assertIn("bounded Git operation failed or timed out", run.result.reason)
        self.assertEqual(run.result.fetch_credential, "discarded")
        self.assertEqual(run.token_calls, [self.token_file])
        self.assertIsNone(run.result.workspace_name)
        self.assertFalse(run.result.workspace_detached)
        payload = json.dumps(asdict(run.result))
        self.assertNotIn(_TOKEN, payload)
        self.assertIsNone(run.manager.fetch_token)

    def test_unexpected_manager_error_returns_sanitized_blocked_result_and_cleans_token(self):
        run = self.invoke(
            prepare_error=RuntimeError(
                f"unexpected local failure containing {_TOKEN} and {self.home}"
            ),
            retain_token=True,
        )
        self.assertEqual(run.result.status, "blocked")
        self.assertEqual(run.result.reason, "prepare_audit blocked on an unexpected local error")
        self.assertEqual(run.result.fetch_credential, "discarded")
        self.assertEqual(run.token_calls, [self.token_file])
        self.assertTrue(run.manager.prepare_saw_credential)
        self.assertIsNone(run.manager.fetch_token)
        payload = json.dumps(asdict(run.result))
        self.assertNotIn(_TOKEN, payload)
        self.assertNotIn(str(self.home), payload)

    def test_manager_retaining_credential_is_rejected_fail_closed(self):
        run = self.invoke(retain_token=True)
        self.assertEqual(run.result.status, "blocked")
        self.assertIn("fetch credential was not discarded", run.result.reason)
        self.assertTrue(run.manager.prepare_saw_credential)
        self.assertEqual(run.result.fetch_credential, "discarded-after-fetch")
        payload = json.dumps(asdict(run.result))
        self.assertNotIn(_TOKEN, payload)

    def test_prepared_workspace_identity_mismatch_blocks(self):
        variants = {
            "head": PreparedPrWorktree(
                number=12, path=self.worktree.path, head_sha="c" * 40,
                base_sha="b" * 40, head_ref="feat/chatgpt/test-feature", base_ref="main",
            ),
            "number": PreparedPrWorktree(
                number=13, path=self.worktree.path, head_sha="a" * 40,
                base_sha="b" * 40, head_ref="feat/chatgpt/test-feature", base_ref="main",
            ),
            "workspace-name": PreparedPrWorktree(
                number=12,
                path=self.home / ".local/share/termoose/tab/worktrees/pr-12-cccccccccccc",
                head_sha="a" * 40, base_sha="b" * 40,
                head_ref="feat/chatgpt/test-feature", base_ref="main",
            ),
        }
        for label, prepared in variants.items():
            with self.subTest(variant=label):
                run = self.invoke(prepared=prepared)
                self.assertEqual(run.result.status, "blocked")
                self.assertIsNotNone(run.result.reason)
                self.assertIsNone(run.result.workspace_name)

    # --- contention, unexpected errors and input validation ---

    def test_second_concurrent_invocation_is_blocked_by_the_home_lock(self):
        with pr_cluster_lock(self.home):
            run = self.invoke()
        self.assertEqual(run.result.status, "blocked")
        self.assertIn("already active", run.result.reason)
        self.assertEqual(run.client.calls, [])
        self.assertEqual(run.token_calls, [])
        self.assertEqual(run.factory_calls, [])
        self.assertEqual(run.result.fetch_credential, "not-read")

    def test_oserror_is_reported_with_generic_reason_without_local_paths(self):
        run = self.invoke(token_reader_error=OSError(
            f"[Errno 13] Permission denied: '{self.home}/.config/token'"
        ))
        self.assertEqual(run.result.status, "blocked")
        self.assertEqual(run.result.reason, "prepare_audit blocked on an unexpected local error")
        payload = json.dumps(asdict(run.result))
        self.assertNotIn(str(self.home), payload)
        self.assertNotIn(_TOKEN, payload)
        self.assertEqual(run.factory_calls, [])

    def test_unexpected_invocation_lock_error_returns_sanitized_blocked_result(self):
        run = self.invoke(invocation_lock_error=RuntimeError(
            f"unexpected lock failure containing {_TOKEN} and {self.home}"
        ))
        self.assertEqual(run.result.status, "blocked")
        self.assertEqual(run.result.reason, "prepare_audit blocked on an unexpected local error")
        self.assertEqual(run.result.fetch_credential, "not-read")
        payload = json.dumps(asdict(run.result))
        self.assertNotIn(_TOKEN, payload)
        self.assertNotIn(str(self.home), payload)
        self.assertEqual(run.token_calls, [])

    def test_invalid_explicit_selection_blocks_with_structured_result(self):
        base = dict(
            client=FakeClient(candidate=self.candidate, tree_snapshot=self.tree_snapshot),
            home=self.home, owner="FrancescoCognome", repo="termoose",
            repository_id=_REPOSITORY_ID, number=12,
            expected_base_sha="b" * 40, expected_head_sha="a" * 40,
            trusted_auditor_root=self.auditor_root, token_file=self.token_file,
        )
        invalid = {
            "short-sha": dict(expected_head_sha="abc"),
            "upper-sha": dict(expected_base_sha="B" * 40),
            "zero-number": dict(number=0),
            "non-int-number": dict(number="12"),
            "invalid-repository-id": dict(repository_id=0),
            "empty-base-refs": dict(allowed_base_refs=()),
            "relative-home": dict(home=Path("relative/home")),
            "relative-token-file": dict(token_file=Path("token.txt")),
            "relative-auditor-root": dict(trusted_auditor_root=Path("opt/auditor")),
            "git-timeout-out-of-range": dict(git_timeout_seconds=61),
            "audit-timeout-out-of-range": dict(audit_timeout_seconds=601),
        }
        for label, overrides in invalid.items():
            with self.subTest(case=label):
                kwargs = {**base, **overrides}
                client = kwargs.pop("client")
                result = prepare_audit_workspace(client=client, **kwargs)
                self.assertEqual(result.status, "blocked")
                self.assertIsNotNone(result.reason)
                self.assertEqual(result.github_mutations, "none")
                self.assertEqual(result.fetch_credential, "not-read")
                self.assertEqual(client.calls, [])

    def test_reason_is_bounded_even_for_large_messages(self):
        run = self.invoke(pinned_error=PrQueueError("x" * 5000))
        self.assertEqual(run.result.status, "blocked")
        self.assertLessEqual(len(run.result.reason), 300)


class PrepareStageRealGitTests(unittest.TestCase):
    """Offline end-to-end tests with a real local Git remote and manager."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.home.chmod(0o700)
        self.seed = self.root / "seed"
        self.seed.mkdir()
        self.remote = self.root / "remote.git"
        self.git(self.seed, "init", "-q", "-b", "main")
        self.git(self.seed, "config", "user.name", "TAB test")
        self.git(self.seed, "config", "user.email", "tab-test@example.invalid")
        (self.seed / "sample.txt").write_text("base\n", encoding="utf-8")
        self.git(self.seed, "add", "sample.txt")
        self.git(self.seed, "commit", "-qm", "base")
        self.base_sha = self.git(self.seed, "rev-parse", "HEAD").stdout.decode().strip()
        self.git(self.seed, "switch", "-qc", "feat/chatgpt/sample")
        (self.seed / "sample.txt").write_text("head\n", encoding="utf-8")
        self.git(self.seed, "commit", "-qam", "head")
        self.head_sha = self.git(self.seed, "rev-parse", "HEAD").stdout.decode().strip()
        self.head_tree_sha = self.git(self.seed, "rev-parse", "HEAD^{tree}").stdout.decode().strip()
        self.git(self.root, "init", "--bare", "-q", str(self.remote))
        self.git(self.seed, "remote", "add", "origin", str(self.remote))
        self.git(self.seed, "push", "-q", "origin", "main")
        self.git(self.seed, "push", "-q", "origin", "feat/chatgpt/sample")
        self.git(self.seed, "push", "-q", "origin", "HEAD:refs/pull/12/head")

        self.candidate = ReadyPullRequest(
            number=12,
            title="Sample feature",
            url="https://github.com/FrancescoCognome/termoose/pull/12",
            head_ref="feat/chatgpt/sample",
            head_sha=self.head_sha,
            base_ref="main",
            base_sha=self.base_sha,
            labels=("tab:ready",),
        )
        self.tree_snapshot = PrTreeSnapshot(
            commit_sha=self.head_sha, tree_sha=self.head_tree_sha,
            entry_count=1, file_count=1, total_file_bytes=5,
            max_file_bytes=5, max_path_depth=1,
        )
        self.tab_root = self.home / ".local" / "share" / "termoose" / "tab"
        self.worktrees = self.tab_root / "worktrees"
        current = self.home
        for part in (".local", "share", "termoose", "tab", "worktrees"):
            current = current / part
            current.mkdir(mode=0o700)
        self.mirror = self.tab_root / "mirror.git"
        self.mirror.mkdir(mode=0o700)
        self.git(self.mirror, "init", "--bare", "-q")
        self.git(self.mirror, "remote", "add", "origin", str(self.remote))

        git_path = Path(shutil.which("git")).resolve(strict=True)
        self.trusted_git = TrustedGit(
            executable=str(git_path), sha256="f" * 64, version="git version test",
        )
        self.fail_next_fetch = False

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def git(cwd: Path, *args: str):
        return subprocess.run(
            ["git", "-C", str(cwd), *args],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, check=True,
        )

    def worktree_manager_factory(self, **kwargs):
        manager = PrWorktreeManager(**kwargs)
        manager._ensure_layout = lambda: None
        manager._ensure_mirror = lambda: None
        manager._env = lambda: {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.home),
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_ALLOW_PROTOCOL": "file",
        }
        if self.fail_next_fetch:
            self.fail_next_fetch = False
            original = manager._run_monitored_git

            def fail_first_fetch(command, **run_kwargs):
                if isinstance(command, (list, tuple)) and "fetch" in command:
                    raise PrWorktreeError("synthetic bounded fetch failure")
                return original(command, **run_kwargs)

            manager._run_monitored_git = fail_first_fetch
        return manager

    def invoke_stage(self, **overrides):
        client = FakeClient(candidate=self.candidate, tree_snapshot=self.tree_snapshot)
        args = {
            "client": client,
            "home": self.home,
            "owner": "FrancescoCognome",
            "repo": "termoose",
            "repository_id": _REPOSITORY_ID,
            "number": 12,
            "expected_base_sha": self.base_sha,
            "expected_head_sha": self.head_sha,
            "trusted_auditor_root": self.home / ".local/opt/termoose-auditor/2026.12.14-r3.5.4",
            "token_file": self.home / ".config/termoose/github-pr-read.token",
            "token_reader": lambda path: _TOKEN,
            "trusted_git_loader": lambda home: self.trusted_git,
            "auditor_preflight_runner": lambda **kwargs: _passed_preflight(),
            "worktree_manager_factory": self.worktree_manager_factory,
        }
        args.update(overrides)
        return client, prepare_audit_workspace(**args)

    def destination(self) -> Path:
        return self.worktrees / f"pr-12-{self.head_sha[:12]}"

    def assert_no_credential_materialized(self, result):
        payload = json.dumps(asdict(result))
        self.assertNotIn(_TOKEN, payload)
        for path in self.home.rglob("*"):
            if path.is_file():
                self.assertNotIn(_TOKEN, path.read_text(encoding="utf-8", errors="ignore"),
                                 f"credential materialized in {path}")

    def test_anonymous_fetch_prepares_without_calling_token_reader(self):
        client, result = self.invoke_stage(
            token_file=None,
            token_reader=lambda _path: self.fail("anonymous fetch must not read a token"),
        )
        self.assertIsNone(client.token)
        self.assertEqual(result.status, "prepared")
        self.assertEqual(result.fetch_credential, "not-read")
        self.assertEqual(result.github_mutations, "none")
        self.assert_no_credential_materialized(result)

    def test_prepare_can_borrow_active_session_lock_without_nested_flock(self):
        with pr_cluster_session_lock(self.home) as lease:
            client, result = self.invoke_stage(
                lock_lease=lease,
                invocation_lock=lambda home: (_ for _ in ()).throw(
                    AssertionError("borrowed lease must not acquire a second lock")
                ),
            )
            lease.assert_active(self.home)
        self.assertEqual(result.status, "prepared")
        self.assertEqual(
            [name for name, _ in client.calls],
            ["get_pinned_pr", "get_tree_snapshot"],
        )

    def test_end_to_end_prepare_creates_private_detached_workspace_offline(self):
        client, result = self.invoke_stage()
        self.assertEqual(result.status, "prepared")
        self.assertEqual(result.workspace_name, f"pr-12-{self.head_sha[:12]}")
        self.assertEqual(result.workspace_head_sha, self.head_sha)
        self.assertEqual(result.base_sha, self.base_sha)
        self.assertEqual(result.tree_sha, self.head_tree_sha)
        destination = self.destination()
        self.assertTrue(destination.is_dir())
        self.assertEqual(
            self.git(destination, "rev-parse", "HEAD").stdout.decode().strip(),
            self.head_sha,
        )
        self.assertEqual(
            subprocess.run(
                ["git", "-C", str(destination), "symbolic-ref", "-q", "HEAD"],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, check=False,
            ).returncode, 1,
        )
        self.assertEqual(
            self.git(destination, "status", "--porcelain").stdout, b"",
        )
        self.assertEqual(destination.stat().st_mode & 0o777, 0o700)
        self.assertEqual(
            (destination / "sample.txt").read_text(encoding="utf-8"), "head\n",
        )
        self.assertEqual(
            [name for name, _ in client.calls],
            ["get_pinned_pr", "get_tree_snapshot"],
        )
        self.assert_no_credential_materialized(result)

    def test_second_invocation_reuses_the_verified_workspace(self):
        _, first = self.invoke_stage()
        _, second = self.invoke_stage()
        self.assertEqual(first.status, "prepared")
        self.assertEqual(second.status, "prepared")
        self.assertEqual(first.workspace_name, second.workspace_name)

    def test_pre_existing_foreign_workspace_is_left_untouched_and_blocks(self):
        destination = self.destination()
        destination.mkdir(mode=0o700)
        _, result = self.invoke_stage()
        self.assertEqual(result.status, "blocked")
        self.assertIsNotNone(result.reason)
        self.assertEqual(sorted(item.name for item in destination.iterdir()), [])
        self.assertTrue(destination.is_dir())

    def test_recovery_after_failed_fetch_leaves_no_workspace_and_retry_prepares(self):
        self.fail_next_fetch = True
        _, blocked = self.invoke_stage()
        self.assertEqual(blocked.status, "blocked")
        self.assertFalse(self.destination().exists())
        self.assertEqual(blocked.fetch_credential, "discarded")
        _, retried = self.invoke_stage()
        self.assertEqual(retried.status, "prepared")
        self.assertEqual(retried.fetch_credential, "discarded-after-fetch")
        self.assertTrue(self.destination().is_dir())
        self.assert_no_credential_materialized(retried)

    def test_attached_head_on_reuse_is_rejected_as_movable_branch(self):
        _, prepared = self.invoke_stage()
        self.assertEqual(prepared.status, "prepared")
        self.git(self.mirror, "branch", "feat/chatgpt/sample-copy", self.head_sha)
        self.git(self.destination(), "checkout", "-q", "feat/chatgpt/sample-copy")
        _, blocked = self.invoke_stage()
        self.assertEqual(blocked.status, "blocked")
        self.assertIn("movable branch", blocked.reason)
        self.assertFalse(blocked.workspace_detached)


if __name__ == "__main__":
    unittest.main()
