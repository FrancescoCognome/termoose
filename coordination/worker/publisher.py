"""Supervised one-shot publisher for prepared TAB tasks.

This module publishes only a single checked workspace snapshot as a new remote
task branch and one verified draft PR. It never executes task code or Goose.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tempfile
import uuid
from typing import Any

from .core import StateStore
from .git_adapter import (
    GitAdapterError,
    GitHubCliPullRequestProvider,
    GitTransport,
    PublishResultUncertainError,
    _SECRET_PATTERNS,
    _controlled_env,
)
from .lifecycle import OrchestrationError, check_prepared_task
from .orchestrator import PlanningError, plan_digest, plan_task
from .policy import LocalPolicy
from .policy_store import PolicyLoadError, load_local_policy
from .publication import PublicationGateError, build_publication_plan
from .workspace import (
    WorkspaceDiff,
    WorkspaceError,
    WorkspaceReceipt,
    inspect_workspace_changes,
)

_TASK_ID = re.compile(r"^TAB-[0-9]{8}-[0-9]{3}$")
_SHA = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_MAX_WORKSPACE_BYTES = 50 * 1024 * 1024
_MAX_FILE_BYTES = 50 * 1024 * 1024


class PublicationError(RuntimeError):
    """Publication could not proceed while preserving the TAB invariants."""


def _reload_policy(path: str | Path, repo: Path, expected: LocalPolicy) -> LocalPolicy:
    try:
        current = load_local_policy(path, repository_root=repo)
    except PolicyLoadError as exc:
        raise PublicationError("local publication policy could not be revalidated") from exc
    if current != expected or current.allow_publication is not True:
        raise PublicationError("local policy changed or publication is not explicitly enabled")
    return current


def _read_prepared_state(repo: Path, task_id: str) -> dict[str, Any]:
    git_dir = repo / ".git"
    state_dir = git_dir / "tab-state"
    path = state_dir / f"{task_id}.json"
    try:
        git_info = git_dir.lstat()
        directory_info = state_dir.lstat()
        info = path.lstat()
    except OSError as exc:
        raise PublicationError("prepared task state is unavailable") from exc
    if (not stat.S_ISDIR(git_info.st_mode) or stat.S_ISLNK(git_info.st_mode)
            or git_info.st_uid != os.getuid() or git_info.st_mode & (stat.S_IWGRP | stat.S_IWOTH)
            or not stat.S_ISDIR(directory_info.st_mode) or stat.S_ISLNK(directory_info.st_mode)
            or directory_info.st_uid != os.getuid() or directory_info.st_mode & 0o077
            or not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_size > 65536):
        raise PublicationError("prepared task state failed private-file validation")
    try:
        value = StateStore(path).read()
    except (OSError, ValueError) as exc:
        raise PublicationError("prepared task state is corrupt or unreadable") from exc
    if not isinstance(value, dict) or value.get("task_id") != task_id:
        raise PublicationError("prepared task state identity is invalid")
    if value.get("status") != "checks-passed":
        raise PublicationError("task must have a successful static-check receipt before publication")
    return value


def _git(repo: Path, *args: str, env: dict[str, str], input_bytes: bytes | None = None) -> bytes:
    try:
        kwargs = {
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "timeout": 30,
            "env": env,
            "check": False,
        }
        if input_bytes is None:
            kwargs["stdin"] = subprocess.DEVNULL
        else:
            kwargs["input"] = input_bytes
        result = subprocess.run(
            ["git", "-c", "core.hooksPath=/dev/null",
             "-c", "protocol.ext.allow=never", "-C", str(repo), *args],
            **kwargs,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise PublicationError("local snapshot Git operation was unavailable or timed out") from exc
    if result.returncode:
        raise PublicationError("local snapshot Git operation failed")
    return result.stdout


def _read_workspace_file(root: Path, relative: str, expected_sha256: str) -> tuple[bytes, bool]:
    parts = PurePosixPath(relative).parts
    if (not parts or PurePosixPath(relative).is_absolute()
            or any(part in {"", ".", "..", ".git"} for part in parts)
            or chr(92) in relative or any(ord(char) < 32 or ord(char) == 127 for char in relative)):
        raise PublicationError("workspace contains an unsafe file path")
    path = root
    try:
        for part in parts[:-1]:
            path = path / part
            directory_info = path.lstat()
            if (not stat.S_ISDIR(directory_info.st_mode) or stat.S_ISLNK(directory_info.st_mode)
                    or directory_info.st_uid != os.getuid() or directory_info.st_mode & 0o077):
                raise PublicationError("workspace parent directory is unsafe")
        path = path / parts[-1]
        info = path.lstat()
    except OSError as exc:
        raise PublicationError("workspace file is unavailable") from exc
    if (not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != os.getuid() or info.st_nlink != 1
            or info.st_mode & 0o077 or info.st_size > _MAX_FILE_BYTES):
        raise PublicationError("workspace file failed private regular-file validation")
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(descriptor, "rb") as stream:
            before = os.fstat(stream.fileno())
            if (before.st_dev != info.st_dev or before.st_ino != info.st_ino
                    or before.st_uid != os.getuid() or before.st_nlink != 1):
                raise PublicationError("workspace file changed during open")
            payload = stream.read(_MAX_FILE_BYTES + 1)
            after = os.fstat(stream.fileno())
    except OSError as exc:
        raise PublicationError("workspace file could not be read safely") from exc
    if (len(payload) > _MAX_FILE_BYTES or len(payload) != info.st_size
            or before.st_dev != after.st_dev or before.st_ino != after.st_ino
            or before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns
            or hashlib.sha256(payload).hexdigest() != expected_sha256):
        raise PublicationError("workspace file differs from the checked snapshot")
    return payload, bool(after.st_mode & 0o111)


def _create_snapshot_commit(
    transport: GitTransport,
    workspace: WorkspaceReceipt,
    diff: WorkspaceDiff,
    *,
    base_commit: str,
    task_id: str,
) -> str:
    repo = transport.repo
    git_dir = repo / ".git"
    try:
        info = git_dir.lstat()
    except OSError as exc:
        raise PublicationError("repository Git metadata is unavailable") from exc
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != os.getuid() or info.st_mode & (stat.S_IWGRP | stat.S_IWOTH)):
        raise PublicationError("repository Git metadata is not trusted")
    current = inspect_workspace_changes(
        workspace.path, workspace.manifest_path,
        expected_manifest_sha256=workspace.manifest_sha256,
        expected_task_id=task_id,
        expected_source_commit=base_commit,
        expected_base=base_commit,
        max_files=5000,
        max_bytes=_MAX_WORKSPACE_BYTES,
    )
    if current != diff or not current.changed_paths:
        raise PublicationError("workspace changed after the checked diff; rerun checks")

    descriptor, index_name = tempfile.mkstemp(prefix="tab-publish-index-", dir=git_dir)
    os.close(descriptor)
    index_path = Path(index_name)
    index_path.unlink()
    env = _controlled_env()
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_INDEX_FILE"] = str(index_path)
    try:
        _git(repo, "read-tree", base_commit, env=env)
        digest_map = dict(diff.changed_file_sha256)
        for path in diff.deleted:
            _git(repo, "update-index", "--force-remove", "--", path, env=env)
        for path in (*diff.added, *diff.modified):
            digest = digest_map.get(path)
            if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
                raise PublicationError("checked workspace diff is missing a file digest")
            payload, executable = _read_workspace_file(Path(workspace.path), path, digest)
            blob = _git(repo, "hash-object", "-w", "--stdin", env=env, input_bytes=payload).decode("ascii").strip()
            if not _SHA.fullmatch(blob):
                raise PublicationError("Git did not return a valid snapshot blob ID")
            mode = "100755" if executable else "100644"
            _git(repo, "update-index", "--add", "--cacheinfo", mode, blob, path, env=env)
        tree = _git(repo, "write-tree", env=env).decode("ascii").strip()
        if not _SHA.fullmatch(tree):
            raise PublicationError("Git did not return a valid snapshot tree ID")
        commit = _git(
            repo, "-c", "user.name=TAB Worker",
            "-c", "user.email=tab-worker@localhost",
            "commit-tree", tree, "-p", base_commit, "-m", f"TAB snapshot {task_id}",
            env=env,
        ).decode("ascii").strip()
        if not _SHA.fullmatch(commit):
            raise PublicationError("Git did not return a valid snapshot commit ID")
        parents = _git(repo, "rev-list", "--parents", "-n", "1", commit, env=env).decode("ascii").strip().split()
        if parents != [commit, base_commit]:
            raise PublicationError("snapshot commit is not a single child of the approved base")
        raw_paths = _git(
            repo, "diff", "--name-only", "-z", f"{base_commit}...{commit}", "--", env=env
        )
        committed_paths = [item.decode("utf-8", "strict") for item in raw_paths.split(bytes([0])) if item]
        if committed_paths != list(diff.changed_paths):
            raise PublicationError("snapshot commit paths differ from the checked workspace diff")
        binary_diff = _git(
            repo, "diff", "--no-ext-diff", "--binary",
            f"{base_commit}...{commit}", "--", env=env,
        )
        if any(pattern.search(binary_diff) for pattern in _SECRET_PATTERNS):
            raise PublicationError("secret pattern detected in snapshot commit")
        return commit
    finally:
        for candidate in (index_path, Path(str(index_path) + ".lock")):
            try:
                candidate.unlink()
            except FileNotFoundError:
                pass


def _write_publication_report(repo: Path, value: dict[str, Any], phase: str) -> str:
    git_dir = repo / ".git"
    directory = git_dir / "tab-publications"
    try:
        directory.mkdir(mode=0o700, exist_ok=True)
        info = directory.lstat()
    except OSError as exc:
        raise PublicationError("private publication-report directory is unavailable") from exc
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise PublicationError("publication-report directory must be private and user-owned")
    payload = (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + chr(10)).encode("utf-8")
    if len(payload) > 65536:
        raise PublicationError("publication report exceeds 64 KiB")
    destination = directory / f"{value['task_id']}.{value['report_id']}.{phase}.json"
    try:
        descriptor = os.open(
            destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600
        )
    except OSError as exc:
        raise PublicationError("append-only publication report could not be created") from exc
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError as exc:
        try:
            destination.unlink()
        except OSError:
            pass
        raise PublicationError("publication report write failed") from exc
    return str(destination)


def _report_value(
    *, report_id: str, task_id: str, status: str, policy: LocalPolicy,
    task_sha256: str, task_commit: str, plan_sha256: str, base_ref: str,
    base_commit: str, branch: str, commit_sha: str, changed_paths: tuple[str, ...],
    check_report_id: str, check_report_sha256: str, pr_url: str | None,
) -> dict[str, Any]:
    return {
        "schema": "TAB-publication-report-v1",
        "report_id": report_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "task_id": task_id,
        "status": status,
        "policy_id": policy.policy_id,
        "task_sha256": task_sha256,
        "task_commit": task_commit,
        "plan_sha256": plan_sha256,
        "base_ref": base_ref,
        "base_commit": base_commit,
        "branch": branch,
        "commit_sha": commit_sha,
        "changed_paths": list(changed_paths),
        "check_report_id": check_report_id,
        "check_report_sha256": check_report_sha256,
        "pull_request_url": pr_url,
        "commit_created": True,
        "push_performed": (
            None if status == "branch-publish-uncertain"
            else status in {"branch-published", "draft-pr-created", "branch-published-pr-uncertain", "branch-published-pr-blocked"}
        ),
        "pull_request_created": (
            None if status == "branch-published-pr-uncertain"
            else status == "draft-pr-created"
        ),
        "execution": "not-performed",
        "goose": "not-invoked",
        "polling": "not-started",
    }


def publish_prepared_task(
    transport: GitTransport,
    *,
    policy: LocalPolicy,
    policy_path: str | Path,
    task_id: str,
    task_ref: str = "main",
    pr_provider: Any | None = None,
    required_base_ref: str | None = None,
) -> dict[str, Any]:
    """Publish one already-prepared task after explicit local-policy authorization."""
    if not isinstance(task_id, str) or not _TASK_ID.fullmatch(task_id):
        raise PublicationError("invalid task ID")
    if policy.allow_publication is not True:
        raise PublicationError("publication is disabled by LocalPolicy (allow_publication=false)")
    _reload_policy(policy_path, transport.repo, policy)
    state = _read_prepared_state(transport.repo, task_id)
    if state.get("policy_id") != policy.policy_id:
        raise PublicationError("prepared task belongs to a different local policy")
    execution_status = state.get("goose_execution_status")
    if policy.allow_goose_execution is True and execution_status is None:
        raise PublicationError("Goose execution is enabled by policy but no successful execution receipt exists")
    if execution_status is not None and (
        execution_status != "completed"
        or state.get("goose_post_checks_status") != "passed"
        or not isinstance(state.get("goose_execution_receipt"), dict)
        or state["goose_execution_receipt"].get("exit_code") != 0
    ):
        raise PublicationError("Goose execution or post-execution checks failed; manual recovery is required before publication")
    for key in ("task_sha256", "plan_sha256", "workspace_manifest_sha256"):
        if not isinstance(state.get(key), str) or not _SHA256.fullmatch(state[key]):
            raise PublicationError("prepared task state contains an invalid digest")
    for key in ("task_commit", "base_commit"):
        if not isinstance(state.get(key), str) or not _SHA.fullmatch(state[key]):
            raise PublicationError("prepared task state contains an invalid commit SHA")
    if state.get("workspace_prepared") is not True:
        raise PublicationError("prepared workspace receipt is missing")
    if (not isinstance(state.get("workspace_path"), str)
            or not isinstance(state.get("workspace_manifest_path"), str)
            or type(state.get("workspace_file_count")) is not int
            or type(state.get("workspace_total_bytes")) is not int
            or state["workspace_file_count"] < 1
            or state["workspace_total_bytes"] < 0):
        raise PublicationError("prepared workspace metadata is incomplete")

    checked = check_prepared_task(transport, policy=policy, task_id=task_id, task_ref=task_ref)
    if checked.report.status != "passed" or checked.diff is None:
        raise PublicationError("fresh static checks did not pass; no publication attempted")
    items = [item for item in transport.fetch_tasks(task_ref) if item.task["task_id"] == task_id]
    if (len(items) != 1 or items[0].sha256 != state["task_sha256"]
            or items[0].commit != state["task_commit"]
            or checked.report.task_sha256 != state["task_sha256"]
            or checked.report.task_commit != state["task_commit"]):
        raise PublicationError("task inbox commit or digest changed after checks")
    item = items[0]
    try:
        plan = plan_task(item.task, task_sha256=item.sha256, policy=policy)
    except PlanningError as exc:
        raise PublicationError("task is no longer permitted by the local policy") from exc
    if plan_digest(plan) != state["plan_sha256"]:
        raise PublicationError("prepared plan no longer matches the task and local policy")
    if checked.report.base_commit != state["base_commit"] or plan.base_ref != state.get("base_ref"):
        raise PublicationError("checked report base differs from the prepared base")
    if transport.fetch_commit(plan.base_ref) != state["base_commit"]:
        raise PublicationError("approved base ref moved after preparation; re-prepare the task")

    workspace = WorkspaceReceipt(
        task_id=task_id,
        source_commit=state["base_commit"],
        expected_base=state["base_commit"],
        path=state["workspace_path"],
        file_count=state["workspace_file_count"],
        total_bytes=state["workspace_total_bytes"],
        manifest_path=state["workspace_manifest_path"],
        manifest_sha256=state["workspace_manifest_sha256"],
    )
    try:
        candidate = build_publication_plan(
            task=item.task, plan=plan, policy=policy, checks=checked,
            expected_base_commit=state["base_commit"],
        )
    except (PublicationGateError, PlanningError) as exc:
        raise PublicationError("publication preflight failed closed") from exc

    if required_base_ref is not None:
        if (not isinstance(required_base_ref, str)
                or not re.fullmatch(r"[A-Za-z0-9._/-]{1,120}", required_base_ref)
                or required_base_ref.startswith("-") or ".." in required_base_ref):
            raise PublicationError("required publication base ref is invalid")
        if candidate.base_ref != required_base_ref:
            raise PublicationError("prepared task base ref differs from the required publication base")

    provider = pr_provider or GitHubCliPullRequestProvider(transport.repo)
    if not hasattr(provider, "ensure_no_existing") or not hasattr(provider, "create_draft_verified"):
        raise PublicationError("PR provider does not implement duplicate preflight and verified draft creation")
    provider.ensure_no_existing(candidate.candidate_branch)
    _reload_policy(policy_path, transport.repo, policy)
    if transport._git("status", "--porcelain", "--untracked-files=all").stdout:
        raise PublicationError("dedicated checkout is dirty; publication refused")

    commit_sha = _create_snapshot_commit(
        transport, workspace, checked.diff,
        base_commit=state["base_commit"], task_id=task_id,
    )
    latest_items = [entry for entry in transport.fetch_tasks(task_ref) if entry.task["task_id"] == task_id]
    if (len(latest_items) != 1 or latest_items[0].sha256 != state["task_sha256"]
            or latest_items[0].commit != state["task_commit"]):
        raise PublicationError("task changed while the snapshot commit was prepared")
    if transport.fetch_commit(plan.base_ref) != state["base_commit"]:
        raise PublicationError("approved base ref moved before publication")
    _reload_policy(policy_path, transport.repo, policy)

    report_id = uuid.uuid4().hex
    common = {
        "report_id": report_id,
        "task_id": task_id,
        "policy": policy,
        "task_sha256": state["task_sha256"],
        "task_commit": state["task_commit"],
        "plan_sha256": state["plan_sha256"],
        "base_ref": plan.base_ref,
        "base_commit": state["base_commit"],
        "branch": candidate.candidate_branch,
        "commit_sha": commit_sha,
        "changed_paths": candidate.changed_paths,
        "check_report_id": checked.report.report_id,
        "check_report_sha256": candidate.check_report_sha256,
    }
    intent = _report_value(status="publication-intent", pr_url=None, **common)
    intent_path = _write_publication_report(transport.repo, intent, "intent")

    try:
        _reload_policy(policy_path, transport.repo, policy)
        transport.push_snapshot_commit(candidate.candidate_branch, state["base_commit"], commit_sha)
    except PublishResultUncertainError as exc:
        uncertain = _report_value(status="branch-publish-uncertain", pr_url=None, **common)
        try:
            _write_publication_report(transport.repo, uncertain, "uncertain")
        except PublicationError:
            pass
        raise PublicationError("branch push outcome is uncertain; do not retry, inspect the remote manually") from exc
    except GitAdapterError:
        blocked = _report_value(status="publication-blocked-before-push", pr_url=None, **common)
        _write_publication_report(transport.repo, blocked, "blocked")
        raise

    branch_report = _report_value(status="branch-published", pr_url=None, **common)
    branch_report_path = _write_publication_report(transport.repo, branch_report, "branch")
    try:
        _reload_policy(policy_path, transport.repo, policy)
        safe_title = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", item.task["title"])).strip()[:120]
        title = f"TAB {task_id}: {safe_title}"[:200]
        body = (
            f"## TAB task\n\n- Task: `{task_id}`\n- Input SHA-256: `{state['task_sha256']}`\n"
            f"- Inbox commit: `{state['task_commit']}`\n- Local policy: `{policy.policy_id}`\n"
            f"- Base: `{plan.base_ref}` at `{state['base_commit']}`\n"
            f"- Snapshot commit: `{commit_sha}`\n- Check report: `{checked.report.report_id}` "
            f"(SHA-256 `{candidate.check_report_sha256}`)\n\n"
            "## Changed paths\n\n" + "\n".join(f"- `{path}`" for path in candidate.changed_paths)
            + "\n\n## Execution and safety\n\n"
            "- Trusted static checks were rerun immediately before publication.\n"
            "- No task code was executed; Goose was not invoked.\n"
            "- No Termux/Android runtime, service, process, model, credential or personal data was changed.\n"
            "- This is a draft PR only; no merge or deployment was performed.\n"
        )
        pr_url = provider.create_draft_verified(
            candidate.candidate_branch, plan.base_ref, title, body
        )
    except PublicationError as exc:
        blocked = _report_value(status="branch-published-pr-blocked", pr_url=None, **common)
        try:
            _write_publication_report(transport.repo, blocked, "pr-blocked")
        except PublicationError:
            pass
        raise PublicationError("branch is published but the local policy gate blocked PR creation; manual recovery required") from exc
    except Exception as exc:
        uncertain = _report_value(status="branch-published-pr-uncertain", pr_url=None, **common)
        try:
            _write_publication_report(transport.repo, uncertain, "pr-uncertain")
        except PublicationError:
            pass
        raise PublicationError("branch is published but PR creation/read-back is uncertain; do not retry automatically") from exc

    final_report = _report_value(status="draft-pr-created", pr_url=pr_url, **common)
    final_path = _write_publication_report(transport.repo, final_report, "complete")
    return {
        "status": "published",
        "task_id": task_id,
        "branch": candidate.candidate_branch,
        "base_ref": candidate.base_ref,
        "base_commit": state["base_commit"],
        "commit_sha": commit_sha,
        "changed_paths": list(candidate.changed_paths),
        "pull_request_url": pr_url,
        "publication_report_paths": [intent_path, branch_report_path, final_path],
        "execution": "not-performed",
        "goose": "not-invoked",
        "polling": "not-started",
        "publication": "draft-pr-created",
    }
