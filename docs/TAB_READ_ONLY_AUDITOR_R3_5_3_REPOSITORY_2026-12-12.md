# TAB Read-Only Auditor R3.5.3 — repository preparation (updated 13 December 2026)

## Scope and exact pins

R3.5.3 is a repository-only bundle prepared for the TAB PR verifier's stdout-only audit path.

- Manifest: `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-13-r3.5.3.json`
- Version: `2026.12.13-r3.5.3`
- Source commit: `b3c85749c3847a4302a0e791e4c2d7d64af64a30`
- `coordination/worker` tree: `aef7b917992db38dc7c0baeea9418fbd911d963f`
- Runtime allowlist: 9 Python modules, 150,609 bytes.
- Hashes and byte sizes are pinned per Git blob in the manifest.

This pin supersedes the first R3.5.3 candidate (28 modules / 393,905 bytes). The package initializer is now import-inert and the manifest excludes polling, publisher, Goose executor, Android bridge, task lifecycle/CLI and workspace MCP modules. The new source commit has not been fetched into the Termux clone cache; no device operation, install or activation has been performed.

## Preflight policy

The manifest declares exactly:

- `doctor_profile: audit-only`
- `self_test_profile: audit-only`
- `report_persistence: disabled`

The manifest validator rejects a bundle that changes these preflight requirements. The dry-run regression suite includes R3.5.3.

The trusted runner now supports three fixed operations: repository audit, doctor, and self-test. Doctor and self-test are launched from the separately installed trusted bundle with the fixed `--profile audit-only` argument. They use bounded output, timeout and process-group cleanup. The PR verifier requires both doctor and self-test to return a valid `audit-only` report with status `passed` before it prepares any PR worktree. A failed or unstartable preflight returns `blocked` and performs no PR audit, test/build, comment, or label mutation.

The normal PR audit remains stdout-only and does not request `--persist-report`. This does not weaken R5: the full report-store checks remain separate and continue to require the hard-link dir_fd primitive. No rename/replace fallback or suppression was introduced.

## Security and operational boundaries

- The PR source is still treated as data by the trusted auditor; the PR auditor module is not imported from the PR worktree.
- Test/build execution remains separately gated by both `--check-profile` and `--execute-checks`.
- Report publication remains separately opt-in via `--publish-report`.
- Goose invocation and task execution gates remain closed.
- The PAT is not embedded in this bundle, passed to the auditor, or inherited by audit/test processes.
- The worktree/environment restrictions are not an OS sandbox or egress firewall.

## Validation state

This document records repository preparation, not a device deployment. The R3.5.3 manifest has exact commit/tree/blob/size pins. The private checked-in-manifest regression is retained for local/repository validation; GitHub Actions/CI is run only in the public repository under the project system prompt.

R3.5.3 has **not** been installed or activated on Termux. The existing R3.5.2 installation and all other device state remain untouched. Device dry-run, installation, doctor, self-test and activation require separate explicit authorization. No polling, test execution on Termux, live PR publication, merge, or change to `main` is part of this update.


## Dry-run local-object boundary follow-up

The Termux dry-run exposed a partial-clone edge case: Git can attempt an implicit promisor fetch while resolving a pinned tree or enumerating blob sizes. The deployment planner now restricts Git transport to the local file protocol during verification, so a dry-run cannot perform an HTTPS/SSH lazy fetch. All commit, tree and blob objects needed by the manifest must already be present in the local clone cache before verification.

The worker tree is resolved from the explicit ls-tree entry for coordination/worker rather than a revision-path expression. The planner validates the returned mode, object type, exact path and tree SHA before recursively enumerating the package. A non-zero Git result now identifies the failed Git subcommand without exposing repository content. A regression test asserts the local-only transport policy.

This is a verifier hardening change only. It does not change R3.5.3's source commit, worker tree, file/blob pins, install policy or Termux state. A full local-object prefetch may be required once before the dry-run on a partial clone; that fetch is a separate, explicit network operation. The dry-run itself remains network-disabled and non-writing.

 
## Runtime allowlist semantics

The manifest file list is the explicit install allowlist, not a claim that every Python source file under the pinned worker directory is installed. The complete coordination/worker tree remains pinned by package_tree_git_sha1. The dry-run requires each manifest-listed path to exist in that tree and verifies its Git blob SHA and byte size; unlisted source modules remain excluded from the installed bundle. A regression fixture includes an additional unlisted Python module and verifies that it remains outside the deployment plan.


## R3.5.3 explicit Termux installer — repository implementation

