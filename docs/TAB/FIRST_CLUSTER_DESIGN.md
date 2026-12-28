# TAB — design del primo cluster operativo

**Stato:** aggiornato al 28 dicembre 2026 — il grant session-bound, la conferma TTY e la CLI manuale V1-A/V1-B sono implementati. Sono state completate due prove Termux V1-A + V1-B autorizzate separatamente: PR fixture #311 (audit `findings`, 3/9) e PR documentale #323 (audit `findings`, 5/9), entrambe non clean. In ciascuna prova prepare pinned è riuscito, è stato eseguito un solo POST receipt-only e la receipt è stata trovata tramite riconciliazione GET-only successiva al primo read-back `missing`; nessun retry. Entrambe hanno usato `--no-report-persistence`, quindi R5 non è stata esercitata. La PR #300 ha integrato preflight full R5 e persistenza privata dopo la validazione pinned; CI è PASSED, ma il profilo R5 full/private è BLOCKED sul runtime Termux corrente perché il doctor segnala `fs-dir_fd_link: unavailable`; non è ammesso un fallback rename/overwrite. Le due autorizzazioni one-shot sono consumate e non abilitano ulteriori usi del PAT. Il publisher resta separato e default-disabled. Tutti e cinque gli operation ID restano `dispatch_enabled=False`; dispatcher, polling, label lifecycle e Goose non sono abilitati.

Questo documento traduce le decisioni TAB correnti in un primo cluster concreto di operazioni dichiarative. Non è una decisione architetturale approvata, una specifica runtime definitiva o un'autorizzazione a installare, attivare o eseguire nuove capability.

## Decisione di composizione: primo cluster come base riutilizzabile del secondo

**Decisione del proprietario, 25 dicembre 2026:** il primo cluster termina dopo l'audit locale e non pubblica la receipt su GitHub. Questa separazione è accettata soltanto se il primo cluster viene implementato come fondazione direttamente riutilizzabile dal cluster successivo, non come prototipo da sostituire.

Requisiti vincolanti di progettazione:

1. Il consumer deve essere modulare e orchestrare gli stage tramite contratti tipizzati e operation ID, senza duplicarne la logica. Nel percorso integrato, `prepare_audit` esegue già il preflight snapshot pinned: non va invocato prima un secondo snapshot identico. Il risultato prepare passa attraverso l'handoff tipizzato a `audit_trusted`; la PR [#241](https://github.com/FrancescoCognome/termoose/pull/241) implementa ora questa composizione sotto un lease HOME unico.
2. Il risultato locale deve essere una receipt minimizzata conforme al contratto/schema receipt v1 esistente, correlata alla request tramite gli helper puri già presenti. Non va introdotto un secondo formato locale incompatibile. Il consumer riusa il builder receipt v1 e il serializer/parser senza trasformazioni semantiche.
3. Consumer, registry, macchina a stati, ledger/claim, correlazione request/receipt e gestione `IN_DOUBT` devono essere progettati per accettare in seguito un adapter di trasporto, senza dipendere da GitHub per completare il cluster 1. Il consumer locale produce la receipt in memoria; la PR #246 ha integrato il ledger persistente, il claim durevole e la recovery conservativa, senza rendere dispatchable il consumer.
4. Il cluster 2 deve aggiungere soltanto il confine di pubblicazione receipt-only e il relativo grant/consenso mutativo separato, riusando consumer, receipt, correlation ID, schema, serializer, parser e read-back GET-only. Non deve riscrivere il percorso snapshot→prepare→audit né introdurre un secondo consumer.
5. Il read-back GET-only già implementato resta un adapter riutilizzabile ma non viene invocato dal cluster 1; nel cluster 2 verifica la receipt pubblicata. La pubblicazione non comprende modifiche alle label.
6. Gli operation ID mutativi (`publish_receipt`, `dequeue_ready`, `requeue_ready`) restano capability distinte e non sono autorizzati dal grant del cluster 1.

**Criterio di accettazione del cluster 1:** un test end-to-end mock/offline deve dimostrare che la receipt locale prodotta dal consumer passa senza trasformazioni semantiche al serializer v1 ed è correlata alla request. La PR #241 include questo test di composizione e round-trip; non deve effettuare chiamate GitHub reali né pubblicare. Il lavoro del cluster 2 deve poter concentrarsi sull'adapter POST receipt-only, sul suo grant separato e sui test di read-back/recovery.

La decisione sul TTL è riportata nella sezione 17: default iniziale di 20 minuti e override dichiarativo per singola esecuzione, scelto localmente e limitato dalla policy fidata. Restano separate le decisioni su storage, clock, UX completa del grant, installazione/attivazione Termux e accettazione del rischio same-UID/egress.


## 1. Obiettivo

Realizzare il primo incremento utile verso un ciclo di sviluppo assistito:

1. ChatGPT prepara una PR draft e identifica esattamente repository, PR, base SHA e head SHA.
2. GitHub conserva codice, revisione, CI ed evidenze.
3. Una sessione Termux avviata manualmente verifica la richiesta e svolge soltanto operazioni locali già approvate.
4. Una receipt minimizzata, legata agli SHA effettivamente verificati, torna su GitHub.
5. ChatGPT legge il risultato e prepara la successiva iterazione.

Il valore atteso è ridurre progressivamente i passaggi manuali tra ChatGPT e Termux. Il moltiplicatore è cumulativo: ogni operazione deterministica riutilizzabile riduce il costo delle iterazioni successive. Non si assume né si promette una crescita esponenziale matematica.

## 2. Vincoli ereditati

Il design deve rispettare le decisioni D-028, D-029, D-031 e D-032 e le schede canoniche TAB.

- GitHub coordina e conserva evidenze; non concede autorizzazioni al dispositivo.
- La PR draft è l'unità di lavoro, ma commenti, label, testo e file remoti restano input non attendibili.
- Il primo contratto resta fisso e minimale: non introdurre un manifest JSON remoto o un linguaggio di workflow.
- Le operazioni sono identificate da ID locali esplicitamente allowlisted e parametri tipizzati.
- Repository, PR, base ref/SHA e head ref/SHA sono verificati prima di ogni fase e nuovamente prima della pubblicazione.
- Policy, registry ed entrypoint fidati risiedono fuori dal checkout della PR e non possono essere modificati dal task.
- Nessuna shell, argv, script inline, comando, profilo, percorso o URL arbitrario proveniente da GitHub.
- READ e PUBLISHER restano separati. Il READ può essere usato soltanto dal processo Git trusted di fetch, tramite il canale bounded già previsto; viene eliminato prima dell'audit. Il PUBLISHER resta nel processo trusted di pubblicazione. Nessun token raggiunge auditor, codice PR, test o build.
- Nessun merge, push a `main`, deployment, modifica al dispositivo o upload generico.
- Nessun polling, webhook, scheduler, dispatcher generale, Goose o esecuzione automatica di codice PR.
- Worktree, PRoot, Python isolated mode, timeout e ambiente ridotto non sono sandbox OS. Il rischio same-UID e l'egress non isolato restano limiti espliciti.

La prova B2 fixed-byte su #209 dimostra soltanto l'eccezione manuale per il blob già approvato. Non abilita questo cluster né apre i gate generali.

## 3. Primo cluster proposto: `TAB-PR-REVIEW-1`

**Scopo:** raccogliere una revisione locale ripetibile e pubblicare, solo se autorizzato, una receipt redatta per una singola PR e una singola revisione immutabile.

