# Knowledge Base e autosufficienza

**Stato:** CANONICO

## Ruolo e priorità

La Knowledge Base (KB) è il patrimonio informativo governato dal Second Brain (SB). Non coincide con un database, una Wiki o un indice RAG: comprende fonti registrate, conoscenza strutturata, decisioni, evidenze, procedure e rappresentazioni derivate.

La prima priorità è la conoscenza tecnica dell'ecosistema Segretar IA: architettura, componenti, codice, dipendenze, procedure, test, errori e decisioni. Un eventuale dominio di conoscenza personale viene dopo e richiede separazione effettiva di identità, permessi, storage, retrieval e policy.

La progettazione complessiva basata su ICM è descritta in [SECOND_BRAIN_ARCHITECTURE.md](SECOND_BRAIN_ARCHITECTURE.md). Quel documento è una proposta architetturale, non una descrizione di componenti già implementati.

## Funzioni complementari

### RAG

Recupera contenuti pertinenti da fonti autorizzate tramite ricerca lessicale, semantica o ibrida. Deve restituire riferimenti verificabili alla fonte, alla revisione e alla posizione del contenuto.

Il RAG generale può interrogare corpus eterogenei. Gli indici sono rappresentazioni derivate, non la fonte canonica della conoscenza.

La specifica tecnica del motore, subordinata all'architettura complessiva del Second Brain, è in [SECOND_BRAIN/RAG/ARCHITECTURE.md](SECOND_BRAIN/RAG/ARCHITECTURE.md). Le proposte e i confini del RAG sono trattati lì; questo documento resta la panoramica della KB.

### Agentic File Search

Indaga attivamente filesystem, repository, codice e documenti: individua file, segue riferimenti, legge script, confronta versioni e ricostruisce dipendenze. Non deve inviare indiscriminatamente l'intero filesystem al modello.

Possibili strumenti deterministici includono `fd`, `ripgrep`, `tree`, parser, indici di simboli e ricerca full-text. L'agente decide le ricerche successive sulla base dei risultati progressivi e dei permessi disponibili.

### LLM-Wiki

Organizza e rende navigabile la conoscenza strutturata di componenti, concetti, relazioni, decisioni, procedure ed evidenze. SiYuan resta un candidato per l'interfaccia; Graphify un possibile supporto per estrazione e visualizzazione delle relazioni. Nessuno dei due è assunto come fonte canonica senza verifiche.

## Notex e il sistema RAG

Notex è presentato upstream come servizio documentale con notebook, fonti, note, chat AI e RAG. Nel ref upstream esaminato il recupero dimostrato usa chunk in memoria e matching lessicale/di caratteri; non sono dimostrati embedding semantici né un indice vettoriale persistente. Fino a test indipendenti va trattato come workspace documentale e retriever candidato, non come RAG semantico equivalente al RAG generale. Non deve diventare l'unico archivio o motore di ricerca del Second Brain.

L'integrazione richiede contratti espliciti per identità, provenienza, autenticazione, accesso, aggiornamenti e risultati. La sua presenza nella progettazione non prova installazione, build o operatività.

La proposta RAG local-first del 26 novembre è una baseline storica per i principi di funzionamento locale, backend intercambiabili, retrieval ibrido e provenienza. Le scelte tecniche riportate in quel documento non sono automaticamente decisioni correnti: il workstream RAG dedicato ne governa l'aggiornamento. Si veda [RAG_ARCHITECTURE_DECISION_2026-11-26.md](archive/RAG_ARCHITECTURE_DECISION_2026-11-26.md).

## Altri strumenti candidati

- **MongoDB Atlas:** possibile backend remoto per storage e retrieval; non è il proprietario obbligatorio della KB.
- **SiYuan:** possibile interfaccia di consultazione e authoring della Wiki.
- **Graphify:** possibile proiezione e visualizzazione del grafo di conoscenza.
- **Mirage:** possibile livello di accesso unificato a più ambienti di conoscenza.
- **Ricerca locale/offline:** capacità da preservare per i percorsi compatibili con il dispositivo e le relative risorse.

Questi ruoli sono candidati architetturali, non dichiarazioni di integrazione operativa.

## HarnessMM e capacità agentiche

HarnessMM non è un componente della KB né un motore RAG. È una capacità agentica candidata, documentata sotto [Second Brain / Agent Intelligence](SECOND_BRAIN/AGENT_INTELLIGENCE/HARNESSMM/ARCHITECTURE.md), che può consumare contesto governato e riferimenti alla KB.

Il suo EDG descrive operazioni e percorsi decisionali dell'harness; non sostituisce le entità, i claim, le evidenze o le relazioni canoniche. Le receipt HarnessMM sono evidenze di esecuzione e devono restare separate dalla conoscenza approvata. Un'eventuale lezione viene promossa soltanto dopo analisi, sanitizzazione, verifica e approvazione.

Il RAG può essere utilizzato dal Context Provider come sorgente di contesto, ma HarnessMM non deve dipendere da un backend RAG specifico. L'implementazione è subordinata alla stabilizzazione dei contratti SB/KB e dei dispatcher host.

## Ciclo di autosviluppo

```text
Errore
  -> raccolta log e contesto autorizzati
  -> Agentic File Search
  -> recupero RAG / decisioni precedenti
  -> diagnosi con fonti
  -> proposta di patch circoscritta
  -> test + rollback se necessario
  -> formalizzazione in script/test/procedura
  -> aggiornamento Wiki, bundle e decision log
  -> aggiornamento selettivo degli indici
```

Router, dispatcher e componenti di sicurezza non devono modificare autonomamente le proprie policy o il proprio codice senza revisione, test isolati, backup e rollback.

## Stato

- La progettazione complessiva SB/KB basata su ICM è in fase di specifica.
- Il RAG è un workstream tecnico separato; nessuna scelta di modello o backend è fissata da questo documento.
- Notex, Wiki e Graphify mantengono responsabilità distinte; le integrazioni richiedono verifica.
- Nessuna integrazione è operativa soltanto perché compare nel piano.
