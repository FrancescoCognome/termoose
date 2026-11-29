# TAB worker — V1-B core, V1-C Git adapter e V1-E planning

**Stato:** V1-B e V1-C sono componenti revisionabili; V1-E aggiunge una prima API di pianificazione con policy locale indipendente. Non è ancora un worker operativo e non va installato su Termux.

## Componenti

- V1-B: parsing JSON UTF-8 bounded, rifiuto chiavi duplicate, validazione task v1, state machine, lock esclusivo e stato atomico.
- V1-C: trasporto Git esplicito, fetch inbox, claim remoto esclusivo e pubblicazione branch/PR draft tramite CLI separata.
- V1-E (prima tranche): LocalPolicy immutabile, loader da file locale esterno al checkout con controlli ownership/permessi e parsing rigoroso, pianificazione deterministica e controllo congiunto degli scope locale/remoto. Vedi ORCHESTRATOR_V1E.md.

La policy è fornita dal chiamante locale fidato, non dal task né dal repository remoto. Il task può restringere allowlist e scope, mai ampliarli.

## Verifiche

Dalla root del repository:

    python -m coordination.worker.cli validate coordination/templates/task-template.json
    python -m unittest discover -s tests/coordination -p 'test_*.py' -v

La CLI V1-B dichiara execution=not-performed, network=not-used e goose=not-invoked. I test Git usano repository bare sintetici. La CI esegue l'intera suite di coordinamento.

## Limiti

V1-E non integra ancora intake Git, claim, workspace, runner, report o pubblicazione. Non esegue comandi, non avvia polling e non invoca Goose. Il Git adapter V1-C rimane una CLI separata. Il gate Goose e l'eventuale deployment Termux restano indipendenti e bloccati.
