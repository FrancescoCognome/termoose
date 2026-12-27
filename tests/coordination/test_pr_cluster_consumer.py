from __future__ import annotations

import hashlib
import json
import sqlite3
import os
import tempfile
import unittest
from unittest.mock import patch
from dataclasses import asdict, replace
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from coordination.worker.pr_cluster_audit_stage import (
    AUDIT_TRUSTED_SCHEMA,
    OPERATION_ID as AUDIT_OPERATION_ID,
    AuditTrustedResult,
)
from coordination.worker.pr_cluster_confirmation import (
    GrantConfirmationError,
    render_grant_preview,
)
from coordination.worker.pr_cluster_consumer import (
    PrClusterConsumerResult,
    run_audit_only_cluster,
)
from coordination.worker.pr_audit import AuditorPreflightResult, PrAuditResult
from coordination.worker.pr_cluster_handoff import PrepareAuditHandoffError
from coordination.worker.pr_cluster_lock import pr_cluster_session_lock
from coordination.worker.pr_queue import PrQueueError, PrTreeSnapshot, ReadyPullRequest
from coordination.worker.pr_worktree import PreparedPrWorktree
from coordination.worker.trusted_git import TrustedGit
from coordination.worker.pr_cluster_prepare import (
    OPERATION_ID as PREPARE_OPERATION_ID,
    PREPARE_AUDIT_SCHEMA,
    PinnedPrPreflightResult,
    PrepareAuditResult,
)
from coordination.worker.pr_cluster_receipt_transport import (
    parse_receipt_comment,
    serialize_receipt_comment,
)
from coordination.worker.pr_cluster_grant import GrantPolicy, RunGrantLedger, preview_grant

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "packages" / "contracts" / "v1"

_OWNER = "FrancescoCognome"
_REPO = "termoose"
_REPOSITORY = f"{_OWNER}/{_REPO}"
_REPOSITORY_ID = 1473002773
_NUMBER = 216
_BASE_REF = "main"
_BASE_SHA = "a" * 40
_HEAD_REF = "feat/tab-local-receipt-builder"
_HEAD_SHA = "b" * 40
_REQUEST_ID = "11111111-1111-4111-8111-111111111111"
_RECEIPT_ID = "22222222-2222-4222-8222-222222222222"
_REPORTED_AT = "2026-12-25T19:30:00+01:00"


def _validator(stem: str):
    schema = json.loads(
        (CONTRACTS / f"{stem}-v1.schema.json").read_text(encoding="utf-8")
    )
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _request(operation_ids=None):
    return {
        "contract": "tab.pr-cluster-request",
        "contract_version": "1.0",
        "request_id": _REQUEST_ID,
        "requested_at": "2026-12-25T19:25:00+01:00",
        "repository": _REPOSITORY,
        "repository_id": _REPOSITORY_ID,
        "pull_request": {
            "number": _NUMBER,
            "base": {"ref": _BASE_REF, "sha": _BASE_SHA},
            "head": {"ref": _HEAD_REF, "sha": _HEAD_SHA},
        },
        "operation_ids": (
            [PREPARE_OPERATION_ID, AUDIT_OPERATION_ID]
            if operation_ids is None else operation_ids
        ),
    }


def _prepare_result(status="prepared", **changes):
    result = PrepareAuditResult(
        schema=PREPARE_AUDIT_SCHEMA,
        operation_id=PREPARE_OPERATION_ID,
        status=status,
        repository=_REPOSITORY,
        repository_id=_REPOSITORY_ID,
        pull_request_number=_NUMBER,
        base_ref=_BASE_REF,
        base_sha=_BASE_SHA,
        head_ref=_HEAD_REF,
        head_sha=_HEAD_SHA,
        tree_sha="c" * 40,
        tree_entry_count=3,
        tree_file_count=2,
        tree_total_file_bytes=128,
        tree_max_file_bytes=96,
        tree_max_path_depth=2,
        auditor_preflight="passed" if status == "prepared" else "blocked",
        workspace_name=f"pr-{_NUMBER}-{_HEAD_SHA[:12]}" if status == "prepared" else None,
        workspace_head_sha=_HEAD_SHA if status == "prepared" else None,
        workspace_detached=status == "prepared",
        workspace_private=status == "prepared",
        github_mutations="none",
        fetch_credential="discarded-after-fetch" if status == "prepared" else "not-read",
        reason=None if status == "prepared" else "trusted preflight blocked",
    )
    return replace(result, **changes)