### Identità vincolante del cluster

Il contesto locale deve contenere:

- repository esatto: `FrancescoCognome/termoose`;
- numero PR positivo;
- base ref `main` e base SHA completa;
- head ref e head SHA completa;
- elenco esatto degli operation ID inclusi;
- versione/hash della policy locale;
- scadenza e stato del grant locale, se e quando il meccanismo sarà specificato.

Ogni SHA deve essere un identificatore Git completo e validato. Il cluster non può passare a una nuova head: qualsiasi variazione di base, head, repository, PR, stato o draft invalida il grant e richiede una nuova selezione e autorizzazione locale.

### Registro locale candidato

Gli ID seguenti definiscono il contratto. Il catalogo registra i quattro ID del cluster audit-only (`snapshot`, `prepare_audit`, `audit_trusted`, `reconcile_receipt`) e un quinto ID separato per il publisher receipt-only. Tutti restano `dispatch_enabled=False`; `snapshot` e `reconcile_receipt` sono metadata-only, `prepare_audit` e `audit_trusted` sono stage locali read-only, mentre `publish_receipt` è una capability mutativa locale grantabile separatamente ma protetta da policy locale disabilitata per default. Dequeue e requeue restano non registrati.

| Operation ID proposto | Classe | Effetto ammesso | Limiti |
|---|---|---|---|
| `tab.pr.snapshot.v1` | R — GitHub | GET della singola PR: stato, draft, base/head ref e SHA, label e nomi file modificati | Nessuna mutazione; risposta bounded; testo descrittivo non attendibile |
| `tab.pr.prepare_audit.v1` | M — locale + rete READ | Fetch del commit esatto e workspace detached privato | Budget B1; nessuna esecuzione PR; nessuna cancellazione automatica; READ confinato al fetch trusted |
| `tab.pr.audit_trusted.v1` | R — elaborazione locale | Invoca l'auditor trusted sul workspace già preparato | Non legge GitHub; nessun test/build/script PR; READ già azzerato; limiti B4; `findings` distinto da `clean` |
| `tab.pr.publish_receipt.v1` | M — GitHub | Un solo POST della receipt redatta e read-back GET | Grant autonomo; policy locale default-disabled; accettazione esplicita del rischio PAT repo-wide `Issues: write`; nessuna label; nessun retry POST |
| `tab.pr.reconcile_receipt.v1` | R — GitHub | GET-only: verifica esistenza e identità della receipt | Nessun POST/DELETE; nessun helper con effetti collaterali; nessun retry |
| `tab.pr.dequeue_ready.v1` | M — GitHub, opzionale | Rimozione esplicita della label `tab:ready` | Separata dalla receipt; grant autonomo; solo dopo receipt verificata |
| `tab.pr.requeue_ready.v1` | M — GitHub, opzionale | Riaccodamento dopo nuovo preflight e nuova identità | Mai effetto implicito di reconcile; head race = `IN_DOUBT`, decisione umana |

La separazione in sette ID evita di accorpare POST receipt, read-back, DELETE label e possibile POST di riaccodamento. La label `tab:ready` è una coda, non un'autorizzazione: per una PR puntuale l'eleggibilità deve derivare da preflight esplicito su repository, stato, base/head e SHA. Il suo mantenimento come requisito resta una scelta di workflow, non un controllo di sicurezza.

La prima prova integrata locale del cluster audit-only usa `snapshot`, `prepare_audit` e `audit_trusted`; non include pubblicazione né mutazioni label. La preparazione del workspace è una scrittura locale e deve essere autorizzata. Il publisher receipt-only è implementato come capability separata con grant monouso dedicato e policy locale disabilitata per default; non è dispatchable e non è stato provato contro l'API GitHub live. Il vecchio publisher V1 combinato non è modificato da questa tranche. La riconciliazione resta rigorosamente GET-only.

### Parametri ammessi

Per la prima versione i soli parametri variabili sono:

- `pr_number`: intero positivo entro un limite definito localmente;
- `expected_base_sha`: SHA Git completo;
- `expected_head_sha`: SHA Git completo.

Repository, base ref, branch ammessi, auditor, profilo, timeout, limiti di output, directory di lavoro, endpoint e schema della receipt sono configurazione locale. Non sono sovrascrivibili da parametri remoti. Non si accettano path, URL, comandi, argomenti o nomi di profilo remoti.

## 4. Flusso e macchina a stati

```text
DISABLED
  └─ attivazione manuale locale e grant circoscritto
       ↓
GRANTED (una PR + base SHA + head SHA + operation ID esatti)
       ↓
PREFLIGHTED
       ↓
SNAPSHOT_VERIFIED
       ↓
WORKSPACE_PREPARED
       ↓
AUDIT_COMPLETED (clean | findings | blocked | error)
       ├─ nessuna pubblicazione → COMPLETE_LOCAL
       └─ publish_receipt incluso e autorizzato
             ↓
          RECEIPT_POSTED
             ↓
          RECEIPT_READ_BACK
             ↓
          COMPLETE
```

Qualunque mismatch, scadenza, cambio di SHA, perdita del lock, stato non riconciliabile o errore di integrità conduce a `BLOCKED`. Non si riprende automaticamente da uno stato ambiguo. L'eventuale recovery è un'operazione separata di sola lettura e richiede decisione umana prima di ogni nuova mutazione.

Il completamento dell'audit non implica `clean`: `findings` è un risultato valido e deve essere riportato come tale. La pubblicazione della receipt non trasforma l'esito dell'audit.

## 5. Autorizzazione locale

La direzione discussa prevede un'attivazione manuale sul telefono, default `DISABLED`, con grant limitato a un cluster dichiarativo e a una singola identità PR/base/head. È approvato un TTL iniziale di 20 minuti, senza rinnovo automatico, con override locale per singola esecuzione entro il massimo della policy trusted; storage, modalità di conferma, nonce e consumo atomico restano da specificare.

Prima dell'implementazione occorre decidere e testare almeno:

1. come l'utente vede l'identità completa del cluster prima di autorizzarlo;
2. come il grant viene creato localmente e protetto da task e checkout;
3. come viene impedita la modifica o la sostituzione del grant da parte di input remoti;
4. come si consuma ogni operation ID e come si gestiscono crash e concorrenza;
5. come scadenza e revoca diventano effettive anche dopo riavvio;
6. se la pubblicazione richiede un consenso separato immediatamente prima del POST;
7. come si dimostra che nessun retry può duplicare effetti.

Un commento GitHub, una review APPROVED, una label o una frase in una PR non sono un grant. Nessun token o segreto è parte del grant.

## 6. Stato dei componenti esistenti

Il cluster deve riusare prima di tutto i componenti già presenti, senza duplicare il percorso:

- `pr_queue.py` / `pr_queue_cli.py`: intake PR read-only e controlli di eleggibilità;
- `pr_worktree.py`: preparazione detached sul commit esatto;
- `pr_audit.py` e auditor trusted installato separatamente: audit read-only;
- `pr_verifier_cli.py`: orchestrazione esistente del percorso B3;
- `pr_report_publisher.py`: pubblicazione esplicita di report/receipt redatti con controlli e read-back;
- `bridge_smoke_cli.py`: eccezione separata D-029, non generalizzabile.

**Fotografia storica — stato precedente alla PR #241:** il paragrafo seguente descrive il gap prima dell'introduzione del consumer locale e del lease multi-stage. Per lo stato successivo e i limiti attuali, fare riferimento alla sezione 17.

