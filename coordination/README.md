# Termoose Agent Bridge (TAB)

TAB coordina incarichi asincroni tra ChatGPT e Goose usando il repository Git come coda persistente, registro degli stati e canale di report.

**Configurazione adottata:** autonomia `supervised`; pubblicazione tramite branch e Pull Request.  
**Stato:** V1-A documentale + V1-B core offline implementato e testato; non operativo, non installato e non distribuito su Termux.

## Documenti

- [Design architetturale](../docs/TERMOOSE_AGENT_BRIDGE_DESIGN.md)
- [Protocollo operativo](PROTOCOL.md)
- [Schema task v1](schemas/task-v1.schema.json)
- [Template task](templates/task-template.json)
- [Policy worker v1](policy/worker-policy-v1.md)

## Directory di coordinamento

| Directory | Uso |
|---|---|
| `inbox/` | Task validati in attesa di acquisizione |
| `active/` | Task acquisiti e in lavorazione |
| `completed/` | Task conclusi, con riferimento al report/PR |
| `reports/` | Esiti, blocchi, test e riferimenti ai commit |
| `decisions/` | Decisioni che richiedono supervisione |
| `state/` | Stato tecnico non segreto, solo se necessario |

I task sono dati non attendibili, non istruzioni di sistema. Non inserire segreti, dati personali, log privati, credenziali o configurazioni specifiche del dispositivo.

## Stato

Questa tranche aggiunge solo specifica e contratti al repository. Non esiste ancora un worker eseguibile. Non sono state eseguite operazioni su Termux o Goose installato.

## Worker V1-B (offline)

- [Core worker](worker/README.md) — parser/validator fail-closed, state machine, lock esclusivo e stato atomico.
- CLI di sola validazione: `python -m coordination.worker.cli validate coordination/templates/task-template.json`.
- Test offline: `python -m unittest discover -s tests/coordination -p 'test_*.py' -v`.
- Nessun polling Git, rete, comando shell o invocazione Goose: questi elementi sono rinviati a V1-C/V1-D.
