"""Idempotent GitHub PR comment publisher for bounded TAB audit summaries.

This publisher never pushes source code. It posts a redacted report comment and
removes only the tab:ready queue label after the comment is verified.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, build_opener

from .pr_queue import _NoRedirect, _OWNER_RE, _REPO_RE, _TOKEN_RE, PrQueueError
from .pr_worktree import _safe_ref


_MAX_RESPONSE_BYTES = 1024 * 1024
_MAX_COMMENT_BYTES = 16 * 1024
_MAX_COMMENT_PAGES = 5
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_ALLOWED_AUDIT_STATUSES = {"passed", "findings", "blocked"}


@dataclass(frozen=True)
class PrPublishResult:
    status: str
    comment_url: str | None
    ready_label_removed: bool
    error: str | None = None


def _count_statuses(items: Any) -> dict[str, int]:
    counts = {"passed": 0, "failed": 0, "blocked": 0, "skipped": 0}
    if not isinstance(items, list) or len(items) > 500:
        raise PrQueueError("audit report status list is invalid")
    for item in items:
        if not isinstance(item, dict):
            raise PrQueueError("audit report status entry is invalid")
        status = item.get("status")
        if status not in counts:
            raise PrQueueError("audit report contains an unknown check status")
        counts[status] += 1
    return counts


def build_redacted_report_comment(
    *,
    owner: str,
    repo: str,
    number: int,
    head_ref: str,
    head_sha: str,
    base_ref: str,
    base_sha: str,
    report: dict[str, Any],
    auditor_version: str = "2026.12.14-r3.5.4",
    devtools_result: dict[str, Any] | None = None,
) -> str:
    """Build a bounded comment using only allowlisted metadata and counts."""
    if not isinstance(owner, str) or not _OWNER_RE.fullmatch(owner):
        raise PrQueueError("invalid repository selector")
    if not isinstance(repo, str) or not _REPO_RE.fullmatch(repo):
        raise PrQueueError("invalid repository selector")
    if type(number) is not int or number < 1:
        raise PrQueueError("invalid pull request number")
    if not _safe_ref(head_ref) or head_ref in {"main", "master"}:
        raise PrQueueError("invalid PR head ref")
    if not isinstance(head_sha, str) or not _SHA_RE.fullmatch(head_sha):
        raise PrQueueError("invalid PR head SHA")
    if not isinstance(base_sha, str) or not _SHA_RE.fullmatch(base_sha):
        raise PrQueueError("invalid PR base SHA")
    if not _safe_ref(base_ref):
        raise PrQueueError("invalid PR base ref")
    if not isinstance(auditor_version, str) or not re.fullmatch(r"20[0-9]{2}\.[0-9]{2}\.[0-9]{2}-r[0-9]+(?:\.[0-9]+)*", auditor_version):
        raise PrQueueError("invalid trusted auditor version")
    if not isinstance(report, dict) or report.get("schema") != "TAB-repository-audit-v1":
        raise PrQueueError("unexpected audit report schema")
    status = report.get("status")
    if status not in _ALLOWED_AUDIT_STATUSES:
        raise PrQueueError("unexpected audit report status")
    checks = _count_statuses(report.get("checks"))
    findings = report.get("findings")
    if not isinstance(findings, list) or len(findings) > 10000:
        raise PrQueueError("audit report findings list is invalid")
    inventory = report.get("inventory")
    if not isinstance(inventory, dict):
        raise PrQueueError("audit report inventory is invalid")
    files = inventory.get("files")
    directories = inventory.get("directories")
    total_bytes = inventory.get("bytes")
    skipped = inventory.get("skipped")
    numeric = (files, directories, total_bytes, skipped)
    if any(type(value) is not int or value < 0 for value in numeric):
        raise PrQueueError("audit report inventory counters are invalid")

    secret_scan = report.get("secret_scan")
    if not isinstance(secret_scan, dict):
        raise PrQueueError("audit report secret scan summary is invalid")
    scan_counts = [
        secret_scan.get("scanned_files"),
        secret_scan.get("skipped_binary_files"),
        secret_scan.get("compressed_files_scanned"),
    ]
    if any(type(value) is not int or value < 0 for value in scan_counts):
        raise PrQueueError("audit report secret scan counters are invalid")

    devtools_profile = "none"
    devtools_lines: list[str] = []
    if devtools_result is not None:
        if not isinstance(devtools_result, dict) or devtools_result.get("schema") != "TAB-devtools-v1":
            raise PrQueueError("unexpected devtools report schema")
        devtools_profile = devtools_result.get("profile_id")
        if devtools_profile not in {"repo-validation", "router-regression", "tab-worker-regression", "ci-all"}:
            raise PrQueueError("devtools profile is not allowlisted")
        devtools_status = devtools_result.get("status")
        if devtools_status not in {"passed", "failed", "blocked"}:
            raise PrQueueError("devtools report status is invalid")
        check_items = devtools_result.get("checks", [])
        if not isinstance(check_items, (list, tuple)) or len(check_items) > 4:
            raise PrQueueError("devtools check list is invalid")
        check_summaries = []
        allowed_check_ids = {"repo-validate", "router-tests", "tab-worker-tests", "worktree-integrity"}
        for check in check_items:
            if not isinstance(check, dict) or check.get("check_id") not in allowed_check_ids:
                raise PrQueueError("devtools check entry is invalid")
            check_status = check.get("status")
            if check_status not in {"passed", "failed", "blocked"}:
                raise PrQueueError("devtools check status is invalid")
            exit_code = check.get("exit_code")
            if exit_code is not None and type(exit_code) is not int:
                raise PrQueueError("devtools exit code is invalid")
            check_summaries.append(
                f"{check['check_id']}:{check_status}" +
                (f"(exit {exit_code})" if exit_code is not None else "")
            )
        devtools_lines = [
            f"- Test profile: {devtools_profile} — {devtools_status}",
            f"- Test checks: {', '.join(check_summaries) if check_summaries else 'none completed'}",
        ]

    marker = f"<!-- termoose-tab-report-v1 pr={number} head={head_sha} base={base_sha} auditor={auditor_version} profile={devtools_profile} -->"
    body = "\n".join([
        marker,
        "## TAB — verifica read-only",
        "",
        f"- Repository: {owner}/{repo}",
        f"- Pull request: #{number}",
        f"- Branch verificato: {head_ref}",
        f"- Commit verificato: {head_sha}",
        f"- Base verificata: {base_ref} ({base_sha})",
        f"- Esito audit: **{status}**",
        f"- Inventario: {files} file, {directories} directory, {total_bytes} byte; skipped: {skipped}",
        f"- Check: {checks['passed']} passed, {checks['failed']} failed, {checks['blocked']} blocked, {checks['skipped']} skipped",
        f"- Finding: {len(findings)}",
        f"- Secret scan: {scan_counts[0]} file analizzati, {scan_counts[1]} binari saltati, {scan_counts[2]} archivi compressi analizzati",
        *devtools_lines,
        "",
        "Il report è legato allo SHA indicato. I dettagli sensibili e i percorsi dei file non sono inclusi in questo commento.",
        "L'audit è euristico e non costituisce una garanzia di assenza di segreti o vulnerabilità.",
    ])
    if len(body.encode("utf-8")) > _MAX_COMMENT_BYTES:
        raise PrQueueError("redacted audit comment exceeded the local size limit")
    return body


def _safe_endpoint_label(path: str) -> str:
    """Map internally constructed API paths to non-sensitive endpoint labels."""
    route = path.split("?", 1)[0]
    if re.fullmatch(r"/repos/[^/]+/[^/]+/pulls/[1-9][0-9]*", route):
        return "pull-request"
    if re.fullmatch(r"/repos/[^/]+/[^/]+/issues/[1-9][0-9]*/comments", route):
        return "issue-comments"
    if re.fullmatch(r"/repos/[^/]+/[^/]+/issues/[1-9][0-9]*/labels(?:/[^/]+)?", route):
        return "issue-labels"
    return "other"


def _safe_request_id(headers: Any) -> str | None:
    value = headers.get("X-GitHub-Request-Id", "") if hasattr(headers, "get") else ""
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9-]{1,64}", value):
        return value
    return None


def _safe_github_error_message(exc: HTTPError, token: str) -> str:
    """Extract only GitHub's bounded JSON message; never expose raw error bodies."""
    try:
        raw = exc.read(4096)
        payload = json.loads(raw.decode("utf-8"))
    except (AttributeError, OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError):
        payload = None
    message = payload.get("message") if isinstance(payload, dict) else None
    if not isinstance(message, str) or not message.strip():
        return "no structured GitHub error message"
    message = message.replace(token, "[REDACTED]")
    message = re.sub(
        r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b",
        "[REDACTED]",
        message,
    )
    message = " ".join("".join(ch for ch in message if ch.isprintable()).split())
    return message[:240] or "no structured GitHub error message"


