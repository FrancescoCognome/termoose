# TAB provider session broker — provider OpenAI-compatible per singola esecuzione

**Data:** 7 dicembre 2026  
**Codice:** `coordination/worker/provider_broker.py`  
**Test:** `tests/coordination/test_provider_broker.py`

## Scopo

Il broker permette a Goose di usare un provider OpenAI-compatible locale senza ricevere la credenziale condivisa del router. La credenziale upstream resta in memoria nel processo TAB; Goose riceve soltanto un token casuale, limitato alla vita del broker e accettato esclusivamente su un listener loopback con porta effimera.

Il modulo non legge file, variabili d'ambiente o configurazioni personali. Il chiamante deve passare `upstream_token` da una fonte fidata e indipendente. Se tale fonte non è disponibile, il broker non può essere avviato.

## Flusso

1. Il chiamante fornisce URL upstream loopback, token upstream e ID modello fissi.
2. Il broker genera un token di sessione casuale e avvia un listener solo su `127.0.0.1` e porta effimera.
3. Goose riceve `GOOSE_PROVIDER=tab_session_broker`, `GOOSE_MODEL` e `TAB_PROVIDER_SESSION_TOKEN`; non riceve il token upstream.
4. Il broker accetta soltanto `GET /v1/models` e `POST /v1/chat/completions`, autenticati con il token di sessione.
5. Le richieste chat devono usare l'ID modello configurato e non possono attivare streaming. Il broker inoltra soltanto il path fisso al router locale, aggiungendo l'header bearer upstream.
6. Il broker rifiuta redirect, destinazioni non loopback, path diversi, body troppo grandi e risposte non JSON o oltre il limite.
7. Alla chiusura, il listener viene arrestato e i riferimenti agli oggetti token vengono rilasciati. Le stringhe Python sono immutabili: questo non garantisce la sovrascrittura o la zeroizzazione sicura delle copie eventualmente presenti in memoria.

## Limiti

- Upstream ammesso: solo `http://127.0.0.1:<porta>`, senza path, query, fragment o userinfo. Nessun DNS o accesso a host esterni.
- Token upstream: almeno 32 caratteri ASCII non whitespace, coerente con il requisito del router mantenuto. Il modulo non lo recupera da `auth.env`, `secrets.yaml`, keyring o variabili di processo.
- Token sessione: generato per istanza, consegnato a Goose come `TAB_PROVIDER_SESSION_TOKEN` e non persistito.
- Body richiesta: massimo 1 MiB. Risposta: massimo 10 MiB. Timeout upstream: 1–300 secondi.
- Streaming SSE non supportato; il provider dichiara `supports_streaming: false`.
- Errori upstream e redirect sono sostituiti da errori generici; header e diagnostica upstream non vengono inoltrati.

## Limiti di sicurezza

Il listener è loopback-only, ma il processo opera nello stesso UID Termux. Il token di sessione può essere accessibile a processi locali con lo stesso UID; è effimero e non conferisce accesso diretto al token upstream. Il broker non è una sandbox OS e non impedisce a un processo same-UID compromesso di accedere ad altre risorse.

Il broker non risolve da solo la provenienza del token upstream. L'executor non deve leggere `KAI_ROUTER_KEY`, `auth.env`, `secrets.yaml` o configurazioni personali. Prima dell'integrazione serve un meccanismo fidato per passare il token in memoria al processo TAB, oppure un provider locale che non richieda credenziali condivise. Senza tale fonte il broker deve restare non avviabile.

## Integrazione trusted del provider e MCP workspace — PR #129

La PR stacked #129 integra il broker nell'executor e nel launcher in-process del `RouterApplication`: il launcher recupera la credenziale tramite il provider già mantenuto dal router e la passa come argomento Python al percorso TAB. TAB non legge `KAI_ROUTER_KEY`, `auth.env` o `secrets.yaml`; il token upstream non viene inserito in argv, environment, prompt, file di configurazione o receipt. Goose riceve soltanto `TAB_PROVIDER_SESSION_TOKEN` e un provider JSON temporaneo privo di segreti.

