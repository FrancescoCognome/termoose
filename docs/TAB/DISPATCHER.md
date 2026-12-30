# TAB local dispatcher — contratto e fasi

**Stato:** PROPOSTO; dispatcher generale NON IMPLEMENTATO. Questo documento specifica un confine locale foreground per integrare le capability esistenti. Non abilita polling automatico, dispatch remoto, webhook, Goose o operazioni di pubblicazione.

## Obiettivo

Separare quattro responsabilità:

1. **Poller:** legge task/PR da GitHub con richieste GET bounded e produce candidati non fidati.
2. **Dispatcher locale fidato:** valida un candidato, seleziona un operation ID registrato e prepara un piano locale.
3. **Consumer TAB:** esegue soltanto l'operazione locale già implementata, riusando policy, lease, grant e recovery esistenti.
4. **Readback:** riconcilia gli esiti GitHub con richieste GET-only; una receipt resta una dichiarazione self-reported, non prova autonoma di esecuzione.

Il dispatcher non è una shell remota e non interpreta istruzioni testuali come comandi.

## Baseline già disponibile

- `poll_tasks_once()`: scansione singola, ordinata e read-only; può preparare un task soltanto quando il chiamante passa esplicitamente `prepare_task_id`.
- `poll_tasks_bounded()`: loop foreground esplicito, con massimo 10 cicli, intervallo e budget limitati, stop file; non reclama, prepara o pubblica.
- `run_task_once()`: intake, policy, claim, workspace, controlli trusted e publication preflight; non esegue task code.
- `task_pr_audit_cli`: coordinatore locale one-shot per una workspace già preparata, Draft PR e handoff V1-A; richiede policy locale e TTY.
- `run_audit_only_cluster()`: consumer locale specifico per prepare + audit PR-pinned; gestisce preview, grant, claim, lease e recovery.
- `preview_grant()`: preview deterministica già esistente per il grant PR-cluster V1-A; non è un dispatcher generale e va riutilizzata, non duplicata.
- Il catalogo operation ID esiste; le operazioni V1-A e V1-B restano non-dispatchable. Nessun handler deve essere scelto tramite dati remoti.

## Contratto del dispatcher

### Input non fidato

L'input proveniente da GitHub può contenere soltanto dati dichiarativi:

- versione dello schema;
- repository canonico e repository ID;
- task ID oppure numero PR;
- commit/base/head SHA completi;
- operation ID registrati;
- parametri tipizzati e limitati per quella specifica operazione.

Il dispatcher deve rifiutare campi aggiuntivi, inclusi `command`, `argv`, `script`, `shell`, `executable`, `env`, URL arbitrarie e percorsi assoluti. I percorsi, quando necessari a un handler, derivano dal contesto locale fidato e non dalla richiesta remota.

### Selezione operazioni

- L'operation ID deve esistere nel catalogo locale immutabile.
- Il dispatcher usa una mappa statica operation ID → handler fidato; niente import dinamici, nomi di funzioni o moduli forniti dal task.
- Parametri e precondizioni sono validati da uno schema specifico dell'operazione.
- Le operazioni V1-A sono invocate come sequenza atomica dal consumer esistente; non si duplicano grant, ledger, lock o recovery.
- V1-B receipt publication è un'operazione distinta: grant, preview, digest, PAT e POST non possono essere ereditati dal grant V1-A.
- Reconcile resta GET-only e non può modificare label o ripetere una POST incerta.

### Autorizzazione e ciclo di vita

1. Il poller produce il candidato senza claim.
2. Il dispatcher verifica repository ID, task/PR identity, base/head SHA, digest, stato corrente e policy locale.
3. Mostra una preview locale con operazioni, effetti, rischi, precondizioni, credenziali e TTL.
4. Il grant è creato esclusivamente dal chiamante locale fidato dopo conferma interattiva esatta. Un task, commento, label o metadata GitHub non crea né estende grant.
5. Il claim usa il ledger esistente e la stessa HOME lease per preview, conferma e operazioni.
6. Claim duplicati sono rifiutati atomicamente; interruzioni incerte diventano `IN_DOUBT`; nessun retry o resume automatico.
7. Il risultato è sanitizzato e correlato ai pin originali. Dati personali, mapping, token, path privati e output non redatti non sono pubblicati.
8. Le mutazioni GitHub restano separate: receipt POST una sola volta, readback GET-only; queue DELETE/POST non fanno parte del dispatcher.

