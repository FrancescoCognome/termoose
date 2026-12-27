# Baseline storica RAG local-first — proposta del 26 novembre 2026 [SUPERATA]

**Stato:** [SUPERATO] — proposta storica conservata per provenienza; la specifica corrente è [SECOND_BRAIN/RAG/ARCHITECTURE.md](../SECOND_BRAIN/RAG/ARCHITECTURE.md). Nessun componente RAG è dichiarato implementato o verificato.  
**Fonte:** conversazione «Creare un sistema RAG», 26-11-2026.

> **Nota di storicizzazione:** le scelte tecnologiche e i candidati riportati qui fotografano la discussione del 26 novembre. Non sono decisioni correnti né vincoli per il nuovo design. In particolare, il riferimento a Embedding Gemma 2 è superato. Per responsabilità, confini, pipeline e orientamenti aggiornati fare riferimento alla specifica RAG corrente.

## Obiettivo

Costruire un motore RAG per la knowledge base tecnica di Termoose, mantenendo la capacità di funzionare offline e la possibilità di usare un backend remoto senza vincolare il sistema a un singolo database.

Il RAG deve recuperare chunk con provenienza e riferimenti verificabili. Gli originali restano nelle loro fonti: il database conserva contenuti indicizzati, metadati, embedding e riferimenti.

## Architettura candidata

| Componente | Tecnologia | Ruolo | Stato |
|---|---|---|---|
| Ingestion | Python | Estrazione, pulizia, chunking, metadati e hash | Proposta |
| Embedding | Embedding Gemma 2 | Generazione locale dei vettori | Pianificato, non installato nella baseline |
| Persistenza locale | SQLite | Documenti/chunk, metadati e stato d'indicizzazione | Proposta |
| Full-text locale | SQLite FTS5 | Retrieval lessicale/BM25 | Proposta |
| Vector search locale | sqlite-vec | Retrieval semantico offline | Candidato, compatibilità da verificare |
| Vector search remoto | MongoDB Atlas Vector Search | Ricerca semantica remota | Opzionale |
| Full-text remoto | Atlas Search | Ricerca testuale remota | Opzionale |
| Fusione ranking | RRF / Atlas `$rankFusion` | Fusione dei risultati lessicali e vettoriali | Proposta |
| API | Python + FastAPI | Interfaccia del RAG Engine | Proposta |
| Ranking finale | RRF e reranker opzionale | Deduplicazione e riordino | Da benchmarkare |

## Backend intercambiabili

Il RAG Engine dovrebbe esporre interfacce indipendenti dal provider:
- `LocalVectorBackend`
- `LocalFullTextBackend`
- `AtlasVectorBackend`
- `AtlasFullTextBackend`

Il motore può selezionare percorso locale, remoto o ibrido in base a rete, privacy, disponibilità e natura della query. Atlas non deve diventare l'unico proprietario della knowledge base.

## Perché Atlas è opzionale

La conversazione ha valutato Atlas come compatibile con retrieval vettoriale e ibrido, inclusi filtri sui metadati e RRF. Il piano Free è stato considerato sufficiente per un prototipo, ma i limiti di storage (512 MB, secondo la documentazione consultata nella conversazione), risorse condivise, latenza e dipendenza dalla rete impediscono di assumerlo come backend obbligatorio.

I dati personali o le conversazioni private non devono essere caricati su Atlas senza una policy di selezione e privacy esplicita. Il servizio remoto conserva indici/chunk selezionati, non gli originali canonici.

## Decisioni non ancora prese

- Dataset iniziale e policy di inclusione/esclusione delle fonti.
- Chunking, overlap, deduplicazione e gestione delle revisioni.
- Modello embedding definitivo e dimensione vettoriale.
- Scelta e compatibilità di sqlite-vec su Termux.
- Schema delle collection Atlas e indici.
- Strategia offline/online e comportamento in assenza rete.
- Benchmark retrieval italiano, recall@k/NDCG, latenza, storage e RAM.
- Reranker: non assumere un modello definitivo.

## Gate prima dell'implementazione

1. Definire corpus sintetico e poi corpus tecnico selezionato con provenienza.
2. Misurare Embedding Gemma 2 e alternative sullo stesso corpus italiano.
3. Verificare sqlite-vec sul runtime target.
4. Implementare prima il backend SQLite offline e testarlo senza rete.
5. Aggiungere Atlas come adapter opzionale e confrontare i risultati sul medesimo dataset.
6. Verificare che ogni chunk restituito mantenga source ID, hash/revisione e locator verso l'originale.
7. Definire policy privacy e retention prima di sincronizzare documenti su Atlas.

**Conclusione:** la direzione proposta è un RAG local-first con SQLite e backend Atlas intercambiabile. Non è una decisione di adozione di MongoDB Atlas e non descrive un sistema già operativo.


---

Questa baseline è mantenuta esclusivamente per tracciabilità storica. In caso di conflitto prevale la specifica corrente in [SECOND_BRAIN/RAG/ARCHITECTURE.md](../SECOND_BRAIN/RAG/ARCHITECTURE.md).
