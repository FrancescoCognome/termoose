# Audit live del router Goose — 26 novembre 2026

**Acquisizione:** 26 novembre 2026, 19:24:51 +01:00  
**Metodo:** bundle read-only creato su Termux e analizzato fuori dal dispositivo.  
**Modifiche al runtime:** nessuna. Nessun processo riavviato, nessun file del dispositivo modificato.  
**Ambito:** sorgente router, launcher Goose/Kai, configurazione Goose raccolta e adattatore PII. Non è un test funzionale live.

## 1. Provenienza e confronto

File live: `~/kai-ecosystem/scripts/router.py`.

| Artefatto | Dimensione | SHA256 |
|---|---:|---|
| Router originale live (hash calcolato prima della sanitizzazione) | 24.349 byte | `7ae3ab12cb5505580190f74c45fcbc33dff0ad1fd49c85024f81d53223056b22` |
| Copia sanitizzata nel bundle | 24.353 byte | `2fa7ab740739e11ae74d1b1803b0ca4c11c00ba5e85ce7675a8f7ea1bdd8000a` |
| Ricostruzione congelata, sorgente decompresso | 23.356 byte | `ee2d868295fad35465548b08d233fd825e3081678cc2eeee48bbdc6028176b41` |

La copia live sanitizzata è stata normalizzata in una copia temporanea:
1. ripristinato il prefisso letterale `Bearer` sostituito dal redattore nel solo header HTTP;
2. rimossa la seconda definizione identica di `CONFIRM`;
3. rimossa la seconda copia del ramo di autorizzazione in `relay()`;
4. rimossa la seconda copia del blocco di conferma in `do_POST()`.

Il risultato è di 23.356 byte e ha SHA256 **identico** alla ricostruzione congelata. Non restano differenze di sorgente non spiegate. Le tre duplicazioni sono ridondanti: il secondo blocco di conferma in `do_POST()` non può riattivarsi perché il primo aggiorna già `state["n_user"]`; il ramo ripetuto in `relay()` ricontrolla un'autorizzazione già consumata o appena negata.

La ricostruzione resta un artefatto storico congelato. Il confronto non autorizza a sovrascrivere il file live.

## 2. Controlli ripetibili sulla copia acquisita

- `router.py`, `ask-router.py`, `pii_router_adapter.py` e il test PII: compilazione Python superata.
- Tutti gli script shell raccolti: `bash -n` superato.
- La suite PII non è stata eseguita: il bundle non contiene il modulo `pii_pseudonymizer` importato dall'adattatore.
- Le funzioni `apply_diet()` ed `ensure_backend()` sono state provate isolatamente con input sintetici, senza avviare processi o effettuare richieste di rete.

Il bundle non contiene metadati Git del checkout `kai-ecosystem`; non è quindi possibile attribuire il file live a un commit locale.

## 3. Rischi e difetti rilevati

### Alti

1. **Guardia distruttiva non applicata allo streaming.** Il ramo streaming di `relay()` inoltra direttamente gli eventi SSE. La regex `DANGER` è valutata soltanto nel ramo non-streaming.
2. **Conferma non vincolata al comando.** Dopo un blocco, un messaggio utente generico di conferma entro dieci minuti apre una finestra di 120 secondi. Il router autorizza il successivo tool call pericoloso senza confrontarlo con il comando che aveva causato il blocco.
3. **Dieta strumenti fail-open.** `apply_diet()` sostituisce la lista soltanto se trova almeno uno strumento ammesso. Se non trova corrispondenze, lascia passare la lista originale. La restrizione agenda/matematica ha lo stesso comportamento quando non trova `developer__shell`. Entrambi i casi sono stati riprodotti con fixture isolate.

Queste funzioni sono filtri applicativi, non una sandbox o un sistema completo di autorizzazione.

### Medi

4. **Autenticazione locale assente.** I wrapper impostano `KAI_ROUTER_KEY=local`, ma il server non legge né verifica tale valore. Il bind su loopback non autentica altri processi locali.
5. **Body HTTP senza limite massimo.** `do_POST()` legge il numero di byte dichiarato da `Content-Length` senza un cap configurato.
6. **Serializzazione cloud non imposta dal router.** Il prompt chiede al coordinatore di usare `execution_mode: sequential`, ma il server HTTP threaded non applica un lock/semaforo alle richieste cloud. Il lock `backend_lock` protegge il percorso locale.
7. **Esclusività backend non riconciliata.** `ensure_backend()` ritorna immediatamente se la porta richiesta risponde; in quel ramo non invoca `stop_all_except()`. Se più backend sono già attivi, il router non li riconcilia.
8. **Lifecycle processi fragile.** L'arresto usa pattern `pkill -9 -f` ampi; l'avvio d1 usa `Popen(..., shell=True)` senza un supervisore esplicito o un handle di processo mantenuto.
9. **Log con dati potenzialmente sensibili.** Il router registra estratti del testo utente, risposte, reasoning e tool call. Retention e permessi non sono gestiti dal router.

