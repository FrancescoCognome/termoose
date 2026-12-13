# R3.5.3 Termux installer

## Scope

The R3.5.3 dry-run planner remains strictly non-writing. Installation is a separate, explicit operation implemented by `scripts/tab_auditor_install.py`.

The current manifest is `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-13-r3.5.3.json`. The previous 12 December manifest path was removed to prevent accidental use of the broader candidate. The current R3.5.3 manifest is the minimized revision: 9 Python modules / 150,609 bytes, source commit `b3c85749c3847a4302a0e791e4c2d7d64af64a30`, worker tree `aef7b917992db38dc7c0baeea9418fbd911d963f`. Its initializer is import-inert. The allowlist contains only the auditor and its direct dependency closure; polling, publisher, Goose, Android bridge, task lifecycle/CLI and workspace MCP modules are excluded.

## Preconditions and behavior

- Requires the exact R3.5.3 manifest, including doctor_profile=audit-only, self_test_profile=audit-only and report_persistence=disabled.
- Reuses the dry-run verifier before creating any directory or file.
- Reads only the local Git object database. Git transport is restricted to the file protocol; the installer does not fetch objects or access the network.
- Verifies the pinned commit, complete worker tree, every manifest-listed Git blob SHA-1 and byte size.
- Treats the manifest file list as the runtime allowlist. Unlisted worker modules are not installed.
- Requires the destination to be below the current user's HOME/.local/opt/termoose-auditor directory.
- Creates missing parent directories privately, uses an exclusive lock file and a private staging directory, and refuses an existing version destination.
- Verifies staged file type, owner, link count, permissions, byte size and Git blob digest before publishing the version directory.
- Directory and file permissions are 0700 and 0600 respectively.
- Does not activate the bundle, change shell configuration, touch earlier versions, invoke Goose, execute the auditor, or modify the source checkout.

## Explicit command

After the repository CI gate passes and the user authorizes the Termux operation, run:

```sh
python scripts/tab_auditor_install.py --install --repo "$HOME/.cache/termoose-auditor-r3.1-source/git" --manifest "$HOME/tab_auditor_manifest.json" --destination "$HOME/.local/opt/termoose-auditor/2026.12.13-r3.5.3"
```

The manifest path must contain the exact R3.5.3 manifest. The destination parent is created by the installer if needed, but must be under HOME and must not contain symlinked components.

## Post-install gates

Only after an installed result:

1. Independently verify the installed file inventory and hashes against the manifest.
2. Run doctor with profile audit-only. Stop unless it passes.
3. Only after doctor passes, run self-test with profile audit-only. Stop unless it passes.
4. Keep R3.5.3 inactive. Do not start polling, PR verification, test/build execution, Goose or report publication.

The installer is not an OS sandbox and does not provide network-egress isolation. An interrupted or blocked installation is not success. Do not manually overwrite an existing version directory.

## Tests and CI

Offline tests cover exact pinned installation, private permissions, source checkout immutability, direct CLI import, existing-destination preservation, destination confinement below HOME, symlink rejection and fail-closed preflight policy.

GitHub Actions/CI is executed exclusively in the public repository `FrancescoCognome/termoose-public`. Public PR #1 at corrected head `9f2e6310ac9b374ff152932a3af7d87ff5b03048` passed push run #24 (`49092466710`) and pull-request run #25 (`49092469729`). Both completed contract validation, Python compile, auditor regression, deployment dry-run and installer tests. The auditor suite passed 35 tests, including the new package-import side-effect regression; deployment dry-run passed 10 tests and installer passed 6. The nine runtime module blob IDs match the current private manifest exactly. Earlier runs #22/#23 failed only because the new test omitted `import sys`; that test setup error was corrected before #24/#25. The public CI validates only the curated public tranche; it does not certify the private repository as a whole or Termux.

The private manifest's source commit, worker tree, file blob IDs and sizes were reconciled against GitHub Git objects. This was an API-level pin check, not execution of the private checked-in-manifest test. No private CI run was started. Termux installation still requires separate explicit user authorization and on-device verification; public CI is not a substitute for doctor/self-test on the installed bundle.
