# Catalogo modelli e configurazioni

**Baseline documentale: 22 novembre 2026, aggiornata con TermSearch al 26 novembre.** Dati ricavati da conversazioni e memoria del progetto; non costituiscono un inventario live. I valori discordanti sono mantenuti come tali, non risolti per supposizione.

## Modelli effettivamente usati o testati

| Modello | Ruolo | Endpoint storico | Quantizzazione / backend | Stato |
|---|---|---:|---|---|
| OpenAI GPT-OSS-120B via Groq | Coordinatore cloud Goose | Provider Groq | Cloud; limite storico riportato 8.000 TPM | [CONFERMATO - TEST] Coordinamento e tool workflow riusciti |
| LLaMAntino-3-ANITA-8B-Inst-DPO-ITA | Report e produzione italiana differita | 8081 | GGUF Q4_K_M; CPU `-ngl 0`; KV Q8_0 | [CONFERMATO - TEST] Contesto 8192 avviato dall'utente |
| DeepSeek-R1-Distill-Llama-8B | Ragionamento/debug differito | 8082 | GGUF Q4_K_M; CPU `-ngl 0`; KV Q8_0; Jinja; reasoning budget 0 nel test | [CONFERMATO - TEST] Risposta terminata con stop; verificare output e budget in sessione |
| LiquidAI d1-omni-600M | Routing e classificazione | 8083 | Q8_0 + mmproj; server llama.cpp | [CONFERMATO - TEST] 11/12 intent2 e 9/9 risposte con confidenza >=0,5 corrette nel test riportato; decisioni sì/no non affidabili |
| AILO-152M-Events-IT | Estrazione eventi/intent in italiano | 8084 | GGUF non precisato nella memoria | [DICHIARATO] Endpoint riportato; stato e parametri da verificare |
| MiniCPM5-2B base | Worker agentico junior, shell/tool calling | 8086 | GGUF Q8_0; Adreno/OpenCL; `-ngl 99`; KV f16 | [CONFERMATO - TEST] Tool calling e delega Goose riusciti |
| LFM2.5-8B-A1B | Chat/supervisione candidata | 8087 proxy, upstream 8097 | GGUF Q4_K_M; proxy Python per stop strings; <think> | [CONFERMATO - TEST] Proxy e risposte testati; ruolo e stato da verificare |
| gemma-cal E4B | Agenda/calendario in italiano | 8090 | GGUF Q4_K_M; CPU `-ngl 0` | [CONFERMATO - TEST] Circa 2–2,6 t/s CPU nel test |
| Liara EuroLLM-1.7B | Router/chat leggero sperimentale | 8091 | Q8_0 | [ESPERIMENTO] Tool-call formalmente corretta ma argomenti multi-campo errati |
| LiquidAI d1-3B | Decisioni strutturate più accurate | 8092 di prova | Q8_0; GPU/OpenCL nella prova | [ESPERIMENTO] Risultati positivi su criteri espliciti, ma circa 2,2 GB RAM; Q4_K_M riportato guasto |

## Modelli TermSearch e altri sottoprogetti

| Modello | Ruolo | Stato |
|---|---|---|
| Qwen3.5-0.8B | Estrazione/confronto/sintesi evidenze TermSearch | [TEST LOCALE STORICO] Q4_0, llama-server 8093, contesto 8192, -ngl 99, reasoning attivo; budget 1536 e max_tokens 3072 |
| AILO-152M-v2-ITA | Query italiane e Quick TermSearch | [PIANIFICATO] Q4_K_M, circa 102 MB, contesto dichiarato 512; non installato al 25 novembre |
| Obsessive-1.7B | Ricerca fattuale in inglese | [PIANIFICATO] Q4_K_M, circa 1,1 GB; non installato al 25 novembre; Spark-X2.6-1.7B escluso da TermSearch |

## Modelli valutati o pianificati

