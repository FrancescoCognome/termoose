# Ricerca web — TermSearch

## Stato

TermSearch è un progetto distinto dal router Goose finché non viene esplicitamente integrato. La conversazione del 20 novembre ha fissato una direzione architetturale, non un'implementazione completata.

## Decisioni espresse

- Architettura: aggregatore **hybrid**.
- Priorità: **balanced**.
- Modello GGUF preferito: **Qwen 3.5 0.8B**.
- AILO-152M-Events-IT come possibile classificatore/espansore di query e componente italofono.
- Tavily era configurato nell'app PocketPal secondo la conversazione.
- DDG, Brave e SearXNG sono opzioni da valutare, non dipendenze obbligatorie.

## Pipeline candidata

1. Ricezione richiesta.
2. AILO classifica intento e, quando utile, espande la query.
3. Uno o più motori web recuperano risultati.
4. Aggregatore Node.js normalizza, deduplica, raggruppa ed estrae contenuti.
5. Conservazione di URL, snippet, data e provenienza per ogni informazione.
6. Qwen 3.5 0.8B sintetizza il dossier.
7. Risposta con fonti e distinzione tra fatti, inferenze e lacune.

## Requisiti

- Non perdere la provenienza durante deduplicazione o sintesi.
- Non presentare snippet come pagine lette integralmente.
- Gestire risultati contraddittori e date.
- Definire limiti di contesto, numero risultati e budget.
- Per ricerche complesse, produrre un dossier strutturato per MiniCPM, Spark o modello cloud.

## Limiti

La memoria segnala un contesto ridotto per AILO, ma la misura esatta va confermata sul modello/runtime effettivi. AILO non è da solo motore di ricerca o sintetizzatore generale.

## Priorità

Da implementare dopo la stabilizzazione delle capacità agentiche fondamentali, salvo diversa decisione.