## Modalità consentite e non consentite

| Modalità | Stato / confine |
|---|---|
| `poll-once` manuale, read-only | IMPLEMENTATO |
| `poll-bounded` foreground, read-only e limitato | IMPLEMENTATO; runtime Termux non verificato |
| Dispatcher locale in preview/dry-run | DA IMPLEMENTARE |
| Dispatcher locale foreground con grant e handler statici | DA IMPLEMENTARE; nessun gate remoto |
| Polling persistente/background | NON ATTIVO; richiede autorizzazione e gate separati |
| Dispatch remoto o webhook-triggered | NON ATTIVO |
| Shell, argv o codice arbitrario proveniente da GitHub | VIETATO |
| Goose / esecuzione task code | HARD-DISABLED |

## Fasi di implementazione

### Fase A — resolver puro

Implementare validazione dell'envelope e dei parametri, lookup operation ID e risoluzione verso una workflow spec statica. Nessun handler invocabile. Riutilizzare `preview_grant()` per la preview V1-A esistente, senza duplicare il grant preview. Testare repository errato, SHA stale, campi extra, operation ID sconosciuto, parametri malformati e task duplicato.

### Fase B — dispatcher locale foreground

Collegare soltanto gli handler già implementati, iniziando dal consumer V1-A. Riutilizzare `RunGrantLedger`, `GrantPolicy`, HOME lease, TTY confirmation e recovery esistenti. Nessuna nuova fonte di autorizzazione e nessuna modifica a `dispatch_enabled`.

### Fase C — polling → preview locale

Consentire al dispatcher di ricevere un singolo candidato da `poll_tasks_once()`, ma fermarsi alla preview. La conferma locale è obbligatoria prima di claim/preparation. Nessun ciclo continuo o dispatch in background.

### Fase D — receipt

Collegare V1-B soltanto come chiamata separata, con policy locale publisher esplicita, grant distinto, un solo POST e readback GET-only. Nessun fallback o retry su esito incerto.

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

Il dispatcher non deve essere confuso con un esecutore di task. Oggi `run_task_once()` prepara una workspace e lancia soltanto controlli trusted; non applica modifiche e non esegue le istruzioni del task. Il contratto task assegna i task a Goose, ma Goose resta hard-disabled. `publish_prepared_task()` pubblica soltanto una workspace già modificata e verificata.

Per produrre una modifica utile senza attivare Goose esiste una possibile alternativa, NON IMPLEMENTATA: un operation ID locale dedicato che applichi un patch artifact pin-nato, dopo verifica di digest, base SHA, schema, path scope, dimensioni e assenza di symlink/submodule/binary o cambi di mode. L'operazione non eseguirebbe codice e userebbe soltanto una workspace privata. Questa capability modifica file locali a partire da input remoto e richiede una decisione/approvazione esplicita, design di sicurezza e regressioni dedicate; questo documento non la autorizza. L'alternativa resta l'eventuale attivazione di Goose dopo il superamento dei gate esistenti e approvazione separata.

## Condizioni per il primo ciclo end-to-end

Il primo ciclo richiede un task reale con criteri approvati, una modifica utile già preparata in modo fidato, Draft PR e CI sulla head esatta, audit V1-A su Termux, receipt V1-B pubblicata una sola volta con autorizzazione/grant separati e readback GET-only. L'inbox non deve essere popolata con task inventati. Il dispatcher e questo documento non rendono il ciclo operativo finché le fasi necessarie non sono implementate e verificate.
