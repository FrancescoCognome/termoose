# V1-A Termux test target

**Stato:** target documentale temporaneo, autorizzato per la verifica manuale V1-A; non destinato al merge.

This documentation-only change is a refreshed, harmless input for the manual V1-A PR-pinned runtime verification. It is based on the current main commit `2a90a07422d3f1c825bfce58bbe034c79f58fec9`; the earlier target PRs #269 and #295 remain untouched and are not reused because their base pins predate this main history.

- No executable source, scripts, workflows, credentials, device information, or personal data are included.
- The intended verification is the local foreground audit-only path using explicit repository, PR number, base SHA, head ref, and head SHA.
- The local run must use the explicit anonymous-fetch mode for this public allowlisted repository.
- The operation must remain single-shot and require a fresh HOME-session-bound grant preview and exact TTY confirmation.
- The expected result is a sanitized local receipt and a detached private workspace; no receipt publication or GitHub mutation is part of this test.
- Do not execute code from this PR. No polling, dispatch, label lifecycle, publisher, token access, or Goose is authorized.

This file exists only to provide a harmless documentation diff for the V1-A Termux runtime check. It is not a request to merge this PR.
