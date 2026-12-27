# TAB — correlazione request/receipt e grant monouso

**Stato:** fotografia main al 27 dicembre 2026, dopo il merge della PR #270: correlazione, receipt builder, consumer audit-only e ledger SQLite con grant session-bound sono implementati. La tranche sul branch `feat/tab-weekly-local-auth-20261227` aggiunge un login locale settimanale davanti alla CLI V1-A; non è ancora merged, installata o attiva. Il publisher receipt-only resta separato, default-disabled e senza uso live del PAT. I cinque operation ID registrati restano non-dispatchable; verifica Termux end-to-end, dispatcher e polling non sono attivi.

> Nota di lettura: le sezioni 1–13 conservano requisiti e fotografie storiche del design precedente. Per decisioni approvate e stato implementativo aggiornato prevalgono le sezioni 14 e 15; la sezione 15 è la fotografia verificata più recente e sostituisce le affermazioni storiche incompatibili.

Questo documento specifica i controlli sui contratti introdotti dalle PR #216 e #217 e definisce un modello candidato per il grant locale monouso. `coordination/worker/pr_cluster_protocol.py` implementa soltanto parsing JSON con rifiuto delle chiavi duplicate e correlazione pura request/receipt, senza I/O o effetti collaterali. `coordination/worker/pr_cluster_operations.py` registra quattro ID del cluster audit-only e il publisher receipt-only come quinta capability; tutte hanno `dispatch_enabled=False`. `snapshot` e `reconcile_receipt` sono `metadata_only`; `prepare_audit` e `audit_trusted` sono stage locali read-only; `publish_receipt` è `implemented_mutating_local`, grantable soltanto come operazione singola e protetto da policy locale default-disabled. `pr_cluster_receipt_readback.py` fornisce l'adapter GET-only anonimo bounded; il nuovo publisher lo usa per preflight e riconciliazione. Dequeue e requeue restano non registrati. I moduli di stage e il registry restano privi di autorizzazione e dispatch; il confine del grant è implementato separatamente in pr_cluster_grant.py e consumato dal coordinatore locale. `coordination/worker/pr_cluster_audit.py` aggiunge una validazione pura della coerenza dell'audit rispetto agli SHA fissati e al relativo exit code; non esegue l'auditor; lo stage locale separato `pr_cluster_audit_stage.py` implementa `audit_trusted_workspace()`. `coordination/worker/pr_cluster_snapshot.py` espone inoltre il solo confine di acquisizione read-only di una PR esplicitamente fissata; il client sottostante continua a eseguire le verifiche di repository ID e SHA. Non crea grant né autorizza l'operazione. `coordination/worker/pr_cluster_prepare.py` implementa lo stage `tab.pr.prepare_audit.v1`, con accesso GitHub GET-only e scrittura locale bounded della workspace privata (selezione esplicita, preflight del pin Git trusted e dell'auditor audit-only, fetch trusted con token READ scartato dopo l'uso, workspace privata detached) riusando i confini esistenti e il lock di invocazione HOME; non crea né consuma grant, non pubblica e non è un consumer runtime. `coordination/worker/pr_cluster_audit_stage.py` implementa `audit_trusted_workspace()` su una workspace già preparata: non effettua fetch o richieste GitHub, non legge credenziali, ri-verifica integrità e identità e invoca soltanto l'auditor trusted read-only; resta non dispatchable. Il modello iniziale in-memory è stato superato dal ledger persistente descritto nella sezione 14. La PR #241 ha integrato il consumer locale in-process; la tranche #246 lo aggiorna per richiedere un grant locale e consumarlo dopo il preflight, senza collegarlo a un dispatcher.

## 1. Correlazione request/receipt

Il JSON Schema valida ciascun documento separatamente. Dopo la validazione di entrambi gli schemi, il builder receipt v1 usato dal consumer applica la verifica incrociata tramite l'helper puro `correlate_request_receipt()`. Il builder valida entrambi i documenti prima della correlazione.

Devono coincidere esattamente:

| Request | Receipt |
|---|---|
| `request_id` | `request_id` |
| `repository` | `repository` |
| `repository_id` | `repository_id` |
| `pull_request.number` | `pull_request.number` |
| `pull_request.base.sha` | `pull_request.base_sha` |
| `pull_request.head.sha` | `pull_request.head_sha` |

Ulteriori invarianti:

1. Ogni chiave di `receipt.outcomes` deve appartenere a `request.operation_ids`.
2. Un outcome non può comparire due volte; il formato JSON object già garantisce chiavi univoche dopo il parsing, ma il parser deve rifiutare chiavi duplicate nel testo JSON.
3. La receipt può riportare un sottoinsieme degli operation ID richiesti soltanto quando il flusso è stato bloccato o è in dubbio. Una receipt `completed` o `failed` deve avere un outcome per ogni operation ID richiesto.
4. La semantica proposta per lo stato aggregato è: `in_doubt` prevale su tutto; altrimenti `blocked` prevale su `failed`; `failed` richiede tutti gli outcome e almeno un esito `failed`; `completed` richiede tutti gli outcome `succeeded`.
5. `audit_status=findings` non equivale a un errore di esecuzione: un audit può terminare `succeeded` e riportare `findings`.
6. Una receipt non correlata, incompleta in modo incompatibile con lo stato dichiarato o con outcome non richiesti viene rifiutata. Non deve essere corretta automaticamente.

