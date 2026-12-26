"""Strict loader for a local TAB policy stored outside the task repository."""
from __future__ import annotations

import json
import os
from pathlib import Path
import stat
from typing import Any

from .core import TaskValidationError, _no_duplicate_pairs
from .policy import LocalPolicy


MAX_POLICY_BYTES = 16 * 1024
_REQUIRED_KEYS = {"policy_id", "allowed_checks", "allowed_include", "required_checks"}
_OPTIONAL_KEYS = {
    "denied_paths", "max_changed_files", "max_runtime_seconds", "max_output_bytes",
    "allowed_base_refs", "allow_publication", "allow_goose_execution",
    "expected_android_user_id", "max_goose_turns", "allow_receipt_post",
    "owner_accepted_repo_wide_issues_write", "max_grant_ttl_seconds"
}


class PolicyLoadError(ValueError):
    """Local policy file is unsafe or invalid."""


def _string_tuple(value: Any, name: str) -> tuple[str, ...]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise PolicyLoadError(f"{name} must be a JSON array of strings")
    return tuple(value)


def load_local_policy(path: str | Path, *, repository_root: str | Path) -> LocalPolicy:
    """Load policy only from an owner-controlled regular file outside the checkout.

    The caller must pass an absolute path. Symlinks, non-regular files, files
    owned by another UID, group/world-writable files and oversized JSON fail
    closed. The file is opened with O_NOFOLLOW and checked through fstat.
    """
    source = Path(path).expanduser()
    if not source.is_absolute():
        raise PolicyLoadError("local policy path must be absolute")
    try:
        root = Path(repository_root).expanduser().resolve(strict=True)
        lexical = Path(os.path.abspath(source))
        resolved = source.resolve(strict=True)
        initial = source.lstat()
    except (OSError, RuntimeError, ValueError) as exc:
        raise PolicyLoadError("local policy path or repository root is unavailable") from exc

    if lexical == root or root in lexical.parents or resolved == root or root in resolved.parents:
        raise PolicyLoadError("local policy must be stored outside the repository")
    if stat.S_ISLNK(initial.st_mode) or not stat.S_ISREG(initial.st_mode):
        raise PolicyLoadError("local policy must be a regular non-symlink file")

    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise PolicyLoadError("platform does not support O_NOFOLLOW; refusing policy load")
    flags = os.O_RDONLY | nofollow | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(str(resolved), flags)
    except OSError as exc:
        raise PolicyLoadError("local policy could not be opened safely") from exc

    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode):
            raise PolicyLoadError("local policy is not a regular file")
        if not hasattr(os, "getuid") or before.st_uid != os.getuid():
            raise PolicyLoadError("local policy must be owned by the current user")
        if before.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            raise PolicyLoadError("local policy must not be group/world writable")
        if before.st_size > MAX_POLICY_BYTES:
            raise PolicyLoadError("local policy exceeds 16 KiB")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(MAX_POLICY_BYTES + 1)
        after = os.fstat(descriptor)
        if len(raw) > MAX_POLICY_BYTES:
            raise PolicyLoadError("local policy exceeds 16 KiB")
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns
        ):
            raise PolicyLoadError("local policy changed while being read")
    finally:
        os.close(descriptor)

    try:
        value = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_no_duplicate_pairs)
    except (UnicodeError, json.JSONDecodeError, TaskValidationError, RecursionError) as exc:
        raise PolicyLoadError("local policy must be strict UTF-8 JSON without duplicate keys") from exc

    if not isinstance(value, dict):
        raise PolicyLoadError("local policy root must be a JSON object")
    unknown = set(value) - _REQUIRED_KEYS - _OPTIONAL_KEYS
    missing = _REQUIRED_KEYS - set(value)
    if unknown or missing:
        raise PolicyLoadError("local policy has unknown or missing properties")

    try:
        return LocalPolicy(
            policy_id=value["policy_id"],
            allowed_checks=_string_tuple(value["allowed_checks"], "allowed_checks"),
            allowed_include=_string_tuple(value["allowed_include"], "allowed_include"),
            required_checks=_string_tuple(value["required_checks"], "required_checks"),
            denied_paths=_string_tuple(value.get("denied_paths", []), "denied_paths"),
            max_changed_files=value.get("max_changed_files", 50),
            max_runtime_seconds=value.get("max_runtime_seconds", 300),
            max_output_bytes=value.get("max_output_bytes", 1_048_576),
            allowed_base_refs=_string_tuple(value.get("allowed_base_refs", ["main"]), "allowed_base_refs"),
            allow_publication=value.get("allow_publication", False),
            allow_goose_execution=value.get("allow_goose_execution", False),
            expected_android_user_id=value.get("expected_android_user_id"),
            max_goose_turns=value.get("max_goose_turns", 8),
            allow_receipt_post=value.get("allow_receipt_post", False),
            owner_accepted_repo_wide_issues_write=value.get(
                "owner_accepted_repo_wide_issues_write", False
            ),
            max_grant_ttl_seconds=value.get("max_grant_ttl_seconds", 7200),
        )
    except (TypeError, ValueError) as exc:
        raise PolicyLoadError("local policy values violate the policy contract") from exc
