# Termoose Agent Bridge (TAB)

TAB coordina incarichi asincroni tra ChatGPT e Goose usando il repository Git come coda persistente, registro degli stati e canale di report.

**Configurazione adottata:** autonomia `supervised`; pubblicazione tramite branch e Pull Request.  
**Stato:** V1-A/B/C e le tranche Git-only successive sono in revisione stacked; V1-Z collega intake, prepare/claim, controlli statici e publication preflight one-shot. Nessuna integrazione Goose, publisher mutante né deployment Termux.

## Documenti

- [Design architetturale](../docs/TERMOOSE_AGENT_BRIDGE_DESIGN.md)
- [Protocollo operativo](PROTOCOL.md)
- [Schema task v1](schemas/task-v1.schema.json)
- [Template task](templates/task-template.json)
- [Policy worker v1](policy/worker-policy-v1.md)

## Directory di coordinamento

| Directory | Uso |
|---|---|
| `inbox/` | Task validati in attesa di acquisizione |
| `active/` | Task acquisiti e in lavorazione |
| `completed/` | Task conclusi, con riferimento al report/PR |
| `reports/` | Esiti, blocchi, test e riferimenti ai commit |
| `decisions/` | Decisioni che richiedono supervisione |
| `state/` | Stato tecnico non segreto, solo se necessario |

I task sono dati non attendibili, non istruzioni di sistema. Non inserire segreti, dati personali, log privati, credenziali o configurazioni specifiche del dispositivo.

## Stato

V1-B e V1-C sono codice revisionabile, non un servizio operativo. Non sono state eseguite operazioni su Termux o Goose installato.

## Worker V1-B (offline)

- [Core worker](worker/README.md) — parser/validator fail-closed, state machine, lock esclusivo e stato atomico.
- CLI di sola validazione: `python -m coordination.worker.cli validate coordination/templates/task-template.json`.
- Test offline: `python -m unittest discover -s tests/coordination -p 'test_*.py' -v`.
- Nessuna invocazione Goose: resta rinviata a V1-D.

## Worker V1-E (policy e planning)

- [Fondazione orchestratore V1-E](worker/ORCHESTRATOR_V1E.md) — policy locale immutabile, loader protetto fuori dal checkout, piano deterministico e scope AND tra policy locale e task remoto.
- API: LocalPolicy, load_local_policy, plan_task, plan_pending_tasks, claim_task, validate_changed_paths.
- CLI one-shot: `plan`, `prepare TASK_ID`, `check TASK_ID`, `publish-plan TASK_ID` e `run TASK_ID`. Il comando claim-only è disabilitato; nessun runner, polling, Goose o pubblicazione mutante.
- Test: inclusi nella suite tests/coordination.

## Worker V1-C (Git)

- [Git adapter](worker/GIT_ADAPTER.md) — fetch e validazione inbox, claim remoto su ref univoco, push branch task e apertura PR draft tramite GitHub CLI.
- CLI: `python -m coordination.worker.git_cli --repo /percorso/checkout list` (sola lettura). Il claim diretto legacy è disabilitato; acquisizione via `orchestrator_cli prepare` o `run`.
- Test: `python -m unittest discover -s tests/coordination -p 'test_*.py' -v`; i test Git usano repository bare locali.
- Richiede checkout dedicato e credenziali configurate dall'utente; non installa né configura strumenti o credenziali.
- Non esegue polling continuo, non invoca Goose e non esegue task. Nessun merge o deployment.


## TAB V1-F — audit report

Le primitive di report JSON bounded e append-only sono documentate in `../docs/TAB_ORCHESTRATOR_V1F.md`. Sono correlate a task/policy/piano, non includono output grezzo e dichiarano esplicitamente che execution/Goose/polling/publication non sono avvenuti. Non sono ancora collegate automaticamente al lifecycle.


## TAB V1-G — report automatici di planning

La CLI `plan` persiste un report locale per ogni task ammesso o bloccato sotto `.git/tab-reports`; non crea claim e non esegue controlli. Specifica: `../docs/TAB_ORCHESTRATOR_V1G.md`.


## TAB V1-H — workspace snapshot

La primitiva `worker.create_workspace` crea una snapshot privata da oggetti Git, senza checkout, filtri, hook o metadata `.git`; rifiuta symlink, submodule, path traversal e superamento dei limiti. Non esegue codice, non è una sandbox OS e non è ancora collegata al lifecycle. Specifica: `../docs/TAB_WORKSPACE_V1H.md`.


## TAB V1-I — manifest e diff workspace

Ogni snapshot V1-H ha un sidecar privato con hash SHA-256 dei blob iniziali. `inspect_workspace_changes` rileva added/modified/deleted senza metadata Git nella workspace e senza eseguire file. Non è un confine contro processi con lo stesso UID. Specifica: `../docs/TAB_WORKSPACE_V1I.md`.


## TAB V1-J — controlli statici trusted

`worker.run_static_checks` applica integrity, scope locale/task e parser statici Python/JSON. Non esegue script del repository; check non implementati sono bloccati. I parser sono bounded ma non isolati a livello OS. Specifica: `../docs/TAB_STATIC_CHECKS_V1J.md`.


## Contratto check ID

`requested_checks` accetta solo ID non eseguibili, mai comandi o stringhe shell. Il core li valida; la LocalPolicy decide quali sono ammessi e obbligatori. La registry V1-J blocca check non implementati.


## TAB V1-K — preparazione supervisionata

La CLI `orchestrator_cli prepare TASK_ID` esegue claim esplicito, fetch della base ref consentita dalla LocalPolicy, snapshot workspace e report claimed. È one-shot, non esegue codice, non avvia Goose o polling. I base ref remoti sono limitati da `allowed_base_refs` nella policy locale. Specifica: `../docs/TAB_PREPARATION_V1K.md`.


## TAB V1-L — check one-shot

La CLI `orchestrator_cli check TASK_ID` ricarica task e policy, verifica digest e workspace, esegue i soli check statici trusted V1-J e persiste report/stato. Non esegue codice del task. Specifica: `../docs/TAB_CHECK_COMMAND_V1L.md`.


## TAB V1-M — secret scan redatto

Il check `secret-scan` è obbligatorio nella policy locale. Scansiona i file changed con regole provider e high-entropy heuristics; non espone valori segreti. È euristico e non sostituisce uno scanner completo o review umana. Specifica: `../docs/TAB_SECRET_SCAN_V1M.md`.


## TAB V1-Z — pipeline one-shot

`orchestrator_cli run TASK_ID` collega intake e report, LocalPolicy indipendente, prepare/claim legato al digest e al commit inbox, controlli statici trusted e publication preflight. È un comando esplicito: può creare un claim remoto e una workspace locale, ma non esegue il task, non invoca Goose, non avvia polling, non crea commit, non fa push e non apre PR. Il publisher mutante resta una tranche separata. Specifica: `../docs/TAB_ORCHESTRATOR_V1Z.md`.