La correlazione prova soltanto che i due documenti dichiarano la stessa identità. Non autentica il produttore della receipt e non dimostra che l'operazione sia stata eseguita.

## 2. Contenuto del grant locale

Il grant non è un campo della request GitHub e non deve essere pubblicato nella receipt. È un record locale creato soltanto dopo una conferma manuale che mostri almeno:

- repository e ID numerico;
- numero PR, base ref/SHA e head ref/SHA;
- operation ID esatti, descrizione leggibile ed effetti;
- classe di rischio e credenziali eventualmente coinvolte;
- hash della policy locale e digest/versione dei componenti trusted;
- durata effettiva del grant e conseguenza della scadenza;
- indicazione esplicita che il grant non autorizza codice PR, shell, test/build PR, Goose o operazioni non elencate.

Il grant lega questi dati a un identificatore locale non riutilizzabile e a un nonce casuale. Il nonce non è un segreto da inserire nei task remoti; serve soltanto a impedire il riuso del record locale. La request remota non può scegliere TTL, policy, componenti, nonce, storage o operation ID aggiuntivi.

Il grant è valido solo se l'elenco autorizzato è un sottoinsieme degli operation ID richiesti e ogni ID è presente nel registry locale fidato. Un ID richiesto ma non registrato, disabilitato o non consentito dalla policy causa un blocco.

## 3. Consumo monouso

Modello candidato per ogni operation ID autorizzato:

```text
AVAILABLE
   │ preflight locale superato
   ▼
CLAIMED  ─────► SUCCEEDED
   │           FAILED
   │           BLOCKED (solo se il blocco avviene dopo il claim)
   └─ crash/risultato ambiguo ─► IN_DOUBT
```

Regole:

- Il claim deve essere registrato in modo durevole e atomico **prima** dell'effetto operativo.
- Due invocazioni concorrenti non possono acquisire lo stesso operation ID: una sola può passare da `AVAILABLE` a `CLAIMED`.
- Dopo il claim non è ammesso un secondo tentativo con lo stesso grant, anche se il processo termina con errore.
- Un crash o un esito non riconciliabile dopo il claim diventa `IN_DOUBT`; non si ripete l'operazione automaticamente.
- Il recovery può leggere e classificare lo stato, ma non riportare un'operazione a `AVAILABLE`.
- Un nuovo tentativo richiede una nuova selezione locale e un nuovo grant, dopo avere risolto lo stato precedente.
- Un controllo di precondizioni senza effetti può fallire prima del claim e non consuma l'operation ID. Il confine tra preflight e inizio dell'effetto deve essere esplicito e testato.

Le operazioni GitHub mutative `publish_receipt`, `dequeue_ready` e `requeue_ready` richiedono grant e consenso distinti: non devono essere autorizzate insieme da un unico grant di cluster. La pubblicazione non implica la rimozione della label; la rimozione non implica il riaccodamento.

## 4. Revoca, scadenza e riavvio

- La revoca locale impedisce nuovi claim immediatamente. Non può garantire l'annullamento di un'operazione già in corso; questa resta tracciata fino a esito certo o `IN_DOUBT`.
- La scadenza impedisce nuovi claim quando il tempo locale raggiunge il limite. Non trasforma un'operazione già avviata in un'operazione mai avvenuta.
- La durata deve essere definita dalla policy locale, mai dalla request. **Il default di 20 minuti (1200 secondi) è approvato; l'override per-run resta locale e bounded dalla policy trusted.**
- I timestamp `requested_at` e `reported_at` remoti non sono usati per calcolare la scadenza.
- La scelta della fonte temporale e il comportamento in caso di rollback dell'orologio devono essere specificati prima del runtime. Il modello preferibile è fail-closed; non si deve dedurre una scadenza affidabile da un timestamp remoto.
- Dopo il riavvio del processo o del dispositivo, nessun grant attivo deve essere ripreso automaticamente. Le operazioni rimaste `CLAIMED` vengono recuperate come `IN_DOUBT`; quelle non ancora acquisite diventano non utilizzabili e richiedono nuova conferma. La conservazione del ledger non equivale alla persistenza dell'autorizzazione.

## 5. Invalidazione del contesto

Il grant viene invalidato se cambia anche uno solo dei seguenti elementi:

- request ID, head ref e impronta SHA-256 della request serializzata in UTF-8 con chiavi JSON ordinate e separatori compatti; il parser rifiuta chiavi duplicate;
- repository, ID repository, PR, base SHA o head SHA;
- insieme o ordine canonico degli operation ID autorizzati;
- hash della policy locale;
- versione/digest del consumer, registry, dispatcher, auditor o publisher coinvolto;
- stato locale di revoca, scadenza o recovery.

Una nuova head o base non aggiorna il grant: richiede un nuovo preflight e una nuova conferma.

## 6. Persistenza e concorrenza — requisiti, non implementazione

