"""Bounded anonymous GET-only read-back for one TAB PR receipt.

This adapter reads comments for one explicitly selected PR. It has no token,
publisher, retry, label, grant, dispatcher or polling capability.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .pr_cluster_protocol import ProtocolError
from .pr_cluster_receipt_transport import (
    find_receipt_comment,
    parse_receipt_comment,
)

OPERATION_ID = "tab.pr.reconcile_receipt.v1"
READBACK_SCHEMA = "TAB-pr-receipt-readback-v1"
_API_ROOT = "https://api.github.com"
_MAX_RESPONSE_BYTES = 1024 * 1024
_MAX_TOTAL_RESPONSE_BYTES = 5 * _MAX_RESPONSE_BYTES
_MAX_COMMENT_PAGES = 5
_MAX_COMMENTS_PER_PAGE = 100
_OWNER_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")


class ReceiptReadbackError(ProtocolError):
    """The bounded receipt read-back could not safely complete."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True, slots=True)
class ReceiptReadbackResult:
    """Sanitized outcome; a found receipt remains explicitly self-reported."""

    schema: str
    operation_id: str
    status: str
    repository: str | None
    pull_request_number: int | None
    request_id: str | None
    pages_scanned: int
    comments_scanned: int
    response_bytes: int
    provenance: str
    receipt: dict[str, Any] | None
    reason: str | None


class GitHubReceiptReadbackClient:
    """Anonymous GitHub REST client with one fixed GET endpoint allowlist."""

    def __init__(
        self,
        *,
        owner: str,
        repo: str,
        timeout_seconds: int = 10,
        opener: Any | None = None,
    ):
        if not isinstance(owner, str) or not _OWNER_RE.fullmatch(owner):
            raise ReceiptReadbackError("invalid local repository selector")
        if not isinstance(repo, str) or not _REPO_RE.fullmatch(repo):
            raise ReceiptReadbackError("invalid local repository selector")
        if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 30:
            raise ReceiptReadbackError("timeout_seconds must be in 1..30")
        self.owner = owner
        self.repo = repo
        self.repository = f"{owner}/{repo}"
        self.timeout_seconds = timeout_seconds
        self.opener = opener or build_opener(_NoRedirect())

    def get_comments_page(
        self, *, number: int, page: int,
    ) -> tuple[Any, Any, int]:
        """GET one exact page; returns decoded JSON, headers and response bytes."""
        if type(number) is not int or not 1 <= number <= 2_147_483_647:
            raise ReceiptReadbackError("pull request number is invalid")
        if type(page) is not int or not 1 <= page <= _MAX_COMMENT_PAGES + 1:
            raise ReceiptReadbackError("comment page is outside the local bound")
        prefix = (
            f"/repos/{quote(self.owner, safe='')}/{quote(self.repo, safe='')}"
            f"/issues/{number}/comments"
        )
        query = urlencode({
            "per_page": _MAX_COMMENTS_PER_PAGE,
            "page": page,
            "sort": "created",
            "direction": "desc",
        })
        path = f"{prefix}?{query}"
        request = Request(
            _API_ROOT + path,
            headers={
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "Segretar-IA-TAB-Receipt-Readback",
            },
            method="GET",
        )
        try:
            response = self.opener.open(request, timeout=self.timeout_seconds)
            with response:
                raw = response.read(_MAX_RESPONSE_BYTES + 1)
                headers = response.headers
                status = response.getcode()
        except HTTPError:
            raise ReceiptReadbackError("GitHub receipt read-back returned an HTTP error or redirect") from None
        except (URLError, TimeoutError, OSError):
            raise ReceiptReadbackError("GitHub receipt read-back failed or timed out") from None
        if status != 200:
            raise ReceiptReadbackError("GitHub receipt read-back returned an unexpected status")
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise ReceiptReadbackError("GitHub receipt read-back response exceeded its byte limit")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
            raise ReceiptReadbackError("GitHub receipt read-back returned invalid JSON") from None
        return payload, headers, len(raw)


