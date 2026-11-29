"""Trusted, read-only static checks for TAB workspace snapshots.

This registry never executes repository code, shell commands, task scripts, hooks,
or external check programs. It parses bounded Python/JSON source only.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import tokenize
from typing import Any

from .orchestrator import ExecutionPlan, PlanningError, validate_changed_paths
from .policy import LocalPolicy
from .report import AuditReport, CheckResult, ReportError, report_from_plan, write_report
from .workspace import WorkspaceDiff, WorkspaceError, WorkspaceReceipt, inspect_workspace_changes

_MAX_SOURCE_FILE = 1 * 1024 * 1024
_MAX_SYNTAX_BYTES = 10 * 1024 * 1024
_SUPPORTED_CHECKS = {"workspace-integrity", "path-scope", "python-syntax", "json-syntax"}


class StaticCheckError(RuntimeError):
    """Trusted static checks could not safely process the workspace."""


@dataclass(frozen=True, slots=True)
class StaticCheckReceipt:
    diff: WorkspaceDiff | None
    report: AuditReport
    report_path: str | None = None


def _duplicate_json_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON key")
        value[key] = item
    return value


def _reject_json_constant(_: str) -> None:
    raise ValueError("non-standard JSON constant")


def _read_changed_file(root: Path, relative: str, expected_sha256: str,
                       *, remaining_bytes: int) -> bytes:
    parts = PurePosixPath(relative).parts
    if (not parts or PurePosixPath(relative).is_absolute()
            or any(part in {"", ".", "..", ".git"} for part in parts)):
        raise StaticCheckError("changed file path is unsafe")
    path = root.joinpath(*parts)
    try:
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
                or info.st_uid != os.getuid() or info.st_nlink != 1
                or info.st_mode & 0o077):
            raise StaticCheckError("changed file ownership, type or permissions are unsafe")
        if info.st_size > _MAX_SOURCE_FILE or info.st_size > remaining_bytes:
            raise StaticCheckError("changed source exceeds the static-check byte limit")
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(descriptor, "rb") as stream:
            before = os.fstat(stream.fileno())
            if before.st_ino != info.st_ino or before.st_dev != info.st_dev:
                raise StaticCheckError("changed file was replaced during inspection")
            payload = stream.read(_MAX_SOURCE_FILE + 1)
            after = os.fstat(stream.fileno())
    except OSError as exc:
        raise StaticCheckError("changed source file could not be read safely") from exc
    if (len(payload) > _MAX_SOURCE_FILE or len(payload) != info.st_size
            or before.st_ino != after.st_ino or before.st_dev != after.st_dev
            or before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns
            or hashlib.sha256(payload).hexdigest() != expected_sha256):
        raise StaticCheckError("changed source differs from the verified workspace snapshot")
    return payload


def _run_python_syntax(root: Path, diff: WorkspaceDiff) -> CheckResult:
    sources = [(path, digest) for path, digest in diff.changed_file_sha256 if path.endswith(".py")]
    total = 0
    try:
        for path, digest in sources:
            payload = _read_changed_file(root, path, digest, remaining_bytes=_MAX_SYNTAX_BYTES - total)
            total += len(payload)
            encoding, _ = tokenize.detect_encoding(io.BytesIO(payload).readline)
            source = payload.decode(encoding, errors="strict")
            compile(source, path, "exec", dont_inherit=True, optimize=0)
    except (StaticCheckError, SyntaxError, UnicodeError, LookupError, ValueError, RecursionError):
        return CheckResult("python-syntax", "failed", "Python syntax validation failed or exceeded its bounded input")
    return CheckResult("python-syntax", "passed", f"Python syntax checked for {len(sources)} changed file(s)")


def _run_json_syntax(root: Path, diff: WorkspaceDiff) -> CheckResult:
    sources = [(path, digest) for path, digest in diff.changed_file_sha256 if path.endswith(".json")]
    total = 0
    try:
        for path, digest in sources:
            payload = _read_changed_file(root, path, digest, remaining_bytes=_MAX_SYNTAX_BYTES - total)
            total += len(payload)
            json.loads(
                payload.decode("utf-8", errors="strict"),
                object_pairs_hook=_duplicate_json_pairs,
                parse_constant=_reject_json_constant,
            )
    except (StaticCheckError, UnicodeError, json.JSONDecodeError, ValueError, RecursionError):
        return CheckResult("json-syntax", "failed", "JSON syntax validation failed or exceeded its bounded input")
    return CheckResult("json-syntax", "passed", f"JSON syntax checked for {len(sources)} changed file(s)")


def run_static_checks(
    repository: str | Path,
    workspace: WorkspaceReceipt,
    *,
    plan: ExecutionPlan,
    policy: LocalPolicy,
    task: dict[str, Any],
    task_commit: str,
    persist_report: bool = False,
    max_workspace_files: int = 5000,
    max_workspace_bytes: int = 50 * 1024 * 1024,
) -> StaticCheckReceipt:
    """Run only the built-in trusted static-check registry; never execute task code."""
    if type(persist_report) is not bool:
        raise StaticCheckError("persist_report must be a boolean")
    if not isinstance(workspace, WorkspaceReceipt):
        raise StaticCheckError("a verified workspace receipt is required")
    if (type(max_workspace_files) is not int or not 1 <= max_workspace_files <= 10000
            or type(max_workspace_bytes) is not int or not 1 <= max_workspace_bytes <= 512 * 1024 * 1024):
        raise StaticCheckError("workspace limits are outside the local hard bounds")
    if (plan.policy_id != policy.policy_id
            or not isinstance(plan.task_sha256, str) or len(plan.task_sha256) != 64
            or workspace.task_id != plan.task_id):
        raise StaticCheckError("workspace, plan and current local policy do not match")
    mandatory = {"workspace-integrity", "path-scope"}
    if not mandatory.issubset(set(policy.required_checks)):
        raise StaticCheckError("local policy must require workspace-integrity and path-scope")
    if not mandatory.issubset(set(plan.approved_checks)):
        raise StaticCheckError("approved plan is missing mandatory workspace checks")

    results: dict[str, CheckResult] = {}
    diff: WorkspaceDiff | None = None
    try:
        diff = inspect_workspace_changes(
            workspace.path,
            workspace.manifest_path,
            expected_manifest_sha256=workspace.manifest_sha256,
            expected_task_id=workspace.task_id,
            expected_source_commit=workspace.source_commit,
            expected_base=workspace.expected_base,
            max_files=max_workspace_files,
            max_bytes=max_workspace_bytes,
        )
        results["workspace-integrity"] = CheckResult(
            "workspace-integrity", "passed",
            f"Workspace manifest verified; {len(diff.changed_paths)} changed path(s)",
        )
    except WorkspaceError:
        results["workspace-integrity"] = CheckResult(
            "workspace-integrity", "failed", "Workspace manifest or filesystem integrity check failed"
        )

    if diff is not None:
        try:
            validate_changed_paths(
                list(diff.changed_paths), plan=plan, policy=policy,
                task=task, task_sha256=plan.task_sha256,
            )
            results["path-scope"] = CheckResult(
                "path-scope", "passed", f"{len(diff.changed_paths)} changed path(s) satisfy local and task scope"
            )
        except PlanningError:
            results["path-scope"] = CheckResult(
                "path-scope", "failed", "Changed paths exceed the approved local/task scope or plan"
            )
    else:
        results["path-scope"] = CheckResult(
            "path-scope", "skipped", "Skipped because workspace integrity did not pass"
        )

    scope_passed = results["path-scope"].status == "passed"
    root = Path(workspace.path)
    for check_id in plan.approved_checks:
        if check_id in results:
            continue
        if check_id == "python-syntax":
            results[check_id] = (
                _run_python_syntax(root, diff) if scope_passed and diff is not None
                else CheckResult(check_id, "skipped", "Skipped because workspace integrity or scope failed")
            )
        elif check_id == "json-syntax":
            results[check_id] = (
                _run_json_syntax(root, diff) if scope_passed and diff is not None
                else CheckResult(check_id, "skipped", "Skipped because workspace integrity or scope failed")
            )
        elif check_id not in _SUPPORTED_CHECKS:
            results[check_id] = CheckResult(
                check_id, "blocked", "No trusted built-in implementation exists for this check ID"
            )
        else:
            results[check_id] = CheckResult(
                check_id, "blocked", "Check ordering or registry configuration is invalid"
            )

    ordered = tuple(results[check_id] for check_id in plan.approved_checks)
    if any(item.status == "blocked" for item in ordered):
        overall = "blocked"
    elif any(item.status == "failed" for item in ordered):
        overall = "failed"
    else:
        overall = "passed"
    base_report = report_from_plan(
        plan, task_commit=task_commit, checks=ordered,
        base_commit=workspace.source_commit,
    )
    report = replace(base_report, phase="checks", status=overall, approved_checks=ordered)
    report_path: str | None = None
    if persist_report:
        try:
            report_path = str(write_report(repository, report))
        except ReportError as exc:
            raise StaticCheckError("static-check audit report could not be persisted") from exc
    return StaticCheckReceipt(diff=diff, report=report, report_path=report_path)
