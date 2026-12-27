# Prompt Engineering e Prompt Manager

**Stato:** CANONICO

## Obiettivo

Costruire prompt modulari e versionati, selezionati in base a modello, task, contesto, lingua e risorse. Evitare system prompt monolitici e descrizioni di tool non pertinenti.

## Componenti

1. Base template: istruzioni minime comuni.
2. Model preset: chat template, capacità, limiti, formato e convenzioni.
3. Task preset: coding, debugging, RAG, ricerca web, agenda, classificazione, traduzione e review.
4. Context preset: stateless, multi-turn, analisi documenti, debugging e stato strumenti.
5. Resource preset: minimal, balanced, quality, low-memory.
6. Language policy: lingua input/output e passaggi intermodello.
7. Budget optimizer: budget input/output/workflow.
8. Metrics: token, latenza, RAM, retry e qualità.

## Budget

- **Input:** system prompt, cronologia, documenti, descrizioni tool.
- **Output:** token necessari per risposta, piano, JSON o codice.
- **Workflow:** numero chiamate, retry, fork, subagenti e supervisione.

Non ridurre sempre i token: prompt troppo corto può aumentare errori e retry, peggiorando il costo totale.

## Selezione adattiva

d1 seleziona un preset e un budget da un catalogo consentito. Non genera liberamente prompt né modifica policy di sicurezza. Considerare complessità/rischio, qualità, contesto modello, latenza, RAM, tool, traduzione, fork e probabilità di retry.

## Gestione contesto

Livelli: permanente (policy/fatti stabili), sessione (obiettivo/stato), operativo (file/tool/processi), recuperato (RAG/File Search), temporaneo (output intermedi da eliminare). Comprimere cronologia in stato strutturato conservando decisioni, vincoli, risultati, fonti e attività pendenti.

## Metriche

Misurare con tokenizer effettivo input/output token, caricamento, inferenza, RAM picco, chiamate, retry, successo verificato, correzioni e costo per task riuscito. Distinguere cold start, warm latency e tempo end-to-end.

## Struttura candidata

```text
prompts/
  models/
  tasks/
  contexts/
  resources/
  languages/
  system/
prompt-manager/
  assembler.js
  budget.js
  compressor.js
  selector.js
  metrics.js
```

## Rollout

1. Raccogliere metriche sul flusso attuale.
2. Ridurre staticamente prompt/tool descriptions superflui.
3. Introdurre preset statici e versionati.
4. Solo dopo, attivare assemblaggio dinamico e budget adattivi.