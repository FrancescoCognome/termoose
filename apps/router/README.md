# Router Goose

**Stato:** l'applicazione HTTP, il dispatcher request-level, i client provider e il supervisor generico sono implementati e testati in CI. Sono stati derivati ProcessSpec configurativi per Agenda e Coding dalla cattura launcher Termux del 26 novembre 2026. Non è stata effettuata alcuna promozione o esecuzione su Termux.

## Moduli

| Modulo | Responsabilità |
|---|---|
| `application.py` | Composizione esplicita di server, dispatcher, provider e supervisor; costruisce ma non avvia |
| `serve.py` / `__main__.py` | Entry point `python -m apps.router`; legge solo variabili d'ambiente esplicite e avvia il server |
| `http.py` | API Chat Completions, /status, /v1/models, Bearer auth, parsing e limiti HTTP |
| `dispatcher.py` | Orchestrazione request-level, routing, prompt e fallback; chiamate cloud serializzate nel singolo processo |
| `routing.py` | Planner puro per route agentiche, cloud, utility, sticky e classifier |
| `classifier.py` | Client d1 systemone, endpoint loopback e validazione confidence |
| `providers.py` | Trasporti OpenAI-compatible locali/Groq, TPM budget e retry 429 |
| `processes.py` | Supervisor argv/shell=False, readiness e lifecycle dei soli processi posseduti |
| `termux_specs.py` | ProcessSpec configurativi per Agenda e Coding derivati dai launcher catturati |
| `policy.py` | Allowlist fail-closed e rilevamento euristico dei comandi distruttivi, inclusi valori JSON decodificati |
| `approvals.py` | Challenge monouso legate al comando esatto e alla conversazione |
| `request.py` | Parsing JSON bounded e validazione minima Chat Completions |
| `responses.py` | Validazione e guardia delle risposte JSON non-streaming |
| `sse.py` | Ispezione SSE completa con ricostruzione dei tool-call frammentati |

Tutto il codice usa la standard library Python. I trasporti provider effettuano rete solo quando invocati; il supervisor avvia processi solo quando configurato e invocato; `build_application()` non avvia automaticamente server o modelli. `build_termux_process_specs()` costruisce configurazioni, ma non controlla l'esistenza dei modelli né avvia processi.

### Avvio tramite ambiente

Dalla root del repository: `python -m apps.router`. L'avvio richiede `KAI_ROUTER_KEY` valorizzata con almeno 32 caratteri ASCII senza spazi. La stessa variabile è usata dal custom provider Goose (vedi `config/providers/kai_router.example.json`). Il valore è letto dall'ambiente e non viene scritto o stampato.

- `KAI_ROUTER_HOST`: bind loopback, predefinito `127.0.0.1`; host non loopback rifiutati.
- `KAI_ROUTER_PORT`: porta 1–65535, predefinita `8080`.
- `KAI_CLOUD`: predefinito `0`; valori espliciti `1/true/yes/on` abilitano la selezione della route cloud.
- `GROQ_API_KEY`: obbligatoria se `KAI_CLOUD=1`.
- `KAI_ALLOW_UNPROTECTED_CLOUD_EGRESS`: predefinito `0`; impostarlo esplicitamente a `1` mantiene il comportamento cloud storico senza gate PII.

Il token deve essere iniettato dall'esterno del repository e condiviso con Goose. Il router non carica file `.env` né genera o persiste credenziali. Il cloud resta spento per default. Anche quando `KAI_CLOUD=1`, il dispatcher blocca l'egress con `503 PII_GATE_UNAVAILABLE` se non è stato iniettato un `CloudPIIGate` fidato tramite `build_application()`. Il gate deve restituire un payload pseudonimizzato e una funzione di ripristino della risposta associata alla stessa richiesta. Il bypass `KAI_ALLOW_UNPROTECTED_CLOUD_EGRESS=1` è soltanto un opt-in di compatibilità: non applica alcuna pseudonimizzazione e non va usato in nuove configurazioni.

