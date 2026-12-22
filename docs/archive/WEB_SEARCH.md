# TermSearch — sottoprogetto di ricerca web di Termoose

**Stato F3:** storico, sostituito da `TERMSEARCH.md`; resta come provenienza della decisione D-015.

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
- ogni source_id deve esistere nel dossier;- ogni affermazione fattuale deve avere almeno una fonte;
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


## Mappatura funzionale delle opzioni crawling/scraping — revisione (28 novembre 2026)

Questa revisione sostituisce la mappatura precedente, che conteneva attribuzioni troppo generiche o non verificate. La prima classificazione è per aree funzionali; il punteggio successivo è una stima preliminare di idoneità a Termoose, non un benchmark né una prova di installazione sul telefono.

### Legenda

- **N**: funzione nativa/documentata.
- **O**: funzione opzionale o configurabile.
- **D**: ottenibile tramite dipendenza, companion o codice applicativo.
- **C**: funzione eseguita da un servizio cloud.
- **—**: non è una funzione propria del componente.
- **?**: documentazione o implementazione insufficiente per confermarla.

Aree: ricerca web; fetch URL; esecuzione JavaScript; automazione browser; parsing HTML/DOM; estrazione del contenuto principale; conversione Markdown/testo/JSON; crawling e discovery multi-pagina; orchestrazione (concorrenza, code, deduplica, limiti, ripresa); modalità di esecuzione.

### Matrice funzionale

| Progetto | Ricerca web | Fetch URL | JavaScript | Browser automation | Parsing HTML/DOM | Estrazione contenuto | Markdown / JSON | Crawl / discovery | Orchestrazione | Esecuzione |
|---|---|---|---|---|---|---|---|---|---|---|
| **Exa** | N | C | C/? | — | C | C | C: text, highlights, summary, output strutturato | —: non è crawler general-purpose | C: API/agent/websets, non crawl frontier locale | Cloud |
| **Tavily** | N | C | C/? | — | C | C | C: chunk/testo/Markdown | N: Crawl e Map | C: traversal gestito, depth/breadth/limit | Cloud |
| **Brave Search** | N | — | — | — | C | C: LLM Context fornisce chunk estratti dall'indice | C: testo, tabelle, codice e JSON nel contesto | — | — | Cloud |
| **Jina Reader** | N via s.jina.ai | C via Reader | C: browser engine e wait selector | —: non espone browser interattivo general-purpose | C | C | C: contenuto LLM-friendly/Markdown e JSON | —: SERP e lettura URL, non crawl siti | C | Cloud |
| **Firecrawl** | C: Search | C: Scrape | C; locale dipende dalla configurazione | C: actions/interact; non attribuire automaticamente tutto al self-host | C | C | C: Markdown, HTML, links, JSON schema, documenti | C: Crawl e Map | C; locale con stack/queue | Cloud o self-host Docker |
| **fastCRW / CRW** | N con provider; Docker standard integra SearXNG | N | O: renderer; profili diversi | O: companion crw-browse/browser tier secondo deployment | N | N | N: Markdown, HTML, links, screenshot e JSON secondo endpoint/capability | N: Crawl e Map | N: crawl asincrono, limiti configurabili | Engine Rust locale/self-host + cloud |
| **HTTPX** | — | N: client sync/async | — | — | — | — | — | — | D: pooling/async, non crawl scheduler | Libreria Python |
| **Requests** | — | N: client HTTP sync | — | — | — | — | — | — | D: sessioni/pooling, non crawl scheduler | Libreria Python |
| **BeautifulSoup** | — | — | — | — | N: parsing e navigazione DOM HTML/XML | D: selezione/regole da scrivere; non è main-content extractor | D: output costruito dal chiamante | — | — | Libreria Python |
| **Trafilatura** | — | N: download URL e input HTML | — | — | N: parsing integrato | N: main text, metadata e struttura; fallback jusText/readability | N: TXT, Markdown, CSV, JSON, HTML, XML/TEI | N/O: feeds, sitemap e crawling focused/link-following | O: parallelismo, deduplica URL, politeness | Libreria/CLI Python |
| **Scrapy** | — | N: downloader | D: integrazione browser esterna, es. Playwright | D | N: selector XPath/CSS | D: regole spider/item pipeline | N/D: feed export; schema definito dall'app | N: crawling general-purpose | N: engine, scheduler, queue, middleware, pipeline | Framework Python |
| **Crawlee** | — | N: Cheerio/HTTP crawler | O: Playwright/Puppeteer crawler | O: browser crawler | N/D: Cheerio o DOM browser | D: handler e strategie applicative | D: storage/export configurabile | N: request queue e link discovery | N: queue, storage, retry, concurrency | Framework Node.js/Python |
| **Crawl4AI** | — | N | N: browser Playwright | O: interazioni, wait, scroll e script | N | N: filtri, CSS/XPath e strategie scraping | N: Markdown, HTML, output strutturato/LLM | N: crawl, sitemap, link discovery | N: dispatcher, batch, cache e limiti | Framework Python/Docker; cloud separato |
| **Spider (spider-rs)** | — | N: HTTP-first | O: feature Chrome; modalità smart HTTP→Chrome | O: Chrome/CDP secondo feature | N | N/D: dati pagina; estrazione specifica configurabile | N: raw, text, CommonMark/Markdown, XML, JSON/serde, WARC secondo modulo | N: crawler multi-pagina e link discovery | N: concurrency, depth, budget, delay, robots, streaming | Engine Rust locale; cloud non necessario |
| **Playwright** | — | N: navigazione browser | N | N: click, form, scroll, eventi, screenshot | N: DOM/selector/script | D: logica applicativa | D: output costruito dal chiamante | —: non è crawler | D: queue, limiti e persistenza a carico chiamante | Libreria browser; supporto dipende dalla piattaforma |
| **Lightpanda** | — | N | N: runtime JS e DOM, Web API parziali | N/O: CDP, click e form; compatibilità driver in evoluzione | N | D: script/selector del chiamante | N/O: dump HTML/Markdown, DOM/script | —: non è crawler general-purpose | D | Browser headless locale senza rendering grafico |
| **lightpanda-termux** | — | — | D: installa/avvia Lightpanda | D: tramite Lightpanda/CDP | — | — | — | — | — | Installer/launcher Termux, non motore separato |
| **markdown-crawler** | — | N: usa Requests | —: User-Agent browser-like non esegue JS | — | N: BeautifulSoup | D: selettore CSS target-content, non estrazione semantica general-purpose | N: Markdown per pagina via markdownify | N: ricorsivo, depth/path/domain, ripresa | N: threading, resume, filtri | CLI/libreria Python |
| **claw-termux-agent** | N: scraping HTML DuckDuckGo | N: fetch HTTP | — nel codice ispezionato | — | N: BeautifulSoup | D: regole semplici su titoli, paragrafi e link | N: Markdown rudimentale; sintesi AI separata | —: monitor URL periodico, non crawler link | N limitata: daemon/log/notification | CLI/daemon Python |

