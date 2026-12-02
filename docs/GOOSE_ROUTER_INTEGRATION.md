# Integrazione Goose ↔ Kai Router

**Stato:** integrazione end-to-end verificata sul dispositivo il 1 dicembre 2026 per il wrapper `goose-local.sh`, con il router storico protetto da Bearer auth. Gli altri tre wrapper non sono stati provati singolarmente.

## Configurazione attiva osservata

Radice XDG usata dai launcher: `~/goose-xdg`.

File provider: `~/goose-xdg/goose/custom_providers/kai_router.json`.

| Proprietà | Valore osservato | Interpretazione |
|---|---|---|
| `name` | `kai_router` | ID provider personalizzato |
| `engine` | `openai` | Provider OpenAI-compatible |
| `base_url` | `http://127.0.0.1:8080/v1/chat/completions` | Endpoint Chat Completions completo |
| `requires_auth` | `true` | Configurazione aggiornata il 1 dicembre 2026 per il router storico autenticato |
| `models[0].name` | `kai-router` | ID modello esposto a Goose |
| `models[0].context_limit` | `16384` | Limite dichiarato al client Goose, non misura del contesto effettivo di ogni backend |
| `api_key_env` | `KAI_ROUTER_KEY` | Goose legge la credenziale dal file locale condiviso `~/.config/kai-router/auth.env`; il valore non è versionato né riportato qui |
| `supports_streaming` | assente | Il file non dichiara esplicitamente il supporto streaming |

Il file `config.yaml` attivo riporta inoltre:

- `GOOSE_PROVIDER=kai_router`
- `GOOSE_MODEL=kai-router`
- `GOOSE_ENABLE_ROUTER=false`
- `GOOSE_MODE=auto`
- `GOOSE_CONTEXT_STRATEGY=summarize`
- estensione `developer` abilitata
- telemetria disabilitata

`GOOSE_ENABLE_ROUTER` controlla la distinta funzionalità sperimentale Goose di selezione intelligente degli strumenti; non seleziona né disattiva il provider LLM. Il provider resta selezionato tramite `GOOSE_PROVIDER=kai_router`.

## Conseguenze architetturali

1. Il confine esterno da mantenere è l'API OpenAI Chat Completions su loopback, non il contratto interno Termoose `message-envelope-v1`.
2. Il router deve gestire richieste con strumenti Goose e restituire risposte Chat Completions compatibili, incluse le risposte con tool calls.
3. Il server storico implementa un percorso SSE, ma la configurazione Goose osservata non contiene `supports_streaming`. Non presumere che Goose usi o disabiliti lo streaming: verificarlo contro la versione installata di Goose e con fixture di protocollo.
4. `context_limit=16384` è metadata lato Goose. Non autorizza a trattare 16.384 token come capacità garantita per ciascun modello selezionato dal router.
5. Il router storico ora richiede Bearer auth su `/v1/models` e `/v1/chat/completions`; resta il limite che processi locali con lo stesso UID possono potenzialmente leggere il token o l'ambiente del processo.
6. La configurazione e gli eventuali segreti restano esterni al repository. Nel repository si registrano solo schema, nomi logici e valori non sensibili.

## Contratto di test dell'adattatore

Prima di dichiarare l'integrazione conforme, i test devono coprire:

- richiesta Chat Completions minima e preservazione di `model`, `messages`, `stream` e parametri supportati;
- tool definitions e tool calls, inclusi più tool call e argomenti JSON frammentati nello streaming;
- risposta assistant testuale, risposta con tool calls, finish reason e usage quando disponibile;
- SSE: ordine dei chunk, `data: [DONE]`, chiusura anticipata, errore upstream e timeout;
- errori HTTP upstream e payload non validi, senza esporre credenziali o contenuti privati nei log;
- limite del body, comportamento concorrente e protezioni tool fail-closed;
- coerenza tra contesto dichiarato a Goose e limiti dei backend effettivamente selezionati.

I test iniziali devono usare fixture sintetiche/offline. Un test live sul dispositivo richiede una successiva autorizzazione esplicita e non è parte di questa documentazione.

## Riferimenti esterni

La documentazione Goose descrive i custom provider OpenAI-compatible come file JSON con `engine`, `base_url`, `models`, `requires_auth` e il flag opzionale `supports_streaming`. La configurazione acquisita usa la forma endpoint completa `/v1/chat/completions`, come nell'esempio documentato.

