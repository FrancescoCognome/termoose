"""Read-only trusted audit stage for one already prepared, pinned PR workspace.

This stage never fetches, creates, repairs or mutates a workspace. It verifies
that the supplied PreparedPrWorktree is the deterministic private workspace
inside the trusted TAB mirror, checks the trusted Git pin and auditor package,
then invokes only the fixed trusted read-only audit operation. PR-controlled
code, hooks, tests, builds and scripts are never executed. Standalone calls
acquire the HOME lock; a trusted coordinator can pass an active lock lease to
keep a multi-stage prepare→handoff→audit sequence under one ownership.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re
import stat
import unicodedata
from typing import Any, Callable

from .audit_report_store import load_report, save_report
from .pr_audit import (
    AuditorPreflightResult,
    PrAuditError,
    PrAuditResult,
    run_trusted_auditor_preflight,
    run_trusted_readonly_audit,
)
from .pr_cluster_audit import validate_pinned_audit_result
from .pr_worktree import (
    PreparedPrWorktree,
    PrWorktreeError,
    PrWorktreeManager,
    _SHA_RE,
    _safe_ref,
)
from .pr_cluster_lock import PrClusterLockLease, pr_cluster_lock, use_pr_cluster_lock_lease
from .trusted_git import TrustedGit, load_trusted_git_config

OPERATION_ID = "tab.pr.audit_trusted.v1"
AUDIT_TRUSTED_SCHEMA = "TAB-pr-audit-trusted-v1"
_MAX_REASON_CHARS = 240
_REPORT_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_MAX_FINDING_SUMMARIES = 20
_SAFE_FINDING_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_WINDOWS_DRIVE_PREFIX_RE = re.compile(r"^[a-zA-Z]:")


class AuditTrustedStageError(RuntimeError):
    """The trusted local audit stage failed a required precondition."""


@dataclass(frozen=True, slots=True)
class AuditTrustedResult:
    """Sanitized audit result; never contains absolute local paths or raw report contents."""

    schema: str
    operation_id: str
    status: str
    repository: str | None
    pull_request_number: int | None
    base_sha: str | None
    head_sha: str | None
    workspace_name: str | None
    auditor_preflight: str
    audit_status: str
    exit_code: int | None
    duration_ms: int | None
    output_bytes: int | None
    identity_matches: bool
    findings_count: int | None
    checks_count: int | None
    github_access: str
    workspace_mutations: str
    reason: str | None
    report_id: str | None = None
    finding_summaries: tuple[dict[str, object], ...] = ()
    finding_summaries_truncated: bool = False


def _safe_finding_summaries(findings: list[object]) -> tuple[tuple[dict[str, object], ...], bool]:
    """Expose bounded identifiers/locations only; never return auditor detail or values."""
    summaries: list[dict[str, object]] = []
    omitted = False
    for finding in findings:
        if len(summaries) >= _MAX_FINDING_SUMMARIES:
            omitted = True
            continue
        if not isinstance(finding, dict):
            omitted = True
            continue
        check_id = finding.get("check_id")
        rule_id = finding.get("rule_id")
        status = finding.get("status")
        if (not isinstance(check_id, str) or _SAFE_FINDING_ID_RE.fullmatch(check_id) is None
                or not isinstance(rule_id, str) or _SAFE_FINDING_ID_RE.fullmatch(rule_id) is None
                or not isinstance(status, str)
                or status not in {"failed", "blocked", "skipped"}):
            omitted = True
            continue
        summary: dict[str, object] = {
            "check_id": check_id, "rule_id": rule_id, "status": status,
        }
        path = finding.get("path")
        if path is not None:
            if (not isinstance(path, str) or not path or len(path) > 256
                    or path.startswith("/") or _WINDOWS_DRIVE_PREFIX_RE.match(path) is not None or "\\" in path
                    or any(unicodedata.category(char) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for char in path)
                    or any(part in {"", ".", ".."} for part in path.split("/"))):
                omitted = True
                continue
            summary["path"] = path
        line = finding.get("line")
        if line is not None:
            if type(line) is not int or not 1 <= line <= 1_000_000_000:
                omitted = True
                continue
            summary["line"] = line
        summaries.append(summary)
    return tuple(summaries), omitted


def _safe_reason(exc: BaseException) -> str:
    if isinstance(exc, (AuditTrustedStageError, PrWorktreeError, PrAuditError)):
        message = str(exc).strip()
    else:
        message = ""
    if not message or len(message) > _MAX_REASON_CHARS:
        return "audit_trusted blocked by a local precondition or unexpected error"
    # Error strings are authored by trusted local components; still reject
    # path-like output rather than risk disclosing local filesystem details.
    if "/" in message or "\\" in message:
        return "audit_trusted blocked by a local precondition"
    return message


def _private_directory(path: Path, *, uid: int, require_private_mode: bool = True) -> None:
    try:
        info = path.lstat()
    except OSError:
        raise AuditTrustedStageError("required private TAB directory is unavailable") from None
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != uid
            or (require_private_mode and info.st_mode & 0o077)):
        raise AuditTrustedStageError("TAB directory failed owner, type or permission checks")


def _verify_directory_chain(home: Path, target: Path, *, uid: int) -> None:
    try:
        relative = target.relative_to(home)
    except ValueError:
        raise AuditTrustedStageError("workspace is outside the fixed private HOME location") from None
    _private_directory(home, uid=uid)
    current = home
    for part in relative.parts:
        current = current / part
        _private_directory(current, uid=uid)


def _verify_mirror(manager: PrWorktreeManager, *, owner: str, repo: str) -> None:
    _private_directory(manager.mirror, uid=manager.uid)
    objects = manager.mirror / "objects"
    _private_directory(objects, uid=manager.uid, require_private_mode=False)
    info_dir = objects / "info"
    try:
        info = info_dir.lstat()
    except FileNotFoundError:
        info = None
    except OSError:
        raise AuditTrustedStageError("Git object info directory could not be inspected") from None
    if info is not None and (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                             or info.st_uid != manager.uid):
        raise AuditTrustedStageError("Git object info directory failed owner/type checks")
    for alternate in (
        objects / "info" / "alternates",
        objects / "info" / "http-alternates",
    ):
        try:
            alternate.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            raise AuditTrustedStageError("Git object alternate configuration could not be inspected") from None
        raise AuditTrustedStageError("Git object alternates are not permitted")
    try:
        bare = manager._git("rev-parse", "--is-bare-repository").decode("ascii", "strict").strip()
        origin = manager._git("remote", "get-url", "origin").decode("utf-8", "strict").strip()
    except (PrWorktreeError, UnicodeDecodeError):
        raise AuditTrustedStageError("trusted Git mirror could not be verified") from None
    if bare != "true" or origin != f"https://github.com/{owner}/{repo}.git":
        raise AuditTrustedStageError("trusted Git mirror identity does not match the repository")


def audit_trusted_workspace(
    *,
    prepared_worktree: PreparedPrWorktree,
    home: str | Path,
    owner: str,
    repo: str,
    number: int,
    base_ref: str,
    head_ref: str,
    base_sha: str,
    head_sha: str,
    trusted_auditor_root: str | Path,
    git_timeout_seconds: int = 30,
    audit_timeout_seconds: int = 300,
    report_persistence: str = "private",
    trusted_git_loader: Callable[[str | Path], Any] = load_trusted_git_config,
    auditor_preflight_runner: Callable[..., AuditorPreflightResult] = run_trusted_auditor_preflight,
    audit_runner: Callable[..., PrAuditResult] = run_trusted_readonly_audit,
    worktree_manager_factory: Callable[..., Any] = PrWorktreeManager,
    invocation_lock: Callable[[Path], Any] = pr_cluster_lock,
    lock_lease: PrClusterLockLease | None = None,
) -> AuditTrustedResult:
    """Verify and audit one prepared workspace; optionally persist only its redacted report outside it."""
    repository = f"{owner}/{repo}" if isinstance(owner, str) and isinstance(repo, str) else None
    workspace_name: str | None = None
    preflight_status = "not-run"
    audit: PrAuditResult | None = None
    identity_matches = False
    try:
        if not isinstance(owner, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", owner):
            raise AuditTrustedStageError("repository owner is invalid")
        if not isinstance(repo, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", repo):
            raise AuditTrustedStageError("repository name is invalid")
        if type(number) is not int or number < 1:
            raise AuditTrustedStageError("pull request number is invalid")
        if not _safe_ref(base_ref) or base_ref != "main" or not _safe_ref(head_ref):
            raise AuditTrustedStageError("pinned PR refs are invalid or not allowlisted")
        if (not isinstance(base_sha, str) or not _SHA_RE.fullmatch(base_sha)
                or not isinstance(head_sha, str) or not _SHA_RE.fullmatch(head_sha)):
            raise AuditTrustedStageError("pinned base/head SHA is invalid")
        if not isinstance(prepared_worktree, PreparedPrWorktree):
            raise AuditTrustedStageError("prepared workspace has an invalid trusted type")
        if (prepared_worktree.number != number
                or prepared_worktree.base_ref != base_ref
                or prepared_worktree.head_ref != head_ref
                or prepared_worktree.base_sha != base_sha
                or prepared_worktree.head_sha != head_sha):
            raise AuditTrustedStageError("prepared workspace identity does not match the pinned PR")
        home_path = Path(home).expanduser()
        auditor_root = Path(trusted_auditor_root).expanduser()
        if not home_path.is_absolute() or not auditor_root.is_absolute():
            raise AuditTrustedStageError("HOME and trusted auditor root must be absolute")
        if type(git_timeout_seconds) is not int or not 1 <= git_timeout_seconds <= 60:
            raise AuditTrustedStageError("git_timeout_seconds must be in 1..60")
        if type(audit_timeout_seconds) is not int or not 1 <= audit_timeout_seconds <= 600:
            raise AuditTrustedStageError("audit_timeout_seconds must be in 1..600")
        if (not isinstance(report_persistence, str)
                or report_persistence not in {"private", "disabled"}):
            raise AuditTrustedStageError("report persistence selection is invalid")
        report_store_required = report_persistence == "private"

        expected_root = home_path / ".local" / "share" / "termoose" / "tab"
        expected_worktrees = expected_root / "worktrees"
        expected_path = expected_worktrees / f"pr-{number}-{head_sha[:12]}"
        supplied_path = Path(prepared_worktree.path)
        if not supplied_path.is_absolute() or supplied_path != expected_path:
            raise AuditTrustedStageError("workspace path is not the deterministic pinned PR location")
        workspace_name = expected_path.name
        lock_context = (
            invocation_lock(home_path)
            if lock_lease is None
            else use_pr_cluster_lock_lease(lock_lease, home_path)
        )
        with lock_context:
            uid = os.getuid()
            _verify_directory_chain(home_path, expected_worktrees, uid=uid)
            _verify_directory_chain(home_path, expected_path, uid=uid)
            _private_directory(expected_path, uid=uid)

            trusted_git = trusted_git_loader(home_path)
            if not isinstance(trusted_git, TrustedGit):
                raise AuditTrustedStageError("trusted Git pin loader returned an invalid result")
            manager = worktree_manager_factory(
                home=home_path,
                owner=owner,
                repo=repo,
                git_executable=trusted_git.executable,
                timeout_seconds=git_timeout_seconds,
                allowed_base_refs=(base_ref,),
                fetch_token=None,
            )
            expected_mirror = expected_root / "mirror.git"
            if (Path(manager.mirror) != expected_mirror
                    or Path(manager.worktrees) != expected_worktrees
                    or manager.repository != f"{owner}/{repo}"
                    or manager.git_executable != trusted_git.executable
                    or getattr(manager, "fetch_token", None) is not None):
                raise AuditTrustedStageError("trusted worktree manager identity or credential state is invalid")
            base_environment = manager._env

            def _audit_git_environment() -> dict[str, str]:
                environment = base_environment()
                environment.update({
                    "GIT_CONFIG_COUNT": "4",
                    "GIT_CONFIG_KEY_0": "core.fsmonitor",
                    "GIT_CONFIG_VALUE_0": "false",
                    "GIT_CONFIG_KEY_1": "core.hooksPath",
                    "GIT_CONFIG_VALUE_1": os.devnull,
                    "GIT_CONFIG_KEY_2": "credential.helper",
                    "GIT_CONFIG_VALUE_2": "",
                    "GIT_CONFIG_KEY_3": "protocol.ext.allow",
                    "GIT_CONFIG_VALUE_3": "never",
                })
                return environment

            manager._env = _audit_git_environment
            _verify_mirror(manager, owner=owner, repo=repo)
            try:
                verified_base = manager._git(
                    "rev-parse", "--verify", f"{base_sha}^{{commit}}"
                ).decode("ascii", "strict").strip()
            except (PrWorktreeError, UnicodeDecodeError):
                raise AuditTrustedStageError("pinned base commit is unavailable in the trusted mirror") from None
            if verified_base != base_sha:
                raise AuditTrustedStageError("trusted mirror base commit does not match the pinned SHA")
            # This existing verifier is strictly observational: bounded Git reads
            # only; it checks worktree owner/mode, Git dir inside the mirror,
            # exact HEAD, detached state and a clean status.
            manager._verify_existing_worktree(expected_path, head_sha)
    
            preflight = auditor_preflight_runner(
                trusted_auditor_root=auditor_root,
                git_executable=trusted_git.executable,
                timeout_seconds=audit_timeout_seconds,
                report_store_required=report_store_required,
            )
            if not isinstance(preflight, AuditorPreflightResult):
                raise AuditTrustedStageError("trusted auditor preflight returned an invalid result type")
            preflight_status = preflight.status if preflight.status in {"passed", "blocked"} else "blocked"
            doctor = preflight.doctor
            self_test = preflight.self_test
            doctor_report = doctor.report if isinstance(doctor, PrAuditResult) else None
            self_test_report = self_test.report if isinstance(self_test, PrAuditResult) else None
            if (preflight.status != "passed"
                    or not isinstance(doctor, PrAuditResult)
                    or doctor.status != "completed" or doctor.exit_code != 0
                    or not isinstance(doctor_report, dict)
                    or doctor_report.get("profile") != "audit-only"
                    or not isinstance(self_test, PrAuditResult)
                    or self_test.status != "completed" or self_test.exit_code != 0
                    or not isinstance(self_test_report, dict)
                    or self_test_report.get("profile") != ("full" if report_store_required else "audit-only")):
                selected_profile = "full private report-store" if report_store_required else "audit-only"
                raise AuditTrustedStageError(
                    f"trusted auditor doctor and {selected_profile} preflight did not pass"
                )
    
            audit = audit_runner(
                worktree=expected_path,
                trusted_auditor_root=auditor_root,
                operation="audit",
                base_sha=base_sha,
                timeout_seconds=audit_timeout_seconds,
                git_executable=trusted_git.executable,
            )
            validation = validate_pinned_audit_result(
                audit=audit,
                expected_base_sha=base_sha,
                expected_head_sha=head_sha,
            )
            identity_matches = validation.identity_matches
            report = audit.report if isinstance(audit.report, dict) else {}
            if report.get("schema") != "TAB-repository-audit-v1":
                raise AuditTrustedStageError("trusted auditor report schema is invalid")
            findings = report.get("findings")
            checks = report.get("checks")
            if not isinstance(findings, list) or not isinstance(checks, list):
                raise AuditTrustedStageError("trusted auditor report schema is incomplete")
            findings_count = len(findings)
            if report_persistence == "disabled":
                finding_summaries, finding_summaries_truncated = _safe_finding_summaries(findings)
            else:
                finding_summaries, finding_summaries_truncated = (), False
            checks_count = len(checks)
            report_id: str | None = None
            if not validation.consistent:
                raise AuditTrustedStageError("trusted auditor result failed pinned identity or exit-code validation")
            if validation.report_status == "passed":
                status = "passed"
            elif validation.report_status == "findings":
                status = "findings"
            else:
                raise AuditTrustedStageError("trusted auditor returned an unsupported audit status")
            if report_store_required:
                candidate_id = report.get("report_id")
                if not isinstance(candidate_id, str) or _REPORT_ID_RE.fullmatch(candidate_id) is None:
                    raise AuditTrustedStageError("trusted auditor report identifier is invalid")
                expected_report = (
                    home_path.resolve(strict=True) / ".termoose" / "audits" / f"{candidate_id}.json"
                )
                try:
                    stored_path = save_report(report, repository=expected_path)
                    stored_report = load_report(candidate_id)
                except Exception:
                    raise AuditTrustedStageError("private audit report could not be stored and verified safely") from None
                if stored_path != expected_report or stored_report != report:
                    raise AuditTrustedStageError("private audit report failed identity or content read-back")
                report_id = candidate_id
            return AuditTrustedResult(
                schema=AUDIT_TRUSTED_SCHEMA, operation_id=OPERATION_ID,
                status=status, repository=repository, pull_request_number=number,
                base_sha=base_sha, head_sha=head_sha, workspace_name=workspace_name,
                auditor_preflight=preflight_status, audit_status=status,
                exit_code=audit.exit_code, duration_ms=audit.duration_ms,
                output_bytes=audit.output_bytes, identity_matches=identity_matches,
                findings_count=findings_count, checks_count=checks_count,
                github_access="none", workspace_mutations="none", reason=None,
                report_id=report_id,
                finding_summaries=finding_summaries,
                finding_summaries_truncated=finding_summaries_truncated,
            )
    except Exception as exc:
        return AuditTrustedResult(
            schema=AUDIT_TRUSTED_SCHEMA, operation_id=OPERATION_ID,
            status="blocked", repository=repository,
            pull_request_number=number if type(number) is int else None,
            base_sha=base_sha if isinstance(base_sha, str) and _SHA_RE.fullmatch(base_sha) else None,
            head_sha=head_sha if isinstance(head_sha, str) and _SHA_RE.fullmatch(head_sha) else None,
            workspace_name=workspace_name, auditor_preflight=preflight_status,
            audit_status="blocked",
            exit_code=audit.exit_code if audit is not None and type(audit.exit_code) is int else None,
            duration_ms=audit.duration_ms if audit is not None and type(audit.duration_ms) is int else None,
            output_bytes=audit.output_bytes if audit is not None and type(audit.output_bytes) is int else None,
            identity_matches=identity_matches, findings_count=None, checks_count=None,
            github_access="none", workspace_mutations="none", reason=_safe_reason(exc),
        )