def _next_page(
    headers: Any,
    *,
    owner: str,
    repo: str,
    number: int,
    current_page: int,
) -> int | None:
    raw_link = headers.get("Link", "") if hasattr(headers, "get") else ""
    if raw_link in (None, ""):
        return None
    if not isinstance(raw_link, str) or len(raw_link) > 8192:
        raise ReceiptReadbackError("GitHub pagination header is invalid")
    expected_path = (
        f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}"
        f"/issues/{number}/comments"
    )
    next_pages: list[int] = []
    for part in raw_link.split(","):
        match = re.fullmatch(
            r'\s*<([^<>]+)>\s*((?:;\s*[A-Za-z][A-Za-z0-9_-]*\s*=\s*(?:"[^"]*"|[A-Za-z0-9_-]+)\s*)+)',
            part,
        )
        if match is None:
            raise ReceiptReadbackError("GitHub pagination header is malformed")
        target, parameters = match.groups()
        rel_match = re.search(r'(?:^|;)\s*rel\s*=\s*"?([A-Za-z0-9_-]+)"?', parameters)
        if rel_match is None:
            raise ReceiptReadbackError("GitHub pagination relation is missing")
        if rel_match.group(1) != "next":
            continue
        parsed = urlsplit(target)
        if (
            parsed.scheme != "https"
            or parsed.hostname != "api.github.com"
            or parsed.port not in (None, 443)
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
            or parsed.path != expected_path
        ):
            raise ReceiptReadbackError("GitHub next-page URL is outside the fixed endpoint")
        try:
            pairs = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True)
        except ValueError:
            raise ReceiptReadbackError("GitHub next-page query is malformed") from None
        if len(pairs) != 4 or len({key for key, _ in pairs}) != 4:
            raise ReceiptReadbackError("GitHub next-page query has unexpected parameters")
        query = dict(pairs)
        if (
            query.get("per_page") != str(_MAX_COMMENTS_PER_PAGE)
            or query.get("sort") != "created"
            or query.get("direction") != "desc"
            or not re.fullmatch(r"[1-9][0-9]*", query.get("page", ""))
        ):
            raise ReceiptReadbackError("GitHub next-page query is not allowlisted")
        next_page = int(query["page"])
        if next_page != current_page + 1:
            raise ReceiptReadbackError("GitHub pagination is not sequential")
        next_pages.append(next_page)
    if len(next_pages) > 1:
        raise ReceiptReadbackError("GitHub pagination contains multiple next pages")
    return next_pages[0] if next_pages else None


def _validate_request(
    request: Any, validator: Any, *, owner: str, repo: str, number: int,
) -> str:
    if not isinstance(request, dict):
        raise ReceiptReadbackError("request document is invalid")
    validate = getattr(validator, "validate", None)
    if not callable(validate):
        raise ReceiptReadbackError("request schema validator is unavailable")
    try:
        validate(request)
    except Exception:
        raise ReceiptReadbackError("request document does not match its schema") from None
    if request.get("repository") != f"{owner}/{repo}":
        raise ReceiptReadbackError("request repository does not match local selection")
    pull_request = request.get("pull_request")
    if not isinstance(pull_request, dict) or pull_request.get("number") != number:
        raise ReceiptReadbackError("request PR number does not match local selection")
    request_id = request.get("request_id")
    try:
        find_receipt_comment((), request_id)
    except ProtocolError:
        raise ReceiptReadbackError("request identifier is invalid") from None
    return request_id


def _result(
    *,
    status: str,
    owner: str | None,
    repo: str | None,
    number: int | None,
    request_id: str | None,
    pages: int = 0,
    comments: int = 0,
    response_bytes: int = 0,
    receipt: dict[str, Any] | None = None,
    reason: str | None = None,
) -> ReceiptReadbackResult:
    repository = f"{owner}/{repo}" if owner and repo else None
    return ReceiptReadbackResult(
        schema=READBACK_SCHEMA,
        operation_id=OPERATION_ID,
        status=status,
        repository=repository,
        pull_request_number=number,
        request_id=request_id,
        pages_scanned=pages,
        comments_scanned=comments,
        response_bytes=response_bytes,
        provenance="self-reported",
        receipt=receipt,
        reason=reason,
    )


