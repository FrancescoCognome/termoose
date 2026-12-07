# Evidenza synthetic smoke Goose su Termux — 7 dicembre 2026

## Esito

Il supervisore ha autorizzato una sola esecuzione del comando `coordination.worker.goose_synthetic_smoke` sulla head della PR #125:

`f037124555822b59598aed84946e3d575c47e35b`

Il controllo preliminare sul dispositivo ha confermato:
- binario staged Goose v1.60.2 eseguibile;
- SHA-256 `2b55d8166292bdb5ffa2f389f9e6e2fc4d9fde903892ade060088906aad71761`, corrispondente al pin del codice;
- bundle CA Termux `$PREFIX/etc/tls/cert.pem` presente e leggibile.

Output JSON restituito dal comando:

```json
{
  "elapsed_ms": 595,
  "execution_gate_opened": false,
  "exit_code": 0,
  "goose_version": "1.60.2",
  "output_bytes": 209,
  "provider": "openai-compatible-loopback",
  "requests_received": 1,
  "response_marker": "TERMoose synthetic smoke passed.",
  "status": "passed",
  "task_fetched_or_executed": false
}
```

## Interpretazione e limiti

La prova conferma che il binario Goose staged v1.60.2 è stato avviato e ha completato un singolo scambio con il responder OpenAI-compatible temporaneo su loopback, restituendo il marker fisso atteso. Il processo è terminato con exit code 0 in 595 ms.

La prova **non** ha recuperato o eseguito task TAB; il risultato riporta esplicitamente `task_fetched_or_executed: false` e `execution_gate_opened: false`. Non sono stati creati claim né pubblicati commit o PR da questo smoke.

Questo è un test funzionale limitato dell'invocazione Goose e del trasporto locale. Non dimostra isolamento OS, sandbox, sicurezza generale del processo o idoneità all'esecuzione di task reali. Il processo opera con lo stesso UID del Termux principale e il rischio same-UID resta presente.

## Stato successivo

- La singola esecuzione autorizzata è conclusa con esito `passed`.
- Nessun retry è previsto o autorizzato.
- `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato: l'esecuzione dei task TAB rimane hard-disabled.
- Nessun task reale, polling esecutivo, recovery mutativo, cleanup, takeover, pubblicazione, deployment o modifica runtime è autorizzato da questa evidenza.
- Ogni fase ulteriore richiede una review e un'autorizzazione separata.