### Limiti e integrazioni

- `pii_router_adapter.py` è dichiarato indipendente e non è importato da `router.py`: non pseudonimizza il traffico del router attuale.
- I wrapper `goose-auto.sh` e `goose-local.sh` impostano `XDG_CONFIG_HOME=$HOME/goose-xdg`; `goose-hybrid.sh` e `goose-delegate.sh` usano lo stesso percorso. Il bundle ha raccolto `~/.config/goose/config.yaml`, ma non `~/goose-xdg/goose/config.yaml`; il file raccolto non può essere considerato automaticamente la configurazione effettiva dei wrapper.
- Il bundle contiene soltanto nomi di variabili d'ambiente, non i valori delle credenziali.

## 4. Decisioni per la migrazione

1. Conservare immutati gli snapshot in `archive/recovered-2026-11-22/`.
2. Usare la ricostruzione congelata come baseline verificata per hash, non come versione pronta al deployment.
3. Costruire test deterministici offline per routing, dieta, guardia, relay e lifecycle.
4. Correggere i difetti alti e medi in una copia mantenuta sotto `apps/router/`, senza interventi su Termux.
5. Mappare l'API OpenAI-compatible e i risultati degli strumenti ai contratti v1 soltanto quando il confine effettivo è implementato e testato.
6. Preparare piano di attivazione, verifica health e rollback prima di qualsiasi promozione.
7. Trattare il deployment sul dispositivo come operazione separata, da autorizzare esplicitamente.

## 5. Configurazione Goose attiva acquisita successivamente

L'utente ha fornito l'output redatto del file attivo `~/goose-xdg/goose/config.yaml` e del provider `~/goose-xdg/goose/custom_providers/kai_router.json`.

- `GOOSE_PROVIDER=kai_router`, `GOOSE_MODEL=kai-router`.
- Provider `engine=openai`, endpoint `http://127.0.0.1:8080/v1/chat/completions`, `requires_auth=false`, `api_key_env=KAI_ROUTER_KEY`.
- Modello `kai-router`, context limit dichiarato a Goose: 16.384 token.
- `supports_streaming` non è presente nel JSON: il comportamento predefinito della versione Goose installata non è stato verificato.
- Estensione Developer abilitata; `GOOSE_MODE=auto`, strategia contesto `summarize`, telemetria disabilitata.
- `GOOSE_ENABLE_ROUTER=false` riguarda il distinto selettore intelligente degli strumenti di Goose; non disabilita il provider personalizzato `kai_router`.

La configurazione del provider è descritta in [GOOSE_ROUTER_INTEGRATION.md](GOOSE_ROUTER_INTEGRATION.md). Il wrapper storico impostava `KAI_ROUTER_KEY=local`, valore fittizio che non deve essere riutilizzato come credenziale reale.

## 6. Cosa non è stato verificato

- Stato attuale dei processi, porte e modelli sul telefono.
- Esecuzione live del router o di Goose.
- Funzionamento end-to-end del PII adapter.
- Comportamento di rete, streaming e gestione disconnessioni con client reali.

## 7. Primo nucleo mantenuto nel repository

Nel branch di sviluppo `feat/router-policy-core` è stato aggiunto `apps/router/policy.py`, modulo puro e senza I/O che:

- applica allowlist esplicite alle tool definitions OpenAI-style;
- calcola l'intersezione tra allowlist del route e dell'intento;
- imposta `tools=[]` e `tool_choice=none` quando nessuno strumento è ammesso, evitando il fail-open storico;
- rileva euristicamente le famiglie di comandi distruttivi documentate nell'audit.

I test sintetici in `tests/router/test_policy.py` coprono i casi principali. Il modulo non è ancora collegato al server HTTP e non costituisce una sandbox, un sistema di consenso o una protezione effettiva del runtime. La guardia streaming, l'autorizzazione legata al singolo comando, il limite del body, l'autenticazione, il lifecycle dei processi e la minimizzazione dei log restano da implementare prima della promozione.

