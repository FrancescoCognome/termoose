# TAB GitHub credential setup — 11 December 2026

## Purpose

TAB uses two repository-scoped credentials with separate purposes: a read/fetch PAT for PR intake and exact-commit fetch, and a publisher PAT used by the PR verifier only when `--publish-report` is explicitly supplied. The separate manual fixed-byte smoke path also preflights the publisher PAT before its approved one-shot execution so it can publish the receipt; that token remains in the trusted parent process and is not passed to the smoke child. Neither token can push source code.

Create two **fine-grained Personal Access Tokens (PATs)**, not browser cookies or session cookies.

## Create the token

In GitHub:

1. Open **Settings → Developer settings → Personal access tokens → Fine-grained tokens**.
2. Select **Generate new token**.
3. Set the resource owner to the account that owns Termoose.
4. Set repository access to **Only select repositories** and select `FrancescoCognome/termoose`.
5. Choose an expiration of 30 days for the initial trial (or the shortest duration you can comfortably renew).
6. Configure the two tokens independently:

**Read/fetch PAT**

| Permission | Access | Reason |
|---|---|---|
| Metadata | Read-only | Repository metadata |
| Contents | Read-only | Fetch the exact PR commit over HTTPS |
| Pull requests | Read-only | Read the bounded draft PR queue and head/base refs |

**Publisher PAT**

| Permission | Access | Reason |
|---|---|---|
| Metadata | Read-only | Repository metadata |
| Pull requests | Read-only | Re-check PR head/base before publication |
| Issues | Read and write | Repository-wide write capability; the publisher code uses it only for redacted comments and the `tab:ready` label |

Do **not** grant Contents write, Actions, Workflows, Administration, Secrets, Deployments, or any other permission. The publisher PAT does not need Contents access.

Both tokens are repository-scoped, not branch-scoped. The read/fetch token has no write permission. **Important:** GitHub's `Issues: write` permission is repository-wide, not endpoint-scoped: it can modify issue resources beyond comments and labels, and is not an ACL limited to this workflow. The candidate implementation in PR #181 adds a code-level allowlist for the required PR/comment/`tab:ready` operations, but #181 is still unmerged; do not assume that enforcement is present in `main` until integration is verified. Even after integration, the allowlist does not narrow the PAT itself and is not a cryptographic boundary. This permission trade-off must be accepted explicitly before provisioning; do not broaden permissions if a request is denied. The local worker independently pins the repository and refuses source pushes; GitHub branch protection remains recommended.

## Store it locally on Termux

Do not paste the token into ChatGPT, a task description, a repository file, a shell command, or an environment file.

The setup CLI is present on the draft TAB PR branch. For the initial alpha, it may be invoked from the dedicated cache clone only after that clone has been checked out at the exact CI-validated commit recorded in the deployment notes, and `git status --short` is empty. Do not run it from `~/termoose` or from an unverified PR worktree. This is a temporary bootstrap path; a versioned local runtime bundle remains the preferred deployment form. The prompt will be hidden; paste the token only into that local prompt.

The setup command supports two purposes:
- `python -m coordination.worker.pr_token_setup --purpose read` stores the read/fetch PAT at `$HOME/.config/termoose/github-pr-verifier.token`;
- `python -m coordination.worker.pr_token_setup --purpose publisher` stores the publisher PAT at `$HOME/.config/termoose/github-pr-publisher.token`;
- append `--check` with the same `--purpose` to verify either file without prompting or changing it;
- both files use mode 0600 under private 0700 directories, reject symlinks/unsafe permissions and refuse overwrites;
- neither token is printed and setup performs no network request.
The setup command is not yet installed in the active Termux worker. Interim bootstrap is allowed only from the clean cache clone at the exact CI-validated SHA, not from the primary checkout or any other PR worktree.

## Credential handling