Il runtime futuro dovrà usare un archivio locale privato con transazioni atomiche, lock e persistenza verificabile. La sequenza minima è: validazione del contesto → controllo grant → scrittura durevole del claim → effetto → scrittura durevole dell'esito. Se non è possibile stabilire se la scrittura o l'effetto siano avvenuti, lo stato diventa `IN_DOUBT`.

Un semplice lock in memoria o un file scritto senza garanzie di atomicità/durabilità non soddisfa il requisito. Il modello Python dei test è soltanto una simulazione in-process: non dimostra comportamento SQLite/filesystem, protezione contro processi con lo stesso UID o sopravvivenza a un crash reale.

## 7. Matrice minima di test mock/offline

| Caso | Esito richiesto |
|---|---|
| Identità request/receipt identica | Accettata |
| Request ID, repository ID, PR o SHA differenti | Rifiutata |
| Outcome non richiesto | Rifiutato |
| Receipt `completed` parziale o con outcome non riuscito | Rifiutata |
| Receipt `in_doubt` con almeno un outcome incerto | Accettata come stato incerto, mai come successo |
| Grant per operation ID non richiesto/non registrato | Rifiutato |
| Policy/component digest diverso | Grant invalidato |
| Secondo claim dello stesso operation ID | Rifiutato |
| Due claim concorrenti | Esattamente uno può riuscire |
| Scadenza raggiunta o revoca | Nessun nuovo claim |
| Crash dopo claim | `IN_DOUBT`, nessun retry |
| Riavvio con grant attivo | Grant non ripreso; nuova conferma necessaria |
| Rollback dell'orologio | Fail-closed |
| Operazione mutativa GitHub insieme ad altre mutazioni nello stesso grant | Rifiutata |

## 8. Decisioni ancora riservate al proprietario

Questa proposta non decide:

- TTL default 1200 secondi approvato; override dichiarativo per-run entro il massimo della policy trusted, da implementare insieme al grant runtime;
- storage runtime concreto e strategia di recovery;
- fonte temporale e protezione dal rollback;
- modalità UX della conferma locale;
- accettazione del rischio same-UID/egress (D-1);
- scope effettivo del PUBLISHER GitHub (D-2);
- installazione, attivazione e prove Termux (D-5);
- uso operativo della label `tab:ready` (D-6).

Nessuna di queste decisioni viene assunta dai merge delle PR #216/#217 o dalla presente specifica.

## 9. Confini

L'helper puro di correlazione non implementa un consumer runtime, un grant persistente, un dispatcher, un publisher receipt-only o capability eseguibili. Il read-back GET-only in `pr_cluster_receipt_readback.py` è un adapter isolato e non dispatchable, registrato soltanto come metadata-only: quando invocato esegue esclusivamente GET anonimi bounded e non legge credenziali. Il helper puro di correlazione non effettua richieste GitHub. Nessuno dei due modifica Termux. Il modello di grant resta esclusivamente test-side e in-memory: non dimostra atomicità durevole, recovery filesystem o protezione same-UID. Polling, dispatch automatico, codice PR, Goose, pubblicazione automatica e mutazioni label restano disabilitati/non autorizzati.

 
## 10. Stato degli stage locali — fotografia del 25 dicembre 2026

Gli stage `prepare_audit` e `audit_trusted` sono componenti locali separati, non un consumer. `prepare_audit` crea una workspace privata bounded: non muta GitHub, ma comporta una scrittura locale esplicita. `audit_trusted` riceve una `PreparedPrWorktree` già prodotta dal percorso trusted e ri-verifica identità e integrità della workspace; se riceve un lease attivo lo riusa, altrimenti acquisisce autonomamente il lock per-HOME. Il consumer #241 passa lo stesso lease a prepare e audit per mantenere l'ownership durante l'intera sequenza. Lo stage invoca soltanto l'auditor trusted in modalità read-only. Il doctor/self-test preliminare può creare dati sintetici temporanei fuori dalla workspace e li rimuove al termine; la workspace PR non viene modificata. Il lock coordina le operazioni TAB sullo stesso HOME; non è un grant, non autorizza operazioni remote e non offre coordinamento tra dispositivi. La receipt dell'audit è minimizzata e non contiene report grezzo o path locali.

La presenza degli stage nel codice e nel catalogo con `implementation_status="implemented_readonly_local"` non equivale a una capability dispatchable: `dispatch_enabled=False` resta invariato. La PR #241 ha integrato un consumer locale audit-only in-process, ma non introduce grant persistente, claim/consumo atomico, dispatcher, polling o publisher receipt-only e non è collegata al catalogo dispatch. Il read-back GET-only esiste come adapter isolato e metadata-only; il consumer del cluster 1 non lo invoca. Nessuna autorizzazione runtime o prova Termux deriva da questi componenti.

## 11. Aggiornamento dopo PR #230 e #232 — fotografia del 25 dicembre 2026

La PR #230 ha integrato gli helper puri di trasporto receipt v1; la PR #232 ha integrato l'adapter GET-only bounded tab.pr.reconcile_receipt.v1 (merge commit d295c8bb5f5afdd58337e9e2864a93c70e7a8788, CI #51812097197 PASSED sulla head esatta). Il read-back non usa token, non effettua mutazioni e restituisce self-reported; non prova l'esecuzione sul dispositivo. La paginazione GitHub non offre uno snapshot atomico.

