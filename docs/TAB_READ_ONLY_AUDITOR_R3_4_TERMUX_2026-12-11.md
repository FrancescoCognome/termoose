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


## Rollback R3.4 — device confirmation (11 December 2026)

The user explicitly authorized a one-time rollback limited to the R3.4 version directory. The user executed the guarded Termux command and supplied this result:

```text
ROLLBACK_OK: rimossa solo R3.4; R3.3 e configurazioni non toccate
```

The command checked the expected R3.4 path, ownership and private permissions, then removed only `~/.local/opt/termoose-auditor/2026.12.11-r3.4`. Its reported outcome confirms that R3.3 and configurations were not touched. No other directory, checkout, report, cache, service or configuration was targeted.

- [x] R3.4 rollback command completed with `ROLLBACK_OK`.
- [x] R3.3 preserved, according to the device command result.
- [x] Configurations preserved, according to the device command result.
- [ ] Independent post-rollback inventory/doctor of R3.3 not yet run.
- R3.4 is no longer installed; it was never activated.
- No Goose invocation, task execution, network operation or repository mutation was part of the rollback.

This closes the **R3.4 rollback sub-step**, but does not make the prior R3.4 audit clean. The 48 high-entropy findings remain recorded and unsuppressed. The overall R4 gate still requires an explicit policy decision for those residual findings and confirmation of the retained R3.3 installation. No claim is made that the repository is secret-free.


## Post-rollback R3.3 verification — 11 December 2026

After the user-authorized removal of the R3.4 version directory, the user ran the retained R3.3 installation in read-only mode and supplied these results:

- `--doctor`: `passed`; Python 3.14, Git 2.56.1, and all required no-follow filesystem/process-group primitives available.
- `--self-test`: `passed`; synthetic Git initialization, Python/JSON syntax, secret-scan fixture, read-only repeatability, and HEAD/index/source invariants all passed. The temporary synthetic fixture was removed.
- Both outputs record `execution=not-performed`, `goose=not-invoked`, `network=not-used`, and `repository_mutations=none`.

This confirms that the retained R3.3 installation still passes its doctor and self-test after R3.4 rollback. It is not a new full repository audit and does not change the prior audit result: 48 heuristic high-entropy findings remain unsuppressed; the last audit status remains `findings`, not clean. No allowlist or threshold relaxation was introduced.

The preceding repository head `ccb4190c661d4b64521c75e2251833d0ee955e75` passed push CI #2050 and pull-request CI #2051. Both runs completed successfully on that exact SHA. A new CI run is required for subsequent documentation commits.

R3.4 remains removed and was never activated. R3.3 remains installed and passed the post-rollback doctor/self-test. Goose invocation and task-execution gates remain closed. Overall R4 remains open pending an explicit, documented acceptance criterion for the 48 residual heuristic findings.


## R4 acceptance decision — 11 December 2026

The user explicitly accepted the documented residual-risk criterion. R4 is closed with residual risk accepted, **not** because the secret scan is clean.

Acceptance basis:
- R3.4 was installed and verified, then rolled back from its versioned directory without activation.
- The retained R3.3 installation passed post-rollback `--doctor` and `--self-test`.
- All 134 triage candidates across 96 source lines were contextually reviewed in redacted form against the exact device snapshot; no authentication material was identified in the reviewed contexts.
- The 48 high-entropy findings remain recorded and unsuppressed. No allowlist, path/value suppression, regex relaxation or entropy-threshold reduction was introduced.
- The last automated audit remains `status=findings`, not clean. This decision does not establish that the repository is universally free of secrets or vulnerabilities.

The accepted residual risk is limited to the reviewed snapshot and candidate set. Any new audit candidates, changed checkout, unreviewed finding, credential/authentication context, unexplained value or integrity anomaly requires fresh triage/review and reopens the gate. The scanner must continue to report findings normally; this decision is not an instruction to suppress them.

R4 is therefore **closed with residual risk accepted**. R5 private report persistence is unblocked for repository-only implementation, tests and CI. Device installation/activation still requires separate authorization. R6 and all Goose invocation/task-execution gates remain closed.
