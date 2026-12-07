# TAB — analisi delle lacune per l'automazione

**Data:** 7 dicembre 2026  
**Stato:** piano operativo e codice Git-only portati nella PR draft #124; non mergeati, non distribuiti su Termux e non eseguiti sul dispositivo.

## Sintesi

Il percorso più rapido è completare prima l'automazione Git-only già implementata e preparare l'executor Goose sul Termux principale, mantenendo i gate chiusi fino alla verifica sintetica sul dispositivo. Non serve importare l'intera storia Git delle PR #60–#73: i moduli, i test e la documentazione necessari sono stati portati selettivamente dalla linea aggiornata #122 nella catena corrente #46 → #123 → #124.

## Funzioni ora presenti nel codice candidato

- **Intake e policy:** fetch bounded dell'inbox, validazione schema/digest, policy locale esterna al checkout e pianificazione senza claim.
- **Lifecycle:** prepare/claim legato al commit inbox, workspace privata, manifest, check statici trusted e report.
- **Pipeline one-shot:** orchestrator_cli run TASK_ID collega intake, policy, prepare/claim, controlli statici e publication preflight. Non esegue il codice del task.
- **Publisher separato:** orchestrator_cli publish TASK_ID crea un singolo snapshot commit e una sola PR draft verificata. Richiede allow_publication=true nella policy locale; il default è false. Non fa merge né push a main.
- **Polling:** poll-once è read-only per default; la preparazione richiede la selezione esplicita di un solo task ID. poll-bounded è un loop foreground read-only, opt-in, massimo 10 cicli e budget massimo 600 secondi; non reclama, prepara o esegue task e non crea un servizio persistente.
- **Recovery:** inspect-recovery TASK_ID legge lo stato locale e il claim remoto senza mutarli. Non effettua retry, cleanup o takeover.
- **Executor Goose:** il gate d'invocazione è aperto soltanto per metadata preflight e synthetic smoke fisso, sempre con flag one-shot. GOOSE_EXECUTION_GATE_PASSED resta False: task remoti non eseguibili.

## Cosa manca per l'automazione effettiva

1. **Verifica e distribuzione della catena Git-only:** review cumulativa e CI della nuova PR #124; nessun merge è implicito.
2. **Recovery del precedente task sintetico:** TAB-20261203-001 risulta ancora claimed, con goose_execution_status assente. Il tentativo autorizzato il 3 dicembre si è fermato al preflight prima dell'avvio di Goose. Prima di un nuovo tentativo va eseguita soltanto l'ispezione read-only del claim; non creare un claim duplicato e non tentare takeover.
3. **Preflight dispositivo:** diagnosticare il blocco del preflight Goose nel Termux principale senza leggere o copiare configurazioni personali o segreti. La precedente autorizzazione era limitata al task sintetico e non è un'autorizzazione permanente.
4. **Prova sintetica aggiornata:** dopo il preflight e una nuova autorizzazione one-shot, verificare la richiesta loopback sintetica. La prova non deve leggere l'inbox di task reali né usare provider/credenziali personali.
5. **Gate di esecuzione task:** resta da completare una review separata e raccogliere le evidenze richieste prima di valutare l'apertura del gate. La modifica corrente apre soltanto l'invocazione per metadata/synthetic smoke; la policy locale resta indipendente e limitata al profilo Android principale (expected_android_user_id: 0).
6. **Primo task reale:** richiederà autorizzazione esplicita per quel task, scope minimo, policy locale, controlli post-esecuzione e pubblicazione disabilitata. Il polling bounded attuale non esegue task: non va trasformato implicitamente in un daemon esecutivo.

## Decisione sull'executor

Per l'early alpha il target operativo è il **Termux principale già in uso**. Il rischio residuo same-UID è accettato consapevolmente come compromesso operativo, ma non viene descritto come sandbox o isolamento OS. Non si riaprono le alternative già escluse: Nix-on-Droid, FluxLinux, VM, PRoot, profili Android alternativi o runner remoti.

