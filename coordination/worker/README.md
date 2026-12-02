# TAB worker — V1-B core, V1-C Git adapter, V1-E planning, V1-F/V1-G audit reports, V1-H/V1-I workspace snapshot/diff, V1-J controlli statici trusted, V1-K prepare supervisionato, V1-L check one-shot, V1-M secret-scan redatto, V1-N publication preflight, V1-Z pipeline one-shot e V1-Y publisher supervisionato

**Stato:** V1-B–V1-Z, V1-Y e V1-AA sono componenti in revisione. Il publisher è branch/PR draft-only e disabilitato per default. V1-AA conserva un prototipo Goose hard-disabled: il comando CLI execute blocca l'esecuzione prima di leggere policy/repository; LocalPolicy rifiuta allow_goose_execution=true; i metodi di preflight/esecuzione falliscono prima di subprocess. Nessun deployment o task reale su Termux è stato eseguito.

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

## V1-Y — publisher one-shot supervisionato

Il comando esplicito `orchestrator_cli publish TASK_ID` è separato da `run` e richiede `allow_publication: true` nella LocalPolicy locale esterna al checkout. Il default del loader è `false`; task, prompt e file remoti non possono modificare questo valore.

Prima di qualsiasi mutazione remota il publisher ricarica la policy, rifà i controlli statici trusted, verifica task commit/digest, report, plan, base SHA, manifest, diff, scope e secret scan. Costruisce un singolo commit snapshot con parent esattamente uguale alla base approvata; non usa commit intermedi. Pubblica il branch soltanto se il ref remoto è assente, tramite empty lease create-if-absent, e verifica il read-back SHA. Quindi crea una sola PR draft e verifica URL, stato open/draft, base e head tramite GitHub CLI.

- Se il branch esiste già, se il push/PR ha esito incerto o se il read-back non coincide, il flusso si ferma: nessun retry/takeover automatico.
- Il report di pubblicazione è locale, append-only e minimizzato sotto `.git/tab-publications`.
- Nessun merge, auto-merge, force update, push a `main`, polling, scheduler, task-code execution, Goose o modifica runtime.
- La scansione segreti resta euristica e non è una garanzia completa.

Esempio (il comando muta il remote solo se la policy locale è stata abilitata consapevolmente):

    python -m coordination.worker.orchestrator_cli --repo /percorso/checkout --policy /percorso/privato/tab-policy.json publish TAB-YYYYMMDD-NNN

`run` continua a fermarsi al publication preflight non mutante. `publish` è una seconda invocazione esplicita e non equivale ad autorizzare Goose.


## V1-AA — prototipo Goose hard-disabled

La PR #74 conserva il codice sperimentale dell'adapter per revisione futura, ma non espone un percorso operativo:

- Il comando CLI execute TASK_ID è uno stub che termina con errore prima di caricare la LocalPolicy, aprire il checkout o costruire GitTransport.
- LocalPolicy rifiuta allow_goose_execution: true; task remoti e file di configurazione non possono abilitarlo.
- preflight_goose(), execute_goose() ed execute_task_once() falliscono prima di qualsiasi subprocess, fetch inbox o claim.
- I test verificano che subprocess.run e subprocess.Popen non vengano chiamati e che il comando CLI non acceda a policy/repository.

Il codice non dimostra isolamento OS. La sua riattivazione richiede il superamento documentato di docs/TAB_GOOSE_SECURITY_GATE.md, review separata e autorizzazione esplicita del supervisore. Il profilo Android secondario ID 10 non è disponibile: il bootstrap Termux è bloccato. Nessuna invocazione Goose, polling, task remoto o deployment è avvenuto.


## V1-AB — test end-to-end sintetico

La suite \`test_publisher.py\` include ora un test integrato del percorso Git-only: \`run_task_once\` → LocalPolicy → intake/claim → workspace fixture sintetica → controlli statici e report → publication preflight → \`publish_prepared_task\` → branch snapshot e draft PR tramite provider fittizio. Il test usa un bare remote temporaneo, controlla che \`main\` resti invariato e che il commit pubblicato abbia un solo parent uguale alla base approvata. La modifica della workspace è eseguita direttamente dal test harness, non da task code o Goose.

Stati attesi: \`execution=not-performed\`, \`goose=not-invoked\`, \`polling=not-started\`. Il test non abilita \`allow_goose_execution\`, non usa credenziali e non contatta un servizio GitHub reale. La pubblicazione è confinata al bare remote temporaneo del test; la PR è simulata da un provider fake.



## V1-AC — polling one-shot supervisionato

La CLI `orchestrator_cli poll-once` effettua una sola scansione dell'inbox e valuta ogni task contro la LocalPolicy esterna al checkout.

- Senza `--prepare-task-id` è read-only: fetch, validazione e classificazione; nessun claim, workspace, report o publisher.
- Con `--prepare-task-id TASK_ID` prepara soltanto quel task se risulta ammesso: ripete l'intake, confronta digest SHA-256 e commit inbox con lo snapshot della scansione, poi usa il lifecycle V1-Z di claim, workspace, controlli statici e report. Non sceglie automaticamente il task successivo.
- Il comando non esegue codice del task, shell, test del repository o Goose; non pubblica branch/PR.
- Default: budget complessivo 120 s, timeout per comando Git 15 s, massimo 100 task inbox. I valori sono limiti del comando e non sono ampliabili dal task.
- `--stop-file /percorso/assoluto/STOP` arresta l'operazione se il file esiste. Deve essere esterno al checkout. Lo stop è verificato tra operazioni Git; ogni singolo processo Git resta limitato dal timeout e dal budget residuo.
- Nessun loop, timer, servizio o scheduler è creato. Lo scheduler resta disabilitato e non esiste polling in background.

Il claim remoto e la preparazione locale avvengono soltanto con l'opzione esplicita `--prepare-task-id`. Un claim o un esito remoto incerto non viene recuperato automaticamente: occorre ispezione e recovery supervisionati. La pubblicazione resta separata e richiede il comando `publish` con `allow_publication: true` nella policy locale; il default è false.
