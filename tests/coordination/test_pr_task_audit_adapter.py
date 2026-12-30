from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator, FormatChecker

from coordination.worker.pr_cluster_consumer import PrClusterConsumerResult
from coordination.worker.pr_cluster_grant import GrantPolicy, RunGrantLedger
from coordination.worker.pr_queue import ReadyPullRequest
from coordination.worker.pr_task_audit_adapter import (
    PrTaskAuditAdapterError,
    audit_published_task_pr_once,
)

_TASK_ID = "TAB-20261229-001"
_BRANCH = f"agent/goose/{_TASK_ID}"
_BASE_SHA = "a" * 40
_HEAD_SHA = "b" * 40
_PR_URL = "https://github.com/FrancescoCognome/termoose/pull/456"


def publication(**overrides):
    value = {
        "status": "published",
        "task_id": _TASK_ID,
        "branch": _BRANCH,
        "base_ref": "main",
        "base_commit": _BASE_SHA,
        "commit_sha": _HEAD_SHA,
        "pull_request_url": _PR_URL,
        "publication": "draft-pr-created",
        "execution": "not-performed",
        "goose": "not-invoked",
        "polling": "not-started",
    }
    value.update(overrides)
    return value


def snapshot(**overrides):
    value = {
        "number": 456,
        "title": "TAB task draft",
        "url": _PR_URL,
        "head_ref": _BRANCH,
        "head_sha": _HEAD_SHA,
        "base_ref": "main",
        "base_sha": _BASE_SHA,
        "labels": (),
    }
    value.update(overrides)
    return ReadyPullRequest(**value)


class Validator:
    def __init__(self, *, reject: bool = False):
        self.documents = []
        self.reject = reject

    def validate(self, value):
        self.documents.append(value)
        if self.reject:
            raise ValueError("invalid")


class AnonymousClient:
    token = None
    owner = "FrancescoCognome"
    repo = "termoose"

    def __init__(self, result=None, error=None):
        self.result = snapshot() if result is None else result
        self.error = error
        self.calls = []

    def get_pinned_pr(self, **kwargs):
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return self.result


def completed_consumer_result(status="completed"):
    return PrClusterConsumerResult(
        status=status,
        prepare_result=None,
        audit_result=None,
        receipt={"status": status},
        reason=None if status == "completed" else "blocked by test",
    )


class PrTaskAuditAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.auditor = self.home / "auditor"
        self.auditor.mkdir(mode=0o700)
        self.client = AnonymousClient()
        self.ledger = RunGrantLedger(self.home)
        self.policy = GrantPolicy("adapter-test-v1", "c" * 64, 1200, 7200)
        self.request_validator = Validator()
        self.receipt_validator = Validator()

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, *, pub=None, client=None, consumer_result=None, validator=None):
        result = completed_consumer_result() if consumer_result is None else consumer_result
        with patch(
            "coordination.worker.pr_task_audit_adapter.dispatch_local_pr_cluster_audit",
            return_value=result,
        ) as consumer:
            handoff = audit_published_task_pr_once(
                publication() if pub is None else pub,
                home=self.home,
                trusted_auditor_root=self.auditor,
                client=self.client if client is None else client,
                grant_ledger=self.ledger,
                grant_policy=self.policy,
                component_digest="d" * 64,
                request_validator=self.request_validator if validator is None else validator,
                receipt_validator=self.receipt_validator,
                requested_ttl_seconds=1200,
            )
        return handoff, consumer

    def test_valid_publication_is_revalidated_then_handed_to_existing_consumer(self):
        handoff, consumer = self.invoke()
        self.assertEqual(handoff.status, "completed")
        self.assertEqual(handoff.task_id, _TASK_ID)
        self.assertEqual(handoff.pull_request_number, 456)
        self.assertEqual(handoff.base_sha, _BASE_SHA)
        self.assertEqual(handoff.head_sha, _HEAD_SHA)
        self.assertEqual(len(self.client.calls), 1)
        self.assertEqual(self.client.calls[0], {
            "number": 456,
            "repository_id": 1473002773,
            "expected_base_sha": _BASE_SHA,
            "expected_head_sha": _HEAD_SHA,
            "allowed_base_refs": ("main",),
        })
        consumer.assert_called_once()
        request = consumer.call_args.args[0]
        kwargs = consumer.call_args.kwargs
        self.assertEqual(request["repository"], "FrancescoCognome/termoose")
        self.assertEqual(request["repository_id"], 1473002773)
        self.assertEqual(request["pull_request"]["number"], 456)
        self.assertEqual(request["pull_request"]["base"], {"ref": "main", "sha": _BASE_SHA})
        self.assertEqual(request["pull_request"]["head"], {"ref": _BRANCH, "sha": _HEAD_SHA})
        self.assertEqual(request["operation_ids"], [
            "tab.pr.prepare_audit.v1",
            "tab.pr.audit_trusted.v1",
        ])
        self.assertIsNone(kwargs["token_file"])
        self.assertEqual(kwargs["fetch_auth_mode"], "anonymous")
        self.assertEqual(kwargs["report_persistence"], "disabled")
        self.assertIs(kwargs["client"], self.client)
        self.assertIs(kwargs["grant_ledger"], self.ledger)
        self.assertIs(kwargs["grant_policy"], self.policy)
        self.assertEqual(kwargs["requested_ttl_seconds"], 1200)
        self.assertEqual(len(self.request_validator.documents), 1)
        self.assertNotIn("publication_url", handoff.__dataclass_fields__)

    def test_agent_goose_task_branch_matches_canonical_request_schema(self):
        schema_path = (
            Path(__file__).resolve().parents[2]
            / "packages" / "contracts" / "v1"
            / "tab-pr-cluster-request-v1.schema.json"
        )
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        handoff, consumer = self.invoke(validator=validator)
        self.assertEqual(handoff.status, "completed")
        consumer.assert_called_once()
        self.assertEqual(
            consumer.call_args.args[0]["pull_request"]["head"]["ref"],
            _BRANCH,
        )
        invalid_request = dict(consumer.call_args.args[0])
        invalid_request["pull_request"] = dict(invalid_request["pull_request"])
        invalid_request["pull_request"]["head"] = {
            "ref": "agent/goose/not-a-task",
            "sha": _HEAD_SHA,
        }
        from jsonschema import ValidationError
        with self.assertRaises(ValidationError):
            validator.validate(invalid_request)

    def test_rejects_noncompleted_or_executing_publication_results(self):
        invalid = (
            publication(status="blocked"),
            publication(publication="publication-intent"),
            publication(execution="completed"),
            publication(goose="invoked"),
            publication(polling="started"),
            publication(task_id="../TAB-20261229-001"),
            publication(branch="feature/arbitrary"),
            publication(branch="agent/goose/TAB-20261229-002"),
            publication(base_commit="not-a-sha"),
            publication(commit_sha="f" * 39),
            publication(base_ref="release"),
        )
        for value in invalid:
            with self.subTest(value=value):
                client = AnonymousClient()
                with patch("coordination.worker.pr_task_audit_adapter.dispatch_local_pr_cluster_audit") as consumer:
                    with self.assertRaises(PrTaskAuditAdapterError):
                        audit_published_task_pr_once(
                            value, home=self.home, trusted_auditor_root=self.auditor,
                            client=client, grant_ledger=self.ledger, grant_policy=self.policy,
                            component_digest="d" * 64, request_validator=self.request_validator,
                            receipt_validator=self.receipt_validator,
                        )
                self.assertEqual(client.calls, [])
                consumer.assert_not_called()

    def test_rejects_noncanonical_or_external_pull_request_urls(self):
        urls = (
            "http://github.com/FrancescoCognome/termoose/pull/456",
            "https://evil.example/FrancescoCognome/termoose/pull/456",
            "https://github.com.evil.example/FrancescoCognome/termoose/pull/456",
            "https://user@github.com/FrancescoCognome/termoose/pull/456",
            "https://github.com/FrancescoCognome/termoose/pull/456?x=1",
            "https://github.com/FrancescoCognome/termoose/pull/456#comment",
            "\nhttps://github.com/FrancescoCognome/termoose/pull/456",
            "https://github.com/other/repo/pull/456",
            "https://github.com/FrancescoCognome/termoose/pull/0",
        )
        for url in urls:
            with self.subTest(url=url):
                client = AnonymousClient()
                with patch("coordination.worker.pr_task_audit_adapter.dispatch_local_pr_cluster_audit") as consumer:
                    with self.assertRaises(PrTaskAuditAdapterError):
                        audit_published_task_pr_once(
                            publication(pull_request_url=url), home=self.home,
                            trusted_auditor_root=self.auditor, client=client,
                            grant_ledger=self.ledger, grant_policy=self.policy,
                            component_digest="d" * 64, request_validator=self.request_validator,
                            receipt_validator=self.receipt_validator,
                        )
                self.assertEqual(client.calls, [])
                consumer.assert_not_called()

    def test_rejects_authenticated_or_wrong_repository_client_before_network(self):
        for changes in ({"token": "github_pat_fake"}, {"owner": "other"}):
            client = AnonymousClient()
            for key, value in changes.items():
                setattr(client, key, value)
            with patch("coordination.worker.pr_task_audit_adapter.dispatch_local_pr_cluster_audit") as consumer:
                with self.assertRaises(PrTaskAuditAdapterError):
                    audit_published_task_pr_once(
                        publication(), home=self.home, trusted_auditor_root=self.auditor,
                        client=client, grant_ledger=self.ledger, grant_policy=self.policy,
                        component_digest="d" * 64, request_validator=self.request_validator,
                        receipt_validator=self.receipt_validator,
                    )
            self.assertEqual(client.calls, [])
            consumer.assert_not_called()

    def test_rejects_stale_sha_branch_or_base_snapshot(self):
        for changed in (
            {"head_sha": "e" * 40},
            {"base_sha": "f" * 40},
            {"head_ref": "chore/different-branch"},
            {"base_ref": "release"},
            {"url": "https://github.com/FrancescoCognome/termoose/pull/457"},
        ):
            with self.subTest(changed=changed):
                client = AnonymousClient(result=snapshot(**changed))
                with patch("coordination.worker.pr_task_audit_adapter.dispatch_local_pr_cluster_audit") as consumer:
                    with self.assertRaises(PrTaskAuditAdapterError):
                        audit_published_task_pr_once(
                            publication(), home=self.home, trusted_auditor_root=self.auditor,
                            client=client, grant_ledger=self.ledger, grant_policy=self.policy,
                            component_digest="d" * 64, request_validator=self.request_validator,
                            receipt_validator=self.receipt_validator,
                        )
                self.assertEqual(len(client.calls), 1)
                consumer.assert_not_called()

    def test_stale_snapshot_lookup_fails_closed_without_consumer(self):
        client = AnonymousClient(error=TimeoutError("private diagnostic"))
        with patch("coordination.worker.pr_task_audit_adapter.dispatch_local_pr_cluster_audit") as consumer:
            with self.assertRaisesRegex(PrTaskAuditAdapterError, "could not be revalidated"):
                audit_published_task_pr_once(
                    publication(), home=self.home, trusted_auditor_root=self.auditor,
                    client=client, grant_ledger=self.ledger, grant_policy=self.policy,
                    component_digest="d" * 64, request_validator=self.request_validator,
                    receipt_validator=self.receipt_validator,
                )
        consumer.assert_not_called()

    def test_request_schema_failure_stops_before_consumer(self):
        validator = Validator(reject=True)
        with patch("coordination.worker.pr_task_audit_adapter.dispatch_local_pr_cluster_audit") as consumer:
            with self.assertRaisesRegex(PrTaskAuditAdapterError, "schema validation"):
                audit_published_task_pr_once(
                    publication(), home=self.home, trusted_auditor_root=self.auditor,
                    client=self.client, grant_ledger=self.ledger, grant_policy=self.policy,
                    component_digest="d" * 64, request_validator=validator,
                    receipt_validator=self.receipt_validator,
                )
        consumer.assert_not_called()

    def test_consumer_blocked_result_is_preserved_without_retry(self):
        blocked = completed_consumer_result("blocked")
        handoff, consumer = self.invoke(consumer_result=blocked)
        self.assertEqual(handoff.status, "blocked")
        self.assertIs(handoff.consumer_result, blocked)
        consumer.assert_called_once()

    def test_invalid_consumer_result_type_is_rejected(self):
        with patch("coordination.worker.pr_task_audit_adapter.dispatch_local_pr_cluster_audit", return_value={"status": "completed"}):
            with self.assertRaisesRegex(PrTaskAuditAdapterError, "invalid result type"):
                audit_published_task_pr_once(
                    publication(), home=self.home, trusted_auditor_root=self.auditor,
                    client=self.client, grant_ledger=self.ledger, grant_policy=self.policy,
                    component_digest="d" * 64, request_validator=self.request_validator,
                    receipt_validator=self.receipt_validator,
                )

    def test_invalid_local_paths_and_component_digest_are_rejected(self):
        with patch("coordination.worker.pr_task_audit_adapter.dispatch_local_pr_cluster_audit") as consumer:
            with self.assertRaises(PrTaskAuditAdapterError):
                audit_published_task_pr_once(
                    publication(), home=Path("relative"), trusted_auditor_root=self.auditor,
                    client=self.client, grant_ledger=self.ledger, grant_policy=self.policy,
                    component_digest="d" * 64, request_validator=self.request_validator,
                    receipt_validator=self.receipt_validator,
                )
            with self.assertRaises(PrTaskAuditAdapterError):
                audit_published_task_pr_once(
                    publication(), home=self.home, trusted_auditor_root=self.auditor,
                    client=self.client, grant_ledger=self.ledger, grant_policy=self.policy,
                    component_digest="not-a-digest", request_validator=self.request_validator,
                    receipt_validator=self.receipt_validator,
                )
        consumer.assert_not_called()


if __name__ == "__main__":
    unittest.main()