Il modello OneUseGrantModel in tests/coordination/test_tab_pr_cluster_protocol.py resta un riferimento esclusivamente in-memory e test-only. Non è importato dal runtime, non usa storage durevole e non autorizza nessuno degli operation ID registrati. In particolare, la presenza di un operation ID nel catalogo metadata-only non deve essere interpretata come eleggibilità al grant: prima del runtime serviranno un registry eseguibile separato, una policy locale, una conferma locale e il collegamento del consumer trusted al flusso di autorizzazione, claim durevole e recovery.

Stato corrente prima della tranche #239–#241: quattro ID registrati, tutti dispatch_enabled=False; tre ID mutativi non registrati; nessun grant persistente, dispatcher o publisher receipt-only. In quella fotografia precedente alla tranche, la PR Draft #241 proponeva un consumer locale audit-only non collegato a dispatch; il default TTL 1200 secondi è approvato, mentre storage, clock, recovery, UX di conferma e decisioni D-1/D-2/D-5/D-6 restano aperte. Questa proposta non abilita runtime.

 
## 12. Consumer locale e TTL approvato — fotografia del 25 dicembre 2026

La PR #241 ha integrato `run_audit_only_cluster()` come coordinatore locale in-process. La funzione accetta una request già fornita dal chiamante trusted locale, ne valida schema e identità contro la selezione repository locale fissa, richiede un client GitHub anonimo e mantiene un solo lease HOME durante prepare → handoff → audit. Prepare include già il preflight PR pinned: il consumer non invoca prima un secondo snapshot. Il builder puro receipt v1 e il lease riutilizzabile, originariamente sviluppati nelle PR #239 e #240, sono integrati tramite #241.

Alla data della PR #241 il consumer non implementava grant, claim, ledger, TTL, persistenza, dispatcher, polling, publisher o operazioni label; la successiva PR #246 ha aggiunto il grant persistente e il claim. La receipt resta in memoria e self-reported. Nessun errore incerto viene ritentato automaticamente: handoff/audit bloccati sono rappresentati come outcome blocked; errori precedenti alla disponibilità di una receipt producono un risultato consumer blocked senza receipt. La composizione #241 è integrata e coperta da CI offline; non è provata su Termux.

## Decisione di riuso tra cluster — 25 dicembre 2026

Il primo cluster è audit-only: non pubblica su GitHub. Questa scelta è condizionata al riuso diretto nel secondo cluster. Il builder puro receipt v1 e il consumer locale devono conservare il risultato nel contratto esistente, senza duplicare schema, correlazione, serializzazione canonica o parser. Il secondo cluster dovrà aggiungere un adapter POST receipt-only con grant/consenso separato e riusare il read-back GET-only già implementato. Nessuna operazione label rientra in questo percorso.

Il grant del cluster 1 non autorizza alcuna mutazione GitHub. Il modello del ledger dovrà rappresentare operation ID e capability in modo estensibile, così che il successivo publisher sia un'operazione distinta e richieda una nuova autorizzazione. Questa decisione non sceglie storage, clock, UX completa, recovery concreto o permessi GitHub.

**Decisione TTL:** default 1200 secondi (20 minuti) approvato; la durata per-run deve essere configurabile dichiarativamente dal chiamante locale, ma soltanto entro il massimo stabilito dalla policy trusted. Un esempio di 2 ore è ammesso solo se tale policy lo consente. Request remote, PR metadata, commenti GitHub e agenti non possono impostare o aumentare TTL. Nessun rinnovo automatico, estensione silenziosa o ripresa del grant dopo riavvio. La scadenza blocca nuovi claim, non interrompe silenziosamente un'operazione già in corso; outcome incerti restano IN_DOUBT. L'implementazione runtime del TTL è stata completata nella PR #246, tracciata nell'issue #237.

La proposta SQLite/clock/recovery pubblicata come commento in #237 è una raccomandazione tecnica non approvata. Non deve essere trattata come scelta di architettura finché non viene accettata esplicitamente.


## 13. Confine preflight/materializzazione — opzione B approvata, fotografia pre-PR #246 (25 dicembre 2026)

Il proprietario ha approvato l'opzione B come architettura di riferimento. Il refactor introduce preflight_pinned_request() e materialize_prepared_workspace():

- il preflight esegue validazione della selezione, snapshot PR pinned e tree bounded via GET, verifica del pin Git e doctor/self-test audit-only. Non legge credenziali READ, non effettua fetch Git e non crea la workspace PR;
- la materializzazione richiede il risultato tipizzato PinnedPrPreflightResult con stato passed, identità e metadati coerenti; soltanto dopo tale controllo legge il token READ e crea la workspace detached tramite il fetch trusted;
- il wrapper prepare_audit_workspace() conserva la compatibilità e mantiene un unico lease HOME attraverso entrambe le fasi;
- la fixture del self-test è temporanea e rimossa; un test dedicato verifica il cleanup.