- The read/fetch PAT is used in memory for GraphQL intake and is passed only to the fixed Git HTTPS fetch subprocess through the environment-based `Authorization: Basic` extra-header (`x-access-token:<PAT>`, Base64-encoded). It is never placed in argv or logs.
- The verifier prepares all selected PR worktrees first using a fresh manager per PR, then clears the queue client's token and local token reference before starting any audit/check subprocess.
- In the PR verifier, the publisher PAT is read only when `--publish-report` is explicit, immediately before publication after all audit/check subprocesses have completed. It is passed only to the publisher module; it is not used for PR intake, Git fetch, auditor or test/build.
- The separate approved smoke path in candidate PR #181 reads and validates the publisher PAT before preparing the exact-SHA worktree and running the fixed-byte smoke, then uses it only for the receipt/label publisher. The token is not included in the child environment. This candidate is not yet merged or installed.
- The manager clears its fetch-token reference after fetch. Test/build subprocesses receive neither token.
- No Contents write permission is granted; Termux cannot push source code.
- If exposed, revoke it immediately in GitHub Settings and create a replacement with the same restricted permissions.

## Current status

The setup CLI supports distinct read/fetch and publisher files. The verifier loads the publisher credential only for explicit report publication. No token has been created, requested, or installed by this repository change. No Termux operation has been performed.


## Interim source pin for the first Termux bootstrap

- Reviewed branch: `feat/tab-readonly-auditor-roadmap-20261210`.
- Exact CI-validated source commit: `aa97b8b70aae1f9473434f49ee42830cac822dbb`.
- Push CI run `48949717937` and pull-request CI run `48949721063`: SUCCESS on that exact head.
- Before invoking `pr_token_setup.py` or `pr_verifier_cli.py`, the dedicated cache clone must be detached at this SHA and `git status --short` must be empty. The primary `~/termoose` checkout is not used.

## Bootstrap pin status refresh — 13 dicembre 2026

> **Historical snapshot.** The source pins and bootstrap status below describe the 13 December state. Do not use them as current pins or setup instructions. The current two-token roles and paths are defined in the sections above; both tokens remain unprovisioned.

The interim source pin recorded above (`aa97b8b70aae1f9473434f49ee42830cac822dbb`) is historical and must not be used for credential setup or verifier execution.

- Current private PR #148 head: `ac457cb85c8f67bdb17723574fb0147b7cec76ab`.
- Follow-up PR #149 is stacked on that exact base; current PR #149 head after the exit-code fix and documentation updates: `7f255c19ee749a26e18583fc08423b98a371c464`.
- The two targeted Termux unit-test modules passed 21/21 on code commit `50cde1e7a3e993b18ccde3c97792d00c0daf6f82`; the later commits on #149 are documentation-only.
- Private GitHub Actions/CI is intentionally not used. These local tests do not amount to a full-suite or end-to-end bridge validation.
- Both the read/fetch PAT and publisher PAT remain unprovisioned. Before bootstrap, reconcile the local cache clone against the reviewed source commit, inspect the exact diff, confirm a clean working tree and complete the available local checks. Do not use the historical `aa97b8b` pin, the primary `~/termoose` checkout, or an unverified PR worktree.
- Do not invoke the setup CLI or PR verifier until the cache clone and trusted auditor path have been verified against the current reviewed source. The token must be entered only into the hidden local Termux prompt, never into ChatGPT.


## Diagnostica dei rifiuti API del publisher

Quando GitHub rifiuta una richiesta, il worker restituisce una diagnosi limitata a:
- metodo HTTP e nome logico dell'endpoint (pull-request, issue-comments, issue-labels);
- codice HTTP;
- X-GitHub-Request-Id, se presente e valido;
- campo JSON message restituito da GitHub, normalizzato e limitato a 240 caratteri.

Non vengono riportati URL o path grezzi, header, token, body arbitrari o altri campi della risposta. I valori che assomigliano a PAT vengono redatti. Se il body non è JSON valido o non contiene un messaggio, viene mostrato soltanto un fallback generico.

Per un 403, usare metodo, endpoint e messaggio per distinguere il permesso richiesto: la lettura PR/commenti e la scrittura di commenti/label non sono la stessa operazione. Non ripetere il publisher alla cieca; prima verificare il permesso minimo richiesto e conservare il request ID per un'eventuale diagnosi GitHub. Un esito uncertain non prova che la richiesta non abbia avuto effetti: verificare sempre commenti e label con una lettura separata prima di qualsiasi nuovo tentativo.
