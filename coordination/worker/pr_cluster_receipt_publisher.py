"""POST-only transport for one canonical TAB PR receipt comment.

The client exposes no generic HTTP method, GET, DELETE, label, retry, queue,
grant, dispatcher or polling capability. Read-back is delegated to the separate
anonymous GET-only adapter.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .pr_cluster_protocol import ProtocolError
from .pr_cluster_receipt_transport import (
    MAX_RECEIPT_COMMENT_BYTES,
    serialize_receipt_comment,
)

OPERATION_ID = "tab.pr.publish_receipt.v1"
_PUBLISH_SCHEMA = "TAB-pr-receipt-publish-v1"
_API_ROOT = "https://api.github.com"
_MAX_RESPONSE_BYTES = 64 * 1024
_OWNER_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_COMMENT_ID_RE = re.compile(r"^[1-9][0-9]{0,19}$")


class ReceiptPublisherError(ProtocolError):
    """The local receipt publication request is invalid."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True, slots=True)
class ReceiptPostResult:
    """Sanitized outcome of exactly one comment POST attempt."""

    schema: str
    operation_id: str
    status: str
    pull_request_number: int
    http_status: int | None
    comment_url: str | None
    reason: str | None


class GitHubReceiptCommentPublisher:
    """Fixed-endpoint GitHub client that can POST only a validated receipt."""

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
            raise ReceiptPublisherError("invalid local repository selector")
        if not isinstance(repo, str) or not _REPO_RE.fullmatch(repo):
            raise ReceiptPublisherError("invalid local repository selector")
        if (
            not isinstance(token, str) or not token or len(token) > 4096
            or not token.isascii()
            or any(ord(character) < 0x21 or ord(character) > 0x7E for character in token)
        ):
            raise ReceiptPublisherError("dedicated publisher credential is invalid")
        if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 30:
            raise ReceiptPublisherError("timeout_seconds must be in 1..30")
        self.owner = owner
        self.repo = repo
        self.repository = f"{owner}/{repo}"
        self.timeout_seconds = timeout_seconds
        self._token: str | None = token
        self.opener = opener or build_opener(_NoRedirect())

    def discard_credentials(self) -> None:
        """Drop the in-memory token reference immediately after the POST attempt."""
        self._token = None

    def post_receipt(
        self,
        *,
        request: dict[str, Any],
        receipt: dict[str, Any],
        request_validator: Any,
        receipt_validator: Any,
    ) -> ReceiptPostResult:
        """Attempt one POST to the exact issue-comments endpoint; never retry."""
        if self._token is None:
            raise ReceiptPublisherError("publisher credential is no longer available")
        if not isinstance(request, dict) or request.get("repository") != self.repository:
            raise ReceiptPublisherError("request repository does not match the local publisher")
        pull_request = request.get("pull_request")
        number = pull_request.get("number") if isinstance(pull_request, dict) else None
        if type(number) is not int or not 1 <= number <= 2_147_483_647:
            raise ReceiptPublisherError("pull request number is invalid")
        try:
            body = serialize_receipt_comment(
                request,
                receipt,
                request_validator=request_validator,
                receipt_validator=receipt_validator,
            )
        except ProtocolError as exc:
            raise ReceiptPublisherError("receipt comment failed local schema or correlation validation") from None
        if len(body.encode("utf-8")) > MAX_RECEIPT_COMMENT_BYTES:
            raise ReceiptPublisherError("receipt comment exceeded its local byte limit")

        path = (
            f"/repos/{quote(self.owner, safe='')}/{quote(self.repo, safe='')}"
            f"/issues/{number}/comments"
        )
        payload = json.dumps(
            {"body": body},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        token = self._token
        self._token = None
        request_http = Request(
            _API_ROOT + path,
            data=payload,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "Segretar-IA-TAB-Receipt-Publisher",
            },
            method="POST",
        )
        try:
            response = self.opener.open(request_http, timeout=self.timeout_seconds)
            with response:
                raw = response.read(_MAX_RESPONSE_BYTES + 1)
                status = response.getcode()
        except HTTPError as exc:
            code = exc.code if type(exc.code) is int else None
            try:
                exc.read(_MAX_RESPONSE_BYTES + 1)
            except OSError:
                pass
            finally:
                exc.close()
            # Only ordinary client rejection statuses prove the POST was
            # rejected. Timeouts, rate limits, redirects and server errors
            # remain ambiguous and must be reconciled by the GET-only reader.
            rejected = code is not None and 400 <= code < 500 and code not in {408, 409, 425, 429}
            return ReceiptPostResult(
                schema=_PUBLISH_SCHEMA,
                operation_id=OPERATION_ID,
                status="rejected" if rejected else "uncertain",
                pull_request_number=number,
                http_status=code,
                comment_url=None,
                reason=f"GitHub receipt POST returned HTTP {code}" if code is not None else "GitHub receipt POST was rejected",
            )
        except (URLError, TimeoutError, OSError):
            return ReceiptPostResult(
                schema=_PUBLISH_SCHEMA,
                operation_id=OPERATION_ID,
                status="uncertain",
                pull_request_number=number,
                http_status=None,
                comment_url=None,
                reason="GitHub receipt POST failed or timed out; outcome is ambiguous",
            )

        if status != 201:
            return ReceiptPostResult(
                schema=_PUBLISH_SCHEMA,
                operation_id=OPERATION_ID,
                status="uncertain",
                pull_request_number=number,
                http_status=status if type(status) is int else None,
                comment_url=None,
                reason="GitHub receipt POST returned an unexpected status",
            )
        if len(raw) > _MAX_RESPONSE_BYTES:
            return ReceiptPostResult(
                schema=_PUBLISH_SCHEMA,
                operation_id=OPERATION_ID,
                status="accepted",
                pull_request_number=number,
                http_status=201,
                comment_url=None,
                reason="POST accepted; response exceeded the local byte limit and requires read-back",
            )
        try:
            response_document = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
            response_document = None
        comment_url = None
        if isinstance(response_document, dict):
            comment_id = response_document.get("id")
            candidate_url = response_document.get("html_url")
            expected_prefix = f"https://github.com/{self.owner}/{self.repo}/pull/{number}#issuecomment-"
            if (
                type(comment_id) is int and comment_id > 0
                and isinstance(candidate_url, str)
                and candidate_url.startswith(expected_prefix)
                and _COMMENT_ID_RE.fullmatch(candidate_url[len(expected_prefix):])
                and candidate_url[len(expected_prefix):] == str(comment_id)
            ):
                comment_url = candidate_url
        return ReceiptPostResult(
            schema=_PUBLISH_SCHEMA,
            operation_id=OPERATION_ID,
            status="accepted",
            pull_request_number=number,
            http_status=201,
            comment_url=comment_url,
            reason=None if comment_url is not None else "POST accepted; exact comment URL requires read-back",
        )