## 8. Moduli di confine aggiunti successivamente

Nel branch `feat/router-request-approval-boundaries` sono stati aggiunti due moduli puri in `apps/router/`:

- `approvals.py`: challenge casuali monouso, a scadenza, legate all'hash del comando esatto e allo scope/conversazione; confronto constant-time dei digest; stato solo in memoria. Il modulo non interpreta conferme naturali e non è collegato a Goose.
- `request.py`: lettura JSON con Content-Length obbligatorio e cap predefinito di 1 MiB; rifiuto di body incompleti, JSON non valido e payload non-oggetto; validazione minima di messaggi, ruoli, tool e flag stream; campi sconosciuti preservati.

Test offline dedicati verificano scadenza/consumo singolo e vincolo comando/scope, oltre ai limiti del body e ai payload Chat Completions di base. Questi moduli non sono ancora integrati nel server HTTP: il limite body non protegge il router live finché il relativo handler non li invoca; il registro approvazioni non offre ancora un canale utente sicuro per emettere e confermare token.

## 9. Ispezione preventiva dello streaming SSE

È stato aggiunto `apps/router/sse.py`, che bufferizza un body SSE OpenAI-compatible entro 8 MiB, ricostruisce le porzioni di `tool_calls[].function.arguments` distribuite su più chunk e applica il rilevatore della policy prima di rilasciare il body al chiamante. Se trova un comando distruttivo, sostituisce l'intero stream con una risposta assistant di blocco e `finish_reason=stop`; eventi JSON malformati, UTF-8 non valido, tool call incomplete e body oltre il limite generano errore.

La scelta è intenzionale: non inoltrare i chunk tool prima che gli argomenti siano completi evita il bypass della guardia, ma il buffering ritarda il time-to-first-token. Il modulo non è ancora collegato al relay HTTP e quindi non modifica né protegge il router live. Test sintetici coprono tool call frammentati e stream sicuri.

## 10. Adapter HTTP e guardie delle risposte

È stato aggiunto `apps/router/http.py`, un adapter basato sulla standard library con dispatcher iniettato. Espone `GET /status`, `GET /v1/models` e `POST /v1/chat/completions`; richiede Content-Length, applica il limite body e la validazione request, filtra gli header upstream, impone un limite alle risposte e invoca le guardie JSON/SSE prima di scrivere la risposta al client. L'access log standard è disabilitato per non registrare payload o testo utente.

`responses.py` valida le risposte Chat Completions non-streaming e sostituisce le risposte contenenti tool call distruttivi; rifiuta tool call malformate. L'adapter non seleziona modelli, non avvia backend e non contiene il dispatcher operativo: è un boundary testabile, non ancora un router sostitutivo. Il dispatcher deve essere fornito dal composition root e deve gestire la propria concorrenza. Il bind predefinito è loopback; non esporre un bind remoto senza autenticazione e revisione dedicate.

I test offline verificano il pass-through delle risposte sicure, il blocco dei tool call pericolosi sia JSON sia SSE, errori upstream, eccezioni sanitizzate e limiti dimensionali. In questa tranche non veniva avviato un server; la successiva sezione 18 registra il test loopback end-to-end aggiunto in seguito.

## 11. Planner di routing puro

È stato aggiunto `apps/router/routing.py`, che separa la decisione di route dall'accesso ai modelli. Riproduce le regole documentate: richieste con tool e continuazioni tool sono agentiche; il main agent usa il route cloud solo quando il cloud è abilitato; gli altri task agentici usano coding; il prefisso utility e la sticky window di 300 secondi usano coding; altrimenti si usa il risultato d1 solo se la confidenza è almeno 0,35 e la route è una delle tre locali note, con fallback deterministico a chat.

Il planner non chiama d1, non gestisce cache o shadow classification, non verifica lo stato dei backend e non esegue fallback per backend indisponibili. Il chiamante fornisce scelta/confidenza e timestamp; i test verificano le decisioni senza servizi o rete.

## 12. Client d1 systemone

È stato aggiunto `apps/router/classifier.py`, client sincrono per l'endpoint locale `http://127.0.0.1:8083/v1/systemone`. Mantiene il payload osservato nel router storico (testo utente troncato a 600 caratteri, domanda choice e catalogo intent), timeout predefinito 120 secondi, risposta massima 64 KiB e validazione di choice/probabilità finita in [0,1]. L'endpoint è vincolato a loopback e non accetta credenziali/query/fragment.

