# TAB local dispatcher — contratto e fasi

**Stato:** dispatcher locale PR-cluster V1-A/V1-B IMPLEMENTATO nel codice; dispatcher generale della PR queue NON IMPLEMENTATO. Il dispatcher locale è foreground, usa handler statici e delega policy/grant ai consumer esistenti. Non abilita polling automatico, dispatch remoto, webhook, Goose o nuove operazioni di pubblicazione.

## Obiettivo

Separare quattro responsabilità:

1. **Poller:** legge principalmente la PR queue (PR draft e pin); la vecchia task inbox è un percorso compatibile separato. Entrambi producono candidati non fidati con GET bounded.
2. **Dispatcher locale fidato:** valida un candidato, seleziona un operation ID registrato e prepara un piano locale.
3. **Consumer TAB:** esegue soltanto l'operazione locale già implementata, riusando policy, lease, grant e recovery esistenti.
4. **Readback:** riconcilia gli esiti GitHub con richieste GET-only; una receipt resta una dichiarazione self-reported, non prova autonoma di esecuzione.

Il dispatcher non è una shell remota e non interpreta istruzioni testuali come comandi.

Nel catalogo, `dispatch_enabled=False` continua a significare che il dispatch remoto/background è disabilitato. Non impedisce il routing locale foreground: questo è consentito soltanto attraverso i consumer statici e i rispettivi grant locali. Analogamente, l'output CLI `dispatch=none` continua a indicare assenza di dispatch remoto, non assenza del routing locale.

## Baseline già disponibile

- `GitHubPrQueueClient` e `pr_cluster_audit_cli --discover-ready`: discovery one-shot, foreground e read-only della PR queue; validano PR draft/label/pin e non creano grant. Il CLI supporta anche una PR selezionata esplicitamente con pin esatti.
- `run_audit_only_cluster()`: consumer locale specifico per prepare + audit PR-pinned; gestisce preview, grant, claim, lease e recovery.
- `publish_receipt_only()`: consumer V1-B separato, con policy e grant distinti, un solo POST e readback GET-only.
- `pr_cluster_dispatcher.py`: router locale foreground con due handler statici; la CLI V1-A e l'adapter task→PR-cluster usano il routing V1-A, mentre la CLI V1-B usa il routing receipt separato. Per V1-A valida la sequenza operation ID della request; per V1-B risolve l'operation ID locale di pubblicazione, mentre il consumer valida la request ricevuta, schema, pin, parametri e grant. Non effettua discovery/polling e non crea grant.
- `preview_grant()`: preview deterministica già esistente per il grant PR-cluster V1-A; non è un dispatcher generale e va riutilizzata, non duplicata.
- `poll_tasks_once()` e `poll_tasks_bounded()`: polling della vecchia task inbox, non della PR queue. La modalità semplice è read-only; `prepare_task_id` opt-in avvia invece il percorso locale di preparazione.
- `run_task_once()` e `task_pr_audit_cli`: pipeline task inbox e handoff compatibile verso PR/V1-A; non sono il work envelope primario dell'alpha PR-first e non eseguono task code.
- Il catalogo operation ID esiste; le operazioni V1-A e V1-B restano non-dispatchable. Nessun handler deve essere scelto tramite dati remoti.

## Contratto del dispatcher

### Input non fidato

L'input primario è una PR draft GitHub e può contenere soltanto dati dichiarativi:

- versione dello schema;
- repository canonico e repository ID;
- numero PR, base/head ref e SHA completi;
- operation ID registrati;
- parametri tipizzati e limitati per quella specifica operazione.

Il task ID è ammesso soltanto nel percorso di compatibilità con la task inbox. `tab:ready` è un segnale di discovery, non un'autorizzazione; il dispatcher non aggiunge né rimuove label.

Il dispatcher deve rifiutare campi aggiuntivi, inclusi `command`, `argv`, `script`, `shell`, `executable`, `env`, URL arbitrarie e percorsi assoluti. I percorsi, quando necessari a un handler, derivano dal contesto locale fidato e non dalla richiesta remota.

