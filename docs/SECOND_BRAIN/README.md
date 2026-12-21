# Second Brain — documentazione dei sottosistemi

Questa directory raccoglie le specifiche dei sottosistemi del Second Brain. Non sostituisce la visione complessiva né introduce una seconda architettura della Knowledge Base.

## Documenti di riferimento

- [Architettura complessiva Second Brain / Knowledge Base](../SECOND_BRAIN_ARCHITECTURE.md) — principi, ICM, modello della conoscenza, domini, provenienza e confini dei componenti.
- [Panoramica Knowledge Base](../KNOWLEDGE_BASE.md) — responsabilità e funzioni della KB.
- [RAG Engine](RAG/ARCHITECTURE.md) — specifica tecnica del sottosistema di retrieval.
- [Agent Intelligence](AGENT_INTELLIGENCE/README.md) — capacità agentiche che consumano contesto e conoscenza senza diventare proprietarie della KB.
- [HarnessMM](AGENT_INTELLIGENCE/HARNESSMM/ARCHITECTURE.md) — proposta di riuso decisionale controllato per Goose e Mercury.

## Gerarchia e responsabilità

- Il **Second Brain** è l'ombrello organizzativo.
- La **Knowledge Base** è il patrimonio informativo governato dal Second Brain.
- Il **RAG** è un sottosistema della KB: recupera contenuti pertinenti da fonti autorizzate e restituisce evidenze con provenienza verificabile.
- **Agent Intelligence** è un'area distinta: usa contesto e conoscenza per supportare il ciclo decisionale degli agenti.
- **HarnessMM** è una capacità candidata di Agent Intelligence, non un sottosistema della KB e non un dispatcher.
- Gli indici e le cache del RAG sono rappresentazioni derivate e rigenerabili; non diventano fonti canoniche.

La specifica RAG è subordinata all'architettura complessiva. In caso di sovrapposizione, il documento generale governa i principi e i confini del Second Brain; la specifica RAG governa esclusivamente il comportamento e i contratti del motore di retrieval.

## Perimetro

Le specifiche dei singoli sottosistemi devono rimanere circoscritte alle rispettive responsabilità. La progettazione generale del Second Brain, ICM, Notex, Agentic File Search, Wiki e del team di embedding/reranking non viene duplicata qui.

**Stato:** documentazione architetturale in proposta. La presenza dei documenti non implica implementazione, installazione o attivazione runtime.