A separate installer is now maintained at `scripts/tab_auditor_install.py`; the dry-run planner remains read-only. The installer reuses the full dry-run verification, requires the exact audit-only preflight policy and disabled report persistence, confines the destination to `$HOME/.local/opt/termoose-auditor/<version>`, creates private parent/staging directories, uses an exclusive lock, verifies every staged file's type/owner/link count/mode/size/Git blob digest, and refuses an existing version directory. It does not activate or execute the bundle, access the network, invoke Goose, or modify the source checkout.

Offline tests are maintained in `tests/coordination/test_tab_auditor_install.py`. They cover installation from a synthetic pinned Git repository, private modes, unchanged source HEAD, direct CLI import, existing destination preservation, HOME confinement, symlink rejection and fail-closed preflight policy. The manifest path is mandatory in the CLI; the Termux command must explicitly name the R3.5.3 manifest and pass `--install`.

The repository update is committed, but CI on the current head is not verified: GitHub reports the push workflow as failed, while the job exposes no steps and its log endpoint returns 404. No code failure or green CI result can be inferred from that response. Do not run the Termux installer until CI is available and the final source has been reviewed. R3.5.3 remains uninstalled and inactive.


## Final installer hardening and CI status — 12 December 2026

- Installer now imports the path guard in both package and direct-script execution modes, requires the R3.5.3 manifest as an explicit CLI argument, enforces the exact audit-only preflight/report-persistence policy, and confines the destination to `$HOME/.local/opt/termoose-auditor/<version>`.
- Synthetic installation tests include the required manifest policy and valid Python source fixture; a negative test verifies that a non-audit-only manifest is rejected before writes.
- Final repository head for this update: `63238d33f631a056adc0906f660714124b1af6ac`. PR #148 remains open/draft/non-merged, base unchanged at `b5e7f7474819a1dcfb87c334fd219cd4aaf6cd24`; compare is 436 ahead / 0 behind.
- Push run #2539 (`49020300910`) and pull_request run #2540 (`49020307023`) are marked failed. Both jobs expose no steps; log retrieval returns 404. This evidence does not identify a code failure and does not establish passing CI. Do not retry Actions while the repository spending limit remains exhausted.
- Termux installation remains pending. No device file/configuration change, bundle activation, doctor/self-test, polling, task execution, Goose invocation, PR report publication, merge or main-branch change occurred.


## CI refresh — final installer documentation head

The documentation and installer changes are present on PR #148 head `217a1456f49bf5b51a254a7ca3a42159c5e746fd` (437 ahead / 0 behind the unchanged PR #146 base). Push run #2541 (`49020364644`) and pull_request run #2542 (`49020368725`) are marked failed. The corresponding job records expose no steps and log retrieval is unavailable (404). Therefore the repository code/tests are not certified by CI on this head; no green status is claimed. The previously reported Actions spending-limit exhaustion remains the likely external blocker, but the current run payload does not independently expose a billing message.

No Termux installation or activation has been performed. Wait for the Actions spending limit/billing to be restored, then rerun the repository validation before using the installer.


## Allowlist reduction and public CI reconciliation — 13 December 2026

The original 28-module R3.5.3 allowlist was broader than the read-only auditor's runtime dependency graph. Its old manifest path `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-12-r3.5.3.json` has been removed from the current branch; use only the versioned 13 December manifest. It included unrelated integrations and lifecycle components. This revision narrows the installed package to the exact nine modules already curated in public PR #1:

- `__init__.py` — inert package initializer; imports no worker integrations.
- `readonly_auditor.py` and `audit_report_store.py`.
- `static_checks.py`, `workspace.py`, `report.py`, `orchestrator.py`, `policy.py`, and `core.py`, which form the auditor's internal dependency closure.

The reviewed internal import chain is: auditor → static checks/report store; static checks → orchestrator/policy/report/workspace; orchestrator → core/policy; report → orchestrator. No polling, publisher, Goose, Android bridge, task lifecycle, or MCP server module is in the install allowlist. The worker directory's complete Git tree remains pinned for integrity, while only the nine manifest-listed files are installed.

Updated pins:
- Source commit: `b3c85749c3847a4302a0e791e4c2d7d64af64a30`.
- Worker tree: `aef7b917992db38dc7c0baeea9418fbd911d963f`.
- 9 files / 150,609 bytes.

The nine runtime file blob IDs in this private manifest were compared with the corresponding files on public PR #1; all nine match exactly. Public PR #1 remains draft/open/non-merged at head `f7ac1b57bd071c4d09c81e766bbdf973550fc3a2`. Its push run #20 (`49024141595`) and pull-request run #21 (`49024147670`) both completed successfully. Both jobs completed contract validation, Python compile, auditor regression, deployment dry-run and installer tests. This is validation of the public tranche only; it is not a CI result for the private repository or for Termux.

