"""Mock/offline tests for the separate session-bound receipt publisher consumer."""
from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from coordination.worker.pr_cluster_grant import GrantPolicy, RunGrantLedger
from coordination.worker.pr_cluster_snapshot import snapshot_pinned_pr
from coordination.worker.pr_cluster_publish_consumer import (
    ReceiptPublisherPolicy,
    publish_receipt_only,
)
from coordination.worker.pr_cluster_receipt_publisher import ReceiptPostResult
from coordination.worker.pr_cluster_receipt_readback import (
    GitHubReceiptReadbackClient,
    ReceiptReadbackResult,
)
from coordination.worker.pr_queue import ReadyPullRequest

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "packages" / "contracts" / "v1"
_OWNER = "FrancescoCognome"
_REPO = "termoose"
_REPOSITORY = f"{_OWNER}/{_REPO}"
_REPOSITORY_ID = 1473002773


def load_validator(stem: str):
    schema = json.loads(
        (CONTRACTS / f"{stem}-v1.schema.json").read_text(encoding="utf-8")
    )
    return Draft202012Validator(schema, format_checker=FormatChecker())


def load_example(stem: str) -> dict:
    return json.loads(
        (CONTRACTS / "examples" / "valid" / f"{stem}.json").read_text(encoding="utf-8")
    )


def readback(status, receipt=None):
    request = load_example("tab-pr-cluster-request")
    return ReceiptReadbackResult(
        schema="TAB-pr-receipt-readback-v1",
        operation_id="tab.pr.reconcile_receipt.v1",
        status=status,
        repository=_REPOSITORY,
        pull_request_number=request["pull_request"]["number"],
        request_id=request["request_id"],
        pages_scanned=1,
        comments_scanned=0 if status == "missing" else 1,
        response_bytes=128,
        provenance="self-reported",
        receipt=receipt,
        reason=None,
    )


class FakeSnapshotClient:
    token = None

    def __init__(self, request):
        self.request = request
        self.calls = []

    def get_pinned_pr(self, **kwargs):
        self.calls.append(kwargs)
        pull = self.request["pull_request"]
        return ReadyPullRequest(
            number=pull["number"],
            title="Pinned PR",
            url=f"https://github.com/{_REPOSITORY}/pull/{pull['number']}",
            head_ref=pull["head"]["ref"],
            head_sha=pull["head"]["sha"],
            base_ref=pull["base"]["ref"],
            base_sha=pull["base"]["sha"],
            labels=(),
        )


class FakePublisher:
    def __init__(self, events, result):
        self.events = events
        self.result = result
        self.calls = []
        self.discarded = False

    def post_receipt(self, **kwargs):
        self.events.append("post")
        self.calls.append(kwargs)
        return self.result

    def discard_credentials(self):
        self.events.append("discard")
        self.discarded = True


class ReceiptPublishConsumerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.home.chmod(0o700)
        self.request = load_example("tab-pr-cluster-request")
        self.receipt = load_example("tab-pr-cluster-receipt")
        self.request_validator = load_validator("tab-pr-cluster-request")
        self.receipt_validator = load_validator("tab-pr-cluster-receipt")
        self.snapshot_client = FakeSnapshotClient(self.request)
        self.readback_client = GitHubReceiptReadbackClient(
            owner=_OWNER, repo=_REPO, opener=object()
        )
        self.events = []
        self.readback_results = [readback("missing"), readback("missing"), readback("found", self.receipt)]
        self.confirmations = []
        self.token_reads = []
        self.publisher_instances = []
        self.clock_value = 10_000_000_000
        self.boot_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        self.ledger = RunGrantLedger(
            self.home,
            clock_ns=lambda: self.clock_value,
            boot_id_reader=lambda: self.boot_id,
        )
        original_claim = self.ledger.claim_run

        def observed_claim(*args, **kwargs):
            run_id = original_claim(*args, **kwargs)
            self.events.append("claim")
            return run_id

        self.ledger.claim_run = observed_claim
        self.grant_policy = GrantPolicy(
            "test-grant-v1",
            hashlib.sha256(b"test-grant-policy").hexdigest(),
            1200,
            7200,
        )
        self.publisher_policy = ReceiptPublisherPolicy(
            version="test-publisher-v1",
            digest=hashlib.sha256(b"test-publisher-policy").hexdigest(),
            allow_receipt_post=True,
            owner_accepted_repo_wide_issues_write=True,
        )
        self.component_digest = hashlib.sha256(b"trusted-publisher-components").hexdigest()

    def tearDown(self):
        self.temp.cleanup()

    def readback_runner(self, **kwargs):
        self.events.append("readback")
        if not self.readback_results:
            return readback("blocked")
        return self.readback_results.pop(0)

    def confirm(self, preview):
        self.events.append("confirm")
        self.confirmations.append(preview)
        return True

    def token_reader(self, path):
        self.events.append("token")
        self.token_reads.append(path)
        return "synthetic-publisher-token"

    def publisher_factory(self, *, owner, repo, token, timeout_seconds):
        self.events.append("publisher_factory")
        self.assertEqual((owner, repo), (_OWNER, _REPO))
        self.assertEqual(token, "synthetic-publisher-token")
        self.assertEqual(timeout_seconds, 10)
        publisher = FakePublisher(
            self.events,
            ReceiptPostResult(
                schema="TAB-pr-receipt-publish-v1",
                operation_id="tab.pr.publish_receipt.v1",
                status="accepted",
                pull_request_number=self.request["pull_request"]["number"],
                http_status=201,
                comment_url=f"https://github.com/{_REPOSITORY}/pull/{self.request['pull_request']['number']}#issuecomment-123",
                reason=None,
            ),
        )
        self.publisher_instances.append(publisher)
        return publisher

    def invoke(self, **overrides):
        args = {
            "request": self.request,
            "receipt": self.receipt,
            "home": self.home,
            "snapshot_client": self.snapshot_client,
            "readback_client": self.readback_client,
            "request_validator": self.request_validator,
            "receipt_validator": self.receipt_validator,
            "grant_ledger": self.ledger,
            "grant_policy": self.grant_policy,
            "publisher_policy": self.publisher_policy,
            "component_digest": self.component_digest,
            "token_reader": self.token_reader,
            "publisher_factory": self.publisher_factory,
            "confirm_grant": self.confirm,
            "readback_runner": self.readback_runner,
        }
        args.update(overrides)
        return publish_receipt_only(**args)

    def test_receipt_post_has_its_own_local_grant_and_no_label_capability(self):
        result = self.invoke()
        self.assertEqual(result.status, "published")
        self.assertEqual(result.github_mutations, "one-comment-post")
        self.assertEqual(result.label_operations, "none")
        self.assertEqual(result.readback_status, "found")
        self.assertEqual(len(self.publisher_instances), 1)
        publisher = self.publisher_instances[0]
        self.assertEqual(len(publisher.calls), 1)
        self.assertTrue(publisher.discarded)
        self.assertEqual(
            self.token_reads,
            [self.home / ".config" / "termoose" / "github-pr-publisher.token"],
        )
        self.assertEqual(
            self.events,
            ["readback", "confirm", "claim", "readback", "token", "publisher_factory", "post", "discard", "readback"],
        )
        preview = self.confirmations[0]
        self.assertEqual(preview["operation_ids"], ["tab.pr.publish_receipt.v1"])
        self.assertIn(
            "repository-wide",
            " ".join(preview["operations"][0]["credentials_involved"]),
        )
        run = self.ledger.get_run(result.run_id)
        self.assertEqual(run["status"], "completed")
        self.assertEqual(
            [stage["operation_id"] for stage in run["stages"]],
            ["tab.pr.publish_receipt.v1"],
        )
        self.assertEqual([stage["status"] for stage in run["stages"]], ["succeeded"])

    def test_grant_binds_exact_frozen_receipt_digest(self):
        from copy import deepcopy

        original_receipt = deepcopy(self.receipt)
        canonical = json.dumps(
            original_receipt, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        ).encode("utf-8")
        expected_digest = hashlib.sha256(canonical).hexdigest()
        self.readback_results = [
            readback("missing"),
            readback("missing"),
            readback("found", deepcopy(original_receipt)),
        ]

        def mutate_caller_owned_receipt(preview):
            self.events.append("confirm")
            self.confirmations.append(preview)
            self.receipt["status"] = "blocked"
            return True

        result = self.invoke(confirm_grant=mutate_caller_owned_receipt)
        self.assertEqual(result.status, "published")
        self.assertEqual(self.confirmations[0]["artifact_digest"], expected_digest)
        self.assertEqual(self.publisher_instances[0].calls[0]["receipt"], original_receipt)
        self.assertEqual(
            self.ledger.get_run(result.run_id)["stages"][0]["status"],
            "succeeded",
        )

    def test_default_closed_local_policy_never_reads_token_or_contacts_github(self):
        policy = ReceiptPublisherPolicy(
            version="disabled-v1",
            digest=hashlib.sha256(b"disabled").hexdigest(),
        )
        result = self.invoke(publisher_policy=policy)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.github_mutations, "none")
        self.assertEqual(self.events, [])
        self.assertEqual(self.token_reads, [])

    def test_live_post_requires_explicit_owner_acceptance_of_repo_wide_scope(self):
        policy = ReceiptPublisherPolicy(
            version="not-accepted-v1",
            digest=hashlib.sha256(b"not-accepted").hexdigest(),
            allow_receipt_post=True,
            owner_accepted_repo_wide_issues_write=False,
        )
        result = self.invoke(publisher_policy=policy)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.events, [])
        self.assertEqual(self.token_reads, [])

    def test_exact_existing_receipt_is_idempotent_and_skips_grant_and_post(self):
        self.readback_results = [readback("found", self.receipt)]
        result = self.invoke()
        self.assertEqual(result.status, "already_published")
        self.assertEqual(result.github_mutations, "none")
        self.assertEqual(self.events, ["readback"])
        self.assertEqual(self.token_reads, [])

    def test_existing_conflicting_receipt_stops_before_confirmation(self):
        other = dict(self.receipt)
        other["receipt_id"] = "33333333-3333-4333-8333-333333333333"
        self.readback_results = [readback("found", other)]
        result = self.invoke()
        self.assertEqual(result.status, "conflict")
        self.assertEqual(self.events, ["readback"])
        self.assertEqual(self.token_reads, [])

    def test_incomplete_or_conflicting_initial_readback_stops_before_post(self):
        for state in ("conflict", "incomplete", "blocked"):
            with self.subTest(state=state):
                self.events.clear()
                self.readback_results = [readback(state)]
                result = self.invoke()
                self.assertEqual(result.status, "blocked")
                self.assertEqual(self.events, ["readback"])
                self.assertEqual(self.token_reads, [])

    def test_declined_confirmation_never_reads_token_or_posts(self):
        result = self.invoke(confirm_grant=lambda _preview: False)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.token_reads, [])
        self.assertEqual(self.events, ["readback"])
        self.assertIsNone(result.run_id)

    def test_post_ambiguous_but_exact_readback_completes_without_retry(self):
        self.readback_results = [readback("missing"), readback("missing"), readback("found", self.receipt)]

        def uncertain_factory(**kwargs):
            publisher = self.publisher_factory(**kwargs)
            publisher.result = ReceiptPostResult(
                schema="TAB-pr-receipt-publish-v1",
                operation_id="tab.pr.publish_receipt.v1",
                status="uncertain",
                pull_request_number=self.request["pull_request"]["number"],
                http_status=None,
                comment_url=None,
                reason="synthetic lost response",
            )
            return publisher

        result = self.invoke(publisher_factory=uncertain_factory)
        self.assertEqual(result.status, "published")
        self.assertEqual(len(self.publisher_instances[0].calls), 1)
        self.assertEqual(self.ledger.get_run(result.run_id)["status"], "completed")

    def test_accepted_post_without_exact_readback_becomes_in_doubt_without_retry(self):
        self.readback_results = [readback("missing"), readback("missing"), readback("missing")]
        result = self.invoke()
        self.assertEqual(result.status, "in_doubt")
        self.assertEqual(len(self.publisher_instances[0].calls), 1)
        self.assertEqual(self.ledger.get_run(result.run_id)["status"], "in_doubt")

    def test_rejected_post_and_complete_missing_readback_becomes_failed(self):
        self.readback_results = [readback("missing"), readback("missing")]

        def rejected_factory(**kwargs):
            publisher = self.publisher_factory(**kwargs)
            publisher.result = ReceiptPostResult(
                schema="TAB-pr-receipt-publish-v1",
                operation_id="tab.pr.publish_receipt.v1",
                status="rejected",
                pull_request_number=self.request["pull_request"]["number"],
                http_status=403,
                comment_url=None,
                reason="synthetic forbidden",
            )
            return publisher

        result = self.invoke(publisher_factory=rejected_factory)
        self.assertEqual(result.status, "failed")
        self.assertEqual(self.ledger.get_run(result.run_id)["status"], "failed")

    def test_pr_change_after_claim_blocks_before_token_read(self):
        calls = 0

        def changing_snapshot(**kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                return snapshot_pinned_pr(**kwargs)
            pull = self.request["pull_request"]
            return ReadyPullRequest(
                number=pull["number"],
                title="Changed PR",
                url=f"https://github.com/{_REPOSITORY}/pull/{pull['number']}",
                head_ref=pull["head"]["ref"],
                head_sha="c" * 40,
                base_ref=pull["base"]["ref"],
                base_sha=pull["base"]["sha"],
                labels=(),
            )

        result = self.invoke(snapshot_runner=changing_snapshot)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.github_mutations, "none")
        self.assertEqual(self.token_reads, [])
        self.assertEqual(self.events, ["readback", "confirm", "claim", "readback"])
        self.assertEqual(self.ledger.get_run(result.run_id)["status"], "blocked")

    def test_receipt_appearing_after_confirmation_is_not_duplicated(self):
        self.readback_results = [readback("missing"), readback("found", self.receipt)]
        result = self.invoke()
        self.assertEqual(result.status, "already_published")
        self.assertEqual(result.github_mutations, "none")
        self.assertEqual(self.token_reads, [])
        self.assertEqual(self.events, ["readback", "confirm", "claim", "readback"])
        self.assertEqual(self.ledger.get_run(result.run_id)["status"], "completed")

    def test_post_claim_receipt_conflict_stops_before_token_read(self):
        other = dict(self.receipt)
        other["receipt_id"] = "33333333-3333-4333-8333-333333333333"
        self.readback_results = [readback("missing"), readback("found", other)]
        result = self.invoke()
        self.assertEqual(result.status, "conflict")
        self.assertEqual(self.token_reads, [])
        self.assertEqual(self.events, ["readback", "confirm", "claim", "readback"])
        self.assertEqual(self.ledger.get_run(result.run_id)["status"], "blocked")

    def test_lease_loss_after_token_read_blocks_post_and_discards_token(self):
        def tamper_lock_after_token_read(_path):
            self.events.append("token")
            lock_path = self.home / ".config" / "termoose" / "pr-verifier.lock"
            lock_path.chmod(0o644)
            return "synthetic-publisher-token"

        result = self.invoke(token_reader=tamper_lock_after_token_read)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.github_mutations, "none")
        self.assertEqual(len(self.publisher_instances), 1)
        publisher = self.publisher_instances[0]
        self.assertEqual(publisher.calls, [])
        self.assertTrue(publisher.discarded)
        self.assertEqual(self.events, [
            "readback", "confirm", "claim", "readback", "token", "publisher_factory", "discard",
        ])
        self.assertEqual(self.ledger.get_run(result.run_id)["status"], "claimed")

    def test_token_read_failure_consumes_grant_without_post(self):
        def fail_token(_path):
            self.events.append("token")
            raise OSError("synthetic token read failure")

        result = self.invoke(token_reader=fail_token)
        self.assertEqual(result.status, "failed")
        self.assertEqual(self.events, ["readback", "confirm", "claim", "readback", "token"])
        self.assertIsNone(result.post_status)
        self.assertEqual(self.ledger.get_run(result.run_id)["status"], "failed")



    def test_post_claim_incomplete_or_blocked_readback_stops_before_token_read(self):
        for state in ("incomplete", "blocked"):
            with self.subTest(state=state):
                self.events.clear()
                self.token_reads.clear()
                self.readback_results = [readback("missing"), readback(state)]
                result = self.invoke()
                self.assertEqual(result.status, "blocked")
                self.assertEqual(result.readback_status, state)
                self.assertEqual(result.github_mutations, "none")
                self.assertEqual(self.token_reads, [])
                self.assertEqual(
                    self.events,
                    ["readback", "confirm", "claim", "readback"],
                )
                self.assertEqual(self.ledger.get_run(result.run_id)["status"], "blocked")

    def test_invalid_publisher_timeouts_fail_closed_before_any_side_effect(self):
        for timeout in (0, 31, True, 10.0):
            with self.subTest(timeout=timeout):
                self.events.clear()
                self.token_reads.clear()
                result = self.invoke(timeout_seconds=timeout)
                self.assertEqual(result.status, "blocked")
                self.assertEqual(result.github_mutations, "none")
                self.assertEqual(self.events, [])
                self.assertEqual(self.token_reads, [])

if __name__ == "__main__":
    unittest.main()