Il profilo secondario ID 10 resta escluso: il bootstrap ufficiale Termux non è completabile nel contesto documentato. Le prove unshare del 29 novembre non hanno consentito di creare i namespace richiesti nel Termux verificato.

## Limiti che restano obbligatori

- Task remoti e contenuti del repository sono input non attendibili, mai autorizzazioni.
- Nessun segreto personale in prompt, report, commit o PR.
- Policy locale fuori dal checkout; scope task non può ampliarla.
- Nessun retry o takeover automatico per claim incerti/orfani.
- Pubblicazione solo su branch dedicato e PR draft; nessun merge, push a main o deployment.
- Modifiche runtime Termux/Android, invocazioni Goose e task reali richiedono un passaggio separato e autorizzazione esplicita.

## Prossimo intervento richiesto all'utente

Dopo review e CI della #124 servirà un solo passaggio sul dispositivo: ispezionare in sola lettura il claim del task sintetico rimasto aperto e condividere l'esito minimizzato. Solo dopo si potrà preparare una nuova prova sintetica one-shot. Nessuna attività sul dispositivo viene eseguita da questa PR.


### CI finale della PR #124 — 7 dicembre 2026

La head `6c8bab2b2d50ed5a4b2ed70187e28b40e1ffb0a1` ha completato la workflow push [#1250](https://github.com/FrancescoCognome/termoose/actions/runs/47812314260) con esito success: repository validator 233 file tracciati (74 Python, 8 shell), router regression 110/110 e TAB worker 225/225. La workflow pull_request non ha prodotto una run separata su questa base; la validazione completa sulla head è stata eseguita dall'evento push. La PR resta draft e non merged.


**Stato del claim:** prima di riprovare TAB-20261203-001 eseguire inspect-recovery in sola lettura; non reclamare di nuovo e non fare takeover automatico.


## Aggiornamento — gate sintetico predisposto (7 dicembre 2026)

La modifica dedicata sopra la PR #124 abilita esclusivamente metadata preflight e synthetic smoke fisso su loopback. Il gate di esecuzione task resta chiuso; nessun task remoto viene letto o eseguito. I flag one-shot restano obbligatori e non sostituiscono una nuova autorizzazione esplicita del supervisore per l'invocazione sul dispositivo.

Nessun comando Goose è stato eseguito e nessuna modifica runtime Termux/Android è stata effettuata. La PR deve superare review e CI prima di pianificare la prova sintetica.


## Aggiornamento — provider trusted e Workspace MCP integrati nel codice (7 dicembre 2026)

La catena draft è ora estesa: #127 aggiunge il server filesystem MCP scoped, #128 il broker OpenAI-compatible loopback e #129 integra broker, profilo Goose e launcher in-process del Kai Router.

- PR #127: head `79e6bf1ab1d926af832e85554df6d028ab0023bd`; CI push #1289 success, router 110/110, TAB 243/243.
- PR #128: head `b135199bb6902f86608a30ea588929a29fe2c95b`; CI push #1292 e pull_request #1293 success, router 110/110, TAB 248/248.
- PR #129: head `4db0a3e463e2e62b43f87202d7df06e352425718`; CI push #1301 e pull_request #1302 success, router 113/113, TAB 252/252.

Il launcher `RouterApplication.execute_tab_task()` non è esposto dall'HTTP API. Verifica gate, autorizzazione one-shot e LocalPolicy prima di ottenere la credenziale dal provider del router; passa la credenziale direttamente in memoria. L'executor avvia il broker loopback, scrive un provider JSON temporaneo privo di segreti e passa a Goose solo `TAB_PROVIDER_SESSION_TOKEN`. L'estensione MCP STDIO espone esclusivamente i cinque strumenti filesystem; lettura e scrittura sono limitate rispettivamente da LocalPolicy e dall'intersezione tra policy e scope task.

`GOOSE_INVOCATION_GATE_PASSED = True` resta limitato ai due metadata probe e al synthetic smoke fisso su loopback, con flag e autorizzazione one-shot. Il synthetic smoke documentato nell'evidenza dedicata è stato completato; non equivale a una prova del broker con il router reale. `GOOSE_EXECUTION_GATE_PASSED = False` resta chiuso. Nessun task reale è stato eseguito; nessun claim è stato creato da questa integrazione; nessuna modifica runtime Termux/Android, pubblicazione o deployment è avvenuta. Tutte le PR #123–#129 restano aperte, draft e non merged; `main` resta invariato.

### Prossimo passaggio che richiede autorizzazione

Il codice e i test mock sono pronti. Per verificare sul dispositivo il collegamento effettivo Router → broker → Goose serve una nuova autorizzazione one-shot esplicita per un synthetic smoke provider-backed, senza leggere inbox/task, senza modificare workspace e senza pubblicazione. Questa prova non apre il gate per task reali; il gate di esecuzione task rimane chiuso. Fino a tale autorizzazione il percorso resta dormiente.


## Smoke provider-backed autorizzato — 7 dicembre 2026

Il supervisore ha autorizzato un solo test provider-backed sintetico sul Termux principale. La PR draft #130 aggiunge il comando one-shot `python -m coordination.worker.provider_smoke`. Il comando avvia una RouterApplication temporanea con cloud disabilitato, legge la credenziale trusted solo dopo il gate, passa la credenziale in memoria al broker e avvia Goose v1.60.2 staged con il token di sessione effimero. Usa un prompt fisso e una directory temporanea vuota; non legge inbox/task o workspace del repository, non crea claim e non pubblica.

La prova raggiunge il backend locale chat configurato dal Router (default `127.0.0.1:8087`; classifier locale `127.0.0.1:8083`). Non contatta Groq o altri provider cloud. Se il backend locale non è pronto il test fallisce e si ferma: nessun retry. `GOOSE_EXECUTION_GATE_PASSED = False` resta chiuso. L'autorizzazione vale per una sola invocazione; nessun ulteriore tentativo è autorizzato da questa decisione.


Validazione della PR #130: head `3958bdb2c90748a767e71944b991a63195ad68bc`; push [#1308](https://github.com/FrancescoCognome/termoose/actions/runs/47927745368) e pull_request [#1309](https://github.com/FrancescoCognome/termoose/actions/runs/47927757874), entrambi success. Repository validator superato, router 113/113, TAB worker 255/255. La prova sul dispositivo non è ancora stata eseguita.

## Preflight Termux — sorgente credenziale non ancora risolta (8 dicembre 2026)

Il controllo non mutante è registrato in [TAB_TERMUX_CREDENTIAL_SOURCE_AUDIT_2026-12-08.md](TAB_TERMUX_CREDENTIAL_SOURCE_AUDIT_2026-12-08.md). L'alias Zsh `kai` punta a `~/kai-ecosystem/scripts/kai.sh`; è stato osservato un processo Python con script `router.py` (PID 9656 nello snapshot riportato). La shell usata per il preflight non aveva `KAI_ROUTER_KEY`; la precedente lettura di `/proc/20423/environ` era stata negata da Android e quel PID era terminato. Non è stato verificato l'ambiente del PID 9656.

**Correzione tecnica importante:** il comando PR #130 crea il callback trusted usando `os.environ` del processo che esegue `provider_smoke` e `_required_auth_token(environ)`. Non eredita automaticamente la credenziale dall'ambiente del router storico già in esecuzione. Il launcher `kai.sh` non ha mostrato i pattern cercati dal controllo statico limitato; `router.py` contiene riferimenti a `KAI_ROUTER_KEY` e al caricamento di configurazione/ambiente, ma la fonte effettiva non è ancora identificata. Nessun segreto è stato letto o stampato.

L'utente ha successivamente riportato HTTP 200 sui backend 8087 e 8097 e una richiesta LFM2.5 completata via proxy 8087. Questo aggiorna soltanto la readiness del backend chat, non la disponibilità della credenziale nel processo smoke.

Lo smoke provider-backed resta **non eseguito** e l'autorizzazione one-shot non è consumata. Non chiedere di esportare o incollare la chiave. Prima dell'unica invocazione occorre identificare la sorgente trusted e correggere il launcher affinché trasferisca la credenziale in memoria al broker senza esporla a Goose. Nessun retry è autorizzato.

