"""Foreground, local-only GET receipt check and append-only evidence recording.

--check-only uses an existing shared read-only coordination lock and SQLite
mode=ro (existing WAL+SHM) or mode=ro+immutable=1 (checkpointed DB); it performs
no migration or local write. --record remains a separate explicit path.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import uuid

from jsonschema import Draft202012Validator, FormatChecker

from .pr_cluster_grant import GrantLedgerError, RunGrantLedger
from .pr_cluster_lock import pr_cluster_session_lock
from .pr_cluster_readonly_ledger import read_reconciliation_target_readonly
from .pr_cluster_receipt_readback import (
    GitHubReceiptReadbackClient,
    readback_receipt,
)


def _validator(root: Path, stem: str) -> Draft202012Validator:
    path = root / "packages" / "contracts" / "v1" / f"{stem}-v1.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _request_from_ledger(identity: dict[str, object]) -> dict[str, object]:
    """Build a bounded readback selector; this is not the original request document."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    return {
        "contract": "tab.pr-cluster-request",
        "contract_version": "1.0",
        "request_id": identity["request_id"],
        "requested_at": now,
        "repository": identity["repository"],
        "repository_id": identity["repository_id"],
        "pull_request": {
            "number": identity["pull_request_number"],
            "base": {"ref": identity["base_ref"], "sha": identity["base_sha"]},
            "head": {"ref": identity["head_ref"], "sha": identity["head_sha"]},
        },
        "operation_ids": ["tab.pr.prepare_audit.v1", "tab.pr.audit_trusted.v1"],
    }


def _readback(*, root: Path, identity: dict[str, object]):
    request = _request_from_ledger(identity)
    readback = readback_receipt(
        client=GitHubReceiptReadbackClient(
            owner="FrancescoCognome", repo="termoose", timeout_seconds=10,
        ),
        owner="FrancescoCognome",
        repo="termoose",
        number=identity["pull_request_number"],
        request=request,
        request_validator=_validator(root, "tab-pr-cluster-request"),
        receipt_validator=_validator(root, "tab-pr-cluster-receipt"),
    )
    return request, readback


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="GET-only receipt check or explicitly recorded reconciliation for one local TAB publisher run."
    )
    parser.add_argument("--run-id", required=True, help="exact local TAB run UUID")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--check-only", action="store_true",
        help="GET-only check; uses an existing shared read-only lock and opens SQLite read-only, with no migration or local write",
    )
    mode.add_argument(
        "--record", action="store_true",
        help="explicitly append validated self-reported GET evidence; may initialize/migrate the local ledger",
    )
    args = parser.parse_args(argv)
    try:
        canonical_run_id = str(uuid.UUID(args.run_id)) == args.run_id
    except (ValueError, AttributeError):
        canonical_run_id = False
    if not canonical_run_id:
        parser.error("--run-id must be a lowercase canonical UUID")

    home = Path.home()
    root = Path(__file__).resolve().parents[2]
    try:
        if args.check_only:
            target = read_reconciliation_target_readonly(home, args.run_id)
            identity = target["identity"]
            _, readback = _readback(root=root, identity=identity)
            found = readback.status == "found" and readback.receipt is not None
            receipt = readback.receipt if found else None
            print(json.dumps({
                "run_id": args.run_id,
                "ledger_schema_version": target["schema_version"],
                "run_status": target["run_status"],
                "stage_status": target["stage_status"],
                "grant_status": target["grant_status"],
                "readback_status": readback.status,
                "provenance": readback.provenance,
                "receipt_id": receipt.get("receipt_id") if isinstance(receipt, dict) else None,
                "pages_scanned": readback.pages_scanned,
                "comments_scanned": readback.comments_scanned,
                "response_bytes": readback.response_bytes,
                "local_ledger_mutations": "none",
                "sqlite_open_mode": target["sqlite_open_mode"],
                "coordination_lock_mode": "shared-read-only",
                "session_lease_acquired": False,
                "session_recovery_performed": False,
                "github_mutations": "none",
            }, ensure_ascii=False, sort_keys=True))
            return 0 if found else 2

        ledger = RunGrantLedger(home)
        with pr_cluster_session_lock(home) as lease:
            ledger.initialize(lock_lease=lease)
            target = ledger.get_reconciliation_target(args.run_id)
            identity = target["identity"]
            _, readback = _readback(root=root, identity=identity)
            if readback.status != "found" or readback.receipt is None:
                print(json.dumps({
                    "run_id": args.run_id,
                    "readback_status": readback.status,
                    "provenance": readback.provenance,
                    "pages_scanned": readback.pages_scanned,
                    "comments_scanned": readback.comments_scanned,
                    "response_bytes": readback.response_bytes,
                    "reconciliation_record_written": False,
                    "ledger_schema_migration_may_have_occurred": True,
                    "session_recovery_performed": False,
                    "github_mutations": "none",
                }, ensure_ascii=False, sort_keys=True))
                return 2
            evidence = ledger.record_receipt_reconciliation(
                args.run_id, receipt=readback.receipt,
                readback=readback,
                receipt_validator=_validator(root, "tab-pr-cluster-receipt"),
                lock_lease=lease,
            )
            state = ledger.get_run(args.run_id)
            print(json.dumps({
                "run_id": args.run_id,
                "run_status": state["status"],
                "stage_statuses": [stage["status"] for stage in state["stages"]],
                "grant_status": target["grant_status"],
                "readback_status": readback.status,
                "provenance": readback.provenance,
                "receipt_id": evidence["receipt_id"],
                "receipt_digest": evidence["receipt_digest"],
                "reconciliation_id": evidence["reconciliation_id"],
                "already_recorded": evidence["already_recorded"],
                "request_digest_verified": bool(evidence["request_digest_verified"]),
                "pages_scanned": readback.pages_scanned,
                "comments_scanned": readback.comments_scanned,
                "response_bytes": readback.response_bytes,
                "reconciliation_record_present": True,
                "new_record_appended": not evidence["already_recorded"],
                "github_mutations": "none",
                "session_recovery_performed": False,
            }, ensure_ascii=False, sort_keys=True))
            return 0
    except GrantLedgerError as exc:
        # These messages are fixed, sanitized policy/precondition diagnostics;
        # never include SQLite paths, stored identity fields or remote content.
        print(f"receipt reconciliation blocked: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"receipt reconciliation blocked: {type(exc).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