### Lettura delle sovrapposizioni

**Ricerca web**
- Exa, Tavily, Brave, Jina, Firecrawl e CRW possono fornire risultati di ricerca, ma non sono intercambiabili.
- Brave LLM Context è distinto dal Web Search tradizionale: restituisce chunk estratti e metadati per grounding LLM. Non è un crawler.
- Exa Search può allegare testo, highlights e summary; Exa Contents recupera URL forniti dal chiamante. La documentazione API consultata non espone un endpoint di crawling general-purpose: il campo subpages non equivale a un crawl engine.
- Tavily ha endpoint distinti Search, Extract, Crawl e Map: traversal gestito dal servizio.
- Jina separa s.jina.ai (SERP) da r.jina.ai (lettura URL); Reader permette selezione del browser engine e attese su selettori, ma non è un framework browser interattivo controllato dal client.
- Firecrawl Search può restituire risultati con contenuto acquisito; Search, Scrape, Crawl, Map e Interact sono funzioni distinte.

**Fetch, parsing ed estrazione**
- HTTPX/Requests scaricano la risposta. BeautifulSoup interpreta il markup. Trafilatura estrae il contenuto editoriale principale. Sono livelli complementari.
- Trafilatura è più di un parser: include download, scoperta da feed/sitemap, crawling focused e un estrattore semantico con fallback.
- markdown-crawler usa Requests, BeautifulSoup e markdownify: è un piccolo crawler pronto all'uso, ma non aggiunge un motore JS.
- claw-termux-agent dichiara scraping e ricerca; l'ispezione del codice mostra una pipeline essenziale, non un crawler/browser avanzato.

**Crawling**
- Scrapy, Crawlee, Crawl4AI, Spider e CRW sono i candidati con un vero motore di crawling.- Scrapy e Crawlee sono framework: il comportamento di estrazione è scritto dall'applicazione. Crawlee è interessante nell'ecosistema Node.js.
- Crawl4AI integra browser, crawling, Markdown e strategie di estrazione; la sua ampiezza comporta una dipendenza consistente da Python e browser.
- Spider è un crawler Rust locale, HTTP-first, con Chrome opzionale. Non richiede Spider Cloud per il crawling locale.
- CRW separa il percorso single-binary minimale dai deployment Docker: il single binary non include automaticamente JS rendering né Search; il Docker standard integra Lightpanda e SearXNG, mentre Chrome/stealth richiedono profili ulteriori.

