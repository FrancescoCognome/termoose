# TAB secret triage — R3.3 follow-up (11 December 2026)

## Scope and invariants

One read-only `--triage-secrets` run using the installed TAB auditor bundle `2026.12.10-r3.3` against the Termux checkout `~/termoose`.

- Report ID: `1803d33030ab40a289a4398d8312f494`.
- Checkout HEAD: `f037124555822b59598aed84946e3d575c47e35b`.
- Working tree: dirty only because of the four previously observed untracked files `--policy`, `--repo`, `--task-ref`, and `plan`; all were preserved.
- `execution=not-performed`, `goose=not-invoked`, `network=not-used`, `repository_mutations=none`.
- No candidate values, hashes, fingerprints, or content fragments are recorded here.

## Results

- 237 files and 54 directories inventoried; 1,832,660 bytes.
- 237 files scanned by the secret scanner; one gzip payload was decompressed and scanned in memory; no binary files were skipped.
- 134 high-entropy candidates across 96 distinct lines; candidate limit 500 not reached; `values_included=false`.
- The candidate classifications include `ambiguous-context`, `documentation-or-fixture-context`, and `credential-context`.
- One candidate is classified by the heuristic as `credential-context` at `docs/manifest.json:79`. An earlier structural inspection associated that line with the top-level `documentation` array, suggesting a documentation false positive, but the heuristic classification is retained and no allowlist is created.
- The large `notes` field at `docs/manifest.json:189` contains multiple candidates (24 reported on that line). The previously noted path-like candidate remains semantically unconfirmed; the other candidates have not all received individual semantic review.
- Workflow candidates at `.github/workflows/validate.yml:5` and `:7` are within branch/ref lists and are consistent with structural false positives.

## Check status

Passed: Git read-only queries, filesystem inventory, inventory bounds, `git diff --check`, Python syntax (74 files), JSON syntax (17 files), and policy-path checks.

Failed: `secret-scan`, due to heuristic `high-entropy-token` findings. Overall report status: `findings`, not `passed`.

The findings do not establish that real credentials are present, but neither do they justify declaring every candidate harmless. No allowlist or suppression was added. The gzip skip from the earlier r3.2 audit is no longer present in this r3.3 run.

## Decision

Keep the secret-scan gate unresolved until the remaining ambiguous candidates—especially those in `docs/manifest.json:189`—receive an authorized, value-redacted semantic review. Do not weaken the entropy rule globally. If a real credential is confirmed, handle revocation/rotation separately without recording its value in audit output.

This report documents evidence only. It does not declare the checkout secret-free and does not open either Goose gate.


## Follow-up semantic inspection — 11 December 2026

A value-redacted, read-only inspection was performed against the PR branch tree at the inspected head. It covered all 23 high-entropy scanner matches originating in `docs/manifest.json`:

- 21 matches resolve exactly to tracked repository file paths or Markdown documentation references. This includes all 14 matches inside the large `notes` field; the previously unresolved path-like candidate in that field is therefore identified as a repository documentation path, not credential material.
- The two remaining matches occur in the manifest's relative schema/bundle-reference list. Both are path-shaped references; neither contains credential syntax or credential material. Their exact target paths were not confirmed in the inspected tree, so they remain unresolved as repository references, not as suspected credentials.
- The two candidates previously classified as `credential-context` at lines 79 and 93 are also exact tracked Markdown filenames. Their classification is caused by nearby security-related document names, not by credential values.
- No candidate value was copied into this report or emitted in the inspection output. No allowlist or entropy-threshold exception was added.

This resolves the semantic ambiguity in `docs/manifest.json` but does **not** clear the repository-wide secret scan: the other candidates among the 134 reported by the device have not yet all been individually reviewed. The overall auditor status remains `findings` until those remaining candidates are assessed.


## Exact device-checkout reconciliation

The semantic inspection was also repeated against the exact repository snapshot audited on Termux, HEAD `f037124555822b59598aed84946e3d575c47e35b`, rather than relying only on the newer PR branch. In that device snapshot, all 20 high-entropy matches identified in `docs/manifest.json` by the bounded scanner pattern resolve to tracked repository paths/documentation references. This includes the match at line 79 previously labelled `credential-context` and every path-like match in the historical `notes` field. The line-79 classification is therefore a context-window false positive caused by nearby security-related document names. No candidate value was emitted.

