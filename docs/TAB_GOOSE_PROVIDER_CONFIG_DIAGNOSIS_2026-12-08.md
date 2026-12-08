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

Dopo il checkout della head aggiornata della PR #134 e il caricamento in-process della sorgente credenziale trusted `~/.config/kai-router/auth.env`, è stato eseguito l'unico smoke sintetico autorizzato. Goose è stato effettivamente invocato, ma il test è fallito perché il broker ha osservato **4 richieste di completion**, mentre il contratto dello smoke richiede esattamente una completion. Sono state inoltre osservate **1 richiesta di model discovery**.

Contatori riportati dal wrapper:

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

Non sono state osservate richieste rifiutate dal broker né richieste verso altri route GET/POST. I contatori non spiegano da soli perché Goose abbia effettuato quattro completion; non si attribuisce una causa senza ulteriore evidenza. L'esito non soddisfa il criterio di successo «esattamente una completion» e non deve essere considerato uno smoke riuscito.


## Diagnostica privacy-safe per il prossimo smoke — 8 dicembre 2026

L'esito con quattro completion ha lasciato aperte due famiglie di spiegazioni: richieste ripetute da Goose dopo risposte upstream non riuscite, oppure più chiamate generate dal normale ciclo dell'agente. I contatori precedenti misuravano le richieste accettate dal broker, ma non l'esito della risposta del router né la forma della richiesta; quindi non permettevano di distinguerle.

La PR aggiunge diagnostica aggregata senza conservare contenuti:
- classi finite dell'esito upstream: `success`, `http_4xx`, `http_5xx`, `http_other`, `redirect_blocked`, `unsupported_response`, `response_too_large`, `transport_error`;
- forma della richiesta in contatori raggruppati: numero messaggi, conteggio per ruolo in un insieme chiuso, presenza/conteggio dei tool, tipo di `tool_choice` e stato streaming;
- fingerprint SHA-256 e dimensione dell'output complessivo Goose nel messaggio d'errore, senza esporre stdout/stderr.

Non vengono memorizzati o restituiti prompt, contenuti dei messaggi, definizioni dei tool, token, header, URL arbitrari, corpo della risposta upstream o output grezzo. Le metriche servono a capire se le quattro richieste hanno forme uguali o diverse e se il router ha risposto con successo o errore; da sole non provano la causa interna di Goose.

Il criterio di accettazione resta invariato: esattamente una completion, exit code zero e marker atteso. Le nuove metriche non allentano il contratto né aprono il gate task.

### Decisioni e limiti dopo l'esito

- L'autorizzazione one-shot è **consumata**: nessun retry o nuovo smoke è autorizzato da questo esito.
- Nessun task reale, claim, workspace task, publish o task remoto è stato eseguito.
- `GOOSE_EXECUTION_GATE_PASSED = False`; il gate task resta chiuso.
- Nessuna credenziale, intestazione, payload, prompt o output è stato registrato nella documentazione.
- Il risultato richiede diagnosi repository-side prima di chiedere un'eventuale nuova autorizzazione; qualsiasi futura invocazione dovrà avere una nuova autorizzazione esplicita.
