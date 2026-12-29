"""Pure, fail-closed handoff from prepare_audit receipt to trusted worktree reference.

This helper performs no filesystem, GitHub, credential or process operations.
The audit stage remains responsible for independently verifying the derived
workspace path, mirror, HEAD, detached state and cleanliness on disk.
"""
from __future__ import annotations

from pathlib import Path
import re

from .pr_cluster_prepare import (
    OPERATION_ID as PREPARE_OPERATION_ID,
    PREPARE_AUDIT_SCHEMA,
    PrepareAuditResult,
)
from .pr_worktree import PreparedPrWorktree, _safe_ref


_HANDOFF_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_OWNER_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_ALLOWED_HEAD_PREFIXES = ("feat/", "feature/", "fix/", "docs/", "chore/", "agent/goose/")
_TASK_PUBLISHER_BRANCH_RE = re.compile(r"^agent/goose/TAB-[0-9]{8}-[0-9]{3}$")
_MAX_TREE_ENTRIES = 10000
_MAX_TREE_FILES = 5000
_MAX_TREE_FILE_BYTES = 5 * 1024 * 1024
_MAX_TREE_TOTAL_BYTES = 50 * 1024 * 1024
_MAX_TREE_PATH_DEPTH = 32


class PrepareAuditHandoffError(ValueError):
    """The sanitized prepare result cannot safely identify a local worktree."""


def prepared_worktree_from_result(
    result: PrepareAuditResult,
    *,
    home: str | Path,
    owner: str,
    repo: str,
    repository_id: int,
    number: int,
    base_ref: str,
    base_sha: str,
    head_ref: str,
    head_sha: str,
) -> PreparedPrWorktree:
    """Validate a complete prepare result and derive its local typed reference.

    The path is derived only from the caller-trusted HOME and the exact
    deterministic workspace name. No path is accepted from the result.
    This function intentionally does not touch the filesystem.
    """
    if not isinstance(result, PrepareAuditResult):
        raise PrepareAuditHandoffError("prepare result has an invalid type")
    if not isinstance(home, (str, Path)):
        raise PrepareAuditHandoffError("HOME has an invalid type")
    home_path = Path(home)
    if not home_path.is_absolute() or ".." in home_path.parts:
        raise PrepareAuditHandoffError("HOME must be absolute and traversal-free")
    if (not isinstance(owner, str) or not _OWNER_RE.fullmatch(owner)
            or not isinstance(repo, str) or not _REPO_RE.fullmatch(repo)):
        raise PrepareAuditHandoffError("repository selector is invalid")
    if type(repository_id) is not int or repository_id < 1:
        raise PrepareAuditHandoffError("numeric repository ID is invalid")
    if type(number) is not int or number < 1:
        raise PrepareAuditHandoffError("pull request number is invalid")
    if (not isinstance(base_ref, str) or not _safe_ref(base_ref) or base_ref != "main"
            or not isinstance(head_ref, str) or not _safe_ref(head_ref)
            or not head_ref.startswith(_ALLOWED_HEAD_PREFIXES)):
        raise PrepareAuditHandoffError("pinned PR refs are invalid or not allowlisted")
    if (head_ref.startswith("agent/goose/")
            and not _TASK_PUBLISHER_BRANCH_RE.fullmatch(head_ref)):
        raise PrepareAuditHandoffError("task-publisher branch does not match the fixed task ID format")
    if (not isinstance(base_sha, str) or not _HANDOFF_SHA_RE.fullmatch(base_sha)
            or not isinstance(head_sha, str) or not _HANDOFF_SHA_RE.fullmatch(head_sha)):
        raise PrepareAuditHandoffError("pinned base/head SHA is invalid")

    if result.schema != PREPARE_AUDIT_SCHEMA:
        raise PrepareAuditHandoffError("prepare result schema does not match")
    if result.operation_id != PREPARE_OPERATION_ID:
        raise PrepareAuditHandoffError("prepare result operation ID does not match")
    if result.status != "prepared":
        raise PrepareAuditHandoffError("prepare result is not in prepared state")
    if result.repository != f"{owner}/{repo}" or type(result.repository_id) is not int or result.repository_id != repository_id:
        raise PrepareAuditHandoffError("prepare result repository identity does not match")
    if type(result.pull_request_number) is not int or result.pull_request_number != number:
        raise PrepareAuditHandoffError("prepare result pull request identity does not match")
    if result.base_ref != base_ref or result.base_sha != base_sha:
        raise PrepareAuditHandoffError("prepare result base identity does not match")
    if result.head_ref != head_ref or result.head_sha != head_sha:
        raise PrepareAuditHandoffError("prepare result head identity does not match")

    expected_workspace_name = f"pr-{number}-{head_sha[:12]}"
    if (not isinstance(result.workspace_name, str)
            or result.workspace_name != expected_workspace_name
            or "/" in result.workspace_name or "\\" in result.workspace_name):
        raise PrepareAuditHandoffError("workspace name is not the deterministic pinned name")
    if result.workspace_head_sha != head_sha:
        raise PrepareAuditHandoffError("prepared workspace HEAD does not match the pinned head")
    if result.workspace_detached is not True or result.workspace_private is not True:
        raise PrepareAuditHandoffError("prepared workspace flags are not both true")
    if result.github_mutations != "none":
        raise PrepareAuditHandoffError("prepare result reports GitHub mutations")
    # A prepared result with "not-read" represents anonymous fetch mode:
    # no token existed to discard. The audit stage independently verifies the
    # deterministic workspace, mirror, detached HEAD and pinned SHAs on disk.
    if result.fetch_credential not in {"discarded-after-fetch", "not-read"}:
        raise PrepareAuditHandoffError("prepare fetch credential state is not valid for a completed fetch")
    if result.auditor_preflight != "passed" or result.reason is not None:
        raise PrepareAuditHandoffError("prepare result does not report a clean preflight")

    if (not isinstance(result.tree_sha, str) or not _HANDOFF_SHA_RE.fullmatch(result.tree_sha)
            or type(result.tree_entry_count) is not int
            or not 0 <= result.tree_entry_count <= _MAX_TREE_ENTRIES
            or type(result.tree_file_count) is not int
            or not 0 <= result.tree_file_count <= _MAX_TREE_FILES
            or type(result.tree_total_file_bytes) is not int
            or not 0 <= result.tree_total_file_bytes <= _MAX_TREE_TOTAL_BYTES
            or type(result.tree_max_file_bytes) is not int
            or not 0 <= result.tree_max_file_bytes <= _MAX_TREE_FILE_BYTES
            or type(result.tree_max_path_depth) is not int
            or not 0 <= result.tree_max_path_depth <= _MAX_TREE_PATH_DEPTH
            or result.tree_file_count > result.tree_entry_count
            or result.tree_max_file_bytes > result.tree_total_file_bytes):
        raise PrepareAuditHandoffError("prepare result tree snapshot is incomplete or inconsistent")

    workspace_path = (
        home_path / ".local" / "share" / "termoose" / "tab" / "worktrees"
        / expected_workspace_name
    )
    return PreparedPrWorktree(
        number=number,
        path=workspace_path,
        head_sha=head_sha,
        base_sha=base_sha,
        head_ref=head_ref,
        base_ref=base_ref,
    )
