# Applicazioni

Questa directory ospita le applicazioni sviluppate direttamente per Termoose, ciascuna con entrypoint, configurazione, test e istruzioni di esercizio documentati.

- `router/`: adapter HTTP standard-library con guardie JSON/SSE e dispatcher iniettato, più moduli di policy/approvazione/validazione request testati offline; la logica di routing e il dispatcher Goose/backend non sono ancora implementati.
- `agenda/`: adapter Mindwtr/calendario Android. La sorgente recuperata è uno snapshot storico, non ancora promossa.

Non copiare qui gli snapshot senza confronto con il runtime e senza test di regressione. Vedere [struttura repository](../docs/REPOSITORY_STRUCTURE.md).