**Compatibilità runtime:** questo entrypoint avvia l'applicazione mantenuta, non il router storico avviato dal launcher legacy dell'ecosistema personale. Non sostituire il router live finché non sono verificati i backend, i processi d1/Chat, il caricamento Groq, il PII pre-egress e il piano di rollback.

## ProcessSpec Termux derivati

La cattura read-only del 26 novembre 2026 documenta:
- Agenda: Gemma-Cal E4B, porta 8090, GPU offload 99, contesto 4096, CPU threads 4, `LD_LIBRARY_PATH=`.
- Coding: MiniCPM5-2B Q8_0, porta 8086, GPU offload 99, contesto 8192, `LD_LIBRARY_PATH=/vendor/lib64`, `--load-mode none`, KV cache f16 e Flash Attention disabilitata.

I valori sono riportati in `termux_specs.py` come argv, cwd, env, health URL, log e timeout. I file GGUF e il binario llama-server non sono inclusi nel repository.

**Non ancora modellati:**
- Chat richiede due processi coordinati: llama-server upstream su 8097 e proxy Python su 8087. Un singolo ProcessSpec non rappresenta correttamente il loro ciclo di vita.
- d1 classifier su 8083 è avviato direttamente dal router storico; serve un lifecycle dedicato e una politica di readiness/ownership.
- LLaMAntino su 8081 è un launcher standalone e non una route del router storico.

Queste esclusioni sono intenzionali: non si dichiara copertura completa dei processi Termux.

## Router storico: contrasto di sicurezza e gate di sostituzione

Il router storico osservato nelle catture read-only del 26 novembre 2026 usava un provider Goose privo di Bearer authentication, con un launcher legacy che abilita il cloud per default (`KAI_CLOUD` predefinito a `1` quando non già impostato). Il router mantenuto descritto in questo repository segue il principio opposto: richiede `KAI_ROUTER_KEY` sugli endpoint applicativi protetti e mantiene `KAI_CLOUD=0` come default, con il cloud abilitato soltanto da configurazione esplicita. I due sistemi non sono sostituzioni drop-in e la configurazione storica non va attribuita al router mantenuto.

Non avviare né sostituire il servizio live sulla porta storica 8080 finché non sono completati: parità del lifecycle d1; modellazione e test del lifecycle Chat+proxy; test di compatibilità end-to-end; verifica locale di autenticazione, provider e modalità cloud; backup della configurazione e piano di rollback provato. Nessuna di queste condizioni è certificata dalla sola CI Linux.

## Confini e limitazioni