**Gap di composizione verificato (storico):** `pr_verifier_cli.py` conserva l'orchestrazione legacy end-to-end (snapshot PR, tree bounded, preflight auditor, fetch trusted, worktree e audit). I moduli `pr_cluster_snapshot.py`, `pr_cluster_prepare.py` e `pr_cluster_audit_stage.py` espongono ora stage separati; `pr_cluster_receipt_readback.py` espone il reconcile GET-only. Il catalogo `pr_cluster_operations.py` registra i relativi metadati, ma non li invoca. Manca ancora il consumer che coordini selezione, validazione, grant, consumo durevole, recovery e invocazione sequenziale degli stage. L'handoff locale è stato implementato in `pr_cluster_handoff.py`: `prepared_worktree_from_result()` è un helper puro, senza rete/filesystem, che valida il `PrepareAuditResult` completo contro schema, operation ID, stato `prepared`, repository/PR, base/head ref+SHA, nome workspace deterministico, HEAD, flag detached/private, assenza di mutazioni GitHub, credenziale `discarded-after-fetch` e metadati tree bounded. Deriva il `PreparedPrWorktree` esclusivamente da HOME locale fidato + nome workspace verificato; non accetta path dalla receipt e non crea/verifica la workspace. `audit_trusted_workspace()` ripete i controlli effettivi su path, mirror e SHA. Inoltre `prepare_audit` ripete internamente lo snapshot PR: invocare prima anche l'ID `snapshot` comporta una seconda GET e non trasferisce autorizzazione. I due stage locali acquisiscono separatamente lo stesso lock `HOME` e lo rilasciano al termine; non esiste un lock che copra l'intera sequenza prepare→audit. Il lock usa `flock` non reentrante: un consumer non deve avvolgere le funzioni pubbliche in un ulteriore `pr_cluster_lock`, altrimenti la seconda acquisizione può fallire per lock contention. L'helper handoff è puro e non acquisisce lock; non elimina la finestra tra i due stage né offre esclusione cluster-wide. Un'eventuale esclusione cluster-wide e il confine del claim durevole vanno progettati esplicitamente. La futura composizione dovrà riusare i componenti esistenti senza richiamare la CLI monolitica come scorciatoia né duplicare il flusso. Il flag `--publish-report` resta fuori dal cluster non mutativo: il publisher legacy può pubblicare un commento e modificare `tab:ready`.

**Primo seam estratto:** `pr_cluster_audit.py` contiene ora la funzione pura `validate_pinned_audit_result()`, riutilizzata dal verifier per controllare corrispondenza degli SHA e coerenza report/exit-code. La funzione rifiuta forme malformate senza eccezioni non gestite; non invoca l'auditor e non accede a rete/filesystem. Gli stage separati `snapshot`, `prepare_audit` e `audit_trusted` sono ora presenti nei rispettivi moduli, ma restano non dispatchable e non compongono un consumer.

**Stage snapshot estratto:** `pr_cluster_snapshot.py` espone `snapshot_pinned_pr()`, che delega al client esistente il GET e la validazione di una sola PR con numero, repository ID e SHA esplicitamente fissati. Non seleziona candidati, non recupera il tree, non legge token e non crea workspace. Il verifier lo riusa; `prepare_audit` e `audit_trusted` sono stati estratti in moduli separati (`pr_cluster_prepare.py` e `pr_cluster_audit_stage.py`), senza grant o consumer.

**Stage audit_trusted estratto:** `pr_cluster_audit_stage.py` espone `audit_trusted_workspace()`, che accetta soltanto un `PreparedPrWorktree` già prodotto dal percorso trusted e la selezione locale esplicita di repository, PR, base/head ref+SHA. Non richiama `prepare()`, non effettua fetch né richieste GitHub, non legge token e non crea o ripara workspace. Verifica il percorso deterministico, la catena di directory private, owner/mode, mirror bare e origin allowlisted, assenza di Git object alternates, quindi riusa il verificatore read-only della worktree per controllare Git dir nel mirror, HEAD esatto, stato detached e clean. Verifica il pin Git trusted e il preflight doctor/self-test dell’auditor (il self-test usa una fixture sintetica temporanea esterna alla workspace e la rimuove); invoca esclusivamente `run_trusted_readonly_audit(operation="audit")`, valida report/exit-code e identità con `validate_pinned_audit_result()` e restituisce conteggi e stato `passed`/`findings`/`blocked`, senza report grezzo o path locali. Il catalogo marca lo stage `implemented_readonly_local`, ma `dispatch_enabled=False`: qui read-only significa che non modifica GitHub né esegue codice PR; il preflight può scrivere una fixture sintetica temporanea esterna alla workspace e rimuoverla. Non è un dispatcher, grant o consumer e non apre alcun gate runtime. I test coprono mismatch, path/symlink/permessi, mirror/alternates, preflight, report e sanitizzazione; CI #51801014305 è PASSED sulla head esatta `2cb73775655c2c34b7360717ed597f1d71b1075e` (670 test TAB offline); compatibilità Termux e installazione restano da verificare.

**Stage prepare_audit estratto:** `pr_cluster_prepare.py` espone `prepare_audit_workspace()`, il confine locale con accesso GitHub GET-only e scrittura bounded di workspace privata per `tab.pr.prepare_audit.v1` su una sola PR esplicitamente selezionata. Riceve repository, numero PR, base/head ref+SHA come selezione esplicita; riusa la catena `snapshot_pinned_pr()` → `get_pinned_pr()` → `parse_pinned_pull_request()` come unica via d'identità e riverifica il snapshot e la workspace preparata contro la stessa selezione; acquisisce il tree ricorsivo bounded della sola head; verifica il pin Git trusted e il preflight doctor/self-test dell'auditor audit-only prima di leggere il token READ; passa il token solo al fetch trusted del `PrWorktreeManager` e lo scarta su ogni percorso; crea la worktree privata detached sul commit esatto con i budget esistenti e restituisce un risultato strutturato minimale e sanitizzato, legato agli SHA attesi, senza path assoluti né credenziali. Lo stage acquisisce il lock di invocazione HOME (`pr_cluster_lock`, estratto dalla CLI verifier senza cambiamenti di comportamento) e la verifica del riuso della worktree esige ora HEAD detached, non solo la SHA. Non è un grant, un dispatcher né un consumer. Nessuna pubblicazione o mutazione GitHub è implementata e nessun codice PR viene eseguito.

Questi componenti non equivalgono a un dispatcher per cluster. Il fatto che i file PR siano trattati come dati e non importati/eseguiti riduce il rischio, ma non crea un confine OS: Git e l'auditor trusted elaborano contenuti controllati da una fonte non attendibile sotto l'UID Termux. Il cluster conserva quindi il rischio same-UID e l'assenza di un egress firewall generale; se questo rischio non è accettato per l'audit read-only precisamente circoscritto, la fase locale deve restare disabilitata. Il vecchio publisher V1 `GitHubPrReportPublisher` non esegue soltanto un POST di receipt: dopo il read-back elimina `tab:ready` e, dopo la PR #270, la riconciliazione di una DELETE ambigua è GET-only: se rileva una head race restituisce `head_changed` e non invia una POST di riaccodamento. La DELETE della label resta comunque parte del contratto legacy. Questi effetti restano confinati al percorso legacy e non vanno descritti come receipt-only. Il nuovo publisher PR-cluster `pr_cluster_receipt_publisher.py` è invece un client POST-only per un singolo commento, con grant autonomo e read-back GET-only separato; non esegue label lifecycle. L'issue #249 resta aperta per migrare/isolare il percorso V1 e per la decisione separata sull'uso live del PAT repo-wide. Il lock corrente coordina soltanto processi sullo stesso HOME: non esiste lock distribuito né garanzia exactly-once tra dispositivi. Il primo cluster deve quindi essere limitato a una sola sessione Termux locale e non può essere avviato in parallelo da un secondo dispositivo sulla stessa PR/revisione. Durante F8 il verifier non doveva essere modificato; F8 è ora chiusa e l'hardening è autorizzato in una PR dedicata, senza aprire gate runtime.

