# TAB — diagnosi configurazione custom provider Goose

**Data:** 8 dicembre 2026  
**Ambito:** analisi statica del codice Termoose e del formato custom-provider Goose v1.60.2. Nessuna invocazione Goose o modifica runtime.

## Finding

Il broker costruiva un file custom-provider JSON senza il campo `display_name`:

- `coordination/worker/provider_broker.py` — `ProviderSessionBroker.provider_config()`
- `coordination/worker/goose_executor.py` — scrittura del file in `config/custom_providers/tab_session_broker.json`

La documentazione upstream Goose v1.60.2 mostra `display_name` come campo del formato declarative custom provider (`CUSTOM_DISTROS.md`, sezione “Declarative Provider”). La configurazione incompleta poteva quindi impedire il caricamento/registrazione del provider. In quel caso Goose avrebbe potuto terminare prima di inviare qualsiasi richiesta al broker, coerentemente con i contatori tutti a zero osservati nel secondo smoke.

**Confidenza:** ipotesi causale forte, non diagnosi runtime confermata. Non è stato raccolto né mostrato lo stderr di Goose; i dati osservati non provano che questo fosse l'unico errore.

## Correzione repository

- Aggiunto `display_name: "TAB session broker"` al JSON generato.
- Reso obbligatorio e validato lo stesso valore nel controllo allowlist della configurazione temporanea.
- Aggiornati i test del broker e i fixture del profilo isolato per usare il formato completo.

## Sicurezza e limiti

- Nessuna modifica al gate `GOOSE_EXECUTION_GATE_PASSED`, che resta `False`.
- Nessun task TAB, claim, publish o task remoto è stato eseguito.
- Nessun segreto, token, prompt o output è stato aggiunto a log o documentazione.
- Nessuno smoke è stato ripetuto. L'autorizzazione one-shot precedente resta consumata.
- La correzione è repository-only; richiede CI e review. Non autorizza deployment o invocazione sul dispositivo.

## Verifica successiva

Dopo review e CI, una nuova prova provider-backed richiederà una nuova autorizzazione esplicita one-shot. Se autorizzata, dovrà essere eseguita una sola volta e senza task reali. In caso di ulteriore errore, la prossima iterazione dovrà raccogliere una classificazione diagnostica locale e redatta dello stderr, non il testo grezzo, prima di qualsiasi nuovo tentativo.

## Controllo read-only successivo del backend chat — 8 dicembre 2026

Dopo il precedente arresto pre-invocazione (local chat backend is not ready; Goose was not invoked), l'utente ha eseguito un controllo HTTP read-only sull'endpoint locale `http://127.0.0.1:8087/health`. Esito riportato: **HTTP 200**, tempo **57,116 ms**.

Nel codice della PR, `run_smoke_on_application()` chiama `app.backends.ensure("chat")`; `LocalBackendManager.ensure()`, in assenza di un callback di lifecycle, verifica la health del client chat, che interroga lo stesso endpoint `/health`. Il risultato positivo è quindi coerente con il controllo di readiness usato dallo smoke.

Questo dato conferma la risposta positiva dell'endpoint nel momento del controllo, ma non prova che il precedente errore fosse transitorio né che un nuovo preflight o una completion provider-backed avrebbero successo. Non è stato ripetuto lo smoke, Goose non è stato invocato e non sono state inviate richieste di completamento. Una nuova invocazione dello smoke wrapper richiede nuova autorizzazione esplicita; il gate task resta chiuso.

## Esito smoke provider-backed one-shot — 8 dicembre 2026

Dopo il checkout della head aggiornata della PR #134 e il caricamento in-process della sorgente credenziale trusted `~/.config/kai-router/auth.env`, è stato eseguito uno smoke sintetico autorizzato. Goose è stato effettivamente invocato, ma il test è fallito perché il broker ha osservato **4 richieste di completion**, mentre il contratto dello smoke richiede esattamente una completion. Sono state inoltre osservate **1 richiesta di model discovery**.

Contatori riportati dal primo tentativo con la diagnostica estesa:

- `completion_attempts: 4`
- `completion_requests: 4`
- `completion_rejections: {}`
- `model_list_attempts: 1`
- `model_list_requests: 1`
- `model_list_rejections: {}`
- `other_get_routes: 0`
- `other_post_routes: 0`
- `goose_exit_code: 1`
- `goose_elapsed_ms: 6733`

Non sono state osservate richieste rifiutate dal broker né richieste verso altri route GET/POST. I contatori non spiegavano da soli perché Goose avesse effettuato quattro completion; non è stata attribuita una causa senza ulteriore evidenza. L'esito non soddisfaceva il criterio di successo «esattamente una completion» e non era uno smoke riuscito.

## Diagnostica privacy-safe — 8 dicembre 2026

L'esito con quattro completion ha lasciato aperte due famiglie di spiegazioni: richieste ripetute da Goose dopo risposte upstream non riuscite, oppure più chiamate generate dal normale ciclo dell'agente. I contatori precedenti misuravano le richieste accettate dal broker, ma non l'esito della risposta del router né la forma della richiesta; quindi non permettevano di distinguerle.