The private manifest's source commit, worker tree, nine blob IDs and byte sizes were independently reconciled against GitHub Git objects. This is an API-level pin verification, not execution of the private checked-in-manifest test. No private GitHub Actions run was started.

**Device gate:** the revised source commit has not been fetched to Termux. R3.5.3 remains uninstalled and inactive; R3.5.2 remains untouched. The next device step requires a separate explicit authorization. Goose, polling, task execution and report publication remain disabled.


## Package-import regression and final public CI — 13 December 2026

A new regression, `test_worker_package_import_has_no_module_side_effects`, launches a fresh Python process and verifies that importing `coordination.worker` does not import any worker submodule. This protects the import-inert package boundary.

The first public runs on the new test (push #22 / pull_request #23) exposed a test-only `NameError` because `sys` had not been imported. The test was corrected in both private and public branches. On the corrected public head `9f2e6310ac9b374ff152932a3af7d87ff5b03048`:
- Push run #24 (`49092466710`): SUCCESS.
- Pull-request run #25 (`49092469729`): SUCCESS.
- Both jobs passed contract validation, Python compile, auditor regression, deployment dry-run and installer tests.
- Test counts from the run logs: auditor 35, deployment dry-run 10, installer 6. The new package-import regression passed in both runs.

These are public-repository CI results for the curated tranche. No private GitHub Actions run was started. The private manifest pins remain API-verified; the private-only checked-in-manifest regression was not executed here.


## PR verifier version-pin reconciliation — 13 December 2026

A source review found that the PR verifier still allowed/defaulted to `2026.12.12-r3.5.3`, while the current minimized manifest declares `2026.12.13-r3.5.3`. The mismatch would make the verifier look for a trusted installation directory that does not match the current bundle version and would stamp report comments with a stale auditor version.

The private PR branch now aligns:
- `_TRUSTED_AUDITOR_VERSIONS` and the CLI default in `coordination/worker/pr_verifier_cli.py`;
- the report publisher's default auditor version in `coordination/worker/pr_report_publisher.py`;
- the corresponding expected version strings in both unit-test modules.

This change affects only private PR-verifier/publisher code; it is not part of the nine-module public auditor bundle. No private GitHub Actions run was started, and the changed tests have not been executed in this session. No Termux command, installation, activation, polling, task execution, Goose invocation, report publication, merge or change to `main` was performed.

## Termux verification refresh — 13 December 2026

This section supersedes earlier device-state statements above where they say that R3.5.3 is not present or that its device verification is still wholly pending.

- The versioned directory `$HOME/.local/opt/termoose-auditor/2026.12.13-r3.5.3` is present on Termux.
- A subsequent installer attempt refused to overwrite it because the versioned destination already existed. No overwrite or deletion was performed.
- A read-only local Git-object hash check compared all nine installed Python modules with the corresponding blob IDs pinned by source commit `b3c85749c3847a4302a0e791e4c2d7d64af64a30`; all nine matched (`RESULT: VERIFIED`).
- R3.5.2 remains untouched. R3.5.3 remains installed but not activated.
- The installed R3.5.3 doctor completed in `audit-only`: nine checks passed. It recorded no execution, Goose invocation, network use or repository mutation.
- The installed R3.5.3 synthetic self-test completed in `audit-only`: all five checks passed; its temporary synthetic fixture was removed. It recorded no execution, Goose invocation, network use or repository mutation.
- These checks do not prove OS isolation, egress isolation, hard-link dir_fd support, report persistence, PR verifier operation or polling.

### Deployment planner diagnostic remains open

A read-only R3.5.3 deployment-planner dry-run did not complete: local Git tree enumeration returned a non-zero result at `git ls-tree -r -l` (the current planner uses the bounded, NUL-delimited form). The planner reported no writes, repository mutations, network use or Goose invocation. The exact cause has not yet been established; do not work around it by enabling network transport or weakening the integrity checks.

The planner source on the current PR branch and the copy in the Termux cache were found to have different Git blob IDs. The cache copy must not be treated as the current PR implementation. The next diagnostic is a bounded, read-only comparison of the local Git objects and planner source before any fetch or replacement is considered.

### GitHub–Termux bridge status

- The R3.5.3 auditor bundle is present and its nine runtime modules, doctor and synthetic self-test are verified.
- The PR verifier, worktree manager, report publisher and token setup CLI are repository components; their deployment and end-to-end operation on Termux are not verified.
- A dedicated fine-grained PAT has not been provisioned for this bridge.
- No PR polling, PR audit dispatch, report publication, test/build execution from a PR, Goose invocation, activation, merge or change to `main` has been performed.
- The next milestone remains a supervised, one-shot, read-only PR verification on an exact SHA, after reconciling the local cache and validating the current trusted verifier source.

This is private operational documentation. It is not part of the public auditor tranche.