Il claim durevole dovrà essere inserito tra preflight e materializzazione. Questa tranche non sceglie né implementa storage, SQLite, clock/boot identity, TTL runtime o recovery. Non introduce dispatcher, polling, publisher, label operations, Goose o prove/modifiche Termux. Il consumer #241 continua a invocare il wrapper compatibile e rimane manuale, locale e non dispatchable.


## 14. Decisioni approvate e ledger persistente — 25 dicembre 2026

Questa sezione registra le decisioni approvate e l'implementazione originaria del ledger; per lo stato verificato più recente si veda la sezione 15.

### Decisioni del proprietario

- Storage: SQLite locale in modalità WAL, con `synchronous=FULL`, `foreign_keys=ON` e `busy_timeout` bounded.
- Tempo: `time.clock_gettime_ns(time.CLOCK_BOOTTIME)` e identificativo kernel `/proc/sys/kernel/random/boot_id`. Se uno dei due non è disponibile o valido, il grant fallisce chiuso; nessun fallback a wall clock o `CLOCK_MONOTONIC`.
- Durata: default 1200 secondi; override per-run scelto localmente e limitato da `max_ttl_seconds` della policy trusted. Nessun rinnovo automatico.
- Consumo: un solo claim durevole per run/cluster, con l'elenco completo e ordinato degli operation ID. Gli stati dei singoli stage sono registrati separatamente e non sono ri-eseguibili.
- Recovery: crash o riavvio non riprendono il grant. Gli stage ancora pending diventano `in_doubt`; gli esiti terminali già registrati restano conservati. Nessun replay automatico.

### Implementazione integrata in main dalla PR #246

Il modulo `coordination/worker/pr_cluster_grant.py` introduce:

- `GrantPolicy` e `RunIdentity`, con TTL e identità legati alla request canonica, repository/PR/base/head, operation IDs ordinati, policy digest e component digest;
- `preview_grant()`, che espone un riepilogo non segreto con TTL effettivo, versione/digest policy, PR fissata e operation ID; `issue_grant()` richiede il digest del riepilogo confermato e lo persiste nel ledger, così una modifica tra anteprima ed emissione invalida la conferma;
- ledger privato in `$HOME/.local/state/termoose/tab/run-grants.sqlite3`, con directory 0700 e database/sidecar SQLite 0600;
- claim atomico in `BEGIN IMMEDIATE`, vincolo univoco sul grant consumato e creazione transazionale del run e dei relativi stage;
- transizioni monotone per stage: `pending` → `succeeded`, `failed`, `blocked` o `in_doubt`;
- `recover_abandoned_runs()`, da chiamare soltanto dopo avere acquisito il lock esclusivo HOME: i run ancora `claimed` della sessione precedente diventano `IN_DOUBT`, anche se il dispositivo è rimasto nello stesso boot;
- rifiuto di request, policy, component digest, operation ID, TTL, file o directory non conformi.

Il consumer `run_audit_only_cluster()` richiede un grant locale già confermato, esegue il preflight e commette il claim prima di leggere il token READ o materializzare la workspace. Dopo il claim registra l'esito di prepare e, se richiesto, quello di audit. Un preflight bloccato non consuma il grant. Un errore ambiguo durante la materializzazione porta lo stage a `IN_DOUBT`.

### Limiti e gate ancora aperti

- Questa implementazione è stata integrata in main dalla PR #246; CI #3225 ha validato la head finale e CI post-merge #3226 il merge commit. La verifica Termux resta parziale come descritto nella sezione 15.
- L'API `preview_grant()` prepara il riepilogo e `issue_grant()` richiede sia conferma locale sia il relativo `summary_digest`. Il digest vincola i valori confermati, ma non prova che siano stati mostrati: non esiste ancora una UI/CLI locale di conferma e il chiamante resta trusted.
- Il ledger deve essere aperto una sola volta per sessione; il recovery deve essere invocato sotto il lock HOME esclusivo. La separazione tra lock cooperativo e transazione SQLite resta intenzionale.
- Su Termux sono stati verificati preliminarmente WAL/FULL, BOOTTIME/boot ID, permessi e flock con test temporanei. Crash/power-loss, suspend/resume e recovery/concorrenza end-to-end restano da verificare prima dell'uso reale.
- Nessun dispatcher, polling, publisher, mutazione GitHub, Goose, installazione o attivazione Termux è stato introdotto.


## 15. Stato implementato dopo PR #246 — 26 dicembre 2026

La PR #246 è integrata in `main` (merge commit `d508396f291d4457eb61e1fdb8f04f009981f2b8`). CI #3225 è PASSED sulla head finale della PR; CI post-merge #3226 è PASSED sul merge commit.

### Comportamento implementato

- Ledger SQLite locale con WAL, `synchronous=FULL`, foreign keys, busy timeout bounded e file creato in modo privato/no-follow.
- Grant monouso legato a identità request/PR/base/head, operation IDs ordinati, policy version/digest e component digests.
- Default TTL 1200 secondi; override per-run solo entro i limiti della policy trusted locale; nessun rinnovo automatico.
- Clock basato su `CLOCK_BOOTTIME` e kernel `boot_id`; fail-closed se non disponibili o non validi.
- Preview non segreta con TTL richiesto/effettivo e policy; emissione vincolata al digest della preview confermata. Il digest lega i valori ma non dimostra che una UI li abbia mostrati: la UI/CLI locale completa non è inclusa.
- Claim atomico e durevole con `BEGIN IMMEDIATE`, commit prima della materializzazione e lock HOME separato.
- Nessun replay automatico. Dopo riavvio/cambio boot o esito ambiguo, run/stage non terminali diventano `IN_DOUBT` e richiedono recovery esplicita sotto il lock HOME.

