# Applicazioni

Questa directory ospita le applicazioni sviluppate direttamente per Segretar IA, ciascuna con entrypoint, configurazione, test e istruzioni di esercizio documentati.

- `router/`: adapter HTTP standard-library con guardie JSON/SSE, planner di routing puro e moduli di policy/approvazione/validazione request testati offline; composition root request-level implementata con d1, planner, policy e backend/cloud iniettati; sono presenti i trasporti OpenAI-compatible locali/Groq; il rate limiter Groq è implementato e il supervisor subprocess sicuro e il composition root sono disponibili; restano da configurare argv/ambiente/log per il dispositivo e verificare la readiness reale.
- `agenda/`: adapter Mindwtr/calendario Android. La sorgente recuperata è uno snapshot storico, non ancora promossa.

Non copiare qui gli snapshot senza confronto con il runtime e senza test di regressione. Vedere [struttura repository](../docs/REPOSITORY_STRUCTURE.md).
