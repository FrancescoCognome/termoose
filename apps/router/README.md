# Router Goose

**Stato:** nucleo iniziale di policy implementato; server HTTP e adapter non ancora migrati.

## Moduli presenti

- `policy.py`: filtro fail-closed delle tool definitions e rilevamento euristico di comandi distruttivi negli argomenti OpenAI-style. È puro, senza I/O e senza dipendenze esterne.

## Confini attuali

Il modulo non esegue comandi, non autentica chiamanti e non è una sandbox. Non è ancora collegato al server/router storico. Il chiamante dovrà applicare il filtro prima di inoltrare richieste e bloccare i tool call pericolosi sia nel percorso non-streaming sia nello streaming.

## Gaps da chiudere prima della promozione

- guardia distruttiva uniforme per JSON e SSE;
- consenso legato a comando, conversazione e singola esecuzione;
- autenticazione locale o altra difesa dal chiamante non autorizzato;
- limite massimo del body HTTP e validazione del payload;
- serializzazione esplicita dell'esecuzione cloud e lifecycle processi controllato;
- logging minimizzato, redazione e retention;
- adapter OpenAI Chat Completions compatibile con Goose, inclusi tool calls e streaming.

## Test

Esegui dalla root:

```bash
python -m unittest discover -s tests/router -p "test_*.py" -v
```

I test sono offline e usano esclusivamente input sintetici. Il router live e gli snapshot in `archive/` non vengono modificati.
