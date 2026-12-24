"""One-shot read-only PR verifier: intake, exact worktree and trusted audit."""
from __future__ import annotations

import argparse
import fcntl
from contextlib import contextmanager
from dataclasses import asdict
import json
import os
import stat
from pathlib import Path
import sys
from typing import Any, Iterator

from .pr_audit import (PrAuditError, report_exit_code_matches,
                       run_trusted_auditor_preflight, run_trusted_readonly_audit)
from .pr_queue import GitHubPrQueueClient, PrQueueError, read_dedicated_token
from .pr_worktree import PrWorktreeError, PrWorktreeManager
from .trusted_git import load_trusted_git_config
from .pr_report_publisher import GitHubPrReportPublisher
from .tab_devtools import (TAB_DEVTOOLS_EXECUTION_GATE_PASSED, DevtoolsError,
                           available_profiles, run_profile)


_TRUSTED_AUDITOR_VERSIONS = ("2026.12.13-r3.5.3", "2026.12.14-r3.5.4")
_REPOSITORY_ID = 1473002773
_ALLOWED_REPOSITORY = "FrancescoCognome/termoose"


def _emit(value: dict[str, Any], exit_code: int) -> int:
    print(json.dumps(value, ensure_ascii=False, sort_keys=True))
    return exit_code


