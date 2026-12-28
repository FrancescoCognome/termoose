"""Anonymous, bounded GitHub intake for the manual TAB PR-cluster workflow.

This module reads only the fixed repository's open issues carrying the
`tab:ready` label, resolves at most three PRs, and validates each exact pin.
It never authenticates, claims, mutates labels, executes PR code, or dispatches.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


_REPOSITORY = "FrancescoCognome/termoose"
_OWNER = "FrancescoCognome"
_REPO = "termoose"
_API_ROOT = "https://api.github.com"
_QUEUE_URL = (
    f"{_API_ROOT}/repos/{_REPOSITORY}/issues"
    "?state=open&labels=tab%3Aready&per_page=4"
)
_MAX_QUEUE_ITEMS = 3
_MAX_RESPONSE_BYTES = 1024 * 1024
_MAX_LINK_HEADER_CHARS = 8192
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_HEAD_REF_RE = re.compile(
    r"^(?!.*\.\.)(?!.*@\{)(?!.*/\.)(?!.*\.lock(?:/|$))"
    r"(?:feat|feature|fix|docs|chore)/"
    r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9_-])?"
    r"(?:/[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9_-])?)*$"
)


class QueueIntakeError(RuntimeError):
    """The bounded anonymous GitHub queue could not be read safely."""


@dataclass(frozen=True, slots=True)
class ReadyPrCandidate:
    number: int
    title: str
    url: str
    base_ref: str
    base_sha: str
    head_ref: str
    head_sha: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class QueueIntakeResult:
    status: str
    candidates: tuple[ReadyPrCandidate, ...]
    scanned: int
    truncated: bool
    reason: str | None = None


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise QueueIntakeError("GitHub JSON contains a duplicate object key")
        result[key] = value
    return result


def _has_next_page(link_header: str | None) -> bool:
    if link_header is None or link_header == "":
        return False
    if not isinstance(link_header, str) or len(link_header) > _MAX_LINK_HEADER_CHARS:
        raise QueueIntakeError("GitHub pagination metadata is invalid")
    for item in link_header.split(","):
        if not item.strip():
            raise QueueIntakeError("GitHub pagination metadata is malformed")
        match = re.search(r';\s*rel\s*=\s*"?([^";]+)"?', item, re.IGNORECASE)
        if match is None:
            raise QueueIntakeError("GitHub pagination metadata is malformed")
        if match.group(1).strip().lower() == "next":
            return True
    return False


class AnonymousPrQueueIntake:
    """Fixed-endpoint anonymous GET client; no token or caller-provided URL."""

    def __init__(self, *, timeout_seconds: int = 10, opener: Any | None = None):
        if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 30:
            raise QueueIntakeError("timeout must be an integer in 1..30 seconds")
        self.timeout_seconds = timeout_seconds
        self._opener = opener or build_opener(_NoRedirect())

    def _get_json(self, url: str) -> tuple[Any, str | None]:
        if url != _QUEUE_URL and not re.fullmatch(
            re.escape(f"{_API_ROOT}/repos/{_REPOSITORY}/pulls/")
            + r"[1-9][0-9]{0,9}",
            url,
        ):
            raise QueueIntakeError("request endpoint is outside the fixed GitHub allowlist")
        request = Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "Segretar-IA-TAB-Queue-Intake/1",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            method="GET",
        )
        try:
            response = self._opener.open(request, timeout=self.timeout_seconds)
            with response:
                status = getattr(response, "status", 200)
                if status != 200:
                    raise QueueIntakeError("GitHub returned a non-success status")
                raw = response.read(_MAX_RESPONSE_BYTES + 1)
                link_header = response.headers.get("Link") if response.headers else None
        except QueueIntakeError:
            raise
        except (HTTPError, URLError, TimeoutError, OSError):
            raise QueueIntakeError("anonymous GitHub GET failed or was redirected") from None
        if not isinstance(raw, bytes) or len(raw) > _MAX_RESPONSE_BYTES:
            raise QueueIntakeError("GitHub response exceeds the local byte limit")
        try:
            payload = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
        except (UnicodeDecodeError, ValueError):
            raise QueueIntakeError("GitHub returned invalid JSON") from None
        return payload, link_header

    @staticmethod
    def _has_ready_label(issue: dict[str, Any]) -> bool:
        labels = issue.get("labels")
        if not isinstance(labels, list):
            raise QueueIntakeError("queue issue labels have an invalid shape")
        names: list[str] = []
        for label in labels:
            if not isinstance(label, dict) or not isinstance(label.get("name"), str):
                raise QueueIntakeError("queue issue label entry has an invalid shape")
            names.append(label["name"])
        return "tab:ready" in names

    def list_ready(self) -> QueueIntakeResult:
        """Read a complete bounded queue page and validate each draft PR pin."""
        try:
            issues, link_header = self._get_json(_QUEUE_URL)
            if not isinstance(issues, list):
                raise QueueIntakeError("GitHub queue response has an invalid shape")
            if _has_next_page(link_header) or len(issues) > _MAX_QUEUE_ITEMS:
                return QueueIntakeResult(
                    "blocked", (), min(len(issues), _MAX_QUEUE_ITEMS + 1), True,
                    "queue exceeds the one-page bounded intake window",
                )
            candidates: list[ReadyPrCandidate] = []
            seen: set[int] = set()
            for issue in issues:
                if not isinstance(issue, dict):
                    raise QueueIntakeError("GitHub queue item has an invalid shape")
                if not self._has_ready_label(issue):
                    raise QueueIntakeError("GitHub queue response did not preserve the requested label filter")
                if "pull_request" not in issue:
                    continue
                number = issue.get("number")
                if type(number) is not int or not 1 <= number <= 2_147_483_647:
                    raise QueueIntakeError("queued pull request number is invalid")
                if number in seen:
                    raise QueueIntakeError("GitHub queue contains a duplicate pull request")
                seen.add(number)
                detail, detail_link = self._get_json(
                    f"{_API_ROOT}/repos/{_REPOSITORY}/pulls/{number}"
                )
                if detail_link is not None and _has_next_page(detail_link):
                    raise QueueIntakeError("pull request detail unexpectedly contains pagination")
                candidate = self._validate_pr_detail(detail, expected_number=number)
                if candidate is not None:
                    candidates.append(candidate)
            candidates.sort(key=lambda item: item.number)
            return QueueIntakeResult(
                "ready" if candidates else "empty",
                tuple(candidates),
                len(issues),
                False,
                None,
            )
        except QueueIntakeError as exc:
            return QueueIntakeResult("blocked", (), 0, False, str(exc))

    @staticmethod
    def _validate_pr_detail(payload: Any, *, expected_number: int) -> ReadyPrCandidate | None:
        if not isinstance(payload, dict):
            raise QueueIntakeError("GitHub pull request detail has an invalid shape")
        if payload.get("number") != expected_number:
            raise QueueIntakeError("GitHub pull request detail number does not match queue item")
        if payload.get("state") != "open" or payload.get("draft") is not True:
            return None
        url = f"https://github.com/{_REPOSITORY}/pull/{expected_number}"
        if payload.get("html_url") != url:
            raise QueueIntakeError("pull request URL does not match the fixed repository")
        base = payload.get("base")
        head = payload.get("head")
        if not isinstance(base, dict) or not isinstance(head, dict):
            raise QueueIntakeError("pull request base/head identity is unavailable")
        base_repo = base.get("repo")
        head_repo = head.get("repo")
        if (not isinstance(base_repo, dict) or base_repo.get("full_name") != _REPOSITORY
                or not isinstance(head_repo, dict) or head_repo.get("full_name") != _REPOSITORY):
            raise QueueIntakeError("pull request base/head repository is outside the fixed repository")
        base_ref, base_sha = base.get("ref"), base.get("sha")
        head_ref, head_sha = head.get("ref"), head.get("sha")
        if base_ref != "main" or not isinstance(base_sha, str) or not _SHA_RE.fullmatch(base_sha):
            raise QueueIntakeError("pull request base ref or SHA is invalid")
        if not isinstance(head_ref, str) or not _HEAD_REF_RE.fullmatch(head_ref):
            raise QueueIntakeError("pull request head ref is outside the local branch allowlist")
        if not isinstance(head_sha, str) or not _SHA_RE.fullmatch(head_sha):
            raise QueueIntakeError("pull request head SHA is invalid")
        title = payload.get("title")
        if not isinstance(title, str) or not 1 <= len(title) <= 500:
            raise QueueIntakeError("pull request title is invalid")
        return ReadyPrCandidate(
            number=expected_number,
            title=title,
            url=url,
            base_ref=base_ref,
            base_sha=base_sha,
            head_ref=head_ref,
            head_sha=head_sha,
        )