| Modello | Ruolo candidato | Stato |
|---|---|---|
| Spark-X2.6-4B | Senior coding/review | [ESPERIMENTO] Fork locale `~/llama.cpp-spark`; script avvio non completato nella memoria |
| Rizzo-PII | Anonimizzazione dati personali prima dei provider remoti | [PIANIFICATO] Non installato nella memoria del 22 novembre |
| Embedding Gemma 2 | Embedding e memoria semantica | [PIANIFICATO] |
| LensVLM | Visione/memoria multimodale | [PIANIFICATO] |
| Limite-1B-Violetto | Matematica | [PIANIFICATO] |
| Index-Translate-2B / 9B | Traduzione interattiva / differita | [PIANIFICATO] |
| Ornith-1.5-9B | Supervisione candidata | [PROPOSTA] |
| Timestral-209M | Forecasting | [PROPOSTA] |
| Bonsai-2-9B / 27B | Agente/supervisore | [PROPOSTA] |

Scartati nelle prove: EuroLLM-1.7B-Instruct standard (instruction following insufficiente), Gemma 4 E2B, esecutore più piccolo di MiniCPM e varianti Thinking-Agentic di Spark/MiniCPM indicate come difettose. LLaMAntino LAPT 8B è stato riportato inutilizzabile e rimosso.

## Configurazioni di avvio note

I dettagli completi e i valori da verificare sono in [`../config/models.yaml`](../config/models.yaml). I principali parametri storici:

### LLaMAntino
```bash
-m models/gpu-termux/supervisor/LLaMAntino-3-ANITA-8B-Inst-DPO-ITA.Q4_K_M.gguf
-ngl 0 -c 8192 -t 4 -ctk q8_0 -ctv q8_0 -fa on
--temp 0.3 --top-p 0.9 --top-k 40 --repeat-penalty 1.1
--chat-template-file ~/kai-ecosystem/templates/llama31-template.jinja
--port 8081 --host 127.0.0.1
```

### DeepSeek R1 Distill Llama 8B
```bash
-m models/gpu-termux/supervisor/DeepSeek-R1-Distill-Llama-8B.Q4_K_M.gguf
-ngl 0 -c 8192 -t 4 -ctk q8_0 -ctv q8_0 -fa on
--temp 0.5 --top-p 0.9 --top-k 40 --repeat-penalty 1.1
--jinja --reasoning-budget 0 --port 8082 --host 127.0.0.1
```

### MiniCPM5-2B
```bash
-m models/gpu-termux/coding/MiniCPM5-2B-Q8_0.gguf
-ngl 99 --load-mode none -c 4096 -t 4
-ctk f16 -ctv f16 -fa off
--temp 1.0 --top-p 0.95 --min-p 0.0 --repeat-penalty 1.1
--jinja --port 8086 --host 127.0.0.1
```

Nota: la configurazione MiniCPM riportata in uno script usa `-c 4096`, mentre la memoria successiva indica 8192 e altrove 16384. È una discrepanza da risolvere con l'inventario live.

## Vincoli hardware e runtime

- Dispositivo riportato: OnePlus Nord 4 CPH2663, Snapdragon 7+ Gen 3, Adreno, 16 GB RAM, Android 16.
- Build llama.cpp riportata: b12212, branch `fix-eot-order`.
- Per OpenCL Adreno era necessario `LD_LIBRARY_PATH=/vendor/lib64`; `LD_LIBRARY_PATH=` era usato nei test CPU.
- Un solo modello pesante alla volta: vincolo operativo osservato.
- I modelli 7–8B erano destinati a elaborazioni offline/differite, non alla chat interattiva.

## Regola di manutenzione

Ogni modifica alla configurazione deve aggiornare `config/models.yaml`, indicare data e motivazione e conservare l'esito del test. Non aggiornare i valori sulla base di supposizioni. Verificare sempre quantizzazione, nome file, chat template, context size, KV cache, backend, GPU layers, sampling, reasoning budget, porta e host bind.