### Evidenze e limiti

Il test preliminare su Termux ha verificato clock/boot ID, SQLite WAL + FULL, foreign keys, lettura dati, permessi 0700/0600 per directory/database/sidecar e flock. È stato un test temporaneo con cleanup verificato; non certifica crash/power-loss, suspend/resume, concorrenza multiprocesso reale o recovery end-to-end del consumer.

Il catalogo resta non dispatchable (`dispatch_enabled=False`). Non sono implementati dispatcher, polling, publisher receipt-only o operazioni label; la separazione publisher/label è tracciata come design-only nell'issue [#249](https://github.com/FrancescoCognome/termoose/issues/249), senza autorizzare il permesso `Issues: write`. Nessuna installazione, attivazione o modifica persistente del dispositivo è stata effettuata.


## 16. Finding di review post-merge #246 — sessione locale e preview completa

Review statica del 26 dicembre 2026, registrata nell'issue [#237](https://github.com/FrancescoCognome/termoose/issues/237).

### Grant AVAILABLE e riavvio del processo

La decisione approvata richiede che dopo il riavvio del processo anche i grant non ancora claimati diventino inutilizzabili e richiedano una nuova conferma. L'implementazione corrente persiste `boot_id`, istante BOOTTIME e TTL, ma non un identificatore di sessione locale. `recover_abandoned_runs()` scade i grant `available` soltanto quando cambia il `boot_id`; dopo un semplice riavvio del processo sullo stesso boot, un grant disponibile può quindi restare claimabile fino al TTL.

Il test che verifica il restart same-boot copre i run già `claimed`, non i grant ancora `available`. La recovery dei run è conservativa, ma la regola di invalidazione dei grant disponibili dopo restart non è ancora implementata/testata.

Non è corretto risolvere scadendo indiscriminatamente tutti i grant `available` dentro `recover_abandoned_runs()`: il consumer invoca la recovery prima del claim e così invaliderebbe anche un grant appena confermato nello stesso flusso. Prima dell'uso serve una session identity trusted, distinta dal boot ID, legata al ciclo locale preview → conferma → claim. I run precedenti già claimati restano `IN_DOUBT`; nessun replay.

### Contenuto della preview e conferma

La specifica §2 richiede che la conferma mostri descrizione leggibile, effetti, classe di rischio e credenziali coinvolte per ciascun operation ID. `preview_grant()` restituisce attualmente identità, operation IDs, policy e TTL, ma non include i metadati `OperationSpec` (descrizione, classe effetti, effetti e precondizioni) né una classificazione esplicita delle credenziali. Il catalogo contiene parte di tali metadati, ma il contratto di composizione con la preview non è ancora espresso né testato.

La UI/CLI locale non è implementata. Il digest della preview lega i valori passati a `issue_grant()`, ma non prova che siano stati mostrati all'operatore. Prima dell'uso, il riepilogo deve essere completo, leggibile e legato alla conferma; in particolare deve rendere visibili token READ, fetch Git, scrittura workspace, lock HOME e fixture sintetica temporanea.

### Stato e criterio di uscita

Questi erano finding statici sul codice integrato dopo la PR #246, non prove di sfruttamento remoto. La PR #251 li ha chiusi nel codice: session identity legata al lease HOME, preview completa, prompt TTY locale, migrazione fail-closed e outcome ordinati. Il consumer resta locale e non dispatchable. Prima dell'uso operativo restano da completare le verifiche Termux di crash/power-loss, suspend/resume, recovery e concorrenza multiprocesso end-to-end.

## Session identity e conferma completa — integrate dalla PR #251

La tranche integrata dalla PR #251 lega ogni grant a un UUID generato localmente a ogni acquisizione del lease HOME. L'identificativo non proviene dalla request, da GitHub o da un agente e resta associato al lease opaco, process/thread-bound.

- L'apertura e la migrazione del ledger richiedono un lease attivo; il costruttore dell'oggetto non crea più directory o database.
- `issue_grant()`, `claim_run()`, `record_stage_outcome()` e `recover_abandoned_runs()` richiedono il lease della sessione con cui il ledger è stato inizializzato.
- Il consumer acquisisce il lease prima del recovery e del preflight; solo dopo un preflight passato costruisce la preview, la passa al callback locale di conferma e, se il callback restituisce esattamente `True`, emette e reclama il grant sotto lo stesso lease. Il lease resta detenuto fino agli outcome.
- La preview ora include, per ogni stage grantabile, descrizione, classe di rischio, classe degli effetti, effetti, precondizioni, credenziali coinvolte, grant eligibility e stato dispatch. Il digest copre l'intero riepilogo.
- Sono grantabili soltanto le sequenze locali implementate `prepare_audit` e, facoltativamente, `audit_trusted`. Gli ID metadata-only `snapshot` e `reconcile_receipt` restano non grantabili. Tutti gli ID continuano ad avere `dispatch_enabled=False`.
- Una nuova sessione sullo stesso boot scade i grant AVAILABLE precedenti e marca IN_DOUBT i run CLAIMED non terminali. Il TTL continua a usare CLOCK_BOOTTIME e boot ID; non esiste rinnovo o replay.
- La migrazione schema v1→v2 è transazionale e fail-closed: AVAILABLE legacy diventano expired; run CLAIMED e stage pending legacy diventano IN_DOUBT; nessun record legacy riceve una session identity retroattiva.