Il profilo temporaneo registra anche il solo MCP workspace STDIO, con `available_tools` limitati ai cinque strumenti filesystem. Developer, Extension Manager e le altre estensioni di piattaforma restano disabilitate. Le allowlist vengono derivate da LocalPolicy e dallo scope del task.

Il launcher è un'API in-process non esposta via HTTP e controlla il gate prima di leggere la credenziale. L'integrazione non apre `GOOSE_EXECUTION_GATE_PASSED`; non avvia Goose finché il gate e l'autorizzazione one-shot non sono separatamente superati.

## Stato

Codice e test repository-side nella PR stacked #129. Non è stato avviato router o Goose sul dispositivo, non sono state eseguite richieste provider live e non è stata modificata la configurazione Termux.

## Test

`tests/coordination/test_provider_broker.py` usa un router fittizio loopback e credenziali sintetiche per verificare inoltro, token di sessione, assenza del token upstream nell'ambiente Goose, allowlist path, modello fisso, streaming disabilitato, limiti body, blocco redirect e sanitizzazione errori.


## Provider-backed smoke — PR #130

Il comando `coordination.worker.provider_smoke` costruisce in-process una RouterApplication temporanea su IPv4 loopback e porta effimera, cloud disabilitato. Il callback credenziale viene consultato solo dopo il gate d'invocazione e fornisce la stessa chiave `KAI_ROUTER_KEY` usata dall'HTTP router. La chiave viene passata direttamente al broker come argomento Python; non è inclusa in argv o nell'ambiente Goose. Il broker crea un token di sessione distinto, che è l'unico segreto provider presente nell'ambiente del processo Goose.

La prova usa un solo prompt fisso, un turno e un marker di risposta. Il profilo temporaneo disabilita tutte le estensioni e non espone strumenti a Goose; il prompt vieta comunque qualsiasi azione o uso di strumenti. L'upstream è il router temporaneo mantenuto dal repository, che usa il backend locale chat configurato (default `127.0.0.1:8087`) e il classifier locale (default `127.0.0.1:8083`). Cloud è disabilitato, non sono previsti retry, task Git, inbox, claim o accesso alla workspace del progetto. Il comando richiede entrambi i flag one-shot e l'esecuzione sul primary Android user.

Il comando non modifica il servizio Kai Router già in esecuzione: crea un'applicazione router temporanea con la stessa composizione/configurazione predefinita e la stessa credenziale iniettata dal processo Termux, su porta casuale. Il backend locale deve già essere raggiungibile. Un errore non autorizza retry; la receipt non contiene chiavi. Il gate task resta chiuso.

## Correzione di provenienza credenziale e profilo smoke — 8 dicembre 2026

La lettura del codice effettivo `coordination/worker/provider_smoke.py` precisa il flusso descritto sopra: `main()` imposta `environ = os.environ` e il callback trusted invoca `_required_auth_token(environ)`. La credenziale è quindi recuperata dall'ambiente del processo che lancia il comando smoke; il comando avvia una RouterApplication temporanea e **non** si collega al processo storico `router.py` già in esecuzione, né può ereditare automaticamente l'ambiente di quel processo.

Il preflight Termux dell'8 dicembre ha riportato `KAI_ROUTER_KEY` assente nella shell. La sorgente della credenziale del router storico non è ancora stata identificata in modo sufficiente a trasferirla in sicurezza al broker. Di conseguenza il comando non è pronto per l'invocazione sul dispositivo: non chiedere di esportare o incollare la chiave e non effettuare lo smoke finché il launcher trusted non è stato corretto e verificato.

**Chiarimento strumenti:** il provider-backed smoke #130 disabilita le estensioni Goose e non espone strumenti; non avvia il server MCP workspace. MCP appartiene all'integrazione task #129, non a questa prova provider-only. La descrizione della PR deve essere coerente con questo comportamento effettivo.

L'autorizzazione one-shot resta inutilizzata; nessun retry è consentito dopo un'eventuale invocazione Goose senza una nuova autorizzazione. Il gate di esecuzione task resta chiuso.

