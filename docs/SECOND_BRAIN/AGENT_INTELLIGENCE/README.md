# Agent Intelligence — capacità decisionali e operative

**Stato:** [PROPOSTA] — organizzazione documentale e architetturale; nessuna integrazione HarnessMM dichiarata operativa.  
**Ambito:** capacità che migliorano il modo in cui gli agenti pianificano, riutilizzano e verificano il lavoro, senza diventare proprietarie della conoscenza canonica.

## Posizione nel Second Brain

Agent Intelligence è un'area architetturale del Second Brain, distinta dalla Knowledge Base e dai suoi motori di retrieval.

- **Second Brain (SB):** ombrello organizzativo di domini, processi, strumenti e policy.
- **Knowledge Base (KB):** patrimonio informativo governato, con fonti, claim, evidenze, decisioni, procedure e relazioni.
- **RAG:** sottosistema della KB che recupera contenuti autorizzati con provenienza.
- **Agent Intelligence:** capacità consumatrici di contesto e conoscenza che operano sul ciclo decisionale degli agenti.
- **HarnessMM:** candidato per il riuso decisionale controllato e l'ottimizzazione del flusso di esecuzione degli agenti.

Agent Intelligence non è una seconda KB, un archivio parallelo, un framework di orchestrazione generale o un'autorità di sicurezza.

## Documenti

- [HarnessMM — architettura e confini](HARNESSMM/ARCHITECTURE.md)
- [Contratti di integrazione Termoose](HARNESSMM/INTEGRATION_CONTRACTS.md)
- [Adapter Goose](HARNESSMM/GOOSE_ADAPTER.md)
- [Adapter Mercury](HARNESSMM/MERCURY_ADAPTER.md)
- [Valutazione, benchmark e gate](HARNESSMM/EVALUATION.md)

## Principi

1. Gli agenti restano autonomi e separati: nessuna condivisione implicita di memoria, credenziali, workspace o permessi.
2. HarnessMM non esegue direttamente tool e non sostituisce dispatcher, capability policy o approvazioni dell'host.
3. Il riuso è consentito soltanto dopo aver verificato identità, schema, argomenti, prerequisiti, stato corrente e autorizzazioni.
4. Ogni esecuzione deve produrre una receipt verificabile; la certificazione collega la decisione riutilizzata all'effetto osservato.
5. Il mancato rispetto di una guardia, l'incertezza o un contesto cambiato portano al normale percorso di ragionamento dell'agente.
6. Gli artefatti decisionali HarnessMM non diventano automaticamente conoscenza canonica della KB.

## Sequenza prevista

La progettazione di SB/KB e dei contratti condivisi precede l'integrazione agentica. È ammesso un prototipo sintetico per validare i contratti, ma non l'inserimento nei loop reali prima dei gate descritti in [EVALUATION.md](HARNESSMM/EVALUATION.md).

**Stato attuale:** documentazione proposta. Nessuna installazione, fork, adapter, esecuzione o benchmark Termoose è stato effettuato.