**JavaScript e browser**
- Playwright è un driver/browser automation framework, non crawler né search engine.
- Lightpanda è un browser headless senza rendering grafico, con JavaScript e DOM, ma copertura Web API parziale.
- lightpanda-termux scarica il binario ufficiale Linux ARM64 e lo esegue tramite glibc-runner; il README segnala stato preview e test non ancora effettuati su un telefono reale. È un rischio da verificare, non compatibilità Termux già acquisita.
- Spider usa Chrome come feature opzionale. CRW può usare Lightpanda e/o Chrome secondo deployment. Crawl4AI e Crawlee possono orchestrare browser tramite Playwright/Puppeteer.

### Correzioni sostanziali rispetto alla mappa precedente

1. **Exa non è un crawler di siti.** Search + Contents coprono ricerca e recupero di URL, non una frontier di crawling general-purpose.
2. **Brave Search e Brave LLM Context vanno separati.** Il secondo fornisce contenuti/chunk pre-estratti dall'indice; non è un crawler.
3. **Jina Reader non è un crawler.** Offre lettura di URL e un endpoint SERP distinto.
4. **Tavily Crawl/Map sono API cloud**, non un motore locale.
5. **Firecrawl è open-source/self-hostable oltre che cloud.** Il self-host richiede Docker Compose e diversi servizi; non equivale a installare un singolo binario su Termux. Le funzioni cloud non vanno automaticamente attribuite al self-host.
6. **CRW single binary e CRW Docker non hanno la stessa copertura.** Single binary: scrape/crawl/map; Search richiede SearXNG configurato. Docker standard aggiunge SearXNG e Lightpanda; Chrome e stealth hanno profili ulteriori.
7. **Spider è locale e utilizzabile senza Spider Cloud.** Il percorso predefinito è HTTP; Chrome è opzionale.
8. **Lightpanda e lightpanda-termux sono due livelli distinti.** Il secondo è packaging Android/Termux e non prova ancora il funzionamento su un dispositivo reale.
9. **claw-termux-agent è stato controllato nel codice, non solo nel README.** Non risulta un browser headless, un crawler di link o un motore JS; la ricerca usa HTML DuckDuckGo e lo scraper usa fetch HTTP + BeautifulSoup.
10. **Trafilatura è un componente di crawling/discovery oltre che di estrazione.**
11. **Requests, HTTPX e BeautifulSoup sono primitive**, non alternative autonome ai crawler.

### Punteggio preliminare di idoneità a Termoose

Scala 1–5: stima del valore del componente nel ruolo corretto, considerando local-first, leggerezza, compatibilità Termux/Android ARM64, copertura utile, integrazione/manutenibilità e requisito JS a livello di stack. Non misura qualità effettiva dell'estrazione né performance sul OnePlus Nord 4. I punteggi con compatibilità non provata sono conservativi.

| Candidato | Fit preliminare | Ruolo in cui ha senso | Motivo / rischio principale |
|---|---:|---|---|
| **CRW locale** | **4.4** | Motore integrato scrape/crawl/map/extract | Copertura ampia, Rust e footprint dichiarato ridotto; single binary senza Search/JS pronto, Termux Android da verificare |
| **Spider locale** | **4.2** | Crawler HTTP-first | Motore locale completo e configurabile; compilazione Rust e Chrome opzionale possono complicare Android |
| **Trafilatura** | **4.5** | Estrattore principale + discovery leggera | Ottimo rapporto funzioni/peso e output; non risolve pagine JS |
| **Lightpanda + launcher Termux** | **3.6** | Renderer JS on-demand | Browser senza grafica; beta, Web API parziali, launcher non provato su telefono reale |
| **Crawlee** | **3.8** | Orchestrazione crawler Node.js | Integrazione naturale con TermSearch/Node e modularità; browser Playwright/Puppeteer su Termux è il rischio maggiore |
| **Scrapy** | **3.5** | Crawler HTTP maturo | Scheduler e pipeline robusti; Python/Twisted e JS demandato a integrazioni |
| **Crawl4AI** | **3.2** | Soluzione integrata browser + estrazione | Copertura funzionale alta; stack Python/browser e footprint/complessità elevati per il ruolo di default su telefono |
| **Playwright** | **3.3** | Browser automation separata | Copertura browser ampia; non è crawler e browser ufficiali su Termux non sono garantiti |
| **HTTPX** | **4.4** | Trasporto HTTP Python | Async, pooling e HTTP/2; utile solo se serve un componente Python, non per il backend Node esistente |
| **BeautifulSoup** | **4.1** | Parsing HTML di fallback | Semplice e leggero; non estrae da solo il testo principale |
| **Requests** | **3.8** | Trasporto HTTP sincrono | Semplice e maturo, ma ridondante se si sceglie HTTPX o fetch nativo Node |
| **markdown-crawler** | **3.0** | Crawler CLI elementare | Semplice, ma sovrappone funzioni ottenibili con Trafilatura/Spider e non gestisce JS |
| **claw-termux-agent** | **2.2** | Spunti/utility di monitoraggio | Target Termux e codice semplice; ricerca/scraping elementari, nessun JS o crawling general-purpose verificato |
| **Firecrawl self-hosted** | **2.4** | Server esterno/VPS, non telefono | Ampio set di funzioni, ma Docker Compose e servizi multipli; non adatto come default locale Termux |
| **Firecrawl Cloud** | **3.3** | Fallback remoto | Copertura ampia e interazione; cloud, quote e invio dei dati |
| **Exa** | **3.5** | Search + contenuti pronti per LLM | Riduce chiamate e parsing; cloud, niente crawl general-purpose |
| **Tavily** | **3.5** | Search + extract/crawl cloud | Copertura API ampia; cloud-only e costi/quote per pagine |
| **Brave LLM Context** | **3.8** | Ricerca e grounding remoto | Una richiesta fornisce contesto già estratto; non recupera URL arbitrari né esegue crawl |
| **Jina Reader** | **3.3** | Lettura remota URL / SERP | Conversione diretta in input LLM e opzioni browser gestite; non è crawler locale |