def reconcile_ambiguous_label_delete(
    publisher: "GitHubPrReportPublisher",
    *,
    number: int,
    head_ref: str,
    head_sha: str,
    base_ref: str,
    base_sha: str,
) -> dict[str, str]:
    """Reconcile uncertain label deletion and requeue only an eligible new head."""
    repository = getattr(publisher, "repository", f"{publisher.owner}/{publisher.repo}")
    current_path = (
        f"/repos/{quote(publisher.owner, safe='')}/{quote(publisher.repo, safe='')}"
        f"/pulls/{number}"
    )
    try:
        current, _ = publisher._request("GET", current_path)
    except PrQueueError:
        return {"status": "failed", "error": "label delete outcome is uncertain; PR state could not be reconciled"}

    base = current.get("base") if isinstance(current, dict) else None
    head = current.get("head") if isinstance(current, dict) else None
    labels = current.get("labels") if isinstance(current, dict) else None
    eligible = (
        isinstance(current, dict)
        and current.get("state") == "open"
        and current.get("draft") is True
        and isinstance(base, dict)
        and isinstance(head, dict)
        and isinstance(base.get("repo"), dict)
        and base["repo"].get("full_name") == repository
        and isinstance(head.get("repo"), dict)
        and head["repo"].get("full_name") == repository
        and base.get("ref") == base_ref
        and base.get("sha") == base_sha
        and head.get("ref") == head_ref
        and isinstance(head.get("sha"), str)
        and _SHA_RE.fullmatch(head["sha"])
        and isinstance(labels, list)
    )
    if not eligible:
        return {"status": "failed", "error": "label delete outcome is uncertain; PR is no longer an eligible queue item"}
    has_ready = any(
        isinstance(label, dict) and label.get("name") == "tab:ready"
        for label in labels
    )
    current_head_sha = head["sha"]
    if current_head_sha == head_sha:
        if has_ready:
            return {"status": "failed", "error": "label delete outcome is uncertain; tab:ready remains present"}
        return {"status": "removed"}

    if has_ready:
        return {"status": "requeued"}

    requeue_path = (
        f"/repos/{quote(publisher.owner, safe='')}/{quote(publisher.repo, safe='')}"
        f"/issues/{number}/labels"
    )
    try:
        requeued, _ = publisher._request("POST", requeue_path, {"labels": ["tab:ready"]})
    except PrQueueError:
        try:
            after, _ = publisher._request("GET", current_path)
        except PrQueueError:
            return {"status": "failed", "error": "new PR head is eligible but label restoration could not be reconciled"}
        after_head = after.get("head") if isinstance(after, dict) else None
        after_labels = after.get("labels") if isinstance(after, dict) else None
        still_eligible = (
            isinstance(after, dict) and after.get("state") == "open" and after.get("draft") is True
            and isinstance(after.get("base"), dict)
            and after["base"].get("ref") == base_ref and after["base"].get("sha") == base_sha
            and isinstance(after["base"].get("repo"), dict)
            and after["base"]["repo"].get("full_name") == repository
            and isinstance(after_head, dict) and after_head.get("ref") == head_ref
            and isinstance(after_head.get("sha"), str)
            and _SHA_RE.fullmatch(after_head["sha"])
            and after_head.get("sha") != head_sha
            and isinstance(after_head.get("repo"), dict)
            and after_head["repo"].get("full_name") == repository
            and isinstance(after_labels, list)
        )
        restored = still_eligible and any(
            isinstance(label, dict) and label.get("name") == "tab:ready"
            for label in after_labels
        )
        if restored:
            return {"status": "requeued"}
        return {"status": "failed", "error": "new PR head is eligible but tab:ready restoration was not confirmed"}
    if not isinstance(requeued, list) or not any(
        isinstance(item, dict) and item.get("name") == "tab:ready" for item in requeued
    ):
        return {"status": "failed", "error": "new PR head is eligible but tab:ready restoration was not verified"}
    return {"status": "requeued"}


