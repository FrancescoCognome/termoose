# Diagnostica del provider-backed Goose smoke — 8 dicembre 2026

## Esito osservato

L'utente ha riportato:

```text
PROVIDER-BACKED GOOSE SMOKE ERROR: GooseExecutionError: provider-backed smoke did not produce exactly one completion request; goose_exit_code=1; goose_elapsed_ms=365; broker={"completion_attempts":0,"completion_rejections":{},"completion_requests":0,"other_post_routes":0}
```

Goose è stato invocato ed è terminato con exit code 1 dopo 365 ms. Il broker non ha osservato alcuna POST sul path chat: `completion_attempts=0`, `completion_requests=0`, `other_post_routes=0`; non risultano rifiuti (`completion_rejections={}`). La versione usata nel tentativo non contava le richieste GET: non possiamo escludere una GET di model discovery (`/v1/models`) o un'altra GET.

Questa evidenza localizza il fallimento prima della ricezione di una richiesta HTTP da parte del broker. Non identifica la causa interna dell'uscita di Goose. In particolare, non consente di attribuire il problema a credenziali upstream, modello, streaming, backend, configurazione o avvio del processo. Per determinare la causa servirebbero diagnostiche separate e non sensibili del processo Goose; non è autorizzato un nuovo tentativo.

## Interpretazione del codice precedente

Nel primo tentativo il messaggio di errore non esponeva il conteggio effettivo. Il vecchio contatore `completion_requests` veniva incrementato soltanto dopo che una POST aveva superato autenticazione, controlli HTTP, parsing JSON, corrispondenza del modello, validazione di `messages` e rifiuto dello streaming. Non era quindi possibile distinguere nessuna richiesta dal broker, una richiesta respinta o più richieste accettate.

## Miglioramento diagnostico

La modifica diagnostica aggiunge al broker soltanto contatori aggregati e categorie di rifiuto non sensibili:
- tentativi e richieste accettate per GET `/v1/models`;
- rifiuti del model-discovery GET per categoria;
- GET verso altri path;
- tentativi POST sul path chat previsto;
- richieste accettate;
- rifiuti per categoria (autenticazione, header, body, JSON, modello, streaming);
- POST verso altri path.

Il probe di readiness interno del broker (`/__tab_provider_ready__`) è escluso dai contatori, così i numeri descrivono soltanto richieste client e non il controllo di avvio locale.

In caso di conteggio diverso da uno, l'executor include nella sola eccezione exit code Goose, durata e snapshot dei contatori aggregati.

Non vengono registrati né esposti token, header, body, prompt, output del modello, contenuti upstream o valori di configurazione. Il broker continua a non fare log delle richieste. I contatori non sono una receipt di task e non aprono il gate di esecuzione.

## Limiti e stato operativo

- Il secondo tentativo autorizzato ha consumato l'autorizzazione one-shot. Nessun retry o nuova invocazione Goose è autorizzato senza una nuova conferma esplicita.
- Il risultato osservato prova soltanto che non è stata osservata alcuna POST nel broker; i GET non erano contati in quella versione, quindi non prova che Goose non abbia contattato il listener. Non prova perché Goose sia uscito.
- Non è stato eseguito alcun task TAB, claim, publish, merge o deployment.
- `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato.
- I test repository-side e la CI non equivalgono a una prova provider-backed live su Termux.
- Non sono state eseguite ulteriori modifiche al runtime Termux.
- Python non garantisce la zeroizzazione sicura delle stringhe in memoria; il limite resta applicabile al launcher/broker.


## Estensione diagnostica — model discovery GET

La tranche successiva aggiunge contatori aggregati per GET `/v1/models`, inclusi tentativi, richieste autorizzate e rifiuti, oltre a GET su altri path. Questo permette di distinguere un client che raggiunge il broker per la discovery del modello ma non invia la completion da un processo che non ha contattato affatto il listener. Il probe interno di readiness è escluso. I contatori restano minimizzati: non memorizzano path arbitrari, header, token, body o contenuti del modello.

Questa modifica è soltanto repository-side. Non autorizza né esegue un nuovo smoke; l'autorizzazione one-shot precedente resta consumata e non sono previsti retry automatici.


## Precisazione probatoria — contatori GET aggiunti successivamente

I contatori GET introdotti nella tranche successiva non sono disponibili per il tentativo già concluso e non possono essere usati per inferire se quel processo abbia richiesto `/v1/models`. Servono soltanto a rendere più informativa un'eventuale futura prova, che richiederà una nuova autorizzazione esplicita; non viene effettuato alcun retry automatico.
