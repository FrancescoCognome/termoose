from __future__ import annotations

import hashlib
import unittest

from coordination.worker.pr_cluster_confirmation import (
    GrantConfirmationError,
    confirm_grant_interactively,
    render_grant_preview,
)
from coordination.worker.pr_cluster_grant import GrantLedgerError, GrantPolicy, preview_grant
from coordination.worker.pr_cluster_prepare import OPERATION_ID as PREPARE_ID
from coordination.worker.pr_cluster_audit_stage import OPERATION_ID as AUDIT_ID

_DIGEST = hashlib.sha256(b"confirmation-test").hexdigest()
_REQUEST = {
    "request_id": "11111111-1111-4111-8111-111111111111",
    "repository": "FrancescoCognome/termoose",
    "repository_id": 1473002773,
    "pull_request": {
        "number": 216,
        "base": {"ref": "main", "sha": "a" * 40},
        "head": {"ref": "feature", "sha": "b" * 40},
    },
    "operation_ids": [PREPARE_ID, AUDIT_ID],
}


class GrantConfirmationTests(unittest.TestCase):
    def setUp(self):
        self.preview = preview_grant(
            _REQUEST,
            policy=GrantPolicy("test-v1", _DIGEST, 1200, 7200),
            component_digest=_DIGEST,
            requested_ttl_seconds=1800,
        )

    def test_render_includes_identity_effects_preconditions_credentials_and_ttl(self):
        rendered = render_grant_preview(self.preview)
        for expected in (
            "FrancescoCognome/termoose",
            "Pull request: #216",
            "TTL effettivo: 1800 secondi",
            "Classe di rischio:",
            "Effetti:",
            "Precondizioni:",
            "Dedicated GitHub READ token",
            "Request digest:",
            "Componenti trusted digest:",
            "Digest artefatto autorizzato: non specificato",
            "Dispatch remoto: DISABILITATO",
            "Esecuzione di codice PR: NON PREVISTA",
            "digita esattamente CONFERMA",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, rendered)

    def test_untrusted_terminal_control_and_bidi_characters_are_escaped(self):
        from copy import deepcopy

        request = deepcopy(_REQUEST)
        request["pull_request"]["head"]["ref"] = "feature\n\x1b[2J\u202e"
        preview = preview_grant(
            request,
            policy=GrantPolicy("test-v1", _DIGEST, 1200, 7200),
            component_digest=_DIGEST,
        )
        rendered = render_grant_preview(preview)
        self.assertIn(r"\u000a", rendered)
        self.assertIn(r"\u001b", rendered)
        self.assertIn(r"\u202e", rendered)
        self.assertNotIn("feature\n\x1b", rendered)

    def test_only_exact_confirmation_authorizes(self):
        output = []
        self.assertTrue(
            confirm_grant_interactively(
                self.preview,
                input_fn=lambda prompt: "CONFERMA",
                output_fn=output.append,
            )
        )
        self.assertEqual(len(output), 1)
        self.assertIn(self.preview["summary_digest"], output[0])
        for answer in ("conferma", " CONFERMA", "CONFERMA ", "SI", ""):
            with self.subTest(answer=answer):
                self.assertFalse(
                    confirm_grant_interactively(
                        self.preview,
                        input_fn=lambda prompt, answer=answer: answer,
                        output_fn=lambda rendered: None,
                    )
                )

    def test_default_terminal_functions_are_used_when_not_injected(self):
        from unittest.mock import Mock, patch

        stdin = Mock()
        stdin.isatty.return_value = True
        stdout = Mock()
        stdout.isatty.return_value = True
        with (
            patch("sys.stdin", stdin),
            patch("sys.stdout", stdout),
            patch("builtins.input", return_value="CONFERMA"),
            patch("builtins.print") as output,
        ):
            self.assertTrue(confirm_grant_interactively(self.preview))
        output.assert_called_once()

    def test_default_confirmation_refuses_non_interactive_stdin(self):
        from unittest.mock import Mock, patch

        stdin = Mock()
        stdin.isatty.return_value = False
        stdout = Mock()
        stdout.isatty.return_value = True
        with (
            patch("sys.stdin", stdin),
            patch("sys.stdout", stdout),
            patch("builtins.input") as reader,
            patch("builtins.print") as output,
        ):
            self.assertFalse(confirm_grant_interactively(self.preview))
        reader.assert_not_called()
        output.assert_not_called()

    def test_eof_cancels_without_authorizing(self):
        def no_terminal(prompt):
            raise EOFError

        self.assertFalse(
            confirm_grant_interactively(
                self.preview,
                input_fn=no_terminal,
                output_fn=lambda rendered: None,
            )
        )

    def test_preview_digest_must_match_every_displayed_field(self):
        tampered = dict(self.preview)
        tampered["effective_ttl_seconds"] = 3600
        with self.assertRaises(GrantConfirmationError):
            render_grant_preview(tampered)

    def test_artifact_digest_is_displayed_and_bound_to_summary(self):
        digest = hashlib.sha256(b"exact-receipt").hexdigest()
        publisher_request = {**_REQUEST, "operation_ids": ["tab.pr.publish_receipt.v1"]}
        preview = preview_grant(
            publisher_request,
            policy=GrantPolicy("test-v1", _DIGEST, 1200, 7200),
            component_digest=_DIGEST,
            artifact_digest=digest,
        )
        rendered = render_grant_preview(preview)
        self.assertIn(f"Digest artefatto autorizzato: {digest}", rendered)
        self.assertIn("repository-wide", rendered)
        tampered = dict(preview)
        tampered["artifact_digest"] = "0" * 64
        with self.assertRaises(GrantConfirmationError):
            render_grant_preview(tampered)

    def test_anonymous_fetch_mode_is_validated_and_displayed(self):
        anonymous_preview = preview_grant(
            _REQUEST,
            policy=GrantPolicy("test-v1", _DIGEST, 1200, 7200),
            component_digest=_DIGEST,
            fetch_auth_mode="anonymous",
        )
        rendered = render_grant_preview(anonymous_preview)
        self.assertIn("Modalità fetch GitHub: ANONIMA (nessuna credenziale)", rendered)
        tampered = dict(anonymous_preview)
        tampered["fetch_auth_mode"] = "token"
        with self.assertRaises(GrantConfirmationError):
            render_grant_preview(tampered)

    def test_no_persistence_mode_is_explicit_in_tty_confirmation(self):
        preview = preview_grant(
            _REQUEST,
            policy=GrantPolicy("test-v1", _DIGEST, 1200, 7200),
            component_digest=_DIGEST,
            report_persistence="disabled",
        )
        rendered = render_grant_preview(preview)
        self.assertIn("Persistenza report: DISABILITATA (report non salvato)", rendered)
        tampered = dict(preview)
        tampered["report_persistence"] = "private"
        with self.assertRaises(GrantConfirmationError):
            render_grant_preview(tampered)

    def test_invalid_fetch_authentication_mode_is_rejected(self):
        malformed = dict(self.preview)
        for invalid_mode in ("unrestricted", [], {}):
            with self.subTest(invalid_mode=invalid_mode):
                malformed["fetch_auth_mode"] = invalid_mode
                with self.assertRaises(GrantConfirmationError):
                    render_grant_preview(malformed)

    def test_token_fetch_mode_remains_backward_compatible(self):
        rendered = render_grant_preview(self.preview)
        self.assertIn("Modalità fetch GitHub: TOKEN (secondo policy locale)", rendered)
        self.assertNotIn("fetch_auth_mode", rendered)

    def test_publisher_preview_requires_an_exact_artifact_digest(self):
        publisher_request = {**_REQUEST, "operation_ids": ["tab.pr.publish_receipt.v1"]}
        with self.assertRaises(GrantLedgerError):
            preview_grant(
                publisher_request,
                policy=GrantPolicy("test-v1", _DIGEST, 1200, 7200),
                component_digest=_DIGEST,
            )

    def test_publisher_preview_marks_report_persistence_not_applicable(self):
        publisher_request = {**_REQUEST, "operation_ids": ["tab.pr.publish_receipt.v1"]}
        preview = preview_grant(
            publisher_request,
            policy=GrantPolicy("test-v1", _DIGEST, 1200, 7200),
            component_digest=_DIGEST,
            artifact_digest=hashlib.sha256(b"receipt").hexdigest(),
        )
        self.assertEqual(preview["report_persistence"], "not_applicable")
        rendered = render_grant_preview(preview)
        self.assertIn("Persistenza report: NON APPLICABILE", rendered)

    def test_dispatchable_or_non_grantable_preview_is_rejected(self):
        unsafe = {**self.preview, "operations": [dict(x) for x in self.preview["operations"]]}
        unsafe["operations"][0]["dispatch_enabled"] = True
        with self.assertRaises(GrantConfirmationError):
            render_grant_preview(unsafe)
        unsafe["operations"][0]["dispatch_enabled"] = False
        unsafe["operations"][0]["grant_eligible"] = False
        with self.assertRaises(GrantConfirmationError):
            render_grant_preview(unsafe)

    def test_incomplete_operation_metadata_is_rejected(self):
        malformed = {**self.preview, "operations": [dict(self.preview["operations"][0])]}
        del malformed["operations"][0]["credentials_involved"]
        with self.assertRaises(GrantConfirmationError):
            render_grant_preview(malformed)


if __name__ == "__main__":
    unittest.main()
