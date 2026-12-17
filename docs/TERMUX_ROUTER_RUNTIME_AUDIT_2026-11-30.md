# Audit read-only del router Termux — 30 novembre 2026

## Ambito e metodo

Audit eseguito tramite output fornito dall'utente da un comando Python in sola lettura. Il comando ha letto sorgenti e configurazioni non sensibili, enumerato processi tramite `/proc` e verificato connessioni TCP su loopback. Non ha avviato o arrestato processi, modificato file, letto o stampato valori di segreti, né inviato richieste ai provider.

L'utente ha precisato che il telefono era stato riavviato prima dell'audit. Di conseguenza, lo stato dei processi e delle porte è una fotografia **post-riavvio** e non descrive il normale stato del router durante una sessione attiva.

## Evidenze raccolte

### Router storico

File: `~/kai-ecosystem/scripts/router.py`

- Dimensione osservata: 24.349 byte.
- Prefisso SHA-256 osservato: `7ae3ab12cb550558`.
- Server HTTP su `127.0.0.1:8080`.
- Route locali dichiarate: Agenda su 8090, Coding su 8086, Chat su 8087; il launcher Chat gestisce anche il proxy LFM su 8097.
- Classificatore d1 su 8083, avviato on-demand dal router tramite `llama-server`.
- Il router usa un lock per il lifecycle dei backend locali.
- Il codice storico usa `subprocess.Popen(..., shell=True)` per avviare d1 e `pkill -9 -f` per terminare processi corrispondenti ai pattern configurati. È un lifecycle diverso dal supervisor mantenuto, che possiede e termina soltanto i processi creati da esso.
- La chiave Groq viene cercata nell'ambiente e, in assenza, in una configurazione letta dal router. Nessun valore della chiave è stato mostrato dall'audit.
- Il cloud storico è attivo quando `KAI_CLOUD=1` e la chiave Groq è disponibile.

### Launcher storico

File: `~/kai-ecosystem/scripts/router-start.sh`

- Prefisso SHA-256 osservato: `8c6ffb225a7cd32d`.
- Esegue un tentativo di terminazione del router storico, attende un secondo e avvia `router.py` in background.
- Imposta `KAI_CLOUD=1` come valore predefinito se la variabile non è già definita.
- Dopo l'avvio interroga `/status` su localhost.
- L'audit non ha ispezionato Termux:Boot, shell startup files o altri meccanismi Android. Non è quindi possibile concludere se il launcher venga eseguito automaticamente al boot.

### Goose

Configurazione XDG: `~/goose-xdg/goose`.

Provider `kai_router`:

- endpoint `http://127.0.0.1:8080/v1/chat/completions`;
- `requires_auth=false`;
- `api_key_env=KAI_ROUTER_KEY`;
- modello `kai-router`, context limit dichiarato 16.384.

La configurazione Goose seleziona `GOOSE_PROVIDER=kai_router` e `GOOSE_MODEL=kai-router`. `GOOSE_ENABLE_ROUTER=false` riguarda il selettore interno degli strumenti Goose, non il Kai Router HTTP.

### Stato dopo il riavvio

Al momento dell'audit:

- nessun processo corrispondente a router, Goose, `llama-server` o `lfm25-proxy`;
- porte loopback 8080, 8083, 8086, 8087, 8090 e 8097 tutte chiuse.

Questo è coerente con la precisazione che il telefono era stato riavviato. Non è stato eseguito un test di avvio e non è stata verificata la persistenza dei servizi dopo un nuovo avvio del launcher.

## Confronto con il router mantenuto in Termoose

Il repository contiene ora Bearer authentication e l'entrypoint `python -m apps.router`:

- richiede `KAI_ROUTER_KEY` (almeno 32 caratteri ASCII senza spazi);
- protegge `/v1/models` e `/v1/chat/completions`; `/status` resta pubblico;
- disabilita il cloud per default; `KAI_CLOUD=1` richiede `GROQ_API_KEY`;
- rifiuta bind HTTP non loopback.

Queste caratteristiche **non sono attive sul dispositivo**: il provider Goose osservato non invia Bearer auth e il servizio storico non implementa il nuovo boundary autenticato.

L'entrypoint mantenuto non è ancora una sostituzione drop-in:

- `serve.py` costruisce `RouterRuntimeConfig` senza ProcessSpec, quindi il percorso standard non avvia i backend locali;
- il supervisor è opzionale e il composition root usa soltanto ProcessSpec esplicitamente forniti;
- `termux_specs.py` contiene soltanto le specifiche Agenda e Coding;
- Chat richiede il lifecycle coordinato di `llama-server` e proxy; d1 richiede un lifecycle dedicato. Entrambi sono esclusi dalle specifiche mantenute;
- il dispatcher può usare il classificatore d1 se disponibile, ma il percorso standard non avvia d1.

Non avviare il nuovo entrypoint sulla porta 8080 finché non è stata completata la parità funzionale e di lifecycle e non è stato predisposto un rollback.

## Decisioni operative e attività residue

1. Conservare il router storico come baseline di confronto; nessuna modifica runtime è stata eseguita.
2. Completare ProcessSpec e test lifecycle per d1 e per la coppia Chat + proxy, preservando il vincolo di un solo modello pesante alla volta.
3. Collegare le specifiche verificate al composition root/entrypoint mantenuto, senza uccidere processi non posseduti.
4. Completare i test di parità routing, tool calls, SSE, errori, timeout e fallback rispetto al router storico.
5. Preparare migrazione Goose a `requires_auth=true` e iniezione della stessa `KAI_ROUTER_KEY` nel router e in Goose, senza scriverla nel repository o nei log.
6. Rendere esplicita la decisione sul cloud: il nuovo router è opt-in; il launcher storico lo abilita per default.
7. Solo dopo review, backup e piano di rollback chiedere autorizzazione separata per modifiche e avvio su Termux.

## Termux:Boot e script legacy — verifica successiva

L'utente ha confermato che il pacchetto `com.termux.boot` è installato e che `~/.termux/boot` contiene:

- `adb-wireless`
- `start-ollama`
- `start-ollama.sh`
- `start_ai.sh`
- `watchdog.sh`

L'utente ha specificato che gli script shell presenti sono legacy e non più necessari. **Non devono essere usati come launcher, riutilizzati o presi come base per il nuovo avvio del router.** L'utente ha indicato che, al massimo, potranno essere rinominati. Nessun file è stato rinominato, modificato o eseguito: un'eventuale pulizia della directory Boot richiede un passaggio runtime separato, con backup e autorizzazione.

Dall'output disponibile, `watchdog.sh` avvia `~/kai_bridge/watchdog.sh`; non è stato letto il contenuto di tale script. Per `start_ai.sh` non sono state mostrate righe corrispondenti ai pattern di ricerca. Non è quindi possibile stabilire se quei componenti avviino indirettamente il router. L'autostart del router resta **non verificato**; i launcher legacy non vanno invocati per verificarlo.

## Limiti dell'evidenza

Questo audit non verifica la presenza o validità delle chiavi, la compatibilità reale dei modelli, il comportamento di Goose con streaming, il bootstrap automatico Android, il funzionamento live di Groq, né l'esecuzione di una richiesta end-to-end. Nessuna credenziale, file personale o contenuto dei log è stato acquisito nel repository.


## Wrapper Goose e credenziale router — output fornito successivamente

Un controllo read-only successivo ha mostrato che i quattro wrapper:

- `goose-local.sh`
- `goose-hybrid.sh`
- `goose-delegate.sh`
- `goose-auto.sh`

impostano tutti `KAI_ROUTER_KEY` inline nella riga che esegue `exec goose`. Il valore è stato redatto nell'output condiviso e non è stato acquisito. Il wrapper `goose-delegate.sh` usa Groq come provider principale ma seleziona `kai_router` per il subagente, quindi necessita della stessa credenziale.

Il file `kai_router.json` conferma `api_key_env=KAI_ROUTER_KEY` e `requires_auth=false`. Il launcher `router-start.sh` non carica un file credenziale condiviso prima di avviare il router storico.

Queste evidenze supportano la procedura progettata in [TERMUX_LEGACY_ROUTER_AUTH_MIGRATION.md](TERMUX_LEGACY_ROUTER_AUTH_MIGRATION.md): un solo file locale protetto condiviso da router e wrapper, provider Goose con `requires_auth=true` e verifica Bearer nel router storico. Il file locale suggerito è escluso da Git tramite le nuove regole `auth.env` in `.gitignore`.

**Nessuna modifica runtime è stata eseguita:** nessun token generato o memorizzato, nessun file Termux modificato, nessun processo avviato. Il valore della credenziale non è riportato nel repository.
