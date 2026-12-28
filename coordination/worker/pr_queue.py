"""Read-only GitHub PR queue intake for the ChatGPT-led TAB alpha.

The PR is the work envelope. This module never executes task code, mutates GitHub,
checks out a repository, or invokes Goose.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


_OWNER_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,119}$")
_TOKEN_RE = re.compile(r"^github_pat_[A-Za-z0-9_]{20,500}$")
_MAX_RESPONSE_BYTES = 1024 * 1024
_MAX_TREE_ENTRIES = 10000
_MAX_TREE_FILES = 5000
_MAX_TREE_FILE_BYTES = 5 * 1024 * 1024
_MAX_TREE_TOTAL_BYTES = 50 * 1024 * 1024
_MAX_TREE_PATH_DEPTH = 32
_MAX_TREE_PATH_BYTES = 1024
_MAX_TOKEN_BYTES = 4096
_MAX_PULL_REQUESTS = 4
_API_ROOT = "https://api.github.com"
_GRAPHQL_ROOT = _API_ROOT + "/graphql"
_GRAPHQL_QUERY = """
query TabReadyPullRequests($query: String!) {
  search(query: $query, type: ISSUE, first: 4) {
    nodes {
      ... on PullRequest {
        number
        title
        url
        state
        isDraft
        labels(first: 20) {
          nodes { name }
          pageInfo { hasNextPage }
        }
        baseRefName
        baseRefOid
        headRefName
        headRefOid
        baseRepository { nameWithOwner }
        headRepository { nameWithOwner }
      }
    }
    pageInfo { hasNextPage }
  }
}
"""


class PrQueueError(RuntimeError):
    """GitHub PR queue could not be read or validated safely."""


class TokenFileError(PrQueueError):
    """Dedicated GitHub token file failed private-file validation."""


@dataclass(frozen=True)
class ReadyPullRequest:
    number: int
    title: str
    url: str
    head_ref: str
    head_sha: str
    base_ref: str
    base_sha: str
    labels: tuple[str, ...]


@dataclass(frozen=True)
class PrQueueSnapshot:
    repository: str
    candidates: tuple[ReadyPullRequest, ...]
    scanned: int
    truncated: bool


@dataclass(frozen=True)
class PrTreeSnapshot:
    commit_sha: str
    tree_sha: str
    entry_count: int
    file_count: int
    total_file_bytes: int
    max_file_bytes: int
    max_path_depth: int


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _private_directory(path: Path, *, owner_uid: int) -> None:
    try:
        info = path.lstat()
    except OSError as exc:
        raise TokenFileError("token parent directory is unavailable") from exc
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != owner_uid or info.st_mode & 0o077):
        raise TokenFileError("token parent directory is not private")


def read_dedicated_token(path: str | Path, *, home: str | Path | None = None) -> str:
    """Read a fine-grained PAT from a private file below HOME without following symlinks."""
    candidate = Path(path).expanduser()
    home_path = Path(home or os.environ.get("HOME", "")).expanduser()
    if not candidate.is_absolute() or not home_path.is_absolute():
        raise TokenFileError("token and HOME paths must be absolute")
    try:
        relative = candidate.relative_to(home_path)
    except ValueError as exc:
        raise TokenFileError("token file must be stored below HOME") from exc
    if not relative.parts or any(part in {"", ".", ".."} for part in relative.parts):
        raise TokenFileError("invalid token file path")

    uid = os.getuid()
    current = home_path
    _private_directory(current, owner_uid=uid)
    for part in relative.parts[:-1]:
        current = current / part
        _private_directory(current, owner_uid=uid)

    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise TokenFileError("platform does not expose O_NOFOLLOW")
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | nofollow
    try:
        fd = os.open(candidate, flags)
    except OSError as exc:
        raise TokenFileError("token file could not be opened safely") from exc
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != uid
                or info.st_mode & 0o077 or info.st_nlink != 1
                or info.st_size < 1 or info.st_size > _MAX_TOKEN_BYTES):
            raise TokenFileError("token file failed ownership, mode, link-count or size checks")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(_MAX_TOKEN_BYTES + 1)
        if len(raw) != info.st_size or len(raw) > _MAX_TOKEN_BYTES:
            raise TokenFileError("token file changed while being read")
    finally:
        os.close(fd)

    try:
        token = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise TokenFileError("token file must contain ASCII text") from exc
    if token.endswith("\r\n"):
        token = token[:-2]
    elif token.endswith("\n"):
        token = token[:-1]
    if not _TOKEN_RE.fullmatch(token):
        raise TokenFileError("token file does not contain a valid fine-grained PAT format")
    return token


def _label_names(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise PrQueueError("GitHub PR labels have an invalid shape")
    names: list[str] = []
    for item in value:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            raise PrQueueError("GitHub PR label entry has an invalid shape")
        name = item["name"]
        if not 1 <= len(name) <= 100:
            raise PrQueueError("GitHub PR label name is invalid")
        names.append(name)
    return tuple(sorted(set(names)))


def parse_ready_pull_requests(
    payload: Any,
    *,
    owner: str,
    repo: str,
    allowed_base_refs: tuple[str, ...] = ("main",),
    allowed_head_prefixes: tuple[str, ...] = ("feat/", "feature/", "fix/", "docs/", "chore/"),
    require_ready_label: bool = True,
) -> tuple[ReadyPullRequest, ...]:
    """Filter and validate PR entries normalised from the bounded GitHub GraphQL response."""
    if not _OWNER_RE.fullmatch(owner) or not _REPO_RE.fullmatch(repo):
        raise PrQueueError("invalid repository selector")
    if not isinstance(payload, list) or len(payload) > _MAX_PULL_REQUESTS:
        raise PrQueueError("GitHub PR list has an invalid shape or exceeds the page limit")
    repository = f"{owner}/{repo}"
    ready: list[ReadyPullRequest] = []

    for item in payload:
        if not isinstance(item, dict):
            raise PrQueueError("GitHub PR entry has an invalid shape")
        labels = _label_names(item.get("labels"))
        if require_ready_label and "tab:ready" not in labels:
            continue
        if item.get("state") != "open" or item.get("draft") is not True:
            continue
        number = item.get("number")
        if type(number) is not int or number < 1:
            raise PrQueueError("GitHub PR number is invalid")
        title = item.get("title")
        if not isinstance(title, str) or not 1 <= len(title) <= 500:
            raise PrQueueError("GitHub PR title is invalid")
        url = item.get("html_url")
        expected_url = f"https://github.com/{repository}/pull/{number}"
        if url != expected_url:
            raise PrQueueError("GitHub PR URL does not match the allowlisted repository")

        base = item.get("base")
        head = item.get("head")
        if not isinstance(base, dict) or not isinstance(head, dict):
            raise PrQueueError("GitHub PR refs are unavailable")
        base_repo = base.get("repo")
        head_repo = head.get("repo")
        if (not isinstance(base_repo, dict) or base_repo.get("full_name") != repository
                or not isinstance(head_repo, dict) or head_repo.get("full_name") != repository):
            raise PrQueueError("fork-based PRs are not accepted by the local policy")

        base_ref = base.get("ref")
        base_sha = base.get("sha")
        head_ref = head.get("ref")
        head_sha = head.get("sha")
        if (not isinstance(base_ref, str) or base_ref not in allowed_base_refs
                or not isinstance(base_sha, str) or not _SHA_RE.fullmatch(base_sha)):
            raise PrQueueError("PR base ref or SHA is not allowlisted")
        parts = head_ref.split("/") if isinstance(head_ref, str) else []
        unsafe_parts = (not parts or any(part in {"", ".", ".."} or part.startswith(".")
                                         or part.endswith(".") or part.endswith(".lock") for part in parts))
        if (not isinstance(head_ref, str) or not _BRANCH_RE.fullmatch(head_ref) or unsafe_parts
                or ".." in head_ref or "//" in head_ref
                or not any(head_ref.startswith(prefix) for prefix in allowed_head_prefixes)
                or head_ref in {"main", "master"}):
            raise PrQueueError("PR head branch is not allowlisted")
        if not isinstance(head_sha, str) or not _SHA_RE.fullmatch(head_sha):
            raise PrQueueError("PR head SHA is invalid")

        ready.append(ReadyPullRequest(
            number=number,
            title=title,
            url=url,
            head_ref=head_ref,
            head_sha=head_sha,
            base_ref=base_ref,
            base_sha=base_sha,
            labels=labels,
        ))

    return tuple(sorted(ready, key=lambda pr: pr.number))



def parse_pinned_pull_request(
    payload: Any,
    *,
    owner: str,
    repo: str,
    repository_id: int,
    number: int,
    expected_base_sha: str,
    expected_head_sha: str,
    allowed_base_refs: tuple[str, ...] = ("main",),
    allowed_head_prefixes: tuple[str, ...] = ("feat/", "feature/", "fix/", "docs/", "chore/"),
) -> ReadyPullRequest:
    """Validate one REST PR against the local repository ID and caller-pinned identity."""
    if type(repository_id) is not int or repository_id < 1:
        raise PrQueueError("numeric repository ID is invalid")
    if type(number) is not int or number < 1:
        raise PrQueueError("pull request number is invalid")
    if (not isinstance(expected_base_sha, str) or not _SHA_RE.fullmatch(expected_base_sha)
            or not isinstance(expected_head_sha, str) or not _SHA_RE.fullmatch(expected_head_sha)):
        raise PrQueueError("expected base/head SHA must be complete lowercase Git SHAs")
    if not isinstance(payload, dict) or type(payload.get("number")) is not int or payload.get("number") != number:
        raise PrQueueError("GitHub returned a different pull request number")
    for side in ("base", "head"):
        ref = payload.get(side)
        repository = ref.get("repo") if isinstance(ref, dict) else None
        if (not isinstance(repository, dict)
                or type(repository.get("id")) is not int
                or repository.get("id") != repository_id
                or repository.get("full_name") != f"{owner}/{repo}"):
            raise PrQueueError(f"PR {side} repository identity does not match the pinned numeric repository ID")
    candidates = parse_ready_pull_requests(
        [payload],
        owner=owner,
        repo=repo,
        allowed_base_refs=allowed_base_refs,
        allowed_head_prefixes=allowed_head_prefixes,
        require_ready_label=False,
    )
    if len(candidates) != 1:
        raise PrQueueError("selected PR is not open, draft, same-repository and allowlisted")
    candidate = candidates[0]
    if candidate.base_sha != expected_base_sha or candidate.head_sha != expected_head_sha:
        raise PrQueueError("live PR base/head SHA does not match the explicit pinned identity")
    return candidate



def parse_pr_tree_snapshot(payload: Any, *, commit_sha: str) -> PrTreeSnapshot:
    """Validate a recursive Git tree against conservative path and materialization budgets."""
    if not isinstance(commit_sha, str) or not _SHA_RE.fullmatch(commit_sha):
        raise PrQueueError("tree snapshot commit SHA is invalid")
    if not isinstance(payload, dict) or payload.get("truncated") is not False:
        raise PrQueueError("GitHub tree snapshot is truncated or has an invalid shape")
    tree_sha = payload.get("sha")
    entries = payload.get("tree")
    if not isinstance(tree_sha, str) or not _SHA_RE.fullmatch(tree_sha):
        raise PrQueueError("GitHub tree snapshot SHA is invalid")
    if not isinstance(entries, list) or len(entries) > _MAX_TREE_ENTRIES:
        raise PrQueueError("GitHub tree snapshot exceeds the entry-count limit")

    seen_paths: set[str] = set()
    file_count = 0
    total_file_bytes = 0
    max_file_bytes = 0
    max_path_depth = 0
    for entry in entries:
        if not isinstance(entry, dict):
            raise PrQueueError("Git tree entry has an invalid shape")
        path = entry.get("path")
        if (not isinstance(path, str) or not path or path.startswith("/")
                or "\\" in path or "\x00" in path
                or any(ord(char) < 0x20 or ord(char) == 0x7f for char in path)):
            raise PrQueueError("Git tree path is invalid")
        try:
            path_bytes = path.encode("utf-8")
        except UnicodeEncodeError:
            raise PrQueueError("Git tree path is not valid UTF-8") from None
        if len(path_bytes) > _MAX_TREE_PATH_BYTES:
            raise PrQueueError("Git tree path exceeds the path-length limit")
        parts = path.split("/")
        if any(part.lower() == ".git" for part in parts):
            raise PrQueueError("Git tree path uses the reserved .git component")
        if any(part in {"", ".", ".."} for part in parts):
            raise PrQueueError("Git tree path contains an unsafe component")
        depth = len(parts)
        max_path_depth = max(max_path_depth, depth)
        if depth > _MAX_TREE_PATH_DEPTH:
            raise PrQueueError("Git tree path exceeds the directory-depth limit")
        if path in seen_paths:
            raise PrQueueError("Git tree contains a duplicate path")
        seen_paths.add(path)

        mode = entry.get("mode")
        entry_type = entry.get("type")
        object_sha = entry.get("sha")
        if not isinstance(object_sha, str) or not _SHA_RE.fullmatch(object_sha):
            raise PrQueueError("Git tree entry object SHA is invalid")
        if entry_type == "tree" and mode == "040000":
            continue
        if entry_type != "blob" or mode not in {"100644", "100755"}:
            raise PrQueueError("Git tree contains a symlink, submodule or unsupported file mode")

        size = entry.get("size")
        if type(size) is not int or size < 0 or size > _MAX_TREE_FILE_BYTES:
            raise PrQueueError("Git tree file exceeds the per-file size limit")
        file_count += 1
        total_file_bytes += size
        max_file_bytes = max(max_file_bytes, size)
        if file_count > _MAX_TREE_FILES or total_file_bytes > _MAX_TREE_TOTAL_BYTES:
            raise PrQueueError("Git tree exceeds the aggregate file-count or byte limit")

    return PrTreeSnapshot(
        commit_sha=commit_sha,
        tree_sha=tree_sha,
        entry_count=len(entries),
        file_count=file_count,
        total_file_bytes=total_file_bytes,
        max_file_bytes=max_file_bytes,
        max_path_depth=max_path_depth,
    )


def _normalise_graphql_pr_response(payload: Any) -> tuple[list[dict[str, Any]], bool]:
    """Convert a bounded, minimal GraphQL response to the validated REST-like shape."""
    if not isinstance(payload, dict) or payload.get("errors"):
        raise PrQueueError("GitHub GraphQL response contains errors or has an invalid shape")
    data = payload.get("data")
    connection = data.get("search") if isinstance(data, dict) else None
    if not isinstance(connection, dict):
        raise PrQueueError("GitHub GraphQL PR search results are unavailable")
    nodes = connection.get("nodes")
    page_info = connection.get("pageInfo")
    if not isinstance(nodes, list) or len(nodes) > _MAX_PULL_REQUESTS:
        raise PrQueueError("GitHub GraphQL PR queue has an invalid shape or exceeds the page limit")
    if not isinstance(page_info, dict) or type(page_info.get("hasNextPage")) is not bool:
        raise PrQueueError("GitHub GraphQL pagination metadata is invalid")

    normalised: list[dict[str, Any]] = []
    for node in nodes:
        if not isinstance(node, dict):
            raise PrQueueError("GitHub GraphQL PR entry has an invalid shape")
        labels_connection = node.get("labels")
        if not isinstance(labels_connection, dict):
            raise PrQueueError("GitHub GraphQL PR labels are unavailable")
        labels_page = labels_connection.get("pageInfo")
        labels = labels_connection.get("nodes")
        if (not isinstance(labels_page, dict)
                or type(labels_page.get("hasNextPage")) is not bool
                or labels_page["hasNextPage"]):
            raise PrQueueError("GitHub GraphQL PR labels are truncated or invalid")
        if not isinstance(labels, list):
            raise PrQueueError("GitHub GraphQL PR labels have an invalid shape")
        base_repository = node.get("baseRepository")
        head_repository = node.get("headRepository")
        normalised.append({
            "number": node.get("number"),
            "title": node.get("title"),
            "html_url": node.get("url"),
            "state": node.get("state", "").lower() if isinstance(node.get("state"), str) else None,
            "draft": node.get("isDraft"),
            "labels": labels,
            "base": {
                "ref": node.get("baseRefName"),
                "sha": node.get("baseRefOid"),
                "repo": {
                    "full_name": base_repository.get("nameWithOwner")
                    if isinstance(base_repository, dict) else None
                },
            },
            "head": {
                "ref": node.get("headRefName"),
                "sha": node.get("headRefOid"),
                "repo": {
                    "full_name": head_repository.get("nameWithOwner")
                    if isinstance(head_repository, dict) else None
                },
            },
        })
    return normalised, page_info["hasNextPage"]


class GitHubPrQueueClient:
    """Read-only GitHub client; REST snapshots may be unauthenticated, GraphQL queue requires a token."""

    def __init__(
        self,
        *,
        owner: str,
        repo: str,
        token: str | None = None,
        timeout_seconds: int = 10,
        opener: Any | None = None,
    ):
        if not _OWNER_RE.fullmatch(owner) or not _REPO_RE.fullmatch(repo):
            raise PrQueueError("invalid repository selector")
        if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 30:
            raise PrQueueError("timeout_seconds must be in 1..30")
        if token is not None and (not isinstance(token, str) or not _TOKEN_RE.fullmatch(token)):
            raise PrQueueError("invalid dedicated fine-grained PAT")
        self.owner = owner
        self.repo = repo
        self.token = token
        self.timeout_seconds = timeout_seconds
        self.opener = opener or build_opener(_NoRedirect())

    def get_pinned_pr(
        self,
        *,
        number: int,
        repository_id: int,
        expected_base_sha: str,
        expected_head_sha: str,
        allowed_base_refs: tuple[str, ...] = ("main",),
    ) -> ReadyPullRequest:
        """GET one PR and reject any repository, state, base or head mismatch."""
        if type(number) is not int or number < 1:
            raise PrQueueError("pull request number is invalid")
        path = f"{_API_ROOT}/repos/{self.owner}/{self.repo}/pulls/{number}"
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Termoose-TAB-PR-Verifier",
        }
        if self.token is not None:
            headers["Authorization"] = f"Bearer {self.token}"
        request = Request(path, headers=headers, method="GET")
        try:
            response = self.opener.open(request, timeout=self.timeout_seconds)
            with response:
                raw = response.read(_MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            raise PrQueueError(f"GitHub API request failed with HTTP {exc.code}") from None
        except (URLError, TimeoutError, OSError):
            raise PrQueueError("GitHub PR lookup failed or timed out") from None
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise PrQueueError("GitHub PR response exceeded the local size limit")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise PrQueueError("GitHub PR response was not valid bounded UTF-8 JSON") from None
        return parse_pinned_pull_request(
            payload,
            owner=self.owner,
            repo=self.repo,
            repository_id=repository_id,
            number=number,
            expected_base_sha=expected_base_sha,
            expected_head_sha=expected_head_sha,
            allowed_base_refs=allowed_base_refs,
        )


    def get_tree_snapshot(self, *, commit_sha: str) -> PrTreeSnapshot:
        """Resolve a commit to its tree, then GET one bounded recursive tree snapshot."""
        if not isinstance(commit_sha, str) or not _SHA_RE.fullmatch(commit_sha):
            raise PrQueueError("tree snapshot commit SHA is invalid")
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Termoose-TAB-Tree-Snapshot",
        }
        if self.token is not None:
            headers["Authorization"] = f"Bearer {self.token}"

        def get_bounded_json(url: str, *, resource_name: str) -> Any:
            request = Request(url, headers=headers, method="GET")
            try:
                response = self.opener.open(request, timeout=self.timeout_seconds)
                with response:
                    raw = response.read(_MAX_RESPONSE_BYTES + 1)
            except HTTPError as exc:
                raise PrQueueError(
                    f"GitHub {resource_name} API request failed with HTTP {exc.code}"
                ) from None
            except (URLError, TimeoutError, OSError):
                raise PrQueueError(f"GitHub {resource_name} lookup failed or timed out") from None
            if len(raw) > _MAX_RESPONSE_BYTES:
                raise PrQueueError(f"GitHub {resource_name} response exceeded the local size limit")
            try:
                return json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise PrQueueError(
                    f"GitHub {resource_name} response was not valid bounded UTF-8 JSON"
                ) from None

        commit_url = f"{_API_ROOT}/repos/{self.owner}/{self.repo}/git/commits/{commit_sha}"
        commit_payload = get_bounded_json(commit_url, resource_name="commit")
        tree = commit_payload.get("tree") if isinstance(commit_payload, dict) else None
        tree_sha = tree.get("sha") if isinstance(tree, dict) else None
        if (not isinstance(commit_payload, dict) or commit_payload.get("sha") != commit_sha
                or not isinstance(tree_sha, str) or not _SHA_RE.fullmatch(tree_sha)):
            raise PrQueueError("GitHub commit response does not identify the requested commit tree")

        tree_url = f"{_API_ROOT}/repos/{self.owner}/{self.repo}/git/trees/{tree_sha}?recursive=1"
        payload = get_bounded_json(tree_url, resource_name="tree")
        if not isinstance(payload, dict) or payload.get("sha") != tree_sha:
            raise PrQueueError("GitHub tree response does not match the commit's tree SHA")
        return parse_pr_tree_snapshot(payload, commit_sha=commit_sha)

    def list_ready_anonymous(
        self, *, allowed_base_refs: tuple[str, ...] = ("main",)
    ) -> PrQueueSnapshot:
        """Read a bounded tab:ready queue using anonymous fixed-endpoint REST GETs.

        The fourth issue is a truncation sentinel. No candidate is returned if
        another page exists, so the caller cannot select from a partial queue.
        This method deliberately requires token=None and never sends an
        Authorization header.
        """
        if self.token is not None:
            raise PrQueueError("anonymous queue intake requires a client without a token")
        queue_url = (
            f"{_API_ROOT}/repos/{self.owner}/{self.repo}/issues"
            "?state=open&labels=tab%3Aready&per_page=4"
        )
        repository = f"{self.owner}/{self.repo}"

        def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            result: dict[str, Any] = {}
            for key, value in pairs:
                if key in result:
                    raise PrQueueError("GitHub JSON contains a duplicate object key")
                result[key] = value
            return result

        def has_next_page(link_header: str | None) -> bool:
            if link_header is None or link_header == "":
                return False
            if not isinstance(link_header, str) or len(link_header) > 8192:
                raise PrQueueError("GitHub pagination metadata is invalid")
            for item in link_header.split(","):
                if not item.strip():
                    raise PrQueueError("GitHub pagination metadata is malformed")
                match = re.search(r';\\s*rel\\s*=\\s*"?([^";]+)"?', item, re.IGNORECASE)
                if match is None:
                    raise PrQueueError("GitHub pagination metadata is malformed")
                if match.group(1).strip().lower() == "next":
                    return True
            return False

        def get_bounded_json(url: str, *, queue_request: bool = False) -> tuple[Any, str | None]:
            if queue_request:
                if url != queue_url:
                    raise PrQueueError("queue endpoint is outside the local allowlist")
            elif not re.fullmatch(
                re.escape(f"{_API_ROOT}/repos/{repository}/pulls/")
                + r"[1-9][0-9]{0,9}",
                url,
            ):
                raise PrQueueError("PR detail endpoint is outside the local allowlist")
            request = Request(
                url,
                headers={
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                    "User-Agent": "Segretar-IA-TAB-Anonymous-Queue/1",
                },
                method="GET",
            )
            try:
                response = self.opener.open(request, timeout=self.timeout_seconds)
                with response:
                    if getattr(response, "status", 200) != 200:
                        raise PrQueueError("GitHub queue GET returned a non-success status")
                    raw = response.read(_MAX_RESPONSE_BYTES + 1)
                    link_header = response.headers.get("Link") if response.headers else None
            except PrQueueError:
                raise
            except HTTPError as exc:
                raise PrQueueError(
                    f"GitHub anonymous queue GET failed with HTTP {exc.code}"
                ) from None
            except (URLError, TimeoutError, OSError):
                raise PrQueueError("GitHub anonymous queue GET failed or was redirected") from None
            if not isinstance(raw, bytes) or len(raw) > _MAX_RESPONSE_BYTES:
                raise PrQueueError("GitHub queue response exceeded the local size limit")
            try:
                payload = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise PrQueueError("GitHub queue response was not valid bounded UTF-8 JSON") from None
            return payload, link_header

        issues, link_header = get_bounded_json(queue_url, queue_request=True)
        if not isinstance(issues, list):
            raise PrQueueError("GitHub anonymous queue response has an invalid shape")
        if has_next_page(link_header) or len(issues) > 3:
            return PrQueueSnapshot(
                repository=repository, candidates=(), scanned=min(len(issues), 4), truncated=True
            )

        normalised: list[dict[str, Any]] = []
        seen: set[int] = set()
        for issue in issues:
            if not isinstance(issue, dict):
                raise PrQueueError("GitHub anonymous queue item has an invalid shape")
            labels = _label_names(issue.get("labels"))
            if "tab:ready" not in labels:
                raise PrQueueError("GitHub queue response did not preserve the requested label filter")
            if "pull_request" not in issue:
                continue
            if not isinstance(issue.get("pull_request"), dict):
                raise PrQueueError("GitHub queue pull-request marker has an invalid shape")
            number = issue.get("number")
            if type(number) is not int or not 1 <= number <= 2_147_483_647:
                raise PrQueueError("queued pull request number is invalid")
            if number in seen:
                raise PrQueueError("GitHub anonymous queue contains a duplicate pull request")
            seen.add(number)
            detail_url = f"{_API_ROOT}/repos/{repository}/pulls/{number}"
            detail, detail_link = get_bounded_json(detail_url)
            if has_next_page(detail_link):
                raise PrQueueError("pull request detail unexpectedly contains pagination")
            if not isinstance(detail, dict):
                raise PrQueueError("GitHub pull request detail has an invalid shape")
            if type(detail.get("number")) is not int or detail.get("number") != number:
                raise PrQueueError("GitHub pull request detail number does not match queue item")
            detail["labels"] = issue["labels"]
            normalised.append(detail)

        candidates = parse_ready_pull_requests(
            normalised,
            owner=self.owner,
            repo=self.repo,
            allowed_base_refs=allowed_base_refs,
        )
        return PrQueueSnapshot(
            repository=repository,
            candidates=candidates,
            scanned=len(issues),
            truncated=False,
        )

    def list_ready(self, *, allowed_base_refs: tuple[str, ...] = ("main",)) -> PrQueueSnapshot:
        if self.token is None:
            raise PrQueueError("authenticated READ token is required for the legacy GraphQL queue")
        repository = f"{self.owner}/{self.repo}"
        body = json.dumps({
            "query": _GRAPHQL_QUERY,
            "variables": {"query": f"repo:{self.owner}/{self.repo} is:pr is:open draft:true label:tab:ready"},
        }).encode("utf-8")
        request = Request(
            _GRAPHQL_ROOT,
            data=body,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "Termoose-TAB-PR-Queue",
            },
            method="POST",
        )
        try:
            response = self.opener.open(request, timeout=self.timeout_seconds)
            with response:
                raw = response.read(_MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            # Never include response body or request headers in diagnostics.
            raise PrQueueError(f"GitHub API request failed with HTTP {exc.code}") from None
        except (URLError, TimeoutError, OSError) as exc:
            raise PrQueueError("GitHub API request failed or timed out") from None
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise PrQueueError("GitHub PR response exceeded the local size limit")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise PrQueueError("GitHub PR response was not valid bounded UTF-8 JSON") from None
        normalised, truncated = _normalise_graphql_pr_response(payload)
        candidates = parse_ready_pull_requests(
            normalised,
            owner=self.owner,
            repo=self.repo,
            allowed_base_refs=allowed_base_refs,
        )
        return PrQueueSnapshot(
            repository=repository,
            candidates=candidates,
            scanned=len(normalised),
            truncated=truncated,
        )