### Selezione operazioni

- L'operation ID deve esistere nel catalogo locale immutabile.
- Il dispatcher usa una mappa statica operation ID → handler fidato; niente import dinamici, nomi di funzioni o moduli forniti dal task.
- Parametri e precondizioni sono validati da uno schema specifico dell'operazione.
- Le operazioni V1-A sono invocate come sequenza atomica dal consumer esistente; non si duplicano grant, ledger, lock o recovery.
- V1-B receipt publication è un'operazione distinta: il CLI la seleziona soltanto con i flag locali espliciti; il consumer costruisce il proprio operation ID/grant preview. Grant, preview, digest, PAT e POST non possono essere ereditati dal grant V1-A né selezionati dal payload remoto.
- Reconcile resta GET-only e non può modificare label o ripetere una POST incerta.

### Autorizzazione e ciclo di vita

1. Il poller PR queue produce il candidato senza claim; la task inbox legacy resta separata.
2. Il dispatcher verifica repository ID, PR identity, base/head SHA, stato corrente e policy locale; se usa il percorso task legacy verifica anche task digest e inbox commit.
3. Mostra una preview locale con operazioni, effetti, rischi, precondizioni, credenziali e TTL.
4. Il grant è creato esclusivamente dal chiamante locale fidato dopo conferma interattiva esatta. Un task, commento, label o metadata GitHub non crea né estende grant.
5. Il claim usa il ledger esistente e la stessa HOME lease per preview, conferma e operazioni.
6. Claim duplicati sono rifiutati atomicamente; interruzioni incerte diventano `IN_DOUBT`; nessun retry o resume automatico.
7. Il risultato è sanitizzato e correlato ai pin originali. Dati personali, mapping, token, path privati e output non redatti non sono pubblicati.
8. Le mutazioni GitHub restano separate: receipt POST una sola volta, readback GET-only; queue DELETE/POST non fanno parte del dispatcher.

## Modalità consentite e non consentite

| Modalità | Stato / confine |
|---|---|
| Discovery PR `--discover-ready` manuale, one-shot e read-only | IMPLEMENTATO |
| `poll-once` task inbox manuale, read-only | IMPLEMENTATO; percorso legacy |
| `poll-bounded` task inbox foreground, read-only e limitato | IMPLEMENTATO; runtime Termux non verificato |
| Resolver locale per le due sequenze PR-cluster | IMPLEMENTATO; usa il catalogo operation ID |
| Dispatcher locale foreground V1-A/V1-B | IMPLEMENTATO; handler statici e grant distinti |
| Dispatcher generale che coordina PR discovery e più famiglie di workflow | DA IMPLEMENTARE; nessun gate remoto |
| Polling persistente/background | NON ATTIVO; richiede autorizzazione e gate separati |
| Dispatch remoto o webhook-triggered | NON ATTIVO |
| Shell, argv o codice arbitrario proveniente da GitHub | VIETATO |
| Goose / esecuzione task code | HARD-DISABLED |

## Fasi di implementazione

### Fase A — resolver puro

**IMPLEMENTATO:** `pr_cluster_dispatcher.py` valida la forma minima dell'oggetto e la sequenza operation ID V1-A attraverso `validate_grantable_operations()`; accetta soltanto il workflow locale V1-A prepare→audit e il route V1-B receipt-publish selezionato dal CLI. Per V1-B il dispatcher verifica la capability locale di pubblicazione, mentre la request audit e il relativo schema completo, i pin e i parametri restano validati dal consumer receipt esistente. Handler statici; nessun nome funzione/modulo fornito da GitHub. `preview_grant()` resta il builder della preview V1-A e non viene duplicato.

### Fase B — dispatcher locale foreground