Il consumer usa ora per default `confirm_grant_interactively()` e `render_grant_preview()` in `coordination/worker/pr_cluster_confirmation.py`: il renderer verifica il digest canonico e il prompt terminale locale mostra identità PR, base/head SHA, TTL richiesto/effettivo, policy, digest request/componenti, descrizione, classe di rischio, effetti, precondizioni e credenziali per ogni stage. Autorizza soltanto digitando esattamente `CONFERMA`; EOF e ogni altra risposta annullano. Il percorso predefinito richiede inoltre stdin e stdout TTY: input precompilato o invocazione non interattiva non possono autorizzare il grant. Il callback resta sostituibile per una futura UI, ma il prompt non è ancora un comando CLI autonomo né una UI grafica. Non sono abilitati dispatcher, polling, publisher, operazioni label, Goose o Termux.

Il ledger verifica anche l'ordine degli stage: un outcome di audit non può essere registrato prima del completamento di prepare; se prepare termina `blocked` o `failed`, lo stage successivo può essere registrato soltanto `blocked`. Gli outcome `in_doubt` restano terminali e bloccano gli stage pendenti.

**Stato merge/CI:** PR #251 squash-merged il 26 dicembre 2026; merge commit `577d1f3fd61679f8659caf302ca6f58f57d28c3c`. CI PR #51944491951 è PASSED sulla head esatta `efe6f4ad975fe69d88bdac25e0188de4edc193f3`; CI post-merge #51944654180 è PASSED sulla main esatta. Risultati: 28 test documentazione, 111 router, 818 TAB offline. Questi test non certificano il runtime Termux.

## 17. Publisher receipt-only — grant autonomo e capability separata

`tab.pr.publish_receipt.v1` è una capability mutativa locale distinta dal cluster prepare/audit. È registrata nel catalogo come `implemented_mutating_local`, `grant_eligible=True`, `dispatch_enabled=False`. Il grant contiene esclusivamente questo operation ID; non può essere combinato nella stessa sequenza con prepare/audit. La request locale derivata conserva request ID, repository, PR, base/head e sostituisce la lista operation ID con il solo publisher ID: il digest della grant identity è quindi distinto da quello del cluster audit-only.

### Policy locale e rischio credential

`ReceiptPublisherPolicy` è un oggetto trusted locale, non un campo della request GitHub. I flag sono entrambi chiusi per default:

- `allow_receipt_post=False`;
- `owner_accepted_repo_wide_issues_write=False`.

La capability procede soltanto se entrambi sono esplicitamente `True`. La policy version, digest e flag sono inclusi nel component digest della grant. L'anteprima descrive il rischio residuo: il PAT PUBLISHER ha permesso GitHub repo-wide `Issues: write`; il codice limita questa capability a un solo POST sul comment endpoint della PR selezionata, ma non può restringere lo scope del token lato GitHub. Il codice non modifica né amplia gli scope del PAT.

Il token è letto soltanto dopo conferma TTY e claim durevole, dal path fisso derivato dal HOME locale `~/.config/termoose/github-pr-publisher.token`, usando `read_dedicated_token()` e i relativi controlli di path, owner e permessi. Il path non proviene dalla request. Il client consuma il riferimento al token prima del tentativo di rete e non espone un metodo HTTP generico.

### Sequenza vincolante

1. Validare request e receipt v1, correlazione completa e limite commento 16.384 byte. La receipt deve descrivere il cluster snapshot/prepare e, facoltativamente, audit; non può includere operazioni arbitrarie.
2. Acquisire il lease HOME, inizializzare/recover il ledger e verificare con GET anonimo che il PR live corrisponda esattamente a repository ID, PR, base/head ref e SHA selezionati.
3. Eseguire read-back GET-only bounded. Se la receipt esatta esiste già, restituire `already_published` senza grant o POST. Marker conflittuali, scansioni incomplete o bloccate fermano il flusso.
4. Presentare una preview completa per il solo `tab.pr.publish_receipt.v1`, inclusi effetti, rischio repo-wide, precondizioni, policy e SHA-256 della receipt canonica esatta (`artifact_digest`). Il digest artefatto è incluso nel summary digest e nel component digest usato da issue/claim; request e receipt sono copiate localmente prima della validazione. Richiedere esattamente `CONFERMA` su stdin/stdout TTY.
5. Emettere e reclamare il grant sotto lo stesso lease HOME. Il claim è durevole e monouso.
6. Dopo il claim, ripetere il read-back receipt; poi eseguire un nuovo GET anonimo del PR come ultimo preflight, immediatamente prima della lettura del token. Receipt già presente, conflitto, incompletezza o PR cambiata bloccano senza leggere credenziali o effettuare POST.
7. Riaffermare il lease HOME attivo, leggere il PAT PUBLISHER dal path locale fisso e riaffermare il lease immediatamente prima di invocare una sola volta il client POST-only sull'endpoint issue-comments del PR locale. Se il lease è perso, non effettuare POST e scartare il riferimento al token. Nessun retry, redirect, DELETE, label, dequeue o requeue.
8. Scartare il riferimento al token e riconciliare con read-back GET-only bounded. Receipt esatta trovata → `succeeded`; rifiuto HTTP certo senza read-back esatto → `failed`; POST accettato/ambiguo senza read-back esatto → `IN_DOUBT`. Nessun esito ambiguo autorizza un secondo POST automatico.

