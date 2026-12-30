"""Mock/offline tests for the V1-A one-shot audit-cluster CLI entrypoint."""
from __future__ import annotations

import contextlib
from dataclasses import replace
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from jsonschema import Draft202012Validator

from coordination.worker.pr_cluster_audit_cli import (
    build_parser,
    main,
)
from coordination.worker.pr_cluster_audit_stage import AuditTrustedResult
from coordination.worker.pr_cluster_consumer import PrClusterConsumerResult
from coordination.worker.pr_cluster_dispatcher import (
    dispatch_local_pr_cluster_audit,
    dispatch_local_receipt_publish,
)
from coordination.worker.pr_cluster_grant import GrantPolicy
from coordination.worker.pr_cluster_publish_consumer import (
    ReceiptPublishConsumerResult,
    ReceiptPublisherPolicy,
)
from coordination.worker.pr_cluster_receipt_readback import GitHubReceiptReadbackClient
from coordination.worker.pr_queue import GitHubPrQueueClient, PrQueueSnapshot, ReadyPullRequest

_ROOT = Path(__file__).resolve().parents[2]
_BASE_SHA = "a" * 40
_HEAD_SHA = "b" * 40
_TOKEN_FILE = "/tmp/nonexistent-read-token"
_ARGS = [
    "--repository", "FrancescoCognome/termoose",
    "--pr-number", "216",
    "--expected-head-ref", "feat/tab-contract-fixtures",
    "--expected-base-sha", _BASE_SHA,
    "--expected-head-sha", _HEAD_SHA,
    "--token-file", _TOKEN_FILE,
]


def _args_with(flag: str, value: str) -> list[str]:
    argv = list(_ARGS)
    if flag in argv:
        index = argv.index(flag)
        argv[index + 1] = value
    else:
        argv.extend([flag, value])
    return argv


def _completed_result(audit_result: AuditTrustedResult | None = None) -> PrClusterConsumerResult:
    return PrClusterConsumerResult(
        status="completed",
        prepare_result=None,
        audit_result=audit_result,
        receipt={
            "contract": "tab.pr-cluster-receipt",
            "contract_version": "1.0",
            "receipt_id": "22222222-2222-4222-8222-222222222222",
            "request_id": "11111111-1111-4111-8111-111111111111",
            "status": "completed",
            "provenance": "self-reported",
        },
        reason=None,
    )

def _publisher_args() -> list[str]:
    argv = list(_ARGS)
    token_index = argv.index("--token-file")
    del argv[token_index:token_index + 2]
    argv.extend(["--anonymous-fetch", "--publish-receipt", "--accept-repo-wide-issues-write"])
    return argv


class PrClusterAuditCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.home.chmod(0o700)
        self.calls: list[tuple[object, dict[str, object]]] = []
        self.publisher_calls: list[tuple[object, dict[str, object]]] = []
        self.lines: list[str] = []

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _invoke(
        self,
        argv: list[str] | None = None,
        result: PrClusterConsumerResult | None = None,
        publisher_result: ReceiptPublishConsumerResult | None = None,
    ) -> tuple[int, list[dict[str, object]]]:
        args = list(_ARGS) if argv is None else list(argv)
        factory_result = _completed_result() if result is None else result

        def consumer_runner(request, **kwargs):
            self.calls.append((request, kwargs))
            return factory_result

        def publisher_runner(*, request, **kwargs):
            self.publisher_calls.append((request, kwargs))
            if publisher_result is not None:
                return replace(publisher_result, request_id=request["request_id"])
            return ReceiptPublishConsumerResult(
                schema="TAB-pr-receipt-publish-consumer-v1", operation_id="tab.pr.publish_receipt.v1",
                status="published", repository="FrancescoCognome/termoose",
                pull_request_number=request["pull_request"]["number"],
                request_id=request["request_id"], run_id="33333333-3333-4333-8333-333333333333",
                post_status="accepted", readback_status="found",
                comment_url=(f"https://github.com/FrancescoCognome/termoose/pull/"
                             f"{request['pull_request']['number']}#issuecomment-1"),
                github_mutations="one-comment-post", label_operations="none",
                reason="receipt POST was read back and matched the exact local receipt",
            )

        def emit(text: str) -> None:
            self.lines.append(text)

        with mock.patch.dict(os.environ, {"HOME": str(self.home)}):
            code = main(
                args,
                consumer_runner=consumer_runner,
                emit=emit,
                publisher_runner=publisher_runner,
            )
        documents = [json.loads(line) for line in self.lines if line.startswith("{")]
        return code, documents

    def _single_call(self) -> tuple[object, dict[str, object]]:
        self.assertEqual(len(self.calls), 1)
        return self.calls[0]

    def test_anonymous_discovery_selects_exactly_one_candidate_then_uses_local_grant(self):
        candidate = ReadyPullRequest(
            number=219,
            title="Bounded feature change",
            url="https://github.com/FrancescoCognome/termoose/pull/219",
            head_ref="feat/bridge-small-change",
            head_sha="c" * 40,
            base_ref="main",
            base_sha="d" * 40,
            labels=("tab:ready",),
        )
        snapshot = PrQueueSnapshot(
            repository="FrancescoCognome/termoose",
            candidates=(candidate,),
            scanned=1,
            truncated=False,
        )
        argv = [
            "--repository", "FrancescoCognome/termoose",
            "--anonymous-fetch", "--discover-ready",
        ]
        with mock.patch.object(
            GitHubPrQueueClient, "list_ready_anonymous", return_value=snapshot,
        ) as discover:
            code, documents = self._invoke(argv=argv)
        self.assertEqual(code, 0)
        discover.assert_called_once_with(repository_id=1473002773)
        request, kwargs = self._single_call()
        self.assertEqual(request["pull_request"]["number"], 219)
        self.assertEqual(request["pull_request"]["base"]["sha"], "d" * 40)
        self.assertEqual(request["pull_request"]["head"]["sha"], "c" * 40)
        self.assertIsNone(kwargs["token_file"])
        self.assertEqual(kwargs["fetch_auth_mode"], "anonymous")
        self.assertEqual(documents[0]["selection"], "anonymous-ready-pr-discovery")

    def test_anonymous_discovery_refuses_ambiguous_or_truncated_candidates(self):
        candidate = ReadyPullRequest(
            number=219, title="Candidate",
            url="https://github.com/FrancescoCognome/termoose/pull/219",
            head_ref="feat/bridge-small-change", head_sha="c" * 40,
            base_ref="main", base_sha="d" * 40, labels=("tab:ready",),
        )
        for snapshot in (
            PrQueueSnapshot("FrancescoCognome/termoose", (candidate, candidate), 2, False),
            PrQueueSnapshot("FrancescoCognome/termoose", (), 5, True),
            PrQueueSnapshot("FrancescoCognome/termoose", (), 0, False),
        ):
            with self.subTest(snapshot=snapshot):
                self.calls.clear()
                argv = [
                    "--repository", "FrancescoCognome/termoose",
                    "--anonymous-fetch", "--discover-ready",
                ]
                with mock.patch.object(
                    GitHubPrQueueClient, "list_ready_anonymous", return_value=snapshot,
                ):
                    code, _ = self._invoke(argv=argv)
                self.assertEqual(code, 2)
                self.assertEqual(self.calls, [])

    def test_anonymous_discovery_rejects_explicit_pins_and_unpaired_publisher_options(self):
        base = [
            "--repository", "FrancescoCognome/termoose",
            "--anonymous-fetch", "--discover-ready",
        ]
        for extra in (
            ["--pr-number", "219"],
            ["--publish-receipt"],
            ["--accept-repo-wide-issues-write"],
        ):
            with self.subTest(extra=extra):
                self.calls.clear()
                self.publisher_calls.clear()
                code, _ = self._invoke(argv=[*base, *extra])
                self.assertEqual(code, 2)
                self.assertEqual(self.calls, [])
                self.assertEqual(self.publisher_calls, [])

    def test_anonymous_discovery_can_publish_with_a_separate_local_grant(self):
        candidate = ReadyPullRequest(
            number=219, title="Bounded feature change",
            url="https://github.com/FrancescoCognome/termoose/pull/219",
            head_ref="feat/bridge-small-change", head_sha="c" * 40,
            base_ref="main", base_sha="d" * 40, labels=("tab:ready",),
        )
        snapshot = PrQueueSnapshot(
            repository="FrancescoCognome/termoose", candidates=(candidate,),
            scanned=1, truncated=False,
        )
        argv = [
            "--repository", "FrancescoCognome/termoose",
            "--anonymous-fetch", "--discover-ready",
            "--publish-receipt", "--accept-repo-wide-issues-write",
        ]
        with mock.patch.object(
            GitHubPrQueueClient, "list_ready_anonymous", return_value=snapshot,
        ) as discover:
            code, documents = self._invoke(argv=argv)
        self.assertEqual(code, 0)
        discover.assert_called_once_with(repository_id=1473002773)
        request, consumer_kwargs = self._single_call()
        self.assertEqual(request["pull_request"]["number"], 219)
        self.assertIsNone(consumer_kwargs["token_file"])
        self.assertEqual(consumer_kwargs["fetch_auth_mode"], "anonymous")
        self.assertEqual(len(self.publisher_calls), 1)
        published_request, publisher_kwargs = self.publisher_calls[0]
        self.assertEqual(published_request, request)
        self.assertIsInstance(publisher_kwargs["grant_policy"], GrantPolicy)
        publisher_kwargs["grant_policy"].validate()
        self.assertNotEqual(
            publisher_kwargs["grant_policy"].version,
            consumer_kwargs["grant_policy"].version,
        )
        publisher_policy = publisher_kwargs["publisher_policy"]
        self.assertIsInstance(publisher_policy, ReceiptPublisherPolicy)
        self.assertTrue(publisher_policy.allow_receipt_post)
        self.assertTrue(publisher_policy.owner_accepted_repo_wide_issues_write)
        self.assertIsNone(publisher_kwargs["snapshot_client"].token)
        self.assertEqual(documents[0]["selection"], "anonymous-ready-pr-discovery")
        self.assertEqual(documents[0]["publication"]["status"], "published")
        self.assertEqual(documents[0]["publisher"], "published")

    def test_default_runners_are_the_fixed_local_dispatcher_routes(self):
        defaults = main.__kwdefaults__
        self.assertIs(defaults["consumer_runner"], dispatch_local_pr_cluster_audit)
        self.assertIs(defaults["publisher_runner"], dispatch_local_receipt_publish)

    def test_invokes_consumer_with_fixed_trusted_configuration(self):
        code, _ = self._invoke()
        self.assertEqual(code, 0)
        request, kwargs = self._single_call()
        self.assertEqual(kwargs["owner"], "FrancescoCognome")
        self.assertEqual(kwargs["repo"], "termoose")
        self.assertEqual(kwargs["repository_id"], 1473002773)
        self.assertEqual(Path(kwargs["home"]), self.home)
        self.assertEqual(
            Path(kwargs["trusted_auditor_root"]),
            self.home / ".local" / "opt" / "termoose-auditor" / "2026.12.14-r3.5.4",
        )
        self.assertEqual(Path(kwargs["token_file"]), Path(_TOKEN_FILE))
        self.assertIsInstance(kwargs["request_validator"], Draft202012Validator)
        self.assertIsInstance(kwargs["receipt_validator"], Draft202012Validator)
        self.assertEqual(Path(kwargs["grant_ledger"].home), self.home)
        policy = kwargs["grant_policy"]
        self.assertIsInstance(policy, GrantPolicy)
        policy.validate()
        self.assertEqual(policy.version, "tab-audit-cluster-policy-v1")
        self.assertEqual(policy.default_ttl_seconds, 1200)
        self.assertEqual(policy.max_ttl_seconds, 7200)
        expected_policy_digest = hashlib.sha256(
            json.dumps(
                {
                    "version": "tab-audit-cluster-policy-v1",
                    "default_ttl_seconds": 1200,
                    "max_ttl_seconds": 7200,
                },
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()
        self.assertEqual(policy.digest, expected_policy_digest)
        self.assertRegex(kwargs["component_digest"], r"^[0-9a-f]{64}$")
        client = kwargs["client"]
        self.assertIsInstance(client, GitHubPrQueueClient)
        self.assertIsNone(client.token)
        self.assertEqual(client.owner, "FrancescoCognome")
        self.assertEqual(client.repo, "termoose")
        self.assertEqual(client.timeout_seconds, 10)
        self.assertRegex(str(kwargs["receipt_id"]), r"^[0-9a-f-]{36}$")
        self.assertRegex(str(kwargs["reported_at"]), r"^\d{4}-\d{2}-\d{2}T")

    def test_anonymous_fetch_is_explicit_and_never_selects_a_token_file(self):
        anonymous_args = [*_ARGS[:-2], "--anonymous-fetch"]
        code, _ = self._invoke(argv=anonymous_args)
        self.assertEqual(code, 0)
        _, kwargs = self._single_call()
        self.assertIsNone(kwargs["token_file"])
        self.assertEqual(kwargs["fetch_auth_mode"], "anonymous")
        anonymous_digest = kwargs["component_digest"]
        self.calls.clear()
        self._invoke(argv=list(_ARGS))
        _, token_kwargs = self._single_call()
        self.assertNotEqual(anonymous_digest, token_kwargs["component_digest"])

    def test_no_report_persistence_is_local_opt_in_and_changes_component_digest(self):
        default_code, default_docs = self._invoke()
        self.assertEqual(default_code, 0)
        _, default_kwargs = self._single_call()
        default_digest = default_kwargs["component_digest"]
        self.calls.clear()
        self.lines.clear()
        audit_result = AuditTrustedResult(
            schema="TAB-pr-audit-trusted-v1",
            operation_id="tab.pr.audit_trusted.v1",
            status="passed",
            repository="FrancescoCognome/termoose",
            pull_request_number=216,
            base_sha=_BASE_SHA,
            head_sha=_HEAD_SHA,
            workspace_name="pr-216-bbbbbbbbbbbb",
            auditor_preflight="passed",
            audit_status="passed",
            exit_code=0,
            duration_ms=25,
            output_bytes=128,
            identity_matches=True,
            findings_count=0,
            checks_count=4,
            github_access="none",
            workspace_mutations="none",
            reason=None,
            report_id=None,
            finding_summaries=({
                "check_id": "policy-paths", "status": "failed",
                "rule_id": "credential-shaped-path", "path": "docs/example.env",
            },),
            finding_summaries_truncated=False,
        )
        disabled_code, disabled_docs = self._invoke(
            argv=[*_ARGS, "--no-report-persistence"],
            result=_completed_result(audit_result),
        )
        self.assertEqual(disabled_code, 0)
        _, disabled_kwargs = self._single_call()
        self.assertEqual(disabled_kwargs["report_persistence"], "disabled")
        self.assertNotEqual(disabled_kwargs["component_digest"], default_digest)
        self.assertEqual(disabled_docs[0]["report_persistence"], "disabled")
        self.assertEqual(disabled_docs[0]["audit"]["report_persistence"], "disabled")
        self.assertNotIn("report_id", disabled_docs[0]["audit"])
        self.assertEqual(disabled_docs[0]["audit"]["finding_summaries"], [{
            "check_id": "policy-paths", "status": "failed",
            "rule_id": "credential-shaped-path", "path": "docs/example.env",
        }])
        self.assertFalse(disabled_docs[0]["audit"]["finding_summaries_truncated"])
        self.assertEqual(default_docs[0]["report_persistence"], "private")
        self.lines.clear()
        private_code, private_docs = self._invoke(result=_completed_result(audit_result))
        self.assertEqual(private_code, 0)
        self.assertNotIn("finding_summaries", private_docs[0]["audit"])
        self.assertNotIn("finding_summaries_truncated", private_docs[0]["audit"])

    def test_authentication_mode_must_be_explicit_and_exclusive(self):
        missing_mode = list(_ARGS[:-2])
        with self.assertRaises(SystemExit) as missing:
            self._invoke(argv=missing_mode)
        self.assertEqual(missing.exception.code, 2)

        both_modes = [*_ARGS, "--anonymous-fetch"]
        with self.assertRaises(SystemExit) as both:
            self._invoke(argv=both_modes)
        self.assertEqual(both.exception.code, 2)

    def test_builds_schema_valid_canonical_request(self):
        contract = json.loads(
            (_ROOT / "packages" / "contracts" / "v1" / "tab-pr-cluster-request-v1.schema.json")
            .read_text(encoding="utf-8")
        )
        validator = Draft202012Validator(contract)
        code, _ = self._invoke()
        self.assertEqual(code, 0)
        request, _ = self._single_call()
        validator.validate(request)
        self.assertEqual(
            request["operation_ids"],
            ["tab.pr.prepare_audit.v1", "tab.pr.audit_trusted.v1"],
        )
        self.assertEqual(request["repository"], "FrancescoCognome/termoose")
        self.assertEqual(request["repository_id"], 1473002773)
        self.assertEqual(request["pull_request"]["number"], 216)
        self.assertEqual(request["pull_request"]["base"], {"ref": "main", "sha": _BASE_SHA})
        self.assertEqual(request["pull_request"]["head"]["ref"], "feat/tab-contract-fixtures")
        self.assertEqual(request["pull_request"]["head"]["sha"], _HEAD_SHA)
        self.assertRegex(request["request_id"], r"^[0-9a-f-]{36}$")

    def test_completed_run_emits_sanitized_json_and_returns_zero(self):
        code, documents = self._invoke()
        self.assertEqual(code, 0)
        self.assertEqual(len(documents), 1)
        document = documents[0]
        self.assertEqual(document["status"], "completed")
        self.assertEqual(document["receipt"]["status"], "completed")
        self.assertIsNone(document["prepare"])
        self.assertIsNone(document["audit"])
        self.assertEqual(document["publication"], "not-performed")
        self.assertEqual(document["publisher"], "not-invoked")
        self.assertEqual(document["label_operations"], "none")
        self.assertEqual(document["polling"], "not-started")
        self.assertEqual(document["dispatch"], "none")
        self.assertEqual(document["goose"], "not-invoked")
        rendered = json.dumps(document, ensure_ascii=False)
        self.assertNotIn(str(self.home), rendered)
        self.assertNotIn(_TOKEN_FILE, rendered)

    def test_blocked_result_returns_one_and_keeps_negative_declarations(self):
        result = PrClusterConsumerResult(
            status="blocked",
            prepare_result=None,
            audit_result=None,
            receipt=None,
            reason="local operator did not confirm the complete grant preview",
        )
        code, documents = self._invoke(result=result)
        self.assertEqual(code, 1)
        self.assertEqual(documents[0]["status"], "blocked")
        self.assertEqual(
            documents[0]["reason"], "local operator did not confirm the complete grant preview"
        )
        self.assertIsNone(documents[0]["receipt"])
        self.assertEqual(documents[0]["publication"], "not-performed")
        self.assertEqual(documents[0]["dispatch"], "none")

    def test_rejects_invalid_arguments_without_invoking_consumer(self):
        cases = [
            _args_with("--pr-number", "0"),
            _args_with("--expected-base-sha", "abc"),
            _args_with("--expected-head-sha", "abc"),
            _args_with("--expected-head-ref", "task/../arbitrary"),
            _args_with("--expected-head-ref", "main"),
            _args_with("--token-file", "relative-token.txt"),
            _args_with("--api-timeout-seconds", "0"),
            _args_with("--api-timeout-seconds", "31"),
        ]
        for argv in cases:
            with self.subTest(argv=argv):
                self.calls.clear()
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    code, _ = self._invoke(argv=argv)
                self.assertEqual(code, 2)
                self.assertEqual(self.calls, [])
                self.assertIn("TAB ERROR", stderr.getvalue())

    def test_rejects_non_allowlisted_repository_without_invoking_consumer(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code, _ = self._invoke(argv=_args_with("--repository", "someone/else"))
        self.assertEqual(code, 2)
        self.assertEqual(self.calls, [])
        self.assertIn("allowlist", stderr.getvalue())

    def test_rejects_missing_absolute_home_without_invoking_consumer(self):
        def consumer_runner(request, **kwargs):
            raise AssertionError("consumer must not be invoked")

        with mock.patch.dict(os.environ, {"HOME": ""}):
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = main(
                    list(_ARGS),
                    consumer_runner=consumer_runner,
                    emit=lambda _text: None,
                )
        self.assertEqual(code, 2)
        self.assertIn("HOME", stderr.getvalue())

    def test_auditor_version_is_fixed_choice(self):
        for version in ("2026.12.14-r3.5.4", "2026.12.28-r3.5.5"):
            with self.subTest(version=version):
                self.calls.clear()
                code, _ = self._invoke(
                    argv=[*_ARGS, "--auditor-version", version]
                )
                self.assertEqual(code, 0)
                _, kwargs = self._single_call()
                self.assertEqual(Path(kwargs["trusted_auditor_root"]).name, version)
        self.calls.clear()
        for unsupported in ("2026.12.28-r3.5.6", "9.9.9-r0"):
            with self.subTest(unsupported=unsupported):
                with self.assertRaises(SystemExit) as raised:
                    self._invoke(argv=[*_ARGS, "--auditor-version", unsupported])
                self.assertEqual(raised.exception.code, 2)

    def test_no_legacy_publisher_dispatch_or_remote_command_flags_exist(self):
        parser = build_parser()
        surface = {action.dest for action in parser._actions}
        self.assertNotIn("publish_report", surface)
        self.assertNotIn("publish", surface)
        self.assertIn("publish_receipt", surface)
        self.assertIn("accept_repo_wide_issues_write", surface)
        self.assertNotIn("command", surface)
        self.assertNotIn("script", surface)
        self.assertNotIn("shell", surface)
        with self.assertRaises(SystemExit) as raised:
            self._invoke(argv=[*_ARGS, "--publish-report"])
        self.assertEqual(raised.exception.code, 2)

    def test_publisher_is_not_called_without_explicit_opt_in(self):
        code, documents = self._invoke()
        self.assertEqual(code, 0)
        self.assertEqual(self.publisher_calls, [])
        self.assertEqual(documents[0]["publication"], "not-performed")
        self.assertEqual(documents[0]["publisher"], "not-invoked")

    def test_receipt_publication_requires_paired_explicit_risk_acceptance(self):
        for flag in ("--publish-receipt", "--accept-repo-wide-issues-write"):
            with self.subTest(flag=flag):
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    code, _ = self._invoke(argv=[*_ARGS, flag])
                self.assertEqual(code, 2)
                self.assertEqual(self.calls, [])
                self.assertEqual(self.publisher_calls, [])
                self.assertIn("must be supplied together", stderr.getvalue())

    def test_receipt_publication_requires_anonymous_v1a_fetch(self):
        argv = [*_ARGS, "--publish-receipt", "--accept-repo-wide-issues-write"]
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code, _ = self._invoke(argv=argv)
        self.assertEqual(code, 2)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.publisher_calls, [])
        self.assertIn("requires --anonymous-fetch", stderr.getvalue())

    def test_receipt_publication_uses_a_separate_grant_and_fixed_clients(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code, documents = self._invoke(argv=_publisher_args())
        self.assertEqual(code, 0)
        self.assertIn("repo-wide Issues: write", stderr.getvalue())
        self.assertEqual(len(self.publisher_calls), 1)
        request, kwargs = self.publisher_calls[0]
        audit_request, _ = self._single_call()
        self.assertEqual(request, audit_request)
        self.assertEqual(kwargs["receipt"], _completed_result().receipt)
        self.assertEqual(Path(kwargs["home"]), self.home)
        self.assertIsInstance(kwargs["grant_policy"], GrantPolicy)
        kwargs["grant_policy"].validate()
        self.assertEqual(kwargs["grant_policy"].version, "tab-receipt-publish-grant-policy-v1")
        self.assertEqual(kwargs["grant_policy"].default_ttl_seconds, 1200)
        self.assertEqual(kwargs["grant_policy"].max_ttl_seconds, 7200)
        self.assertIsInstance(kwargs["publisher_policy"], ReceiptPublisherPolicy)
        self.assertTrue(kwargs["publisher_policy"].allow_receipt_post)
        self.assertTrue(kwargs["publisher_policy"].owner_accepted_repo_wide_issues_write)
        self.assertIsInstance(kwargs["snapshot_client"], GitHubPrQueueClient)
        self.assertIsNone(kwargs["snapshot_client"].token)
        self.assertIsInstance(kwargs["readback_client"], GitHubReceiptReadbackClient)
        self.assertEqual(documents[0]["status"], "completed")
        self.assertEqual(documents[0]["audit_status"], "completed")
        self.assertEqual(documents[0]["publication"]["status"], "published")
        self.assertEqual(documents[0]["publisher"], "published")
        self.assertEqual(documents[0]["label_operations"], "none")

    def test_receipt_publication_is_skipped_when_audit_did_not_complete(self):
        result = PrClusterConsumerResult(status="blocked", prepare_result=None, audit_result=None, receipt=None, reason="audit blocked")
        code, documents = self._invoke(argv=_publisher_args(), result=result)
        self.assertEqual(code, 1)
        self.assertEqual(self.publisher_calls, [])
        self.assertEqual(documents[0]["status"], "blocked")
        self.assertEqual(documents[0]["publication"]["status"], "not-performed")
        self.assertEqual(documents[0]["publisher"], "not-invoked")

    def test_uncertain_publication_is_not_reported_as_completed(self):
        uncertain = ReceiptPublishConsumerResult(
            schema="TAB-pr-receipt-publish-consumer-v1", operation_id="tab.pr.publish_receipt.v1",
            status="in_doubt", repository="FrancescoCognome/termoose", pull_request_number=216,
            request_id="11111111-1111-4111-8111-111111111111", run_id="33333333-3333-4333-8333-333333333333",
            post_status="uncertain", readback_status="blocked", comment_url=None,
            github_mutations="one-comment-post-may-have-been-attempted", label_operations="none",
            reason="receipt publication outcome is ambiguous; no retry was attempted",
        )
        code, documents = self._invoke(argv=_publisher_args(), publisher_result=uncertain)
        self.assertEqual(code, 1)
        self.assertEqual(documents[0]["audit_status"], "completed")
        self.assertEqual(documents[0]["status"], "in_doubt")
        self.assertEqual(documents[0]["publication"]["status"], "in_doubt")

    def test_rejects_publisher_result_that_claims_label_mutation(self):
        invalid = ReceiptPublishConsumerResult(
            schema="TAB-pr-receipt-publish-consumer-v1", operation_id="tab.pr.publish_receipt.v1",
            status="published", repository="FrancescoCognome/termoose", pull_request_number=216,
            request_id="11111111-1111-4111-8111-111111111111", run_id="33333333-3333-4333-8333-333333333333",
            post_status="accepted", readback_status="found",
            comment_url="https://github.com/FrancescoCognome/termoose/pull/216#issuecomment-1",
            github_mutations="one-comment-post", label_operations="removed", reason="invalid",
        )
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code, documents = self._invoke(argv=_publisher_args(), publisher_result=invalid)
        self.assertEqual(code, 2)
        self.assertEqual(documents, [])
        self.assertIn("fixed receipt-only contract", stderr.getvalue())

    def test_cli_routes_v1b_through_real_dispatcher_with_keyword_only_consumer(self):
        captured: dict[str, object] = {}

        def keyword_only_publisher(*, request, receipt, **kwargs):
            captured["request"] = request
            captured["receipt"] = receipt
            captured["kwargs"] = kwargs
            return ReceiptPublishConsumerResult(
                schema="TAB-pr-receipt-publish-consumer-v1",
                operation_id="tab.pr.publish_receipt.v1",
                status="published",
                repository="FrancescoCognome/termoose",
                pull_request_number=request["pull_request"]["number"],
                request_id=request["request_id"],
                run_id="33333333-3333-4333-8333-333333333333",
                post_status="accepted",
                readback_status="found",
                comment_url=(
                    f"https://github.com/FrancescoCognome/termoose/pull/"
                    f"{request['pull_request']['number']}#issuecomment-1"
                ),
                github_mutations="one-comment-post",
                label_operations="none",
                reason="receipt POST was read back and matched the exact local receipt",
            )

        with mock.patch.dict(os.environ, {"HOME": str(self.home)}):
            with mock.patch(
                "coordination.worker.pr_cluster_dispatcher.publish_receipt_only",
                side_effect=keyword_only_publisher,
            ) as publisher:
                code = main(
                    _publisher_args(),
                    consumer_runner=lambda request, **kwargs: _completed_result(),
                    emit=self.lines.append,
                )

        documents = [json.loads(line) for line in self.lines if line.startswith("{")]
        self.assertEqual(code, 0)
        publisher.assert_called_once()
        self.assertEqual(captured["request"]["pull_request"]["number"], 216)
        self.assertEqual(captured["receipt"], _completed_result().receipt)
        self.assertEqual(captured["kwargs"]["home"], self.home)
        self.assertEqual(documents[0]["publication"]["status"], "published")

    def test_component_digest_is_deterministic_across_runs(self):
        self._invoke()
        self._invoke()
        self.assertEqual(len(self.calls), 2)
        _, kwargs_a = self.calls[0]
        _, kwargs_b = self.calls[1]
        self.assertEqual(kwargs_a["component_digest"], kwargs_b["component_digest"])
        expected = hashlib.sha256(
            json.dumps(
                {
                    "repository": "FrancescoCognome/termoose",
                    "repository_id": 1473002773,
                    "operation_ids": [
                        "tab.pr.prepare_audit.v1",
                        "tab.pr.audit_trusted.v1",
                    ],
                    "grant_policy_version": "tab-audit-cluster-policy-v1",
                    "contract_version": "1.0",
                    "audit_report_persistence": "private-home-store-v1",
                    "report_persistence_selection": "local-mode-v1",
                },
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()
        self.assertEqual(kwargs_a["component_digest"], expected)


if __name__ == "__main__":
    unittest.main()