def _main_unlocked(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="One-shot TAB PR verifier; read-only by default; fixed PR-code checks require a separate local OS/egress gate and explicit opt-in"
    )
    parser.add_argument("--repository", required=True, help="allowlisted owner/name")
    parser.add_argument("--token-file", required=True, type=Path,
                        help="private read-only fine-grained PAT file for the trusted Git fetch only")
    parser.add_argument("--publisher-token-file", type=Path,
                        default=Path("~/.config/termoose/github-pr-publisher.token"),
                        help="separate least-privilege PAT file; read only with --publish-report")
    parser.add_argument("--base-ref", action="append", dest="base_refs",
                        help="allowlisted PR base branch; may be repeated (default: main)")
    parser.add_argument("--pr-number", type=int, required=True,
                        help="one explicitly selected pull request number")
    parser.add_argument("--expected-base-sha", required=True,
                        help="complete expected base commit SHA")
    parser.add_argument("--expected-head-sha", required=True,
                        help="complete expected head commit SHA")
    parser.add_argument("--api-timeout-seconds", type=int, default=10)
    parser.add_argument("--git-timeout-seconds", type=int, default=30)
    parser.add_argument("--audit-timeout-seconds", type=int, default=300)
    parser.add_argument("--check-profile", choices=tuple(available_profiles()),
                        help="optional fixed test profile; requires --execute-checks")
    parser.add_argument("--execute-checks", action="store_true",
                        help="request fixed-profile execution; also requires the static local OS/egress gate to be open")
    parser.add_argument("--publish-report", action="store_true",
                        help="explicitly publish a redacted report comment and remove tab:ready")
    parser.add_argument("--auditor-version", choices=_TRUSTED_AUDITOR_VERSIONS,
                        default="2026.12.14-r3.5.4")
    args = parser.parse_args(argv)

    try:
        if args.repository != _ALLOWED_REPOSITORY:
            raise PrQueueError("repository is not in the local Termoose allowlist")
        if "/" not in args.repository:
            raise PrQueueError("repository must use owner/name form")
        owner, repo = args.repository.split("/", 1)
        if not owner or not repo or "/" in repo:
            raise PrQueueError("repository must use owner/name form")
        if args.check_profile and not args.execute_checks:
            raise PrQueueError("--check-profile requires explicit --execute-checks")
        if args.execute_checks and not args.check_profile:
            raise PrQueueError("--execute-checks requires a fixed --check-profile")
        if args.execute_checks and TAB_DEVTOOLS_EXECUTION_GATE_PASSED is not True:
            raise PrQueueError(
                "fixed PR-code execution is hard-disabled until OS isolation and egress are verified and authorized"
            )
        if type(args.api_timeout_seconds) is not int or not 1 <= args.api_timeout_seconds <= 30:
            raise PrQueueError("api-timeout-seconds must be in 1..30")
        if type(args.git_timeout_seconds) is not int or not 1 <= args.git_timeout_seconds <= 60:
            raise PrQueueError("git-timeout-seconds must be in 1..60")
        if type(args.audit_timeout_seconds) is not int or not 1 <= args.audit_timeout_seconds <= 600:
            raise PrQueueError("audit-timeout-seconds must be in 1..600")
        if type(args.pr_number) is not int or args.pr_number < 1:
            raise PrQueueError("pr-number must be a positive integer")
        base_refs = tuple(args.base_refs or ["main"])
        home = Path(os.environ.get("HOME", "")).expanduser()
        if not home.is_absolute():
            raise PrQueueError("HOME must be absolute")
        trusted_git = load_trusted_git_config(home)
        client = GitHubPrQueueClient(
            owner=owner, repo=repo,
            timeout_seconds=args.api_timeout_seconds,
        )
        candidate = client.get_pinned_pr(
            number=args.pr_number,
            repository_id=_REPOSITORY_ID,
            expected_base_sha=args.expected_base_sha,
            expected_head_sha=args.expected_head_sha,
            allowed_base_refs=base_refs,
        )
        tree_snapshot = client.get_tree_snapshot(commit_sha=candidate.head_sha)
        repository = f"{owner}/{repo}"

        trusted_root = home / ".local" / "opt" / "termoose-auditor" / args.auditor_version
        preflight = run_trusted_auditor_preflight(
            trusted_auditor_root=trusted_root,
            timeout_seconds=args.audit_timeout_seconds,
            git_executable=trusted_git.executable,
        )
        if preflight.status != "passed":
            return _emit({
                "schema": "TAB-pr-verifier-v1",
                "status": "blocked",
                "reason": "trusted auditor audit-only doctor/self-test preflight did not pass",
                "repository": repository,
                "candidate_count": 1,
                "tree_preflight": asdict(tree_snapshot),
                "auditor_version": args.auditor_version,
                "auditor_preflight": asdict(preflight),
                "execution": "not-performed",
                "source_code_execution": "not-performed",
                "goose": "not-invoked",
                "github_mutations": "none",
            }, 2)
        token = read_dedicated_token(args.token_file)
        prepared_candidates = []
        manager = None
        try:
            manager = PrWorktreeManager(
                home=home,
                owner=owner,
                repo=repo,
                git_executable=trusted_git.executable,
                timeout_seconds=args.git_timeout_seconds,
                allowed_base_refs=base_refs,
                fetch_token=token,
            )
            worktree = manager.prepare(
                number=candidate.number,
                head_ref=candidate.head_ref,
                head_sha=candidate.head_sha,
                base_ref=candidate.base_ref,
                base_sha=candidate.base_sha,
                tree_snapshot=tree_snapshot,
            )
            prepared_candidates.append((candidate, worktree, None))
        except (PrWorktreeError, OSError, ValueError) as exc:
            prepared_candidates.append((candidate, None, str(exc)))
        finally:
            manager = None

        # All Git fetches are complete. Drop read credentials before any
        # PR-controlled audit/check subprocess is started.
        client.token = None
        token = None

        publisher = None
        pending_publications = []
        results = []
        aggregate = "passed"
        for candidate, worktree, prepare_error in prepared_candidates:
            if prepare_error is not None or worktree is None:
                results.append({
                    "pull_request": asdict(candidate),
                    "status": "blocked",
                    "error": prepare_error or "PR worktree preparation returned no worktree",
                })
                aggregate = "blocked"
                continue
            try:
                audit = run_trusted_readonly_audit(
                    worktree=worktree.path,
                    trusted_auditor_root=trusted_root,
                    base_sha=candidate.base_sha,
                    timeout_seconds=args.audit_timeout_seconds,
                    git_executable=trusted_git.executable,
                )
                item = {
                    "pull_request": asdict(candidate),
                    "worktree": str(worktree.path),
                    "worktree_head_sha": worktree.head_sha,
                    "audit": {
                        "status": audit.status,
                        "exit_code": audit.exit_code,
                        "duration_ms": audit.duration_ms,
                        "output_bytes": audit.output_bytes,
                        "error": audit.error,
                        "report": audit.report,
                    },
                }
                report_status = audit.report.get("status") if audit.report is not None else None
                report_repository = (
                    audit.report.get("repository") if isinstance(audit.report, dict) else None
                )
                report_pr_diff = (
                    audit.report.get("pr_diff") if isinstance(audit.report, dict) else None
                )
                audit_identity_matches = (
                    isinstance(report_repository, dict)
                    and report_repository.get("head") == candidate.head_sha
                    and isinstance(report_pr_diff, dict)
                    and report_pr_diff.get("base_sha") == candidate.base_sha
                    and report_pr_diff.get("head_sha") == candidate.head_sha
                    and report_pr_diff.get("whitespace_check") in {"passed", "failed"}
                )
                item["audit"]["identity_matches"] = audit_identity_matches
                if audit.report is not None and not audit_identity_matches:
                    item["audit"]["error"] = (
                        "trusted auditor report base/head identity does not match pinned PR"
                    )
                audit_consistent = (
                    audit.status == "completed"
                    and audit.report is not None
                    and audit_identity_matches
                    and report_exit_code_matches("audit", report_status, audit.exit_code)
                )
                if not audit_consistent or report_status == "blocked":
                    aggregate = "blocked"
                elif report_status != "passed" and aggregate != "blocked":
                    aggregate = "findings"
                devtools_result = None
                if args.check_profile and audit_consistent and report_status != "blocked":
                    try:
                        devtools_result = run_profile(
                            worktree=worktree.path,
                            expected_head_sha=candidate.head_sha,
                            profile_id=args.check_profile,
                            timeout_seconds=args.audit_timeout_seconds,
                            execution_authorized=args.execute_checks,
                        )
                        item["devtools"] = asdict(devtools_result)
                        if devtools_result.status == "blocked":
                            aggregate = "blocked"
                        elif devtools_result.status == "failed" and aggregate != "blocked":
                            aggregate = "failed"
                    except DevtoolsError as exc:
                        devtools_result = {
                            "schema": "TAB-devtools-v1",
                            "status": "blocked",
                            "profile_id": args.check_profile,
                            "error": str(exc),
                            "credentials_passed": "none",
                            "goose": "not-invoked",
                        }
                        item["devtools"] = devtools_result
                        aggregate = "blocked"
                elif args.check_profile:
                    item["devtools"] = {
                        "schema": "TAB-devtools-v1",
                        "status": "not-run",
                        "profile_id": args.check_profile,
                        "reason": "read-only audit did not complete or report/exit-code consistency check failed",
                    }

                if args.publish_report and audit_consistent and audit.report is not None:
                    pending_publications.append((item, candidate, audit.report, devtools_result))
            except (PrAuditError, OSError, ValueError) as exc:
                item = {
                    "pull_request": asdict(candidate),
                    "status": "blocked",
                    "error": str(exc),
                }
                aggregate = "blocked"
            results.append(item)

        if args.publish_report and pending_publications:
            try:
                # Load the write-capable credential only after all PR-controlled
                # audit/check subprocesses have completed.
                publisher_token = read_dedicated_token(args.publisher_token_file)
            except PrQueueError as exc:
                aggregate = "blocked"
                for item, _candidate, _report, _devtools in pending_publications:
                    item["publication"] = {"status": "blocked", "error": str(exc)}
            else:
                publisher = GitHubPrReportPublisher(
                    owner=owner, repo=repo, token=publisher_token,
                    timeout_seconds=args.api_timeout_seconds,
                )
                for item, candidate, report, devtools_result in pending_publications:
                    publication = publisher.publish(
                        number=candidate.number,
                        head_ref=candidate.head_ref,
                        head_sha=candidate.head_sha,
                        base_ref=candidate.base_ref,
                        base_sha=candidate.base_sha,
                        report=report,
                        auditor_version=args.auditor_version,
                        devtools_result=(
                            asdict(devtools_result) if devtools_result is not None
                            and not isinstance(devtools_result, dict) else devtools_result
                        ),
                    )
                    item["publication"] = asdict(publication)
                    if publication.status not in {"published", "already_published"} or not publication.ready_label_removed:
                        aggregate = "blocked"

        return _emit({
            "schema": "TAB-pr-verifier-v1",
            "status": aggregate,
            "repository": repository,
            "scanned": 1,
            "candidate_count": 1,
            "tree_preflight": asdict(tree_snapshot),
            "auditor_version": args.auditor_version,
            "auditor_preflight": asdict(preflight),
            "results": results,
            "execution": "audit-and-fixed-checks" if any(item.get("devtools", {}).get("checks") for item in results if isinstance(item.get("devtools"), dict)) else "read-only-audit",
            "source_code_execution": "repository validation/tests executed" if any(item.get("devtools", {}).get("checks") for item in results if isinstance(item.get("devtools"), dict)) else "not-performed",
            "goose": "not-invoked",
            "github_mutations": "conditional PR report comment and tab:ready label removal" if publisher is not None else "none",
            "report_publication_enabled": publisher is not None,
            "local_worktrees_retained": True,
        }, 0 if aggregate in {"passed", "idle"} else 1)
    except PrQueueError as exc:
        return _emit({
            "schema": "TAB-pr-verifier-v1",
            "status": "blocked",
            "error": str(exc),
            "execution": "not-performed",
            "source_code_execution": "not-performed",
            "goose": "not-invoked",
            "github_mutations": "none",
        }, 2)