I punteggi non vanno sommati: diversi elementi sono livelli complementari e alcuni sono alternative nello stesso livello. HTTPX, BeautifulSoup e Trafilatura, per esempio, non competono con Spider nello stesso ruolo.

### Scrematura provvisoria per priorità

**Da portare alla fase di test locale**
1. **CRW**: prima prova come motore integrato; testare il binario ARM64 su Termux, il profilo single-binary, il renderer Lightpanda e il deployment Docker solo come confronto.
2. **Spider**: seconda prova come crawler locale alternativo, con HTTP-only e Chrome disabilitato; verificare build ARM64, RAM, CPU, throughput e output.
3. **Trafilatura**: prova come estrattore locale da affiancare ai crawler e come percorso leggero per pagine statiche/feed/sitemap.
4. **Lightpanda**: test isolato di compatibilità reale su Termux, memoria e siti di prova; nessuna adozione finché browser e launcher non superano test su dispositivo.
5. **Crawlee**: valutare come alternativa Node-first se CRW/Spider richiedono troppa integrazione o serve controllo più fine del flusso.
**Alternative specialistiche**
- Scrapy, se emerge la necessità di un crawler Python con scheduler/pipeline complessi.
- Crawl4AI, se la qualità di estrazione e la gestione delle pagine dinamiche valgono il costo operativo.
- Playwright, come browser driver alternativo solo se il runtime è installabile/gestibile; non come crawler autonomo.

**Provider remoti opzionali**
- Brave LLM Context per query fattuali con contenuto già pronto per il modello.
- Exa o Tavily per ricerca e acquisizione remota, in base ai test comparativi e alle quote.
- Jina Reader per conversione di URL specifiche in Markdown.
- Firecrawl Cloud come fallback quando il percorso locale non raggiunge la pagina.

**Da non adottare come nucleo**
- claw-termux-agent e markdown-crawler: non aggiungono copertura sufficiente rispetto ai componenti più solidi.
- Requests e HTTPX non vanno entrambi introdotti senza una ragione concreta. Nel backend TermSearch Node.js va prima valutato fetch nativo Node/undici; le librerie Python hanno senso solo se si introduce un servizio Python.
- BeautifulSoup è utile se serve parsing HTML custom; Trafilatura copre già parte del lavoro di estrazione.

### Stack candidato per la prova, non ancora decisione

La combinazione più coerente con le priorità è un'architettura a livelli:
- **fetch/crawl locale:** CRW oppure Spider (sceglierne uno dopo test comparativi);
- **estrazione contenuti:** Trafilatura come baseline e benchmark di qualità rispetto all'estrazione integrata;
- **JavaScript:** Lightpanda on-demand, subordinato alla verifica Termux reale; Chrome/Playwright non è il default;
- **ricerca:** mantenere l'aggregatore TermSearch e testare separatamente Brave LLM Context / Exa / Tavily come adapter remoti;
- **fallback cloud:** Firecrawl o altro provider soltanto quando il planner determina che il percorso locale non è sufficiente e la policy di sicurezza consente l'egress.

