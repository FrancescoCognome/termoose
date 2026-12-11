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

The setup CLI is currently present only on the draft TAB PR branch and is not installed in the trusted Termux worker. **Do not run it from the existing checkout or from an unverified PR worktree.** After the reviewed worker bundle has been installed in its own versioned directory, I will provide the exact invocation. The prompt will be hidden; paste the token only into that local prompt.

The setup command:
- stores it at `$HOME/.config/termoose/github-pr-verifier.token`;
- creates private directories with mode 0700 and the token file with mode 0600;
- refuses symlinks, unsafe permissions, and overwriting an existing token;
- never prints the token and performs no network request.

The same trusted installed module will provide a non-interactive `--check` operation for later verification.
The setup command is not yet installed in the active Termux worker. It must first be included in a verified TAB bundle or invoked from a reviewed checkout; do not run it from an unverified PR worktree.

## Credential handling

- GitHub REST API requests use the token in memory.
- Only the fixed HTTPS Git fetch process receives the token, through Git's environment-based extra-header configuration; it is not placed in argv or logs.
- The manager clears its fetch-token reference after fetch.
- The trusted auditor, Goose, test/build processes, task payloads, workspace MCP, comments and reports never receive the token.
- No Contents write permission is granted; Termux cannot push code with this token.
- If exposed, revoke it immediately in GitHub Settings and create a replacement with the same restricted permissions.

## Current status

The setup CLI and its tests are implemented on the TAB PR branch. No token has been created, requested, or installed by this repository change. No Termux operation has been performed.