La PR aggiunge diagnostica aggregata senza conservare contenuti:
- classi finite dell'esito upstream: `success`, `http_4xx`, `http_5xx`, `http_other`, `redirect_blocked`, `unsupported_response`, `response_too_large`, `transport_error`;
- forma della richiesta in contatori raggruppati: numero messaggi, conteggio per ruolo in un insieme chiuso, presenza/conteggio dei tool, tipo di `tool_choice` e stato streaming;
- fingerprint SHA-256 e dimensione dell'output complessivo Goose nel messaggio d'errore, senza esporre stdout/stderr.

Non vengono memorizzati o restituiti prompt, contenuti dei messaggi, definizioni dei tool, token, header, URL arbitrari, corpo della risposta upstream o output grezzo. Le metriche servono a capire se le richieste hanno forme uguali o diverse e se il router ha risposto con successo o errore; da sole non provano la causa interna di Goose.

Il criterio di accettazione resta invariato: esattamente una completion, exit code zero e marker atteso. Le nuove metriche non allentano il contratto né aprono il gate task.

## Esito smoke one-shot con diagnostica upstream — 8 dicembre 2026

Dopo il checkout della revisione `defcf0eb88d2541c510b08c51a5e1b3b56d72c5a`, è stato eseguito **l'unico smoke sintetico coperto dall'autorizzazione esplicita**. Goose è stato invocato e ha effettuato model discovery, ma lo smoke è fallito:

- `goose_exit_code: 1`
- `goose_elapsed_ms: 7316`
- `goose_output_bytes: 634`
- `goose_output_sha256: ecfbe8b5fb7475183bd80223358934de07b6969b191187a7e5ae182d796434dc`
- `model_list_attempts/requests: 1/1`
- `completion_attempts/requests: 4/4`
- `completion_rejections: {}`
- `model_list_rejections: {}`
- `other_get_routes/other_post_routes: 0/0`
- `upstream_completion_outcomes: {"http_5xx": 4}`

Le quattro richieste completion avevano la stessa forma anonima, con questi soli attributi aggregati: 2 messaggi (1 system, 1 user), 1 tool dichiarato, 0 tool call dell'assistente, `tool_choice_kind=string`, `stream=absent_or_other`. Non sono stati registrati i contenuti dei messaggi o la definizione del tool.

**Interpretazione limitata:** la model discovery è riuscita; tutte e quattro le completion sono arrivate al broker e hanno avuto un esito upstream classificato HTTP 5xx. Questo è coerente con risposte server-side di errore del backend/router alle richieste di completion. I contatori non identificano la causa specifica dei 5xx, né stabiliscono se le quattro richieste siano retry o chiamate distinte del ciclo agente. Non è stata raccolta né esposta la risposta upstream grezza o lo stderr di Goose.

Il requisito di esattamente una completion non è soddisfatto; exit code e marker di successo non sono soddisfatti. Questo è un **fallimento**, non un pass parziale.

### Decisioni e limiti dopo l'esito

- L'autorizzazione one-shot è **consumata**: nessun retry, nuovo smoke o invocazione Goose è autorizzato da questo esito.
- Nessun task reale, claim, workspace task, publish o task remoto è stato eseguito.
- `GOOSE_EXECUTION_GATE_PASSED = False`; il gate task resta chiuso.
- Nessuna credenziale, intestazione, payload, prompt, definizione tool o output grezzo è stato registrato nella documentazione.
- Il passo successivo consentito è analisi repository-side dei percorsi che generano e classificano le risposte HTTP 5xx; non comporta interrogazioni al backend, modifiche runtime o ulteriori smoke.


## Follow-up repository-only: classificazione degli errori HTTP upstream — 8 dicembre 2026

L'ultimo smoke ha classificato tutte le quattro completion come `http_5xx`, ma il broker precedente conservava soltanto la classe di status e scartava il corpo JSON ricevuto dal router. Il router Termoose espone già codici finiti e non sensibili nei propri envelope di errore, tra cui:

- `BACKEND_UNAVAILABLE` e `CLOUD_UNAVAILABLE` dal dispatcher;
- `UPSTREAM_FAILURE`, `INVALID_UPSTREAM_RESPONSE`, `INVALID_UPSTREAM_STREAM` e `UPSTREAM_RESPONSE_TOO_LARGE` dal confine HTTP;
- `AUTH_UNAVAILABLE` dal controllo di autenticazione.

