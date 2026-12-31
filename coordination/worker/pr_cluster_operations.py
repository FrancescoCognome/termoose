"""Metadata catalog for TAB's fixed local operations.

Every entry remains non-dispatchable. PR-cluster operations retain their
existing grant boundaries; source acquisition is a separate manual-only
capability and is deliberately not grantable. This module provides metadata,
not a dispatcher or a general GitHub client.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, Mapping


class OperationRegistryError(ValueError):
    """A requested operation is invalid or is not registered locally."""


@dataclass(frozen=True, slots=True)
class OperationSpec:
    """Immutable descriptive metadata; never an executable capability."""

    operation_id: str
    description: str
    effect_class: str
    effects: tuple[str, ...]
    preconditions: tuple[str, ...]
    implementation_status: str = "metadata_only"
    dispatch_enabled: bool = False
    grant_eligible: bool = False
    risk_class: str = "not_executable"
    credentials_involved: tuple[str, ...] = ()


OPERATION_SPECS: Final[Mapping[str, OperationSpec]] = MappingProxyType({
    "tab.pr.snapshot.v1": OperationSpec(
        operation_id="tab.pr.snapshot.v1",
        description="Read one explicitly pinned pull-request snapshot.",
        effect_class="github_read",
        effects=("GitHub REST GET for one PR; no remote or local mutation.",),
        preconditions=(
            "Repository identity is fixed by trusted local configuration.",
            "PR number and expected base/head SHAs are supplied explicitly.",
        ),
    ),
    "tab.pr.prepare_audit.v1": OperationSpec(
        operation_id="tab.pr.prepare_audit.v1",
        description="Prepare a private detached workspace from the exact pinned commit.",
        effect_class="network_read_local_write",
        effects=(
            "Already completed before confirmation: anonymous GitHub GET of the pinned PR/commit and bounded recursive tree snapshot.",
            "Already completed before confirmation: trusted auditor doctor (audit-only) and full synthetic self-test including private report-store round-trip; temporary fixtures are removed.",
            "After local confirmation and durable claim: trusted Git fetch using the dedicated READ token, discarded after fetch.",
            "After local confirmation and durable claim: create bounded private local workspace data.",
        ),
        preconditions=(
            "The pinned PR snapshot, bounded tree, trusted auditor doctor and full private report-store self-test must pass before the confirmation prompt.",
            "Tree, fetch and workspace limits plus trusted Git configuration are local.",
            "No PR code, hook, test, build or script is executed.",
        ),
        # The stage exists and creates bounded private workspace data.
        # GitHub access is GET-only; the entry remains non-dispatchable.
        implementation_status="implemented_readonly_local",
        grant_eligible=True,
        risk_class="network_read_local_workspace_write",
        credentials_involved=("Dedicated GitHub READ token: used only for trusted Git fetch, never persisted in the ledger, discarded after fetch.",),
    ),
    "tab.pr.audit_trusted.v1": OperationSpec(
        operation_id="tab.pr.audit_trusted.v1",
        description="Run the trusted read-only auditor on an already prepared workspace and privately retain its redacted report.",
        effect_class="local_read_with_private_report_write_and_home_lock",
        effects=(
            "Continue under the same per-HOME lock lease acquired before preflight and confirmation.",
            "Run trusted auditor doctor (audit-only) and a full synthetic self-test including private report-store round-trip; all temporary fixtures are removed before the trusted audit invocation.",
            "Read the prepared workspace without modifying it and produce a bounded audit result.",
            "Persist the redacted full audit report under HOME/.termoose/audits with private directory/file permissions; expose only its opaque report ID in the sanitized result. No publication or automatic cleanup.",
        ),
        preconditions=(
            "The workspace was prepared by the trusted local preparation step.",
            "The deterministic workspace path, private owner/mode, trusted mirror, detached HEAD and clean state are re-verified.",
            "The trusted Git pin, auditor doctor, and full synthetic report-store self-test must pass before the audit invocation; prepare repeats this gate before grant and materialization.",
            "The result and private report-store file are validated against the pinned base/head SHA and local owner/mode/path constraints; only the opaque report ID is exposed in the sanitized result.",
            "No GitHub access, workspace mutation, credential or PR-controlled executable is used.",
        ),
        # Local audit stage with a bounded private report write after pinned validation;
        # synthetic preflight fixtures are removed and the entry remains non-dispatchable.
        implementation_status="implemented_readonly_local",
        grant_eligible=True,
        risk_class="local_read_with_private_report_write",
        credentials_involved=(),
    ),
    "tab.pr.publish_receipt.v1": OperationSpec(
        operation_id="tab.pr.publish_receipt.v1",
        description="Publish one canonical receipt comment for the explicitly pinned PR; no label lifecycle.",
        effect_class="single_github_comment_write",
        effects=(
            "Already completed before confirmation: anonymous GET verifies the pinned PR identity and a bounded existing-receipt scan.",
            "After local confirmation and durable claim: repeat the complete receipt scan, then perform an anonymous pinned-PR GET as the final preflight before reading the publisher PAT.",
            "The grant preview and component digest bind the exact canonical receipt content by SHA-256.",
            "Only if the post-claim PR and receipt checks still match: read the dedicated publisher PAT and issue exactly one POST to the issue-comments endpoint.",
            "After POST: anonymous bounded GET read-back; never retry the POST automatically.",
            "No DELETE or POST label endpoint, dequeue, requeue or other GitHub mutation.",
        ),
        preconditions=(
            "The original request and receipt schemas validate and correlate; the canonical comment is within 16384 bytes.",
            "The live PR snapshot matches the locally pinned repository ID, PR number, base SHA and head SHA.",
            "A complete initial receipt scan returned missing; found, conflict, incomplete or blocked stops before publication.",
            "The post-claim receipt scan is followed by a fresh PR snapshot immediately before token read; the active HOME lease is reasserted before credential access and immediately before POST; any lease, PR or receipt mismatch stops without POST.",
            "A trusted local receipt-publisher policy explicitly enables this capability and records owner acceptance of repo-wide Issues: write; its default is disabled.",
            "The publisher PAT has repository-wide Issues: write permission; the code restricts this capability to one comment POST but cannot narrow GitHub token scope.",
        ),
        implementation_status="implemented_mutating_local",
        dispatch_enabled=False,
        grant_eligible=True,
        risk_class="repository_wide_credential_single_comment_post",
        credentials_involved=(
            "Dedicated publisher PAT: GitHub Issues: write is repository-wide; read only after the local grant claim, used for one issue-comment POST, discarded immediately, never used for labels.",
        ),
    ),
    "tab.pr.reconcile_receipt.v1": OperationSpec(
        operation_id="tab.pr.reconcile_receipt.v1",
        description="Read back one explicitly selected PR receipt and append validated local evidence.",
        effect_class="github_read_with_local_append_only_evidence_write",
        effects=(
            "Anonymous GitHub REST GET of at most five pages of issue comments for one PR.",
            "Validate a unique receipt envelope against the locally supplied request and JSON Schemas.",
            "When the separate foreground reconciliation CLI is explicitly invoked with --record, append validated evidence to the private local ledger journal.",
            "The original IN_DOUBT run, stage and consumed grant remain unchanged; the journal records request_digest_verified=false and self-reported provenance.",
            "No global session recovery is performed, so unrelated available grants and abandoned runs are not invalidated or rewritten.",
            "No GitHub mutation, credential, retry, label operation, polling or dispatcher registration.",
        ),
        preconditions=(
            "Repository, PR number, request document and schema validators are selected locally from the pinned ledger identity.",
            "The client is anonymous and fixed to the project repository.",
            "Pagination remains on the exact GitHub issue-comments endpoint and within local byte/page limits.",
            "A complete scan is required before reporting found or missing; capped scans are incomplete.",
            "A found receipt remains self-reported and is not proof of local execution.",
            "The append-only journal is written only by the explicit local foreground CLI; this operation is not grantable or remotely dispatchable.",
        ),
        implementation_status="implemented_local_get_only_with_append_only_journal",
    ),
    "tab.source.acquire.v1": OperationSpec(
        operation_id="tab.source.acquire.v1",
        description="Acquire one immutable locally allowlisted public source release into a private workspace.",
        effect_class="network_read_local_workspace_write",
        effects=(
            "Require a foreground TTY and an exact target-specific confirmation before acquisition.",
            "Perform one anonymous GitHub API GET without environment proxies or redirects to verify the fixed repository ID and public state.",
            "Fetch only the locally pinned Mercury Agent v1.5.7 test-fixture tag from its fixed HTTPS GitHub repository with redirects disabled; this does not install or integrate Mercury.",
            "Verify the annotated tag object, commit and tree SHA, then independently verify every materialized Git blob SHA-1.",
            "Enforce file-count, path, per-file, total-size, Git pack, CPU and wall-clock budgets.",
            "Materialize regular files as private non-executable files; reject symlinks, submodules and unsafe paths.",
            "Retain an incomplete staging claim after interruption; never resume, overwrite or retry automatically.",
            "No credentials, GitHub mutations, repository-controlled code execution, install, service activation or dispatch.",
        ),
        preconditions=(
            "The source target is present in the immutable local catalog; callers cannot supply a URL, owner, repository, tag or SHA.",
            "The trusted local Git executable passes its existing owner, mode, hash and version checks.",
            "The destination is a new private HOME workspace; an existing destination or staging claim blocks acquisition.",
            "The operation is manually invoked in the foreground and is not eligible for remote dispatch or the PR grant sequence.",
        ),
        implementation_status="implemented_manual_local",
        dispatch_enabled=False,
        grant_eligible=False,
        risk_class="network_read_private_workspace_write",
        credentials_involved=(),
    ),
    "tab.source.inspect.v1": OperationSpec(
        operation_id="tab.source.inspect.v1",
        description="Inspect the existing locally allowlisted source workspace against its pinned Git tree.",
        effect_class="local_read_only",
        effects=(
            "Read the fixed local source manifest and the locally acquired bare Git repository.",
            "Verify tag object, commit, tree, bounded file/path inventory, private filesystem modes and every materialized Git blob SHA-1.",
            "Reject incomplete staging claims, missing or unexpected paths, symlinks, hardlinks and altered file contents.",
            "No network access, filesystem writes, credentials, GitHub mutations, source execution, installation or service activation.",
        ),
        preconditions=(
            "The target is present in the immutable local source catalog.",
            "The completed source workspace exists at its deterministic HOME-relative location.",
            "The existing trusted local Git configuration is valid.",
            "The operation is read-only and is not eligible for grants or remote dispatch.",
        ),
        implementation_status="implemented_readonly_local",
        dispatch_enabled=False,
        grant_eligible=False,
        risk_class="local_read_only",
        credentials_involved=(),
    ),
})
REGISTERED_OPERATION_IDS: Final[tuple[str, ...]] = tuple(OPERATION_SPECS)


def get_operation_spec(operation_id: str) -> OperationSpec:
    """Return registered metadata or fail closed for every unregistered ID."""
    if not isinstance(operation_id, str) or not operation_id:
        raise OperationRegistryError("operation identifier is invalid")
    try:
        return OPERATION_SPECS[operation_id]
    except KeyError:
        raise OperationRegistryError("operation identifier is not registered") from None


def validate_registered_operations(
    operation_ids: Sequence[str],
) -> tuple[OperationSpec, ...]:
    """Resolve a non-empty, unique list of locally registered operation IDs.

    This validates metadata membership only. It does not authorize or execute
    any operation, and intentionally rejects every unregistered ID, including
    the two deferred label-lifecycle IDs.
    """
    if (
        isinstance(operation_ids, (str, bytes))
        or not isinstance(operation_ids, Sequence)
        or not operation_ids
    ):
        raise OperationRegistryError("operation list must be a non-empty sequence")

    resolved: list[OperationSpec] = []
    seen: set[str] = set()
    for operation_id in operation_ids:
        if not isinstance(operation_id, str) or not operation_id:
            raise OperationRegistryError("operation identifier is invalid")
        if operation_id in seen:
            raise OperationRegistryError("operation list contains a duplicate")
        seen.add(operation_id)
        resolved.append(get_operation_spec(operation_id))
    return tuple(resolved)


def validate_grantable_operations(
    operation_ids: Sequence[str],
) -> tuple[OperationSpec, ...]:
    """Resolve only implemented capabilities eligible for explicit local grants.

    Grant eligibility is deliberately independent of dispatch_enabled: this
    catalog never enables remote dispatch. Prepare may stand alone or precede
    audit; receipt publication is a separate single-operation grant.
    """
    resolved = validate_registered_operations(operation_ids)
    if any(not spec.grant_eligible or spec.dispatch_enabled for spec in resolved):
        raise OperationRegistryError("operation list contains a non-grantable capability")
    ids = tuple(spec.operation_id for spec in resolved)
    allowed = {
        ("tab.pr.prepare_audit.v1",),
        ("tab.pr.prepare_audit.v1", "tab.pr.audit_trusted.v1"),
        ("tab.pr.publish_receipt.v1",),
    }
    if ids not in allowed:
        raise OperationRegistryError("operation list is not a supported local grant sequence")
    return resolved
