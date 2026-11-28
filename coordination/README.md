# Termoose Agent Bridge (TAB)

TAB coordina incarichi asincroni tra ChatGPT e Goose usando il repository Git come coda persistente, registro degli stati e canale di report.

**Configurazione adottata:** autonomia `supervised`; pubblicazione tramite branch e Pull Request.  
**Stato:** specifica V1-A; worker non implementato, non installato e non operativo.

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
