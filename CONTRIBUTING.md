# Contributing to Segretar IA

This repository is the source of truth for code developed directly for Segretar IA. External projects (including Goose and TermSearch) retain their own repositories and release histories; integrate them through adapters rather than copying their source trees.

## Before changing code

1. Read [the repository structure](docs/REPOSITORY_STRUCTURE.md), [architecture](docs/ARCHITECTURE.md) and [roadmap](docs/ROADMAP.md).
2. Identify whether the target is maintained Segretar IA source, an external dependency, a recovered historical snapshot or a runtime-only artifact.
3. For migrations, record the source path, revision or conversation provenance, hash, license where applicable, and any local modifications.
4. Do not infer that an archived script is the current deployed version. Compare it with the latest documented and, when authorized, live state.
5. Keep credentials, personal data, model weights, runtime logs and device-specific configuration out of Git.

## Change workflow

- Use a focused branch and a pull request against `main`.
- Keep changes small enough to review; separate structural changes from runtime behavior changes.
- Explain motivation, scope, risks, tests and rollback in the pull request.
- Update the relevant decision, roadmap, manifest and component documentation when behavior or project structure changes.
- Do not merge a change whose required CI checks have not completed successfully.

## Toolchains

Python and Node.js are independent toolchains. Add dependencies only to the relevant component's manifest/lockfile. Do not introduce a repository-wide package manager solely to unify unrelated runtimes. Pin or constrain dependencies deliberately and document why a new runtime dependency is needed.

## Validation

Run the repository validator before opening a PR:

```bash
python scripts/validate_repo.py
```

Component-specific tests belong beside or under the component's test area and must be documented in its README. Tests must use synthetic fixtures by default; live API credentials and personal device data are not CI prerequisites.

## Runtime and deployment safety

Repository CI is not a Termux deployment test. Runtime changes require a separate plan, preflight, backup, explicit verification and rollback. Never run deployment steps from CI against a personal Android device.

## Pull request checklist

- [ ] Scope and source provenance are clear.
- [ ] No secrets, personal data, model weights or runtime logs are included.
- [ ] Tests and static validation are recorded.
- [ ] Documentation and manifest are updated.
- [ ] Runtime impact and rollback are described, or explicitly marked not applicable.