Non è una selezione finale. Prima di fissare lo stack servono prove riproducibili su un corpus comune: articolo statico, pagina SPA, pagina con lazy loading, sito con sitemap, paginazione, redirect, PDF e pagina bloccata. Misurare RAM idle/picco, CPU, tempo, bytes trasferiti, percentuale di testo utile, link scoperti, errori e consumo API.

### Fonti upstream verificate

- Exa: [Search API](https://exa.ai/docs/reference/search) · [API docs](https://exa.ai/docs)
- Tavily: [Search](https://docs.tavily.com/documentation/api-reference/endpoint/search) · [Extract](https://docs.tavily.com/documentation/api-reference/endpoint/extract) · [Crawl](https://docs.tavily.com/documentation/api-reference/endpoint/crawl) · [Map](https://docs.tavily.com/documentation/api-reference/endpoint/map)
- Brave: [Web Search](https://api-dashboard.search.brave.com/app/documentation/web-search) · [LLM Context](https://api-dashboard.search.brave.com/documentation/services/llm-context)
- Jina: [Reader](https://jina.ai/reader/)
- Firecrawl: [Search](https://docs.firecrawl.dev/features/search) · [Scrape](https://docs.firecrawl.dev/features/scrape) · [Crawl](https://docs.firecrawl.dev/features/crawl) · [Map](https://docs.firecrawl.dev/features/map) · [Self-hosting](https://docs.firecrawl.dev/contributing/self-host)
- CRW: [Repository](https://github.com/fastcrw/crw) · [Self-hosting/capabilities](https://docs.fastcrw.com/self-hosting/)
- HTTPX: [Documentation](https://www.python-httpx.org/) · Requests: [Documentation](https://docs.python-requests.org/en/latest/)
- BeautifulSoup: [Documentation](https://www.crummy.com/software/BeautifulSoup/bs4/doc/) · Trafilatura: [Features](https://trafilatura.readthedocs.io/en/stable/index.html) · [Crawling](https://trafilatura.readthedocs.io/en/latest/crawls.html)
- Scrapy: [Architecture](https://docs.scrapy.org/en/latest/topics/architecture.html) · Crawlee: [Repository](https://github.com/apify/crawlee) · Crawl4AI: [Repository](https://github.com/unclecode/crawl4ai)
- Spider: [Repository](https://github.com/spider-rs/spider) · Playwright: [Documentation](https://playwright.dev/docs/intro) · Lightpanda: [Repository](https://github.com/lightpanda-io/browser)
- lightpanda-termux: [Repository](https://github.com/cimon-bkr/lightpanda-termux) · markdown-crawler: [Repository](https://github.com/paulpierre/markdown-crawler) · claw-termux-agent: [Repository](https://github.com/apravint/claw-termux-agent)

### Limiti della verifica

La matrice deriva da documentazione e codice upstream consultati il 28 novembre 2026. Non sono stati eseguiti benchmark comparativi sul dispositivo Android Termoose. Le capacità JS dei servizi cloud sono descritte come gestite dal provider, senza attribuire loro il browser interno. Compatibilità Android/Termux, consumo reale, qualità di estrazione e comportamento con siti difficili restano gate di test.

## Filtro vincolante di fattibilità locale su Termux — 28 novembre 2026

La selezione deve applicare un **gate di esclusione prima del punteggio**. Non basta che un progetto sia open-source, supporti Linux o abbia un binario ARM64: deve essere concretamente installabile, avviabile e mantenibile direttamente su Android/Termux, senza root e senza infrastruttura sproporzionata.

### Condizioni di esclusione

Escludere dal ruolo di componente locale qualsiasi soluzione che richieda, per il funzionamento ordinario:
- Docker, Docker Compose, Kubernetes o un insieme di servizi/sidecar da mantenere;
- un server esterno, VPS o un host desktop sempre acceso;
- Chromium/Chrome o un browser completo con consumo RAM/CPU incompatibile con l'uso concorrente sul telefono;
- requisiti hardware, storage o RAM elevati, non controllabili o non misurati;
- dipendenze native non disponibili o non realisticamente compilabili/installabili su Android ARM64/Termux;
- workaround fragili (container Linux completi, proot pesante, glibc layer non verificati) che trasformino una semplice libreria in una piattaforma da amministrare.

Un componente non testato su dispositivo reale non è automaticamente approvato: resta **non verificato** e non può entrare nello stack di produzione finché non supera una prova pratica.

### Classi di esito

- **Ammesso al test locale:** installazione diretta o build ARM64 plausibile, dipendenze contenute, nessun servizio obbligatorio esterno al processo e footprint ragionevole da misurare.
- **Condizionale / non verificato:** potrebbe funzionare, ma installazione Android, dipendenze native, stabilità o memoria non sono dimostrate. Non è parte dello stack finché il test non riesce.
- **Escluso come componente locale:** richiede Docker/servizi multipli, browser pesante obbligatorio o infrastruttura/hardware non compatibile. Può essere considerato solo come servizio remoto opzionale, se previsto dal progetto.
- **Primitiva, non soluzione autonoma:** librerie HTTP/parser/estrattori che possono essere ammesse come dipendenze leggere, ma non sostituiscono da sole il crawler o il renderer.

### Riesame dei candidati alla luce del gate

| Candidato | Esito locale aggiornato | Motivazione / condizione |
|---|---|---|
| **Trafilatura** | Ammesso al test | Libreria/CLI Python senza browser obbligatorio; verificare installazione delle dipendenze native Python su Termux e misurare footprint. |
| **HTTPX** | Ammesso solo se serve Python | Client HTTP leggero; nel backend Node preferire fetch/undici nativo, quindi non introdurre un servizio Python solo per HTTPX. |
| **BeautifulSoup** | Ammesso come primitiva | Parser leggero; non è crawler né estrattore semantico completo. |
| **Spider (spider-rs)** | Condizionale / test ARM64 | Il core HTTP-only è il profilo da provare. Escludere Chrome dal requisito di base; build e dipendenze su Android/Termux non ancora dimostrate. |
| **CRW single binary** | Condizionale / test ARM64 | Valutare esclusivamente il binario standalone, senza Docker. Verificare che build e funzioni richieste siano disponibili su Android; il profilo standalone non offre automaticamente Search o rendering JS. |
| **Crawlee HTTP/Cheerio** | Condizionale | È Node.js e può funzionare senza browser nel percorso statico; verificare dipendenze e footprint. Le varianti Playwright/Puppeteer non sono ammesse come default locale. |
| **Lightpanda + lightpanda-termux** | Condizionale ad alto rischio | Browser più leggero di Chromium ma beta; launcher basato su glibc-runner e compatibilità su telefono reale non provata. Non considerarlo requisito dello stack finché non supera test reali. |
| **Scrapy** | Bassa priorità / condizionale | Può essere leggero in modalità HTTP, ma introduce un runtime Python separato in un progetto Node; ammettere solo se offre vantaggi misurabili rispetto alle opzioni più semplici. |
| **markdown-crawler** | Non prioritario | Dipendenze semplici ma funzioni sovrapposte e nessun supporto JS; non giustifica un componente aggiuntivo. |
| **claw-termux-agent** | Escluso dal core | Copertura troppo elementare rispetto ai requisiti; non risolve JS/crawling robusto. |
| **Crawl4AI** | Escluso come runtime locale sul telefono | Browser Playwright e stack Python/browser non sono compatibili con il vincolo di footprint e semplicità del dispositivo. |
| **Playwright** | Escluso come dipendenza locale ordinaria | Browser completi e dipendenze associate; non installarlo come requisito del percorso Termux. |
| **Firecrawl self-hosted** | Escluso | Docker Compose e servizi multipli. |
| **Exa, Tavily, Brave LLM Context, Jina Reader, Firecrawl Cloud** | Solo provider remoti opzionali | Non sono implementazioni locali; non possono essere conteggiati come soddisfacimento del requisito local-first. Il loro uso resta soggetto a policy egress, privacy, quote e costi. |

### Direzione aggiornata

La shortlist locale da verificare si restringe a:
1. **Trafilatura** per estrazione e discovery leggera.
2. **Spider HTTP-only** come candidato crawler, subordinato a build e test ARM64/Termux.
3. **CRW standalone** come alternativa integrata, subordinata a build e test ARM64/Termux.
4. **Crawlee senza browser** solo se serve un orchestratore Node e i test mostrano un vantaggio concreto.
5. **Lightpanda** resta un esperimento separato e facoltativo per il requisito JavaScript; non è una dipendenza assunta.

Il percorso di base deve restare realizzabile con Node.js nativo (fetch/undici), parsing/estrazione leggeri e crawler HTTP. Il rendering JavaScript va trattato come capacità condizionale: prima si verifica se Lightpanda è davvero sostenibile; se non lo è, non si sostituisce automaticamente con Chromium sul telefono. In quel caso si documenta il limite del percorso locale e si valuta un fallback remoto esplicito, senza presentarlo come esecuzione locale.

I punteggi preliminari precedenti restano utili solo come confronto funzionale. **Non prevalgono su questo gate**: ogni candidato escluso o non verificato non va proposto come componente adottabile finché non dimostra fattibilità sul dispositivo Termux reale.

## Architettura gerarchica adattiva e registro completo dei componenti — chiarimento (28 novembre 2026)

Il filtro di fattibilità locale non deve essere interpretato come una riduzione della valutazione ai soli candidati CRW, Spider e Trafilatura. **La lista completa dei candidati resta nel perimetro**: le opzioni leggere hanno un ruolo centrale e possono essere preferibili ai framework integrati. La scelta va fatta per capacità e livello operativo, non eleggendo un unico crawler che debba fare tutto.

La complessità deve crescere in modo gerarchico e adattivo. d1 seleziona il livello minimo sufficiente in base alla richiesta, ai risultati osservati e al budget residuo. Un livello più complesso viene attivato soltanto quando il livello precedente non copre il caso o quando la richiesta lo esige esplicitamente.

### Livelli operativi

| Livello | Quando usarlo | Componenti candidati | Costo relativo |
|---|---|---|---|
| **L0 — Fetch essenziale** | URL singolo, pagina statica, controllo rapido | Node.js nativo `fetch`/undici; in alternativa Requests o HTTPX solo in un eventuale modulo Python | Minimo |
| **L1 — Parsing ed estrazione** | HTML già disponibile; serve testo pulito, metadati o Markdown | Trafilatura; BeautifulSoup + regole mirate; parser HTML Node leggero; Jina Reader solo come servizio remoto opzionale per URL difficili | Basso |
| **L2 — Discovery e crawl leggero** | Sitemap, feed, paginazione o poche pagine correlate | Trafilatura (feed/sitemap/focused crawling); markdown-crawler per casi semplici; Crawlee HTTP/Cheerio se serve queue, retry e orchestrazione Node; Spider HTTP-only o CRW standalone solo se i test ne giustificano l'installazione | Basso–medio |
| **L3 — Crawl articolato** | Molte pagine, profondità, limiti, deduplica, ripresa e gestione errori | Spider o CRW standalone; Crawlee HTTP/Cheerio; Scrapy come alternativa Python specializzata | Medio, da misurare |
| **L4 — JavaScript dinamico** | Shell HTML vuoto, contenuto caricato via JS, interazioni indispensabili | Lightpanda on-demand, soltanto se il launcher supera i test reali su Termux; eventuali servizi remoti di rendering come fallback | Alto; mai percorso predefinito |
| **L5 — Fallback remoto** | I livelli locali falliscono o sono sproporzionati rispetto al valore della richiesta | Brave LLM Context, Exa, Tavily, Jina Reader, Firecrawl Cloud secondo il tipo di operazione e la policy | Rete, quota/costo e trasferimento dati |

I livelli non sono una sequenza obbligatoria. Per esempio, una richiesta di ricerca generale può partire direttamente dall'aggregatore di search; un URL noto può iniziare da L0; una richiesta esplicita di intero sito può partire da L2/L3 con limiti predefiniti. L4 e L5 sono escalation, non dipendenze sempre attive.

### Registro completo: mantenere le opzioni leggere

- **Node.js fetch/undici:** prima scelta per il trasporto HTTP nel backend TermSearch già esistente; evita di introdurre un runtime Python solo per scaricare pagine.
- **Requests:** opzione semplice per piccoli script Python o strumenti esistenti; non introdurla come servizio separato nel percorso Node.
- **HTTPX:** alternativa Python quando servono async, HTTP/2 o pooling; non affiancare Requests senza un requisito distinto.
- **BeautifulSoup:** parser DOM leggero e utile per selettori/regole custom; non sostituisce un estrattore editoriale.
- **Trafilatura:** candidato leggero di prima fascia per download, estrazione del testo principale, metadati, feed/sitemap e crawling mirato; verificare le dipendenze Python su Termux.
- **markdown-crawler:** resta nel registro come crawler ricorsivo minimale per siti semplici e output Markdown; non gestisce JavaScript e non va scartato solo perché meno completo. Usarlo se la semplicità è un vantaggio e i suoi limiti sono sufficienti.
- **claw-termux-agent:** resta nel registro come codice/utility Termux da cui eventualmente riusare idee o funzioni semplici; non considerarlo motore di crawling completo né soluzione per JS.
- **Crawlee HTTP/Cheerio:** opzione Node per aggiungere request queue, retry, concorrenza e discovery senza installare un browser; valutare se queste funzioni servono davvero rispetto a una piccola implementazione nativa.
- **Scrapy:** alternativa HTTP-only matura quando il crawl richiede scheduler, middleware e pipeline articolate; il costo di un runtime Python separato va giustificato.
- **Spider e CRW standalone:** motori locali più completi, da confrontare come livello L2/L3 e non da avviare per ogni URL. Restano condizionali alla compatibilità ARM64/Termux reale.
- **Lightpanda:** unico esperimento locale individuato per il livello JS leggero, ma resta non verificato e facoltativo; non deve diventare prerequisito.
- **Crawl4AI e Playwright:** conservati nel registro come riferimenti funzionali/alternative per ambienti più capienti, ma esclusi dal runtime ordinario sul telefono per il costo del browser e delle dipendenze.
- **Firecrawl self-hosted:** conservato come opzione per server/VPS, escluso dall'installazione locale Termux per Docker e servizi multipli.
- **Exa, Tavily, Brave LLM Context, Jina Reader e Firecrawl Cloud:** provider remoti, non componenti locali. Valutarli per singole capacità e solo quando l'escalation remota è autorizzata.

### Politica di pianificazione d1

d1 non deve scegliere il componente più potente in astratto, ma un piano minimale e progressivo. L'input dovrebbe contenere segnali sintetici: intento (URL singolo/sezione/sito/ricerca), numero di URL attesi, esito HTTP, content-type, dimensione, qualità/quantità del testo estratto, indicatori di shell JS, link e sitemap trovati, errori, tempo e budget residuo.

Output previsto (contratto concettuale, non ancora implementato):
- `level`: livello richiesto L0–L5;
- `actions`: operazioni e adapter ammessi;
- `limits`: timeout, byte massimi, URL massimi, profondità e concorrenza proposti;
- `escalate_if`: condizioni osservabili che giustificano il passaggio successivo;
- `stop_if`: condizioni di arresto o sufficienza;
- `reason_code`: motivazione sintetica e machine-readable.

Esempio di progressione:
1. d1 sceglie L0 per un URL singolo.
2. Il fetch restituisce HTML; L1 estrae titolo e testo.
3. Se il testo è sufficiente, stop: nessun crawler o browser.
4. Se la richiesta riguarda una sezione, L2 scopre e acquisisce le pagine pertinenti con budget limitato.
5. Se l'HTML è solo uno shell JS e il contenuto è indispensabile, d1 può proporre L4; il runtime verifica che Lightpanda sia disponibile e entro il budget. Se non lo è, stop o fallback L5 secondo policy.
6. L3 si usa per crawl estesi solo se profondità, numero di pagine e valore atteso lo giustificano.

### Vincoli deterministici

d1 è un planner, non una security boundary. Può proporre un livello e limiti inferiori ai massimi, ma non può:
- allargare allowlist o autorizzare destinazioni private;
- superare timeout, byte, profondità, URL, concorrenza o budget massimi fissati dal codice;
- ignorare robots/policy o validazione SSRF e redirect;
- avviare un browser o un servizio cloud non disponibile o non autorizzato;
- inviare contenuti a provider remoti senza policy egress e consenso/configurazione applicabile.

Se d1 non risponde, produce uno schema invalido o ha confidenza insufficiente, il sistema usa il fallback deterministico più conservativo. La scelta del livello è adattiva; i controlli di sicurezza e i limiti non lo sono.

### Principio di selezione

Non installare contemporaneamente tutti i candidati. Mantenere il registro e gli adapter concettuali, ma installare soltanto i componenti che dimostrano un vantaggio concreto. Preferire primitive native e strumenti leggeri ai framework quando coprono il caso. Il gate Termux esclude l'uso locale ordinario delle soluzioni pesanti, ma non cancella dal confronto i loro ruoli specialistici o remoti.

Questa sezione chiarisce e prevale su ogni formulazione precedente che potesse far intendere che la shortlist locale sostituisse la valutazione dell'intero insieme di opzioni.



## Revisione e protocollo benchmark della pipeline — 28 novembre 2026

La revisione documentale completa di tutti i candidati, i benchmark upstream disponibili, la matrice di idoneità, il protocollo di test Termux e l'ordine operativo delle prove sono in `WEB_SEARCH_BENCHMARKS_2026-11.md`.

**Stato:** benchmark documentali upstream raccolti e classificati; benchmark comparativo sul dispositivo Android/Termux non ancora eseguito. I dati dei maintainer sono esplicitamente marcati come benchmark vendor e non certificano la compatibilità sul telefono. La decisione architetturale resta provvisoria: Node fetch/undici come baseline, Trafilatura/Crawlee/Spider/CRW come prove prioritarie, Lightpanda come esperimento separato e provider cloud come adapter remoti.


### Distinzione CRW Cloud / crw-browse

CRW Cloud è un provider remoto con endpoint Search/Scrape/Map/Crawl/Extract. crw-browse è un companion separato per interazioni browser stateful (click e form fill) e non va attribuito al single binary standalone.