@contextmanager
def _verifier_lock(home: Path) -> Iterator[None]:
    """Serialize the full verifier invocation for processes sharing this HOME."""
    uid = os.getuid()
    try:
        home_info = home.lstat()
    except OSError:
        raise PrQueueError("HOME is unavailable for verifier lock") from None
    if (not home.is_absolute() or not stat.S_ISDIR(home_info.st_mode)
            or os.path.islink(home) or home_info.st_uid != uid
            or home_info.st_mode & 0o022):
        raise PrQueueError("HOME failed verifier lock owner/type/permission checks")

    current = home
    for part in (".config", "termoose"):
        current = current / part
        try:
            current.mkdir(mode=0o700)
        except FileExistsError:
            pass
        except OSError:
            raise PrQueueError("verifier lock directory could not be created") from None
        try:
            info = current.lstat()
        except OSError:
            raise PrQueueError("verifier lock directory is unavailable") from None
        if (not stat.S_ISDIR(info.st_mode) or os.path.islink(current)
                or info.st_uid != uid or info.st_mode & 0o077):
            raise PrQueueError("verifier lock directory failed private owner/type/mode checks")

    lock_path = current / "pr-verifier.lock"
    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise PrQueueError("platform does not expose O_NOFOLLOW for verifier lock")
    flags = os.O_CREAT | os.O_RDWR | nofollow | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(lock_path, flags, 0o600)
    except OSError:
        raise PrQueueError("verifier lock file could not be opened safely") from None
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != uid
                or info.st_mode & 0o077 or info.st_nlink != 1):
            raise PrQueueError("verifier lock file failed private owner/type/mode checks")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise PrQueueError("another PR verifier invocation is already active for this HOME") from None
        yield
    finally:
        os.close(fd)


def main(argv: list[str] | None = None) -> int:
    home = Path(os.environ.get("HOME", "")).expanduser()
    try:
        with _verifier_lock(home):
            return _main_unlocked(argv)
    except PrQueueError as exc:
        return _emit({
            "schema": "TAB-pr-verifier-v1",
            "status": "blocked",
            "error": str(exc),
            "execution": "not-performed",
            "source_code_execution": "not-performed",
            "goose": "not-invoked",
            "github_mutations": "none",
        }, 2)


if __name__ == "__main__":
    raise SystemExit(main())