## 7. Fuori dal primo cluster

Sono esclusi:

- esecuzione di test, build o script presenti nella PR;
- esecuzione di codice arbitrario del commit;
- installazione di dipendenze o accesso a package manager;
- shell, terminale remoto, comandi o argv liberi;
- modifiche a file del checkout principale o a dati personali;
- scrittura su `main`, merge, force-push, release o deployment;
- cancellazione di branch o file;
- upload di artefatti generici;
- polling, webhook, relay persistente, scheduler o trigger automatici;
- invocazione di Goose o di altri agenti;
- apertura dei gate generali TAB/Goose.

L'esecuzione di test/build su contenuto PR potrà essere valutata in un cluster successivo soltanto dopo una dimostrazione indipendente di isolamento OS ed egress adeguati, oppure dopo una decisione esplicita e informata su una singola operazione e sul rischio same-UID. Worktree e ambiente ridotto non soddisfano quel requisito.

## 8. Sequenza di realizzazione proposta — linee B e C in tandem

La linea B non è un prerequisito da completare interamente prima di iniziare la linea C. Le due linee avanzano per incrementi accoppiati, con una sola PR di sviluppo verso `main` alla volta. La PR #212 ha introdotto il canale documentale della linea C; il codice B procede in PR dedicata, senza sovrapporre due PR runtime.

| Incremento | Hardening (B) | Operatività (C) | Gate comune |
|---|---|---|---|
| 1 — identità e serializzazione | Selezione singola PR; `--expected-base-sha` e `--expected-head-sha`; repository ID numerico; lock locale sull'intera invocazione | Contratto snapshot e preflight PR-pinned; label non usata come autorizzazione | Test negativi repo/fork/stato/base/head e doppia invocazione |
| 2 — contenuti e risorse | Budget fetch/oggetti/pack e workspace; binario Git trusted; limiti parser/auditor | Schema chiuso per payload e receipt; limiti file/path/conteggi | Test input ostile e limiti applicati prima/durante materializzazione; fail-closed |
| 3 — lifecycle locale | Retention conservativa dei worktree e cleanup fail-closed | Grant persistente, nonce monouso, scadenza/revoca/recovery | Test crash, replay, concorrenza, riavvio e stato `IN_DOUBT` |
| 4 — audit manuale | Separazione delle fasi e regressioni; nessun codice PR eseguito | Audit locale manuale senza pubblicazione; receipt `self-reported` solo come evidenza dichiarativa | Review indipendente e CI sulla head esatta; Termux solo dopo D-1/D-5 |
| 5 — pubblicazione separata | Refactor del publisher solo dopo review puntuale del lifecycle esistente | POST receipt, reconcile GET-only, dequeue/requeue separati | D-2 e grant specifico; nessun retry cieco |

### Review preventiva del publisher (C2)