- [Goose — Configure LLM Provider / Custom Provider](https://goose.vcorp.ai/docs/getting-started/providers/)
- [Goose — Environment Variables](https://goose.vcorp.ai/docs/guides/environment-variables/)


## Autenticazione del router mantenuto

La versione mantenuta del router richiede un Bearer token su `GET /v1/models` e `POST /v1/chat/completions`. `GET /status` resta pubblico per i controlli di salute. Il token è fornito al composition root tramite `router_auth_token_provider`; il repository non contiene token né genera credenziali predefinite. Se il provider è assente, vuoto o fallisce, le API protette rispondono `503 AUTH_UNAVAILABLE`; credenziali mancanti o non valide ricevono `401`. Il confronto del token usa `hmac.compare_digest`.

Per una configurazione Goose collegata al router mantenuto, il custom provider deve dichiarare `requires_auth: true` e mantenere `api_key_env: KAI_ROUTER_KEY`. Riutilizzare questo nome evita di divergere dal provider già acquisito. Il valore `local` usato in precedenza era una chiave fittizia, non un segreto e non è più accettabile quando l'autenticazione è attiva. Il processo router e Goose devono ricevere lo stesso token tramite iniezione runtime esterna al repository; non inserirlo in YAML/JSON versionati, prompt, report o log.

**Stato aggiornato al 1 dicembre 2026:** il provider XDG sul dispositivo è stato portato a `requires_auth=true`; il router storico live è stato modificato per applicare Bearer auth. I test HTTP hanno confermato 200 su `/status`, 401 su `/v1/models` senza token e con token errato, 200 con token corretto, 401 su `POST /v1/chat/completions` senza token. Una richiesta `goose-local.sh run --no-session` ha restituito `OK`. La procedura e i limiti sono documentati in [TERMUX_LEGACY_ROUTER_AUTH_MIGRATION.md](TERMUX_LEGACY_ROUTER_AUTH_MIGRATION.md). La protezione non è una sandbox contro processi locali con lo stesso UID.


## Bootstrap dell'applicazione mantenuta

Il repository ora espone un entrypoint esplicito: dalla root del checkout, `python -m apps.router` avvia `apps/router/serve.py`. Il processo richiede `KAI_ROUTER_KEY` con almeno 32 caratteri ASCII senza spazi; la stessa variabile è dichiarata dal provider Goose nell'esempio `config/providers/kai_router.example.json`. Il token è letto dall'ambiente e non viene scritto su disco né stampato.

Il cloud è disattivato di default. L'abilitazione esplicita usa `KAI_CLOUD=1` e richiede `GROQ_API_KEY` nell'ambiente del router. Il bind resta loopback e la porta predefinita è 8080; host e porta sono configurabili con `KAI_ROUTER_HOST` e `KAI_ROUTER_PORT`. Valori non validi o host non loopback bloccano l'avvio.

**Non confondere questo entrypoint con il runtime attuale:** le catture disponibili descrivono il servizio storico `~/kai-ecosystem/scripts/router.py`, avviato da `router-start.sh`, con il proprio caricamento dei segreti Groq e lifecycle dei backend. Il nuovo entrypoint avvia invece l'applicazione mantenuta in `apps/router/`; non è ancora una sostituzione drop-in e non va avviato sulla porta 8080 finché non è stata verificata la configurazione live e completato il confronto funzionale. Nessuna configurazione Termux/Goose è stata modificata.


## Audit read-only post-riavvio — 30 novembre 2026

L'audit del dispositivo ha confermato che la configurazione osservata punta ancora al router storico `~/kai-ecosystem/scripts/router.py`, non all'entrypoint mantenuto nel repository. Il provider Goose XDG usa `127.0.0.1:8080/v1/chat/completions`, `requires_auth=false` e `api_key_env=KAI_ROUTER_KEY`.

Il launcher `~/kai-ecosystem/scripts/router-start.sh` riavvia il router storico e imposta `KAI_CLOUD=1` come default. Il router storico ascolta su loopback 8080, gestisce d1 su 8083 e le route Agenda/Coding/Chat sulle porte 8090/8086/8087 (Chat usa anche il proxy 8097). Il sorgente acquisito usa `shell=True` per l'avvio di d1 e `pkill -9 -f` per terminare processi selezionati; non equivale al supervisor mantenuto, che termina soltanto i processi creati da esso.

L'utente ha specificato che il telefono era stato riavviato prima dell'audit. Di conseguenza, l'assenza di processi router/Goose/llama-server/proxy e le porte 8080, 8083, 8086, 8087, 8090 e 8097 chiuse descrivono soltanto lo stato post-riavvio. Non è stata verificata la presenza di Termux:Boot o di altri meccanismi di avvio automatico.

Il nuovo entrypoint mantenuto non è ancora pronto a sostituire il servizio storico: il percorso standard `serve.py` non passa ProcessSpec al composition root; le specifiche Termux versionate coprono soltanto Agenda e Coding, mentre d1 e Chat+proxy richiedono lifecycle ancora da implementare. Non avviare il nuovo router sulla porta 8080 prima di aver completato questa parità.

Dettagli, hash parziali delle sorgenti e limiti dell'audit: [TERMUX_ROUTER_RUNTIME_AUDIT_2026-11-30.md](TERMUX_ROUTER_RUNTIME_AUDIT_2026-11-30.md).


## Credenziale condivisa per il runtime storico — procedura progettata

Le catture successive del 30 novembre mostrano che `goose-local.sh`, `goose-hybrid.sh`, `goose-delegate.sh` e `goose-auto.sh` impostano ciascuno `KAI_ROUTER_KEY` inline prima di `exec goose`. Il provider XDG mantiene `api_key_env=KAI_ROUTER_KEY` ma dichiara `requires_auth=false`. Il launcher `router-start.sh` avvia il router storico senza caricare questa variabile.

La migrazione proposta usa un unico file esterno al repository, `$HOME/.config/kai-router/auth.env`, con permessi `600`. I quattro wrapper e il launcher router caricano quel file, verificano che la variabile sia presente e poi avviano il rispettivo processo. Il provider passa a `requires_auth=true`. Il file deve contenere soltanto l'assegnazione della credenziale; il token non va inserito in script, JSON, argomenti o log.

Il router storico deve implementare il controllo Bearer prima della lettura del body POST. La patch minima protegge `GET /v1/models` e `POST /v1/chat/completions`, lasciando `/status` pubblico. La route diagnostica `POST /route` resta fuori dalla patch minima e deve rimanere limitata al loopback.

La procedura dettagliata, inclusi fail-closed, risposte 401/503, gestione della connessione POST, verifiche e rollback, è in [TERMUX_LEGACY_ROUTER_AUTH_MIGRATION.md](TERMUX_LEGACY_ROUTER_AUTH_MIGRATION.md).

**Stato:** progettazione documentale soltanto. Non sono stati modificati wrapper, launcher, provider o router su Termux; non è stato generato un token e nessun servizio è stato avviato. La protezione applicativa non isola processi con lo stesso UID.
