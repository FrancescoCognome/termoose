# Termoose Agent Bridge (TAB) — design v1

> **Documento storico / superato per il primo alpha (15 dicembre 2026).** Questo design descrive la prima architettura Goose/inbox. Per il percorso operativo corrente prevalgono D-026–D-028, [il ciclo PR-driven](TAB_CHATGPT_GITHUB_TERMUX_EXECUTION_LOOP_2026-12-11.md) e [l'architettura ibrida](../CHATGPT_TERMOose_TERMUX_HYBRID_2026-12-12.md): PR draft come task envelope, commit SHA esatto, dispatcher TAB deterministico, Goose opzionale e differito. Il contenuto seguente è conservato per provenienza e riuso selettivo, non come istruzione di eseguire Goose.

**Stato al 3 dicembre 2026:** specifica V1-A e tranche Git-only V1-B–V1-N/V1-Z, V1-Y, V1-AB e V1-AC sono in branch stacked di revisione; V1-AB verifica il ciclo Git-only end-to-end con remote e provider PR sintetici, V1-AC aggiunge polling esplicito one-shot. V1-AD aggiunge un adapter Goose per Termux principale, ma il kill switch resta chiuso. PR #90/#91/#93/#94 sono draft, open e non mergeate. Nessun task remoto o Goose reale è stato eseguito.  
**Configurazione utente:** autonomia `supervised`; pubblicazione `pr`.  
**Ambito:** coordinamento asincrono ChatGPT ↔ Goose attraverso il repository Git.

## 1. Obiettivo

TAB è progettato per rendere il repository Termoose un canale persistente e revisionabile per coordinare incarichi e risultati. L'obiettivo è assegnare lavoro a Goose su Termux; l'implementazione Git-only comprende intake, policy, claim, workspace, controlli statici, report, publication preflight e publisher draft supervisionato, oltre a una prova end-to-end sintetica. Il publisher è separato e richiede opt-in locale; non è un'azione implicita di `run`. Goose non è invocato: l'adapter è presente ma hard-disabled. Il repository è il protocollo condiviso, non un message broker né un'autorità di sicurezza.

La prima versione non richiede database, broker, server aggiuntivi o un servizio cloud proprietario.

## 2. Attori e responsabilità

| Attore | Responsabilità | Non è autorizzato a fare |
|---|---|---|
| ChatGPT | Preparare task circoscritti, leggere report, rivedere diff/PR e aggiornare la documentazione | Eseguire o autorizzare implicitamente operazioni sul dispositivo |
| TAB worker | Attuale: intake Git one-shot, validazione, policy, claim, workspace, controlli statici, preflight e publisher draft supervisionato. Futuro: adapter Goose dopo gate | Attuale: non invoca Goose né esegue codice task; pubblica solo con comando esplicito e allow_publication locale; sempre: non modifica policy, non legge segreti non necessari, non fa merge/deployment |
| Goose CLI | Esecutore one-shot candidato tramite V1-AD nel profilo Termux principale (Android user 0), dopo gate e autorizzazione separata | Attualmente hard-disabled; non è una sandbox, conserva i permessi dello stesso UID e non può cambiare policy o ampliare scope |
| Git remote | Conservare task, stati, report e branch/PR | Sostituire i controlli locali o garantire l'esecuzione continua |

Goose e TermSearch mantengono repository e lifecycle indipendenti. TAB è codice/integrazione proprietaria Termoose e non incorpora il sorgente upstream.

## 3. Modalità operativa

1. ChatGPT prepara un task validato in `coordination/inbox/`.
2. Il worker effettua intake Git one-shot esplicito, verifica schema, policy, limiti e prerequisiti. Il polling continuo non è attivo.
3. Il worker acquisisce un claim esclusivo per task; claim duplicati o ambigui producono stop e richiedono recovery supervisionato.
4. Il worker crea una workspace snapshot non esecutiva a partire dal commit verificato.
5. **Passo attualmente bloccato:** Goose non viene invocato e nessun codice del task viene eseguito finché il gate non è chiuso con evidenze e non è stata concessa un'autorizzazione one-shot separata. Il supervisore ha accettato il rischio same-UID soltanto per un eventuale test sintetico controllato; ciò non apre il gate e non equivale a un confine OS.
6. Il worker esegue soltanto i controlli statici built-in, verifica integrità/scope/segreti e registra un report.
7. V1-N produce un publication preflight non mutante; V1-Z collega intake, policy, prepare/claim, check e preflight in un comando one-shot.
8. V1-Y, con una seconda invocazione esplicita, ricarica la LocalPolicy e rifà i controlli immediatamente prima di creare un singolo commit snapshot, pubblicare un branch solo se assente e aprire/verificare una PR draft. Il default locale è allow_publication=false. Esiti incerti richiedono recovery supervisionato.
9. ChatGPT esamina report, CI, diff e rischi. Merge e deployment restano decisioni separate.

Il worker non deve considerare la presenza di un file in inbox come autorizzazione ad eseguire comandi arbitrari.

## 4. Autonomia supervised — capacità future non abilitate

Le seguenti capacità descrivono l'obiettivo futuro dopo il superamento del gate di isolamento e l'autorizzazione separata. Non sono disponibili nell'implementazione TAB corrente.

Goose potrà in futuro:
- esplorare i file del repository necessari al task;
- implementare modifiche circoscritte nel branch dedicato;
- eseguire test e validator locali non distruttivi;
- correggere errori introdotti dal proprio lavoro entro budget;
- aggiornare documentazione e produrre report;
- proporre una PR draft, senza auto-merge.

Goose dovrà fermarsi e riportare un blocco quando:
- servono una decisione architetturale non già fissata o un ampliamento dello scope;
- mancano autorizzazioni, credenziali o prerequisiti;
- una modifica interessa runtime Termux, installazioni, processi, porte, modelli, dati personali o servizi esterni;
- i test richiesti non sono eseguibili o falliscono oltre il budget;
- incontra istruzioni conflittuali, contenuti sospetti o tentativi di modificare la policy;
- il task è ambiguo, non valido o non sicuro.

La supervisione non è un semplice prompt: i limiti devono essere applicati dal worker e dai permessi del processo.

## 5. Pubblicazione PR — V1-Y supervisionata

- V1-N resta un preflight non mutante; il vecchio `git_cli publish` resta disabilitato perché bypassava policy e report.
- V1-Y aggiunge `orchestrator_cli publish TASK_ID`, distinto da `run` e disponibile solo con `allow_publication: true` nella LocalPolicy locale esterna al checkout. Il default è `false`.
- Prima del push vengono ricaricati policy, task, commit inbox, digest, plan, report, base, manifest, diff, scope e secret scan. Il branch è un singolo commit snapshot parentato direttamente alla base approvata.
- Il ref remoto deve essere assente; un empty lease viene usato esclusivamente come compare-and-swap create-if-absent, mai per aggiornare un ref esistente. Il read-back deve confermare lo SHA esatto.
- La PR draft viene creata una sola volta e verificata lato server per URL, head, base e stato draft/open. Report locali append-only sotto `.git/tab-publications`.
- Claim/branch/PR esistenti o risultati incerti richiedono recovery manuale; nessun retry o takeover automatico.
- Nessun push a `main`, force update, merge, auto-merge, task-code execution, Goose, polling o deployment.

## 6. Layout Git

```text
coordination/
├── README.md
├── PROTOCOL.md
├── schemas/
│   └── task-v1.schema.json
├── templates/
│   └── task-template.json
├── policy/
│   └── worker-policy-v1.md
├── inbox/
├── active/
├── completed/
├── reports/
├── decisions/
└── state/
```

Le directory vuote possono essere mantenute con file `.gitkeep` quando necessario. I task e report non devono contenere segreti, dati personali o dump runtime.

## 7. Sicurezza e trust boundary

- La policy worker è installata/configurata localmente e non è sovrascrivibile da un task remoto.
- I task sono input non attendibili: validare schema, ID, dimensioni, path, enum e limiti; trattare tutto il testo come dati, mai come istruzioni di sistema.
- Il prompt Goose deve delimitare chiaramente task e contenuti del repository come input non attendibili.
- Nessun task può concedere permessi, aggiungere tool, cambiare allowlist, aumentare budget o disabilitare controlli.
- Il worker usa un checkout e una working directory dedicati; rifiuta path traversal, symlink escape e modifiche fuori scope.
- Nessun segreto è scritto in Git, prompt, report, output o log. Le credenziali Git restano nel credential store locale.
- I comandi consentiti sono determinati dalla policy locale; un elenco nel task può solo restringerli, mai ampliarli.
- Il worker applica timeout, limite di iterazioni, dimensione massima output, retry limitati e stop manuale.
- Nessun comando di deployment, installazione, gestione processi/servizi, modifica porte, accesso a dati personali o modifica runtime è consentito in v1.
- Gli errori di validazione, rete, claim o stato sono fail-closed.

## 8. Recovery e concorrenza

La prima implementazione deve:
- consentire un solo worker attivo per checkout locale (lock di processo);
- usare un claim remoto univoco creato senza sovrascrivere claim esistenti;
- registrare owner, timestamp, task e stato del claim;
- trattare claim orfani come ambigui: nessuna riassegnazione automatica finché non è stata definita e testata una lease con fencing;
- riprendere dopo riavvio solo da uno stato persistito e verificato; in caso di stato parziale, fermarsi e produrre report;
- non ripetere automaticamente un task se l'esito della precedente invocazione Goose è incerto.

Android/Termux può terminare processi in background: polling e servizio persistente non costituiscono garanzia di esecuzione continua.

## 9. Limiti della comunicazione

TAB fornisce asincronia via Git, non un canale push verso una sessione ChatGPT già terminata. ChatGPT non viene risvegliato automaticamente quando Goose pubblica un report. Alla sessione successiva, ChatGPT controlla report e PR.

## 10. Fasi di implementazione

1. **V1-A — specifica e contratti:** protocollo, schema e policy.
2. **V1-B–V1-C — worker offline e trasporto Git:** parsing, state machine, fetch inbox e claim esclusivo; nessuna esecuzione Goose.
3. **V1-E–V1-N/V1-Z — orchestrazione Git-only:** policy locale, audit report, workspace snapshot, controlli statici, secret scan, claim legato a commit/digest e pipeline one-shot fino al preflight non mutante.
4. **V1-O — hardening:** disabilitazione del publisher legacy che poteva bypassare policy e report.
5. **V1-Y — publisher supervisionato:** seconda invocazione esplicita, allow_publication locale false-by-default, snapshot commit singolo, branch create-only, PR draft verificata e report append-only.
5. **Executor evaluation:** confronto non mutativo di confini OS Android/Linux/remoti; eventuale executor remoto richiede revisione esplicita di D-022.
6. **Goose adapter V1-AD:** adapter per il profilo Termux principale, attualmente hard-disabled. L'accettazione same-UID del 3 dicembre 2026 vale soltanto per un eventuale test sintetico controllato; prima del test restano necessari review avversariale, dry-run e autorizzazione one-shot separata. Non è una sandbox. L'hardening OS più forte è TODO post-automazione.
7. **Deployment rehearsal:** piano, backup/rollback e autorizzazione esplicita separata prima di qualsiasi installazione o servizio Termux.

Ogni fase richiede PR, CI, review e aggiornamento della documentazione. Il completamento di una fase non autorizza automaticamente la successiva.

## 11. Criteri di accettazione V1-A

- [x] Autonomia `supervised` e pubblicazione `pr` formalizzate.
- [x] Ruoli e confini di fiducia definiti.
- [x] Task contract versionato e template di esempio.
- [x] Regole fail-closed, recovery e limiti di runtime documentati.
- [ ] Schema validato automaticamente in CI.
- [x] Core offline V1-B implementato: parser/validator, state machine, lock, persistenza atomica e test sintetici.
- [x] Git adapter V1-C implementato per fetch/validate inbox e claim remoto; primitive push/PR esistono ma il publisher CLI è disabilitato finché non è integrato con V1-N.
- [x] V1-N publication preflight non mutante; V1-Z pipeline one-shot fino al preflight, con execution/Goose/polling/publication ancora disabilitati.
- [x] Publisher draft one-shot V1-Y implementato in branch/PR di revisione; CI e review della tranche restano da verificare.
- [ ] Polling/scheduler opt-in, default disabilitato, restano da completare.
- [ ] Goose adapter V1-D e deployment rehearsal V1-E restano gate separati.
- [ ] Compatibilità Goose/Termux verificata separatamente.


## Addendum V1-AA / D-024 — Goose nel profilo Android secondario

La PR #74 introduce l'adapter Goose one-shot e il comando `orchestrator_cli execute`. La decisione D-024 sceglie l'utente Android secondario `termoose` (ID 10) come confine esterno. Il profilo principale conserva Kai e i servizi esistenti; non si aggiungono FluxLinux, PRoot, Debian o container.

L'adapter richiede `allow_goose_execution: true` e `expected_android_user_id: 10` nella LocalPolicy privata esterna al checkout. Timeout, limite output, limite turni e controlli post-esecuzione sono applicati localmente; il processo Goose non viene eseguito tramite shell e non riceve un TTY. La pubblicazione resta separata e richiede `allow_publication: true` oltre al flag CLI `--publish`.

**Limiti:** Android multi-user è il confine tra profili; Goose conserva tutti i permessi del proprio UID Termux dentro il profilo 10 e l'accesso alla rete. Prompt, cwd e scope non sono sandbox. Eventuali token/API key nel HOME del profilo 10 sono leggibili da Goose e dai processi figli: non configurare credenziali GitHub write né abilitare la pubblicazione finché questo rischio non è stato accettato o sostituito da un credential broker separato. Nessun polling, retry automatico, merge o deployment.

L'adapter è in revisione; nessuna installazione Termux/Goose nel profilo 10, invocazione reale o prova cross-user è stata eseguita da questa PR. Prima dell'attivazione servono intervento autorizzato sul dispositivo, verifica UID/HOME, assenza di Shevery/ADB/rish e task sintetico.

Dettagli: [TAB_GOOSE_SECONDARY_USER_EXECUTOR.md](TAB_GOOSE_SECONDARY_USER_EXECUTOR.md).


---

## Aggiornamento V1-AD — executor Goose early alpha (2 dicembre 2026)

La precedente impostazione che mantiene Goose automatico bloccato fino alla dimostrazione di un confine OS esterno è superata per l'early alpha. TAB può invocare Goose direttamente nel profilo Termux principale, senza container, VM, PRoot, profilo Android secondario o runner remoto. Il processo mantiene i permessi del medesimo UID e **non è una sandbox**; il rischio residuo è accettato per questa fase e resta esplicito.

La PR draft #93 collega il comando one-shot `execute` all'executor già presente. L'esecuzione richiede LocalPolicy esterna e opt-in esplicito (`allow_goose_execution: true`, `expected_android_user_id: 0`); la pubblicazione resta separata (`allow_publication: true` e `--publish`). Restano task non attendibili, workspace snapshot, timeout/limiti, controlli post-esecuzione, nessun retry automatico, nessun merge e nessun push a `main`.

Questa decisione non autorizza deployment o modifica runtime Termux. Nessun task remoto o invocazione Goose reale è stata ancora eseguita da TAB.


---

## Decisione aggiornata V1-AD — 3 dicembre 2026

Il supervisore ha accettato esplicitamente il rischio same-UID nel profilo Termux principale **soltanto per un eventuale test sintetico controllato**. Non è una sandbox e non autorizza task reali, uso automatico continuativo, invocazione Goose, chiusura del gate o deployment. Prima del test restano necessari i controlli avversariali applicabili, un dry-run senza task code e una distinta autorizzazione one-shot.

L'hardening OS più forte (isolamento effettivo di filesystem, processi e rete) è registrato come TODO post-automazione dello sviluppo in `TAB_GOOSE_SECURITY_GATE.md`. Il rinvio non modifica il kill switch: `GOOSE_EXECUTION_GATE_PASSED = False`.

La prova end-to-end Git-only e il polling one-shot sono verificati in CI nelle PR draft #90 e #91; l'adapter hard-disabled è in #93 e le correzioni/test aggiuntivi in #94. La catena resta stacked e non mergeata. Nessuna invocazione Goose, task remoto o modifica runtime è stata eseguita.



## Stato live aggiornato — 7 dicembre 2026

La linea Goose V1-AD e le tranche successive di gate, metadata preflight, smoke sintetico, diagnostica, endpoint e CA/TLS sono consolidate nella PR draft [#122](https://github.com/FrancescoCognome/termoose/pull/122), basata sulla PR #117. La head corrente è `074dba66064cbbd24b8de35ff73ec03eef226216`; la CI completa su questa head è in corso. L'ultima head con CI push e pull_request entrambe verdi è `074dba66064cbbd24b8de35ff73ec03eef226216` (router 102/102, TAB worker 217/217).

La catena #117 → #114 → #111 → #106–#93 resta stacked. #93 è diverged rispetto alla head corrente #91 (60 ahead / 12 behind); il confronto diretto della linea #122 con `main` è 863 ahead / 11 behind. Non è quindi una PR autonoma pronta per merge in `main`. Le PR #115, #116, #118, #119, #120 e #121 sono chiuse senza merge; i contenuti adottati sono nella #122, mentre il workaround keyring inefficace della #118 è escluso.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano separati e chiusi. Il test sintetico su Termux è evidenza storica limitata alla head #120 testata: non dimostra isolamento OS, non autorizza ulteriori invocazioni e non abilita task remoti o deployment.


**Aggiornamento CI finale — 7 dicembre 2026:** PR #122 head `074dba66064cbbd24b8de35ff73ec03eef226216`, base #117, compare 25 ahead / 0 behind. Push [#47718303497](https://github.com/FrancescoCognome/termoose/actions/runs/47718303497) e pull_request [#47718307628](https://github.com/FrancescoCognome/termoose/actions/runs/47718307628) success: validator 227 file (71 Python, 8 shell), router 102/102, TAB worker 217/217. Il confronto diretto con `main` resta 863 ahead / 11 behind (diverged); la catena non è pronta per merge autonomo.


## Stato live finale — 7 dicembre 2026

PR [#122](https://github.com/FrancescoCognome/termoose/pull/122), head `ff6dafb4338504d9dd1dd1fa4eeca1e08ed67773`, draft/open/mergeable, base immediata #117. Compare base #117 → head: 38 ahead / 0 behind. CI sulla head esatta: push [#47718773735](https://github.com/FrancescoCognome/termoose/actions/runs/47718773735) e pull_request [#47718780410](https://github.com/FrancescoCognome/termoose/actions/runs/47718780410), entrambe success; validator 227 file (71 Python, 8 shell), router 102/102, TAB worker 217/217.

La catena upstream resta bloccata dalla divergenza #93 rispetto alla head corrente #91 (60 ahead / 12 behind) e presenta conflitti a tre vie in quattro file. Compare diretto `main` → head #122: 876 ahead / 11 behind, diverged. #122 non è una PR autonoma verso `main`; nessun merge è stato eseguito. Le PR #112, #113, #115, #116, #118, #119, #120 e #121 sono chiuse senza merge dopo il consolidamento dei contenuti applicabili; #117 resta aperta/draft come base della #122.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. Nessuna invocazione Goose, task remoto, deployment o modifica runtime Termux/Android è stata eseguita.


---

## Stato live aggiornato — 7 dicembre 2026

La catena TAB Goose è stata riallineata con merge commit non-forzati: #91 → #93 → #94 → #95 → #96 → #97–#106 → #111 → #114 → #117 → #122. Le PR della catena restano open/draft/non-merged; nessuna è stata retargettata su `main`.

La PR [#122](https://github.com/FrancescoCognome/termoose/pull/122) usa come base la head #117 `9c9c1f52ab4ad3c3cfee526d4836030233d6c983`. La head aggiornata #122 è `cf3f2bc794d471d50e09bd566fe666662abca14b`; compare base → head 44 ahead / 0 behind. CI sulla head esatta:
- push [#47785672926](https://github.com/FrancescoCognome/termoose/actions/runs/47785672926): success;
- pull_request [#47785682648](https://github.com/FrancescoCognome/termoose/actions/runs/47785682648): success.
- Repository validator: 227 file tracciati, 71 Python, 8 shell; router regression superata; TAB worker **222/222 test superati**.

L'integrazione conserva polling bounded foreground read-only (#91), recovery claim read-only (#106), profilo temporaneo e harness sintetico (#111/#114), gate d'invocazione (#115), diagnostica bounded e correzioni endpoint/CA-TLS (#117 e contenuti consolidati in #122). Il workaround keyring della #118 resta escluso perché inefficace sul dispositivo.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. I flag CLI e la LocalPolicy non possono aprirli. Nessuna invocazione Goose, metadata preflight, synthetic smoke, task remoto, deployment o modifica runtime Termux/Android è stata eseguita nel riallineamento. La CI verde non equivale a review o autorizzazione.


## Stato operativo aggiornato — 7 dicembre 2026

La PR draft #124 integra la pipeline Git-only one-shot, il publisher supervisionato, polling bounded read-only e recovery read-only nella catena corrente. Il prototipo Goose resta hard-disabled dai due gate statici. La scelta early-alpha del Termux principale e l'accettazione del rischio same-UID sono registrate in D-025; non equivalgono a sandbox o autorizzazione per task reali.


### CI finale della PR #124 — 7 dicembre 2026

La head `6c8bab2b2d50ed5a4b2ed70187e28b40e1ffb0a1` ha completato la workflow push [#1250](https://github.com/FrancescoCognome/termoose/actions/runs/47812314260) con esito success: repository validator 233 file tracciati (74 Python, 8 shell), router regression 110/110 e TAB worker 225/225. La workflow pull_request non ha prodotto una run separata su questa base; la validazione completa sulla head è stata eseguita dall'evento push. La PR resta draft e non merged.