I test usano un opener simulato: non contattano il d1 reale e non attestano disponibilità del servizio sul telefono. Il client non è ancora collegato al planner o al dispatcher.

## 13. Composition root del dispatcher

È stato aggiunto `apps/router/dispatcher.py`, che compone il client d1 e il planner puro con le policy e le interfacce backend/cloud. Riproduce il routing agentico, la delega cloud del main agent, la sticky window, la preparazione JSON ActionPlan per agenda, i limiti token utility, la dieta coding e la restrizione al solo shell per intenti agenda/matematica con confidenza almeno 0,7. Le chiamate ai backend locali sono serializzate da un lock; il cloud dispatcher è iniettato separatamente.

Il dispatcher non avvia né arresta modelli, non esegue health check autonomi, non implementa il trasporto HTTP verso llama-server/Groq e non verifica gli effetti dei tool. Le interfacce `LocalBackendManager` e `CloudDispatcher` devono ricevere implementazioni concrete. La readiness d1 è un callback opzionale. I test usano classifier e backend finti, senza rete o processi.

## 14. Trasporti provider e backend manager

È stato aggiunto `apps/router/providers.py`:

- `OpenAIChatClient` invia richieste Chat Completions, gestisce risposte HTTP/errori provider, header essenziali, timeout, limiti request/response e API key opzionale tramite callback. Gli endpoint HTTP non cifrati sono ammessi solo su loopback; HTTPS è consentito per provider cloud.
- `LocalBackendManager` associa agenda/coding/chat alle porte storiche 8090/8086/8087 e consente di iniettare un callback di readiness/avvio. Senza callback esegue soltanto il controllo `/health`.
- `GroqChatDispatcher` usa il client HTTPS e richiede un provider di credenziali; nessuna chiave viene letta o salvata dal modulo.

Test sintetici verificano trasporto, errori 429, auth, cap e readiness senza rete. Non è stato implementato il lifecycle subprocess del router storico e non è stato portato il rate limiter TPM/retry Groq; il callback di ensure deve essere fornito dal futuro composition root. Le porte sono valori storici, non una nuova verifica runtime.

## 15. Budget TPM e retry Groq

Il client Groq è stato esteso con `TokenBudget`: limite predefinito 8.000 token/minuto, replenishment temporale, prenotazione stimata del prompt e output allowance limitata a 600 token. La risposta aggiorna il budget tramite `x-ratelimit-remaining-tokens`; le risposte HTTP 429 vengono ritentate fino a quattro tentativi, rispettando `Retry-After` o il tempo indicato nel messaggio upstream. La stima che supera l'intero budget viene rifiutata per evitare attese infinite.

Il clock, lo sleeper e il trasporto sono iniettabili; i test usano un clock simulato e risposte HTTP finte. Il comportamento non è stato verificato con credenziali Groq live e non è una garanzia che i limiti dell'account coincidano con il valore configurato.

## 16. Supervisor subprocess controllato

È stato aggiunto `apps/router/processes.py`, supervisor configurabile tramite `ProcessSpec`. Avvia processi usando argv, `shell=False`, sessione dedicata e ambiente esplicito; attende `/health`; termina solo i processi `Popen` che ha creato; se il processo non termina entro il timeout usa `kill()`. Prima di avviare un route, arresta gli altri processi posseduti e rifiuta l'avvio se un altro endpoint noto è sano ma non è posseduto dal supervisor.

Non esistono ancora `ProcessSpec` operativi per il dispositivo: i vecchi script archivio usano `pkill -f` e avviano llama-server in background, quindi non vengono riutilizzati automaticamente. I comandi argv, path modelli, ambiente GPU/CPU, log e timeout devono essere ricavati e verificati prima di configurare il supervisor. Il modulo non uccide processi preesistenti e non garantisce esclusività rispetto a servizi non inclusi nella mappa degli endpoint. I test usano processi finti e non avviano programmi reali.

## 17. Composition root dell'applicazione

È stato aggiunto `apps/router/application.py`: `RouterRuntimeConfig` raccoglie bind loopback, endpoint locali, ProcessSpec espliciti, endpoint d1/Groq, modello cloud, TPM e limiti HTTP. `build_application()` compone client locali, supervisor opzionale, d1 classifier, Groq dispatcher, `RouterDispatcher` e server HTTP; restituisce l'applicazione senza avviarla. L'avvio resta esplicito tramite `serve_forever()`; `shutdown()` arresta il server e solo i processi posseduti dal supervisor.

