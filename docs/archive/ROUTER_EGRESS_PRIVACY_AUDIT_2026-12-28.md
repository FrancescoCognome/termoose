# Audit del router: egress remoto e protezione PII — 28 dicembre 2026

**Stato:** audit sorgente read-only; nessuna modifica runtime, installazione o attivazione.  
**Repository:** `FrancescoCognome/termoose`  
**Baseline esaminata:** `main` a `b9bdaa64541ed20e69ba10d0878e7e2dcd15f31e`.

## Sintesi

Il router mantenuto non applica attualmente Rizzo-PII né un altro filtro PII prima dell'invio a un provider remoto. Il cloud dispatch, quando abilitato e selezionato, inoltra il payload della conversazione dopo aver sostituito il system prompt e filtrato le definizioni degli strumenti; non pseudonimizza i messaggi, le risposte degli strumenti o gli argomenti delle tool call.

Il cloud è disabilitato per default nell'entry point: per abilitarlo servono `KAI_CLOUD` esplicito e `GROQ_API_KEY`. Questo riduce l'esposizione accidentale, ma non costituisce un controllo PII quando il cloud è attivo.

## Perimetro e metodo

Ispezione statica read-only di:

- `apps/router/{serve,application,dispatcher,providers,classifier,request,routing,policy,http,processes,termux_specs,responses,sse}.py`;
- test `tests/router/test_{serve,application,dispatcher,providers,http}.py`;
- documentazione corrente e audit storico Rizzo-PII.

Non sono stati avviati processi, interrogati endpoint del telefono, letti log runtime, usati token o inviati payload a provider. I test CI non sono stati eseguiti da questo audit; le osservazioni seguenti descrivono il codice della baseline indicata, non certificano il runtime Termux.

## Flusso dati osservato

1. L'HTTP adapter autentica le richieste API con Bearer, limita il body e valida la struttura minima. La validazione conserva intenzionalmente i campi JSON non riconosciuti.
2. Il dispatcher sceglie una route. Il percorso cloud è selezionato per richieste agentiche che includono `subagent__execute_task`, quando il cloud è abilitato.
3. Il percorso cloud copia l'intero payload, sostituisce il modello, filtra le definizioni degli strumenti con una allowlist, rimuove i soli messaggi `system` e inserisce il system prompt del coordinatore.
4. Il client provider serializza il payload risultante e lo invia via HTTPS al completions endpoint configurato, aggiungendo il Bearer token. Il dispatcher Groq può ripetere la stessa richiesta in caso di HTTP 429.
5. La risposta passa attraverso controlli di formato e la guardia sui comandi distruttivi nelle tool call. Questi controlli non sono un filtro PII e non ripristinano placeholder.

## Risultati

### R1 — Nessun gate PII sul percorso cloud

**Evidenza:** `RouterDispatcher._prepare_cloud()` modifica modello, tool definitions e system prompt, ma non trasforma il contenuto dei messaggi. `OpenAIChatClient.complete()` invia il payload ricevuto senza uno stage di pseudonimizzazione.

Restano quindi inoltrabili:
- contenuto dei messaggi utente e assistant;
- messaggi developer e tool, inclusi risultati di strumenti;
- cronologia `tool_calls` e relativi argomenti;
- parti testuali dei contenuti multimodali supportati dal payload;
- campi top-level aggiuntivi conservati dalla validazione.

La allowlist degli strumenti limita le definizioni offerte al modello remoto; non ripulisce la cronologia già presente nei messaggi.

**Esito:** gap PII pre-egress confermato a livello sorgente. Nessuna protezione end-to-end è dimostrata.

### R2 — Campi non riconosciuti conservati e inoltrati

**Evidenza:** `validate_chat_completion_request()` dichiara di preservare i campi sconosciuti; `_prepare_cloud()` parte da una copia profonda dell'intero payload. Non esiste un allowlist dei soli campi top-level da inoltrare al provider.

**Rischio:** metadati o campi aggiuntivi possono raggiungere il provider anche se non sono necessari al completamento. Questo va trattato nel contratto egress insieme alla sanitizzazione dei messaggi.

### R3 — Endpoint delle route locali configurabili come HTTPS remoto

**Evidenza:** i valori predefiniti di `local_endpoints` sono loopback. Tuttavia, `validate_chat_endpoint()` accetta qualsiasi host HTTPS e `RouterRuntimeConfig` verifica le chiavi della mappa, non che gli endpoint denominati locali siano loopback. La configurazione dell'entry point corrente non espone questi endpoint via variabili d'ambiente, ma il costruttore applicativo consente la configurazione programmatica.

**Rischio residuo:** una configurazione errata potrebbe trasformare una route nominalmente locale in un ulteriore invio remoto senza un gate PII. Prima del deployment va imposto il vincolo loopback per le route locali, oppure ogni destinazione non-loopback deve passare dallo stesso gate egress.

Il client d1 è invece più restrittivo: valida un endpoint HTTP loopback e invia al classificatore locale al massimo 600 caratteri del testo.

### R4 — Logging del router e logging dei backend

