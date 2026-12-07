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

## Stato

Implementazione e test repository-side soltanto. Non è ancora integrato in `goose_executor.py`, non scrive il profilo temporaneo Goose, non viene avviato sul dispositivo e non apre il gate task. Il router upstream non viene avviato o modificato.

## Test

`tests/coordination/test_provider_broker.py` usa un router fittizio loopback e credenziali sintetiche per verificare inoltro, token di sessione, assenza del token upstream nell'ambiente Goose, allowlist path, modello fisso, streaming disabilitato, limiti body, blocco redirect e sanitizzazione errori.
