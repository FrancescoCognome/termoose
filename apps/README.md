# Applicazioni

Questa directory ospita le applicazioni sviluppate direttamente per Termoose, ciascuna con entrypoint, configurazione, test e istruzioni di esercizio documentati.

- `router/`: adapter HTTP standard-library con guardie JSON/SSE, planner di routing puro e moduli di policy/approvazione/validazione request testati offline; client d1 locale e planner di routing sono implementati; il dispatcher Goose/backend, il lifecycle dei modelli e la composizione operativa non sono ancora implementati.
- `agenda/`: adapter Mindwtr/calendario Android. La sorgente recuperata è uno snapshot storico, non ancora promossa.

Non copiare qui gli snapshot senza confronto con il runtime e senza test di regressione. Vedere [struttura repository](../docs/REPOSITORY_STRUCTURE.md).
