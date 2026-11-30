# TAB worker — V1-B core, V1-C Git adapter, V1-E planning, V1-F/V1-G audit reports, V1-H/V1-I workspace snapshot/diff, V1-J controlli statici trusted, V1-K prepare supervisionato, V1-L check one-shot, V1-M secret-scan redatto, V1-N publication preflight e V1-Z pipeline one-shot

**Stato:** V1-B e V1-C sono componenti revisionabili; V1-E aggiunge una prima API di pianificazione con policy locale indipendente. Non è ancora un worker operativo e non va installato su Termux.

## Componenti

- V1-B: parsing JSON UTF-8 bounded, rifiuto chiavi duplicate, validazione task v1, state machine, lock esclusivo e stato atomico.
- V1-C: trasporto Git esplicito e fetch inbox. I comandi legacy `git_cli claim` e `git_cli publish` sono disabilitati: il primo bypassava la policy locale e il lifecycle `prepare`, il secondo saltava il report e il gate integrato V1-N. Il percorso di acquisizione task è `orchestrator_cli prepare` con policy locale. Non esiste ancora un publisher operativo.
- V1-E (prima tranche): LocalPolicy immutabile, loader protetto da file esterno al checkout, planning one-shot, claim esplicito legato al digest del task e stato locale sotto .git/tab-state. Vedi ORCHESTRATOR_V1E.md, ../../docs/TAB_ORCHESTRATOR_V1F.md, ../../docs/TAB_ORCHESTRATOR_V1G.md, ../../docs/TAB_WORKSPACE_V1H.md e ../../docs/TAB_WORKSPACE_V1I.md e ../../docs/TAB_STATIC_CHECKS_V1J.md e ../../docs/TAB_PREPARATION_V1K.md e ../../docs/TAB_CHECK_COMMAND_V1L.md e ../../docs/TAB_SECRET_SCAN_V1M.md e ../../docs/TAB_PUBLICATION_PREFLIGHT_V1N.md.

La policy è fornita dal chiamante locale fidato, non dal task né dal repository remoto. Il task può restringere allowlist e scope, mai ampliarli; i required_checks definiti dalla policy locale restano obbligatori anche se il task non li richiede.

## Verifiche

Dalla root del repository:

    python -m coordination.worker.cli validate coordination/templates/task-template.json
    python -m unittest discover -s tests/coordination -p 'test_*.py' -v

La CLI V1-B dichiara execution=not-performed, network=not-used e goose=not-invoked. I test Git usano repository bare sintetici. La CI esegue l'intera suite di coordinamento.

## Limiti

V1-E integra intake Git one-shot e claim esplicito dopo policy validation; non integra runner o pubblicazione orchestrata. V1-H aggiunge una snapshot workspace non esecutiva, ancora non collegata al lifecycle. V1-F aggiunge primitive di report JSON bounded e append-only, e la CLI `plan` le persiste automaticamente in `.git/tab-reports` per task ammessi e bloccati. Non esegue comandi, non avvia polling e non invoca Goose. Il claim viene verificato sul task digest per evitare race tra planning e acquisizione. Il gate Goose e l'eventuale deployment Termux restano indipendenti e bloccati.


V1-H espone `create_workspace`: copia i blob di un commit in una snapshot privata senza checkout, hook, filtri, submodule o metadata Git. Rifiuta symlink, path traversal e limiti superati. È una primitiva non esecutiva, non è una sandbox OS e non è ancora collegata al lifecycle.

V1-I associa alla snapshot un manifest con SHA-256 per file e rileva in sola lettura file aggiunti/modificati/eliminati. Il digest del manifest deve essere conservato dal chiamante fidato; non è un confine contro processi con lo stesso UID.

V1-J aggiunge `run_static_checks`: integrity, path scope, sintassi Python e JSON, senza eseguire sorgenti o script del repository. Check senza implementazione trusted sono bloccati. Non è un sandbox OS e non offre un hard CPU timeout.

I task devono usare check ID (`python-syntax`, `json-syntax`), non comandi (`python scripts/...`). Il validator rifiuta stringhe comando e la registry blocca ID senza implementazione trusted.

V1-K aggiunge la CLI esplicita `prepare TASK_ID`: valida, acquisisce claim digest-bound, recupera una base ref in allowlist locale, crea workspace/manifest e report claimed. Se un passaggio fallisce dopo il claim, recovery manuale; nessun retry/takeover. Non avvia Goose, runner o check.

V1-L aggiunge `check TASK_ID`: verifica stato/digest, controlla il diff e invoca soltanto la registry statica V1-J; aggiorna report e stato locale. Non esegue task o Goose.

V1-M rende `secret-scan` obbligatorio nella policy locale: pattern provider comuni ed euristica entropy sui file changed, findings redatti path/line/rule. È un layer euristico non esaustivo, non una garanzia completa.

V1-N aggiunge `publish-plan TASK_ID`: ripete i check, verifica report/base/scope/required checks e produce un candidato branch con hash del diff e del report. Non crea commit, non fa push e non apre PR; `publication` resta `not-authorized`.

V1-Z aggiunge `orchestrator_cli run TASK_ID`: collega intake, LocalPolicy, prepare/claim, controlli statici e publication preflight in un unico comando esplicito one-shot. Il commit inbox e il digest esatti dell'intake sono vincolati fino al claim; dopo i check vengono rifetchati e confrontati prima di creare il candidato. Se intake o check falliscono, il flusso si arresta fail-closed. Il risultato mantiene `execution=not-performed`, `goose=not-invoked`, `polling=not-started` e `publication=not-authorized`. Non esegue task, non avvia Goose, non fa push e non crea PR.


**Gate di pubblicazione:** `publish-plan` è soltanto un preflight non mutante. Il vecchio comando `git_cli publish` fallisce chiuso prima di aprire il checkout o contattare GitHub. Non usare direttamente le primitive Python di push/PR come sostituto del gate: il publisher integrato deve verificare report, plan, policy, base e diff nello stesso flusso.

- Il comando `orchestrator_cli claim` claim-only è disabilitato: lasciava un task claimed senza workspace, non completabile da `prepare`. Usare `orchestrator_cli prepare` per acquisizione e materializzazione atomiche dal punto di vista del lifecycle.
- `orchestrator_cli run TASK_ID` è il percorso integrato one-shot per intake → prepare → check → publication preflight. È un comando esplicito, non un servizio; il claim remoto è una mutazione supervisionata. Il publisher mutante resta assente.