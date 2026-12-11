# TAB Read-Only Auditor R3.4 — Termux verification (11 December 2026)

## Installed bundle

- Version: `2026.12.11-r3.4`
- Destination: `~/.local/opt/termoose-auditor/2026.12.11-r3.4`
- Source commit: `647433d03b6fa290b8d069aa670d68264c795d9d`
- Package tree Git SHA-1: `31a7a7c11bb220c8b346cea0f5e5b0e2c979f514`
- 27 runtime modules; 370,212 bytes.
- Installation status: `installed`; directory mode `0700`, file mode `0600`.
- Activation: `not-performed`. Existing r3.3 installation was not overwritten.

## Preflight and self-test

- `--doctor`: passed (Python 3.14, Git 2.56.1, required no-follow filesystem and process-group primitives available).
- `--self-test`: passed (synthetic Git init, Python/JSON syntax, secret-scan fixture, repeatability and read-only source invariance).
- Synthetic fixture repository removed on completion.

## Read-only audit of the device checkout

Target: `~/termoose`, exact HEAD `f037124555822b59598aed84946e3d575c47e35b`.

Audit report: `b1d1cd4f431b436b8e531a4ecb5f9fc2`, generated `2026-12-11T17:54:04Z`.

- Inventory: 237 files, 54 directories, 1,832,660 bytes; no inventory skips.
- Passed: Git read-only, filesystem, inventory, `git diff --check`, Python syntax (74 files), JSON syntax (17 files), policy paths.
- Failed: secret scan, with 48 redacted `high-entropy-token` findings across the reported paths/lines.
- One gzip payload was scanned in memory; no binary files were skipped.
- Overall status: `findings`, not `passed`.

## Secret triage

Triage report: `13124503b6a04190bac10429c8037814`, generated `2026-12-11T17:54:36Z`.

- 134 candidates; 96 distinct source lines; 237 files scanned; one gzip scanned; zero binary skips.
- `findings_truncated=false`, `limit_reached=false`, `values_included=false`.
- The triage metadata contains paths, line numbers, lengths, entropy, character classes and context flags only. No candidate values, hashes or fingerprints were emitted.
- No candidate has `credential_context=true` in this report. Classifications include repository references and ambiguous contexts; an ambiguous classification is not proof of a secret or proof of safety.
- Contextual review of this same 134-candidate set against the exact device snapshot identifies the matches as repository/documentation references, historical model/dependency paths, Git refs/integrity identifiers, TAB configuration or endpoint constants, static-check patterns and synthetic test fixtures. No credential or authentication material was identified in the reviewed contexts.
- This contextual review does not make the automated scan clean: the 48 high-entropy findings remain visible and unsuppressed. No allowlist, suppression, regex relaxation or entropy-threshold reduction was introduced. The scanner remains heuristic and non-exhaustive.

## Integrity and scope

- The checkout was unchanged: Git reports only the four pre-existing untracked entries `--policy`, `--repo`, `--task-ref` and `plan`; they were preserved.
- `repository_mutations=none`, `network=not-used`, `goose=not-invoked`, `execution=not-performed`.
- R3.4 is installed but not activated. No configuration, checkout, runtime service or Goose state was changed.
- This result does not open either Goose invocation or task-execution gate.
