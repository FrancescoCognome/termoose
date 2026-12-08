# Diagnostica del provider-backed Goose smoke — 8 dicembre 2026

## Esito osservato

L'utente ha riportato:

```text
PROVIDER-BACKED GOOSE SMOKE ERROR: GooseExecutionError: provider-backed smoke did not produce exactly one completion request
```

Questo esito è distinto dal precedente arresto pre-invocazione dovuto al backend chat non pronto. Il messaggio viene sollevato dopo il ritorno di `_run_goose_process`: Goose è stato quindi invocato. Il tentativo one-shot autorizzato è consumato; non sono autorizzati retry o nuove invocazioni Goose senza una nuova conferma esplicita.

## Interpretazione del codice precedente

Il vecchio contatore `completion_requests` veniva incrementato soltanto dopo che una POST aveva superato autenticazione, controlli HTTP, parsing JSON, corrispondenza del modello, validazione di `messages` e rifiuto dello streaming. Il messaggio di errore non riportava il valore del contatore.

Di conseguenza, l'errore non distingueva:
- nessuna completion accettata (per esempio nessun contatto al broker oppure richiesta respinta);
- più di una completion accettata.

Non era quindi corretto attribuire l'errore a credenziali upstream, modello, streaming o backend senza ulteriori evidenze.

## Miglioramento diagnostico

Questa modifica aggiunge al broker soltanto contatori aggregati e categorie di rifiuto non sensibili:
- tentativi POST sul path chat previsto;
- richieste accettate;
- rifiuti per categoria (autenticazione, header, body, JSON, modello, streaming);
- POST verso altri path.

In caso di conteggio diverso da uno, l'executor include nella sola eccezione:
- exit code Goose e durata;
- snapshot dei contatori aggregati.

Non vengono registrati né esposti token, header, body, prompt, output del modello, contenuti upstream o valori di configurazione. Il broker continua a non fare log delle richieste. I contatori non sono una receipt di task e non aprono il gate di esecuzione.

## Limiti

- La modifica migliora la diagnosi per un'eventuale futura prova; non ricostruisce retroattivamente il conteggio del tentativo già terminato.
- Non è stato eseguito alcun nuovo smoke sul dispositivo.
- Non è stato eseguito alcun task TAB, claim, publish, merge o deployment.
- `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato.
- Una nuova invocazione Goose sul dispositivo richiede una nuova autorizzazione esplicita dell'utente.
- I test repository-side sono eseguiti tramite CI; il loro esito non equivale a una prova provider-backed live su Termux.