La configurazione non include ancora comandi/percorsi reali per Termux e non legge credenziali: per il cloud richiede un callback esplicito. Il bind è vincolato a loopback. I test costruiscono il server su porta effimera ma non lo avviano e non contattano servizi.

## 18. Test HTTP end-to-end su loopback

È stato aggiunto `tests/router/test_http_integration.py`: compone l'applicazione completa su porta effimera loopback, invia una richiesta HTTP reale al server locale e usa un opener finto per simulare d1 e il backend chat. Verifica anche `GET /status` e arresta il server al termine. Non effettua richieste esterne, non avvia modelli e non tocca Termux.

Questo test copre il wiring HTTP → dispatcher → classifier → backend client → guardia risposta, ma non il comportamento di llama-server, d1 o Groq reali.


## 19. Stato del router mantenuto — riconciliazione del 30 novembre 2026

Le sezioni 7–10 descrivono le fasi in cui i moduli furono introdotti separatamente. Alcune frasi sul mancato collegamento sono state superate dalle successive modifiche del repository e non descrivono più lo stato del branch `main` al 27-11. Il confronto del codice mantenuto mostra:

| Finding storico | Stato nel router mantenuto | Evidenza / limite residuo |
|---|---|---|
| Guardia distruttiva assente sullo streaming | **Collegata al boundary HTTP** | `process_chat_request()` chiama `guard_sse_body()` per le risposte stream; `test_http.py::test_stream_response_uses_sse_guard` verifica il blocco. La guardia bufferizza fino a 8 MiB e ritarda il time-to-first-token. |
| Dieta strumenti fail-open | **Corretto nel filtro mantenuto** | `apply_tool_policy()` imposta lista vuota e `tool_choice=none` quando non resta alcun tool; test in `test_policy.py`. |
| Body HTTP senza limite | **Corretto nel boundary mantenuto** | `make_handler()` usa `read_json_body()`, Content-Length obbligatorio e cap configurabile (default 1 MiB); la validazione request è collegata al POST. |
| Conferma non vincolata al comando | **Blocco presente, approvazione non integrata** | Le risposte pericolose vengono rimosse/bloccate; il percorso HTTP non implementa un flusso di conferma utente collegato a una challenge esatta. Non dichiarare attiva l'autorizzazione. |
| Autenticazione locale assente | **Implementata nel branch, promozione pendente** | Le API `/v1/models` e `/v1/chat/completions` richiedono Bearer token da provider iniettato; confronto `hmac.compare_digest`; fail-closed con 401/503; `/status` pubblico. Test loopback coprono token assente/errato/valido e provider in errore. Non è una sandbox contro processi con lo stesso UID. |
| Concorrenza cloud non serializzata | **Corretta nel dispatcher (30-11)** | PR #83 aggiunge `_cloud_lock` e serializza le richieste cloud all'interno della singola istanza del processo. `test_cloud_dispatch_is_serialized` verifica che due chiamate non entrino contemporaneamente. Non coordina istanze router distinte e non limita la coda HTTP in attesa; CI #626 superata sull'head della PR. |
| Lifecycle fragile con `pkill` e `shell=True` | **Mitigato nel supervisor mantenuto** | `ProcessSupervisor` usa argv e possiede i soli processi avviati da esso; rifiuta backend noti non gestiti già sani. Le ProcessSpec specifiche Termux sono ancora parziali e il supervisor è opzionale. |
| Log con testo e reasoning | **Parzialmente mitigato, audit residuo** | L'access log HTTP standard è disabilitato e gli errori interni sono sanitizzati. Questo non certifica che ogni provider, backend o processo esterno abbia log minimizzati. |
| PII pre-egress assente | **Aperto / non integrato** | Nessuno stage PII è collegato al dispatcher o al provider cloud. Il gate fail-closed pre-egress resta bloccante prima dell'uso cloud con dati personali. |

### Evidenze del codice mantenuto

