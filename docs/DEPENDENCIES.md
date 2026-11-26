# Registro dipendenze esterne

**Aggiornato:** 26 novembre 2026. Questo registro separa repository software, servizi remoti, protocolli, runtime e alternative. Un elemento citato non è automaticamente installato o attivo.

## Dipendenze adottate o storicamente presenti

| Componente | Tipo | Ruolo | Stato documentale |
|---|---|---|---|
| [Goose](https://github.com/block/goose) | Repository/runtime | Agente operativo e tool execution | Installazione Termux riportata, versione storica 1.6.0 |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | Repository/runtime | Inferenza GGUF e server OpenAI-compatible | Checkout Termux riportato; commit esatto da verificare |
| [Mindwtr](https://mindwtr.app/) | App Android | GTD, task e progetti | Integrazione snapshot testata |
| [rclone](https://github.com/rclone/rclone) | Repository/CLI | Sync WebDAV con Nextcloud | Installazione e uso riportati |
| [Nextcloud](https://github.com/nextcloud/server) | Servizio | Hosting WebDAV dello snapshot Mindwtr | Sync riportata; versione non registrata |
| [Termux:API](https://github.com/termux/termux-api) | Android app + package | Accesso alle API Android da Termux | Presente storicamente; permessi/versioni da verificare |
| [ADB](https://developer.android.com/tools/adb) | Android Platform Tools | Fallback per shell e Content Provider | Presente storicamente; problemi transitori device offline |
| Shevery + rish | Android bridge | Accesso a API Android, preferito ad ADB | Uso riportato; fork/versione da identificare |
| [Groq API](https://console.groq.com/docs) | Servizio remoto | Coordinatore cloud Goose, GPT-OSS-120B | Workflow testato storicamente; limiti e ZDR da riverificare |
| [Tavily](https://docs.tavily.com/) | API remota | Ricerca web | Configurato in PocketPal; non equivale a integrazione TermSearch |
| [PocketPal AI](https://github.com/a-ghorbani/pocketpal-ai) | App Android | Client locale e test API | Contesto di configurazione Tavily |
| [Hugging Face Hub](https://huggingface.co/) | Hub modelli/dataset | Distribuzione dei modelli | Fonti dei singoli checkpoint da registrare separatamente |
| [Shizuku](https://github.com/RikkaApps/Shizuku) | Repository Android | Upstream di riferimento per rish | Il progetto usa Shevery, non è confermato che usi l'app upstream |

## Fonti dei checkpoint

I repository Hugging Face citati nelle conversazioni sono elencati separatamente in [MODEL_SOURCES.md](MODEL_SOURCES.md) e nel file [model-sources.yaml](../deps/model-sources.yaml). Sono riferimenti storici: non certificano il file o la quantizzazione installati.

## Sottoprogetto TermSearch

TermSearch è un **sottoprogetto di Termoose**. La sua implementazione è separata dal router operativo Goose, ma appartiene alla stessa architettura e può condividere servizi locali.

- Repository TermSearch: **URL da associare**. Le fonti fornite non contengono il link e le ricerche restituiscono più repository omonimi; non è sicuro scegliere un risultato per nome.
- Runtime aggregatore: Node.js.
- Modello di sintesi scelto: Qwen 3.5 0.8B (quantizzazione e file GGUF esatti da fissare verificando la fonte del modello).
- AILO-152M-Events-IT: componente candidato per classificazione/espansione query in italiano.
- Tavily: provider già configurato in PocketPal, ma la configurazione va integrata esplicitamente in TermSearch.
- Brave Search, DuckDuckGo e SearXNG: backend opzionali valutati, non dipendenze obbligatorie.
- Requisito centrale: conservare URL, snippet, data e provenienza per ogni evidenza, anche dopo deduplicazione e sintesi.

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
| [Brave Search API](https://api.search.brave.com/app/documentation) | Motore TermSearch | Opzionale |
| [SearXNG](https://github.com/searxng/searxng) | Metaricerca self-hosted | Opzionale |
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
