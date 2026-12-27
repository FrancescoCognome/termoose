"""Human-readable local confirmation for a complete TAB grant preview.

This is a local terminal prompt only. It does not create grants, hold locks,
read credentials, or enable remote dispatch; the consumer supplies the preview
while it owns the HOME session lease.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import unicodedata
from collections.abc import Callable, Mapping
from typing import Any


_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")


class GrantConfirmationError(ValueError):
    """The supplied preview is incomplete or unsafe to present."""


def _safe_terminal_text(value: str) -> str:
    """Escape terminal controls and invisible format characters in untrusted text."""
    if not isinstance(value, str):
        raise GrantConfirmationError("grant preview text field is invalid")
    rendered: list[str] = []
    for character in value:
        category = unicodedata.category(character)
        if category in {"Cc", "Cf", "Cs", "Zl", "Zp"}:
            codepoint = ord(character)
            rendered.append(f"\\u{codepoint:04x}" if codepoint <= 0xFFFF else f"\\U{codepoint:08x}")
        else:
            rendered.append(character)
    return "".join(rendered)


def render_grant_preview(preview: Mapping[str, Any]) -> str:
    """Render every authorization-relevant field without exposing secrets."""
    if not isinstance(preview, Mapping):
        raise GrantConfirmationError("grant preview must be a mapping")

    required = (
        "request_id", "repository", "repository_id", "pull_request_number",
        "base_ref", "base_sha", "head_ref", "head_sha", "operation_ids", "operations",
        "policy_version", "policy_digest", "effective_ttl_seconds",
        "max_ttl_seconds", "summary_digest", "request_digest", "component_digest", "artifact_digest",
        "report_persistence",
    )
    allowed_fields = set(required) | {"requested_ttl_seconds", "fetch_auth_mode"}
    if set(preview) not in (set(required) | {"requested_ttl_seconds"}, allowed_fields):
        raise GrantConfirmationError("grant preview fields are incomplete or unexpected")
    fetch_auth_mode = preview.get("fetch_auth_mode", "token")
    if not isinstance(fetch_auth_mode, str) or fetch_auth_mode not in {"token", "anonymous"}:
        raise GrantConfirmationError("grant preview fetch authentication mode is invalid")
    report_persistence = preview["report_persistence"]
    if (not isinstance(report_persistence, str)
            or report_persistence not in {"private", "disabled", "not_applicable"}):
        raise GrantConfirmationError("grant preview report persistence mode is invalid")
    for key in ("summary_digest", "policy_digest", "request_digest", "component_digest"):
        if not isinstance(preview[key], str) or not _DIGEST_RE.fullmatch(preview[key]):
            raise GrantConfirmationError("grant preview digest is invalid")
    artifact_digest = preview["artifact_digest"]
    if artifact_digest is not None and (
        not isinstance(artifact_digest, str) or not _DIGEST_RE.fullmatch(artifact_digest)
    ):
        raise GrantConfirmationError("grant preview artifact digest is invalid")
    if not isinstance(preview["operations"], list) or not preview["operations"]:
        raise GrantConfirmationError("grant preview operation list is invalid")
    if (
        type(preview["effective_ttl_seconds"]) is not int
        or type(preview["max_ttl_seconds"]) is not int
    ):
        raise GrantConfirmationError("grant preview TTL is invalid")
    string_fields = (
        "request_id", "repository", "base_ref", "base_sha", "head_ref", "head_sha",
        "policy_version", "policy_digest", "request_digest", "component_digest",
    )
    for key in string_fields:
        if not isinstance(preview[key], str):
            raise GrantConfirmationError("grant preview identity or policy metadata is invalid")
    if (
        type(preview["repository_id"]) is not int
        or preview["repository_id"] < 1
        or type(preview["pull_request_number"]) is not int
        or preview["pull_request_number"] < 1
    ):
        raise GrantConfirmationError("grant preview repository or PR number is invalid")
    if not 1 <= preview["effective_ttl_seconds"] <= preview["max_ttl_seconds"]:
        raise GrantConfirmationError("grant preview TTL is outside its policy maximum")
    requested_ttl = preview.get("requested_ttl_seconds")
    if requested_ttl is not None and type(requested_ttl) is not int:
        raise GrantConfirmationError("grant preview requested TTL is invalid")

    canonical_summary = {key: value for key, value in preview.items() if key != "summary_digest"}
    try:
        canonical = json.dumps(
            canonical_summary,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError):
        raise GrantConfirmationError("grant preview cannot be canonically verified") from None
    if hashlib.sha256(canonical).hexdigest() != preview["summary_digest"]:
        raise GrantConfirmationError("grant preview digest does not match its contents")

    persistence_label = {
        "private": "PRIVATA R5 (default)",
        "disabled": "DISABILITATA (report non salvato)",
        "not_applicable": "NON APPLICABILE (nessun audit report)",
    }[report_persistence]
    lines = [
        "AUTORIZZAZIONE LOCALE TAB — REVISIONE PR",
        "",
        f"Repository: {_safe_terminal_text(preview['repository'])} (ID {preview['repository_id']})",
        f"Pull request: #{preview['pull_request_number']}",
        f"Base: {_safe_terminal_text(preview['base_ref'])} @ {_safe_terminal_text(preview['base_sha'])}",
        f"Head: {_safe_terminal_text(preview['head_ref'])} @ {_safe_terminal_text(preview['head_sha'])}",
        f"Request ID: {_safe_terminal_text(preview['request_id'])}",
        f"TTL richiesto: {'default' if preview.get('requested_ttl_seconds') is None else str(preview['requested_ttl_seconds']) + ' secondi'}",
        f"TTL effettivo: {preview['effective_ttl_seconds']} secondi",
        f"TTL massimo consentito dalla policy: {preview['max_ttl_seconds']} secondi",
        f"Modalità fetch GitHub: {'ANONIMA (nessuna credenziale)' if fetch_auth_mode == 'anonymous' else 'TOKEN (secondo policy locale)'}",
        f"Persistenza report: {persistence_label}",
        f"Policy: {_safe_terminal_text(preview['policy_version'])} ({_safe_terminal_text(preview['policy_digest'])})",
        f"Request digest: {_safe_terminal_text(preview['request_digest'])}",
        f"Componenti trusted digest: {_safe_terminal_text(preview['component_digest'])}",
        f"Digest artefatto autorizzato: {'non specificato' if artifact_digest is None else _safe_terminal_text(artifact_digest)}",
        "",
        "OPERAZIONI EFFETTIVE",
    ]

    operation_ids = tuple(
        operation.get("operation_id")
        for operation in preview["operations"]
        if isinstance(operation, Mapping)
    )
    if (
        not isinstance(preview["operation_ids"], list)
        or any(not isinstance(value, str) for value in preview["operation_ids"])
        or tuple(preview["operation_ids"]) != operation_ids
    ):
        raise GrantConfirmationError("grant preview operation IDs do not match operation details")
    allowed_sequences = {
        ("tab.pr.prepare_audit.v1",),
        ("tab.pr.prepare_audit.v1", "tab.pr.audit_trusted.v1"),
        ("tab.pr.publish_receipt.v1",),
    }
    if operation_ids not in allowed_sequences or len(operation_ids) != len(preview["operations"]):
        raise GrantConfirmationError("grant preview operation sequence is not locally supported")
    if operation_ids == ("tab.pr.publish_receipt.v1",) and artifact_digest is None:
        raise GrantConfirmationError("receipt publisher preview must bind an exact artifact digest")

    for index, operation in enumerate(preview["operations"], start=1):
        if not isinstance(operation, Mapping):
            raise GrantConfirmationError("grant preview operation is invalid")
        operation_fields = {
            "operation_id", "description", "risk_class", "effect_class",
            "effects", "preconditions", "credentials_involved",
            "grant_eligible", "dispatch_enabled",
        }
        if set(operation) != operation_fields:
            raise GrantConfirmationError("grant preview operation metadata is incomplete or unexpected")
        if operation["grant_eligible"] is not True or operation["dispatch_enabled"] is not False:
            raise GrantConfirmationError("grant preview contains a non-grantable or dispatchable operation")
        for key in ("operation_id", "description", "risk_class", "effect_class"):
            if not isinstance(operation[key], str) or not operation[key]:
                raise GrantConfirmationError("grant preview operation text is invalid")
        for key in ("effects", "preconditions", "credentials_involved"):
            if (
                not isinstance(operation[key], list)
                or any(not isinstance(item, str) or not item for item in operation[key])
            ):
                raise GrantConfirmationError("grant preview operation details are invalid")
        lines.extend([
            "",
            f"{index}. {_safe_terminal_text(operation['operation_id'])}",
            f"   Descrizione: {_safe_terminal_text(operation['description'])}",
            f"   Classe di rischio: {_safe_terminal_text(operation['risk_class'])}",
            f"   Classe effetti: {_safe_terminal_text(operation['effect_class'])}",
            "   Grant locale: ELEGIBILE",
            "   Effetti:",
        ])
        for effect in operation["effects"]:
            lines.append(f"   - {_safe_terminal_text(effect)}")
        lines.append("   Precondizioni:")
        for condition in operation["preconditions"]:
            lines.append(f"   - {_safe_terminal_text(condition)}")
        lines.append("   Credenziali coinvolte:")
        credentials = operation["credentials_involved"]
        if credentials:
            for credential in credentials:
                lines.append(f"   - {_safe_terminal_text(credential)}")
        else:
            lines.append("   - Nessuna")

    lines.extend([
        "",
        "Dispatch remoto: DISABILITATO",
        "Esecuzione di codice PR: NON PREVISTA",
        f"Digest del riepilogo approvabile: {preview['summary_digest']}",
        "",
        "Per autorizzare questa esecuzione digita esattamente CONFERMA.",
        "Qualsiasi altra risposta annulla l'operazione.",
    ])
    return "\n".join(lines)


def confirm_grant_interactively(
    preview: Mapping[str, Any],
    *,
    input_fn: Callable[[str], str] | None = None,
    output_fn: Callable[[str], Any] | None = None,
) -> bool:
    """Show the full local preview and require an exact affirmative response."""
    render = render_grant_preview(preview)
    if input_fn is None:
        # Never accept a pre-seeded stdin value as operator authorization.
        # The default confirmation path must be visibly interactive.
        try:
            if not sys.stdin.isatty() or not sys.stdout.isatty():
                return False
        except (AttributeError, OSError):
            return False
    reader = input if input_fn is None else input_fn
    writer = print if output_fn is None else output_fn
    writer(render)
    try:
        answer = reader("Digita CONFERMA per autorizzare: ")
    except EOFError:
        return False
    return answer == "CONFERMA"
