"""Manual, byte-pinned TAB smoke execution for one explicitly selected PR."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from typing import Any, Iterator
from urllib.parse import quote

from .pr_queue import GitHubPrQueueClient, PrQueueError, read_dedicated_token
from .pr_worktree import PrWorktreeError, PrWorktreeManager
from .pr_report_publisher import GitHubPrReportPublisher


_REPOSITORY = "FrancescoCognome/termoose"
_SMOKE_PATH = "tests/bridge_smoke/smoke.py"
_APPROVED_BLOB_SHA = "f42fc4630badf6df64906644c733737524ac0e88"
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_NONCE_RE = re.compile(r"^[0-9a-f]{32}$")
_MAX_OUTPUT_BYTES = 256
_TIMEOUT_SECONDS = 5


class SmokeError(RuntimeError):
    """The approved smoke operation could not complete safely."""


def _fsync_directory(path: Path) -> None:
    """Persist directory entries without following a final-component symlink."""
    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise SmokeError("platform does not expose O_NOFOLLOW")
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | nofollow
    try:
        directory_fd = os.open(path, flags)
    except OSError:
        raise SmokeError("smoke attempt state directory could not be opened for sync") from None
    try:
        os.fsync(directory_fd)
    except OSError:
        raise SmokeError("smoke attempt state directory could not be synced") from None
    finally:
        os.close(directory_fd)


def _ensure_private_directory(path: Path, *, owner_uid: int) -> None:
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        pass
    try:
        info = path.lstat()
    except OSError:
        raise SmokeError("smoke attempt state directory is unavailable") from None
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != owner_uid or info.st_mode & 0o077):
        raise SmokeError("smoke attempt state directory is not private")
    # Persist this directory's entry in its parent before creating descendants.
    _fsync_directory(path.parent)


@contextmanager
def reserve_smoke_attempt(
    home: Path, *, number: int, head_sha: str, base_sha: str,
) -> Iterator[None]:
    """Serialize local attempts and persist a one-shot marker before any execution.

    The marker intentionally survives errors and process crashes. Recovery requires
    an explicit local review; this function never removes or retries a reservation.
    """
    if (type(number) is not int or number < 1
            or not _SHA_RE.fullmatch(head_sha) or not _SHA_RE.fullmatch(base_sha)):
        raise SmokeError("smoke attempt identity is invalid")
    owner_uid = os.getuid()
    home_info = home.lstat()
    if (not stat.S_ISDIR(home_info.st_mode) or stat.S_ISLNK(home_info.st_mode)
            or home_info.st_uid != owner_uid or home_info.st_mode & 0o077):
        raise SmokeError("HOME is not a private directory")
    state_dir = home / ".config"
    for path in (state_dir, state_dir / "termoose", state_dir / "termoose" / "smoke-attempts"):
        _ensure_private_directory(path, owner_uid=owner_uid)
    identity = f"{_REPOSITORY}\n{number}\n{head_sha}\n{base_sha}".encode("ascii")
    key = hashlib.sha256(identity).hexdigest()
    lock_path = state_dir / "termoose" / "smoke-attempts" / f"{key}.lock"
    marker_path = state_dir / "termoose" / "smoke-attempts" / f"{key}.started.json"
    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise SmokeError("platform does not expose O_NOFOLLOW")
    flags = os.O_CREAT | os.O_RDWR | nofollow | getattr(os, "O_CLOEXEC", 0)
    try:
        lock_fd = os.open(lock_path, flags, 0o600)
    except OSError:
        raise SmokeError("smoke attempt lock could not be opened safely") from None
    try:
        lock_info = os.fstat(lock_fd)
        if (not stat.S_ISREG(lock_info.st_mode) or lock_info.st_uid != owner_uid
                or lock_info.st_mode & 0o077 or lock_info.st_nlink != 1):
            raise SmokeError("smoke attempt lock failed private-file checks")
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SmokeError("another smoke attempt for this PR revision is already in progress") from None
        marker_flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | nofollow | getattr(os, "O_CLOEXEC", 0)
        try:
            marker_fd = os.open(marker_path, marker_flags, 0o600)
        except FileExistsError:
            raise SmokeError("this PR revision already has a reserved smoke attempt; manual review is required") from None
        except OSError:
            raise SmokeError("smoke attempt marker could not be created safely") from None
        try:
            marker_info = os.fstat(marker_fd)
            if (not stat.S_ISREG(marker_info.st_mode) or marker_info.st_uid != owner_uid
                    or marker_info.st_mode & 0o077 or marker_info.st_nlink != 1):
                raise SmokeError("smoke attempt marker failed private-file checks")
            record = json.dumps({
                "schema": "TAB-smoke-attempt-v1",
                "repository": _REPOSITORY,
                "pull_request": number,
                "head_sha": head_sha,
                "base_sha": base_sha,
                "state": "reserved",
            }, sort_keys=True).encode("ascii")
            written = 0
            while written < len(record):
                written += os.write(marker_fd, record[written:])
            os.fsync(marker_fd)
        finally:
            os.close(marker_fd)
        _fsync_directory(marker_path.parent)
        yield
    finally:
        os.close(lock_fd)


def _git_blob_sha(content: bytes) -> str:
    header = f"blob {len(content)}\0".encode("ascii")
    return hashlib.sha1(header + content).hexdigest()


def read_approved_smoke_blob(manager: PrWorktreeManager, head_sha: str) -> bytes:
    """Read the fixed path from the exact fetched commit and enforce its Git blob pin."""
    if not isinstance(head_sha, str) or not _SHA_RE.fullmatch(head_sha):
        raise SmokeError("PR head SHA is invalid")
    try:
        content = manager._git("show", f"{head_sha}:{_SMOKE_PATH}")
    except PrWorktreeError:
        raise SmokeError("approved smoke blob is unavailable at the exact PR commit") from None
    if _git_blob_sha(content) != _APPROVED_BLOB_SHA:
        raise SmokeError("smoke blob does not match the locally approved bytes")
    return content


def _runtime_platform() -> str:
    prefix = os.environ.get("PREFIX", "").lower()
    if sys.platform == "android" or os.environ.get("ANDROID_ROOT") or "com.termux" in prefix:
        return "android"
    if sys.platform == "linux":
        return "linux"
    raise SmokeError("runtime platform is not allowlisted")


def run_approved_smoke(content: bytes, *, nonce: str) -> dict[str, Any]:
    """Execute only the pinned bytes with a minimal environment and strict output contract."""
    if _git_blob_sha(content) != _APPROVED_BLOB_SHA:
        raise SmokeError("refusing to execute bytes outside the approved smoke pin")
    if not isinstance(nonce, str) or not _NONCE_RE.fullmatch(nonce):
        raise SmokeError("smoke nonce is invalid")
    platform = _runtime_platform()
    with tempfile.TemporaryDirectory(prefix="termoose-smoke-") as cwd:
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": cwd,
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
        }
        try:
            result = subprocess.run(
                [sys.executable, "-I", "-S", "-", nonce],
                input=content,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=cwd,
                env=env,
                timeout=_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise SmokeError("approved smoke process exceeded its five-second timeout") from None
        except OSError:
            raise SmokeError("approved smoke process could not be started") from None
    expected = f"TERMOOSE_SMOKE_OK {nonce} {sys.platform}\n".encode("ascii")
    if (result.returncode != 0 or len(result.stdout) > _MAX_OUTPUT_BYTES
            or result.stderr or result.stdout != expected):
        raise SmokeError("approved smoke output did not match the exact nonce/platform contract")
    return {
        "status": "passed",
        "nonce": nonce,
        "platform": platform,
        "output_bytes": len(result.stdout),
        "timeout_seconds": _TIMEOUT_SECONDS,
    }


def _reconcile_ambiguous_label_delete(
    publisher: GitHubPrReportPublisher,
    *,
    number: int,
    head_ref: str,
    head_sha: str,
    base_ref: str,
    base_sha: str,
) -> dict[str, str]:
    """Read back an uncertain DELETE and requeue only an eligible new head."""
    current_path = (
        f"/repos/{quote(publisher.owner, safe='')}/{quote(publisher.repo, safe='')}"
        f"/pulls/{number}"
    )
    try:
        current, _ = publisher._request("GET", current_path)
    except PrQueueError:
        return {
            "status": "failed",
            "error": "label delete outcome is uncertain; PR state could not be reconciled",
        }

    current_base = current.get("base") if isinstance(current, dict) else None
    current_head = current.get("head") if isinstance(current, dict) else None
    current_labels = current.get("labels") if isinstance(current, dict) else None
    same_queue_item = (
        isinstance(current, dict)
        and current.get("state") == "open"
        and current.get("draft") is True
        and isinstance(current_base, dict)
        and isinstance(current_head, dict)
        and isinstance(current_base.get("repo"), dict)
        and current_base["repo"].get("full_name") == _REPOSITORY
        and isinstance(current_head.get("repo"), dict)
        and current_head["repo"].get("full_name") == _REPOSITORY
        and current_base.get("ref") == base_ref
        and current_base.get("sha") == base_sha
        and current_head.get("ref") == head_ref
        and isinstance(current_head.get("sha"), str)
        and _SHA_RE.fullmatch(current_head["sha"])
        and isinstance(current_labels, list)
    )
    if not same_queue_item:
        return {
            "status": "failed",
            "error": "label delete outcome is uncertain; PR is no longer an eligible queue item",
        }

    has_ready = any(
        isinstance(item, dict) and item.get("name") == "tab:ready"
        for item in current_labels
    )
    current_head_sha = current_head["sha"]
    if current_head_sha == head_sha:
        if has_ready:
            return {
                "status": "failed",
                "error": "label delete outcome is uncertain; tab:ready remains present",
            }
        return {"status": "removed"}

    if has_ready:
        return {"status": "requeued"}

    requeue_path = (
        f"/repos/{quote(publisher.owner, safe='')}/{quote(publisher.repo, safe='')}"
        f"/issues/{number}/labels"
    )
    try:
        requeued, _ = publisher._request(
            "POST", requeue_path, {"labels": ["tab:ready"]},
        )
    except PrQueueError:
        return {
            "status": "failed",
            "error": "new PR head is eligible but tab:ready could not be restored",
        }
    if not isinstance(requeued, list) or not any(
        isinstance(item, dict) and item.get("name") == "tab:ready"
        for item in requeued
    ):
        return {
            "status": "failed",
            "error": "new PR head is eligible but tab:ready restoration was not verified",
        }
    return {"status": "requeued"}


def publish_smoke_result(
    publisher: GitHubPrReportPublisher,
    *,
    number: int,
    head_ref: str,
    head_sha: str,
    base_ref: str,
    base_sha: str,
    smoke: dict[str, Any],
) -> dict[str, Any]:
    """Publish one bounded, idempotent smoke receipt without treating it as an audit."""
    if smoke.get("status") != "passed" or smoke.get("platform") not in {"android", "linux"}:
        raise SmokeError("only a successful allowlisted smoke result may be published")
    nonce = smoke.get("nonce")
    if not isinstance(nonce, str) or not _NONCE_RE.fullmatch(nonce):
        raise SmokeError("smoke result nonce is invalid")
    marker = f"<!-- termoose-tab-smoke-v1 pr={number} head={head_sha} base={base_sha} -->"
    body = "\n".join([
        marker,
        "## TAB — approved smoke execution",
        "",
        f"- Repository: {_REPOSITORY}",
        f"- Pull request: #{number}",
        f"- Exact commit: {head_sha}",
        f"- Base: {base_ref} ({base_sha})",
        "- Approved blob: tests/bridge_smoke/smoke.py",
        f"- Approved Git blob SHA: {_APPROVED_BLOB_SHA}",
        f"- Result: **passed**",
        f"- Runtime platform: {smoke['platform']}",
        f"- Run nonce: {nonce}",
        f"- Output bytes: {smoke['output_bytes']}",
        "- Invocation: manual, fixed interpreter flags, isolated mode, no site imports",
        "- Credentials: none passed to the child process",
        "",
        "This receipt proves only execution of the pinned smoke bytes; it does not open the general execution or Goose gates.",
    ])
    if len(body.encode("utf-8")) > 4096:
        raise SmokeError("smoke receipt exceeded its local size limit")
    try:
        ready = publisher._verify_current_pr(
            number=number, head_ref=head_ref, head_sha=head_sha,
            base_ref=base_ref, base_sha=base_sha,
        )
        if not ready:
            raise SmokeError("PR is no longer marked tab:ready")
        state, _ = publisher._find_comment(number, marker, "")
        if state != "missing":
            raise SmokeError("a smoke receipt already exists or its marker conflicts")
        path = (
            f"/repos/{quote(publisher.owner, safe='')}/{quote(publisher.repo, safe='')}"
            f"/issues/{number}/comments"
        )
        payload, _ = publisher._request("POST", path, {"body": body})
        expected_prefix = f"https://github.com/{_REPOSITORY}/pull/{number}#issuecomment-"
        if (not isinstance(payload, dict) or type(payload.get("id")) is not int
                or payload.get("body") != body
                or not isinstance(payload.get("html_url"), str)
                or not payload["html_url"].startswith(expected_prefix)):
            raise SmokeError("GitHub smoke receipt could not be verified")
        label_removal: dict[str, str] = {"status": "already_absent"}
        try:
            still_ready = publisher._verify_current_pr(
                number=number, head_ref=head_ref, head_sha=head_sha,
                base_ref=base_ref, base_sha=base_sha,
            )
        except PrQueueError:
            # The receipt is already verified. Do not turn a later PR-state
            # change into a false publication failure or mutate an unknown PR.
            label_removal = {
                "status": "failed",
                "error": "receipt published; readiness cleanup skipped because PR state or refs changed",
            }
        else:
            if still_ready:
                label_path = (
                    f"/repos/{quote(publisher.owner, safe='')}/{quote(publisher.repo, safe='')}"
                    f"/issues/{number}/labels/{quote('tab:ready', safe='')}"
                )
                try:
                    publisher._request("DELETE", label_path)
                except PrQueueError:
                    label_removal = _reconcile_ambiguous_label_delete(
                        publisher, number=number, head_ref=head_ref,
                        head_sha=head_sha, base_ref=base_ref, base_sha=base_sha,
                    )
                else:
                    try:
                        ready_after_delete = publisher._verify_current_pr(
                            number=number, head_ref=head_ref, head_sha=head_sha,
                            base_ref=base_ref, base_sha=base_sha,
                        )
                    except PrQueueError:
                        # Re-queue only if a fresh read proves that this is still
                        # the same open draft PR/base and only its head SHA changed.
                        try:
                            current_path = (
                                f"/repos/{quote(publisher.owner, safe='')}/{quote(publisher.repo, safe='')}"
                                f"/pulls/{number}"
                            )
                            current, _ = publisher._request("GET", current_path)
                            current_base = current.get("base") if isinstance(current, dict) else None
                            current_head = current.get("head") if isinstance(current, dict) else None
                            current_labels = current.get("labels") if isinstance(current, dict) else None
                            same_queue_item = (
                                isinstance(current, dict)
                                and current.get("state") == "open"
                                and current.get("draft") is True
                                and isinstance(current_base, dict)
                                and isinstance(current_head, dict)
                                and isinstance(current_base.get("repo"), dict)
                                and current_base["repo"].get("full_name") == _REPOSITORY
                                and isinstance(current_head.get("repo"), dict)
                                and current_head["repo"].get("full_name") == _REPOSITORY
                                and current_base.get("ref") == base_ref
                                and current_base.get("sha") == base_sha
                                and current_head.get("ref") == head_ref
                                and isinstance(current_head.get("sha"), str)
                                and _SHA_RE.fullmatch(current_head["sha"])
                                and current_head["sha"] != head_sha
                                and isinstance(current_labels, list)
                            )
                            if not same_queue_item:
                                raise PrQueueError("PR changed beyond an eligible head update; label was not restored")
                            has_ready = any(
                                isinstance(item, dict) and item.get("name") == "tab:ready"
                                for item in current_labels
                            )
                            if not has_ready:
                                requeue_path = (
                                    f"/repos/{quote(publisher.owner, safe='')}/{quote(publisher.repo, safe='')}"
                                    f"/issues/{number}/labels"
                                )
                                requeued, _ = publisher._request(
                                    "POST", requeue_path, {"labels": ["tab:ready"]},
                                )
                                if not isinstance(requeued, list) or not any(
                                    isinstance(item, dict) and item.get("name") == "tab:ready"
                                    for item in requeued
                                ):
                                    raise PrQueueError("new PR head could not be re-queued")
                            label_removal = {"status": "requeued"}
                        except PrQueueError as exc:
                            label_removal = {"status": "failed", "error": str(exc)}
                    else:
                        if ready_after_delete:
                            label_removal = {
                                "status": "failed",
                                "error": "tab:ready remained present after the removal request",
                            }
                        else:
                            label_removal = {"status": "removed"}
        return {"comment_url": payload["html_url"], "label_removal": label_removal}
    except PrQueueError as exc:
        raise SmokeError("smoke receipt publication failed closed") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Manually execute only the byte-pinned TAB smoke file from one queued PR"
    )
    parser.add_argument("--repository", required=True)
    parser.add_argument("--pr-number", required=True, type=int)
    parser.add_argument("--head-sha", required=True)
    parser.add_argument("--token-file", required=True, type=Path)
    parser.add_argument(
        "--publisher-token-file", type=Path,
        default=Path("~/.config/termoose/github-pr-publisher.token"),
    )
    args = parser.parse_args(argv)
    try:
        if args.repository != _REPOSITORY:
            raise SmokeError("repository is not in the local allowlist")
        if type(args.pr_number) is not int or args.pr_number < 1:
            raise SmokeError("PR number is invalid")
        if not isinstance(args.head_sha, str) or not _SHA_RE.fullmatch(args.head_sha):
            raise SmokeError("expected head SHA is invalid")
        home = Path(os.environ.get("HOME", "")).expanduser()
        if not home.is_absolute():
            raise SmokeError("HOME must be absolute")
        owner, repo = _REPOSITORY.split("/", 1)
        token = read_dedicated_token(args.token_file)
        client = GitHubPrQueueClient(owner=owner, repo=repo, token=token)
        queue = client.list_ready(allowed_base_refs=("main",))
        if queue.truncated:
            raise SmokeError("PR queue is truncated; no smoke operation was started")
        matches = [item for item in queue.candidates if item.number == args.pr_number]
        if len(matches) != 1:
            raise SmokeError("selected PR is not uniquely present in the ready queue")
        candidate = matches[0]
        if (candidate.head_sha != args.head_sha or candidate.base_ref != "main"):
            raise SmokeError("selected PR head/base does not match the explicit request")
        read_publisher = GitHubPrReportPublisher(owner=owner, repo=repo, token=token)
        ready = read_publisher._verify_current_pr(
            number=candidate.number, head_ref=candidate.head_ref,
            head_sha=candidate.head_sha, base_ref=candidate.base_ref,
            base_sha=candidate.base_sha,
        )
        if not ready:
            raise SmokeError("selected PR is no longer marked tab:ready")
        marker = (
            f"<!-- termoose-tab-smoke-v1 pr={candidate.number} "
            f"head={candidate.head_sha} base={candidate.base_sha} -->"
        )
        prior_state, _ = read_publisher._find_comment(candidate.number, marker, "")
        if prior_state != "missing":
            raise SmokeError("a smoke receipt already exists or its marker conflicts")
        # This client is no longer needed; release the read PAT before the smoke.
        read_publisher.token = None
        # Validate both credentials before reserving or executing anything.
        publisher_token = read_dedicated_token(args.publisher_token_file)
        publisher = GitHubPrReportPublisher(
            owner=owner, repo=repo, token=publisher_token,
        )
        with reserve_smoke_attempt(
            home, number=candidate.number,
            head_sha=candidate.head_sha, base_sha=candidate.base_sha,
        ):
            manager = PrWorktreeManager(
                home=home, owner=owner, repo=repo, timeout_seconds=30,
                allowed_base_refs=("main",), fetch_token=token,
            )
            manager.prepare(
                number=candidate.number, head_ref=candidate.head_ref,
                head_sha=candidate.head_sha, base_ref=candidate.base_ref,
                base_sha=candidate.base_sha,
            )
            manager.fetch_token = None
            client.token = None
            token = None
            content = read_approved_smoke_blob(manager, candidate.head_sha)
            nonce = secrets.token_hex(16)
            smoke = run_approved_smoke(content, nonce=nonce)
            publication = publish_smoke_result(
                publisher, number=candidate.number, head_ref=candidate.head_ref,
                head_sha=candidate.head_sha, base_ref=candidate.base_ref,
                base_sha=candidate.base_sha, smoke=smoke,
            )
        print(json.dumps({
            "schema": "TAB-approved-smoke-v1",
            "status": "passed",
            "pull_request": candidate.number,
            "head_sha": candidate.head_sha,
            "platform": smoke["platform"],
            "nonce": nonce,
            "publication": "published",
            "comment_url": publication["comment_url"],
            "label_removal": publication["label_removal"],
            "general_execution_gate": "closed",
            "goose": "not-invoked",
        }, ensure_ascii=False, sort_keys=True))
        return 0
    except (SmokeError, PrQueueError, PrWorktreeError, OSError, ValueError) as exc:
        print(json.dumps({
            "schema": "TAB-approved-smoke-v1",
            "status": "blocked",
            "error": str(exc),
            "execution": "not-performed-or-not-verified",
            "goose": "not-invoked",
            "github_mutations": "none-unless-publication-was-confirmed",
        }, ensure_ascii=False, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
