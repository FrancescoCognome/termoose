# Contratti interoperabili v1

**Stato:** proposta versionata, non ancora adottata da un runtime.  
**JSON Schema:** Draft 2020-12.  
**Versione iniziale:** `1.0`.

Questa prima serie stabilisce formati minimi per gli adapter Segretar IA. La presenza di uno schema nel repository non dimostra che router, Goose, agenda o TermSearch lo emettano o lo consumino già.

## Contratti

| Schema | Scopo | Confine di riferimento | Stato |
|---|---|---|---|
| `message-envelope-v1` | Metadati comuni request/response, message ID e correlation ID | Messaggi interni tra adapter Node/Python; il router espone oggi un'API OpenAI-compatible e non questo envelope | Proposta |
| `error-v1` | Codice, messaggio, retryability e dettagli strutturati | Normalizzazione degli errori del router/provider e degli adapter | Proposta |
| `tool-execution-result-v1` | Esito dell'esecuzione separato dalla verifica dell'effetto | Confine tool Goose/adapter; i tool storici includono shell, text editor e delega subagent, ma il loro output nativo non è ancora normalizzato da questo schema | Proposta |
| `model-provider-descriptor-v1` | Endpoint, modello, capacità e limiti non segreti | Solo provider che espongono OpenAI-compatible `/v1/chat/completions`; non descrive endpoint custom d1 | Proposta |

## Semantica

- `contract` identifica il tipo di messaggio; `contract_version` identifica la versione del relativo payload.
- `message_id` identifica il singolo messaggio; `correlation_id` collega request e response dello stesso flusso. Sono UUID distinti.
- `created_at` è RFC 3339 / JSON Schema `date-time`, con offset esplicito.
- `producer` è un identificatore tecnico, non un nome utente.
- Gli errori usano codici stabili in maiuscolo. `retryable` è un suggerimento tecnico, non un'autorizzazione automatica al retry. `retry_after_ms` è facoltativo.
- `status=succeeded` indica che il tool ha terminato senza errore di esecuzione; non implica che l'effetto sia verificato. La verifica è registrata separatamente.
- `failed`, `denied` e `timeout` richiedono un oggetto `error`. Un'operazione riuscita non deve includerlo.
- Il descrittore provider è solo configurazione pubblicabile: `api_key_env` contiene il nome della variabile, mai il segreto. Le capacità sono dichiarazioni da verificare con test, non inferenze dal nome del modello.

## Contratti TAB PR cluster — proposta mock/offline

La PR #216 è stata unita in `main` il 24 dicembre 2026 e ha aggiunto due schemi chiusi, ancora **PROPOSTI** e non adottati da un runtime:

- `tab-pr-cluster-request-v1`: identità repository (nome e ID numerico fissato)/PR/base/head e lista di operation ID richiesti.
- `tab-pr-cluster-receipt-v1`: esiti minimizzati per operation ID, con provenienza esplicitamente `self-reported`.

La request è input non attendibile, non un grant. L'inclusione di un operation ID, anche mutativo, non lo registra nel runtime e non autorizza alcuna operazione. `requested_at` e `reported_at` sono timestamp dichiarati dal mittente: non costituiscono prova temporale, scadenza del grant, freshness o protezione anti-replay. Non sono ammessi comandi, argv, script, path, URL, credenziali o campi di autorizzazione. La receipt non è attestazione crittografica del dispositivo: non dimostra che un'operazione sia stata eseguita e non deve contenere identificativi del device, percorsi locali, log grezzi o segreti. Lo stato dell'operazione e l'esito dell'audit sono distinti; `status=succeeded` con `audit_status=findings` resta un audit con finding.

Gli esempi validi/non validi e i test in `tests/coordination/test_tab_pr_cluster_contracts.py` sono mock/offline. Il consumer futuro dovrà verificare indipendentemente che request e receipt coincidano su request ID, repository e ID numerico, PR, base e head SHA; dovrà inoltre verificare che ogni outcome appartenga agli operation ID richiesti e che stato complessivo e stati individuali siano coerenti. JSON Schema da solo non esegue queste correlazioni. La validazione dello schema non apre grant, registry, dispatcher, publisher o capability runtime.

## Compatibilità e versionamento

1. Non cambiare il significato o il tipo di un campo esistente nella stessa versione major del contratto.
2. Aggiunte di campi opzionali possono essere compatibili per consumatori che ignorano i campi sconosciuti; gli schemi v1 attuali usano `additionalProperties: false`, quindi un'estensione richiede una nuova revisione dello schema e aggiornamento coordinato dei consumer.
3. Rimozioni, rinomina, cambio di tipo, restrizioni incompatibili o mutamenti semantici richiedono una nuova versione del contratto (ad esempio `v2`).
4. Il campo `contract_version` resta esplicito nel payload. La versione nel nome file/percorso rende possibile mantenere più major in parallelo.
5. Non generare classi Python/Node condivise per ora: ogni runtime valida JSON contro gli stessi schemi. La validazione lato producer non sostituisce quella lato consumer.
6. Durante una migrazione, mantenere adapter compatibili e test di contratto prima di rimuovere il formato precedente.

## Esempi e test

- Esempi validi: `packages/contracts/v1/examples/valid/`.
- Esempi non validi: `packages/contracts/v1/examples/invalid/`.
- `python scripts/validate_repo.py` verifica gli schemi e controlla che tutti gli esempi validi passino e quelli invalidi falliscano. I test usano solo dati sintetici e non richiedono device, rete o credenziali.

## Confini reali e questioni aperte

- **Router:** l'interfaccia storicamente testata è OpenAI-compatible. L'envelope è pensato per il futuro confine interno degli adapter, non modifica il wire format del router.
- **Goose:** sono documentati tool di shell, text editor e delega; manca ancora una cattura completa e versionata dei payload nativi di request/response. Prima di dichiarare l'adapter conforme serve una fixture reale sanitizzata o un test locale autorizzato.
- **Agenda:** lo snapshot storico è una CLI con output testuale e operazioni Mindwtr/Calendar. Non esiste ancora un adapter JSON mantenuto; il contratto tool-result è quindi un target, non una descrizione del comportamento attuale. I rischi statici elencati in `docs/AGENDA_REVIEW.md` restano bloccanti per la promozione.
- **Provider:** il catalogo storico contiene server OpenAI-compatible e un endpoint d1 custom. Il descrittore copre soltanto il primo gruppo; i campi capability devono essere confermati da test per ogni provider.
- **TermSearch:** resta un repository esterno. Le sue API HTTP/SSE non vengono ridefinite da questi schemi; un eventuale adapter Segretar IA dovrà avere test specifici.

## Criterio di adozione

Un contratto passa da proposta ad adottato solo quando almeno un adapter reale lo produce e un consumer indipendente lo valida, con test di compatibilità e documentazione del mapping. Fino ad allora gli schemi sono una base progettuale versionata.
