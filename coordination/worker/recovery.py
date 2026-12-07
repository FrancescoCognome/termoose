"""Read-only, supervised inspection of local and remote TAB claim state.

This module never creates state directories, changes refs, cleans artifacts,
retries a claim, takes over an orphan, executes task code, or invokes Goose.
"""
from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path
from typing import Any

from .git_adapter import GitAdapterError, GitTransport, TASK_RE

MAX_RECOVERY_STATE_BYTES = 64 * 1024
_SHA_RE = re.compile(r"[0-9a-f]{40,64}")
_STATUS_RE = re.compile(r"[a-z][a-z0-9-]{0,63}")


class RecoveryInspectionError(ValueError):
    """The local claim state could not be inspected safely."""


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise RecoveryInspectionError("local state contains duplicate JSON keys")
        value[key] = item
    return value


def _read_local_claim_state(transport: GitTransport, task_id: str) -> tuple[str, dict[str, Any] | None]:
    """Read an existing private state file without creating or following paths."""
    git_dir = transport.repo / ".git"
    try:
        git_info = git_dir.lstat()
    except OSError as exc:
        raise RecoveryInspectionError("dedicated Git metadata directory is unavailable") from exc
    if (not stat.S_ISDIR(git_info.st_mode) or stat.S_ISLNK(git_info.st_mode)
            or not hasattr(os, "getuid") or git_info.st_uid != os.getuid()
            or git_info.st_mode & (stat.S_IWGRP | stat.S_IWOTH)):
        raise RecoveryInspectionError("Git metadata directory is not trusted for read-only inspection")

    state_dir = git_dir / "tab-state"
    try:
        directory_info = state_dir.lstat()
    except FileNotFoundError:
        return "missing", None
    except OSError:
        return "invalid", None
    if (not stat.S_ISDIR(directory_info.st_mode) or stat.S_ISLNK(directory_info.st_mode)
            or directory_info.st_uid != os.getuid() or directory_info.st_mode & 0o077):
        return "invalid", None

    state_path = state_dir / f"{task_id}.json"
    try:
        path_info = state_path.lstat()
    except FileNotFoundError:
        return "missing", None
    except OSError:
        return "invalid", None
    if (not stat.S_ISREG(path_info.st_mode) or stat.S_ISLNK(path_info.st_mode)
            or path_info.st_uid != os.getuid() or path_info.st_nlink != 1
            or path_info.st_mode & 0o077 or path_info.st_size > MAX_RECOVERY_STATE_BYTES):
        return "invalid", None

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(state_path, flags)
    except OSError:
        return "invalid", None
    try:
        opened_info = os.fstat(descriptor)
        if (not stat.S_ISREG(opened_info.st_mode) or opened_info.st_uid != os.getuid()
                or opened_info.st_nlink != 1 or opened_info.st_mode & 0o077
                or opened_info.st_dev != path_info.st_dev or opened_info.st_ino != path_info.st_ino
                or opened_info.st_size > MAX_RECOVERY_STATE_BYTES):
            return "invalid", None
        raw = bytearray()
        while len(raw) <= MAX_RECOVERY_STATE_BYTES:
            chunk = os.read(descriptor, min(8192, MAX_RECOVERY_STATE_BYTES + 1 - len(raw)))
            if not chunk:
                break
            raw.extend(chunk)
        if len(raw) > MAX_RECOVERY_STATE_BYTES:
            return "invalid", None
    except OSError:
        return "invalid", None
    finally:
        os.close(descriptor)

    try:
        state = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique_pairs)
    except (UnicodeError, json.JSONDecodeError, RecoveryInspectionError):
        return "invalid", None
    if (not isinstance(state, dict) or state.get("task_id") != task_id
            or not isinstance(state.get("status"), str) or not _STATUS_RE.fullmatch(state["status"])
            or not isinstance(state.get("claim_commit"), str)
            or not _SHA_RE.fullmatch(state["claim_commit"])):
        return "invalid", None
    return "valid", state


def inspect_claim_recovery(transport: GitTransport, *, task_id: str) -> dict[str, Any]:
    """Classify local/remote claim evidence; never attempt recovery or takeover."""
    if not isinstance(task_id, str) or not TASK_RE.fullmatch(task_id):
        raise RecoveryInspectionError("invalid task ID")

    local_state, state = _read_local_claim_state(transport, task_id)
    try:
        remote_commit = transport.inspect_claim_ref(task_id)
        remote_state = "present" if remote_commit is not None else "absent"
    except GitAdapterError:
        remote_commit = None
        remote_state = "unavailable"

    if local_state == "invalid":
        classification = "local-state-invalid"
    elif remote_state == "unavailable":
        classification = "remote-inspection-unavailable"
    elif local_state == "missing" and remote_state == "absent":
        classification = "no-claim"
    elif local_state == "missing" and remote_state == "present":
        classification = "orphaned-remote-claim"
    elif local_state == "valid" and remote_state == "absent":
        classification = "local-state-without-remote-claim"
    elif local_state == "valid" and state is not None and remote_commit != state["claim_commit"]:
        classification = "claim-ref-mismatch"
    else:
        classification = "consistent"

    action_required = classification not in {"no-claim", "consistent"}
    return {
        "task_id": task_id,
        "classification": classification,
        "local_state": local_state,
        "local_status": state.get("status") if state is not None else None,
        "local_claim_commit": state.get("claim_commit") if state is not None else None,
        "remote_claim": remote_state,
        "remote_claim_commit": remote_commit,
        "action_required": action_required,
        "automatic_recovery": "not-performed",
        "takeover": "not-attempted",
        "mutations": "none",
        "execution": "not-performed",
        "goose": "not-invoked",
    }
