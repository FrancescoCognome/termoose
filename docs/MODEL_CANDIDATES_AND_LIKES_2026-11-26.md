# Catalogo dei modelli preferiti e candidati — 26 novembre 2026

**Stato:** fotografia documentale della conversazione sui Likes Hugging Face; non è un inventario live e non prova che i modelli siano installati o scaricati.  
**Fonte:** «Accesso modelli preferiti» (26-11-2026) e «Confronta modelli reranker GGUF» (26-11-2026).

## Distinzioni che non vanno perse

- AILO Events è installato nella baseline; AILO Search è un componente separato da installare.
- Qwen3.5-0.8B è il modello TermSearch già installato/configurato; non è Qwen3-Reranker.
- La lista dei Likes Hugging Face è un catalogo di interesse, non un inventario runtime.
- I modelli da 7–9B e oltre sono destinati a elaborazioni differite/offline, non a restare tutti residenti insieme sul telefono.
- Non installare varianti/quantizzazioni duplicate senza un motivo tecnico e un benchmark.

## 1. Modelli già presenti secondo la documentazione

| Modello | Ruolo | Nota di stato |
|---|---|---|
| MiniCPM5-2B base | Worker agentico junior | Tool calling, shell e text editor; prove operative storiche |
| d1-omni-600M | Routing/classificazione | Utile per intenti semplici; non autorità di sicurezza |
| d1-3B Q8_0 | Decisioni strutturate | Buoni risultati storici; RAM elevata |
| AILO-152M Events IT | Estrazione eventi | Installato; distinto da AILO Search |
| Qwen3.5-0.8B | Aggregazione/sintesi TermSearch | Installato e configurato secondo la conversazione |
| LLaMAntino-3-ANITA-8B | Report italiani differiti | Presenza riportata nella memoria storica |
| DeepSeek-R1-Distill-Llama-8B | Ragionamento/debug offline | Presenza riportata nella memoria storica |
| LFM2.5-8B-A1B | Chat/orchestrazione locale | Proxy dedicato e test storico |
| gemma-cal E4B | Agenda/calendario | Test storico in italiano riuscito |
| Liara-EuroLLM-1.7B | Router/chat leggero sperimentale | Tool call formalmente corretta, argomenti multi-campo inaffidabili |
| Spark-X2.6-4B | Coding/revisione | Fork provato; servizio/launcher non stabilizzato nella memoria |

Questa tabella è una ricostruzione delle chat e della memoria, non una verifica del filesystem o dei processi correnti.

## 2. Componenti pianificati da installare

| Modello | Funzione prevista |
|---|---|
| AILO Search | Preparazione/ricerca query; da non confondere con AILO Events |
| Rizzo-PII 0.3B | Detector PII Python/ONNX prima dei provider remoti |
| Embedding Gemma 2 | Embedding e memoria semantica/RAG |
| Limite-1B-Violetto | Matematica |
| Index-Translate-2B | Traduzione interattiva |
| Index-Translate-9B | Traduzione differita/offline |

La lista indica ruoli pianificati, non autorizza installazioni automatiche.

## 3. Candidati da valutare

### Routing, classificazione, decisioni e sicurezza

- GLiDE-2B e GLiDE-9B — classificazione/decisioni; italiano e runtime da verificare.
- GLiNER2.5-Decide-1B — intenti, entità e schemi; lingua inglese dichiarata nella conversazione.
- Julia-1 — candidato leggero da confrontare con d1-600M.
- Arch-Router-1.5B — routing per capacità/preferenze dei modelli.
- elephant-1 — supervisione/decisioni, 9B e inglese.
- d1-2B — confronto nella famiglia d1, non upgrade automatico.
- skillscan-detector-v4 — analisi skill e prompt injection.
- Shieldstral-1.0-3B — moderazione/sicurezza.
- Nemotron-Labs-Sigma-3B — classificazione/ragionamento.

Priorità di valutazione emersa: Julia-1, GLiDE-2B e GLiNER2.5-Decide-1B, senza sostituire d1 prima di benchmark.

### Agenti, orchestrazione e coding

- Olala-v1.0-mini-7A1B — agente/tool calling GGUF.
- Aion-1.0-Instruct-2.3B — chat, riscrittura e sintesi.
- FastContext-1.0-4B-RL — esplorazione repository e subagent coding.
- Dory1.0-4B — modello generalista sperimentale.
- Nemotron-Orchestrator-8B — orchestrazione, pesante e sovrapposto ai ruoli attuali.
- Bonsai-2-9B e Bonsai-27B — supervisione offline.
- Ornith-1.5-9B — specialista/supervisore offline.
- Phi-4-mini-instruct e Phi-4-mini-reasoning — riferimenti comparativi per chat/coding/ragionamento.
- Qwen3.8-27B — riferimento per hardware più potente/cloud, non installazione Termux.
- Qwen3.5-9B SnowWhite (MLX) e Qwen3.5-9B The Defiant Fable (GGUF) — varianti da valutare, non scelte correnti.
- SenseNova-Loop-9B — benchmark eventuale.
- Inkling-2-Mini — approfondire solo se emerge un caso d'uso.
- Aera-4B — RAG/function calling in italiano, da confrontare con MiniCPM/LFM2.5.

