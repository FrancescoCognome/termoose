# Knowledge Base e autosufficienza

## Priorità

La prima knowledge base deve riguardare l'ecosistema stesso: architettura, componenti, script, modelli, configurazioni, dipendenze, porte, log, errori, benchmark, decisioni e procedure. La conoscenza personale viene dopo, con separazione di permessi e policy.

## Tre funzioni

### RAG
Recupera documenti, note, decisioni, log e procedure tramite ricerca lessicale/semantica. Deve restituire fonti e riferimenti verificabili.

### Agentic File Search
Indaga attivamente il filesystem: trova file, segue riferimenti, legge script, confronta versioni, individua dipendenze e ricostruisce flussi. Non deve inviare tutto il filesystem al modello.

Possibile base deterministica: `fd`, `ripgrep`, `tree`; parser e indice dei simboli; SQLite FTS per percorsi/simboli/contenuti; ricerca semantica; LLM che decide ricerche successive e interpreta risultati progressivi.

### LLM-Wiki
Conoscenza strutturata di componenti, relazioni, decisioni, procedure e lezioni apprese. SiYuan è candidato come interfaccia/wiki Android; Graphify come supporto alle relazioni. Da benchmarkare.

## Architettura RAG candidata

La proposta del 26 novembre è local-first: Embedding Gemma 2 per generazione embedding locale; SQLite per metadati e persistenza; FTS5 per ricerca lessicale; sqlite-vec come candidato da verificare; MongoDB Atlas come backend remoto opzionale per Vector Search, Atlas Search e fusione RRF. Atlas non deve diventare l'unico proprietario della knowledge base e gli originali restano nelle loro fonti.

Il disegno, i gate e le decisioni ancora aperte sono in [RAG_ARCHITECTURE_DECISION_2026-11-26.md](RAG_ARCHITECTURE_DECISION_2026-11-26.md). È una proposta, non un sistema implementato.

## Piattaforme candidate

- MongoDB Atlas: candidato per storage/RAG remoto, già usato in passato per LibreChat ma non obbligatorio.
- SiYuan: candidato per knowledge base navigabile.
- Graphify: candidato per estrazione/visualizzazione relazioni.
- Mirage: candidato per unificare le conoscenze di Goose e Kai.
- Ricerca locale/offline: da mantenere utile anche senza rete.

Nessuna integrazione è operativa solo perché compare nel piano.

## Ciclo di autosviluppo

```text
Errore
  -> raccolta log e contesto
  -> Agentic File Search
  -> recupero RAG / decisioni precedenti
  -> diagnosi
  -> patch circoscritta
  -> test + rollback se necessario
  -> formalizzazione in script/test/procedura
  -> aggiornamento wiki e decision log
```

Router e componenti di sicurezza non devono modificare se stessi senza test isolati, backup e rollback.