Il consumer `publish_receipt_only()` resta un'API locale in-process e non un handler remoto. La CLI manuale `pr_cluster_audit_cli.py` può invocarlo soltanto dopo V1-A completato e con i flag locali accoppiati `--publish-receipt --accept-repo-wide-issues-write` e `--anonymous-fetch` obbligatorio per V1-A; così il PAT publisher non viene riutilizzato prima del claim. Il consumer mantiene un grant autonomo, preview TTY e un solo POST commento. Il catalogo mantiene `dispatch_enabled=False`; polling, dispatcher, webhook, Goose e label lifecycle non sono abilitati. Nessun test API live, token reale o modifica Termux è incluso in questa tranche.

### Limiti residui e compatibilità

Il read-back GitHub non è uno snapshot atomico e il lock HOME coordina soltanto processi sullo stesso HOME. Un altro dispositivo o publisher esterno può concorrere tra il controllo GET e il POST; il read-back successivo rileva marker duplicati/conflittuali ma non rende atomica l'operazione. In caso di ambiguità il run resta `IN_DOUBT` e non viene ripetuto.

Il percorso legacy `GitHubPrReportPublisher` resta combinato per la pubblicazione del commento e la DELETE di `tab:ready`; la riconciliazione dopo una DELETE ambigua è ora GET-only e non esegue un riaccodamento automatico su head race. La separazione completa di commento, dequeue e requeue resta tracciata nell'issue [#249](https://github.com/FrancescoCognome/termoose/issues/249). Le operazioni `tab.pr.dequeue_ready.v1` e `tab.pr.requeue_ready.v1` restano non registrate e non invocabili.


## 16. Login locale settimanale dell'operatore — tranche proposta 27 dicembre 2026

Il modulo `pr_cluster_operator_auth.py` aggiunge un controllo di presenza locale prima dei tre entrypoint operativi manuali del bridge: V1-A, verifier PR legacy e approved fixed-byte smoke. La password è impostata e digitata soltanto sul dispositivo tramite `getpass`; non viene salvata in chiaro né passata in argv, ambiente, request, receipt o GitHub. Il verificatore usa scrypt (`N=32768, r=8, p=1, dkLen=32`) con salt casuale da 16 byte. Il file credenziale è `0600`, le directory sono `0700`, e vengono verificati tipo, owner, hard-link, symlink e permessi.

Una sessione autenticata dura al massimo sette giorni sullo stesso boot. Scadenza e rollback sono valutati con `CLOCK_BOOTTIME` e boot ID del kernel; se il dispositivo si riavvia, la sessione è invalidata e occorre autenticarsi di nuovo. La sessione è conservata soltanto in HOME locale e non contiene la password. Il setup rifiuta di sovrascrivere una credenziale già configurata; questa tranche non aggiunge reset o cambio password.

Comandi:
- `python -m coordination.worker.pr_cluster_operator_auth_cli setup`: configura la password una sola volta;
- `python -m coordination.worker.pr_cluster_operator_auth_cli login`: verifica e rinnova la sessione;
- `python -m coordination.worker.pr_cluster_operator_auth_cli status`: mostra stato e tempo residuo senza dati del verificatore.

Il gate viene eseguito prima del client GitHub o della lettura delle credenziali nei tre entrypoint operativi manuali: CLI V1-A, verifier PR legacy e approved fixed-byte smoke. Diagnostica e intake read-only restano disponibili senza login. Il login non è un grant: il flusso conserva integralmente lease HOME, preflight pinned, preview digest, conferma esatta `CONFERMA`, grant con TTL default 1200 secondi, claim atomico monouso e recovery `IN_DOUBT`. Nessun operation ID viene reso dispatchable; publisher, polling, dispatcher e Goose restano disabilitati.

**Limite residuo:** il file sessione e il verificatore sono accessibili a processi con lo stesso UID Android/Termux. Un processo malevolo con lo stesso UID può leggere o modificare i file e aggirare il gate. Questa misura è quindi una protezione contro l'uso accidentale/presenza locale, non un confine contro compromissione same-UID, root o malware. Non equivale ad Android Keystore o autenticazione hardware.

La tranche è proposta sul branch dedicato; la validazione automatica deve includere regressioni TAB complete e test specifici del gate. I test CI non certificano il comportamento Android/Termux. Non installare né attivare il controllo sul dispositivo prima di review, CI exact-head PASSED e autorizzazione operativa separata.