La review del codice corrente conferma che `publish()` non è receipt-only: esegue preflight PR, ricerca marker/commento, POST singolo, read-back esatto, nuovo preflight, DELETE di `tab:ready`, verifica post-DELETE e, in caso di esito ambiguo, richiama la riconciliazione GET-only; dopo una head race restituisce `head_changed` senza POST di riaccodamento automatico (PR #270). Questi effetti sono reali e non vanno nascosti sotto un unico operation ID. **Non è stato effettuato alcun refactor**: il nuovo adapter GET-only di receipt è isolato e non viene riutilizzato dal publisher legacy; la separazione runtime dei sette ID resta una fase successiva.

Restano riservate al proprietario le decisioni D-1 (rischio same-UID/egress), D-2 (PUBLISHER `Issues: write`), D-5 (installazione/attivazione/prove Termux) e D-6 (uso della label). Il default TTL di 20 minuti e l'override per-run bounded sono implementati nella PR #246. Il test preliminare Termux di SQLite WAL/FULL, permessi e flock è PASSED; crash/power-loss, suspend/resume e recovery/concorrenza end-to-end restano da verificare. Nessuna milestone rende implicitamente attiva la successiva.

## 9. Criteri di accettazione del primo cluster

Prima di definirlo implementabile, la review deve dimostrare:

- ogni operation ID ha schema chiuso, classe di rischio, precondizioni, effetti e output documentati;
- nessun input remoto può cambiare registry, policy, entrypoint, target, profilo o autorizzazione;
- la stessa PR con head o base diversi viene bloccata prima di ogni effetto;
- una PR chiusa, non draft, di altro repository o con base diversa viene bloccata;
- nessun codice, hook, build o test della PR viene eseguito;
- auditor e publisher sono sorgenti trusted separate;
- il READ è disponibile soltanto al fetch Git trusted e viene azzerato prima dell'audit; il PUBLISHER non viene passato a processi figli; nessuna credenziale raggiunge auditor, codice PR, test o build;
- output e receipt sono bounded, redatti e legati agli SHA;
- un POST ambiguo non viene ripetuto e può essere riconciliato con un'operazione GET-only;
- ogni mutazione label (DELETE e l'eventuale POST condizionato di riaccodamento) è esplicita nel registry e nel grant;
- crash, doppia invocazione, concorrenza e scadenza non producono una seconda esecuzione o pubblicazione;
- CI mock/offline passa sulla head esatta;
- una prova Termux, se autorizzata, è documentata separatamente e non viene dedotta dalla CI Linux.

## 10. Governance GitHub — prerequisito separato

La ricognizione live del 23 dicembre 2026 ha rilevato nel payload del branch `main` `protected=false`, `protection.enabled=false` e required-status-checks con enforcement `off` e lista contesti vuota; l'endpoint rulesets restituisce `[]`. La lettura diretta dell'endpoint dettagliato branch-protection restituisce 403 al connector, quindi i dettagli completi non sono verificabili con questa connessione. Sono inoltre abilitati merge commit, squash e rebase, mentre `CONTRIBUTING.md` prescrive merge commit e vieta squash/rebase. Non sono state modificate impostazioni.

Prima di ampliare privilegi o automazione, proporre una modifica di governance separata che:

- richieda PR per modificare `main`;
- richieda il controllo CI corretto e verificato sulla head della PR;
- impedisca force-push e cancellazione di `main`;
- allinei le modalità di merge abilitate alla policy documentata;
- definisca bypass amministrativi e regole per gli attori autorizzati.

La configurazione va verificata con lettura indipendente dopo l'eventuale approvazione. Non modificare branch protection, rulesets o impostazioni di merge nell'ambito di questo design.

## 11. Decisioni ancora aperte

Non risolvere per supposizione:

- se il primo cluster debba fermarsi all'audit locale o includere la pubblicazione con l'intero lifecycle della label;
- durata definitiva del grant e meccanismo di revoca/consumo atomico;
- schema preciso della receipt e limiti numerici di input/output;
- eventuale requisito di isolamento aggiuntivo per l'auditor trusted;
- permessi GitHub futuri: il PAT PUBLISHER attuale ha `Issues: write` repository-wide; l'allowlist applicativa non restringe lo scope GitHub;
- comportamento di governance e bypass amministrativi;
- condizioni per un successivo cluster di test/build.

### Avanzamento verificato dopo PR #214 — 24 dicembre 2026

La [PR #214](https://github.com/FrancescoCognome/termoose/pull/214) è stata unita in `main` con merge commit `ce66214544ee16b2fc10c84c72a2a47a2c60a0c9`, dalla head `1bdcf8f824ab6a17b69db4eba94b7c1eb0b5643b`. La CI #3022 / run `51609638015` risulta completed/success sulla head esatta. La review GLM finale ha dato **GO**, senza finding bloccanti; le osservazioni non bloccanti O1–O5 restano da gestire proporzionalmente. Il conteggio di 560 test TAB offline è riportato nella PR/review, non è una prova eseguita su Termux.

La PR ha realizzato una parte sostanziale dell'hardening B1/B2: identità tree commit→tree, limiti su fetch/oggetti/worktree, riserva disco, pin locale del solo eseguibile Git, limiti dei processi auditor e legame del report agli SHA della PR. Non ha implementato il registry dei sette operation ID, il grant monouso, il lifecycle della receipt o una capability dispatcher. Non è stata installata su Termux e non ha creato `trusted-git.json`.

Osservazioni residue da non trasformare in gate impliciti: O1 (prefissi branch `hardening/*` esclusi dal verifier), O2 (limite effettivo 1 MiB della risposta REST), O3 (UID 1000 ammesso nei parent path del Git pin), O4 (overshoot temporale del monitor fetch) e O5 (test non rieseguiti localmente dal revisore). O1 richiede una decisione del proprietario prima di ampliare i prefissi; non modificarli per comodità.

Il passo autorizzato successivo resta la specifica e la validazione mock/offline del contratto B/C. Le decisioni D-1/D-2/D-5/D-6 e l'attivazione locale restano separate. Il default TTL di 20 minuti è approvato, ma non è ancora implementato nel runtime.

## 12. Stato e autorizzazioni

Fotografia storica precedente al completamento del consumer e del grant persistente:

- **IMPLEMENTATO / CI-VERIFICATO:** PR #218 ha integrato l'helper puro `pr_cluster_protocol.py` per parsing JSON senza chiavi duplicate e correlazione request/receipt. Merge commit `165b521f6aba6c48787d3e06e3995277b892de85`; CI PR #3052 e post-merge #3053 completed/success. L'helper non valida gli schemi, non autentica il produttore della receipt e non dimostra l'esecuzione locale.

- **PROPOSTO:** design `TAB-PR-REVIEW-1`, sette operation ID separati e protocollo grant/receipt.
- **IMPLEMENTATO:** componenti TAB elencati nella documentazione canonica; PR #214 ha completato una parte sostanziale dell'hardening B1/B2, senza implementare il runtime del cluster.
- **TESTATO / VERIFICATO:** CI #3022 success sulla head esatta della PR #214; la suite TAB offline è dichiarata a 560 test nella PR/review. Nessun test Termux è stato eseguito da questo incremento.
- **IMPLEMENTATO / CI-VERIFICATO:** PR #220 ha integrato il catalogo iniziale e PR #221 la validazione pura dell'audit; PR #222 ha integrato `snapshot_pinned_pr()`, #226 `prepare_audit_workspace()`, #228 `audit_trusted_workspace()`, #230 il trasporto receipt v1 e #232 il read-back GET-only. Le rispettive CI sono PASSED sulle head esatte. Quattro ID sono registrati e tutti `dispatch_enabled=False`; i tre ID mutativi publisher/dequeue/requeue non sono registrati. A quel punto della sequenza non erano presenti grant runtime, consumer o dispatcher; la proposta consumer locale è descritta nella sezione 17.
- **IMPLEMENTATO (test mock/offline):** `coordination/worker/pr_cluster_prepare.py` implementa lo stage `tab.pr.prepare_audit.v1` con GitHub GET-only e scrittura locale bounded della workspace privata per una sola PR esplicitamente selezionata: catena di identità esistente riusata senza una seconda via, GitHub GET-only con client anonimo, tree bounded verificato prima del fetch, preflight del pin Git trusted e dell'auditor audit-only, token READ letto solo per il fetch trusted e scartato su ogni percorso, workspace privata detached sul commit esatto con verifica di HEAD detached anche sul riuso, lock di invocazione HOME e risultato sanitizzato legato agli SHA. Quella tranche non introduceva grant, dispatcher, consumer, pubblicazione, esecuzione di codice PR o prove Termux; la successiva proposta consumer locale è descritta nella sezione 17.
- **NON IMPLEMENTATO:** UI/CLI locale per la conferma del grant, registry dispatchable dei sette ID, handler dispatchable, consumer remoto o dispatchable e workflow multi-step generico. Il ledger/claim locale è integrato dalla PR #246, ma non è collegato a dispatcher né attivabile da input remoto.
- **AUTORIZZATO il 24/12:** PR dedicata per hardening mirato del verifier e avanzamento parallelo della specifica/test mock del cluster. L'autorizzazione non comprende installazione, attivazione o prove su Termux.
- **NON AUTORIZZATO:** esecuzione di codice PR, polling, dispatcher generale, Goose, pubblicazione automatica, mutazioni GitHub dal cluster e modifiche al dispositivo.

## 13. Riepilogo dello sviluppo accoppiato

La sequenza normativa e completa delle cinque milestone B/C è la tabella unica in §8. Questa sezione ne richiama il principio senza duplicarne i dettagli, così da evitare divergenze tra due piani paralleli.

Ogni incremento collega una capacità operativa C ai controlli e ai test di hardening B corrispondenti. La linea C può avanzare in specifiche e test mock/offline mentre la linea B viene implementata; resta valida la regola di una sola PR di sviluppo verso `main` alla volta. La PR #212 è documentale e non apre capacità runtime.

Nessuna milestone rende implicitamente attiva la successiva. Restano gate separati del proprietario D-1 (rischio same-UID/egress), D-2 (PUBLISHER `Issues: write`), D-5 (installazione/attivazione/prove Termux) e D-6 (uso della label). Fotografia storica precedente alla PR #246: il default TTL di 20 minuti era approvato; l'override per-run doveva ancora essere implementato. In particolare, la prima prova Termux resta subordinata a D-1 e D-5 e non include pubblicazione.

Questo design non modifica da solo policy o comportamento runtime. Ogni incremento implementativo richiede scope, review, test e CI sulla head esatta.


## 14. Contratti mock/offline — proposta iniziale

**Aggiornamento 24 dicembre 2026:** la PR #216 è stata unita in `main` con merge commit `900ad06c36af9ffa728f794a32a8cf880bae6d4a`. Gli schemi restano proposte non consumate da un runtime.

**Stato: PROPOSTO / VALIDATO STATICAMENTE IN CI; NON ADOTTATO DA UN RUNTIME.**

Sono stati aggiunti in `packages/contracts/v1/`:

- `tab-pr-cluster-request-v1.schema.json`: richiesta dichiarativa con nome e ID numerico del repository fissati, numero PR, base `main`, ref/SHA head e lista chiusa dei sette operation ID proposti.
- `tab-pr-cluster-receipt-v1.schema.json`: receipt minimale legata a request ID, repository, PR e SHA, con esiti per operation ID e provenienza `self-reported`.

I due schemi rifiutano proprietà sconosciute. La request non ammette comandi, argv, script, path, URL, token, grant o campi di autorizzazione. La receipt non ammette path locali, identificativi del dispositivo, log grezzi o segreti. L'esito di esecuzione è distinto dall'esito dell'audit: un'operazione audit può essere `succeeded` mentre `audit_status=findings`.

**Limiti deliberati:**

1. La request resta non attendibile; elencare un operation ID non lo registra nel runtime e non concede permessi, neppure per gli ID mutativi. `requested_at` e `reported_at` sono timestamp auto-dichiarati, non una fonte di tempo fidata, una scadenza del grant o una protezione anti-replay.
2. `provenance=self-reported` è un'autodichiarazione, non una firma, attestazione del dispositivo o prova dell'esecuzione.
3. Il builder receipt v1 riusato dal consumer integrato dalla PR #241 confronta request ID, nome e ID numerico del repository, numero PR, base SHA e head SHA tra request e receipt; verifica inoltre che gli outcome corrispondano agli operation ID richiesti e che gli stati siano coerenti. La validazione JSON Schema, da sola, non effettua correlazioni tra documenti.
4. Nessun token, grant, nonce, policy hash, percorso locale, contenuto del report o dettaglio device è incluso.
5. I campi, gli array e gli identificatori sono vincolati dallo schema; eventuali ulteriori budget o formati di evidenza dovranno essere approvati prima di collegare il consumer a un dispatcher o a un runtime autorizzato.

Gli esempi validi/non validi e i test `tests/coordination/test_tab_pr_cluster_contracts.py` sono sintetici e offline. Questa tranche contrattuale non modifica `pr_verifier_cli.py`, il publisher, il registry, la policy o i gate; non effettua richieste GitHub dal codice di test e non abilita audit tramite dispatch, grant, receipt publication, dequeue/requeue, polling, dispatcher, Goose o operazioni Termux.


## 15. Correlazione e grant monouso — specifica e helper puro

La specifica e la matrice di test sono in [GRANT_PROTOCOL.md](GRANT_PROTOCOL.md). La PR #217 è integrata in `main` con merge commit `2150ea11cf3e7cdb88cf5d672ed5a6fe85b5cb2a`; definisce correlazione incrociata request/receipt, coerenza degli esiti, claim monouso, revoca, scadenza, recovery e test negativi. Il modello di grant in-memory resta soltanto un riferimento storico/test-side; la PR #246 ha aggiunto il ledger persistente.

La PR #218 ha integrato `coordination/worker/pr_cluster_protocol.py`, helper puro che rifiuta chiavi JSON duplicate/non standard e verifica la correlazione request/receipt dopo la validazione separata degli schemi. Il catalogo `coordination/worker/pr_cluster_operations.py` registra oggi quattro ID non mutativi: `snapshot`, `prepare_audit`, `audit_trusted` e `reconcile_receipt`; tutti hanno `dispatch_enabled=False`. `snapshot` e `reconcile_receipt` sono metadata-only; `prepare_audit` e `audit_trusted` hanno stage locali implementati senza mutazioni GitHub. Le PR #230 e #232 aggiungono rispettivamente helper puri per receipt v1 e adapter GET-only anonimo bounded. Publisher e le due operazioni label mutative restano non registrati. Il catalogo non contiene handler invocabili o dispatcher; il grant è implementato separatamente in `pr_cluster_grant.py` e consumato dal consumer locale, senza dispatch. La PR #241 ha integrato un consumer locale audit-only in-process, ma non lo collega al catalogo, a un dispatcher o a un runtime autorizzato.

Fotografia storica precedente alla PR #246: il TTL di 20 minuti era approvato; durata per-run, storage persistente, trusted clock e recovery runtime erano tracciati in #237. Le decisioni D-1/D-2/D-5/D-6 restano separate; non si apre alcun gate operativo.


## 16. Stato corrente dopo PR #228, #230 e #232 — 25 dicembre 2026

La PR #228 è integrata in main e implementa lo stage locale read-only `tab.pr.audit_trusted.v1`; merge commit `9563532befa6c6755b257eff1768c9ed005293da`, CI #51801014305 PASSED sulla head esatta `2cb73775655c2c34b7360717ed597f1d71b1075e`.

La PR #230 è integrata in main e implementa gli helper puri per envelope canonico, marker, parsing, validazione schema e correlazione request/receipt; head `52c2a85d33a7ae7f506e133e75ca36f5070fa710`, CI #51809181388 PASSED sulla head esatta.

La PR #232 è integrata in main e implementa `pr_cluster_receipt_readback.py` per `tab.pr.reconcile_receipt.v1`: adapter GET-only anonimo, bounded, legato a una PR selezionata localmente; merge commit `d295c8bb5f5afdd58337e9e2864a93c70e7a8788`, CI #51812097197 PASSED sulla head esatta `aeb835a69902d154c32a7adf384897c0d518f14f`. Gli esiti `found`/`missing` richiedono scansione completa; il cap con pagina successiva produce `incomplete`; duplicati o envelope non correlati producono `conflict`; errori di trasporto o risposta producono `blocked`. La receipt mantiene provenienza `self-reported` e la paginazione GitHub non è uno snapshot atomico.

Il registry contiene quattro ID: `snapshot` e `reconcile_receipt` sono `metadata_only`; `prepare_audit` e `audit_trusted` sono `implemented_readonly_local`; tutti hanno `dispatch_enabled=False`. `publish_receipt`, `dequeue_ready` e `requeue_ready` non sono registrati. Il ledger e il claim atomico durevole sono implementati dalla PR #246; dispatcher e publisher receipt-only non sono implementati. Il consumer locale audit-only run_audit_only_cluster() è integrato in main dalla PR #241 (merge a2be6e9f98c9c8cc8742b40dac9ba4bfd2962707; CI post-merge #3180 PASSED sulla head main). Resta non dispatchable; la PR #246 aggiunge il grant locale senza renderlo dispatchable.

Il modello `OneUseGrantModel` resta un helper storico in-memory e test-only; non sostituisce il ledger persistente introdotto in `pr_cluster_grant.py`.

**Chiarimento sugli effetti locali:** `prepare_audit` crea una workspace privata bounded (scrittura locale); `audit_trusted` verifica la workspace e il doctor/self-test usa una fixture sintetica temporanea che viene rimossa. La composizione locale prepare→handoff→audit e receipt v1 in memoria è integrata dalla PR #241; non abilita dispatch e non è stata verificata su Termux. Questa era la fotografia prima della PR #246: storage, clock e recovery sono ora implementati nel ledger; resta assente una UI/CLI locale completa per la conferma. Dispatch, publisher e operazioni label restano esclusi.

 
## 17. Composizione locale e decisioni aggiornate — fotografia storica pre-PR #246

Le PR #239, #240 e #241 (ora integrate in main) hanno introdotto una tranche coerente sopra le basi già integrate:
- #239 aggiunge il builder puro della receipt locale v1, che valida i risultati prepare/audit e correla la receipt con la request; ID e timestamp restano forniti dal chiamante.
- #240 aggiunge un lease process/thread-bound per il lock HOME, riutilizzabile dagli stage prepare e audit senza acquisizioni flock annidate.
- #241 compone i componenti con `run_audit_only_cluster()`: request già fornita dal chiamante locale → lease HOME unico → prepare (che include già lo snapshot pinned) → handoff puro → audit trusted → receipt locale v1 in memoria.

Il consumer accetta soltanto l'operazione prepare, eventualmente seguita da audit, nell'ordine canonico e per il repository fisso allowlisted. Richiede un client GitHub anonimo e validator dei contratti forniti localmente. Non legge una coda, non recupera request da GitHub, non persiste receipt, non crea/consuma grant, non esegue polling, non pubblica, non muta GitHub e non esegue codice PR. Errori di handoff/audit diventano outcome blocked senza retry; se falliscono validazione iniziale, lock o costruzione della receipt, non viene inventata una receipt.

La composizione è integrata dalla PR #241; i test CI finali #3179 e la verifica post-merge #3180 sono PASSED. I contributi #239 e #240 sono incorporati in #241. Nessuna compatibilità Termux è implicata. Il consumer è un seam locale manualmente invocabile, non una capability remota né un dispatcher.

**Fotografia pre-PR #246 — TTL approvato:** default iniziale 1200 secondi (20 minuti); la durata richiesta per singola esecuzione doveva essere configurabile localmente, anche fino a 2 ore quando la policy trusted lo consente. La policy locale stabilisce il massimo; nessun dato remoto può impostare o aumentare la durata. In quel momento implementazione runtime e ledger erano TODO in #237; sono stati integrati successivamente dalla PR #246.

**Mitigazione rete scelta:** RethinkDNS always-on resta il riferimento. L'opzione Android «Blocca connessioni senza VPN» non viene adottata per incompatibilità con proxy/app escluse. Questa scelta non è un firewall egress e non risolve il rischio same-UID; D-1 resta aperta per accettazione esplicita e verifiche runtime.

Stato dei gate: tutti gli operation ID registrati restano `dispatch_enabled=False`. Il ledger/claim locale è implementato e integrato in main dalla PR #246, ma non abilita dispatcher, polling, publisher receipt-only, operazioni label, Goose o attivazione Termux.


## 18. Confine B: preflight prima del claim, materializzazione dopo — 25 dicembre 2026

Il proprietario ha approvato l'opzione B. Il refactor in revisione separa il percorso prepare_audit in due API tipizzate:

- preflight_pinned_request(): valida la selezione esplicita, acquisisce snapshot PR e tree bounded via GET, verifica il pin Git trusted e completa doctor/self-test audit-only. Non legge il token READ, non esegue fetch Git e non crea una workspace PR persistente. Il self-test continua a usare soltanto una fixture Git sintetica temporanea, con cleanup verificato da test.
- materialize_prepared_workspace(): accetta soltanto un risultato di preflight passato e coerente con repository/PR/base/head richiesti; ri-verifica identità, tree e pin prima di leggere il token READ, effettuare il fetch trusted e creare la workspace privata detached. Il token viene scartato su ogni percorso.
- prepare_audit_workspace() resta wrapper compatibile e compone entrambe le fasi sotto un unico lease HOME. Le funzioni possono riusare un lease attivo; la PR #246 inserisce il claim durevole tra preflight e materializzazione senza ripetere snapshot o preflight.
- Il risultato di preflight è un handoff in-process, non un grant, una receipt pubblicabile o una prova di autorizzazione.

La separazione preflight/materializzazione è integrata in main; la PR #246 ha implementato claim, SQLite, ledger, TTL, clock/boot identity e recovery. Non include ancora UI/CLI di conferma e non abilita dispatcher, polling, publisher, operazioni label, Goose o Termux. Tutti gli operation ID restano dispatch_enabled=False. La CI Linux non certificherà compatibilità o sicurezza del runtime Termux.


## Grant durevole per run — implementazione integrata

La decisione del proprietario è un claim unico per l'intero run, con operation ID completi e ordinati, e outcome separati per stage. Il claim viene commesso dopo il preflight pinned e prima del token READ, del fetch trusted e della materializzazione della workspace. Il lock HOME resta attivo per l'intera sequenza; SQLite rende atomico e durevole il consumo.

La PR #246 (branch `feat/tab-persistent-run-grant-20261225`, ora integrata in main) introduce il ledger locale SQLite WAL + `synchronous=FULL`, il TTL default di 20 minuti con override locale bounded, `CLOCK_BOOTTIME` + `boot_id`, e recovery conservativo in `IN_DOUBT` senza replay. CI #3224 ha superato la validazione del repository e 804 test TAB offline sulla head esatta. Il consumer richiede un grant locale già confermato e registra gli outcome di prepare/audit separatamente. La specifica dettagliata e i limiti sono in [GRANT_PROTOCOL.md](GRANT_PROTOCOL.md).

Questo non abilita dispatch: gli operation ID restano `dispatch_enabled=False`. Il ledger non dispone ancora di UI/CLI locale per la conferma; la chiamata di emissione grant è un'API per un chiamante trusted. La verifica Termux di WAL, BOOTTIME, boot ID e durabilità resta da eseguire; nessuna modifica al dispositivo è stata effettuata.


## 19. Stato verificato dopo PR #246 — 26 dicembre 2026

Questa sezione prevale sulle fotografie storiche precedenti quando descrivono lo stato corrente del consumer e del grant.

**IMPLEMENTATO / INTEGRATO:** PR #246 è stata squash-mergeata il 26 dicembre 2026. Merge commit: `d508396f291d4457eb61e1fdb8f04f009981f2b8`. La CI #3225 è PASSED sulla head finale `7d1fe2951a328c5bf94fa7c5861899aad717e9a0`; la CI post-merge #3226 è PASSED sul commit di merge esatto.

Il ledger locale usa SQLite WAL, `synchronous=FULL`, foreign keys e file privato. Il grant ha default TTL 1200 secondi, override bounded dalla policy locale, nessun rinnovo automatico, claim atomico monouso e recovery conservativa: run interrotti o ambigui diventano `IN_DOUBT`, senza replay. Il consumer `run_audit_only_cluster()` esegue preflight → preview → conferma locale → emissione grant → claim prima di leggere il token READ o materializzare la workspace; mantiene lo stesso lease HOME e registra separatamente gli outcome degli stage.

**VERIFICATO SU TERMUX, PARZIALE:** controlli preliminari di `CLOCK_BOOTTIME`, boot ID e SQLite; test temporaneo SQLite WAL/FULL, foreign keys, lettura dati, permessi 0700/0600 e flock superato. La CLI V1-A è stata eseguita manualmente il 27 dicembre sulla PR fixture #297: prepare `prepared`, workspace privata/detached, SHA esatto, audit trusted `findings` (3/9), receipt locale self-reported. Il report storico non è recuperabile. La PR #300 aggiunge il preflight full R5 e la persistenza privata, ma non è ancora verificata su Termux. Crash/power-loss, suspend/resume, concorrenza multiprocesso e recovery completa restano non verificati.

**IMPLEMENTATO / VERIFICATO PARZIALMENTE:** CLI manuale V1-A foreground/one-shot; prova Termux del 27 dicembre con prepare riuscito e audit `findings` (3/9), non clean. La persistenza privata e il preflight full R5 sono implementati nella PR #300, in attesa di CI e verifica dispositivo. **NON IMPLEMENTATO / NON ATTIVO:** CLI publisher V1-B, registry/handler dispatchable, dispatcher, polling, operazioni label, Goose e uso live del publisher receipt-only. Il run V1-A ha creato una workspace privata locale e consumato un grant monouso; non sono state modificate app, policy o configurazioni di Termux/Android. Il publisher receipt-only resta separato, default-disabled e non testato live; il catalogo registra cinque voci, tutte `dispatch_enabled=False`.

**Decisioni ancora separate:** D-1 rischio same-UID/egress, D-5 installazione/attivazione e verifiche runtime estese, D-6 lifecycle della label e uso live del PAT con permesso repo-wide `Issues: write`. L'implementazione del publisher receipt-only rientra nell'autorizzazione continuativa di sviluppo; il codice mantiene il gate locale disabilitato finché il proprietario non accetta esplicitamente il rischio e abilita la policy.

## Session-bound grant confirmation

The grant ledger and local consumer now share one HOME lock session from recovery through confirmation and stage outcomes. Each lease generates a fresh UUID session identity. Ledger initialization/migration and every write require that active lease; the consumer runs pinned preflight, creates the complete operation preview, invokes a trusted local confirmation callback, then issues and claims the grant before token access or workspace materialization.

The preview digest covers operation descriptions, risk/effect classes, concrete effects, preconditions, credentials involved, grant eligibility, dispatch state, pinned PR identity, policy and effective TTL. Only the implemented local prepare stage, optionally followed by trusted audit, is grantable. Metadata-only snapshot/reconcile operations remain ineligible. All catalog entries remain non-dispatchable.

Ledger schema v1→v2 migration is transactional and fail-closed: legacy AVAILABLE grants expire; legacy CLAIMED runs and pending stages become IN_DOUBT. A new same-boot session invalidates prior AVAILABLE grants and recovers prior unfinished claims without replay.

The default callback is a local terminal prompt that renders the full preview and requires the exact response `CONFERMA`. It is not yet a standalone CLI command or graphical UI. No dispatcher, polling, publisher, label operation, Goose or Termux activation is introduced.

The default terminal confirmation also requires both stdin and stdout to be TTYs; piped/pre-seeded input and non-interactive invocations fail closed. The ledger rejects out-of-order stage outcomes: audit cannot succeed before prepare succeeds, and a blocked/failed prepare permits only a blocked downstream outcome.

## 20. Publisher receipt-only — capability separata

Il publisher PR-cluster è una capability distinta dal grant audit-only:

- Operation ID `tab.pr.publish_receipt.v1`, registrato come `implemented_mutating_local`, grantabile soltanto da solo e sempre `dispatch_enabled=False`.
- Client `GitHubReceiptCommentPublisher` con un solo endpoint POST fisso per il commento receipt v1; nessun metodo HTTP generico, GET, DELETE, label endpoint, redirect o retry. Il riferimento al token è one-shot.
- Consumer `publish_receipt_only()` con grant autonomo: initial PR snapshot e read-back GET-only, preview completa con SHA-256 della receipt canonica esatta, conferma TTY, claim durevole vincolato al digest, recheck receipt e PR dopo il claim, verifica ripetuta del lease HOME prima di credenziali e POST, lettura token solo dopo i recheck, un POST e read-back GET-only finale.
- `ReceiptPublisherPolicy` è trusted e locale; `allow_receipt_post` e `owner_accepted_repo_wide_issues_write` sono false per default. Il PAT ha scope repo-wide `Issues: write`; il codice restringe il singolo percorso al comment POST ma non riduce il permesso GitHub.
- Esiti ambigui non sono ritentati; il run diventa `IN_DOUBT`. Il read-back non è snapshot atomico e il lock HOME non coordina dispositivi diversi.
- Nessun token publisher è stato letto e nessun POST live è stato effettuato. La prova Termux V1-A è separata e non verifica il publisher: ha eseguito prepare/audit sulla PR fixture #297 e restituito `findings`. Non sono state modificate app, policy o configurazioni Termux/Android; il run ha creato la workspace privata e consumato il grant locale. Il publisher resta testato soltanto con mock/offline CI.
- Il vecchio publisher V1 combinato resta separato e non è refactorizzato da questa capability; dequeue/requeue e label lifecycle restano non registrati.

## 21. Riconciliazione dello stato operativo — 28 dicembre 2026

Questa sezione prevale sugli snapshot precedenti quando descrivono lo stato operativo corrente. Le sezioni datate restano conservate come evidenza storica.

- **PR #253 — publisher receipt-only:** MERGED (merge commit `a946a1ca30e1f338ee7d3de5d3564bd247277f0d`). Il client dedicato è POST-only, fixed-endpoint, one-shot, senza redirect o retry; il read-back resta nell'adapter anonimo GET-only separato. La policy locale resta default-closed e l'operation ID `tab.pr.publish_receipt.v1` resta `dispatch_enabled=False`.
- **PR #306 — integrazione CLI V1-A/V1-B:** MERGED (merge commit `5da46ec34e9036305d4299374dae5c8ca8d1cec9`). La CLI V1-A resta audit-only per default; V1-B richiede gli opt-in accoppiati, fetch anonimo, receipt V1-A completata e grant/preview/conferma TTY autonomi. Il percorso non invoca il publisher legacy e rifiuta risultati che dichiarino label mutation.
- **Prove Termux V1-A + V1-B su PR #311 e #323:** completate il 28 dicembre con autorizzazioni one-shot separate. Su #311 l'audit trusted ha restituito `findings` (3/9); su #323 `findings` (5/9); nessuna delle due è clean. In entrambe prepare pinned è riuscito, la persistenza report è stata disabilitata esplicitamente (`--no-report-persistence`), un solo POST receipt-only è stato eseguito e la receipt è stata poi riconciliata con GET-only dopo un primo read-back `missing`/`IN_DOUBT`, senza retry. La receipt #323 è self-reported, non attestazione crittografica del dispositivo. Entrambe le autorizzazioni sono consumate: nessun altro uso del PAT publisher è autorizzato.
- **R5 report-store:** la verifica full/private su Termux resta BLOCKED perché il doctor segnala `fs-dir_fd_link: unavailable`; non è ammesso un fallback meno sicuro. Crash/power-loss, suspend/resume, concorrenza multiprocesso e recovery end-to-end restano da verificare.
- **Publisher legacy:** `pr_verifier_cli --publish-report` e `bridge_smoke_cli` continuano a usare `GitHubPrReportPublisher`, che mantiene il contratto storico combinato commento + DELETE della sola label `tab:ready`. La PR #270 ha rimosso il riaccodamento automatico: la riconciliazione di DELETE ambigua è GET-only e una head race produce `head_changed`, senza POST di requeue. Nessuna migrazione del publisher legacy è stata effettuata; i due percorsi receipt-only e legacy restano separati.
- **PR #320 — fetch anonimo one-shot:** MERGED (merge commit `b6da93ac08836a2c3c2759850efb538df167c5b9`); exact-head CI #3597 e post-merge CI #3598 sono PASSED. Il test Termux ha restituito `no-pending-tasks` con zero task; nessun claim, prepare, task execution o publication.
- **Capability e attivazione:** tutti gli operation ID registrati restano `dispatch_enabled=False`; polling continuo, dispatch automatico, webhook, remote execution, label dequeue/requeue e Goose restano disabilitati/non invocabili. Nessuna modifica runtime o app Termux/Android è stata effettuata in questa tranche.