def _audit_result(status="passed", **changes):
    result = AuditTrustedResult(
        schema=AUDIT_TRUSTED_SCHEMA,
        operation_id=AUDIT_OPERATION_ID,
        status=status,
        repository=_REPOSITORY,
        pull_request_number=_NUMBER,
        base_sha=_BASE_SHA,
        head_sha=_HEAD_SHA,
        workspace_name=f"pr-{_NUMBER}-{_HEAD_SHA[:12]}",
        auditor_preflight="passed" if status != "blocked" else "not-run",
        audit_status=status,
        exit_code=0 if status == "passed" else 1,
        duration_ms=25,
        output_bytes=128,
        identity_matches=status != "blocked",
        findings_count=0 if status == "passed" else 1,
        checks_count=4,
        github_access="none",
        workspace_mutations="none",
        reason=None if status != "blocked" else "audit blocked",
    )
    return replace(result, **changes)


class AnonymousClient:
    token = None


class ConsumerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.home.chmod(0o700)
        self.home_patch = patch(
            "coordination.worker.audit_report_store.Path.home", return_value=self.home
        )
        self.home_patch.start()
        self.addCleanup(self.home_patch.stop)
        self.request_validator = _validator("tab-pr-cluster-request")
        self.receipt_validator = _validator("tab-pr-cluster-receipt")
        self.client = AnonymousClient()
        self.calls = []

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, *, request=None, prepare=None, audit=None, handoff=None, **overrides):
        def preflight_runner(**kwargs):
            return PinnedPrPreflightResult(
                schema="TAB-pr-pinned-preflight-v1",
                operation_id=PREPARE_OPERATION_ID,
                status="passed",
                repository=_REPOSITORY,
                repository_id=_REPOSITORY_ID,
                pull_request_number=_NUMBER,
                base_ref=_BASE_REF,
                base_sha=_BASE_SHA,
                head_ref=_HEAD_REF,
                head_sha=_HEAD_SHA,
                auditor_preflight="passed",
                reason=None,
            )

        def materialize_runner(preflight, **kwargs):
            lease = kwargs["lock_lease"]
            lease.assert_active(self.home)
            self.calls.append("prepare")
            return prepare or _prepare_result()

        def handoff_builder(result, **kwargs):
            self.calls.append("handoff")
            if handoff == "raise":
                raise PrepareAuditHandoffError("synthetic handoff mismatch")
            return object()

        def audit_runner(**kwargs):
            kwargs["lock_lease"].assert_active(self.home)
            self.calls.append("audit")
            return audit or _audit_result()

        selected_request = request or _request()
        component_digest = hashlib.sha256(b"test-trusted-components").hexdigest()
        policy = GrantPolicy(
            "test-policy-v1",
            hashlib.sha256(b"test-policy").hexdigest(),
            1200,
            7200,
        )
        ledger = RunGrantLedger(self.home)
        confirmations = []

        def confirm(preview):
            confirmations.append(preview)
            return True
        args = {
            "request": selected_request,
            "home": self.home,
            "owner": _OWNER,
            "repo": _REPO,
            "repository_id": _REPOSITORY_ID,
            "client": self.client,
            "trusted_auditor_root": self.home / ".local/opt/auditor",
            "token_file": self.home / ".config/termoose/read.token",
            "receipt_id": _RECEIPT_ID,
            "reported_at": _REPORTED_AT,
            "request_validator": self.request_validator,
            "receipt_validator": self.receipt_validator,
            "grant_ledger": ledger,
            "grant_policy": policy,
            "component_digest": component_digest,
            "confirm_grant": confirm,
            "preflight_runner": preflight_runner,
            "materialize_runner": materialize_runner,
            "handoff_builder": handoff_builder,
            "audit_runner": audit_runner,
        }
        args.update(overrides)
        return run_audit_only_cluster(**args)

    def test_prepare_handoff_audit_share_one_live_lease_and_receipt_roundtrips(self):
        result = self.invoke()
        self.assertIsInstance(result, PrClusterConsumerResult)
        self.assertEqual(result.status, "completed")
        self.assertEqual(self.calls, ["prepare", "handoff", "audit"])
        self.assertEqual(
            list(result.receipt["outcomes"]),
            [PREPARE_OPERATION_ID, AUDIT_OPERATION_ID],
        )
        comment = serialize_receipt_comment(
            _request(),
            result.receipt,
            request_validator=self.request_validator,
            receipt_validator=self.receipt_validator,
        )
        parsed = parse_receipt_comment(
            comment,
            _request(),
            request_validator=self.request_validator,
            receipt_validator=self.receipt_validator,
        )
        self.assertEqual(parsed, result.receipt)

    def test_blocked_preflight_never_enters_materialization_or_reads_token(self):
        calls = []

        def preflight_runner(**kwargs):
            kwargs["lock_lease"].assert_active(self.home)
            calls.append("preflight")
            return PinnedPrPreflightResult(
                schema="TAB-pr-pinned-preflight-v1",
                operation_id="tab.pr.prepare_audit.v1",
                status="blocked",
                repository=_REPOSITORY,
                repository_id=_REPOSITORY_ID,
                pull_request_number=_NUMBER,
                base_ref=_BASE_REF,
                base_sha=_BASE_SHA,
                head_ref=_HEAD_REF,
                head_sha=_HEAD_SHA,
                auditor_preflight="blocked",
                reason="trusted auditor preflight blocked",
            )

        def materialize_runner(*args, **kwargs):
            calls.append("materialize")
            raise AssertionError("blocked preflight must not enter materialization")

        def token_reader(path):
            calls.append("token")
            return "must-not-be-read"

        result = self.invoke(
            preflight_runner=preflight_runner,
            materialize_runner=materialize_runner,
            token_reader=token_reader,
        )

        self.assertEqual(result.status, "blocked")
        self.assertEqual(calls, ["preflight"])
        self.assertEqual(
            result.receipt["outcomes"],
            {PREPARE_OPERATION_ID: {"status": "blocked"}},
        )

    def test_real_prepare_and_audit_stages_compose_offline_under_one_lease(self):
        candidate = ReadyPullRequest(
            number=_NUMBER,
            title="Offline integration",
            url=f"https://github.com/{_REPOSITORY}/pull/{_NUMBER}",
            head_ref=_HEAD_REF,
            head_sha=_HEAD_SHA,
            base_ref=_BASE_REF,
            base_sha=_BASE_SHA,
            labels=(),
        )
        tree = PrTreeSnapshot(
            commit_sha=_HEAD_SHA,
            tree_sha="c" * 40,
            entry_count=3,
            file_count=2,
            total_file_bytes=128,
            max_file_bytes=96,
            max_path_depth=2,
        )

        class Client:
            token = None

            def __init__(self):
                self.calls = []

            def get_pinned_pr(self, **kwargs):
                self.calls.append(("get_pinned_pr", kwargs))
                return candidate

            def get_tree_snapshot(self, **kwargs):
                self.calls.append(("get_tree_snapshot", kwargs))
                return tree

        class Manager:
            def __init__(self, **kwargs):
                self.home = Path(kwargs["home"])
                self.owner = kwargs["owner"]
                self.repo = kwargs["repo"]
                self.repository = f"{self.owner}/{self.repo}"
                self.git_executable = kwargs["git_executable"]
                self.fetch_token = kwargs["fetch_token"]
                self.uid = os.getuid()
                self.root = self.home / ".local/share/termoose/tab"
                self.mirror = self.root / "mirror.git"
                self.worktrees = self.root / "worktrees"
                self.path = self.worktrees / f"pr-{_NUMBER}-{_HEAD_SHA[:12]}"
                self.factory_token_state.append(self.fetch_token)
                for directory in (
                    self.home / ".local",
                    self.home / ".local/share",
                    self.home / ".local/share/termoose",
                    self.root,
                    self.worktrees,
                    self.mirror,
                    self.mirror / "objects",
                ):
                    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
                    directory.chmod(0o700)

            factory_token_state = []

            def prepare(self, **kwargs):
                events.append("fetch")
                self.path.mkdir(mode=0o700, exist_ok=True)
                self.fetch_token = None
                return PreparedPrWorktree(
                    number=kwargs["number"],
                    path=self.path,
                    head_sha=kwargs["head_sha"],
                    base_sha=kwargs["base_sha"],
                    head_ref=kwargs["head_ref"],
                    base_ref=kwargs["base_ref"],
                )

            def _env(self):
                return {"HOME": str(self.home)}

            def _git(self, *args):
                if args == ("rev-parse", "--is-bare-repository"):
                    return b"true"
                if args == ("remote", "get-url", "origin"):
                    return f"https://github.com/{_REPOSITORY}.git".encode()
                if len(args) == 3 and args[:2] == ("rev-parse", "--verify"):
                    return _BASE_SHA.encode()
                raise AssertionError(f"unexpected Git read: {args}")

            def _verify_existing_worktree(self, destination, expected_head):
                if Path(destination) != self.path or expected_head != _HEAD_SHA:
                    raise AssertionError("audit stage received a different pinned worktree")

        client = Client()
        events = []
        preflight = AuditorPreflightResult(
            status="passed",
            doctor=PrAuditResult(
                "completed", 0, 1, 1,
                {"schema": "TAB-auditor-doctor-v1", "profile": "audit-only", "status": "passed"},
            ),
            self_test=PrAuditResult(
                "completed", 0, 1, 1,
                {"schema": "TAB-auditor-self-test-v1", "profile": "full", "status": "passed"},
            ),
        )
        audit_report = {
            "schema": "TAB-repository-audit-v1",
            "report_id": "f" * 32,
            "status": "passed",
            "repository": {"head": _HEAD_SHA},
            "pr_diff": {
                "base_sha": _BASE_SHA,
                "head_sha": _HEAD_SHA,
                "whitespace_check": "passed",
            },
            "findings": [],
            "checks": [{"id": "offline", "status": "passed"}],
        }

        def trusted_audit_runner(**kwargs):
            events.append("audit")
            with self.assertRaises(PrQueueError):
                with pr_cluster_session_lock(self.home):
                    self.fail("the HOME lease was released before the audit")
            return PrAuditResult("completed", 0, 10, 128, audit_report)

        selected_request = _request()
        component_digest = hashlib.sha256(b"test-trusted-components").hexdigest()
        grant_policy = GrantPolicy(
            "test-policy-v1",
            hashlib.sha256(b"test-policy").hexdigest(),
            1200,
            7200,
        )
        grant_ledger = RunGrantLedger(self.home)
        confirmations = []
        original_claim = grant_ledger.claim_run

        def observed_claim(*args, **kwargs):
            events.append("claim")
            return original_claim(*args, **kwargs)

        grant_ledger.claim_run = observed_claim
        result = run_audit_only_cluster(
            selected_request,
            home=self.home,
            owner=_OWNER,
            repo=_REPO,
            repository_id=_REPOSITORY_ID,
            client=client,
            trusted_auditor_root=self.home / ".local/opt/auditor",
            token_file=self.home / ".config/termoose/read.token",
            receipt_id=_RECEIPT_ID,
            reported_at=_REPORTED_AT,
            request_validator=self.request_validator,
            receipt_validator=self.receipt_validator,
            grant_ledger=grant_ledger,
            grant_policy=grant_policy,
            component_digest=component_digest,
            confirm_grant=lambda preview: (events.append("confirm") or confirmations.append(preview) or True),
            token_reader=lambda path: (events.append("token") or "synthetic-read-token"),
            trusted_git_loader=lambda home: TrustedGit(
                executable="/usr/bin/git",
                sha256="d" * 64,
                version="git version test",
            ),
            auditor_preflight_runner=lambda **kwargs: (events.append("preflight") or preflight),
            worktree_manager_factory=lambda **kwargs: (events.append("manager") or Manager(**kwargs)),
            audit_runner_impl=trusted_audit_runner,
        )
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.prepare_result.status, "prepared")
        self.assertEqual(result.audit_result.status, "passed")
        self.assertEqual(result.audit_result.report_id, "f" * 32)
        self.assertNotIn("f" * 32, json.dumps(result.receipt))
        self.assertEqual(
            [name for name, _ in client.calls],
            ["get_pinned_pr", "get_tree_snapshot"],
        )
        self.assertEqual(Manager.factory_token_state, ["synthetic-read-token", None])
        self.assertEqual(events, ["preflight", "confirm", "claim", "token", "manager", "fetch", "manager", "preflight", "audit"])
        self.assertEqual(len(confirmations), 1)
        self.assertEqual(confirmations[0]["operations"][0]["credentials_involved"], ["Dedicated GitHub READ token: used only for trusted Git fetch, never persisted in the ledger, discarded after fetch."])
        self.assertEqual(result.receipt["status"], "completed")

    def test_anonymous_fetch_preview_and_materialization_are_credential_free(self):
        captured = {}

        def materialize_runner(preflight, **kwargs):
            kwargs["lock_lease"].assert_active(self.home)
            captured.update(kwargs)
            self.calls.append("prepare")
            return _prepare_result(fetch_credential="not-read")

        previews = []

        def confirm(preview):
            previews.append(preview)
            return True

        def no_token_reader(_path):
            self.fail("anonymous fetch must not read a token")

        result = self.invoke(
            token_file=None,
            fetch_auth_mode="anonymous",
            token_reader=no_token_reader,
            materialize_runner=materialize_runner,
            confirm_grant=confirm,
        )
        self.assertEqual(result.status, "completed")
        self.assertIsNone(captured["token_file"])
        self.assertEqual(self.calls, ["prepare", "handoff", "audit"])
        self.assertEqual(len(previews), 1)
        prepare_preview = previews[0]["operations"][0]
        self.assertEqual(prepare_preview["credentials_involved"], [])
        self.assertTrue(any("anonymous HTTPS Git fetch" in effect for effect in prepare_preview["effects"]))
        self.assertTrue(any("never falls back to credentials" in item for item in prepare_preview["preconditions"]))
        self.assertEqual(previews[0]["fetch_auth_mode"], "anonymous")
        rendered = render_grant_preview(previews[0])
        self.assertIn("Modalità fetch GitHub: ANONIMA (nessuna credenziale)", rendered)
        self.assertIsNotNone(result.receipt)

    def test_no_persistence_mode_is_bound_to_preview_and_both_audit_preflights(self):
        captured = {}
        previews = []

        def preflight_runner(**kwargs):
            captured["preflight"] = kwargs
            return PinnedPrPreflightResult(
                schema="TAB-pr-pinned-preflight-v1",
                operation_id=PREPARE_OPERATION_ID,
                status="passed",
                repository=_REPOSITORY,
                repository_id=_REPOSITORY_ID,
                pull_request_number=_NUMBER,
                base_ref=_BASE_REF,
                base_sha=_BASE_SHA,
                head_ref=_HEAD_REF,
                head_sha=_HEAD_SHA,
                auditor_preflight="passed",
                reason=None,
            )

        def materialize_runner(preflight, **kwargs):
            captured["materialize"] = kwargs
            return _prepare_result()

        def audit_runner(**kwargs):
            captured["audit"] = kwargs
            return _audit_result()

        result = self.invoke(
            report_persistence="disabled",
            materialize_runner=materialize_runner,
            preflight_runner=preflight_runner,
            audit_runner=audit_runner,
            confirm_grant=lambda preview: previews.append(preview) or True,
        )
        self.assertEqual(result.status, "completed")
        self.assertEqual(captured["preflight"]["report_store_required"], False)
        self.assertEqual(captured["materialize"]["report_store_required"], False)
        self.assertEqual(captured["audit"]["report_persistence"], "disabled")
        self.assertIsNone(result.audit_result.report_id)
        self.assertEqual(previews[0]["report_persistence"], "disabled")
        self.assertTrue(any("do not persist it" in item
                            for item in previews[0]["operations"][1]["effects"]))

    def test_fetch_auth_mode_and_token_file_must_match_before_preflight(self):
        anonymous_with_token = self.invoke(fetch_auth_mode="anonymous")
        self.assertEqual(anonymous_with_token.status, "blocked")
        self.assertEqual(self.calls, [])

        self.calls.clear()
        token_without_file = self.invoke(fetch_auth_mode="token", token_file=None)
        self.assertEqual(token_without_file.status, "blocked")
        self.assertEqual(self.calls, [])

    def test_confirmation_callback_cannot_mutate_the_approved_digest(self):
        def mutate(preview):
            preview["summary_digest"] = "0" * 64
            preview["operations"][0]["effects"].clear()
            return True

        result = self.invoke(confirm_grant=mutate)
        self.assertEqual(result.status, "completed")
        self.assertEqual(self.calls, ["prepare", "handoff", "audit"])

    def test_declined_confirmation_never_materializes_workspace(self):
        result = self.invoke(confirm_grant=lambda preview: False)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.calls, [])
        self.assertIn("did not confirm", result.reason)

    def test_confirmation_io_error_is_classified_without_exposing_exception_text(self):
        ledger = RunGrantLedger(self.home)

        def fail_confirmation(_preview):
            raise OSError(f"private path {self.home}/token=hidden")

        result = self.invoke(confirm_grant=fail_confirmation, grant_ledger=ledger)
        rendered = json.dumps(asdict(result))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.reason, "terminal I/O failed during grant confirmation")
        self.assertNotIn(str(self.home), rendered)
        self.assertNotIn("hidden", rendered)
        with sqlite3.connect(f"file:{ledger.path}?mode=ro", uri=True) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM grants").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM runs").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM stages").fetchone()[0], 0)

    def test_confirmation_preview_error_is_classified_without_exposing_details(self):
        def fail_preview(_preview):
            raise GrantConfirmationError("private token=hidden")

        result = self.invoke(confirm_grant=fail_preview)
        rendered = json.dumps(asdict(result))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.reason, "local grant preview could not be validated")
        self.assertNotIn("hidden", rendered)

    def test_lease_loss_after_confirmation_is_classified_before_grant_issuance(self):
        ledger = RunGrantLedger(self.home)

        def invalidate_lease(_preview):
            lock_path = self.home / ".config" / "termoose" / "pr-verifier.lock"
            lock_path.chmod(0o644)
            return True

        result = self.invoke(confirm_grant=invalidate_lease, grant_ledger=ledger)
        rendered = json.dumps(asdict(result))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.reason, "HOME lease validation failed after grant confirmation")
        self.assertNotIn(str(self.home), rendered)
        with sqlite3.connect(f"file:{ledger.path}?mode=ro", uri=True) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM grants").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM runs").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM stages").fetchone()[0], 0)

    def test_prepare_blocked_skips_handoff_and_audit_and_returns_blocked_receipt(self):
        result = self.invoke(prepare=_prepare_result("blocked"))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.calls, ["prepare"])
        self.assertIsNone(result.audit_result)
        self.assertEqual(
            result.receipt["outcomes"],
            {PREPARE_OPERATION_ID: {"status": "blocked"}},
        )

    def test_prepare_only_request_does_not_invoke_handoff_or_audit(self):
        result = self.invoke(request=_request([PREPARE_OPERATION_ID]))
        self.assertEqual(result.status, "completed")
        self.assertEqual(self.calls, ["prepare"])
        self.assertEqual(list(result.receipt["outcomes"]), [PREPARE_OPERATION_ID])

    def test_audit_findings_are_preserved_without_being_misreported_as_failure(self):
        result = self.invoke(audit=_audit_result("findings"))
        self.assertEqual(result.status, "completed")
        self.assertEqual(
            result.receipt["outcomes"][AUDIT_OPERATION_ID],
            {"status": "succeeded", "audit_status": "findings"},
        )

    def test_handoff_failure_becomes_explicit_blocked_audit_outcome(self):
        result = self.invoke(handoff="raise")
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.calls, ["prepare", "handoff"])
        self.assertEqual(
            result.receipt["outcomes"][AUDIT_OPERATION_ID],
            {"status": "blocked", "audit_status": "blocked"},
        )

    def test_audit_exception_becomes_explicit_blocked_outcome(self):
        def explode(**kwargs):
            kwargs["lock_lease"].assert_active(self.home)
            self.calls.append("audit")
            raise RuntimeError(f"failure at {self.home}/private path")

        result = self.invoke(audit_runner=explode)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.calls, ["prepare", "handoff", "audit"])
        self.assertEqual(
            result.receipt["outcomes"][AUDIT_OPERATION_ID],
            {"status": "blocked", "audit_status": "blocked"},
        )
        self.assertNotIn(str(self.home), json.dumps(asdict(result)))

    def test_invalid_operation_order_is_rejected_before_stage_invocation(self):
        result = self.invoke(request=_request([AUDIT_OPERATION_ID, PREPARE_OPERATION_ID]))
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.receipt)
        self.assertEqual(self.calls, [])

    def test_request_cannot_select_another_repository_or_repository_id(self):
        bad = _request()
        bad["repository_id"] = 1
        result = self.invoke(request=bad)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.calls, [])

    def test_authenticated_client_is_rejected_before_lock_or_stage(self):
        class AuthenticatedClient:
            token = "must-not-be-read-or-echoed"

        result = self.invoke(client=AuthenticatedClient())
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.receipt)
        self.assertEqual(self.calls, [])
        self.assertNotIn("must-not-be-read", json.dumps(asdict(result)))

    def test_unexpected_prepare_exception_is_sanitized_and_does_not_echo_paths(self):
        def explode(preflight, **kwargs):
            raise RuntimeError(f"failure at {self.home}/secret with token=hidden")

        result = self.invoke(materialize_runner=explode)
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.receipt)
        self.assertNotIn(str(self.home), json.dumps(asdict(result)))
        self.assertNotIn("hidden", json.dumps(asdict(result)))


    def test_unexpected_ledger_initialization_error_reports_only_fixed_phase(self):
        class FailingLedger(RunGrantLedger):
            def initialize(self, **kwargs):
                raise RuntimeError(f"failure at {self.home}/private token=hidden")

        result = self.invoke(grant_ledger=FailingLedger(self.home))
        rendered = json.dumps(asdict(result))
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.prepare_result)
        self.assertEqual(
            result.reason,
            "cluster-1 consumer blocked during ledger initialization",
        )
        self.assertNotIn(str(self.home), rendered)
        self.assertNotIn("hidden", rendered)


if __name__ == "__main__":
    unittest.main()
