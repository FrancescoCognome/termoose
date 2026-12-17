# TAB Read-Only Auditor R3.5.4 — preparazione e verifica repository (15 dicembre 2026)

## Scopo e perimetro

R3.5.4 è la revisione del bundle trusted read-only che incorpora lo scanner strutturale aggiornato della PR privata #154. Il bundle è stato preparato nel repository e successivamente installato su Termux in una directory privata versionata. L'installazione, il doctor e il self-test sono verificati; il bundle resta inattivo e non è stato ancora eseguito su un checkout reale.

- Manifest: `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-14-r3.5.4.json`
- Versione: `2026.12.14-r3.5.4`
- Source commit: `d094b8abb1d50a9a4992a8163b064770124da88d`
- Tree `coordination/worker`: `0311cacc186d886c3dc36b63880d523c410b8b0e`
- Allowlist runtime: 9 moduli Python, 152.485 byte.
- Dipendenze runtime: standard library Python e Git; nessun pacchetto pip.

## Allowlist e pin

R3.5.4 mantiene la stessa chiusura runtime di nove moduli di R3.5.3. Otto blob e dimensioni restano invariati; cambia soltanto `coordination/worker/static_checks.py`:

- Blob precedente: `5d6cb4ec9c44e3371e9954a8335339bb29ad3adc`, 26.295 byte.
- Blob R3.5.4: `daa4dd20487fbb2f931d796a3f07b3e98b69d070`, 28.171 byte.

Il totale passa da 150.609 a 152.485 byte. Il tree pin riguarda l'intera directory `coordination/worker`, non soltanto i nove file installati. Il confronto tra i source commit R3.5.3 e R3.5.4 identifica sette percorsi modificati sotto `coordination/worker`; i moduli PR verifier restano fuori dall'allowlist runtime.

## Confini di sicurezza mantenuti

- Doctor e self-test obbligatori, entrambi con profilo `audit-only`.
- Persistenza report disabilitata nel preflight.
- Dry-run obbligatorio.
- Installazione esplicita in directory versionata, senza sovrascrittura o attivazione automatica.
- Nessun fetch di rete durante il dry-run.
- Esclusi polling, publisher, PR report publication, Goose, Android bridge, task lifecycle e workspace MCP.

Il dry-run è non scrivente e distinto dall'installazione esplicita R3.5.4 eseguita successivamente. Non autorizza attivazione, polling, publisher, Goose o esecuzione di codice PR.

## Verifiche confermate su Termux

### Suite deploy/verifier/publisher

Sulla worktree della PR #155 aggiornata al commit `ed08c2acca62bfc7efdfe2bc9abaea2ebcbe26a2` è stato eseguito:

```bash
python -m unittest tests.coordination.test_tab_auditor_deploy tests.coordination.test_pr_verifier_cli tests.coordination.test_pr_report_publisher -v
```

Esito comunicato dal terminale: `Ran 38 tests — OK` (38/38 superati).

La suite include la regressione del publisher che decodifica il body della richiesta POST mockata e verifica il marker R3.5.4 effettivamente inviato. Non è stato eseguito un publisher live.

### Manifest e dry-run R3.5.4

Il test repository-wide dei manifest, incluso nella suite sopra, ha superato la verifica dei source commit, tree pin, blob e dimensioni dichiarate.

È stato inoltre eseguito il planner esplicitamente in modalità dry-run sul manifest R3.5.4. Output verificato:

- `status=passed`
- `write_performed=false`
- `repository_mutations=none`
- `network=not-used`
- `goose=not-invoked`
- `execution=not-performed`
- 9 file / 152.485 byte
- source commit e tree pin uguali a quelli del manifest.

La destinazione indicata era `~/.local/share/termoose/tab/preflight-only/2026.12.14-r3.5.4`; il planner non l'ha creata.

## Stato GitHub della PR #155

Verifica live successiva ai test:

- PR #155: aperta, draft, non merged e riportata mergeable da GitHub.
- Branch: `feat/tab-auditor-r3.5.4-secret-scan-20261214`.
- HEAD verificata al momento del controllo: `ed08c2acca62bfc7efdfe2bc9abaea2ebcbe26a2`.
- Base: `fix/tab-secret-scan-context-triage-20261214`, base SHA `8f0000f62a4c2d7666613643522d0e3fe0de8fc2`.
- Nessuna review submission o inline review thread rilevata.
- Nessun workflow `pull_request` e nessuno status CI rilevato sul commit HEAD. La CI privata non è stata avviata per policy.