La nuova modifica repository-only registra, per le risposte HTTP di errore:
- status HTTP esatto come chiave numerica serializzata (l'intervallo ammesso è 400–599);
- `error.code` soltanto se `error.type` è uno dei due tipi router noti (`termoose_router_error`, `termoose_dispatch_error`) **e** il codice appartiene a un'allowlist chiusa.

Il broker continua a restituire a Goose un errore generico e non inoltra il corpo di errore upstream. Messaggi, stack trace, payload, header, token, URL e codici arbitrari non vengono conservati. Risposte non JSON, error envelope non riconosciuti e codici non allowlisted producono soltanto la metrica dello status, senza codice.

Il test sintetico usa un fake router che restituisce HTTP 503 con codice `BACKEND_UNAVAILABLE` e un messaggio sentinella: verifica che il testo non venga restituito, che status/codice aggregati siano conteggiati e che il redirect resti bloccato. Non è stato interrogato il backend locale e non è stato eseguito alcuno smoke o Goose.

**Limite probatorio:** questa diagnostica non ricostruisce retroattivamente i quattro 5xx del tentativo già concluso; per quelli resta disponibile soltanto `http_5xx`. Un'eventuale futura prova sul dispositivo richiederà una nuova autorizzazione esplicita. Il gate `GOOSE_EXECUTION_GATE_PASSED = False` resta chiuso.


## Finding successivo: disallineamento tra smoke preflight e route selezionata — 8 dicembre 2026

L'analisi statica di `apps/router/routing.py`, `apps/router/dispatcher.py` e `coordination/worker/provider_smoke.py` ha individuato un disallineamento concreto:

1. Il smoke Goose ha prodotto richieste con `tool_count=1`, come registrato dai contatori anonimi.
2. `plan_route()` considera agentica una richiesta quando `bool(tools)` è vero, anche se il modello non ha ancora emesso una tool call. In questo caso seleziona la route `coding`.
3. L'endpoint predefinito della route `coding` è `http://127.0.0.1:8086/v1/chat/completions`; quello della route `chat` è `http://127.0.0.1:8087/v1/chat/completions`.
4. `run_smoke_on_application()` verifica invece soltanto `app.backends.ensure("chat")`, quindi il preflight HTTP 200 sul backend 8087 non dimostra che la route coding selezionata sia pronta.

Questo rende plausibile che le completion osservate abbiano raggiunto il backend 8086, non il backend chat 8087 riavviato dall'utente. Il codice statico non dimostra che 8086 fosse spento né che abbia prodotto i 5xx: il body e il codice upstream non sono stati conservati dal tentativo già concluso. La classificazione aggiunta nella PR #135 potrà distinguere un envelope router `BACKEND_UNAVAILABLE` da altri errori in una futura prova autorizzata, ma non ricostruirà il passato.

### Correzione repository-only proposta

La PR draft #136 usa una configurazione dedicata al solo provider smoke: la route `coding` viene mappata allo stesso endpoint locale `chat` (8087) che il preflight già verifica. La normale configurazione di produzione e le regole generali di routing non vengono modificate. Il test offline controlla esplicitamente l'allineamento degli endpoint e cloud resta disabilitato.

Questa modifica elimina la dipendenza accidentale dal backend coding per una richiesta sintetica che deve soltanto verificare il percorso provider-backed. Non è stato eseguito alcun backend, Goose, smoke, task o retry. La prova sul dispositivo richiederà una nuova autorizzazione esplicita; `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato.

## Esito smoke provider-backed dopo allineamento route/preflight — 8 dicembre 2026

Dopo una nuova autorizzazione esplicita one-shot, il worktree Termux è stato aggiornato alla revisione della PR #136 `7040a410f53995fad6cea3862321b3d22d63dbb3`. L'utente ha confermato che il backend locale era acceso. È stato quindi eseguito **un solo** smoke sintetico con Goose v1.60.2; questa volta il contratto di accettazione è stato soddisfatto.

Risultato riportato dal runner:

- `status: passed`
- `goose_version: 1.60.2`
- `completion_requests: 1`
- `exit_code: 0`
- `elapsed_ms: 49222`
- `output_bytes: 220`
- `output_sha256: 9fc525fb0056e1e40611ecb137c194f2662baab504234c1f280f2c2a86cd88b9`
- `response_marker: TERMoose provider-backed smoke passed.`
- `broker_closed: true`

Le garanzie dichiarate nell'output sono rimaste rispettate:

- `cloud_provider_enabled: false`
- `execution_gate_opened: false`
- `task_fetched_or_executed: false`
- `workspace_modified: false`
- `upstream_credential_passed_to_goose: false`

**Conclusione:** il percorso provider-backed sintetico Goose → broker di sessione loopback → Kai Router locale ha superato il test one-shot con una sola completion, exit code zero e marker atteso. Il risultato è evidenza positiva per la correzione smoke-only della PR #136; non dimostra ancora che TAB sia operativo end-to-end.

### Gate e passi ancora separati

- L'autorizzazione one-shot è consumata: nessun altro smoke o retry è autorizzato da questo risultato.
- `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato.
- Non è stato eseguito alcun task TAB, claim, task reale, publish o task remoto.
- Il successo dello smoke non valida intake, claim, workspace, policy, esecuzione autorizzata, report o pubblicazione supervisionata.
- Nessun deployment, merge o modifica runtime è stato effettuato.
- TAB non va dichiarato operativo finché il ciclo end-to-end sintetico e i gate separati di sicurezza, esecuzione e pubblicazione non saranno verificati e documentati.
