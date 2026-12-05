# TAB worker — V1-B–V1-AC

**Stato:** componenti Git-only implementati in branch stacked e ancora in revisione. V1-Y publisher e V1-AB/AC sono inclusi nelle PR #90/#91. V1-AA conserva un prototipo Goose hard-disabled. Nessuna invocazione Goose, esecuzione di task code o deployment Termux è avvenuta.

## Componenti

- **V1-B:** parsing JSON UTF-8 bounded, rifiuto chiavi duplicate, validazione task v1, state machine, lock esclusivo e stato atomico.
- **V1-C:** trasporto Git esplicito e fetch inbox; i vecchi comandi claim/publish che bypassavano il lifecycle sono disabilitati.
- **V1-E–G:** LocalPolicy immutabile caricata da file privato esterno al checkout, planning one-shot e report JSON bounded/append-only.
- **V1-H/I:** workspace snapshot privata da oggetti Git, manifest SHA-256 e diff read-only; symlink, submodule e path non sicuri sono rifiutati.
- **V1-J:** registry di controlli statici trusted: integrità, scope, sintassi Python e JSON. Check sconosciuti sono bloccati, mai eseguiti tramite shell.
- **V1-K/L:** prepare/claim esplicito e check one-shot, entrambi legati a digest e provenienza inbox.
- **V1-M:** secret scan redatto su file modificati con pattern provider ed euristiche entropy; non è uno scanner completo.
- **V1-N:** publication preflight non mutante, vincolato a policy, report, base, manifest, diff e controlli.
- **V1-Z:** pipeline one-shot intake → policy → prepare/claim → controlli statici → publication preflight.
- **V1-Y:** publisher separato che, con `allow_publication: true` nella LocalPolicy locale, crea un singolo commit snapshot, branch dedicato e una draft PR verificata. Non fa merge o push a `main`; esiti incerti richiedono recovery manuale.
- **V1-AB:** test end-to-end sintetico che collega pipeline e publisher su bare remote locale temporaneo con provider PR fittizio. La modifica workspace è una fixture del test harness, non task code.
- **V1-AC:** `poll-once` resta una scansione read-only per default; `--prepare-task-id` prepara soltanto il task esplicitamente nominato. È aggiunto `poll-bounded`, scheduler foreground opt-in che richiede `--enable-scheduler`, max 1–10 cicli, intervallo 1–300 s, budget esplicito 1–600 s, timeout Git 1–30 s e stop file assoluto esterno al checkout. Non prepara né acquisisce task, non esegue task code e non avvia servizi/background process.

## Policy e lifecycle

La policy è fornita dal chiamante locale fidato, non dal task né dal repository remoto. Il task può restringere allowlist e scope, mai ampliarli; i required_checks definiti dalla policy locale restano obbligatori.

Comandi principali:

- `plan`: fetch e classificazione senza claim.
- `prepare TASK_ID`: claim esplicito e workspace privata.
- `check TASK_ID`: soltanto controlli statici trusted sulla workspace.
- `run TASK_ID`: ciclo one-shot fino al publication preflight non mutante.
- `publish TASK_ID`: mutazione remota separata, consentita soltanto con grant locale.
- `poll-once`: una scansione; per default non fa claim. La preparazione richiede `--prepare-task-id TASK_ID`.
- `poll-bounded`: loop foreground limitato e solo read-only; richiede `--enable-scheduler`, `--max-cycles`, `--interval-seconds`, `--budget-seconds`, `--git-timeout-seconds` e `--stop-file`. Non seleziona, prepara o reclama task.
- `execute TASK_ID`: stub fail-closed; Goose non viene invocato.

Esempio di verifica locale:

    python -m coordination.worker.cli validate coordination/templates/task-template.json
    python -m unittest discover -s tests/coordination -p 'test_*.py' -v

## Limiti

- Nessun task code, shell generica, test arbitrario del repository o Goose viene eseguito.
- I controlli dinamici sono assenti: il registry accetta soltanto implementazioni trusted già presenti.
- Il secret scan è euristico e non sostituisce scanner dedicati e review.
- Il publisher è stato esercitato end-to-end soltanto su un bare remote temporaneo e provider fake; nessuna pubblicazione live è stata verificata in questa tranche.
- `poll-once` resta il default one-shot. `poll-bounded` è esplicitamente opt-in, limitato a 10 cicli/600 secondi e richiede uno stop file esterno; nessun daemon, timer persistente o background service.
- Il codice non costituisce isolamento OS da processi con lo stesso UID.
- Il gate Goose richiede un confine OS verificato su filesystem, processi e rete, test avversariali e autorizzazione separata. Il bootstrap ufficiale Termux nel profilo Android secondario ID 10 è bloccato.
- PR #90 e #91 sono draft stacked, non mergeate. La CI verde non equivale a test locali, Termux o runtime live.
