"""Standalone, non-mutating repository auditor for TAB (R1 core).

This module never imports or executes repository code. Git is invoked only with
fixed read-only argv, a minimal environment, disabled hooks/config helpers,
bounded output and a timeout. Reports are emitted to stdout only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import stat
import subprocess
import sys
import time
import uuid
from typing import Any

SCHEMA = "TAB-repository-audit-v1"
MAX_FILES = 5000
MAX_DIRECTORIES = 10000
MAX_DEPTH = 64
MAX_TOTAL_BYTES = 50 * 1024 * 1024
MAX_FILE_BYTES = 1024 * 1024
MAX_GIT_OUTPUT = 1024 * 1024
MAX_SOURCE_BYTES = 10 * 1024 * 1024
MAX_FINDINGS = 100
EXCLUDED_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", ".pytest_cache", ".mypy_cache", ".ruff_cache", "dist", "build", ".tox"}
SECRET_PATTERNS = (
    ("private-key", re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("aws-access-key", re.compile(rb"AKIA[0-9A-Z]{16}")),
    ("github-token", re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("openai-key", re.compile(rb"sk-(?:proj-)?[A-Za-z0-9_-]{20,}")),
    ("anthropic-key", re.compile(rb"sk-ant-[A-Za-z0-9_-]{20,}")),
    ("slack-token", re.compile(rb"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("google-api-key", re.compile(rb"AIza[0-9A-Za-z_-]{35}")),
)
PLACEHOLDER = re.compile(rb"(?i)(example|placeholder|changeme|your[_-]|dummy|fake[_-]|test[_-]|xxx)")


class AuditError(RuntimeError):
    """Audit stopped because a safety invariant could not be established."""


class GitCommandFailed(AuditError):
    """A fixed Git command returned a non-zero status."""


def _git_env(git: str) -> dict[str, str]:
    env = {"PATH": str(Path(git).parent) + os.pathsep + os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0", "GIT_PAGER": "cat",
           "GIT_ATTR_NOSYSTEM": "1", "LC_ALL": "C", "LANG": "C"}
    # Git itself is resolved before this environment is installed.
    return env


def _run_git(git: str, root: Path, args: tuple[str, ...], timeout: float = 5.0) -> bytes:
    argv = [git, "-c", "core.hooksPath=" + os.devnull, "-c", "core.fsmonitor=false",
            "-c", "core.untrackedCache=false", "-c", "diff.external=", "-c",
            "diff.renames=false", "-c", "pager.branch=false", "-C", str(root), *args]
    try:
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, env=_git_env(git), close_fds=True,
                                shell=False, start_new_session=True)
    except OSError as exc:
        raise AuditError("git could not be started") from exc
    output = bytearray()
    selector = selectors.DefaultSelector()
    completed = False
    try:
        assert proc.stdout is not None
        selector.register(proc.stdout, selectors.EVENT_READ)
        deadline = time.monotonic() + timeout
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AuditError("git command timed out")
            for key, _ in selector.select(min(0.1, remaining)):
                chunk = os.read(key.fileobj.fileno(), min(65536, MAX_GIT_OUTPUT + 1 - len(output)))
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                output.extend(chunk)
                if len(output) > MAX_GIT_OUTPUT:
                    raise AuditError("git output exceeded the hard limit")
        remaining = deadline - time.monotonic()
        if remaining <= 0 or proc.wait(timeout=remaining) != 0:
            raise GitCommandFailed("git command failed")
        completed = True
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise AuditError("git command failed or timed out") from exc
    finally:
        selector.close()
        if not completed:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                try:
                    proc.kill()
                except OSError:
                    pass
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
        if proc.stdout is not None:
            proc.stdout.close()
    return bytes(output)


def _read_file_at(directory_fd: int, name: str, before: os.stat_result) -> bytes:
    """Open a leaf relative to an already-open directory; never follow the leaf symlink."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(name, flags, dir_fd=directory_fd)
        with os.fdopen(fd, "rb") as stream:
            opened = os.fstat(stream.fileno())
            if (not stat.S_ISREG(opened.st_mode) or opened.st_ino != before.st_ino
                    or opened.st_dev != before.st_dev or opened.st_uid != os.getuid()
                    or opened.st_nlink != 1 or opened.st_size != before.st_size):
                raise AuditError("file changed or has unsafe ownership/type")
            data = stream.read(MAX_FILE_BYTES + 1)
            after = os.fstat(stream.fileno())
        if (len(data) != before.st_size or len(data) > MAX_FILE_BYTES
                or after.st_ino != opened.st_ino or after.st_dev != opened.st_dev
                or after.st_size != opened.st_size or after.st_mtime_ns != opened.st_mtime_ns):
            raise AuditError("file changed during bounded read")
        return data
    except OSError as exc:
        raise AuditError("file could not be read safely") from exc