This confirms the manifest findings for the exact device snapshot. It does not resolve candidates in the other repository files: the device report still contains 134 candidates overall, and those remaining locations need their own path/semantic review. No allowlist or scanner bypass was introduced.

## Repository-wide semantic review of the 134 candidates — 11 December 2026

A value-redacted review was completed for every candidate location listed by device report `3c8c0b9cf1e544b993698b9b90705dff` (134 candidate entries across 96 distinct source lines), using the exact audited checkout commit `f037124555822b59598aed84946e3d575c47e35b`. The review inspected the surrounding source structure and purpose without reproducing candidate values.

The candidate locations resolve to repository metadata or non-credential source material:

- GitHub Actions branch/ref lists; README and documentation links, URLs, relative paths, and cross-references.
- Historical launcher and model configuration paths, plus upstream repository URLs in dependency manifests.
- Git branch/ref names, commit or integrity identifiers, and source/documentation references.
- TAB configuration names, fixed endpoint/path settings, and bounded static-check constants.
- Synthetic smoke-test values and test-fixture identifiers/digests used by unit tests.

The previously reviewed `docs/manifest.json` references are included in this reconciliation. No candidate was identified as an actual credential or authentication secret in its inspected context. This is a semantic classification of the reported candidates, not proof that the repository contains no undiscovered secrets: the scanner is heuristic and explicitly not exhaustive.

The scanner result remains `secret-scan=failed` and the audit remains `status=findings`. No candidate was added to an allowlist, no regex or entropy threshold was weakened, and no source file or device checkout was modified. The four pre-existing untracked files remain untouched. Goose was not invoked and execution was not performed.

## Structural classifier implementation — 11 December 2026

The follow-up implementation replaces broad neighbouring-line context heuristics with same-line structural classification for generic high-entropy candidates.

Classification rules are deliberately narrow:

- `repository-reference`: candidate is inside a syntactically marked URL, or a line with an explicit path/file/URL/ref/branch/commit/hash/source/endpoint-style field; path-like Markdown targets require path punctuation and a path/link cue.
- `git-reference`: candidate is a YAML list item directly under a nearby `branches:` or `tags:` key.
- `git-identifier`: a hexadecimal object identifier is accepted only when the same line explicitly labels it as a commit/SHA/object/tree/blob identifier.
- `synthetic-fixture`: a candidate in a test/smoke source file is assigned on the same line to an explicitly fixture/synthetic/dummy/fake/sample/expected/test-ID-style field.
- `credential-context`: same-line credential assignment or authorization syntax. This remains a finding.
- `ambiguous-context`: no strong structural evidence. This remains a finding.

Only the generic high-entropy rule may omit a candidate classified as one of the four structurally identified non-credential categories. Explicit secret-pattern rules (private keys, provider tokens, JWTs, credential assignments, and other V1-M signatures) run independently and are never suppressed by structural classification. Ambiguous candidates remain findings. The entropy threshold is unchanged at 4.3 bits; no path allowlist, file allowlist, value allowlist, or global suppression was added.

Regression tests cover URL references, YAML branch refs, test fixture identifiers, explicit credential assignments, ambiguous values, and the rule that credential words on an adjacent line do not taint an unrelated candidate. The auditor remains read-only; the classifier does not emit candidate values or persist scan content.

CI must pass on the final PR head before this implementation is considered validated. A subsequent Termux audit is still required to establish the effect on the actual device checkout; the historical R3.3 report is not retroactively changed.

### Final CI validation of structural classifier

The initial structural-classifier CI run exposed two test expectation mismatches: the synthetic test field used a name outside the intentionally narrow fixture grammar, and the pre-existing sample-digest fixture needed an explicit documentation classification. Both were corrected without broadening the suppression rules. On final head `007bd808c79a5fde959ce896be5078161e9f110c`:

- Push workflow run #2011: SUCCESS.
- Pull-request workflow run #2012: SUCCESS.
- Repository validation and router baseline regression: passed.
- TAB worker suite: 320 tests passed.
- The new URL, branch-ref, fixture, credential, ambiguous-value and adjacent-line tests all passed.

The automated classification remains intentionally conservative: only explicit structural reference/sample/fixture forms are excluded from the generic entropy finding; explicit credential signatures and ambiguous values remain reportable. This CI result validates the code on the hosted runner, not Termux compatibility. The R3.3 bundle pin and installed device copy have not been changed by this PR update.
