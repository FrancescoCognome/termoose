"""Manual one-shot CLI for the local PR-pinned audit and receipt flow.

This command selects one PR explicitly, pins its current base/head SHAs, runs
only the local prepare/audit consumer, stores a private sanitized envelope, and
optionally invokes the separate receipt-only publisher. It is not a dispatcher,
queue poller, webhook handler or remote-code executor.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import uuid
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from .policy_store import PolicyLoadError, load_local_policy
from .pr_cluster_audit_stage import OPERATION_ID as AUDIT_OPERATION_ID
from .pr_cluster_component_digest import ComponentDigestError, compute_component_digest
from .pr_cluster_consumer import PrClusterConsumerResult, run_audit_only_cluster
from .pr_cluster_grant import GrantPolicy, RunGrantLedger
from .pr_cluster_prepare import OPERATION_ID as PREPARE_OPERATION_ID
from .pr_cluster_publish_consumer import (
    ReceiptPublisherPolicy,
    ReceiptPublishConsumerResult,
    publish_receipt_only,
)
from .pr_cluster_receipt_readback import GitHubReceiptReadbackClient
from .pr_queue import GitHubPrQueueClient, PrQueueError

_ALLOWED_REPOSITORY = "FrancescoCognome/termoose"
_OWNER = "FrancescoCognome"
_REPO = "termoose"
_REPOSITORY_ID = 1473002773
_AUDITOR_VERSIONS = ("2026.12.13-r3.5.3", "2026.12.14-r3.5.4")
_DEFAULT_TTL_SECONDS = 1200
_REQUEST_SCHEMA = "tab-pr-cluster-request-v1.schema.json"
_RECEIPT_SCHEMA = "tab-pr-cluster-receipt-v1.schema.json"
_RECEIPT_ID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_MAX_ENVELOPE_BYTES = 64 * 1024


class PrClusterCliError(ValueError):
    """A local CLI precondition failed safely."""


def _canonical_bytes(value: Any) -> bytes:
    try:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError):
        raise PrClusterCliError("local request or receipt cannot be canonically encoded") from None


def _digest_json(value: Any) -> str:
    return hashlib.sha256(_canonical_bytes(value)).hexdigest()


def _load_validator(repository_root: Path, filename: str) -> Draft202012Validator:
    path = repository_root / "packages" / "contracts" / "v1" / filename
    try:
        raw = path.read_bytes()
        if not 1 <= len(raw) <= 128 * 1024:
            raise PrClusterCliError("local request/receipt schema is outside its size bound")
        schema = json.loads(raw.decode("utf-8"))
        Draft202012Validator.check_schema(schema)
        return Draft202012Validator(schema, format_checker=FormatChecker())
    except PrClusterCliError:
        raise
    except Exception:
        raise PrClusterCliError("local request/receipt schema is unavailable or invalid") from None


def _private_receipt_directory(home: Path) -> int:
    nofollow = getattr(os, "O_NOFOLLOW", None)
    directory_flag = getattr(os, "O_DIRECTORY", None)
    if nofollow is None or directory_flag is None or not hasattr(os, "open"):
        raise PrClusterCliError("platform lacks safe directory-open primitives")
    owner_uid = os.getuid()
    try:
        home_info = home.lstat()
        if (
            stat.S_ISLNK(home_info.st_mode) or not stat.S_ISDIR(home_info.st_mode)
            or home_info.st_uid != owner_uid or home_info.st_mode & 0o022
        ):
            raise PrClusterCliError("HOME failed local owner/type/mode checks")
        descriptor = os.open(home, os.O_RDONLY | directory_flag | nofollow)
    except PrClusterCliError:
        raise
    except OSError:
        raise PrClusterCliError("HOME could not be opened safely") from None

    try:
        for component in (".local", "share", "termoose", "tab", "receipts"):
            try:
                os.mkdir(component, mode=0o700, dir_fd=descriptor)
            except FileExistsError:
                pass
            except OSError:
                raise PrClusterCliError("private receipt directory could not be created") from None
            try:
                child = os.open(
                    component, os.O_RDONLY | directory_flag | nofollow, dir_fd=descriptor,
                )
            except OSError:
                raise PrClusterCliError("private receipt directory failed no-follow open") from None
            info = os.fstat(child)
            if (
                not stat.S_ISDIR(info.st_mode) or info.st_uid != owner_uid
                or info.st_mode & 0o022
                or (component == "receipts" and info.st_mode & 0o077)
            ):
                os.close(child)
                raise PrClusterCliError("private receipt directory failed owner/type/mode checks")
            os.close(descriptor)
            descriptor = child
        return descriptor
    except Exception:
        os.close(descriptor)
        raise


def _save_local_envelope(home: Path, request: dict[str, Any], receipt: dict[str, Any]) -> str:
    receipt_id = receipt.get("receipt_id")
    if not isinstance(receipt_id, str) or not _RECEIPT_ID_RE.fullmatch(receipt_id):
        raise PrClusterCliError("receipt ID is invalid for local storage")
    envelope = {
        "schema": "TAB-pr-cluster-local-envelope-v1",
        "request": request,
        "receipt": receipt,
    }
    raw = _canonical_bytes(envelope)
    if len(raw) > _MAX_ENVELOPE_BYTES:
        raise PrClusterCliError("local receipt envelope exceeds its byte limit")

    directory_fd = _private_receipt_directory(home)
    filename = f"{receipt_id}.json"
    nofollow = getattr(os, "O_NOFOLLOW", None)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | nofollow | getattr(os, "O_CLOEXEC", 0)
    descriptor: int | None = None
    created = False
    try:
        try:
            descriptor = os.open(filename, flags, 0o600, dir_fd=directory_fd)
            created = True
        except FileExistsError:
            raise PrClusterCliError("receipt envelope already exists; refusing overwrite") from None
        except OSError:
            raise PrClusterCliError("receipt envelope could not be created safely") from None
        view = memoryview(raw)
        while view:
            written = os.write(descriptor, view)
            if written <= 0:
                raise PrClusterCliError("receipt envelope write was incomplete")
            view = view[written:]
        os.fsync(descriptor)
        info = os.fstat(descriptor)
        if (
            not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1
        ):
            raise PrClusterCliError("receipt envelope failed final owner/mode checks")
        os.fsync(directory_fd)
    except Exception:
        if created:
            try:
                os.unlink(filename, dir_fd=directory_fd)
                os.fsync(directory_fd)
            except OSError:
                pass
        raise
    finally:
        if descriptor is not None:
            os.close(descriptor)
        os.close(directory_fd)
    return hashlib.sha256(raw).hexdigest()


def _build_policies(local_policy: Any) -> tuple[GrantPolicy, ReceiptPublisherPolicy]:
    grant_payload = {
        "policy_id": local_policy.policy_id,
        "default_ttl_seconds": _DEFAULT_TTL_SECONDS,
        "max_ttl_seconds": local_policy.max_grant_ttl_seconds,
    }
    grant_policy = GrantPolicy(
        version="tab-pr-cluster-grant-v1",
        digest=_digest_json(grant_payload),
        default_ttl_seconds=_DEFAULT_TTL_SECONDS,
        max_ttl_seconds=local_policy.max_grant_ttl_seconds,
    )
    publisher_payload = {
        "policy_id": local_policy.policy_id,
        "allow_receipt_post": local_policy.allow_receipt_post,
        "owner_accepted_repo_wide_issues_write": (
            local_policy.owner_accepted_repo_wide_issues_write
        ),
    }
    publisher_policy = ReceiptPublisherPolicy(
        version="tab-pr-cluster-publisher-v1",
        digest=_digest_json(publisher_payload),
        allow_receipt_post=local_policy.allow_receipt_post,
        owner_accepted_repo_wide_issues_write=(
            local_policy.owner_accepted_repo_wide_issues_write
        ),
    )
    return grant_policy, publisher_policy


def _request_from_candidate(candidate: Any) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    return {
        "contract": "tab.pr-cluster-request",
        "contract_version": "1.0",
        "request_id": str(uuid.uuid4()),
        "requested_at": now,
        "repository": _ALLOWED_REPOSITORY,
        "repository_id": _REPOSITORY_ID,
        "pull_request": {
            "number": candidate.number,
            "base": {"ref": candidate.base_ref, "sha": candidate.base_sha},
            "head": {"ref": candidate.head_ref, "sha": candidate.head_sha},
        },
        "operation_ids": [PREPARE_OPERATION_ID, AUDIT_OPERATION_ID],
    }


def _emit(value: dict[str, Any], exit_code: int) -> int:
    sys.stdout.write(json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n")
    return exit_code


def _publication_summary(result: ReceiptPublishConsumerResult) -> dict[str, Any]:
    return {
        "status": result.status,
        "run_id": result.run_id,
        "post_status": result.post_status,
        "readback_status": result.readback_status,
        "comment_url": result.comment_url,
        "github_mutations": result.github_mutations,
        "label_operations": result.label_operations,
        "reason": result.reason,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Manual local TAB PR-pinned audit; optional separate receipt publication."
    )
    parser.add_argument("--pr-number", type=int, required=True,
                        help="one explicitly selected open, non-draft PR number")
    parser.add_argument("--publish", action="store_true",
                        help="request the separate receipt-only publisher; local policy and TTY confirmation still apply")
    parser.add_argument("--grant-ttl-seconds", type=int,
                        help="requested one-use grant TTL (default 1200 seconds; local policy sets the maximum)")
    parser.add_argument("--auditor-version", choices=_AUDITOR_VERSIONS,
                        default="2026.12.14-r3.5.4")
    parser.add_argument("--api-timeout-seconds", type=int, default=10)
    parser.add_argument("--audit-timeout-seconds", type=int, default=300)
    args = parser.parse_args(argv)

    try:
        if type(args.pr_number) is not int or not 1 <= args.pr_number <= 2_147_483_647:
            raise PrClusterCliError("PR number must be a positive bounded integer")
        if type(args.api_timeout_seconds) is not int or not 1 <= args.api_timeout_seconds <= 30:
            raise PrClusterCliError("API timeout must be in 1..30 seconds")
        if type(args.audit_timeout_seconds) is not int or not 1 <= args.audit_timeout_seconds <= 600:
            raise PrClusterCliError("audit timeout must be in 1..600 seconds")

        home_text = os.environ.get("HOME", "")
        home = Path(home_text).expanduser()
        if not home.is_absolute():
            raise PrClusterCliError("HOME must be an absolute local path")
        try:
            resolved_home = home.resolve(strict=True)
        except (OSError, RuntimeError):
            raise PrClusterCliError("HOME is unavailable") from None
        if resolved_home != home:
            raise PrClusterCliError("HOME must not contain symlinks")

        repository_root = Path(__file__).resolve().parents[2]
        if resolved_home not in repository_root.parents:
            raise PrClusterCliError("trusted repository checkout must be inside HOME")
        policy_path = home / ".config" / "termoose" / "tab-policy.json"
        local_policy = load_local_policy(policy_path, repository_root=repository_root)
        if args.grant_ttl_seconds is not None and (
            type(args.grant_ttl_seconds) is not int
            or not 1 <= args.grant_ttl_seconds <= local_policy.max_grant_ttl_seconds
        ):
            raise PrClusterCliError("requested grant TTL exceeds the local policy bound")

        request_validator = _load_validator(repository_root, _REQUEST_SCHEMA)
        receipt_validator = _load_validator(repository_root, _RECEIPT_SCHEMA)
        component_digest = compute_component_digest(
            repository_root, auditor_version=args.auditor_version,
        )
        grant_policy, publisher_policy = _build_policies(local_policy)

        client = GitHubPrQueueClient(
            owner=_OWNER, repo=_REPO, timeout_seconds=args.api_timeout_seconds,
        )
        candidate = client.get_pr_candidate(
            number=args.pr_number,
            repository_id=_REPOSITORY_ID,
            allowed_base_refs=local_policy.allowed_base_refs,
        )
        request = _request_from_candidate(candidate)
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        receipt_id = str(uuid.uuid4())
        trusted_auditor_root = (
            home / ".local" / "opt" / "termoose-auditor" / args.auditor_version
        )
        read_token_file = home / ".config" / "termoose" / "github-pr-verifier.token"

        audit_result: PrClusterConsumerResult = run_audit_only_cluster(
            request=request,
            home=home,
            owner=_OWNER,
            repo=_REPO,
            repository_id=_REPOSITORY_ID,
            client=client,
            trusted_auditor_root=trusted_auditor_root,
            token_file=read_token_file,
            request_validator=request_validator,
            receipt_validator=receipt_validator,
            grant_ledger=RunGrantLedger(home),
            grant_policy=grant_policy,
            component_digest=component_digest,
            requested_ttl_seconds=args.grant_ttl_seconds,
            receipt_id=receipt_id,
            reported_at=timestamp,
            audit_timeout_seconds=args.audit_timeout_seconds,
        )

        receipt = audit_result.receipt
        if receipt is None:
            return _emit({
                "schema": "TAB-pr-cluster-cli-v1",
                "status": audit_result.status,
                "repository": _ALLOWED_REPOSITORY,
                "pull_request_number": args.pr_number,
                "request_id": request["request_id"],
                "audit": {"status": audit_result.status, "reason": audit_result.reason},
                "receipt": None,
                "publication": {"status": "not-attempted", "github_mutations": "none"},
            }, 2)

        receipt_validator.validate(receipt)
        receipt_digest = _digest_json(receipt)
        envelope_digest = _save_local_envelope(home, request, receipt)
        publication: dict[str, Any] = {
            "status": "not-requested",
            "github_mutations": "none",
        }
        audit_publishable = (
            audit_result.status in {"completed", "findings"}
            and receipt.get("status") in {"completed", "findings"}
        )
        exit_code = 0 if audit_publishable else 2

        if args.publish:
            if not audit_publishable:
                publication = {
                    "status": "blocked",
                    "github_mutations": "none",
                    "reason": "audit did not produce a publishable completed/findings receipt",
                }
                exit_code = 2
            else:
                readback_client = GitHubReceiptReadbackClient(
                    owner=_OWNER, repo=_REPO, timeout_seconds=args.api_timeout_seconds,
                )
                publish_result = publish_receipt_only(
                    request=request,
                    receipt=receipt,
                    home=home,
                    snapshot_client=client,
                    readback_client=readback_client,
                    request_validator=request_validator,
                    receipt_validator=receipt_validator,
                    grant_ledger=RunGrantLedger(home),
                    grant_policy=grant_policy,
                    publisher_policy=publisher_policy,
                    component_digest=component_digest,
                    requested_ttl_seconds=args.grant_ttl_seconds,
                    timeout_seconds=args.api_timeout_seconds,
                )
                publication = _publication_summary(publish_result)
                if publish_result.status in {"in_doubt", "conflict"}:
                    exit_code = 3
                elif publish_result.status in {"blocked", "failed"}:
                    exit_code = 2

        return _emit({
            "schema": "TAB-pr-cluster-cli-v1",
            "status": (
                "in_doubt" if exit_code == 3 else
                "partial" if exit_code == 2 else
                audit_result.status
            ),
            "repository": _ALLOWED_REPOSITORY,
            "pull_request_number": args.pr_number,
            "base_sha": candidate.base_sha,
            "head_sha": candidate.head_sha,
            "request_id": request["request_id"],
            "audit": {
                "status": audit_result.status,
                "reason": audit_result.reason,
            },
            "receipt": {
                "receipt_id": receipt["receipt_id"],
                "status": receipt["status"],
                "sha256": receipt_digest,
                "envelope_sha256": envelope_digest,
                "saved_locally": True,
            },
            "publication": publication,
        }, exit_code)
    except (PrClusterCliError, PolicyLoadError, ComponentDigestError, PrQueueError):
        return _emit({
            "schema": "TAB-pr-cluster-cli-v1",
            "status": "blocked",
            "reason": "local configuration, repository preflight or bounded GitHub lookup failed",
            "github_mutations": "none",
        }, 2)
    except Exception:
        return _emit({
            "schema": "TAB-pr-cluster-cli-v1",
            "status": "blocked",
            "reason": "local PR-cluster execution failed; inspect trusted local diagnostics",
            "github_mutations": "none",
        }, 2)


if __name__ == "__main__":
    raise SystemExit(main())
