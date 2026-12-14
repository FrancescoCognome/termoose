# TAB GitHub credential setup — 11 December 2026

## Purpose

TAB needs a repository-scoped credential to read the PR queue, fetch the exact PR commit, publish a redacted audit comment, and remove only the `tab:ready` label after a verified report. It must not be able to push source code.

Use a **fine-grained Personal Access Token (PAT)**, not a browser cookie or session cookie.

## Create the token

In GitHub:

1. Open **Settings → Developer settings → Personal access tokens → Fine-grained tokens**.
2. Select **Generate new token**.
3. Set the resource owner to the account that owns Termoose.
4. Set repository access to **Only select repositories** and select `FrancescoCognome/termoose`.
5. Choose an expiration of 30 days for the initial trial (or the shortest duration you can comfortably renew).
6. Grant only these repository permissions:

| Permission | Access | Reason |
|---|---|---|
| Metadata | Read-only | Required repository metadata |
| Contents | Read-only | Fetch the PR commit over HTTPS |
| Pull requests | Read-only | Read open draft PRs and current head/base |
| Issues | Read and write | Read PR comments, publish the audit comment, remove `tab:ready` |

Do **not** grant Contents write, Actions, Workflows, Administration, Secrets, Deployments, or any other permission.

The token is repository-scoped, but it is not branch-scoped. The local worker independently pins the repository and refuses source pushes; GitHub branch protection remains recommended.

## Store it locally on Termux

Do not paste the token into ChatGPT, a task description, a repository file, a shell command, or an environment file.

The setup CLI is present on the draft TAB PR branch. For the initial alpha, it may be invoked from the dedicated cache clone only after that clone has been checked out at the exact CI-validated commit recorded in the deployment notes, and `git status --short` is empty. Do not run it from `~/termoose` or from an unverified PR worktree. This is a temporary bootstrap path; a versioned local runtime bundle remains the preferred deployment form. The prompt will be hidden; paste the token only into that local prompt.

The setup command:
- stores it at `$HOME/.config/termoose/github-pr-verifier.token`;
- creates private directories with mode 0700 and the token file with mode 0600;
- refuses symlinks, unsafe permissions, and overwriting an existing token;
- never prints the token and performs no network request.

The same trusted installed module will provide a non-interactive `--check` operation for later verification.
The setup command is not yet installed in the active Termux worker. Interim bootstrap is allowed only from the clean cache clone at the exact CI-validated SHA, not from the primary checkout or any other PR worktree.

## Credential handling

- GitHub REST API requests use the token in memory.
- Only the fixed HTTPS Git fetch process receives the token, through Git's environment-based extra-header configuration. GitHub Git-over-HTTPS uses HTTP Basic authentication with the PAT as the password; the worker encodes `x-access-token:<PAT>` into the one-command `Authorization: Basic` header. This is intentionally distinct from the Bearer header used by the REST/GraphQL API.
- The credential is not placed in argv, persistent Git configuration, logs, task data or reports. The manager clears its fetch-token reference after fetch.
- The trusted auditor, Goose, test/build processes, task payloads, workspace MCP, comments and reports never receive the token.
- No Contents write permission is granted; Termux cannot push code with this token.
- If exposed, revoke it immediately in GitHub Settings and create a replacement with the same restricted permissions.

## Current status

The setup CLI and its tests are implemented on the TAB PR branch. No token has been created, requested, or installed by this repository change. No Termux operation has been performed.


## Interim source pin for the first Termux bootstrap

- Reviewed branch: `feat/tab-readonly-auditor-roadmap-20261210`.
- Exact CI-validated source commit: `aa97b8b70aae1f9473434f49ee42830cac822dbb`.
- Push CI run `48949717937` and pull-request CI run `48949721063`: SUCCESS on that exact head.
- Before invoking `pr_token_setup.py` or `pr_verifier_cli.py`, the dedicated cache clone must be detached at this SHA and `git status --short` must be empty. The primary `~/termoose` checkout is not used.

## Bootstrap pin status refresh — 13 dicembre 2026

The interim source pin recorded above (`aa97b8b70aae1f9473434f49ee42830cac822dbb`) is historical and must not be used for credential setup or verifier execution.

- Current private PR #148 head: `ac457cb85c8f67bdb17723574fb0147b7cec76ab`.
- Follow-up PR #149 is stacked on that exact base; current PR #149 head after the exit-code fix and documentation updates: `7f255c19ee749a26e18583fc08423b98a371c464`.
- The two targeted Termux unit-test modules passed 21/21 on code commit `50cde1e7a3e993b18ccde3c97792d00c0daf6f82`; the later commits on #149 are documentation-only.
- Private GitHub Actions/CI is intentionally not used. These local tests do not amount to a full-suite or end-to-end bridge validation.
- The dedicated fine-grained PAT remains unprovisioned. Before bootstrap, reconcile the local cache clone against the reviewed source commit, inspect the exact diff, confirm a clean working tree and complete the available local checks. Do not use the historical `aa97b8b` pin, the primary `~/termoose` checkout, or an unverified PR worktree.
- Do not invoke the setup CLI or PR verifier until the cache clone and trusted auditor path have been verified against the current reviewed source. The token must be entered only into the hidden local Termux prompt, never into ChatGPT.