def _inventory(root: Path) -> tuple[list[tuple[str, bytes]], dict[str, int], list[dict[str, str]]]:
    """Walk with directory descriptors so a replaced parent symlink cannot escape root."""
    files: list[tuple[str, bytes]] = []
    counts = {"files": 0, "bytes": 0, "skipped": 0, "directories": 0}
    findings: list[dict[str, str]] = []
    root_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        root_fd = os.open(root, root_flags)
        root_info = os.fstat(root_fd)
        if not stat.S_ISDIR(root_info.st_mode) or root_info.st_uid != os.getuid():
            os.close(root_fd)
            raise AuditError("repository root changed or has unsafe ownership")
    except OSError as exc:
        raise AuditError("repository root could not be opened safely") from exc
    stack: list[tuple[int, str, int]] = [(root_fd, "", 0)]
    try:
        while stack:
            directory_fd, prefix, depth = stack.pop()
            try:
                with os.scandir(directory_fd) as scan:
                    entries = sorted(scan, key=lambda entry: entry.name)
                for entry in entries:
                    relative = f"{prefix}/{entry.name}" if prefix else entry.name
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError as exc:
                        raise AuditError("filesystem entry changed during inventory") from exc
                    if stat.S_ISLNK(info.st_mode):
                        findings.append({"check_id": "filesystem", "status": "failed",
                                         "rule_id": "symlink", "path": relative})
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        if entry.name in EXCLUDED_DIRS:
                            continue
                        if depth >= MAX_DEPTH or counts["directories"] >= MAX_DIRECTORIES:
                            raise AuditError("directory traversal exceeded its depth/count bound")
                        if info.st_uid != os.getuid():
                            raise AuditError("directory ownership is not the current user")
                        child_fd = os.open(entry.name, root_flags, dir_fd=directory_fd)
                        child_info = os.fstat(child_fd)
                        if (not stat.S_ISDIR(child_info.st_mode) or child_info.st_ino != info.st_ino
                                or child_info.st_dev != info.st_dev or child_info.st_uid != os.getuid()):
                            os.close(child_fd)
                            raise AuditError("directory changed during no-follow traversal")
                        counts["directories"] += 1
                        stack.append((child_fd, relative, depth + 1))
                        continue
                    if not stat.S_ISREG(info.st_mode):
                        findings.append({"check_id": "filesystem", "status": "failed",
                                         "rule_id": "special-file", "path": relative})
                        continue
                    if info.st_uid != os.getuid() or info.st_nlink != 1:
                        findings.append({"check_id": "filesystem", "status": "failed",
                                         "rule_id": "ownership-or-hardlink", "path": relative})
                        continue
                    if info.st_size > MAX_FILE_BYTES:
                        counts["skipped"] += 1
                        findings.append({"check_id": "inventory", "status": "skipped",
                                         "rule_id": "file-over-1MiB", "path": relative})
                        continue
                    if counts["files"] >= MAX_FILES or counts["bytes"] + info.st_size > MAX_TOTAL_BYTES:
                        raise AuditError("repository inventory exceeded hard file/byte limits")
                    data = _read_file_at(directory_fd, entry.name, info)
                    files.append((relative, data))
                    counts["files"] += 1
                    counts["bytes"] += len(data)
            finally:
                os.close(directory_fd)
    finally:
        for directory_fd, _, _ in stack:
            try:
                os.close(directory_fd)
            except OSError:
                pass
    files.sort(key=lambda item: item[0])
    return files, counts, findings


