# TermSearch — sottoprogetto di ricerca web di Termoose

## Identità e repository

TermSearch è un **sottoprogetto di Termoose**, con repository e ciclo di sviluppo propri. Repository: [DioNanos/termsearch](https://github.com/DioNanos/termsearch). Checkout locale riportato: ~/termsearch. Versione installata/dichiarata nelle conversazioni: 0.3.16.

Il repository upstream è un'applicazione Node.js/Express già esistente, non uno scheletro da sostituire. La release v0.3.16 è Apache-2.0; package.json dichiara Node >=18 e una sola dipendenza diretta npm, Express. Il runtime Termux riportato il 25 novembre era Node v26.13.1 e npm 11.21.1. La branch main consultata in ricostruzione era al commit 21d9758e253f1ff9d7c5943e1935b453e5e61cf3; questo pin remoto non prova il commit del checkout locale.

La cronologia riferisce inoltre una modifica locale a max_tokens e il superamento di node --check src/ai/orchestrator.js. Non è stato possibile confrontare il working tree locale con il commit remoto: eventuali modifiche non committate/non pushate devono essere preservate e riconciliate, non sovrascritte dal contenuto GitHub.

## Cosa esiste già nel repository

### Ricerca

Il motore esistente esegue fan-out tra provider, merge, ranking per diversità di fonte, deduplicazione URL, cache L1 RAM e L2 su disco e streaming progressivo.

Provider zero-config riportati nel README/codice:
- DuckDuckGo, Wikipedia, Startpage, Qwant, Ecosia;
- GitHub API, Yandex, Ahmia, Marginalia.

Provider opzionali o pianificati:
- Mojeek API: provider opzionale riportato nel codice upstream;
- SearXNG: configurabile tramite URL nel codice upstream. Per una futura istanza locale su Android/Termux è registrata la guida [SearXNG-Termux-Android-noRoot](https://github.com/LukasSR04/SearXNG-Termux-Android-noRoot), non ancora installata o verificata sul dispositivo.
- Brave Search API: pianificato per l'integrazione nel setup locale. L'upstream può contenere moduli o hook parziali, ma non è confermata la configurazione, attivazione e verifica end-to-end nel checkout locale.
- Tavily Search API: pianificato; non risulta integrato nel codice v0.3.16 esaminato né nel setup locale.

**Stato confermato dall'utente il 26 novembre 2026:** né Brave né Tavily sono ancora integrati nel setup TermSearch utilizzato. Non descriverli come provider attivi/adottati; l'eventuale codice upstream va distinto dall'integrazione effettiva locale.

### AI e orchestrazione già presenti

Il codice contiene già:
- POST /api/ai-query: raffinamento query opzionale, classificazione intento e selezione di 2–3 motori;
- POST /api/ai-summary: flusso agentico in due fasi;
- fase 1: il modello seleziona gli URL da leggere;
- fetch controllato dei documenti;
- fase 2: sintesi basata sui contenuti recuperati;
- provider OpenAI-compatible generico, oltre a un ramo Anthropic;
- streaming SSE con eventi token, progress, step, error e done;
- cache documenti e risultati.

L'API /api/ai-summary esistente riceve {query, lang, results, session, stream}. La risposta JSON attuale restituisce summary, sites, fetchedCount, fetchedUrls, scoredResults e model. Il flusso SSE usa token/progress/step/error/done.

Il client AI esistente separa già message.reasoning_content dal contenuto in chiamata non-streaming e gestisce delta.reasoning_content e tag <think> nel percorso streaming. Tuttavia, il body delle richieste non espone ancora in modo generale chat_template_kwargs, reasoning_format o reasoning_budget. L'orchestratore usa un singolo ai.api_base e ai.model per query refinement e sintesi: non implementa ancora il routing per ruoli multipli né il Decision Engine d1.

Il prompt attuale di summary.js richiede testo libero con citazioni [F1]/[1] e un marcatore SITES_AI. Il prompt di sistema dell'orchestratore dice di non includere reasoning/thinking. Il nuovo contratto JSON 1.0 richiede quindi una modifica coordinata di prompt, parser, API e frontend. scoreResultsFromSummary attuale cerca URL testuali nel summary; con source_ids dovrà risolvere gli ID tramite il dossier evidenze, non cercare gli URL nel testo JSON.

### Sicurezza già presente

La release 0.3.16 documenta:
- mitigazione SSRF e DNS rebinding con validazione DNS agganciata alla connessione;
- blocco di IPv4-mapped IPv6 e indirizzi interni;
- validazione di ogni redirect;
- Host-header guard e same-origin check per le richieste che modificano lo stato;
- trust_proxy disabilitato per default;
- dipendenze aggiornate per vulnerabilità DoS/ReDoS, con npm audit riportato pulito nella release.

Queste protezioni vanno preservate durante l'integrazione dei nuovi modelli.

## Architettura Termoose concordata

- Modalità aggregatore: **hybrid**.
- Priorità iniziale: **Balanced**.
- d1-omni-600M: Decision Engine primario.
- d1-3B: fallback per confidenza insufficiente, schema non valido, conflitti, complessità o escalation.
- AILO-152M-v2-ITA: preparazione/raffinamento query italiane e supporto al percorso Quick.
- Obsessive-1.7B: specialista di ricerca fattuale in inglese, tramite gli strumenti/provider di ricerca TermSearch.
- Qwen3.5-0.8B: estrazione universale delle evidenze, confronto, verifica, conflitti e sintesi finale in italiano.

Spark-X2.6-1.7B è stato escluso dall'architettura TermSearch. Non confonderlo con Spark-X2.6-4B citato in altri esperimenti Termoose.

### Stato dei modelli al 25 novembre 2026

**Qwen3.5-0.8B — installato e testato**
- GGUF: Qwen3.5-0.8B-Q4_0.gguf.
- Path riportato: ~/models/termsearch/Qwen3.5-0.8B-Q4_0.gguf.
- llama-server: 127.0.0.1:8093/v1.
- Alias: termsearch-qwen35.
- Contesto: 8192.
- GPU offload: -ngl 99.
- Reasoning attivo: `enable_thinking=true`, `reasoning_format=deepseek`; la build b12212 espone anche `--reasoning-budget` e `--reasoning-budget-message`.
- La conversazione recuperata del 25 novembre documenta un test riuscito con budget 512: 2.315 caratteri di `reasoning_content`, 208 di `content`, `finish_reason=stop`. Il test precedente senza budget controllato aveva consumato 11.378 caratteri di reasoning, zero content e terminato con `finish_reason=length`.
- Budget 1536: approvato dall'utente come obiettivo standard, con contesto 8192 e `max_tokens` almeno 3072; il tentativo di riavvio in quella chat fallì per porta 8093 già occupata. Quella conversazione non prova che 1536 fosse attivo. Eventuali prove successive vanno considerate separatamente e non sostituite da questa ricostruzione.
- `/health` ha restituito `status: ok` nel test storico. Il contratto JSON strutturato va comunque validato con test dedicati. Lo schema machine-readable è in `schemas/termsearch-output-v1.schema.json`; il tipo degli elementi in conflicts e limitations resta volutamente aperto finché non viene recuperato il contratto completo.

La sequenza completa di diagnosi, parametri, risultati e stato del riavvio è in [TERMSEARCH_QWEN_REASONING_2026-11-25.md](TERMSEARCH_QWEN_REASONING_2026-11-25.md).

**AILO-152M-v2-ITA — non installato nella verifica del 25 novembre**
- Repository: https://huggingface.co/xxrickyxx/Ailo152m-v2-ita.
- Q4_K_M, circa 102 MB, contesto dichiarato 512 token.
- Nessun endpoint, path o launcher locale registrato.

**Obsessive-1.7B — non installato nella verifica del 25 novembre**
- Repository: https://huggingface.co/banyohavlusu23/Obsessive-1.7B-GGUF.
- Q4_K_M, circa 1,1 GB.
- --jinja e temperatura 0 erano parametri proposti, non una configurazione testata.
- Fine-tune dichiarato English-only; non è documentata una qualità adeguata in italiano.
- Nessun endpoint o launcher locale registrato.

**Decision Engine**
- d1-omni-600M primario e d1-3B fallback sono decisioni architetturali.
- Endpoint storico previsto: http://127.0.0.1:8083/v1/systemone.
- Contratto discusso: state/questions → answers, con campi choice e noul.
- confidence < 0.5 era una soglia proposta/provvisoria, non una soglia certificata.
- Nessuna integrazione d1 risultava presente nel codice TermSearch esaminato il 25 novembre.

## Modalità Quick / Balanced / Deep

I budget iniziali proposti erano:
- Quick: 1 round, 1–2 query.
- Balanced: 2 round, 2–4 query.
- Deep: 3 round, 4–6 query.

Sono budget iniziali, non limiti rigidi.

**Regola di escalation accettata dall'utente:**
- Quick → Balanced se la revisione finale d1 è insoddisfacente.
- Balanced → Deep se il risultato resta insufficiente dopo il secondo round.
- Deep non ha un limite fisso: oltre il terzo tentativo continua se d1 ritiene utile proseguire, nel rispetto delle protezioni tecniche configurabili.

## Contratto JSON Qwen / AILO — versione 1.0

Schema concordato:
- schema_version: string;
- direct_answer: object con text:string e source_ids:string[];
- key_points: array di object con text:string e source_ids:string[];
- conflicts: array;
- limitations: array;
- insufficient_evidence: boolean.

Esempio:
{
  "schema_version": "1.0",
  "direct_answer": {
    "text": "Risposta diretta alla domanda.",
    "source_ids": ["F1"]
  },
  "key_points": [
    {
      "text": "Primo fatto documentato.",
      "source_ids": ["F1", "S1"]
    }
  ],
  "conflicts": [],
  "limitations": [],
  "insufficient_evidence": false
}

Regole di validazione:
- JSON valido e schema_version supportata;
- ogni source_id deve esistere nel dossier;
- ogni affermazione fattuale deve avere almeno una fonte;
- conflitti e insufficienza devono essere dichiarati, non nascosti;
- rifiutare output vuoti, troncati o con finish_reason=length;
- mantenere reasoning_content separato dal content finale.

I prompt sono stati denominati AILO-QUERY-IT-1.0, AILO-SUMMARY-IT-1.0, OBSESSIVE-RESEARCH-EN-1.0, QWEN-SUMMARY-IT-1.0, QWEN-SUMMARY-EN-1.0 e QWEN-EVIDENCE-1.0. I testi integrali dei prompt vanno ancora recuperati dal codice o ricostruiti; non considerarli già implementati.

## Gap di integrazione nel codice v0.3.16

1. Il provider AI è singolo: servono configurazioni distinte per d1, AILO, Obsessive e Qwen. La configurazione generica del repository parte da max_tokens=1200 e timeout_ms=90000; per Qwen il valore minimo concordato è 3072, quindi il preset Qwen deve sovrascrivere il default.
2. Il client OpenAI-compatible deve poter inviare i parametri Qwen necessari (thinking, reasoning format/budget) senza rompere gli altri provider. Il default corrente ai.max_tokens=1200 è inferiore al minimo Qwen concordato di 3072; il preset Qwen deve impostare esplicitamente il budget.
3. Il flusso corrente usa Qwen per selezionare URL e poi sintetizzare; il disegno Termoose assegna invece a Obsessive la ricerca fattuale e a Qwen l'estrazione/confronto/sintesi delle evidenze.
4. Manca l'integrazione d1 e il protocollo /v1/systemone.
5. Manca il routing Quick/Balanced/Deep e la politica di escalation d1.
6. Il JSON strutturato deve sostituire/integrare il summary libero, con validazione server-side.
7. Il contratto /api/ai-summary e gli eventi SSE vanno estesi mantenendo compatibilità con il frontend.
8. Tavily non risulta nel codice v0.3.16 esaminato. Brave può avere codice/hook upstream parziali, ma né Brave né Tavily sono configurati, attivati e testati nel setup locale; SearXNG è riportato come configurabile nell'upstream.
9. Il repository usa cache RAM/disco; SQLite e JSONL sono proposte di persistenza aggiuntiva, non dipendenze già presenti.
10. Il codice discusso per tool-calling e routing multi-modello era proposta, non patch applicata e testata.
11. La suite test presente nella tree v0.3.16 contiene test per host guard e SSRF guard; non risultano test dedicati all'AI orchestrator, allo schema JSON o all'escalation.

## Persistenza e osservabilità

- Esistono cache L1 RAM e L2 disco per risultati e documenti.
- SQLite e JSONL sono opzioni discusse per indice, dossier, decisioni e audit trail; non sono dipendenze attuali del package.
- Ogni evidenza deve mantenere provider, query, URL, titolo, snippet, data e identificatore stabile.
- La deduplicazione URL deve conservare tutte le fonti che hanno trovato la stessa pagina, non eliminare la provenienza.
- La sintesi deve riferirsi a ID di evidenza stabili, non a posizioni variabili nell'elenco.

## Ultima proposta d1 shadow — 26 novembre 2026

La conversazione TermSearch (14) documenta un audit del codice esistente e una proposta incrementale per interrogare d1 su TS-D01 (intento) in modalità shadow, senza influenzare il flusso di ricerca. L'ultimo messaggio chiede esplicitamente l'autorizzazione dell'utente; nell'export non compare una risposta affermativa né una patch successiva. Questa integrazione **non è autorizzata e non va descritta come implementata**.

## Stato della ricostruzione

**[ESISTENTE NEL REPOSITORY]** motore di ricerca multi-provider, ranking/deduplica, cache, fetch con SSRF guard, query refinement, sintesi AI in due fasi, SSE, client OpenAI-compatible.  
**[TESTATO LOCALMENTE NELLE CONVERSAZIONI]** Qwen3.5-0.8B su 8093, Q4_0, contesto 8192, GPU 99, reasoning attivo; endpoint health OK.  
**[DECISO MA NON INTEGRATO]** d1 router, AILO e Obsessive come ruoli separati, Quick/Balanced/Deep, escalation, schema JSON 1.0.  
**[DA FARE]** prima preservare e confrontare il checkout locale, poi integrare e testare Brave e Tavily nel setup TermSearch; successivamente implementare il routing multi-modello in modo incrementale dentro il repository esistente, con test e senza audit live del telefono in questa fase.


## Crawling e scraping — requisiti e direzione architetturale (28 novembre 2026)

Questa sezione registra i requisiti emersi per completare l'acquisizione delle pagine. È una direzione di progettazione e un perimetro di valutazione: **non** dichiara selezionati, installati o integrati i candidati elencati.

### Priorità confermate

1. **Local-first:** il percorso ordinario deve funzionare senza servizi cloud a pagamento.
2. **Efficienza:** fetch e parsing leggeri sono il percorso predefinito; browser headless e crawling profondo si attivano soltanto quando il caso lo richiede.
3. **Copertura completa:** pagine statiche, siti complessi e contenuti JavaScript devono essere coperti dallo stack. La copertura JavaScript è un requisito non negoziabile, ma non implica rendering browser per ogni URL.
4. **Qualità e provenienza:** conservare URL canonico, titolo, metadati, contenuto estratto, timestamp, origine/provider e collegamento stabile al dossier evidenze.
5. **Sicurezza:** SSRF/DNS rebinding, redirect, destinazioni private, limiti di byte/tempo/profondità/concorrenza, rate limit e policy di accesso devono essere controllati deterministicamente.
6. **Modularità e manutenibilità:** componenti sostituibili tramite adapter; preferire progetti mantenuti, licenze compatibili e installazione riproducibile su Android ARM64/Termux senza root.
7. **Cloud selettivo:** usare servizi remoti quando migliorano materialmente copertura o affidabilità, con quote, costi e trasferimento dati espliciti.

### Architettura top-down adattiva

Il sistema da progettare è una pipeline a livelli, non un singolo crawler monolitico:

1. **Planner / policy:** valuta la richiesta e assegna un profilo operativo (fetch singolo, estrazione, rendering browser, crawl multi-pagina o servizio cloud).
2. **Fetch HTTP leggero:** primo tentativo per HTML e risorse accessibili senza JavaScript.
3. **Estrazione:** parsing, pulizia e normalizzazione del contenuto, preservando metadati e provenienza.
4. **Escalation browser:** rendering headless solo se il fetch leggero produce una pagina vuota/incompleta, richiede JavaScript o non espone il contenuto utile.
5. **Crawling controllato:** scoperta di link, sitemap e paginazione solo quando la richiesta richiede più pagine; limiti espliciti di dominio, profondità, numero di URL e budget.
6. **Fallback cloud:** provider come Firecrawl per casi in cui i percorsi locali falliscono, sono troppo costosi in risorse o non raggiungono il contenuto.
7. **Dossier e cache:** normalizzazione, deduplicazione senza perdere le provenienze multiple, cache e output strutturato consumabile da TermSearch.

### Ruolo adattivo di d1

**Direzione proposta da validare:** riutilizzare il Decision Engine d1 già previsto in TermSearch (d1-omni-600M primario, d1-3B fallback) per scegliere il livello minimo sufficiente della pipeline e per decidere eventuali escalation o stop.

d1 può ricevere segnali compatti e non il contenuto integrale della pagina: tipo di richiesta, URL/host, esito HTTP, content-type, dimensione, segnali di contenuto vuoto o incompleto, presenza di indicatori JavaScript, numero di link candidati, errori e budget residuo. Può restituire un piano strutturato con azione, motivazione sintetica, limiti suggeriti e condizioni di escalation.

Esempi di decisione: non avviare un browser per un articolo già estratto correttamente; passare al rendering se la risposta è solo uno shell HTML; avviare un crawl limitato se l'utente chiede una sezione o un intero sito; usare Firecrawl se il percorso locale non riesce e la policy consente l'egress.

**Confine inderogabile:** d1 è un pianificatore, non un'autorità di sicurezza. Non può ampliare allowlist, superare limiti massimi, autorizzare host privati, disabilitare controlli SSRF/robots o decidere autonomamente l'invio di dati sensibili a servizi cloud. Il codice deterministico applica policy, tetti e validazione dello schema; output d1 invalido, timeout o bassa confidenza comportano fallback conservativo (fetch leggero o stop), non escalation permissiva. Il modello non deve ricevere segreti né contenuti non necessari.

La proposta è coerente con le decisioni generali D-003 (d1 non è autorità di sicurezza), D-004 (routing gerarchico) e D-006 (budget adattivo). Non costituisce ancora una nuova integrazione d1 né autorizza l'attivazione dello shadow mode già menzionato sopra.

### Candidati aggiunti al perimetro di valutazione

- **Firecrawl API (piano gratuito dichiarato):** candidato cloud per Search/Scrape/Crawl/Map/Extract e fallback per pagine o siti difficili. Quote, rate limit, costo per pagina, trattamento dei dati e disponibilità effettiva dei singoli endpoint devono essere verificati al momento della selezione. Non è un componente adottato.
- **[lightpanda-termux](https://github.com/cimon-bkr/lightpanda-termux):** progetto di packaging/avvio Termux da esaminare per verificare compatibilità reale ARM64, dipendenze, stabilità e uso come renderer browser on-demand. Non equivale a una decisione di adottare Lightpanda.
- **[claw-termux-agent](https://github.com/apravint/claw-termux-agent):** progetto da ispezionare per eventuali componenti riutilizzabili di crawling, scraping o orchestrazione. Nessun riuso è ancora verificato.

Questi candidati si aggiungono alle alternative da confrontare nel report (fra cui Exa, Tavily, Brave Search, Jina Reader, Scrapy, Crawlee, Crawl4AI, Playwright, parser HTML e strumenti di estrazione). La lista è un perimetro di ricerca, non una shortlist né una raccomandazione.

### Stato e gate di selezione

Prima di scegliere lo stack occorre: verificare sorgenti e manutenzione upstream; licenza; installabilità Termux/ARM64; consumo RAM/CPU/rete; copertura JS; qualità dell'estrazione; controlli di crawling; limiti e prezzi cloud; testare il comportamento con un corpus riproducibile. La selezione finale dovrà privilegiare il minor numero di componenti che copre i casi d'uso, con escalation misurabile e fallback espliciti.


## Mappatura funzionale delle opzioni crawling/scraping (28 novembre 2026)

Questa mappa precede deliberatamente la valutazione di pro e contro. Descrive le aree funzionali dichiarate da documentazione e README upstream; non costituisce una verifica pratica di qualità, prestazioni o compatibilità Termux.

### Inventario e copertura primaria

| Opzione | Ricerca/discovery | Fetch | Rendering JS | Estrazione/normalizzazione | Crawl multi-pagina | Natura |
|---|---|---|---|---|---|---|
| Exa | Search API | Contents/Search con contenuti | Gestito | Testo, highlights, summary, JSON schema, metadata | Subpages | API cloud integrata |
| Tavily | Search | Extract/Crawl | Gestito dal servizio | Contenuto estratto, chunk e Markdown | Crawl e Map | API cloud integrata |
| Brave Search | Web Search; LLM Context | Passaggi da indice | Non è la funzione principale | Passaggi rilevanti pre-selezionati | No | API di ricerca/context |
| Jina Reader | SERP tramite s.jina.ai | Reader su URL | Gestito dal servizio | Testo leggibile per LLM, immagini descritte | Non è un crawler general-purpose | API cloud di lettura |
| Firecrawl | Search | Scrape | Gestito | Markdown, HTML, JSON strutturato | Crawl e Map | API cloud integrata |
| fastCRW / CRW | Search | Scrape | Renderer configurabili; cloud gestisce rendering/proxy | Markdown, HTML, link, screenshot, JSON schema | Crawl e Map | Engine Rust locale + API cloud |
| httpx | No | Client HTTP sync/async, HTTP/1.1 e HTTP/2 | No | No | No | Libreria di trasporto |
| requests | No | Client HTTP sync | No | No | No | Libreria di trasporto |
| BeautifulSoup | No | No | No | Parsing e navigazione DOM HTML/XML; regole definite dal codice chiamante | No | Parser |
| Trafilatura | Discovery/download di base | Download semplice disponibile; riceve anche HTML | No | Estrazione automatica del contenuto principale, metadata, commenti e Markdown | Funzioni di crawling/discovery di base | Estrattore di contenuto |
| Scrapy | Link discovery tramite spider | Downloader e scheduler | Non nativamente | Selector/pipeline definiti dall'applicazione | Sì | Framework crawler |
| Crawlee | Link discovery | HTTP crawler | Sì, Playwright/Puppeteer | Handler, parser e storage configurabili | Sì | Framework crawler/browser automation |
| Crawl4AI | URL seeding, sitemap, domain mapping | Sì | Sì | Markdown, filtri, CSS/XPath/LLM JSON extraction, chunking | Sì, BFS/DFS/best-first e adaptive crawl | Framework scraping/crawling |
| Spider (spider-rs) | Link discovery | HTTP-first | Chrome opzionale quando necessario | Contenuto e formati strutturati/Markdown | Sì | Engine crawler Rust |
| Playwright | No | Attraverso il browser | Sì | DOM tramite script/selector | No, non fornisce da solo il crawler | Browser automation library |
| Lightpanda | Non è un search engine | Fetch e navigazione browser | Sì, JavaScript + DOM senza rendering grafico | DOM/API e script; richiede logica estrattiva | Non è un framework crawler completo | Browser headless |
| lightpanda-termux | — | — | Packaging/launcher per Lightpanda in Termux | — | — | Adattamento di installazione, non motore separato |
| markdown-crawler | Link discovery | HTTP via requests | Non documentato; User-Agent browser-like non equivale a esecuzione JS | HTML→Markdown con BeautifulSoup/markdownify | Sì, ricorsivo con profondità/path/domain configurabili | Crawler CLI semplice |
| claw-termux-agent | Search | Scrape HTTP dichiarato | Non documentato | Markdown e sintesi AI locale/API | Monitoraggio periodico di URL; non documentato un crawler general-purpose | CLI/daemon agentico Termux |

### Sovrapposizioni principali

1. **Ricerca web:** Exa, Tavily, Brave, Jina Reader (SERP), Firecrawl e fastCRW. La sovrapposizione è solo parziale: Brave è soprattutto indice/search e LLM Context; gli altri combinano in misura diversa ricerca e recupero dei contenuti.
2. **Lettura di una singola URL:** Exa Contents, Tavily Extract, Jina Reader, Firecrawl Scrape, CRW Scrape e il percorso locale HTTPX/Requests + parser/estrattore. È l'area con la maggiore sovrapposizione tra servizi cloud e pipeline locale.
3. **Crawling di un sito:** Tavily Crawl/Map, Exa Subpages, Firecrawl Crawl/Map, CRW Crawl/Map, Scrapy, Crawlee, Crawl4AI, Spider e markdown-crawler. Non sono equivalenti per gestione di code, profondità, persistenza, rendering e controlli.
4. **JavaScript/browser:** Playwright è il driver; Lightpanda e Chromium sono browser/runtime; Crawlee e Crawl4AI orchestrano il browser; Spider può passare da HTTP a Chrome. Firecrawl, Exa, Tavily e Jina offrono la capacità come servizio remoto, senza esporre necessariamente il browser sottostante.
5. **Estrazione e pulizia:** Trafilatura, BeautifulSoup, i generatori Markdown di Crawl4AI/Firecrawl/CRW e le funzioni di lettura di Exa/Jina si sovrappongono sul risultato, ma non sul metodo: parser DOM, estrattore semantico locale e servizio gestito sono livelli diversi.
6. **Integrazione Termux:** claw-termux-agent è una CLI/daemon che combina ricerca, scrape, sintesi e monitoraggio; lightpanda-termux è solo packaging del browser. Entrambi vanno valutati come progetti integrabili, non come sostituti diretti dei componenti elementari.

### Complementarità architetturali

- **Trasporto + parsing:** HTTPX oppure Requests acquisisce la risposta; BeautifulSoup naviga il DOM; Trafilatura estrae il testo principale. Sono livelli complementari, non tre crawler alternativi.
- **Crawler + estrattore:** Scrapy/Crawlee/Spider possono occuparsi di discovery, code, fetch e limiti; Trafilatura o un parser specializzato può occuparsi dell'estrazione del contenuto.
- **Browser + orchestratore:** Playwright o Lightpanda forniscono il runtime browser; un crawler/orchestratore decide quando usarlo, quali URL visitare e come applicare limiti.
- **Locale + cloud:** la pipeline locale copre il percorso predefinito; Exa/Tavily/Firecrawl/CRW/Jina possono essere adapter remoti per contenuti non raggiungibili localmente, previa policy di egress.
- **Ricerca + acquisizione:** un provider di search può individuare URL; un fetcher/reader li acquisisce; un crawler esplora le pagine collegate. Alcuni servizi integrano più passaggi, ma TermSearch può mantenerli separati.

### Precisazioni e limiti della mappa

- “Spider” è qui interpretato come [spider-rs/spider](https://github.com/spider-rs/spider), crawler Rust. Se l'opzione originaria indicava un altro progetto chiamato Spider, la riga va corretta.
- “CRW/FastCRW” è interpretato come [fastcrw/crw](https://github.com/fastcrw/crw).
- Il README di [lightpanda-termux](https://github.com/cimon-bkr/lightpanda-termux) dichiara stato preview e non test su un telefono reale: l'esistenza del pacchetto non prova la compatibilità sul dispositivo Termoose.
- Il README di [claw-termux-agent](https://github.com/apravint/claw-termux-agent) dichiara scraping leggero, ricerca, conversione Markdown, sintesi e monitoraggio; non documenta un browser JavaScript o un crawler profondo. Le capacità effettive del codice non sono state ancora sottoposte ad audit.
- Le capacità cloud sono quelle dichiarate dalle rispettive documentazioni e possono dipendere dal piano e dalla versione API. Prezzi, quote, licenze, manutenzione, qualità e prestazioni restano fuori da questa mappa e saranno valutati nella fase successiva.
- La mappa non certifica che i componenti siano installabili su Android ARM64/Termux, né che siano già integrati in TermSearch.

### Fonti upstream consultate

- [Exa Contents](https://exa.ai/products/contents)
- [Tavily API skills — Crawl/Map](https://github.com/tavily-ai/skills)
- [Brave Search API](https://api-dashboard.search.brave.com/app/documentation/web-search)
- [Jina Reader](https://jina.ai/en-US/reader/)
- [Firecrawl docs](https://github.com/firecrawl/firecrawl-docs)
- [fastCRW](https://github.com/fastcrw/crw)
- [HTTPX](https://www.python-httpx.org/) · [Requests](https://docs.python-requests.org/en/latest/)
- [BeautifulSoup](https://www.crummy.com/software/BeautifulSoup/bs4/doc/) · [Trafilatura](https://trafilatura.readthedocs.io/en/stable/)
- [Scrapy](https://docs.scrapy.org/en/master/topics/architecture.html) · [Crawlee](https://github.com/apify/crawlee) · [Crawl4AI](https://github.com/unclecode/crawl4ai)
- [Spider](https://github.com/spider-rs/spider) · [Playwright](https://playwright.dev/) · [Lightpanda](https://lightpanda.io/docs/)
- [lightpanda-termux](https://github.com/cimon-bkr/lightpanda-termux) · [markdown-crawler](https://github.com/paulpierre/markdown-crawler) · [claw-termux-agent](https://github.com/apravint/claw-termux-agent)
