# Router tests

La suite contiene due gruppi distinti:

- `test_router_baseline.py` importa la ricostruzione congelata del 22 novembre 2026 ed esercita funzioni pure con input sintetici.
- `test_policy.py` verifica allowlist fail-closed, intersezione route/intent e rilevamento euristico dei comandi distruttivi.
- `test_approvals.py` verifica challenge monouso, scadenza e vincolo su comando esatto e scope.
- `test_request.py` verifica Content-Length, limite body, parsing JSON e compatibilità di base con messaggi/tool Goose.
- `test_sse.py` verifica stream sicuri, tool call frammentati pericolosi, rifiuto di eventi malformati e cap dimensionale.
- `test_http.py` verifica il boundary dispatcher/HTTP, la rimozione dei tool call distruttivi, il pass-through degli errori upstream e la sanitizzazione degli errori interni.
- `test_routing.py` verifica le decisioni pure per classifier, richieste agentiche, delega cloud, utility e sticky window.
- `test_classifier.py` verifica il payload systemone, parsing risposta, confidence, timeout/errori, vincolo endpoint loopback e bypass dei proxy d'ambiente per il trasporto locale.
- `test_dispatcher.py` verifica composizione classifier/planner/backend, dieta tool, cloud allowlist, sticky state e fallback con dipendenze fake.
- `test_providers.py` verifica trasporto HTTP, header Bearer, errori 429, cap dimensionale, health check, backend manager, budget TPM e retry 429 con clock/opener simulati.
- `test_processes.py` verifica argv senza shell, readiness, stop dei soli processi posseduti, timeout e rifiuto di backend concorrenti non gestiti.
- `test_application.py` verifica la composizione server/dispatcher/provider e i vincoli di bind loopback senza avviare servizi.

La suite è offline rispetto a servizi esterni:
- un solo test (`test_http_integration.py`) avvia un server HTTP effimero su loopback e lo chiude a fine test;
- non lancia llama.cpp o alcun modello;
- non contatta Groq o Goose;
- non legge chiavi API o file personali di Termux;
- non modifica il router storico, l'archivio o il runtime del dispositivo.

I test della policy dimostrano il comportamento delle funzioni isolate, non la loro integrazione nel relay HTTP. In particolare non certificano ancora il blocco durante SSE né un flusso di consenso sicuro.

I gap noti sono registrati in [apps/router/README.md](../../apps/router/README.md).
