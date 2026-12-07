# TAB V1-B — worker core offline

**Stato:** implementazione locale/offline per test e revisione; non è un worker operativo e non va installata su Termux.

## Perimetro

Questa tranche implementa soltanto parsing JSON UTF-8 con rifiuto di chiavi duplicate e limite 64 KiB, validazione fail-closed del contratto task v1 e dei path relativi, state machine esplicita, lock locale esclusivo senza recupero automatico dei lock esistenti, persistenza atomica di stato locale non segreto e CLI di sola validazione.

Non contiene Git adapter, polling, rete, invocazione Goose, shell runner, deployment o accesso a Termux. FakeGoose esiste soltanto come test double nelle fixture e non è collegato alla CLI.

## Esecuzione

Dalla root del repository:

    python -m coordination.worker.cli validate coordination/templates/task-template.json
    python -m unittest discover -s tests/coordination -p 'test_*.py' -v

La CLI dichiara esplicitamente execution=not-performed, network=not-used e goose=not-invoked. La suite viene eseguita anche dal workflow GitHub Actions di validazione. Un lock già presente blocca l'acquisizione; non tentare di cancellarlo automaticamente.

La suite CI usa lo stesso comando di test e valida anche la base documentale V1-A prima dei test del worker.

## Gate successivi

Git adapter (V1-C), Goose adapter (V1-D) e qualsiasi deployment (V1-E) restano fasi separate con review e autorizzazione esplicita.


**Gate V1-O/V1-V:** `git_cli publish` è disabilitato e il push adapter rifiuta branch con più commit rispetto alla base. La pubblicazione integrata con LocalPolicy e report verificato resta una tranche separata; non usare direttamente le primitive Python di basso livello.