### Retrieval, embedding e reranking

- Qwen3-Reranker-0.6B.
- LB-Reranker-0.5B.
- mxbai-rerank-large-v2 1.5B.
- Contextual AI Reranker v2 1B (licenza CC BY-NC-SA 4.0, non commerciale).
- Llama Nemotron Rerank 1B v2.
- Nemotron-3.5-Rerank-8B (troppo pesante per ricerca quotidiana).
- BAAI/bge-m3 e italian-bge-m3.
- bitnet-embedding-0.6b.
- TableMind Qwen2.5 1.5B e TAPEX WTQ per QA su tabelle.

### Visione, OCR e multimodale

- LensVLM-9B — memoria visiva, pesante.
- Ocelot-1-VL — adapter su Qwen3-VL-4B, non checkpoint autonomo GGUF pronto.
- Fara1.5-4B — computer use/automazione visuale.
- Mage-VL-Cowork — agente multimodale per computer/browser/terminal, orientato all'inglese.
- Unlimited-OCR-2 — OCR/documenti multilingue.
- Nemotron-3.5-Parse — parsing/OCR, candidato leggero da valutare.
- ITA-OCR — OCR italiano/manoscritti.
- whisper-large-v3-distil-it-v0.2 — riconoscimento vocale italiano, non necessario per l'architettura attuale.

### Traduzione, estrazione e specializzazione

- PLaMo-3-Translate-2B e 8B — alternative a Index-Translate, da confrontare e non installare in parallelo senza motivo.
- LFM2-1.2B-Extract — estrazione strutturata.
- Timestral-209M — forecasting, non sostituisce la pianificazione agenda.
- MediPhi-Instruct — specialista clinico, nessun ruolo attuale definito.
- Dante-2B-ITA e Velvet-2B — alternative generative italiane, con sovrapposizione ai modelli esistenti.
- Ailo152m-v2-ita — da distinguere da AILO Events e AILO Search.
- AILOFlow — progetto/workflow da analizzare separatamente dal checkpoint.

## 4. Reranker: shortlist e stato della decisione

La conversazione dedicata ha considerato:
- **Qwen3-Reranker-0.6B** come primo candidato leggero per uso frequente;
- **mxbai-rerank-large-v2 1.5B** come possibile fascia intermedia;
- **Qwen3-Reranker-4B** come candidato per batch/offline quando la qualità prevale sulla latenza;
- Contextual AI Reranker v2 1B e Llama Nemotron Rerank 1B v2 come alternative;
- LB-Reranker-0.5B come candidato GGUF da includere nel benchmark;
- BGE Reranker v2 M3 come riferimento multilingue da confrontare.

L'utente ha approvato Qwen3-Reranker-0.6B come candidato iniziale, ma la successiva revisione generale dei Likes mantiene la scelta finale aperta. Nessuno dei reranker risulta installato o benchmarkato localmente nell'export. Prima della promozione servono benchmark italiano su corpus/query identici, NDCG@10, latenza, RAM, compatibilità llama.cpp e miglioramento rispetto al retrieval senza reranker.

I benchmark pubblici riportati nella conversazione non sono benchmark Termoose e non devono essere presentati come risultati sul dispositivo.

## 5. Riferimenti documentali e varianti

Varianti/duplicati da non contare come ruoli separati:
- LFM2.5-8B-A1B GGUF e derivato DavidAU Qwen3.8 Turbo;
- AtomicChat Aion GGUF;
- mradermacher Aera GGUF;
- Olala GGUF;
- Bonsai 9B/27B e relativi repository quantizzati.

Modelli conservati per riferimento cloud/documentale:
- GPT-OSS-120B (coordinatore Groq);
- GPT-OSS-20B (riferimento famiglia);
- Qwen3.8-27B (riferimento di ricerca, non installazione locale).

Dataset presenti nei Likes, non modelli:
- DeepMount00/GLINER_ITA;
- DeepMount00/CulturaViva-ITA.

## 6. Priorità emerse

1. Completare AILO Search, Rizzo-PII, Embedding Gemma 2, Limite e Index-Translate secondo i gate dei rispettivi componenti.
2. Fare benchmark prima di scegliere reranker, routing alternativo, OCR e traduzione alternativa.
3. Valutare Fara1.5, LensVLM e altri modelli multimodali solo dopo un caso d'uso concreto.
4. Evitare sovrapposizioni e modelli generalisti aggiuntivi senza miglioramento misurato.

**Nota:** questo documento registra la tassonomia emersa nella conversazione del 26 novembre. I nomi, le licenze, i repository e le caratteristiche non sono stati verificati nuovamente in questo audit; prima di download, installazione o uso commerciale serve una verifica aggiornata delle model card e delle licenze.
