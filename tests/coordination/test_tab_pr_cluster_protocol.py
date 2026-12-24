"""Mock/offline protocol model for TAB PR request/receipt and one-use grants.

This file is an executable specification only. It is not imported by runtime code
and does not prove filesystem durability, OS isolation, or Termux behavior.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import secrets
import threading
import unittest
import uuid
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "packages" / "contracts" / "v1"
MUTATING_GITHUB = {
    "tab.pr.publish_receipt.v1",
    "tab.pr.dequeue_ready.v1",
    "tab.pr.requeue_ready.v1",
}
KNOWN_OPERATIONS = {
    "tab.pr.snapshot.v1",
    "tab.pr.prepare_audit.v1",
    "tab.pr.audit_trusted.v1",
    "tab.pr.publish_receipt.v1",
    "tab.pr.reconcile_receipt.v1",
    "tab.pr.dequeue_ready.v1",
    "tab.pr.requeue_ready.v1",
}


class ProtocolError(ValueError):
    pass


def load_example(kind: str, name: str) -> dict:
    return json.loads(
        (CONTRACTS / "examples" / kind / f"{name}.json").read_text(encoding="utf-8")
    )


def _reject_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ProtocolError("duplicate JSON object key")
        result[key] = value
    return result


def parse_json_without_duplicate_keys(raw: str) -> dict:
    return json.loads(raw, object_pairs_hook=_reject_duplicate_pairs)


def correlate_request_receipt(request: dict, receipt: dict) -> None:
    """Raise ProtocolError unless the receipt matches the exact request."""
    identity_pairs = (
        (request.get("request_id"), receipt.get("request_id")),
        (request.get("repository"), receipt.get("repository")),
        (request.get("repository_id"), receipt.get("repository_id")),
        (request.get("pull_request", {}).get("number"),
         receipt.get("pull_request", {}).get("number")),
        (request.get("pull_request", {}).get("base", {}).get("sha"),
         receipt.get("pull_request", {}).get("base_sha")),
        (request.get("pull_request", {}).get("head", {}).get("sha"),
         receipt.get("pull_request", {}).get("head_sha")),
    )
    if any(left != right for left, right in identity_pairs):
        raise ProtocolError("request/receipt identity mismatch")

    requested = set(request.get("operation_ids", []))
    outcomes = receipt.get("outcomes", {})
    if not isinstance(outcomes, dict) or not outcomes:
        raise ProtocolError("receipt outcomes are missing")
    if not set(outcomes).issubset(requested):
        raise ProtocolError("receipt contains an operation that was not requested")

    states = [item.get("status") for item in outcomes.values() if isinstance(item, dict)]
    if len(states) != len(outcomes) or any(
        state not in {"succeeded", "failed", "blocked", "in_doubt"} for state in states
    ):
        raise ProtocolError("receipt contains an invalid operation outcome")

    overall = receipt.get("status")
    complete = set(outcomes) == requested
    has_uncertain = "in_doubt" in states
    has_blocked = "blocked" in states
    has_failed = "failed" in states
    all_succeeded = complete and all(state == "succeeded" for state in states)

    if has_uncertain:
        expected = "in_doubt"
    elif has_blocked:
        expected = "blocked"
    elif complete and has_failed:
        expected = "failed"
    elif all_succeeded:
        expected = "completed"
    else:
        raise ProtocolError("partial receipt has no blocked/in_doubt outcome")
    if overall != expected:
        raise ProtocolError("receipt aggregate status is inconsistent")


class OneUseGrantModel:
    """In-memory reference model; never used by the TAB runtime."""

    def __init__(
        self, request: dict, selected_operations: list[str], *,
        ttl_seconds: int, now: int, policy_hash: str, component_digest: str,
        locally_confirmed: bool,
    ):
        if locally_confirmed is not True:
            raise ProtocolError("local confirmation is required")
        if type(ttl_seconds) is not int or ttl_seconds <= 0:
            raise ProtocolError("TTL must be a positive local integer")
        if not re.fullmatch(r"[0-9a-f]{64}", policy_hash):
            raise ProtocolError("invalid policy hash")
        if not re.fullmatch(r"[0-9a-f]{64}", component_digest):
            raise ProtocolError("invalid component digest")
        requested = request.get("operation_ids", [])
        if not selected_operations or len(selected_operations) != len(set(selected_operations)):
            raise ProtocolError("grant operation list must be non-empty and unique")
        if not set(selected_operations).issubset(requested):
            raise ProtocolError("grant exceeds the request operation list")
        if not set(selected_operations).issubset(KNOWN_OPERATIONS):
            raise ProtocolError("grant includes an unregistered operation")
        if set(selected_operations) & MUTATING_GITHUB and len(selected_operations) != 1:
            raise ProtocolError("GitHub mutations require a separate one-operation grant")
        self.context = {
            "request_id": request["request_id"],
            "repository": request["repository"],
            "repository_id": request["repository_id"],
            "pr_number": request["pull_request"]["number"],
            "base_sha": request["pull_request"]["base"]["sha"],
            "head_ref": request["pull_request"]["head"]["ref"],
            "head_sha": request["pull_request"]["head"]["sha"],
            "request_fingerprint": hashlib.sha256(
                json.dumps(
                    request, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
            ).hexdigest(),
            "operation_ids": tuple(selected_operations),
            "policy_hash": policy_hash,
            "component_digest": component_digest,
        }
        self.grant_id = str(uuid.uuid4())
        self.nonce = secrets.token_urlsafe(32)
        self.expires_at = now + ttl_seconds
        self.last_now = now
        self.revoked = False
        self.states = {operation: "available" for operation in selected_operations}
        self.lock = threading.Lock()

    def _invalidate(self, state: str) -> None:
        self.revoked = True
        for operation, current in tuple(self.states.items()):
            if current == "available":
                self.states[operation] = state

    def claim(
        self, operation: str, context: dict, *, now: int, grant_id: str, nonce: str
    ) -> None:
        with self.lock:
            if (
                not isinstance(grant_id, str)
                or not isinstance(nonce, str)
                or not secrets.compare_digest(grant_id, self.grant_id)
                or not secrets.compare_digest(nonce, self.nonce)
            ):
                raise ProtocolError("grant identity or nonce mismatch")
            if now < self.last_now:
                self._invalidate("revoked")
                raise ProtocolError("clock moved backwards; grant invalidated")
            self.last_now = now
            if self.revoked:
                raise ProtocolError("grant is revoked")
            if now >= self.expires_at:
                self._invalidate("expired")
                raise ProtocolError("grant has expired")
            if context != self.context:
                self._invalidate("revoked")
                raise ProtocolError("grant context changed")
            if operation not in self.states:
                raise ProtocolError("operation is outside the grant")
            if self.states[operation] != "available":
                raise ProtocolError("operation has already been claimed or consumed")
            self.states[operation] = "claimed"

    def finish(self, operation: str, outcome: str) -> None:
        with self.lock:
            if outcome not in {"succeeded", "failed", "blocked", "in_doubt"}:
                raise ProtocolError("invalid terminal outcome")
            if self.states.get(operation) != "claimed":
                raise ProtocolError("operation is not claimed")
            self.states[operation] = outcome

    def revoke(self) -> None:
        with self.lock:
            self._invalidate("revoked")

    def recover_after_restart(self) -> None:
        """Invalidate authorization; preserve uncertain effects in the ledger."""
        with self.lock:
            for operation, current in tuple(self.states.items()):
                if current == "claimed":
                    self.states[operation] = "in_doubt"
                elif current == "available":
                    self.states[operation] = "revoked"
            self.revoked = True


class TabPrClusterProtocolModelTests(unittest.TestCase):
    def setUp(self):
        self.request = load_example("valid", "tab-pr-cluster-request")
        self.receipt = load_example("valid", "tab-pr-cluster-receipt")
        self.context = {
            "request_id": self.request["request_id"],
            "repository": self.request["repository"],
            "repository_id": self.request["repository_id"],
            "pr_number": self.request["pull_request"]["number"],
            "base_sha": self.request["pull_request"]["base"]["sha"],
            "head_sha": self.request["pull_request"]["head"]["sha"],
            "operation_ids": tuple(self.request["operation_ids"]),
            "policy_hash": "a" * 64,
            "component_digest": "b" * 64,
        }

    def make_grant(self, operations=None, request=None, **overrides):
        selected_request = request or self.request
        args = {
            "ttl_seconds": 60,
            "now": 100,
            "policy_hash": "a" * 64,
            "component_digest": "b" * 64,
            "locally_confirmed": True,
        }
        args.update(overrides)
        return OneUseGrantModel(
            selected_request,
            list(selected_request["operation_ids"]) if operations is None else operations,
            **args,
        )

    def test_valid_request_receipt_pair_correlates(self):
        correlate_request_receipt(self.request, self.receipt)

    def test_identity_mismatch_is_rejected(self):
        for path, value in (
            (("request_id",), "22222222-2222-4222-8222-222222222222"),
            (("repository",), "attacker/fork"),
            (("repository_id",), 1),
            (("pull_request", "number"), 999),
            (("pull_request", "base_sha"), "c" * 40),
        ):
            candidate = copy.deepcopy(self.receipt)
            if len(path) == 1:
                candidate[path[0]] = value
            elif path == ("pull_request", "number"):
                candidate["pull_request"]["number"] = value
            else:
                candidate["pull_request"][path[1]] = value
            with self.assertRaises(ProtocolError):
                correlate_request_receipt(self.request, candidate)
        candidate = copy.deepcopy(self.receipt)
        candidate["pull_request"]["head_sha"] = "c" * 40
        with self.assertRaises(ProtocolError):
            correlate_request_receipt(self.request, candidate)

    def test_unrequested_outcome_is_rejected(self):
        candidate = copy.deepcopy(self.receipt)
        candidate["outcomes"]["tab.pr.not_registered.v1"] = {"status": "succeeded"}
        with self.assertRaises(ProtocolError):
            correlate_request_receipt(self.request, candidate)

    def test_duplicate_json_object_keys_are_rejected_before_correlation(self):
        with self.assertRaises(ProtocolError):
            parse_json_without_duplicate_keys(
                '{"request_id":"first","request_id":"second"}'
            )

    def test_partial_receipt_requires_blocked_or_in_doubt(self):
        candidate = copy.deepcopy(self.receipt)
        first = self.request["operation_ids"][0]
        candidate["outcomes"] = {first: {"status": "succeeded"}}
        candidate["status"] = "completed"
        with self.assertRaises(ProtocolError):
            correlate_request_receipt(self.request, candidate)
        candidate["outcomes"][first] = {"status": "blocked"}
        candidate["status"] = "blocked"
        correlate_request_receipt(self.request, candidate)

    def test_audit_findings_do_not_turn_success_into_execution_failure(self):
        request = copy.deepcopy(self.request)
        request["operation_ids"] = ["tab.pr.audit_trusted.v1"]
        receipt = copy.deepcopy(self.receipt)
        receipt["outcomes"] = {
            "tab.pr.audit_trusted.v1": {
                "status": "succeeded", "audit_status": "findings"
            }
        }
        receipt["status"] = "completed"
        correlate_request_receipt(request, receipt)

    def test_grant_identity_and_nonce_are_unique_and_required(self):
        first = self.make_grant(operations=["tab.pr.snapshot.v1"])
        second = self.make_grant(operations=["tab.pr.snapshot.v1"])
        self.assertNotEqual(first.grant_id, second.grant_id)
        self.assertNotEqual(first.nonce, second.nonce)
        with self.assertRaises(ProtocolError):
            first.claim(
                "tab.pr.snapshot.v1", first.context, now=101,
                grant_id=second.grant_id, nonce=second.nonce,
            )
        self.assertEqual(first.states["tab.pr.snapshot.v1"], "available")
        first.claim(
            "tab.pr.snapshot.v1", first.context, now=101,
            grant_id=first.grant_id, nonce=first.nonce,
        )

    def test_empty_grant_operation_list_is_rejected(self):
        with self.assertRaises(ProtocolError):
            self.make_grant(operations=[])

    def test_grant_requires_local_confirmation_and_request_subset(self):
        with self.assertRaises(ProtocolError):
            self.make_grant(locally_confirmed=False)
        with self.assertRaises(ProtocolError):
            self.make_grant(operations=["tab.pr.execute_shell.v1"])

    def test_github_mutations_require_separate_grants(self):
        request = copy.deepcopy(self.request)
        request["operation_ids"].extend([
            "tab.pr.publish_receipt.v1", "tab.pr.dequeue_ready.v1"
        ])
        with self.assertRaises(ProtocolError):
            self.make_grant(
                operations=["tab.pr.publish_receipt.v1", "tab.pr.dequeue_ready.v1"],
                request=request,
            )
        grant = self.make_grant(
            operations=["tab.pr.publish_receipt.v1"], request=request
        )
        self.assertEqual(list(grant.states), ["tab.pr.publish_receipt.v1"])

    def test_operation_can_be_claimed_only_once(self):
        grant = self.make_grant(operations=["tab.pr.snapshot.v1"])
        grant.claim(
            "tab.pr.snapshot.v1", grant.context, now=101,
            grant_id=grant.grant_id, nonce=grant.nonce,
        )
        grant.finish("tab.pr.snapshot.v1", "succeeded")
        with self.assertRaises(ProtocolError):
            grant.claim(
                "tab.pr.snapshot.v1", grant.context, now=102,
                grant_id=grant.grant_id, nonce=grant.nonce,
            )

    def test_context_or_component_change_invalidates_grant(self):
        grant = self.make_grant(operations=["tab.pr.snapshot.v1"])
        changed = dict(grant.context, component_digest="c" * 64)
        with self.assertRaises(ProtocolError):
            grant.claim(
                "tab.pr.snapshot.v1", changed, now=101,
                grant_id=grant.grant_id, nonce=grant.nonce,
            )
        self.assertTrue(grant.revoked)

    def test_request_ref_change_invalidates_grant_even_with_same_sha(self):
        grant = self.make_grant(operations=["tab.pr.snapshot.v1"])
        changed_request = copy.deepcopy(self.request)
        changed_request["pull_request"]["head"]["ref"] = "feat/another-ref"
        changed_context = dict(grant.context)
        changed_context["head_ref"] = changed_request["pull_request"]["head"]["ref"]
        changed_context["request_fingerprint"] = hashlib.sha256(
            json.dumps(
                changed_request, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
        ).hexdigest()
        with self.assertRaises(ProtocolError):
            grant.claim(
                "tab.pr.snapshot.v1", changed_context, now=101,
                grant_id=grant.grant_id, nonce=grant.nonce,
            )
        self.assertTrue(grant.revoked)

    def test_expiry_and_clock_rollback_fail_closed(self):
        expired = self.make_grant(operations=["tab.pr.snapshot.v1"])
        with self.assertRaises(ProtocolError):
            expired.claim(
                "tab.pr.snapshot.v1", expired.context, now=160,
                grant_id=expired.grant_id, nonce=expired.nonce,
            )
        self.assertEqual(expired.states["tab.pr.snapshot.v1"], "expired")
        rollback = self.make_grant(operations=["tab.pr.snapshot.v1"])
        with self.assertRaises(ProtocolError):
            rollback.claim(
                "tab.pr.snapshot.v1", rollback.context, now=99,
                grant_id=rollback.grant_id, nonce=rollback.nonce,
            )
        self.assertTrue(rollback.revoked)

    def test_revocation_blocks_future_claims(self):
        grant = self.make_grant(operations=["tab.pr.snapshot.v1"])
        grant.revoke()
        with self.assertRaises(ProtocolError):
            grant.claim(
                "tab.pr.snapshot.v1", grant.context, now=101,
                grant_id=grant.grant_id, nonce=grant.nonce,
            )

    def test_crash_recovery_never_replays_claimed_operation(self):
        grant = self.make_grant(operations=["tab.pr.snapshot.v1"])
        grant.claim(
            "tab.pr.snapshot.v1", grant.context, now=101,
            grant_id=grant.grant_id, nonce=grant.nonce,
        )
        grant.recover_after_restart()
        self.assertEqual(grant.states["tab.pr.snapshot.v1"], "in_doubt")
        with self.assertRaises(ProtocolError):
            grant.claim(
                "tab.pr.snapshot.v1", grant.context, now=102,
                grant_id=grant.grant_id, nonce=grant.nonce,
            )

    def test_concurrent_claim_has_exactly_one_winner_in_the_model(self):
        grant = self.make_grant(operations=["tab.pr.snapshot.v1"])
        barrier = threading.Barrier(3)
        results = []

        def contender():
            barrier.wait()
            try:
                grant.claim(
                    "tab.pr.snapshot.v1", grant.context, now=101,
                    grant_id=grant.grant_id, nonce=grant.nonce,
                )
                results.append("claimed")
            except ProtocolError:
                results.append("rejected")

        threads = [threading.Thread(target=contender) for _ in range(2)]
        for thread in threads:
            thread.start()
        barrier.wait()
        for thread in threads:
            thread.join()
        self.assertCountEqual(results, ["claimed", "rejected"])


if __name__ == "__main__":
    unittest.main()
