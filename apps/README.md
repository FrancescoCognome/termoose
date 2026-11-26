# Applicazioni

Questa directory ospita le applicazioni sviluppate direttamente per Termoose, ciascuna con entrypoint, configurazione, test e istruzioni di esercizio documentati.

- `router/`: adapter HTTP standard-library con guardie JSON/SSE, planner di routing puro e moduli di policy/approvazione/validazione request testati offline; composition root request-level implementata con d1, planner, policy e backend/cloud iniettati; mancano implementazioni concrete di trasporto Groq, backend locali e lifecycle dei processi.
- `agenda/`: adapter Mindwtr/calendario Android. La sorgente recuperata è uno snapshot storico, non ancora promossa.

Non copiare qui gli snapshot senza confronto con il runtime e senza test di regressione. Vedere [struttura repository](../docs/REPOSITORY_STRUCTURE.md).