**IMPLEMENTATO:** la CLI PR-cluster e l'adapter task→PR-cluster instradano V1-A attraverso `dispatch_local_pr_cluster_audit()`; la CLI instrada V1-B separatamente attraverso `dispatch_local_receipt_publish()`. I consumer esistenti mantengono `RunGrantLedger`, `GrantPolicy`, HOME lease, TTY confirmation e recovery. Nessuna nuova fonte di autorizzazione e nessuna modifica a `dispatch_enabled`.

### Fase C — PR discovery → preview locale

**PARZIALMENTE IMPLEMENTATO:** `pr_cluster_audit_cli --discover-ready` esegue discovery PR one-shot, foreground e read-only, poi invoca il consumer V1-A che costruisce la preview e richiede conferma locale. La discovery e il dispatcher restano coordinati dal CLI, non da un servizio persistente. Il dispatcher generale che unifica più queue e workflow non è implementato. Nessun ciclo continuo o dispatch in background.

### Fase D — receipt

**IMPLEMENTATO:** V1-B è instradata come chiamata separata con policy locale publisher esplicita, grant distinto, un solo POST e readback GET-only. Nessun fallback o retry su esito incerto.

Ogni fase richiede test exact-head e regressione di polling, task pipeline, publisher Draft PR, consumer V1-A, receipt V1-B e readback. Le fasi non autorizzano installazione o attivazione su Termux.

## Criteri di accettazione

- Nessuna richiesta remota può selezionare un handler non registrato o passare comandi/script/argv.
- Nessun claim, workspace write o handler mutante viene invocato prima della conferma locale richiesta; preflight GET-only e controlli trusted read-only possono precederla, come nel consumer V1-A esistente.
- Repository, task/PR, base/head, commit e digest sono verificati e rimangono pin-nati.
- Policy locale e grant sono indipendenti dai dati GitHub.
- Preview e operazioni condividono la stessa lease/sessione; grant duplicati o scaduti sono rifiutati.
- Crash/interruzioni non causano retry automatici; gli esiti incerti restano `IN_DOUBT`.
- Nessun codice della PR viene eseguito.
- V1-B non viene invocata dal percorso V1-A e non può ereditare il relativo grant.
- Tutte le capability TAB già verificate restano funzionanti; i test di regressione esistenti devono rimanere verdi.

## Confine mancante: modifica del workspace

Nel percorso alpha PR-first, ChatGPT prepara il codice direttamente su un branch GitHub e la PR draft è il work envelope; TAB recupera il commit esatto ed esegue soltanto operation ID locali approvati, senza eseguire codice della PR salvo una futura capability specifica. La task inbox legacy è distinta: `run_task_once()` prepara una workspace e lancia soltanto controlli trusted; non applica modifiche e non esegue le istruzioni del task. Il contratto task assegna i task a Goose, ma Goose resta hard-disabled. `publish_prepared_task()` pubblica soltanto una workspace già modificata e verificata.

Se in futuro si vuole permettere a TAB di applicare modifiche provenienti da un task, esiste una possibile alternativa, NON IMPLEMENTATA: un operation ID locale dedicato che applichi un patch artifact pin-nato, dopo verifica di digest, base SHA, schema, path scope, dimensioni e assenza di symlink/submodule/binary o cambi di mode. L'operazione non eseguirebbe codice e userebbe soltanto una workspace privata. Questa capability modifica file locali a partire da input remoto e richiede una decisione/approvazione esplicita, design di sicurezza e regressioni dedicate; questo documento non la autorizza. L'alternativa resta l'eventuale attivazione di Goose dopo il superamento dei gate esistenti e approvazione separata.

## Condizioni per il primo ciclo end-to-end

Il primo ciclo PR-first richiede una modifica utile preparata da ChatGPT su branch dedicato, Draft PR con pin esatti e CI sulla head, audit V1-A su Termux, receipt V1-B pubblicata una sola volta con autorizzazione/grant separati e readback GET-only. Non è necessario creare un task JSON inbox per questo percorso. La pipeline task inbox resta un percorso compatibile separato e non deve essere popolata con task inventati. Il dispatcher e questo documento non rendono il ciclo operativo finché le fasi necessarie non sono implementate e verificate.