class GitHubPrReportPublisher:
    """Publish a redacted PR audit comment, then remove only tab:ready."""

    def __init__(
        self,
        *,
        owner: str,
        repo: str,
        token: str,
        timeout_seconds: int = 10,
        opener: Any | None = None,
    ):
        if not isinstance(owner, str) or not _OWNER_RE.fullmatch(owner):
            raise PrQueueError("invalid repository selector")
        if not isinstance(repo, str) or not _REPO_RE.fullmatch(repo):
            raise PrQueueError("invalid repository selector")
        if not isinstance(token, str) or not _TOKEN_RE.fullmatch(token):
            raise PrQueueError("invalid dedicated fine-grained PAT")
        if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 30:
            raise PrQueueError("timeout_seconds must be in 1..30")
        self.owner = owner
        self.repo = repo
        self.repository = f"{owner}/{repo}"
        self.token = token
        self.timeout_seconds = timeout_seconds
        self.opener = opener or build_opener(_NoRedirect())

    def _validate_request_target(
        self, method: str, path: str, payload: dict[str, Any] | None,
    ) -> None:
        """Enforce the publisher's narrow GitHub API method/path/payload allowlist."""
        if method not in {"GET", "POST", "DELETE"}:
            raise PrQueueError("unsupported GitHub API method")
        if not isinstance(path, str) or len(path) > 512 or not path.startswith("/"):
            raise PrQueueError("GitHub publisher request path is invalid")
        prefix = (
            f"/repos/{quote(self.owner, safe='')}/{quote(self.repo, safe='')}"
        )
        pull_read = re.fullmatch(
            re.escape(prefix) + r"/pulls/[1-9][0-9]{0,9}", path,
        ) is not None
        comments_read = re.fullmatch(
            re.escape(prefix)
            + r"/issues/[1-9][0-9]{0,9}/comments\?per_page=100&page=[1-5]",
            path,
        ) is not None
        comments_write = re.fullmatch(
            re.escape(prefix) + r"/issues/[1-9][0-9]{0,9}/comments", path,
        ) is not None
        labels_write = re.fullmatch(
            re.escape(prefix) + r"/issues/[1-9][0-9]{0,9}/labels", path,
        ) is not None
        ready_label_delete = re.fullmatch(
            re.escape(prefix)
            + r"/issues/[1-9][0-9]{0,9}/labels/tab%3Aready",
            path,
        ) is not None

        if method == "GET" and (pull_read or comments_read):
            if payload is not None:
                raise PrQueueError("GET publisher requests cannot include a payload")
            return
        if method == "POST" and comments_write:
            if (not isinstance(payload, dict) or set(payload) != {"body"}
                    or not isinstance(payload.get("body"), str)):
                raise PrQueueError("publisher comment payload is invalid")
            try:
                size = len(payload["body"].encode("utf-8"))
            except UnicodeEncodeError:
                raise PrQueueError("publisher comment payload is invalid") from None
            if not 1 <= size <= _MAX_COMMENT_BYTES:
                raise PrQueueError("publisher comment payload exceeds its size limit")
            return
        if method == "POST" and labels_write:
            if payload != {"labels": ["tab:ready"]}:
                raise PrQueueError("publisher may add only the tab:ready label")
            return
        if method == "DELETE" and ready_label_delete and payload is None:
            return
        raise PrQueueError("GitHub publisher request is outside the local API allowlist")

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> tuple[Any, Any]:
        self._validate_request_target(method, path, payload)
        body = None if payload is None else json.dumps(payload, separators=(",", ":")).encode("utf-8")
        request = Request(
            "https://api.github.com" + path,
            data=body,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "Termoose-TAB-PR-Report",
                **({"Content-Type": "application/json"} if body is not None else {}),
            },
            method=method,
        )
        try:
            response = self.opener.open(request, timeout=self.timeout_seconds)
            with response:
                raw = response.read(_MAX_RESPONSE_BYTES + 1)
                headers = response.headers
        except HTTPError as exc:
            if method == "DELETE" and exc.code == 404:
                return None, {"status": 404}
            endpoint = _safe_endpoint_label(path)
            request_id = _safe_request_id(exc.headers)
            message = _safe_github_error_message(exc, self.token)
            request_ref = request_id if request_id is not None else "unavailable"
            raise PrQueueError(
                f"GitHub API {method} {endpoint} returned HTTP {exc.code}; "
                f"request_id={request_ref}; message={message}"
            ) from None
        except (URLError, TimeoutError, OSError):
            raise PrQueueError("GitHub report publication request failed or timed out") from None
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise PrQueueError("GitHub report publication response exceeded its size limit")
        if method == "DELETE":
            return None, {"status": 204}
        try:
            decoded = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise PrQueueError("GitHub report publication returned invalid JSON") from None
        return decoded, headers

    def _find_comment(self, number: int, marker: str, expected_body: str) -> tuple[str, str | None]:
        found_url: str | None = None
        found = 0
        for page in range(1, _MAX_COMMENT_PAGES + 1):
            path = f"/repos/{quote(self.owner, safe='')}/{quote(self.repo, safe='')}/issues/{number}/comments?per_page=100&page={page}"
            payload, headers = self._request("GET", path)
            if not isinstance(payload, list) or len(payload) > 100:
                raise PrQueueError("GitHub PR comments response has an invalid shape")
            for item in payload:
                if not isinstance(item, dict) or not isinstance(item.get("body"), str):
                    raise PrQueueError("GitHub PR comment entry has an invalid shape")
                if marker in item["body"]:
                    found += 1
                    if item["body"] != expected_body:
                        return "conflict", None
                    url = item.get("html_url")
                    if not isinstance(url, str) or not url.startswith(
                        f"https://github.com/{self.repository}/pull/{number}#issuecomment-"
                    ):
                        return "conflict", None
                    found_url = url
            link = headers.get("Link", "") if hasattr(headers, "get") else ""
            has_next = isinstance(link, str) and 'rel="next"' in link
            if not has_next:
                break
            if page == _MAX_COMMENT_PAGES:
                raise PrQueueError("GitHub PR comment history exceeds the bounded lookup window")
        if found > 1:
            return "conflict", None
        if found == 1:
            return "found", found_url
        return "missing", None

    def _verify_current_pr(
        self, *, number: int, head_ref: str, head_sha: str, base_ref: str, base_sha: str,
    ) -> bool:
        path = f"/repos/{quote(self.owner, safe='')}/{quote(self.repo, safe='')}/pulls/{number}"
        payload, _ = self._request("GET", path)
        if not isinstance(payload, dict) or payload.get("state") != "open" or payload.get("draft") is not True:
            raise PrQueueError("PR is no longer an open draft")
        base = payload.get("base")
        head = payload.get("head")
        if not isinstance(base, dict) or not isinstance(head, dict):
            raise PrQueueError("current PR refs are unavailable")
        base_repo = base.get("repo")
        head_repo = head.get("repo")
        if (not isinstance(base_repo, dict) or base_repo.get("full_name") != self.repository
                or not isinstance(head_repo, dict) or head_repo.get("full_name") != self.repository):
            raise PrQueueError("current PR no longer targets the allowlisted repository")
        if (base.get("ref") != base_ref or base.get("sha") != base_sha
                or head.get("ref") != head_ref or head.get("sha") != head_sha):
            raise PrQueueError("PR head or base changed during verification")
        labels = payload.get("labels")
        if not isinstance(labels, list):
            raise PrQueueError("current PR labels are unavailable")
        names = {item.get("name") for item in labels if isinstance(item, dict) and isinstance(item.get("name"), str)}
        return "tab:ready" in names

    def publish(
        self,
        *,
        number: int,
        head_ref: str,
        head_sha: str,
        base_ref: str,
        base_sha: str,
        report: dict[str, Any],
        auditor_version: str = "2026.12.14-r3.5.4",
        devtools_result: dict[str, Any] | None = None,
    ) -> PrPublishResult:
        body = build_redacted_report_comment(
            owner=self.owner, repo=self.repo, number=number,
            head_ref=head_ref, head_sha=head_sha, base_ref=base_ref, base_sha=base_sha,
            report=report, auditor_version=auditor_version, devtools_result=devtools_result,
        )
        marker = body.split("\n", 1)[0]
        try:
            ready_label_present = self._verify_current_pr(
                number=number, head_ref=head_ref, head_sha=head_sha,
                base_ref=base_ref, base_sha=base_sha,
            )
            state, comment_url = self._find_comment(number, marker, body)
        except PrQueueError as exc:
            return PrPublishResult("uncertain", None, False, str(exc))
        if state == "conflict":
            return PrPublishResult("uncertain", None, False, "existing report marker conflicts")
        if state == "missing":
            if not ready_label_present:
                return PrPublishResult("uncertain", None, False, "PR is not marked tab:ready")
            path = f"/repos/{quote(self.owner, safe='')}/{quote(self.repo, safe='')}/issues/{number}/comments"
            post_error = None
            try:
                payload, _ = self._request("POST", path, {"body": body})
            except PrQueueError as exc:
                post_error = str(exc)
                payload = None
            # A POST response can be lost after GitHub has stored the comment.
            # Read back the exact marker/body; never retry an uncertain POST.
            try:
                receipt_state, receipt_url = self._find_comment(number, marker, body)
            except PrQueueError as exc:
                detail = post_error or str(exc)
                return PrPublishResult("uncertain", None, False, f"report comment publication could not be reconciled: {detail}")
            if receipt_state != "found" or receipt_url is None:
                detail = post_error or "GitHub report comment was not found exactly once after publication"
                return PrPublishResult("uncertain", None, False, detail)
            expected_prefix = f"https://github.com/{self.repository}/pull/{number}#issuecomment-"
            if not receipt_url.startswith(expected_prefix):
                return PrPublishResult("uncertain", None, False, "GitHub report comment read-back URL could not be verified")
            comment_url = receipt_url

        try:
            still_ready = self._verify_current_pr(
                number=number, head_ref=head_ref, head_sha=head_sha,
                base_ref=base_ref, base_sha=base_sha,
            )
        except PrQueueError as exc:
            return PrPublishResult("partial", comment_url, False, str(exc))
        if not still_ready and ready_label_present:
            return PrPublishResult("partial", comment_url, False, "PR readiness changed after comment publication")
        if not still_ready:
            return PrPublishResult(
                status="already_published" if state == "found" else "published",
                comment_url=comment_url,
                ready_label_removed=True,
            )

        label_path = (
            f"/repos/{quote(self.owner, safe='')}/{quote(self.repo, safe='')}"
            f"/issues/{number}/labels/{quote('tab:ready', safe='')}"
        )
        try:
            self._request("DELETE", label_path)
        except PrQueueError as exc:
            # DELETE may have succeeded even when its response was lost. Reconcile
            # before returning, using the same eligibility checks as the smoke path.
            reconciliation = reconcile_ambiguous_label_delete(
                self, number=number, head_ref=head_ref, head_sha=head_sha,
                base_ref=base_ref, base_sha=base_sha,
            )
            if reconciliation["status"] == "removed":
                return PrPublishResult(
                    "published" if state == "missing" else "already_published",
                    comment_url, True,
                )
            if reconciliation["status"] == "requeued":
                return PrPublishResult(
                    "partial", comment_url, False,
                    "tab:ready was restored for the new eligible head after an ambiguous DELETE",
                )
            return PrPublishResult(
                "partial", comment_url, False,
                reconciliation.get("error", str(exc)),
            )
        try:
            ready_after_delete = self._verify_current_pr(
                number=number, head_ref=head_ref, head_sha=head_sha,
                base_ref=base_ref, base_sha=base_sha,
            )
        except PrQueueError as exc:
            reconciliation = reconcile_ambiguous_label_delete(
                self, number=number, head_ref=head_ref, head_sha=head_sha,
                base_ref=base_ref, base_sha=base_sha,
            )
            if reconciliation["status"] == "removed":
                return PrPublishResult(
                    "published" if state == "missing" else "already_published",
                    comment_url, True,
                )
            return PrPublishResult(
                "partial", comment_url, False,
                reconciliation.get("error", str(exc)),
            )
        if ready_after_delete:
            return PrPublishResult("partial", comment_url, False, "tab:ready label could not be removed")
        return PrPublishResult(
            status="already_published" if state == "found" else "published",
            comment_url=comment_url,
            ready_label_removed=True,
        )