- **Nessun deploy:** il router mantenuto non è collegato ai processi attivi del telefono e non sostituisce il router live.
- **Bind e autenticazione:** loopback soltanto. `GET /v1/models` e `POST /v1/chat/completions` richiedono `Authorization: Bearer <token>`; il confronto usa `hmac.compare_digest`. Il token arriva da `router_auth_token_provider` iniettato da `build_application()`: non esiste un token predefinito né viene letto/salvato dal repository. Provider assente, vuoto o in errore produce `503 AUTH_UNAVAILABLE`; credenziale assente o errata produce `401`. `GET /status` resta pubblico per health check. Il gate protegge da chiamanti locali senza token, non da processi con lo stesso UID che possono leggere il segreto o la memoria del router.
- **Framing HTTP:** `POST /v1/chat/completions` accetta una sola `Content-Length` decimale. Header `Content-Length` duplicati e qualsiasi `Transfer-Encoding` (incluso chunked, non supportato) vengono rifiutati. Anche le richieste `GET` con `Content-Length` o `Transfer-Encoding` vengono rifiutate e chiuse: il router non supporta body GET e non lascia byte residui riutilizzabili come una richiesta successiva. Le richieste POST senza framing valido o con body oversized/incompleto ricevono un errore e `Connection: close`; le richieste POST standard con `Content-Length` mantengono il keep-alive.
- **Endpoint delle route locali:** `RouterRuntimeConfig.local_endpoints` accetta per default soltanto host loopback letterali (`localhost`, IPv4/IPv6 loopback), anche su HTTPS. Un endpoint HTTPS remoto non può essere configurato accidentalmente come backend locale. Per compatibilità con configurazioni programmatiche storiche è disponibile l'opt-in esplicito `allow_non_loopback_local_endpoints=True`; questa eccezione bypassa il confine locale e non fornisce alcuna protezione PII, quindi non va usata per nuove configurazioni né considerata sostitutiva del gate pre-egress.
- **Trasporto locale senza proxy:** nel percorso predefinito `build_application()` costruisce un opener locale che disabilita sia i proxy d'ambiente sia i redirect HTTP per i backend e il classificatore D1; anche `LocalBackendManager()` senza client espliciti crea client con lo stesso confine, e il `ProcessSupervisor` usa un opener dedicato senza proxy né redirect per gli health check loopback. Le variabili `HTTP_PROXY`/`HTTPS_PROXY` non possono quindi deviare queste richieste verso un proxy esterno; inoltre un backend loopback non può provocare richieste di redirect verso host esterni. Il trasporto cloud conserva l'opener esterno/iniettato e il suo comportamento di redirect. `opener`, `local_opener` e client esplicitamente iniettati restano punti di injection fidati per test e embedding: chi li fornisce controlla direttamente il trasporto e può scegliere di consentire i redirect. Per compatibilità, passare `opener` a `build_application()` senza `local_opener` riutilizza quell’opener anche per i trasporti locali, rinunciando quindi al bypass dei proxy e al blocco dei redirect predefiniti. Se si vuole mantenere l’hardening locale mentre si personalizza il trasporto cloud, iniettare separatamente `local_opener`. Configurare inoltre gli endpoint locali con il percorso finale esatto: i redirect, anche same-host, vengono rifiutati.
- **Snapshot di configurazione:** `RouterRuntimeConfig` copia e rende immutabili le mappe di endpoint e `ProcessSpec`; quest'ultimo congela anche `argv` e l'ambiente in ingresso. Modificare i dizionari/liste originali dopo la costruzione non cambia i backend o l'ambiente dei processi che verranno avviati.
- **Processi:** il supervisor termina solo i processi creati da lui e conosciuti tramite ProcessSpec. Se un altro backend noto è attivo ma non posseduto, rifiuta l'avvio; non uccide processi preesistenti.
- **Approvazioni:** il registro è in memoria e monouso, ma il token non è ancora trasportato attraverso un flusso di conferma Goose fidato.
- **Sicurezza shell:** il rilevamento distruttivo è euristico, non è un parser completo né una sandbox.
- **Streaming:** lo stream SSE è bufferizzato fino a 8 MiB prima di essere rilasciato; questo protegge l'ispezione dei tool call ma aumenta il time-to-first-token.
- **Groq:** TPM budget 8.000 e retry 429 sono approssimazioni configurabili; non sono stati verificati con un account live.
- **Concorrenza cloud:** il dispatcher serializza le richieste cloud una alla volta nel singolo processo, coerentemente con il prompt dell'agente principale. Non coordina istanze router distinte e non limita la coda HTTP in attesa.
- **Logging:** l'access log HTTP è disabilitato, ma retention e redazione dei log del provider/processi devono essere configurate prima del deploy.
- **Goose:** il provider attivo dichiara OpenAI Chat Completions ma non specifica `supports_streaming`; il comportamento effettivo della versione installata va verificato.
- **Readiness e conflitti:** i test del supervisor usano processi sintetici; non provano il comportamento con llama.cpp o con processi già presenti sul dispositivo.

## Test

Dalla root:

```bash
python -m unittest discover -s tests/router -p "test_*.py" -v
```

La suite usa fixture sintetiche e un singolo server HTTP effimero su loopback. Non contatta servizi esterni, non avvia modelli e non modifica Termux.
