# Router Goose

<badge color="success">Composizione mantenuta implementata</badge>

**Stato:** l'applicazione HTTP, il dispatcher request-level, i client provider e il supervisor generico sono implementati e testati in CI. Non esiste ancora una configurazione di processo specifica per il dispositivo e non è stata effettuata una promozione su Termux.

## Moduli

| Modulo | Responsabilità |
|---|---|
| `application.py` | Composizione esplicita di server, dispatcher, provider e supervisor; costruisce ma non avvia |
| `http.py` | API Chat Completions, /status, /v1/models, parsing e limiti HTTP |
| `dispatcher.py` | Orchestrazione request-level, routing, prompt e fallback |
| `routing.py` | Planner puro per route agentiche, cloud, utility, sticky e classifier |
| `classifier.py` | Client d1 systemone, endpoint loopback e validazione confidence |
| `providers.py` | Trasporti OpenAI-compatible locali/Groq, TPM budget e retry 429 |
| `processes.py` | Supervisor argv/shell=False, readiness e lifecycle dei soli processi posseduti |
| `policy.py` | Allowlist fail-closed e rilevamento euristico dei comandi distruttivi |
| `approvals.py` | Challenge monouso legate al comando esatto e alla conversazione |
| `request.py` | Parsing JSON bounded e validazione minima Chat Completions |
| `responses.py` | Validazione e guardia delle risposte JSON non-streaming |
| `sse.py` | Ispezione SSE completa con ricostruzione dei tool-call frammentati |

Tutto il codice usa la standard library Python. I trasporti provider effettuano rete solo quando invocati; il supervisor avvia processi solo quando configurato e invocato; `build_application()` non avvia automaticamente server o modelli.

## Confini e limitazioni

- **Nessun ProcessSpec Termux pronto:** comandi argv, path modelli, ambiente GPU/CPU, log e timeout devono essere derivati dagli script correnti e verificati. Gli script storici con `pkill -f` non vengono riutilizzati.
- **Nessun deploy:** il router mantenuto non è collegato ai processi attivi del telefono e non sostituisce il router live.
- **Bind:** loopback soltanto; non è implementata autenticazione locale. Non esporre l'endpoint su interfacce remote.
- **Processi:** il supervisor termina solo i processi creati da lui e conosciuti tramite ProcessSpec. Se un altro backend noto è attivo ma non posseduto, rifiuta l'avvio; non uccide processi preesistenti.
- **Approvazioni:** il registro è in memoria e monouso, ma il token non è ancora trasportato attraverso un flusso di conferma Goose fidato.
- **Sicurezza shell:** il rilevamento distruttivo è euristico, non è un parser completo né una sandbox.
- **Streaming:** lo stream SSE è bufferizzato fino a 8 MiB prima di essere rilasciato; questo protegge l'ispezione dei tool call ma aumenta il time-to-first-token.
- **Groq:** TPM budget 8.000 e retry 429 sono approssimazioni configurabili; non sono stati verificati con un account live.
- **Logging:** l'access log HTTP è disabilitato, ma retention e redazione dei log del provider/processi devono essere configurate prima del deploy.
- **Goose:** il provider attivo dichiara OpenAI Chat Completions ma non specifica `supports_streaming`; il comportamento effettivo della versione installata va verificato.

## Test

Dalla root:

```bash
python -m unittest discover -s tests/router -p "test_*.py" -v
```

La suite usa fixture sintetiche e un singolo server HTTP effimero su loopback. Non contatta servizi esterni, non avvia modelli e non modifica Termux.
