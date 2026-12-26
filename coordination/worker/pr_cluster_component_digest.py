"""Deterministic digest of the trusted PR-cluster runtime components.

The file list is fixed in source. It never accepts paths from a request, PR,
policy file or command-line argument. Every file is read without following
symlinks and with owner, mode, link-count and size checks.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
from typing import Any

_SCHEMA = "TAB-pr-cluster-components-v1"
_AUDITOR_VERSION_RE = re.compile(r"^[0-9]{4}\.[0-9]{2}\.[0-9]{2}-r[0-9]+\.[0-9]+\.[0-9]+$")
_MAX_FILE_BYTES = 2 * 1024 * 1024
_MAX_TOTAL_BYTES = 32 * 1024 * 1024

# Update this allowlist whenever a trusted component used by the CLI changes.
COMPONENT_FILES = (
    "coordination/worker/policy.py",
    "coordination/worker/policy_store.py",
    "coordination/worker/pr_audit.py",
    "coordination/worker/pr_queue.py",
    "coordination/worker/pr_worktree.py",
    "coordination/worker/trusted_git.py",
    "coordination/worker/pr_cluster_audit_stage.py",
    "coordination/worker/pr_cluster_cli.py",
    "coordination/worker/pr_cluster_component_digest.py",
    "coordination/worker/pr_cluster_confirmation.py",
    "coordination/worker/pr_cluster_consumer.py",
    "coordination/worker/pr_cluster_grant.py",
    "coordination/worker/pr_cluster_handoff.py",
    "coordination/worker/pr_cluster_lock.py",
    "coordination/worker/pr_cluster_operations.py",
    "coordination/worker/pr_cluster_prepare.py",
    "coordination/worker/pr_cluster_protocol.py",
    "coordination/worker/pr_cluster_publish_consumer.py",
    "coordination/worker/pr_cluster_receipt.py",
    "coordination/worker/pr_cluster_receipt_publisher.py",
    "coordination/worker/pr_cluster_receipt_readback.py",
    "coordination/worker/pr_cluster_receipt_transport.py",
    "coordination/worker/pr_cluster_snapshot.py",
    "packages/contracts/v1/tab-pr-cluster-receipt-v1.schema.json",
    "packages/contracts/v1/tab-pr-cluster-request-v1.schema.json",
)


class ComponentDigestError(ValueError):
    """The trusted component tree cannot be read safely or completely."""


def _check_directory(path: Path, *, owner_uid: int) -> None:
    try:
        info = path.lstat()
    except OSError:
        raise ComponentDigestError("trusted component directory is unavailable") from None
    if (
        not stat.S_ISDIR(info.st_mode)
        or stat.S_ISLNK(info.st_mode)
        or info.st_uid != owner_uid
        or info.st_mode & 0o022
    ):
        raise ComponentDigestError("trusted component directory failed owner/type/mode checks")


def _read_component(root: Path, relative: str, *, owner_uid: int) -> tuple[dict[str, Any], int]:
    parts = PurePosixPath(relative).parts
    if (
        not parts
        or PurePosixPath(relative).is_absolute()
        or any(part in {"", ".", ".."} for part in parts)
        or "\\" in relative
    ):
        raise ComponentDigestError("component manifest contains an unsafe path")

    current = root
    for part in parts[:-1]:
        current = current / part
        _check_directory(current, owner_uid=owner_uid)

    path = current / parts[-1]
    try:
        before_path = path.lstat()
    except OSError:
        raise ComponentDigestError("trusted component file is unavailable") from None
    if (
        not stat.S_ISREG(before_path.st_mode)
        or stat.S_ISLNK(before_path.st_mode)
        or before_path.st_uid != owner_uid
        or before_path.st_mode & 0o022
        or before_path.st_nlink != 1
        or not 1 <= before_path.st_size <= _MAX_FILE_BYTES
    ):
        raise ComponentDigestError("trusted component file failed owner/type/mode/size checks")

    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise ComponentDigestError("platform lacks O_NOFOLLOW; refusing component digest")
    flags = os.O_RDONLY | nofollow | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError:
        raise ComponentDigestError("trusted component file could not be opened safely") from None
    try:
        before = os.fstat(descriptor)
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_uid != owner_uid
            or before.st_mode & 0o022
            or before.st_nlink != 1
            or not 1 <= before.st_size <= _MAX_FILE_BYTES
        ):
            raise ComponentDigestError("trusted component file failed descriptor checks")
        raw = bytearray()
        while len(raw) <= _MAX_FILE_BYTES:
            chunk = os.read(descriptor, min(65536, _MAX_FILE_BYTES + 1 - len(raw)))
            if not chunk:
                break
            raw.extend(chunk)
        after = os.fstat(descriptor)
        if len(raw) != before.st_size or (
            before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns
        ) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns
        ):
            raise ComponentDigestError("trusted component changed while being read")
    finally:
        os.close(descriptor)

    return {
        "path": relative,
        "size_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }, len(raw)


def compute_component_digest(
    repository_root: str | Path, *, auditor_version: str,
) -> str:
    """Hash the fixed trusted component set and the separately pinned auditor version."""
    if not isinstance(auditor_version, str) or not _AUDITOR_VERSION_RE.fullmatch(auditor_version):
        raise ComponentDigestError("trusted auditor version is invalid")
    root_arg = Path(repository_root)
    if not root_arg.is_absolute():
        raise ComponentDigestError("repository root must be absolute")
    try:
        root = root_arg.resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        raise ComponentDigestError("repository root is unavailable") from None
    if root != root_arg:
        raise ComponentDigestError("repository root must not contain symlinks")
    owner_uid = os.getuid()
    _check_directory(root, owner_uid=owner_uid)

    records: list[dict[str, Any]] = []
    total_bytes = 0
    for relative in COMPONENT_FILES:
        record, size = _read_component(root, relative, owner_uid=owner_uid)
        total_bytes += size
        if total_bytes > _MAX_TOTAL_BYTES:
            raise ComponentDigestError("trusted component set exceeds the total read budget")
        records.append(record)

    payload = {
        "schema": _SCHEMA,
        "auditor_version": auditor_version,
        "files": records,
    }
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()