Il diff è stato esaminato. La correzione del default publisher e la regressione sul marker POST sono incluse nella PR #155; la PR #156 contiene una tranche superseduta e resta aperta/draft, non mergeable, senza essere stata modificata o chiusa.

## Stato e gate successivi

R3.5.4 è **installato e verificato con inventory/hash, doctor e self-test audit-only**; resta **non attivato**. Un audit su checkout reale è ancora un gate separato.

1. Completati: suite Termux 38/38 e dry-run esatto non scrivente.
2. Completato: controllo live della PR #155, dei relativi status CI e delle review; nessuna CI privata né review presente.
3. Da completare: revisione umana della PR e riconciliazione documentale delle note storiche.
4. Separato e non ancora autorizzato: un singolo audit read-only su un checkout scelto esplicitamente, senza persistenza del report.

Nessun audit live, publisher live, polling, Goose, task execution o Android bridge operation è stato eseguito. L'installazione versionata e i preflight descritti nell'addendum seguente sono le sole modifiche/verifiche device di questa tranche.


## Addendum Termux — installazione e preflight R3.5.4 (15 dicembre 2026)

### Installazione e integrità

Installazione esplicitamente autorizzata dall'utente nella directory:

`$HOME/.local/opt/termoose-auditor/2026.12.14-r3.5.4`

Output verificato dell'installer:
- `status=installed`, versione `2026.12.14-r3.5.4`.
- Source commit `d094b8abb1d50a9a4992a8163b064770124da88d`.
- Worker tree `0311cacc186d886c3dc36b63880d523c410b8b0e`.
- 9 file / 152.485 byte; directory `0700`, file `0600`.
- `activation=not-performed`, `execution=not-performed`, `network=not-used`, `goose=not-invoked`, `repository_mutations=none`.

Verifica indipendente successiva:
- `status=passed`, manifest verificato.
- 9 file e 152.485 byte verificati.
- 0 file extra, 0 symlink.
- Directory `0700`, file `0600`.

### Doctor

Eseguito con profilo `audit-only`; esito `status=passed`. Nove controlli superati:
- Python 3.14; Git 2.56.1.
- `fs-nofollow`, `fs-directory_open`, `fs-dir_fd_open`, `fs-scandir_fd`, `fs-stat_nofollow`, `fs-nanosecond_file_times`, `fs-process_groups`.

Invarianti: `execution=not-performed`, `goose=not-invoked`, `network=not-used`, `repository_mutations=none`.

### Self-test

Eseguito con profilo `audit-only`; esito `status=passed`. Controlli:
- `synthetic-git-init`
- `python-json-syntax`
- `secret-scan`
- `read-only-repeat`
- `head-index-source-unchanged`

La fixture Git era sintetica e temporanea, rimossa al completamento. Nessuna modifica al repository, rete o invocazione Goose.

### Correzione dell'entrypoint

Il primo tentativo di avvio diretto del file `readonly_auditor.py` ha restituito `ImportError: attempted relative import with no known parent package`. È un errore del metodo di invocazione: il manifest dichiara l'entrypoint come modulo Python. L'esecuzione corretta è stata:

```bash
cd "$HOME/.local/opt/termoose-auditor/2026.12.14-r3.5.4" && PYTHONPATH="$HOME/.local/opt/termoose-auditor/2026.12.14-r3.5.4" python -m coordination.worker.readonly_auditor --doctor --profile audit-only
```

Lo stesso entrypoint con `--self-test --profile audit-only` ha superato il test.

### Stato e gate

R3.5.4 è installato e i preflight locali sono superati, ma il bundle resta inattivo. Non è stato eseguito alcun audit di `~/termoose` o di altro checkout reale. Non sono stati abilitati report persistenti, polling, publisher, Goose, task execution o bridge Android. La CI privata non è stata avviata.

Il prossimo gate richiede autorizzazione esplicita per un singolo audit read-only del checkout scelto, con report su stdout e senza `--persist-report`. L'esito potrà essere `passed`, `findings` o `blocked`; un self-test superato non anticipa né garantisce un audit pulito.
