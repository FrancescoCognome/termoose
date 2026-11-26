# Router Goose

**Stato:** moduli di policy e validazione iniziali implementati e testati offline; server HTTP e adapter Goose non ancora migrati.

## Moduli presenti

- `policy.py`: filtro fail-closed delle tool definitions e rilevamento euristico di comandi distruttivi.
- `approvals.py`: challenge monouso, a scadenza, legata all'hash esatto del comando e allo scope/conversazione. Non interpreta conferme in linguaggio naturale.
- `request.py`: lettura JSON con limite byte, Content-Length obbligatorio e validazione minima della richiesta Chat Completions; conserva i campi sconosciuti per compatibilità.
- `sse.py`: buffer e ispeziona uno stream SSE OpenAI-compatible completo, ricostruendo gli argomenti tool frammentati prima di inoltrarlo. Se rileva un comando distruttivo, sostituisce lo stream con una risposta di blocco.
- `responses.py`: valida la risposta JSON Chat Completions e rimuove i tool call distruttivi prima del rilascio.
- `http.py`: adapter HTTP standard-library con dispatcher iniettato, parsing bounded, endpoint models/status e applicazione delle guardie JSON/SSE.
- `routing.py`: planner puro che riproduce le regole osservate per richieste agentiche, delega cloud, utility, sticky window e routing classificato.
- `classifier.py`: client HTTP locale per d1-omni-600M, con payload systemone, timeout, cap risposta e validazione rigorosa di intent/confidence.
- `dispatcher.py`: composition root request-level che collega classifier, planner, dieta tool, prompt agenda/cloud e interfacce backend iniettate.
- `providers.py`: client OpenAI-compatible con limiti e timeout, manager per i tre backend locali storici e wrapper Groq con budget TPM; credenziali e avvio processi sono callback iniettate.
- `processes.py`: supervisor subprocess con argv (mai shell), readiness HTTP, avvio/stop dei soli processi posseduti e rifiuto fail-closed se un altro backend noto è attivo ma non gestito.
- `application.py`: composition root che costruisce server HTTP, dispatcher, provider, backend manager e supervisor da configurazione esplicita; non avvia il server finché il chiamante non invoca `serve_forever()`.

Tutti i moduli sono senza dipendenze esterne e non avviano processi o effettuano I/O di rete.

## Confini attuali

Il nuovo adapter HTTP è implementato come boundary con dispatcher iniettato, ma non contiene ancora il client d1, la selezione effettiva dei backend, il ciclo di vita dei processi o il client Groq. Il planner di routing è puro e richiede al chiamante un risultato classificatore già ottenuto; il client d1 e il planner sono ora composti da `RouterDispatcher`; i trasporti HTTP sono ora implementati; il callback di avvio/stop dei backend resta esterno e il rate limiter Groq TPM e i retry 429 sono ora portati in forma testabile; non sono ancora verificati contro un account live. Il registro approvazioni è in memoria e non è persistente; un futuro adapter fidato dovrà associare il token alla conferma esplicita dell'utente e consumarlo solo per la stessa conversazione e lo stesso comando. La policy distruttiva è euristica, non un parser completo della shell né una sandbox. La guardia SSE sacrifica il time-to-first-token: il body viene bufferizzato fino al completamento, con limite di 8 MiB, prima di essere rilasciato. L'adapter HTTP la applica al dispatcher iniettato, ma manca ancora il dispatcher operativo.

## Gaps da chiudere prima della promozione

- integrare i moduli nel relay HTTP e applicare la guardia sia a JSON sia a SSE;
- definire il trasporto sicuro della challenge di approvazione nel flusso Goose;
- autenticazione locale o altra difesa dal chiamante non autorizzato;
- serializzazione esplicita dell'esecuzione cloud e lifecycle processi controllato;
- logging minimizzato, redazione e retention;
- adapter OpenAI Chat Completions compatibile con Goose, inclusi tool calls e streaming.

## Test

Esegui dalla root:

```bash
python -m unittest discover -s tests/router -p "test_*.py" -v
```

I test sono offline e usano esclusivamente input sintetici. Il router live e gli snapshot in `archive/` non vengono modificati.
