"""Explicit, read-only snapshot stage for one caller-pinned pull request.

The caller supplies the GitHub client and all identity constraints. This module
does not choose a PR, read credentials, create a workspace, or authorize work.
"""
from __future__ import annotations

from typing import Protocol

from .pr_queue import ReadyPullRequest

OPERATION_ID = "tab.pr.snapshot.v1"


class PinnedPrSnapshotClient(Protocol):
    def get_pinned_pr(
        self,
        *,
        number: int,
        repository_id: int,
        expected_base_sha: str,
        expected_head_sha: str,
        allowed_base_refs: tuple[str, ...] = ("main",),
    ) -> ReadyPullRequest: ...


def snapshot_pinned_pr(
    *,
    client: PinnedPrSnapshotClient,
    number: int,
    repository_id: int,
    expected_base_sha: str,
    expected_head_sha: str,
    allowed_base_refs: tuple[str, ...] = ("main",),
) -> ReadyPullRequest:
    """Read and validate exactly one explicitly selected PR.

    All identity checks remain in the existing trusted PR client/parser. This
    stage deliberately performs no tree fetch, Git fetch, filesystem access,
    token loading, grant handling, or dispatch.
    """
    return client.get_pinned_pr(
        number=number,
        repository_id=repository_id,
        expected_base_sha=expected_base_sha,
        expected_head_sha=expected_head_sha,
        allowed_base_refs=allowed_base_refs,
    )