- `apps/router/http.py`: validazione della request, cap body/response, guardia JSON e guardia SSE prima del rilascio della risposta.
- `apps/router/sse.py` e `apps/router/responses.py`: blocco dei tool call distruttivi nelle risposte stream e non-stream.
- `apps/router/policy.py`: allowlist fail-closed per le definizioni tool.
- `apps/router/dispatcher.py`: `_local_lock` serializza il lifecycle/dispatch locale; `_cloud_lock` serializza il dispatch cloud nella singola istanza (PR #83, CI #626). Nessun coordinamento fra processi router distinti né limite alla coda HTTP.
- `apps/router/processes.py`: supervisor per processi posseduti, senza comandi shell.
- `apps/router/application.py` e `apps/router/serve.py`: composition root, bind loopback, entrypoint e iniezione del token da ambiente; nessuna integrazione PII.

Questa riconciliazione è una lettura statica del branch mantenuto e dei test versionati. Non è una nuova esecuzione della suite, un test con provider reali, una verifica Goose/Termux o una prova di deployment. I test HTTP/SSE citati sono test offline presenti nel repository.


### Aggiornamento successivo — 30 novembre 2026

La PR #83 (`fix(router): serialize cloud delegation`) è stata unita a `main` con squash merge `00397b1489cbdf01ef73278e57ce1360cb357f50`. La run GitHub Actions #626 è terminata con esito `success` sull'head `8e58ae92889a6f264392d93bc5b237f21f9e9410`. La serializzazione è un vincolo runtime in-process, non un coordinatore distribuito: più istanze del router possono ancora inviare richieste cloud in parallelo e il server HTTP non applica un limite alla coda di richieste in attesa.


### Aggiornamento — autenticazione locale (30 novembre 2026)

Con la PR #86 (`feat(router): require bearer auth for local API`) il controllo Bearer è stato unito a `main` il 30 novembre 2026 (merge `1b99d934e113f68dcf0ce6354692455d3fe03a42`; CI #634 success sull'head finale della successiva tranche bootstrap):

- `GET /v1/models` e `POST /v1/chat/completions` richiedono un singolo header `Authorization: Bearer <token>`;
- il token atteso arriva da `router_auth_token_provider` iniettato nel composition root; nessun token predefinito, file segreto o lettura automatica dell'ambiente nel modulo HTTP;
- il confronto usa `hmac.compare_digest`; credenziali non ASCII, mancanti, duplicate o errate sono rifiutate;
- provider assente, vuoto o in errore produce `503 AUTH_UNAVAILABLE`; credenziale non valida produce `401 UNAUTHORIZED` senza invocare il dispatcher;
- `GET /status` resta pubblico per health check.

La configurazione Goose osservata sul dispositivo (`requires_auth=false`) non è stata modificata. La PR #86 ha aggiunto il token provider al boundary HTTP, ma l'applicazione mantenuta richiedeva ancora un entrypoint operativo che iniettasse la credenziale. La tranche `feat/router-env-bootstrap` aggiunge `python -m apps.router`, richiede `KAI_ROUTER_KEY` (minimo 32 caratteri ASCII senza spazi), disabilita il cloud per default e richiede `GROQ_API_KEY` solo se `KAI_CLOUD=1`. L'esempio Goose versionato usa `requires_auth=true` e `api_key_env=KAI_ROUTER_KEY`. La protezione resta un gate applicativo, non una barriera contro processi con lo stesso UID.


### Aggiornamento — bootstrap ambiente (30 novembre 2026)

Il branch `feat/router-env-bootstrap` aggiunge:

- `apps/router/serve.py` e `apps/router/__main__.py`: entrypoint `python -m apps.router`, con token obbligatorio da `KAI_ROUTER_KEY`, validazione minima della lunghezza/alfabeto, bind loopback e porta configurabili;
- cloud disabilitato per default; `KAI_CLOUD=1` richiede `GROQ_API_KEY` nell'ambiente del processo router;
- `config/providers/kai_router.example.json`: custom provider Goose con `requires_auth=true` e `api_key_env=KAI_ROUTER_KEY`;
- test per token mancante/debole, cloud off by default, credenziale Groq obbligatoria se cloud attivo, host non loopback e porta non valida.

Questo entrypoint avvia il router mantenuto e non è una sostituzione drop-in del servizio storico `~/kai-ecosystem/scripts/router.py`, che ha propri caricamento Groq, logica di routing e lifecycle backend. La cattura del 30 novembre descrive ancora il servizio storico e il provider Goose con `requires_auth=false`, wrapper che impostano `KAI_ROUTER_KEY=local`. Non sono state modificate configurazioni, file o processi su Termux. Prima di scegliere la migrazione occorre un audit live read-only del router storico, del wrapper di avvio e del provider XDG effettivamente caricato.
