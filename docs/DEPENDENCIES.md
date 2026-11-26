# Registro dipendenze esterne

**Aggiornato:** 26 novembre 2026. Questo registro separa repository software, servizi remoti, protocolli, runtime e alternative. Un elemento citato non è automaticamente installato o attivo.

## Dipendenze adottate o storicamente presenti

| Componente | Tipo | Ruolo | Stato documentale |
|---|---|---|---|
| [Goose](https://github.com/block/goose) | Repository/runtime | Agente operativo e tool execution | Installazione Termux riportata, versione storica 1.6.0 |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | Repository/runtime | Inferenza GGUF e server OpenAI-compatible | Checkout Termux riportato; commit esatto da verificare |
| [Mindwtr](https://mindwtr.app/) | App Android | GTD, task e progetti | Integrazione snapshot testata |
| [TermSearch](https://github.com/DioNanos/termsearch) | Sottoprogetto Node.js/Express | Motore web search e AI summary | Checkout locale riportato ~/termsearch, v0.3.16, Apache-2.0; upstream pin 21d9758; commit locale non verificato |
| [Express](https://github.com/expressjs/express) | Libreria npm | HTTP server di TermSearch | Unica dipendenza diretta dichiarata nel package.json v0.3.16 |
| [rclone](https://github.com/rclone/rclone) | Repository/CLI | Sync WebDAV con Nextcloud | Installazione e uso riportati |
| [Nextcloud](https://github.com/nextcloud/server) | Servizio | Hosting WebDAV dello snapshot Mindwtr | Sync riportata; versione non registrata |
| [Termux:API](https://github.com/termux/termux-api) | Android app + package | Accesso alle API Android da Termux | Presente storicamente; permessi/versioni da verificare |
| [ADB](https://developer.android.com/tools/adb) | Android Platform Tools | Fallback per shell e Content Provider | Presente storicamente; problemi transitori device offline |
| Shevery + rish | Android bridge | Accesso a API Android, preferito ad ADB | Uso riportato; fork/versione da identificare |
| [Groq API](https://console.groq.com/docs) | Servizio remoto | Coordinatore cloud Goose, GPT-OSS-120B | Workflow testato storicamente; limiti e ZDR da riverificare |
| [Hugging Face Hub](https://huggingface.co/) | Hub modelli/dataset | Distribuzione dei modelli | Fonti dei singoli checkpoint da registrare separatamente |
| [Shizuku](https://github.com/RikkaApps/Shizuku) | Repository Android | Upstream di riferimento per rish | Il progetto usa Shevery, non è confermato che usi l'app upstream |

## Fonti dei checkpoint

I repository Hugging Face citati nelle conversazioni sono elencati separatamente in [MODEL_SOURCES.md](MODEL_SOURCES.md) e nel file [model-sources.yaml](../deps/model-sources.yaml). Sono riferimenti storici: non certificano il file o la quantizzazione installati.

## Sottoprogetto TermSearch

TermSearch è un **sottoprogetto di Termoose**. Repository: [DioNanos/termsearch](https://github.com/DioNanos/termsearch), versione 0.3.16, Apache-2.0, Node.js >=18, Express come unica dipendenza npm diretta. Il codice contiene già provider multipli, Brave, SearXNG, client OpenAI-compatible e orchestratore AI a due fasi. La parte Termoose (d1, AILO, Obsessive, Qwen e Quick/Balanced/Deep) è da integrare nel progetto esistente.

- Qwen3.5-0.8B Q4_0: endpoint locale storico 127.0.0.1:8093, contesto 8192, GPU offload 99, reasoning attivo; dettagli in docs/WEB_SEARCH.md.
- AILO-152M-v2-ITA e Obsessive-1.7B erano ancora da scaricare/installare nella verifica del 25 novembre.
- Brave e SearXNG sono già supportati nel repository; DuckDuckGo, Wikipedia, Startpage, Qwant, Ecosia, GitHub API, Yandex, Ahmia e Marginalia sono provider già presenti.
- SQLite e JSONL sono opzioni di persistenza discusse, non dipendenze attuali.
- Requisito: conservare URL, snippet, data, provider e provenienza per ogni evidenza anche dopo deduplicazione e sintesi.

## SearXNG direttamente su Termux

Repository di riferimento: [LukasSR04/SearXNG-Termux-Android-noRoot](https://github.com/LukasSR04/SearXNG-Termux-Android-noRoot). Fornisce una guida e script per installare SearXNG su Android con Termux nativo, senza `proot-distro`, usando un ambiente Python virtualenv. Include script di installazione, avvio e arresto e integrazione opzionale con Termux:Widget. È un riferimento pianificato: non è stato installato né testato sul dispositivo Termoose. Prima dell'adozione andranno verificati requisiti, compatibilità, sicurezza dello script, porte, configurazione e modalità di esposizione dell'istanza. Licenza del repository guida: CC BY 4.0; SearXNG mantiene la propria licenza AGPLv3.

## Hosting e migrazione Git

- [GitHub](https://github.com): remote attuale del repository Termoose.
- [Gitea](https://github.com/go-gitea/gitea) + [Disroot](https://disroot.org): destinazione pianificata per la migrazione futura, preservando la cronologia Git. Non è stata eseguita.

## Dipendenze pianificate o opzionali

| Componente | Ruolo | Stato |
|---|---|---|
| [Freebuff2API](https://github.com/Quorinex/Freebuff2API) | Gateway OpenAI-compatible alternativo | Valutato, non adottato |
| [freebuff-9router](https://github.com/0xgetz/freebuff-9router) | Adapter Freebuff/Codebuff e 9router | Valutato, non adottato |
| llama.cpp-spark | Fork per Spark-X | Checkout storico; URL remoto non presente |
| timestral.cpp | Runtime separato per Timestral-209M | Pianificato; upstream da identificare |
| Transformers / ONNX Runtime | Runtime candidato per Rizzo-PII | Opzionale, non installato secondo le fonti |
| SQLite | Persistenza locale/caching per servizi | Candidato, non decisione definitiva |
| [Brave Search API](https://api.search.brave.com/app/documentation) | Motore TermSearch | Opzionale, supportato dal codice |
| [Mojeek Search API](https://www.mojeek.com/services/api/) | Motore TermSearch | Opzionale, supportato dal codice |
| [SearXNG](https://github.com/searxng/searxng) | Metaricerca self-hosted | Backend opzionale previsto per TermSearch |
| [SearXNG-Termux-Android-noRoot](https://github.com/LukasSR04/SearXNG-Termux-Android-noRoot) | Guida e script Termux | Pianificato per una fase successiva; installazione non eseguita |
| DuckDuckGo | Fonte di ricerca | Opzionale |
| [LanguageTool](https://github.com/languagetool-org/languagetool) | Correzione grammaticale/stilistica | Valutato per self-hosting, non adottato |
| [SayWhen](https://github.com/dmi3dmi3/saywhen) | Parsing linguaggio naturale → evento Android | Valutato separatamente, non integrato nell'adapter Mindwtr |

## Elementi valutati ma non dipendenze correnti

- **Mirage:** valutato per unificare filesystem e fonti remote; non necessario per l'attuale collegamento Goose-Termux. Potrà essere rivalutato per la knowledge base.
- **proot-distro / Alpine:** proposta storica superata dalla decisione di mantenere il runtime su Termux.
- **LanguageTool:** valutazione esplorativa, nessuna integrazione decisa.
- **Tasks.org / SayWhen:** discussione separata; l'integrazione GTD documentata di Termoose è Mindwtr.

## Regole di gestione

1. Non vendorizzare repository upstream interi senza un motivo tecnico preciso.
2. Registrare URL, versione/tag/commit, licenza e ruolo.
3. Per checkout locali, recuperare remote e commit prima di fissare un pin.
4. Tenere segreti, file di configurazione privati, snapshot e dati personali fuori dal repository.
5. Distinguere sempre adopted, planned, evaluated e superseded.
6. Per servizi SaaS, registrare API/versione e policy dati, non trattarli come repository software.
