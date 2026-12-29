"""Explicit bounded prepare_audit stage for one caller-pinned pull request.

`tab.pr.prepare_audit.v1` prepares a private, bounded, detached local workspace
from the exact commit already verified for a single explicitly selected pull
request. It performs GitHub GETs and bounded private local writes. "Read-only"
means no GitHub mutation and no PR-controlled code execution; workspace creation
is an explicit local write. It is a manually invokable seam for a future consumer,
NOT a dispatcher, grant, authorization, publisher or runtime consumer.

Boundary properties, all delegated to existing components:

- Identity: the existing chain `snapshot_pinned_pr()` -> `get_pinned_pr()` ->
  `parse_pinned_pull_request()` verifies numeric repository ID, repository
  name, PR number, base/head refs and SHAs before anything else. The stage
  re-checks the returned snapshot and the prepared workspace against the same
  explicit selection; there is no second identity path.
- GitHub access: GET only (`get_pinned_pr`, `get_tree_snapshot`); the stage
  performs no POST/PATCH/DELETE and requires a client carrying no credentials.
- Tree budgets: the bounded recursive tree snapshot (entries, files, bytes,
  path depth, symlink/submode rejection) is acquired through the existing
  client/parser before the fetch, and re-verified by the worktree manager
  after materialization.
- Local prerequisites: the trusted Git pin (`load_trusted_git_config`) and the
  trusted auditor doctor must pass. The self-test profile is `full` (including the
  private report-store round-trip) when `report_store_required=True`, and `audit-only`
  (without report-store access) when it is explicitly `False`. The selected preflight
  must pass before any credential is read.
- READ token: read only after all preflights pass, passed only to the worktree
  manager for the trusted fetch, never to the client, the auditor, child
  processes other than the fetch, output or the workspace; discarded on every
  path. The workspace never stores credentials. The result receipt declares a
  completed fetch only when the bounded fetch pipeline provably returned and
  stays neutral about the fetch otherwise.
- Workspace: private, detached on the exact head SHA, budget-checked
  (fetch, object database, disk reserve, materialization) by the existing
  `PrWorktreeManager`; no PR code, hook, test, build or script is executed.
- Concurrency: standalone calls acquire the HOME invocation lock. A trusted
  coordinator may pass an active lease from pr_cluster_session_lock() so
  prepare and the following audit share one lock without nested flock calls.
  The lease is process/thread-bound, not distributed; single-session policy
  still applies across devices.

The returned result is minimal and sanitized: no credentials, no absolute
local paths and no device data; the workspace is identified by its
deterministic name only, so receipt outcomes can be derived later without
publishing local details. Residual limits are unchanged: same-UID processes
are not isolated, there is no OS sandbox and no egress firewall.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Any, Callable, Protocol

from .pr_audit import AuditorPreflightResult, PrAuditError, PrAuditResult, run_trusted_auditor_preflight
from .pr_cluster_lock import PrClusterLockLease, pr_cluster_session_lock, use_pr_cluster_lock_lease
from .pr_cluster_snapshot import snapshot_pinned_pr
from .pr_queue import PrQueueError, PrTreeSnapshot, ReadyPullRequest, read_dedicated_token
from .pr_worktree import PrWorktreeError, PrWorktreeManager, _safe_ref
from .trusted_git import TrustedGit, load_trusted_git_config


OPERATION_ID = "tab.pr.prepare_audit.v1"
PREPARE_AUDIT_SCHEMA = "TAB-pr-prepare-audit-v1"

_OWNER_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_MAX_TREE_ENTRIES = 10000
_MAX_TREE_FILES = 5000
_MAX_TREE_FILE_BYTES = 5 * 1024 * 1024
_MAX_TREE_TOTAL_BYTES = 50 * 1024 * 1024
_MAX_TREE_PATH_DEPTH = 32
_MAX_REASON_CHARS = 300
# Fixed local head-branch allowlist; `hardening/*` stays excluded pending
# decision O1 and must not be widened here.
_ALLOWED_HEAD_PREFIXES: tuple[str, ...] = ("feat/", "feature/", "fix/", "docs/", "chore/", "agent/goose/")
_TASK_PUBLISHER_BRANCH_RE = re.compile(r"^agent/goose/TAB-[0-9]{8}-[0-9]{3}$")


class PrepareAuditStageError(RuntimeError):
    """The prepare_audit stage blocked on an explicit local precondition."""


class PrepareAuditClient(Protocol):
    """GET-only GitHub seam reused by the stage; never receives credentials."""

    def get_pinned_pr(
        self,
        *,
        number: int,
        repository_id: int,
        expected_base_sha: str,
        expected_head_sha: str,
        allowed_base_refs: tuple[str, ...] = ("main",),
    ) -> ReadyPullRequest: ...

    def get_tree_snapshot(self, *, commit_sha: str) -> PrTreeSnapshot: ...


@dataclass(frozen=True, slots=True)
class PrepareAuditResult:
    """Minimal sanitized outcome; no credentials, absolute paths or device data."""

    schema: str
    operation_id: str
    status: str
    repository: str | None
    repository_id: int | None
    pull_request_number: int | None
    base_ref: str | None
    base_sha: str | None
    head_ref: str | None
    head_sha: str | None
    tree_sha: str | None
    tree_entry_count: int | None
    tree_file_count: int | None
    tree_total_file_bytes: int | None
    tree_max_file_bytes: int | None
    tree_max_path_depth: int | None
    auditor_preflight: str
    workspace_name: str | None
    workspace_head_sha: str | None
    workspace_detached: bool
    workspace_private: bool
    github_mutations: str
    # Receipt states: "not-read" (token never read; with status "prepared",
    # the completed fetch was anonymous), "discarded" (token was read and
    # destroyed, but a completed fetch is not proven) and
    # "discarded-after-fetch" (the bounded fetch pipeline provably completed).
    fetch_credential: str
    reason: str | None


def _bounded_reason(exc: BaseException) -> str:
    """Sanitized, bounded reason; never echoes filesystem paths or credentials."""
    if isinstance(exc, (PrQueueError, PrWorktreeError, PrAuditError, PrepareAuditStageError)):
        text = str(exc).strip()
    else:
        text = ""
    if not text:
        text = "prepare_audit blocked on an unexpected local error"
    return text[:_MAX_REASON_CHARS]


def _is_passed_auditor_preflight(
    value: Any, *, report_store_required: bool = True
) -> bool:
    """Require doctor plus the self-test profile selected by trusted local policy."""
    if (type(report_store_required) is not bool
            or not isinstance(value, AuditorPreflightResult)
            or value.status != "passed"):
        return False
    self_test_profile = "full" if report_store_required else "audit-only"
    expected = (
        (value.doctor, "TAB-auditor-doctor-v1", "audit-only"),
        (value.self_test, "TAB-auditor-self-test-v1", self_test_profile),
    )
    for result, schema, profile in expected:
        if (not isinstance(result, PrAuditResult)
                or result.status != "completed"
                or result.exit_code != 0
                or not isinstance(result.report, dict)
                or result.report.get("schema") != schema
                or result.report.get("profile") != profile
                or result.report.get("status") != "passed"):
            return False
    return True

def _validate_explicit_selection(
    *,
    home: str | Path,
    owner: str,
    repo: str,
    repository_id: int,
    number: int,
    expected_base_sha: str,
    expected_head_sha: str,
    allowed_base_refs: tuple[str, ...],
    trusted_auditor_root: str | Path | None,
    token_file: str | Path | None,
    git_timeout_seconds: int,
    audit_timeout_seconds: int,
) -> Path:
    home_path = Path(home).expanduser()
    if not home_path.is_absolute():
        raise PrepareAuditStageError("HOME must be absolute")
    if (not isinstance(owner, str) or not _OWNER_RE.fullmatch(owner)
            or not isinstance(repo, str) or not _REPO_RE.fullmatch(repo)):
        raise PrepareAuditStageError("invalid repository selector")
    if type(repository_id) is not int or repository_id < 1:
        raise PrepareAuditStageError("numeric repository ID is invalid")
    if type(number) is not int or number < 1:
        raise PrepareAuditStageError("pull request number is invalid")
    if (not isinstance(expected_base_sha, str) or not _SHA_RE.fullmatch(expected_base_sha)
            or not isinstance(expected_head_sha, str) or not _SHA_RE.fullmatch(expected_head_sha)):
        raise PrepareAuditStageError("expected base/head SHA must be complete lowercase Git SHAs")
    if (not isinstance(allowed_base_refs, tuple) or not allowed_base_refs
            or any(not _safe_ref(item) for item in allowed_base_refs)):
        raise PrepareAuditStageError("allowed_base_refs must be a non-empty tuple of safe refs")
    if trusted_auditor_root is not None and not Path(trusted_auditor_root).is_absolute():
        raise PrepareAuditStageError("trusted auditor root must be an absolute path")
    if token_file is not None and not Path(token_file).expanduser().is_absolute():
        raise PrepareAuditStageError("token file must be an absolute path")
    if type(git_timeout_seconds) is not int or not 1 <= git_timeout_seconds <= 60:
        raise PrepareAuditStageError("git_timeout_seconds must be in 1..60")
    if type(audit_timeout_seconds) is not int or not 1 <= audit_timeout_seconds <= 600:
        raise PrepareAuditStageError("audit_timeout_seconds must be in 1..600")
    return home_path


def _verify_snapshot_matches_selection(
    candidate: ReadyPullRequest,
    *,
    number: int,
    expected_base_sha: str,
    expected_head_sha: str,
    allowed_base_refs: tuple[str, ...],
) -> None:
    if candidate.number != number:
        raise PrepareAuditStageError("pinned PR snapshot reports a different pull request number")
    if candidate.base_sha != expected_base_sha or candidate.head_sha != expected_head_sha:
        raise PrepareAuditStageError("pinned PR snapshot base/head SHA does not match the explicit selection")
    if candidate.base_ref not in allowed_base_refs:
        raise PrepareAuditStageError("pinned PR snapshot base ref is not allowlisted")
    if candidate.head_ref in {"main", "master"}:
        raise PrepareAuditStageError("protected branch cannot be used as PR head")
    if not any(candidate.head_ref.startswith(prefix) for prefix in _ALLOWED_HEAD_PREFIXES):
        raise PrepareAuditStageError("pinned PR snapshot head branch is not allowlisted")
    if (candidate.head_ref.startswith("agent/goose/")
            and not _TASK_PUBLISHER_BRANCH_RE.fullmatch(candidate.head_ref)):
        raise PrepareAuditStageError("task-publisher branch does not match the fixed task ID format")


def _verify_tree_snapshot(
    tree_snapshot: PrTreeSnapshot,
    *,
    expected_head_sha: str,
) -> None:
    if not isinstance(tree_snapshot, PrTreeSnapshot):
        raise PrepareAuditStageError("tree snapshot has an invalid type")
    if tree_snapshot.commit_sha != expected_head_sha:
        raise PrepareAuditStageError("tree snapshot does not describe the pinned head commit")
    if not isinstance(tree_snapshot.tree_sha, str) or not _SHA_RE.fullmatch(tree_snapshot.tree_sha):
        raise PrepareAuditStageError("tree snapshot tree SHA is invalid")
    if (type(tree_snapshot.entry_count) is not int
            or not 0 <= tree_snapshot.entry_count <= _MAX_TREE_ENTRIES
            or type(tree_snapshot.file_count) is not int
            or not 0 <= tree_snapshot.file_count <= _MAX_TREE_FILES
            or type(tree_snapshot.total_file_bytes) is not int
            or not 0 <= tree_snapshot.total_file_bytes <= _MAX_TREE_TOTAL_BYTES
            or type(tree_snapshot.max_file_bytes) is not int
            or not 0 <= tree_snapshot.max_file_bytes <= _MAX_TREE_FILE_BYTES
            or type(tree_snapshot.max_path_depth) is not int
            or not 0 <= tree_snapshot.max_path_depth <= _MAX_TREE_PATH_DEPTH
            or tree_snapshot.file_count > tree_snapshot.entry_count
            or tree_snapshot.max_file_bytes > tree_snapshot.total_file_bytes):
        raise PrepareAuditStageError("tree snapshot exceeds its local budget")


def _echo_str(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _echo_int(value: Any) -> int | None:
    return value if type(value) is int else None



@dataclass(frozen=True, slots=True)
class PinnedPrPreflightResult:
    """In-process handoff from side-effect-bounded preflight to materialization.

    Internal objects are deliberately excluded from repr: TrustedGit contains
    a local executable path and the result is not a public receipt.
    """

    schema: str
    operation_id: str
    status: str
    repository: str | None
    repository_id: int | None
    pull_request_number: int | None
    base_ref: str | None
    base_sha: str | None
    head_ref: str | None
    head_sha: str | None
    auditor_preflight: str
    reason: str | None
    candidate: ReadyPullRequest | None = field(default=None, repr=False)
    tree_snapshot: PrTreeSnapshot | None = field(default=None, repr=False)
    trusted_git: TrustedGit | None = field(default=None, repr=False)
    auditor_preflight_result: AuditorPreflightResult | None = field(default=None, repr=False)
    home_path: Path | None = field(default=None, repr=False)


def _preflight_result(
    *,
    status: str,
    repository: str | None,
    repository_id: int | None,
    number: int | None,
    base_ref: str | None,
    base_sha: str | None,
    head_ref: str | None,
    head_sha: str | None,
    auditor_preflight: str = "not-run",
    reason: str | None = None,
    candidate: ReadyPullRequest | None = None,
    tree_snapshot: PrTreeSnapshot | None = None,
    trusted_git: TrustedGit | None = None,
    auditor_preflight_result: AuditorPreflightResult | None = None,
    home_path: Path | None = None,
) -> PinnedPrPreflightResult:
    return PinnedPrPreflightResult(
        schema="TAB-pr-pinned-preflight-v1",
        operation_id=OPERATION_ID,
        status=status,
        repository=repository,
        repository_id=repository_id,
        pull_request_number=number,
        base_ref=base_ref,
        base_sha=base_sha,
        head_ref=head_ref,
        head_sha=head_sha,
        auditor_preflight=auditor_preflight,
        reason=reason,
        candidate=candidate,
        tree_snapshot=tree_snapshot,
        trusted_git=trusted_git,
        auditor_preflight_result=auditor_preflight_result,
        home_path=home_path,
    )


def preflight_pinned_request(
    *,
    client: PrepareAuditClient,
    home: str | Path,
    owner: str,
    repo: str,
    repository_id: int,
    number: int,
    expected_base_sha: str,
    expected_head_sha: str,
    allowed_base_refs: tuple[str, ...] = ("main",),
    trusted_auditor_root: str | Path,
    git_timeout_seconds: int = 30,
    audit_timeout_seconds: int = 300,
    report_store_required: bool = True,
    trusted_git_loader: Callable[[str | Path], TrustedGit] = load_trusted_git_config,
    auditor_preflight_runner: Callable[..., AuditorPreflightResult] = run_trusted_auditor_preflight,
    invocation_lock: Callable[[Path], Any] = pr_cluster_session_lock,
    lock_lease: PrClusterLockLease | None = None,
) -> PinnedPrPreflightResult:
    """Verify one pinned PR and local prerequisites without reading a token,
    fetching Git objects or creating a PR workspace.

    A caller composing later stages must pass the same active HOME lease to
    every stage. A standalone call obtains a lease for this preflight only.
    """
    repository = f"{owner}/{repo}" if (
        isinstance(owner, str) and isinstance(repo, str)) else None
    candidate: ReadyPullRequest | None = None
    tree_snapshot: PrTreeSnapshot | None = None
    home_path: Path | None = None
    preflight_status = "not-run"
    try:
        if type(report_store_required) is not bool:
            raise PrepareAuditStageError("report persistence selection is invalid")
        home_path = _validate_explicit_selection(
            home=home, owner=owner, repo=repo, repository_id=repository_id,
            number=number, expected_base_sha=expected_base_sha,
            expected_head_sha=expected_head_sha,
            allowed_base_refs=allowed_base_refs,
            trusted_auditor_root=trusted_auditor_root, token_file=None,
            git_timeout_seconds=git_timeout_seconds,
            audit_timeout_seconds=audit_timeout_seconds,
        )
        if getattr(client, "token", None) is not None:
            raise PrepareAuditStageError(
                "preflight requires an anonymous read-only GitHub client"
            )
        lock_context = (
            invocation_lock(home_path)
            if lock_lease is None
            else use_pr_cluster_lock_lease(lock_lease, home_path)
        )
        with lock_context:
            candidate = snapshot_pinned_pr(
                client=client,
                number=number,
                repository_id=repository_id,
                expected_base_sha=expected_base_sha,
                expected_head_sha=expected_head_sha,
                allowed_base_refs=allowed_base_refs,
            )
            _verify_snapshot_matches_selection(
                candidate, number=number,
                expected_base_sha=expected_base_sha,
                expected_head_sha=expected_head_sha,
                allowed_base_refs=allowed_base_refs,
            )
            acquired_tree = client.get_tree_snapshot(commit_sha=candidate.head_sha)
            _verify_tree_snapshot(acquired_tree, expected_head_sha=expected_head_sha)
            tree_snapshot = acquired_tree
            trusted_git = trusted_git_loader(home_path)
            if not isinstance(trusted_git, TrustedGit):
                raise PrepareAuditStageError("trusted Git loader returned an invalid pin")
            if (not Path(trusted_git.executable).is_absolute()
                    or not re.fullmatch(r"[0-9a-f]{64}", trusted_git.sha256)
                    or not isinstance(trusted_git.version, str)):
                raise PrepareAuditStageError("trusted Git pin metadata is invalid")
            preflight = auditor_preflight_runner(
                trusted_auditor_root=trusted_auditor_root,
                git_executable=trusted_git.executable,
                timeout_seconds=audit_timeout_seconds,
                report_store_required=report_store_required,
            )
            preflight_status = (
                preflight.status if isinstance(preflight, AuditorPreflightResult)
                and preflight.status in {"passed", "blocked"} else "blocked"
            )
            if not _is_passed_auditor_preflight(
                preflight, report_store_required=report_store_required
            ):
                preflight_status = "blocked"
                selected_profile = "full report-store" if report_store_required else "audit-only"
                raise PrepareAuditStageError(
                    f"trusted auditor doctor and {selected_profile} self-test preflight did not pass"
                )
            return _preflight_result(
                status="passed", repository=repository,
                repository_id=repository_id, number=number,
                base_ref=candidate.base_ref, base_sha=candidate.base_sha,
                head_ref=candidate.head_ref, head_sha=candidate.head_sha,
                auditor_preflight="passed", candidate=candidate,
                tree_snapshot=tree_snapshot, trusted_git=trusted_git,
                auditor_preflight_result=preflight,
                home_path=home_path,
            )
    except Exception as exc:
        return _preflight_result(
            status="blocked", repository=repository,
            repository_id=_echo_int(repository_id), number=_echo_int(number),
            base_ref=_echo_str(candidate.base_ref) if candidate is not None else None,
            base_sha=_echo_str(candidate.base_sha) if candidate is not None else _echo_str(expected_base_sha),
            head_ref=_echo_str(candidate.head_ref) if candidate is not None else None,
            head_sha=_echo_str(candidate.head_sha) if candidate is not None else _echo_str(expected_head_sha),
            auditor_preflight=preflight_status, reason=_bounded_reason(exc),
            candidate=candidate, tree_snapshot=tree_snapshot,
            home_path=home_path,
        )


def _blocked_materialization(
    preflight: PinnedPrPreflightResult | None,
    *,
    owner: str,
    repo: str,
    repository_id: int,
    number: int,
    expected_base_sha: str,
    expected_head_sha: str,
    reason: str,
    token_was_read: bool = False,
    fetch_completed: bool = False,
) -> PrepareAuditResult:
    valid = isinstance(preflight, PinnedPrPreflightResult)
    tree = (
        preflight.tree_snapshot
        if valid and isinstance(preflight.tree_snapshot, PrTreeSnapshot)
        else None
    )
    return PrepareAuditResult(
        schema=PREPARE_AUDIT_SCHEMA,
        operation_id=OPERATION_ID,
        status="blocked",
        repository=f"{owner}/{repo}",
        repository_id=repository_id,
        pull_request_number=number,
        base_ref=_echo_str(preflight.base_ref) if valid else None,
        base_sha=_echo_str(preflight.base_sha) if valid else expected_base_sha,
        head_ref=_echo_str(preflight.head_ref) if valid else None,
        head_sha=_echo_str(preflight.head_sha) if valid else expected_head_sha,
        tree_sha=_echo_str(tree.tree_sha) if tree is not None else None,
        tree_entry_count=_echo_int(tree.entry_count) if tree is not None else None,
        tree_file_count=_echo_int(tree.file_count) if tree is not None else None,
        tree_total_file_bytes=_echo_int(tree.total_file_bytes) if tree is not None else None,
        tree_max_file_bytes=_echo_int(tree.max_file_bytes) if tree is not None else None,
        tree_max_path_depth=_echo_int(tree.max_path_depth) if tree is not None else None,
        auditor_preflight=preflight.auditor_preflight if valid else "not-run",
        workspace_name=None,
        workspace_head_sha=None,
        workspace_detached=False,
        workspace_private=False,
        github_mutations="none",
        fetch_credential=(
            "discarded-after-fetch" if token_was_read and fetch_completed
            else "discarded" if token_was_read else "not-read"
        ),
        reason=reason[:_MAX_REASON_CHARS],
    )



def blocked_prepare_result_from_preflight(
    preflight: PinnedPrPreflightResult,
    *,
    owner: str,
    repo: str,
    repository_id: int,
    number: int,
    expected_base_sha: str,
    expected_head_sha: str,
) -> PrepareAuditResult:
    """Create a sanitized blocked prepare outcome without entering materialization."""
    reason = "pinned PR preflight blocked"
    return _blocked_materialization(
        preflight if isinstance(preflight, PinnedPrPreflightResult) else None,
        owner=owner,
        repo=repo,
        repository_id=repository_id,
        number=number,
        expected_base_sha=expected_base_sha,
        expected_head_sha=expected_head_sha,
        reason=reason,
    )


def materialize_prepared_workspace(
    preflight: PinnedPrPreflightResult,
    *,
    home: str | Path,
    owner: str,
    repo: str,
    repository_id: int,
    number: int,
    expected_base_sha: str,
    expected_head_sha: str,
    allowed_base_refs: tuple[str, ...] = ("main",),
    token_file: str | Path | None,
    report_store_required: bool = True,
    token_reader: Callable[[str | Path], str] = read_dedicated_token,
    git_timeout_seconds: int = 30,
    worktree_manager_factory: Callable[..., Any] = PrWorktreeManager,
    invocation_lock: Callable[[Path], Any] = pr_cluster_session_lock,
    lock_lease: PrClusterLockLease | None = None,
) -> PrepareAuditResult:
    """Fetch and create the private detached workspace from a passed preflight.

    This is the first stage allowed to create persistent PR workspace data.
    Authenticated mode reads the dedicated READ token only here; anonymous mode
    passes no credential and has no authenticated fallback. A durable claim
    belongs immediately before this function is entered, not inside preflight.
    """
    token_was_read = False
    fetch_completed = False
    manager: Any = None
    token: str | None = None
    try:
        home_path = _validate_explicit_selection(
            home=home, owner=owner, repo=repo, repository_id=repository_id,
            number=number, expected_base_sha=expected_base_sha,
            expected_head_sha=expected_head_sha,
            allowed_base_refs=allowed_base_refs,
            trusted_auditor_root=None, token_file=token_file,
            git_timeout_seconds=git_timeout_seconds,
            audit_timeout_seconds=300,
        )
        if type(report_store_required) is not bool:
            raise PrepareAuditStageError("report persistence selection is invalid")
        if (not isinstance(preflight, PinnedPrPreflightResult)
                or preflight.schema != "TAB-pr-pinned-preflight-v1"
                or preflight.operation_id != OPERATION_ID
                or preflight.status != "passed"
                or preflight.repository != f"{owner}/{repo}"
                or preflight.repository_id != repository_id
                or preflight.pull_request_number != number
                or preflight.home_path != home_path
                or preflight.base_sha != expected_base_sha
                or preflight.head_sha != expected_head_sha
                or preflight.auditor_preflight != "passed"
                or not isinstance(preflight.candidate, ReadyPullRequest)
                or not isinstance(preflight.tree_snapshot, PrTreeSnapshot)
                or not isinstance(preflight.trusted_git, TrustedGit)
                or not _is_passed_auditor_preflight(
                    preflight.auditor_preflight_result,
                    report_store_required=report_store_required,
                )):
            raise PrepareAuditStageError("pinned PR preflight result is invalid or does not match the selection")
        _verify_snapshot_matches_selection(
            preflight.candidate, number=number,
            expected_base_sha=expected_base_sha,
            expected_head_sha=expected_head_sha,
            allowed_base_refs=allowed_base_refs,
        )
        if (preflight.base_ref != preflight.candidate.base_ref
                or preflight.head_ref != preflight.candidate.head_ref
                or preflight.base_sha != preflight.candidate.base_sha
                or preflight.head_sha != preflight.candidate.head_sha):
            raise PrepareAuditStageError("preflight snapshot fields are internally inconsistent")
        _verify_tree_snapshot(preflight.tree_snapshot, expected_head_sha=expected_head_sha)
        if (not Path(preflight.trusted_git.executable).is_absolute()
                or not re.fullmatch(r"[0-9a-f]{64}", preflight.trusted_git.sha256)):
            raise PrepareAuditStageError("preflight trusted Git pin is invalid")
        lock_context = (
            invocation_lock(home_path)
            if lock_lease is None
            else use_pr_cluster_lock_lease(lock_lease, home_path)
        )
        with lock_context:
            if token_file is not None:
                token = token_reader(token_file)
                token_was_read = True
            manager = worktree_manager_factory(
                home=home_path,
                owner=owner,
                repo=repo,
                git_executable=preflight.trusted_git.executable,
                timeout_seconds=git_timeout_seconds,
                allowed_base_refs=allowed_base_refs,
                fetch_token=token,
            )
            token = None
            worktree = manager.prepare(
                number=preflight.candidate.number,
                head_ref=preflight.candidate.head_ref,
                head_sha=preflight.candidate.head_sha,
                base_ref=preflight.candidate.base_ref,
                base_sha=preflight.candidate.base_sha,
                tree_snapshot=preflight.tree_snapshot,
            )
            fetch_completed = True
            if getattr(manager, "fetch_token", None) is not None:
                raise PrepareAuditStageError(
                    "fetch credential was not discarded after workspace preparation"
                )
            if (worktree.number != number or worktree.head_sha != expected_head_sha
                    or worktree.base_sha != expected_base_sha
                    or worktree.head_ref != preflight.candidate.head_ref
                    or worktree.base_ref != preflight.candidate.base_ref):
                raise PrepareAuditStageError(
                    "prepared workspace identity does not match the pinned selection"
                )
            expected_workspace_name = f"pr-{number}-{expected_head_sha[:12]}"
            if worktree.path.name != expected_workspace_name:
                raise PrepareAuditStageError(
                    "prepared workspace name does not match the pinned pull request identity"
                )
            return PrepareAuditResult(
                schema=PREPARE_AUDIT_SCHEMA,
                operation_id=OPERATION_ID,
                status="prepared",
                repository=f"{owner}/{repo}",
                repository_id=repository_id,
                pull_request_number=number,
                base_ref=preflight.candidate.base_ref,
                base_sha=expected_base_sha,
                head_ref=preflight.candidate.head_ref,
                head_sha=expected_head_sha,
                tree_sha=preflight.tree_snapshot.tree_sha,
                tree_entry_count=preflight.tree_snapshot.entry_count,
                tree_file_count=preflight.tree_snapshot.file_count,
                tree_total_file_bytes=preflight.tree_snapshot.total_file_bytes,
                tree_max_file_bytes=preflight.tree_snapshot.max_file_bytes,
                tree_max_path_depth=preflight.tree_snapshot.max_path_depth,
                auditor_preflight="passed",
                workspace_name=worktree.path.name,
                workspace_head_sha=worktree.head_sha,
                workspace_detached=True,
                workspace_private=True,
                github_mutations="none",
                fetch_credential="discarded-after-fetch" if token_was_read else "not-read",
                reason=None,
            )
    except Exception as exc:
        return _blocked_materialization(
            preflight if isinstance(preflight, PinnedPrPreflightResult) else None,
            owner=owner, repo=repo, repository_id=repository_id, number=number,
            expected_base_sha=expected_base_sha, expected_head_sha=expected_head_sha,
            reason=_bounded_reason(exc), token_was_read=token_was_read,
            fetch_completed=fetch_completed,
        )
    finally:
        token = None
        if manager is not None:
            try:
                manager.fetch_token = None
            except (AttributeError, TypeError):
                pass


def prepare_audit_workspace(
    *,
    client: PrepareAuditClient,
    home: str | Path,
    owner: str,
    repo: str,
    repository_id: int,
    number: int,
    expected_base_sha: str,
    expected_head_sha: str,
    allowed_base_refs: tuple[str, ...] = ("main",),
    trusted_auditor_root: str | Path,
    token_file: str | Path | None,
    token_reader: Callable[[str | Path], str] = read_dedicated_token,
    git_timeout_seconds: int = 30,
    audit_timeout_seconds: int = 300,
    report_store_required: bool = True,
    trusted_git_loader: Callable[[str | Path], TrustedGit] = load_trusted_git_config,
    auditor_preflight_runner: Callable[..., AuditorPreflightResult] = run_trusted_auditor_preflight,
    worktree_manager_factory: Callable[..., Any] = PrWorktreeManager,
    invocation_lock: Callable[[Path], Any] = pr_cluster_session_lock,
    lock_lease: PrClusterLockLease | None = None,
) -> PrepareAuditResult:
    """Compatibility wrapper: preflight then materialize under one HOME lease."""
    repository = f"{owner}/{repo}" if (
        isinstance(owner, str) and isinstance(repo, str)) else None
    try:
        home_path = _validate_explicit_selection(
            home=home, owner=owner, repo=repo, repository_id=repository_id,
            number=number, expected_base_sha=expected_base_sha,
            expected_head_sha=expected_head_sha,
            allowed_base_refs=allowed_base_refs,
            trusted_auditor_root=trusted_auditor_root, token_file=token_file,
            git_timeout_seconds=git_timeout_seconds,
            audit_timeout_seconds=audit_timeout_seconds,
        )
        if getattr(client, "token", None) is not None:
            raise PrepareAuditStageError(
                "prepare_audit requires an anonymous read-only GitHub client"
            )
        lock_context = (
            invocation_lock(home_path)
            if lock_lease is None
            else use_pr_cluster_lock_lease(lock_lease, home_path)
        )
        with lock_context as lease:
            active_lease = lease if lock_lease is None else lock_lease
            preflight = preflight_pinned_request(
                client=client, home=home_path, owner=owner, repo=repo,
                repository_id=repository_id, number=number,
                expected_base_sha=expected_base_sha,
                expected_head_sha=expected_head_sha,
                allowed_base_refs=allowed_base_refs,
                trusted_auditor_root=trusted_auditor_root,
                audit_timeout_seconds=audit_timeout_seconds,
                report_store_required=report_store_required,
                trusted_git_loader=trusted_git_loader,
                auditor_preflight_runner=auditor_preflight_runner,
                lock_lease=active_lease,
            )
            if preflight.status != "passed":
                return _blocked_materialization(
                    preflight, owner=owner, repo=repo,
                    repository_id=repository_id, number=number,
                    expected_base_sha=expected_base_sha,
                    expected_head_sha=expected_head_sha,
                    reason=preflight.reason or "pinned PR preflight blocked",
                )
            return materialize_prepared_workspace(
                preflight, home=home_path, owner=owner, repo=repo,
                repository_id=repository_id, number=number,
                expected_base_sha=expected_base_sha,
                expected_head_sha=expected_head_sha,
                allowed_base_refs=allowed_base_refs,
                token_file=token_file,
                report_store_required=report_store_required,
                token_reader=token_reader,
                git_timeout_seconds=git_timeout_seconds,
                worktree_manager_factory=worktree_manager_factory,
                lock_lease=active_lease,
            )
    except Exception as exc:
        return _blocked_materialization(
            None, owner=owner, repo=repo, repository_id=repository_id,
            number=number, expected_base_sha=expected_base_sha,
            expected_head_sha=expected_head_sha, reason=_bounded_reason(exc),
        )