def _check_sources(files: list[tuple[str, bytes]]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    results: list[dict[str, str]] = []
    findings: list[dict[str, str]] = []
    source_total = 0
    py_files = [(p, b) for p, b in files if p.endswith(".py")]
    json_files = [(p, b) for p, b in files if p.endswith(".json")]
    for check_id, selected in (("python-syntax", py_files), ("json-syntax", json_files)):
        state = "passed"
        for path, data in selected:
            source_total += len(data)
            if source_total > MAX_SOURCE_BYTES:
                state = "blocked"
                findings.append({"check_id": check_id, "status": "blocked",
                                 "rule_id": "aggregate-parser-limit", "path": path})
                break
            try:
                if check_id == "python-syntax":
                    import io
                    import tokenize
                    encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
                    compile(data.decode(encoding, errors="strict"), path, "exec", dont_inherit=True)
                else:
                    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
                        result: dict[str, Any] = {}
                        for key, value in items:
                            if key in result:
                                raise ValueError("duplicate key")
                            result[key] = value
                        return result
                    json.loads(data.decode("utf-8", errors="strict"), object_pairs_hook=pairs,
                               parse_constant=lambda _value: (_ for _ in ()).throw(ValueError("constant")))
            except (SyntaxError, UnicodeError, LookupError, ValueError, RecursionError, json.JSONDecodeError):
                state = "failed"
                findings.append({"check_id": check_id, "status": "failed",
                                 "rule_id": "invalid-source", "path": path})
        results.append({"check_id": check_id, "status": state,
                        "detail": f"{len(selected)} file(s) considered"})
    return results, findings


def audit_repository(repository: str | os.PathLike[str]) -> dict[str, Any]:
    supplied = Path(repository).expanduser()
    if not supplied.is_absolute():
        raise AuditError("repository path must be absolute")
    try:
        for component in (Path(supplied.anchor), *supplied.parents[::-1], supplied):
            if component != Path(supplied.anchor) and stat.S_ISLNK(component.lstat().st_mode):
                raise AuditError("repository path contains a symbolic link")
        root = supplied.resolve(strict=True)
        info = root.stat()
    except OSError as exc:
        raise AuditError("repository path is unavailable") from exc
    if not root.is_dir() or info.st_uid != os.getuid() or supplied.is_symlink():
        raise AuditError("repository root must be a user-owned real directory")
    git = shutil.which("git")
    if git is None:
        raise AuditError("git is unavailable")
    git = str(Path(git).resolve(strict=True))
    top = _run_git(git, root, ("rev-parse", "--show-toplevel")).decode("utf-8", "strict").strip()
    if Path(top).resolve(strict=True) != root:
        raise AuditError("supplied path is not the Git checkout root")
    head = _run_git(git, root, ("rev-parse", "--verify", "HEAD")).decode("ascii", "strict").strip()
    if not re.fullmatch(r"[0-9a-f]{40,64}", head):
        raise AuditError("Git HEAD identifier is malformed")
    status = _run_git(git, root, ("status", "--porcelain=v1", "-z", "--untracked-files=all"))
    try:
        _run_git(git, root, ("diff", "--no-ext-diff", "--no-textconv", "--check"))
        diff_check_failed = False
    except GitCommandFailed:
        diff_check_failed = True
    diff_stat = _run_git(git, root, ("diff", "--no-ext-diff", "--no-textconv", "--stat"))
    log = _run_git(git, root, ("log", "--no-notes", "--no-decorate", "-5", "--format=%H"))
    files, inventory, findings = _inventory(root)
    source_results, source_findings = _check_sources(files)
    findings.extend(source_findings)
    checks = [
        {"check_id": "git-readonly", "status": "passed",
         "detail": "fixed read-only Git queries completed; working tree status captured"},
        {"check_id": "filesystem", "status": "failed" if any(x["check_id"] == "filesystem" for x in findings) else "passed",
         "detail": "bounded no-follow inventory; .git and known generated/cache directories excluded"},
        {"check_id": "inventory", "status": "blocked" if inventory["skipped"] else "passed",
         "detail": "all non-excluded regular files inspected within configured bounds" if not inventory["skipped"] else "one or more oversized files were skipped"},
        {"check_id": "git-diff-check", "status": "failed" if diff_check_failed else "passed",
         "detail": "git diff --check"},
        *source_results,
        {"check_id": "secret-scan", "status": "passed",
         "detail": "curated patterns only; heuristic and not exhaustive"},
    ]
    findings_truncated = False
    for path, data in files:
        if b"\x00" in data:
            findings.append({"check_id": "inventory", "status": "skipped",
                             "rule_id": "binary-file-not-secret-scanned", "path": path})
            continue
        for rule_id, pattern in SECRET_PATTERNS:
            for match in pattern.finditer(data):
                if PLACEHOLDER.search(match.group(0)):
                    continue
                findings.append({"check_id": "secret-scan", "status": "failed",
                                 "rule_id": rule_id, "path": path,
                                 "line": data.count(b"\n", 0, match.start()) + 1})
                if len(findings) >= MAX_FINDINGS:
                    findings_truncated = True
                    break
            if findings_truncated:
                break
        if findings_truncated:
            break
    if any(item["check_id"] == "secret-scan" for item in findings):
        next(item for item in checks if item["check_id"] == "secret-scan")["status"] = "failed"
    if any(item.get("check_id") == "inventory" and item.get("status") == "skipped" for item in findings):
        next(item for item in checks if item["check_id"] == "inventory")["status"] = "blocked"
    if findings_truncated or any(item["status"] in {"blocked", "skipped"} for item in checks) or any(item.get("status") == "skipped" for item in findings):
        overall = "blocked"
    elif findings or any(item["status"] == "failed" for item in checks):
        overall = "findings"
    else:
        overall = "passed"
    return {
        "schema": SCHEMA, "report_id": uuid.uuid4().hex,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "repository": {"root": str(root), "head": head, "working_tree": "dirty" if status else "clean"},
        "git": {"status_porcelain_v1_z": status.decode("utf-8", "replace"),
                "diff_stat": diff_stat.decode("utf-8", "replace"),
                "recent_commits": log.decode("utf-8", "replace")},
        "inventory": inventory, "limits": {"max_files": MAX_FILES, "max_directories": MAX_DIRECTORIES, "max_depth": MAX_DEPTH,
        "max_total_bytes": MAX_TOTAL_BYTES, "max_file_bytes": MAX_FILE_BYTES,
        "max_git_output_bytes": MAX_GIT_OUTPUT, "max_parser_bytes": MAX_SOURCE_BYTES,
        "max_findings": MAX_FINDINGS},
        "findings_truncated": findings_truncated,
        "checks": checks, "findings": findings, "status": overall,
        "execution": "not-performed", "goose": "not-invoked",
        "network": "not-used", "repository_mutations": "none",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TAB one-shot read-only repository auditor")
    parser.add_argument("--repo", required=True, help="absolute path to a user-owned Git checkout root")
    args = parser.parse_args(argv)
    try:
        report = audit_repository(args.repo)
    except (AuditError, UnicodeError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "blocked",
                          "error": str(exc), "execution": "not-performed",
                          "goose": "not-invoked", "network": "not-used",
                          "repository_mutations": "none"}, sort_keys=True))
        return 2
    print(json.dumps(report, ensure_ascii=True, sort_keys=True))
    return {"passed": 0, "findings": 1, "blocked": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