def readback_receipt(
    *,
    client: GitHubReceiptReadbackClient,
    owner: str,
    repo: str,
    number: int,
    request: dict[str, Any],
    request_validator: Any,
    receipt_validator: Any,
) -> ReceiptReadbackResult:
    """Reconcile one receipt using a complete, bounded, anonymous GET-only scan.

    A missing result requires a complete scan. If a next page remains at the
    five-page cap, the result is incomplete even when a marker was observed.
    GitHub pagination is not an atomic snapshot: concurrent comment creation or
    deletion can shift page boundaries. Statuses describe the observations made
    across the bounded responses, not a transactional uniqueness guarantee.
    A malformed or duplicate candidate is conflict; transport/shape failures
    are blocked.
    """
    pages = 0
    comments = 0
    response_bytes = 0
    request_id: str | None = None
    try:
        if not isinstance(owner, str) or not _OWNER_RE.fullmatch(owner):
            raise ReceiptReadbackError("invalid local repository selector")
        if not isinstance(repo, str) or not _REPO_RE.fullmatch(repo):
            raise ReceiptReadbackError("invalid local repository selector")
        if type(number) is not int or not 1 <= number <= 2_147_483_647:
            raise ReceiptReadbackError("pull request number is invalid")
        if (
            not isinstance(client, GitHubReceiptReadbackClient)
            and not callable(getattr(client, "get_comments_page", None))
        ):
            raise ReceiptReadbackError("read-back client is invalid")
        if getattr(client, "repository", None) != f"{owner}/{repo}":
            raise ReceiptReadbackError("read-back client repository does not match local selection")
        if getattr(client, "token", None) is not None:
            raise ReceiptReadbackError("read-back client must not carry credentials")
        request_id = _validate_request(
            request, request_validator, owner=owner, repo=repo, number=number
        )
        if not callable(getattr(receipt_validator, "validate", None)):
            raise ReceiptReadbackError("receipt schema validator is unavailable")
        bodies: list[str] = []
        page = 1
        while True:
            payload, headers, byte_count = client.get_comments_page(
                number=number, page=page
            )
            if type(byte_count) is not int or not 0 <= byte_count <= _MAX_RESPONSE_BYTES:
                raise ReceiptReadbackError("GitHub response byte count is invalid")
            response_bytes += byte_count
            if response_bytes > _MAX_TOTAL_RESPONSE_BYTES:
                raise ReceiptReadbackError("GitHub total response budget exceeded")
            if not isinstance(payload, list) or len(payload) > _MAX_COMMENTS_PER_PAGE:
                raise ReceiptReadbackError("GitHub PR comments page has an invalid shape")
            for item in payload:
                if not isinstance(item, dict) or not isinstance(item.get("body"), str):
                    raise ReceiptReadbackError("GitHub PR comment entry has an invalid shape")
                bodies.append(item["body"])
            comments += len(payload)
            pages += 1
            next_page = _next_page(
                headers, owner=owner, repo=repo, number=number,
                current_page=page,
            )
            if next_page is None:
                break
            if pages >= _MAX_COMMENT_PAGES:
                return _result(
                    status="incomplete", owner=owner, repo=repo, number=number,
                    request_id=request_id, pages=pages, comments=comments,
                    response_bytes=response_bytes,
                    reason="page limit reached while a next page remains",
                )
            page = next_page

        try:
            selected = find_receipt_comment(bodies, request_id)
        except ProtocolError:
            return _result(
                status="conflict", owner=owner, repo=repo, number=number,
                request_id=request_id, pages=pages, comments=comments,
                response_bytes=response_bytes,
                reason="multiple matching receipt markers",
            )
        if selected is None:
            return _result(
                status="missing", owner=owner, repo=repo, number=number,
                request_id=request_id, pages=pages, comments=comments,
                response_bytes=response_bytes,
            )
        try:
            receipt = parse_receipt_comment(
                selected, request,
                request_validator=request_validator,
                receipt_validator=receipt_validator,
            )
        except ProtocolError:
            return _result(
                status="conflict", owner=owner, repo=repo, number=number,
                request_id=request_id, pages=pages, comments=comments,
                response_bytes=response_bytes,
                reason="matching receipt marker has an invalid or uncorrelated envelope",
            )
        return _result(
            status="found", owner=owner, repo=repo, number=number,
            request_id=request_id, pages=pages, comments=comments,
            response_bytes=response_bytes, receipt=receipt,
        )
    except Exception:
        return _result(
            status="blocked", owner=owner if isinstance(owner, str) else None,
            repo=repo if isinstance(repo, str) else None,
            number=number if type(number) is int else None,
            request_id=request_id, pages=pages, comments=comments,
            response_bytes=response_bytes,
            reason="read-back blocked by a local validation, transport or response error",
        )
