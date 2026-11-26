# Catalogo modelli

## Avvertenza

Sintesi delle memorie e prove disponibili fino al 22 novembre 2026. Non è un inventario live: porte, file, quantizzazioni, processi e disponibilità vanno verificati su Termux.

## Modelli e ruoli

| Modello | Ruolo previsto / osservato | Stato documentale |
|---|---|---|
| GPT-OSS-120B (Groq) | Coordinatore cloud e interlocutore Goose | [DICHIARATO - 22 nov] Configurato; uso riuscito in test agentici |
| MiniCPM5-2B base | Esecutore agentico junior, tool calling e shell | [CONFERMATO - TEST] Usato come subagente; porta storica 8086 |
| d1-omni-600M Q8_0 + mmproj | Routing/classificazione rapida | [DICHIARATO - 22 nov] Endpoint storico 8083; shadow mode; limiti su decisioni binarie |
| d1-3B Q8_0 | Decisioni più accurate su criteri strutturati | [ESPERIMENTO] Test favorevoli; RAM elevata; non convive agevolmente con MiniCPM |
| Spark-X2.6-4B | Senior coding/review locale | [ESPERIMENTO] Fork llama.cpp presente in una fotografia; script di avvio non completato |
| DeepSeek-R1-Distill-Llama-8B | Ragionamento/debug differito | [DICHIARATO] Presente in memorie precedenti; stato live da verificare |
| LLaMAntino-3-ANITA-8B | Report e produzione italiana differita | [DICHIARATO] Presente in memorie; stato live da verificare |
| LFM2.5-8B-A1B | Chat/supervisione/orchestrazione candidata | [DICHIARATO] Backend/proxy storici; non assumere sempre attivo |
| gemma-cal E4B | Agenda/calendario in italiano | [CONFERMATO - TEST] Test storico riuscito; circa 2–2,6 t/s CPU |
| AILO-152M-Events-IT | Estrazione eventi da frasi italiane e ricerca assistita | [DICHIARATO/ESPERIMENTO] Test e uso da definire; non è un motore di ricerca completo |
| Liara EuroLLM-1.7B | Chat/router leggero candidato | [ESPERIMENTO] Tool call formalmente corretta ma argomenti multi-campo errati |
| Index-Translate-2B / 9B | Traduzione interattiva / offline | [PIANIFICATO] Da integrare e benchmarkare |
| Rizzo-PII | Anonimizzazione prima di servizi remoti | [PIANIFICATO] Non considerarlo integrato finché non testato |
| Embedding Gemma 2 | Embedding e memoria semantica | [PIANIFICATO] Da installare/integrare |
| LensVLM-9B | Memoria multimodale/visione | [PROPOSTA] Non installato secondo la memoria disponibile |
| Limite-1B-Violetto | Matematica | [PIANIFICATO] Non installato secondo la memoria disponibile |
| Ornith-1.5-9B, Timestral-209M | Supervisione / forecasting | [PROPOSTA] Ruoli e runtime da verificare |
| Bonsai-2-9B / 27B | Modelli agentici/supervisori candidati | [PROPOSTA] Ruoli non fissati |

## Ruoli non definitivi

Spark-X e Bonsai non hanno ruoli senior/supervisore congelati. Le ipotesi su coding, review e supervisione vanno testate con benchmark comparabili. Non assegnare un ruolo sulla sola base della dimensione.

## Vincoli storici

- Dispositivo riportato: OnePlus Nord 4 CPH2663, Snapdragon 7+ Gen 3, Adreno, 16 GB RAM; Android 16.
- Nella memoria, 8–9 GB RAM risultavano già occupati da Android.
- Un solo modello pesante alla volta è il vincolo operativo di riferimento.
- Per OpenCL era necessario `LD_LIBRARY_PATH=/vendor/lib64`; senza la variabile la build girava su CPU nella prova descritta.
- I modelli da 7–8B in su sono destinati soprattutto a lavoro differito/offline.

Questi valori sono fotografie storiche, non garanzie sulle condizioni correnti.