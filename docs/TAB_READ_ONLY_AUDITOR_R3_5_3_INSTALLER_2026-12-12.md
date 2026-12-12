# R3.5.3 Termux installer

## Scope

The R3.5.3 dry-run planner remains strictly non-writing. Installation is a separate, explicit operation implemented by scripts/tab_auditor_install.py.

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
python scripts/tab_auditor_install.py --install --repo "$HOME/.cache/termoose-auditor-r3.1-source/git" --manifest "$HOME/tab_auditor_manifest.json" --destination "$HOME/.local/opt/termoose-auditor/2026.12.12-r3.5.3"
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

Offline tests cover exact pinned installation, private permissions, source checkout immutability, direct CLI import, existing-destination preservation, destination confinement below HOME, symlink rejection and fail-closed preflight policy. CI on the final PR head is required before using this command on Termux.
