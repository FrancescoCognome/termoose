# Registro dipendenze esterne

**Aggiornato:** 27 novembre 2026. Questo registro separa repository software, servizi remoti, protocolli, runtime e alternative. Un elemento citato non è automaticamente installato o attivo.

## Dipendenze adottate o storicamente presenti

| Componente | Tipo | Ruolo | Stato documentale |
|---|---|---|---|
| [Goose](https://github.com/block/goose) | Repository/runtime | Agente operativo e tool execution | Installazione Termux riportata, versione storica 1.6.0 |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | Repository/runtime | Inferenza GGUF e server OpenAI-compatible | Checkout Termux riportato; commit esatto da verificare |
| [Mindwtr](https://mindwtr.app/) | App Android | GTD, task e progetti | Integrazione snapshot testata |
| [TermSearch](https://github.com/DioNanos/termsearch) | Dipendenza esterna Node.js/Express | Ricerca web ibrida, aggregazione delle evidenze e sintesi | Checkout locale riportato ~/termsearch, v0.3.16; integrazione Brave/Tavily non confermata nel setup locale |
| [Notex](https://github.com/smallnest/notex) | Dipendenza esterna Go | Notebook documentali, chat sulle fonti e trasformazioni; alternativa locale a NotebookLM | Adozione architetturale approvata; deployment Termux pianificato, non installato né verificato; audit RAG/API/build obbligatorio |\n| [SiYuan](https://github.com/siyuan-note/siyuan) | Knowledge management | Note strutturate, riferimenti e collegamenti bidirezionali | Dipendenza dichiarata; deployment e integrazione da verificare |
| [Graphify](https://github.com/Graphify-Labs/graphify) | Knowledge graph | Grafo locale di codice/documentazione per contesto agentico | Dipendenza dichiarata; integrazione da verificare |
| [Printing Press Library](https://github.com/mvanhorn/printing-press-library) | Catalogo CLI/skill | Discovery di CLI e skill agentiche | Dipendenza dichiarata; singoli tool da selezionare |
| [CLI-Anything](https://github.com/HKUDS/CLI-Anything) | Framework CLI agentiche | Prima scelta per generare harness CLI Python agent-native | Priorità rispetto a CLI Printing Press; non richiede Docker nei prerequisiti upstream, ma compatibilità Termux e dipendenze native da verificare |
| [CLI Printing Press](https://github.com/mvanhorn/cli-printing-press) | Generatore CLI/skill/MCP | Generazione alternativa di CLI Go, skill e server MCP | Secondario; utile quando serve specificamente output Go o il suo workflow di ricerca/pubblicazione; Go 1.26.10+, Node/npm; Termux da verificare |
| [LLM Council](https://github.com/karpathy/llm-council) | Web app multi-modello | Peer review e sintesi tramite chairman su OpenRouter | Dipendenza dichiarata; provider e costi da verificare |
| [n8n](https://github.com/n8n-io/n8n) | Automazione workflow | Workflow e integrazioni, anche agentiche | Dipendenza dichiarata; quick-start upstream basato su Docker |
| [Shevery](https://github.com/HmnDev-Tech/shevery) | Android bridge | API privilegiate Android e compatibilità Shizuku/rish | Installata secondo l'utente, **14.6.1**; non aggiornare senza indicazione |
| [Rizzo-PII](https://github.com/Rizzo-AI-Academy/rizzo-pii) | Privacy/PII | Pseudonimizzazione locale reversibile di dati personali italiani | Dipendenza dichiarata; Android/Termux non verificato |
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

## Dipendenza TermSearch

TermSearch è una **dipendenza esterna di Termoose**, indipendente e con repository e ciclo di rilascio propri. Repository: [DioNanos/termsearch](https://github.com/DioNanos/termsearch), versione 0.3.16, Apache-2.0, Node.js >=18, Express come unica dipendenza npm diretta. Il codice contiene già provider multipli, Brave, SearXNG, client OpenAI-compatible e orchestratore AI a due fasi. La parte Termoose (d1, AILO, Obsessive, Qwen e Quick/Balanced/Deep) è da integrare nel progetto esistente.

- Qwen3.5-0.8B Q4_0: endpoint locale storico 127.0.0.1:8093, contesto 8192, GPU offload 99, reasoning attivo; dettagli in docs/WEB_SEARCH.md.
- AILO-152M-v2-ITA e Obsessive-1.7B erano ancora da scaricare/installare nella verifica del 25 novembre.
- Brave: pianificato; l'upstream può contenere codice/hook parziali, ma configurazione, attivazione e test nel setup locale non sono confermati. Tavily: pianificato e non integrato nel codice v0.3.16 esaminato né nel setup locale. L'utente ha chiarito il 26 novembre 2026 che nessuno dei due è ancora integrato nel proprio TermSearch. Non presentarli come provider attivi. SearXNG e Mojeek risultano opzionali nel codice upstream esaminato; gli altri provider sono elencati in docs/WEB_SEARCH.md.
- SQLite e JSONL sono opzioni di persistenza discusse, non dipendenze attuali.
- Requisito: conservare URL, snippet, data, provider e provenienza per ogni evidenza anche dopo deduplicazione e sintesi.

## Notex direttamente su Termux

Notex ([smallnest/notex](https://github.com/smallnest/notex)) è stato selezionato come dipendenza esterna indipendente per notebook documentali e interrogazione delle fonti, con l'obiettivo di sostituire localmente NotebookLM. Il deployment scelto è Termux nativo, senza Docker/PRoot; Notex resta un processo separato e non viene vendorizzato. Termoose mantiene la titolarità della selezione dei modelli, dei provider e delle credenziali.

**Gate tecnici emersi dall'ispezione upstream (branch master, ultimo push GitHub 2026-03-23):**
- `go.mod` dichiara Go 1.25.0, mentre il badge README dichiara Go 1.23+.
- `go.mod` contiene `replace github.com/smallnest/langgraphgo => ../../`, che non è risolvibile in modo riproducibile da un clone indipendente senza intervento.
- L'API esterna `/api/v1` usa HashID; non offre un token servizio dedicato. OAuth/test mode non saranno abilitati come scorciatoia di produzione.
- Il codice ispezionato in `backend/vector.go` conserva i chunk in una slice in memoria e applica matching lessicale/carattere; non dimostra un indice vettoriale persistente né embedding semantici, nonostante le opzioni di configurazione presenti.
- Il server predefinito ascolta su `0.0.0.0`; il deployment Termoose deve vincolarlo a `127.0.0.1`.
- Alcune funzioni possono invocare provider esterni specifici (Gemini/immagini/servizi ausiliari). Devono essere disabilitate o ricondotte a provider autorizzati da Termoose prima dell'uso con documenti privati.

Il primo rilascio è quindi un **pilot gated**, non una dichiarazione di RAG semantica pronta. Versione/commit, compatibilità Go/Termux, patch auth, API chat e limiti RAG devono essere verificati prima dell'installazione. Dettagli: [NOTEX_TERMUX_INTEGRATION_DESIGN.md](NOTEX_TERMUX_INTEGRATION_DESIGN.md).
 
## SearXNG direttamente su Termux

Repository di riferimento: [LukasSR04/SearXNG-Termux-Android-noRoot](https://github.com/LukasSR04/SearXNG-Termux-Android-noRoot). Fornisce una guida e script per installare SearXNG su Android con Termux nativo, senza `proot-distro`, usando un ambiente Python virtualenv. Include script di installazione, avvio e arresto e integrazione opzionale con Termux:Widget. È un riferimento pianificato: non è stato installato né testato sul dispositivo Termoose. Prima dell'adozione andranno verificati requisiti, compatibilità, sicurezza dello script, porte, configurazione e modalità di esposizione dell'istanza. Licenza del repository guida: CC BY 4.0; SearXNG mantiene la propria licenza AGPLv3.

## Hosting e migrazione Git

- [GitHub](https://github.com): remote attuale del repository Termoose.
- [Gitea](https://github.com/go-gitea/gitea) + [Disroot](https://disroot.org): destinazione pianificata per la migrazione futura, preservando la cronologia Git. Non è stata eseguita.

## Dipendenze pianificate o opzionali

| Componente | Ruolo | Stato |
|---|---|---|
| [Liara Toolkit](https://github.com/adoslabsproject-gif/Liara-toolkit) | Riferimento per agente personale locale | Studio del ciclo ReAct, tool calling vincolato GBNF, registro strumenti, consenso, MCP dinamico e memoria cifrata | Solo riferimento; non adottato né vendorizzato; licenza PolyForm Noncommercial 1.0.0 |
| [Freebuff2API](https://github.com/Quorinex/Freebuff2API) | Gateway OpenAI-compatible alternativo | Valutato, non adottato |
| [freebuff-9router](https://github.com/0xgetz/freebuff-9router) | Adapter Freebuff/Codebuff e 9router | Valutato, non adottato |
| llama.cpp-spark | Fork per Spark-X | Checkout storico; URL remoto non presente |
| timestral.cpp | Runtime separato per Timestral-209M | Pianificato; upstream da identificare |
| Transformers / ONNX Runtime | Runtime candidato per Rizzo-PII | Opzionale, non installato secondo le fonti |
| SQLite | Persistenza locale/caching per servizi | Candidato, non decisione definitiva |
| [Brave Search API](https://api.search.brave.com/app/documentation) | Motore TermSearch | Pianificato; non integrato nel setup locale; codice upstream parziale da verificare |
| [Mojeek Search API](https://www.mojeek.com/services/api/) | Motore TermSearch | Opzionale, supportato dal codice |
| [SearXNG](https://github.com/searxng/searxng) | Metaricerca self-hosted | Backend opzionale previsto per TermSearch |
| [SearXNG-Termux-Android-noRoot](https://github.com/LukasSR04/SearXNG-Termux-Android-noRoot) | Guida e script Termux | Pianificato; installazione non eseguita |
| [rendergit](https://github.com/karpathy/rendergit) | Utility di review repository | Ispezione dell’albero completo e controllo dei contenuti prima del rilascio su Termux | Pianificato per review e preparazione deployment; non esegue il deployment |
| [MongoDB Atlas CLI](https://github.com/mongodb/mongodb-atlas-cli) | CLI cloud database | Gestione di progetti, cluster e risorse MongoDB Atlas | Rimandato alla fase RAG; non serve ora e non sostituisce driver/queries applicative |
| [ThothDock](https://github.com/Lord1Egypt/ThothDock) | Container engine Android | Ambiente Docker-compatibile userspace basato su PRoot | Parcheggiato, bassa priorità; compatibilità workload da testare |
| [FluxLinux](https://github.com/zenithblue-oss/fluxlinux) | Ambiente Linux Android | Workstation Linux separata con PRoot/Chroot e desktop X11 | Parcheggiato, bassa priorità; non è un'estensione diretta del Termux esistente |
| DuckDuckGo | Fonte di ricerca | Opzionale |
| [LanguageTool](https://github.com/languagetool-org/languagetool) | Correzione grammaticale/stilistica | Valutato per self-hosting, non adottato |
| [SayWhen](https://github.com/dmi3dmi3/saywhen) | Riferimento esplorativo per parsing locale di frasi in eventi Android | Conversazione 19-11 basata sul README upstream; nessuna decisione di adozione Termoose e nessuna integrazione diretta Tasks.org documentata |

- **Liara Toolkit — riferimento per tool calling e assistenza personale.** Il catalogo upstream documenta 30 strumenti integrati più strumenti MCP dinamici. Il ciclo dichiarato è ReAct fino a 5 passi, generazione vincolata da grammatica GBNF quando inizia una tool call, consenso per gli strumenti sensibili e ritorno del risultato come `<tool_response>`. Le aree utili da studiare per Termoose sono registry/catalogo degli strumenti, selezione contestuale dei tool, guardie di consenso, integrazioni Android, agenda e memoria cifrata/ricerca semantica. È una base di studio per replicare il protocollo nel runtime Node.js di Termoose. La model card ufficiale di [Liara-EuroLLM-1.7B](https://huggingface.co/adoslabs/liara-eurollm-1.7b) dichiara esplicitamente il fine-tuning sul dominio Liara e il formato ChatML con `<tool_call>` JSON: la compatibilità è intenzionale e documentata, da verificare con test end-to-end nel runtime Termoose. La proposta e il perimetro delle integrazioni sono formalizzati in [LIARA_INTEGRATION_PROPOSAL.md](LIARA_INTEGRATION_PROPOSAL.md). **Licenza:** il codice è PolyForm Noncommercial 1.0.0; i modelli e LoRA sono proprietari e non sono concessi per redistribuzione o riuso. Non copiare codice o pesi senza verificare prima i termini applicabili.

## Elementi valutati ma non dipendenze correnti

- **Mirage:** valutato per unificare filesystem e fonti remote; non necessario per l'attuale collegamento Goose-Termux. Potrà essere rivalutato per la knowledge base.
- **proot-distro / Alpine:** proposta storica superata dalla decisione di mantenere il runtime su Termux.
- **Tasks.org:** discusso come applicazione separata; SayWhen è registrato autonomamente. Nessuno dei due sostituisce l'integrazione GTD documentata con Mindwtr.

## Note di valutazione

- **rendergit — utility di review e preparazione al rilascio.** Oltre a esplorare repository upstream, sarà usato quando Termoose sarà maturo per ispezionare l'albero completo, controllare cosa includere e preparare il deployment su Termux. Non sostituisce gli script di installazione, configurazione, migrazione o avvio: il deployment deve restare ripetibile e verificabile.
- **MongoDB Atlas CLI — dipendenza della futura fase RAG.** La terremo da parte per amministrare Atlas, cluster e indici Search/Vector Search quando attueremo la RAG. Per ora non va installata; non sostituisce il driver MongoDB né il codice applicativo di retrieval.
- **CLI-Anything — prima scelta rispetto a CLI Printing Press.** I prerequisiti upstream non includono Docker: indicano Python >=3.10, Click >=8, il software/repository target e un agente di coding supportato. La compatibilità Termux resta da verificare, soprattutto per dipendenze native e applicazioni target. L'integrazione con Goose è indicata come sperimentale/community e passa da un CLI provider.
- **CLI Printing Press — seconda scelta.** Non è un duplicato perfetto: genera artefatti Go e skill/MCP tramite un workflow dedicato. Lo terremo come alternativa quando servano proprio un binario Go, il suo processo di ricerca/validazione o la pubblicazione nella library.
- **ThothDock e FluxLinux — parcheggiati a bassa priorità.** ThothDock esplora container Docker-compatibili su Android senza root tramite PRoot; FluxLinux propone una workstation Linux più completa con desktop e stack di sviluppo. Sono possibili estensioni future, ma introducono un secondo ambiente operativo da valutare senza interferire con il Termux principale.
- **Shevery 14.6.1:** versione fissata su indicazione dell'utente; non aggiornare né inserire aggiornamenti tra le attività previste finché l'utente non comunica una nuova versione.

## Regole di gestione

1. Non vendorizzare repository upstream interi senza un motivo tecnico preciso.
2. Registrare URL, versione/tag/commit, licenza e ruolo.
3. Per checkout locali, recuperare remote e commit prima di fissare un pin.
4. Tenere segreti, file di configurazione privati, snapshot e dati personali fuori dal repository.
5. Distinguere sempre adopted, planned, evaluated e superseded.
6. Per servizi SaaS, registrare API/versione e policy dati, non trattarli come repository software.