**Controlli osservati:** l'HTTP handler disabilita gli access log standard; l'entry point stampa soltanto indirizzo, porta e stato cloud; gli errori del dispatcher non restituiscono le stringhe delle eccezioni al client.

**Limite:** il process supervisor può redirigere stdout/stderr dei processi gestiti verso un `ProcessSpec.log_path`; le specifiche Termux per Agenda e Coding configurano file di log. Questo audit non ha letto i log runtime né verificato se i backend vi scrivano prompt o contenuti. La protezione dei log non può quindi essere dichiarata completa.

### R5 — Dati usati dal classificatore e cache in memoria

Il classificatore d1 riceve localmente fino a 600 caratteri del testo dell'ultimo messaggio utente. Per la classificazione dell'intento dei subtask, il dispatcher conserva in una cache in memoria una chiave derivata dai primi 300 caratteri. Non è stata individuata una persistenza su disco in questo percorso. È una forma di conservazione locale da includere nella policy privacy, ma non è un invio remoto nel default loopback verificato dal codice.

### R6 — Nessuna reidratazione PII nella risposta

Le guardie JSON/SSE controllano struttura e comandi distruttivi nelle tool call. Non verificano placeholder PII, non limitano la reidratazione ai token della richiesta e non implementano il restore locale. Il contratto prepare/restore del microservizio standalone non risulta collegato al dispatcher mantenuto.

## Test esistenti e copertura mancante

I test correnti verificano, tra l'altro:
- cloud disabilitato per default e necessità di abilitazione esplicita e credenziale;
- allowlist delle definizioni degli strumenti e serializzazione delle richieste cloud;
- trasporto Bearer, limiti dimensionali e retry HTTP 429;
- soppressione delle eccezioni grezze e guardie sulle risposte JSON/SSE.

Non risultano test che dimostrino:
- rimozione o pseudonimizzazione PII prima dell'egress;
- copertura di messaggi tool, argomenti, cronologia e campi top-level aggiuntivi;
- fail-closed con detector assente, timeout, output invalido o placeholder corrotti;
- assenza di valori originali nei log dei backend;
- restore locale vincolato alla mappatura della singola richiesta.

## Rizzo-PII: stato e provenienza

La decisione architetturale registrata è l'opzione A: microservizio Python separato. Le conversazioni storiche riportano test standalone e un E2E sintetico prepare/restore superati; ciò non prova installazione attuale o integrazione nel router.

Il codice mantenuto sotto `apps/` non contiene un servizio/adattatore Rizzo-PII collegato al dispatcher. L'artefatto Library `Testo incollato.txt` disponibile in questa sessione contiene il benchmark sintetico contrastivo e il `phone_detector.py` completo, ma soltanto le prime 145 righe di `pii_detector.py`; non contiene il detector completo né lo pseudonimizzatore. L'audit storico segnala inoltre che lo scoring del benchmark tratta i casi `BOUNDARY` fuori da TP/FP e non conta le predizioni con label errata come FP: la precisione può risultare ottimistica. Non è presente l'output del benchmark. La documentazione storica cita un export Termux v3 con la famiglia sorgente completa, ma quell'archivio e il checkpoint ONNX non sono stati riaperti né verificati in questo audit. Hash, presenza attuale e provenienza del checkpoint restano quindi **UNVERIFIED**. Dettagli sullo scoring e sulle fonti parziali: [audit PII del 27 novembre](PII_PIPELINE_AUDIT_2026-11-27.md).

## Prossimi gate proposti

1. Recuperare la sorgente completa e il relativo manifest da una fonte disponibile, in sola lettura; verificare hash, dipendenze, tokenizer e checkpoint senza installare nulla.
2. Correggere e ripetere lo scoring su fixture sintetiche italiane, misurando precision, recall, F1 e correttezza degli offset per categoria.
3. Definire un contratto versionato prepare/restore con mappatura opaca confinata alla richiesta e non serializzabile verso il provider.
4. Introdurre un unico gate prima di ogni destinazione non-loopback: payload allowlisted, copertura di messaggi/tool/argomenti/metadati e blocco esplicito se il detector non è disponibile o il risultato è invalido.
5. Rendere obbligatorio il loopback per le route locali e verificare separatamente tutti i log dei backend.
6. Aggiungere test sintetici per fail-closed, retry, streaming, tool call, output frammentati, placeholder alterati, collisioni tra richieste e assenza di dati originali nei log.
7. Solo dopo review, CI sull'exact head e prova E2E sintetica autorizzata, valutare un deployment separato. Nessuna attivazione è implicita.

## Conclusione

**Audit sorgente: COMPLETATO. Integrazione Rizzo-PII: NON IMPLEMENTATA. Protezione egress: NON VERIFICATA e attualmente assente nel percorso cloud del codice mantenuto.**

Il passo autonomo sicuro successivo è recuperare e verificare gli artefatti sorgente completi. Non è giustificato implementare un adapter basandosi sul solo estratto disponibile o dichiarare protetto il router. Nessuna modifica runtime o invio di dati reali è stato eseguito.
