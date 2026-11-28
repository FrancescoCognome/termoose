# TermSearch — revisione e benchmark della pipeline crawling/scraping

**Data revisione:** 28 novembre 2026  
**Ambito:** candidati locali, primitive, browser e provider remoti già registrati in `docs/WEB_SEARCH.md`.  
**Dispositivo target:** Android / Termux / ARM64, OnePlus Nord 4, senza root.  
**Stato:** revisione documentale completata; benchmark comparativo sul dispositivo **non ancora eseguito**.

## 1. Come leggere i risultati

Questa revisione distingue tre classi di evidenza:

- **Misurato upstream:** numeri pubblicati dal progetto o da una valutazione esterna. Sono riportati con fonte, data e limiti; non equivalgono a misure sul telefono Termoose.
- **Verificato documentalmente:** capacità, architettura, dipendenze, modalità di distribuzione e vincoli ricavati da documentazione/codice upstream.
- **Da misurare su Termux:** compatibilità ARM64, installazione, memoria RSS, CPU, tempi, throughput, qualità sul corpus Termoose e stabilità.

Non esiste un benchmark pubblico omogeneo che includa tutti i candidati, lo stesso corpus, le stesse macchine e le stesse metriche. Non vengono quindi costruiti punteggi prestazionali sintetici inventati. I giudizi di idoneità sono qualitativi e separati dai numeri pubblicati dai maintainer.

## 2. Sintesi esecutiva

1. **Percorso ordinario raccomandato da verificare:** Node.js nativo `fetch`/undici → parser HTML Node leggero o regole mirate → Trafilatura solo se il vantaggio di estrazione giustifica il runtime Python.
2. **Trafilatura è il candidato più documentato per la qualità dell'estrazione editoriale** e offre anche sitemap, feed e focused crawling. Il suo limite per TermSearch è l'introduzione di Python e la verifica delle dipendenze native su Termux.
3. **Crawlee HTTP/Cheerio è il candidato Node più interessante quando servono queue, retry, concorrenza e discovery**. Prima di introdurlo, misurare quanto codice nativo TermSearch servirebbe per ottenere le stesse funzioni.
4. **Spider e CRW standalone sono i due crawler integrati da mettere a confronto su ARM64.** Nessuno è approvato finché non passa installazione e test reali. CRW standalone non include automaticamente Search o JS rendering.
5. **Lightpanda è l'unico esperimento browser locale da mantenere in prova**, non una dipendenza. Il binario Linux ARM64 ufficiale richiede glibc; il wrapper Termux non dimostra da solo la compatibilità sul telefono.
6. **Scrapy è una valida alternativa specialistica**, ma il runtime Python separato deve dimostrare un vantaggio rispetto a Crawlee e ai componenti nativi.
7. **Crawl4AI, Playwright e Firecrawl self-hosted non sono candidati al runtime ordinario sul telefono**: browser completo o infrastruttura multi-servizio. Restano riferimenti funzionali e opzioni per host esterno.
8. **Exa, Tavily, Brave LLM Context, Jina Reader e Firecrawl Cloud sono adapter remoti**, non componenti locali. Vanno confrontati per operazione, qualità, latenza, quote, costo e policy di trasferimento dati.

## 3. Benchmark pubblici reperiti

### 3.1 Trafilatura — qualità di estrazione

Trafilatura pubblica una valutazione su corpus di documenti editoriali, con segmenti di testo e boilerplate annotati. La pagina storica consultata riporta 750 documenti e risultati del 18 maggio 2022:

| Sistema | Precision | Recall | Accuracy | F-score | Tempo relativo |
|---|---:|---:|---:|---:|---:|
| Raw HTML | 0,527 | 0,874 | 0,546 | 0,658 | baseline |
| Readability-lxml 0.8.1 | 0,891 | 0,729 | 0,820 | 0,801 | 5,8x |
| Trafilatura 1.2.2 fast | 0,914 | 0,886 | 0,902 | 0,900 | 4,8x |
| Trafilatura 1.2.2 precision | 0,932 | 0,874 | 0,905 | 0,902 | 9,4x |
| Trafilatura 1.2.2 standard | 0,914 | 0,904 | 0,910 | 0,909 | 7,1x |

**Interpretazione:** il progetto mostra un vantaggio significativo sull'estrazione di contenuto principale rispetto al raw HTML e a diverse alternative, con un compromesso tra velocità e precisione. Questi numeri sono storici, dipendono da corpus e versione e non vanno trasferiti al telefono. Non misurano download, crawling, JS, RAM o installabilità Termux.

Fonti: https://trafilatura.readthedocs.io/en/latest/evaluation.html  
https://trafilatura.readthedocs.io/en/latest/crawls.html

### 3.2 CRW — scraping multi-provider

CRW pubblica un confronto 3-way sul dataset Firecrawl scrape-content-dataset-v1, 1.000 URL, concorrenza 5, timeout 120 secondi. Il report upstream dichiara:

| Metrica | CRW | Crawl4AI | Firecrawl |
|---|---:|---:|---:|
| Truth-recall (522/819 URL etichettati/matchable) | 63,74% | 59,95% | 56,04% |
| Latenza p50 | 1.914 ms | 1.916 ms | 2.305 ms |
| Errori lanciati (3.000 richieste) | 0 | 0 | 0 |

Il report è pubblicato dal progetto CRW e va trattato come **benchmark del vendor**, non come valutazione indipendente. L'ambiente di esecuzione non è il telefono Android e la metrica truth-recall dipende dal dataset e dal matching adottato. Il confronto non dimostra compatibilità Termux.

CRW dichiara inoltre una modalità Fast e una Recall con profili di rendering differenti. La distribuzione cambia radicalmente il risultato: il single binary standalone non avvia il backend di ricerca e non include un renderer JS; il Docker Compose aggiunge sidecar di ricerca e Lightpanda, mentre il profilo heavy può usare Chrome. Per Termux va valutato esclusivamente il single binary senza Docker.

Fonti: https://docs.fastcrw.com/  
https://docs.fastcrw.com/self-hosting/  
https://github.com/fastcrw/crw/blob/main/BENCHMARKS.md

### 3.3 Lightpanda — costo del browser

Il README di Lightpanda pubblica un confronto dichiarato dal progetto su 100 pagine:

- memoria di picco: 123 MB contro 2 GB;
- tempo: 5 secondi contro 46 secondi.

Sono numeri upstream e non una prova indipendente; non costituiscono un confronto di compatibilità Android, qualità JS o siti coperti. Le release Linux ARM64 sono collegate a glibc e la documentazione segnala un requisito glibc recente (2.38 per ARM64). Questo è un ostacolo concreto per Termux nativo: il launcher `lightpanda-termux` va verificato separatamente e non si deve assumere che il wrapper renda il binario compatibile/stabile.

Fonte: https://github.com/lightpanda-io/browser

### 3.4 Altri candidati

Per Spider, Crawlee, Scrapy, Requests, HTTPX, BeautifulSoup, markdown-crawler, claw-termux-agent, Crawl4AI, Playwright e provider remoti non è stato trovato un benchmark pubblico omogeneo e direttamente trasferibile al target. Le dichiarazioni dei singoli progetti (ad esempio il rapporto di velocità CheerioCrawler/PlaywrightCrawler) sono indicazioni per progettare i test, non misure Termoose.

## 4. Registro comparativo dei candidati

Legenda: **A** = candidato da testare; **C** = condizionale; **P** = primitiva; **R** = remoto; **X** = escluso dal runtime ordinario sul telefono. Le classificazioni non sono un punteggio di qualità.

| Candidato | Ruolo reale | Fit Termux preliminare | Livello | Esito della revisione |
|---|---|---|---|---|
| Node.js fetch/undici | HTTP client/transport | A, già coerente con backend | L0 | Baseline obbligatoria; nessuna dipendenza aggiuntiva |
| Requests | HTTP client Python sync | P/C | L0 | Solo se esiste un modulo Python motivato |
| HTTPX | HTTP client Python sync/async, HTTP/2, pooling | P/C | L0 | Alternativa a Requests, non insieme senza motivo |
| BeautifulSoup | Parser DOM HTML/XML | P | L1 | Utile per regole mirate; non è estrattore editoriale |
| Parser HTML Node leggero | DOM/selectors nel runtime esistente | A | L1 | Confrontare con BeautifulSoup e Trafilatura; scegliere una sola base |
| Trafilatura | Estrazione contenuto, metadati, feed/sitemap, focused crawl | A/C | L1–L2 | Primo candidato estrattore; verificare pip/deps su Termux |
| markdown-crawler | Crawl ricorsivo minimale e Markdown | C | L2 | Benchmark contro crawler nativo su siti semplici; niente JS |
| claw-termux-agent | Utility/esperimento Termux con fetch e parsing semplice | C, solo riuso mirato | L0–L1 | Non è un crawler general-purpose; valutare singole funzioni |
| Crawlee HTTP/Cheerio | Request queue, retry, concorrenza, discovery e parsing | A/C | L2–L3 | Migliore candidato Node framework; misurare overhead rispetto al codice nativo |
| Scrapy | Framework crawler Python con scheduler, middleware e pipeline | C | L3 | Adottare solo se servono davvero le funzioni del framework |
| Spider HTTP-only | Crawler Rust integrato, HTTP-first | C | L2–L3 | Build ARM64/Termux e consumo da verificare |
| CRW standalone | Crawler/scraper Rust con scrape/map/crawl | C | L2–L3 | Testare solo binario standalone; search/JS non inclusi automaticamente |
| Lightpanda | Browser headless JS, CDP | C ad alto rischio | L4 | Esperimento on-demand; requisito glibc e wrapper Termux da provare |
| lightpanda-termux | Installer/launcher per Lightpanda | C ad alto rischio | L4 | Non è un browser distinto; test end-to-end obbligatorio |
| Playwright | Automazione browser | X per runtime ordinario | L4 | Non installare come default; browser completi e dipendenze |
| Crawl4AI locale | Crawler Python basato su browser/Playwright | X per runtime ordinario | L3–L4 | Ottimo riferimento funzionale; dipendenze e browser sproporzionati |
| Firecrawl self-hosted | Servizio multi-container | X | L3–L4 | Docker/servizi multipli; valutabile su VPS |
| Exa | Search e contenuti/estratti remoti | R | L5 | Confrontare qualità e token consegnati per query |
| Tavily | Search, Extract, Crawl, Map remoti | R | L5 | Confrontare per endpoint; non equiparare Search a Crawl |
| Brave Search | Search tradizionale | R | L5 | Risultati URL/snippet; adapter distinto da LLM Context |
| Brave LLM Context | Search con chunk estratti e metadata per LLM | R | L5 | Candidato remoto forte per contesto pronto, non crawler URL arbitrario |
| Jina Reader | URL → contenuto Markdown remoto; endpoint Search separato | R | L5 | Utile fallback per singola URL; latenza e limiti da misurare |
| Firecrawl Cloud | Search/Scrape/Crawl/Map remoti | R | L5 | Fallback remoto; costi/quote per singola operazione da registrare |

## 5. Confronto funzionale per famiglia

### HTTP e parsing

- **fetch/undici** deve essere il riferimento L0 perché TermSearch è già Node.js. Riutilizzare keep-alive, timeout, limiti byte, redirect e guard di sicurezza esistenti.
- **Requests** è semplice per script e tool Python; non offre un vantaggio architetturale sufficiente per introdurre un servizio Python nel backend Node.
- **HTTPX** aggiunge client async, HTTP/2 e pooling; è giustificato solo se un componente Python è già necessario e il test mostra un beneficio.
- **BeautifulSoup** è un parser: la sua velocità non è confrontabile con la qualità semantica di Trafilatura. Valutare il parser con tempo, memoria e correttezza DOM; valutare l'estrattore con precision/recall.
- **Trafilatura** è l'unico candidato leggero del registro che unisce estrazione editoriale, metadati, feed/sitemap e focused crawling. Il suo costo vero su Termux include l'intero ambiente Python e le dipendenze installate.

### Crawler

- **markdown-crawler** è il controllo minimo: se copre siti semplici con footprint molto inferiore, può restare utile come adapter semplice; non va valutato su JS.
- **Crawlee HTTP/Cheerio** deve essere confrontato con una piccola implementazione nativa per misurare il valore aggiunto di queue, retry, concurrency e storage. Non confondere CheerioCrawler con PlaywrightCrawler.
- **Scrapy** offre scheduler, downloader, middleware, spider e pipeline; il suo vantaggio è la complessità gestita, non il fetch di una pagina singola.
- **Spider** è HTTP-first e può passare a Chrome in configurazioni browser; per il test Termux disabilitare il browser e misurare il core HTTP.
- **CRW** ha più endpoint integrati, ma la modalità standalone è molto più limitata della distribuzione Docker. Non attribuire al binario funzioni offerte dai sidecar.
- **claw-termux-agent** va trattato come fonte potenziale di funzioni riutilizzabili, non come alternativa equivalente ai crawler completi.

### Browser e JavaScript

- **Lightpanda** va testato su un set JS mirato, con misure RSS e successo di rendering. Non basta che il processo parta: deve eseguire script, fetch/XHR, DOM mutation e attese per contenuto reale.
- **Playwright** è un driver/browser automation framework, non un motore di crawling leggero. Il costo è soprattutto il browser installato e avviato.
- **Crawl4AI** integra crawling, Markdown e browser automation ma porta una catena Python/browser ampia. Tenerlo come riferimento per qualità e feature, non come default locale.
- **CRW** può usare Lightpanda separato o profili browser diversi in base al deployment; testare il profilo standalone senza confondere i risultati con Docker.

### Provider remoti

- **Exa**: testare search e contenuti restituiti per pertinenza, copertura e token; non considerarlo un crawler di interi siti.
- **Tavily**: misurare Search, Extract, Crawl e Map separatamente; un test Search non misura la qualità Crawl.
- **Brave Search**: misurare URL/snippet; **Brave LLM Context** va misurato come prodotto distinto, perché consegna chunk di contenuto già estratti e metadata.
- **Jina Reader**: test URL singolo, qualità Markdown, latenza, timeout e limiti RPM/TPM. Search endpoint è un'operazione distinta.
- **Firecrawl Cloud**: misurare Search/Scrape/Crawl/Map separatamente, costo effettivo per richiesta e copertura JS. Non confonderlo con il self-hosted Firecrawl.

## 6. Protocollo benchmark Termux

### 6.1 Ambiente controllato

Registrare per ogni run:

- modello telefono, SoC, RAM totale, versione Android e build Termux;
- versione Node, Python, Rust toolchain e pacchetti;
- stato batteria, temperatura, modalità risparmio energetico e processi concorrenti;
- spazio libero e directory di cache;
- connessione (Wi-Fi/mobile), RTT e timestamp;
- commit Git, versione tool, configurazione e checksum del corpus.

Eseguire una prova a freddo e una a caldo. Ripetere almeno 5 volte; riportare mediana e p95. Non confrontare risultati raccolti con reti o condizioni termiche diverse.

### 6.2 Corpus comune

Creare un corpus versionato con almeno 8 classi:

1. articolo statico lungo;
2. pagina statica con menu, footer e boilerplate;
3. SPA con contenuto popolato via JavaScript;
4. pagina con lazy loading/infinite scroll;
5. sito con sitemap XML e feed;
6. sezione con paginazione e link interni;
7. redirect multi-hop e canonical URL;
8. PDF e pagina con accesso negato/anti-bot.

Per ciascuna pagina conservare URL, HTML di riferimento dove redistribuibile, testo gold annotato, titolo, metadati, link attesi, esito atteso e licenza. Non usare contenuti di terzi senza rispettarne termini e copyright.

### 6.3 Metriche

| Metrica | Definizione |
|---|---|
| Install success | installazione pulita completata / tentativi |
| Startup time | tempo comando → processo pronto |
| RSS idle / peak | memoria residente a riposo e picco |
| CPU time | user + system CPU per operazione |
| Wall time p50/p95 | latenza end-to-end |
| Throughput | pagine/minuto con limiti di concorrenza dichiarati |
| Network bytes | byte ricevuti/inviati, compressi e decompressed |
| Extraction precision/recall/F1 | confronto testo utile contro gold |
| Metadata accuracy | titolo, autore, data, canonical, lingua |
| Link recall / precision | link gold scoperti e link irrilevanti |
| Crawl coverage | pagine pertinenti trovate / pagine gold |
| JS success | contenuto dinamico richiesto effettivamente acquisito |
| Error/retry rate | timeout, 4xx/5xx, retry, crash |
| Battery/thermal delta | variazione batteria e temperatura quando misurabile |
| Cost per 1k useful pages | costo API effettivo diviso pagine utili per provider cloud |

La qualità dell'estrazione va misurata separatamente dalla qualità del crawler. Per isolare il parser, fornire lo stesso HTML locale a tutti gli estrattori. Per isolare il crawler, confrontare URL trovati e pagine recuperate senza attribuire differenze all'estrattore.

### 6.4 Sequenza di test

**Fase A — primitive L0/L1**
- Node fetch/undici contro Requests e HTTPX (solo come baseline di librerie, non per decidere un runtime Python).
- HTML parser Node contro BeautifulSoup.
- Trafilatura in modalità fast/default/precision, su HTML già scaricato e poi su URL live.
- Misurare separatamente il costo dell'avvio Python e quello del parsing.

**Fase B — crawl L2/L3**
- Implementazione nativa minima Node come baseline.
- markdown-crawler su siti semplici.
- Crawlee CheerioCrawler.
- Scrapy.
- Spider HTTP-only.
- CRW single binary.
- Stessi seed, dominio, max pages, depth, concurrency, delay, timeout, user-agent e policy robots.

**Fase C — JS L4**
- Lightpanda + launcher Termux.
- Test di compatibilità API DOM, fetch/XHR, script, wait condition, lazy load, navigazione e CDP.
- Misurare memoria e CPU per pagina e processo persistente.
- Playwright/Crawl4AI solo su host esterno di riferimento, non installarli sul telefono per il benchmark locale.

**Fase D — cloud L5**
- Exa, Tavily, Brave Search, Brave LLM Context, Jina Reader e Firecrawl Cloud.
- Stesse query per search; stessi URL per extract/scrape; stesso dominio/seed per crawl/map.
- Registrare latenza, errori, contenuto utile, fonti, token/byte, rate-limit headers, crediti e costo.
- Non inviare dati privati o URL con token/sessioni. Il test usa soltanto pagine pubbliche e policy egress esplicita.

### 6.5 Soglie preliminari di accettazione

Queste soglie sono obiettivi progettuali da confermare, non risultati già misurati:

- L0 deve avere overhead quasi nullo e non introdurre un runtime aggiuntivo.
- L1 deve migliorare sensibilmente precision/recall rispetto al testo grezzo senza superare il budget di memoria fissato.
- Un crawler L2/L3 deve dimostrare un vantaggio netto in coverage, gestione retry/frontier o tempo totale rispetto alla baseline Node.
- Un componente locale che non si installa in modo riproducibile su ARM64 è respinto, anche se ha ottimi benchmark x86_64.
- L4 è accettato soltanto se esegue il corpus JS con un footprint sostenibile e senza workaround instabili.
- L5 è accettato per singola capacità solo se il beneficio di qualità/coverage supera costo, latenza e trasferimento dati.
- Nessun componente è promosso in produzione sulla base del solo benchmark pubblicato dal vendor.

## 7. Ordine operativo dei test

Per massimizzare informazione e minimizzare installazioni inutili:

1. **Baseline Node fetch + parser Node**: stabilire tempo, RSS, qualità grezza e sicurezza del percorso già esistente.
2. **Trafilatura**: test installazione Termux e qualità sul medesimo corpus. È il confronto prioritario per estrazione.
3. **Crawlee Cheerio**: confronto Node-first contro baseline nativa e markdown-crawler.
4. **Spider HTTP-only e CRW standalone**: build/avvio ARM64, poi test identici L2/L3. Non installarli entrambi in produzione prima dei risultati.
5. **Scrapy**: soltanto dopo, se emerge un requisito scheduler/middleware che gli altri non coprono.
6. **Lightpanda**: test isolato, nessuna dipendenza dal resto della pipeline.
7. **Provider cloud**: benchmark per operazione e budget, senza mescolare risultati con il test local-first.

## 8. Decisione architetturale provvisoria

| Livello | Percorso predefinito da implementare/benchmarkare | Escalation |
|---|---|---|
| L0 | Node fetch/undici già presente | Requests/HTTPX solo in modulo Python giustificato |
| L1 | Parser Node leggero; benchmark Trafilatura come estrattore premium locale | Trafilatura se migliora qualità in modo misurabile |
| L2 | Link/sitemap + frontier minima Node | Crawlee Cheerio o Trafilatura focused crawl |
| L3 | Non attivo di default | Spider **oppure** CRW standalone **oppure** Crawlee, scelto dai test |
| L4 | Nessun browser sempre attivo | Lightpanda solo se passa test Termux |
| L5 | Disattivato salvo policy/chiave | Adapter remoto per la specifica operazione |

d1 sceglie il livello minimo sufficiente in base a segnali osservabili e budget; il codice applica limiti e policy. Non deve essere chiamato un browser o un servizio cloud solo perché disponibile.

## 9. Esito della revisione

**Confermato come baseline di progetto:** Node.js fetch/undici e parsing leggero nel processo esistente.

**Priorità alta di benchmark:** Trafilatura, Crawlee HTTP/Cheerio, Spider HTTP-only, CRW standalone.

**Priorità media/condizionata:** markdown-crawler, Scrapy, BeautifulSoup, Requests/HTTPX (solo come primitive), Lightpanda.

**Riferimenti/soluzioni non adatte al runtime ordinario del telefono:** Crawl4AI locale, Playwright con browser completo, Firecrawl self-hosted.

**Provider remoti da confrontare:** Exa, Tavily, Brave Search, Brave LLM Context, Jina Reader, Firecrawl Cloud.

**Nessun vincitore locale è ancora certificato.** I benchmark sul dispositivo richiedono esecuzione nel Termux del telefono e registrazione del corpus/configurazioni. La prossima decisione tecnica deve essere presa sui risultati, non sui punteggi preliminari della precedente mappatura.

## 10. Fonti upstream

- Trafilatura: https://trafilatura.readthedocs.io/en/latest/evaluation.html
- Trafilatura crawling: https://trafilatura.readthedocs.io/en/latest/crawls.html
- Trafilatura installazione: https://trafilatura.readthedocs.io/en/latest/installation.html
- CRW docs: https://docs.fastcrw.com/
- CRW self-hosting: https://docs.fastcrw.com/self-hosting/
- CRW benchmark (vendor): https://github.com/fastcrw/crw/blob/main/BENCHMARKS.md
- Spider: https://github.com/spider-rs/spider
- Crawlee: https://github.com/apify/crawlee
- Scrapy architecture: https://docs.scrapy.org/en/latest/topics/architecture.html
- HTTPX clients: https://www.python-httpx.org/advanced/clients/
- Requests: https://requests.readthedocs.io/
- BeautifulSoup: https://www.crummy.com/software/BeautifulSoup/bs4/doc/
- Lightpanda: https://github.com/lightpanda-io/browser
- lightpanda-termux: https://github.com/cimon-bkr/lightpanda-termux
- markdown-crawler: https://github.com/paulpierre/markdown-crawler
- claw-termux-agent: https://github.com/apravint/claw-termux-agent
- Crawl4AI: https://github.com/unclecode/crawl4ai
- Playwright: https://playwright.dev/docs/intro
- Exa: https://exa.ai/docs
- Tavily: https://docs.tavily.com/
- Brave LLM Context: https://api-dashboard.search.brave.com/documentation/services/llm-context
- Jina Reader: https://jina.ai/reader/
- Firecrawl: https://docs.firecrawl.dev/


## 11. Benchmark ingegneristico a priori — matrice comparativa

Questa sezione aggiunge una valutazione comparativa prima dell'esecuzione su Termux. I punteggi **non sono misure di velocità, memoria o qualità**: sono una stima ingegneristica documentale dell'idoneità relativa al ruolo previsto. Servono a ordinare le prove e a rendere espliciti i compromessi; saranno sostituiti o affiancati dai risultati misurati sul dispositivo.

### 11.1 Scala e dimensioni

Scala 1–5, dove 5 è il risultato più favorevole:

- **Leggerezza:** footprint e overhead attesi contenuti per la funzione svolta.
- **Fit Node:** integrazione naturale nel backend Node.js già esistente; 1 indica runtime/bridge separato.
- **Copertura del ruolo:** quanto bene copre il proprio ruolo (un parser non viene penalizzato perché non è un crawler).
- **Maturità:** documentazione, API, manutenzione e prevedibilità del progetto.
- **Plausibilità Termux:** plausibilità documentale su Android ARM64 senza root. Non equivale a compatibilità verificata.

Le dimensioni non vanno sommate in un unico punteggio: hanno significato diverso e i candidati appartengono a categorie differenti. I punteggi sono provvisori e hanno confidenza più bassa quando il deployment Android dipende da toolchain native o wrapper non verificati.

### 11.2 Primitive HTTP, parser ed estrattori locali

| Candidato | Leggerezza | Fit Node | Copertura ruolo | Maturità | Plausibilità Termux | Giudizio a priori |
|---|---:|---:|---:|---:|---:|---|
| Node.js fetch/undici | 5 | 5 | 4 | 5 | 5 | Baseline nettamente preferibile: già nel runtime, niente bridge e controllo diretto delle policy |
| Requests | 4 | 1 | 3 | 5 | 4 | Ottimo client Python semplice; non giustifica da solo un servizio Python accanto a TermSearch |
| HTTPX | 4 | 1 | 4 | 5 | 4 | Più interessante se servono async, HTTP/2 o pooling nel modulo Python; alternativa a Requests, non complemento automatico |
| Cheerio / parser HTML Node | 5 | 5 | 4 | 5 | 5 | Candidato naturale per DOM e selettori nel runtime Node; non sostituisce l'estrazione semantica editoriale |
| BeautifulSoup | 5 | 1 | 4 | 5 | 4 | Parser semplice e flessibile; perde vantaggio d'integrazione se richiede un bridge Python |
| Trafilatura | 4 | 1 | 5 | 5 | 3 | Migliore candidato documentale per main-content, metadati e discovery; costo vero include Python e dipendenze native |
| markdown-crawler | 4 | 1 | 3 | 3 | 4 | Utile baseline minimale per siti semplici; sovrapposizione funzionale e limiti su JS/robustezza ne riducono la priorità |
| claw-termux-agent | 4 | 3 | 1 | 2 | 4 | Non competitivo come crawler; possibile sorgente di singole utility o pattern riutilizzabili |

**Lettura:** il confronto corretto non è "BeautifulSoup contro Trafilatura" o "Requests contro HTTPX" come se svolgessero la stessa funzione. Il trasporto, il parsing DOM e l'estrazione editoriale sono fasi diverse. La baseline più economica è fetch/undici + parser Node; Trafilatura va promossa soltanto se migliora in modo misurabile la qualità o riduce il lavoro custom abbastanza da compensare il runtime Python.

### 11.3 Crawler HTTP locali

| Candidato | Leggerezza | Fit Node | Copertura ruolo | Maturità | Plausibilità Termux | Giudizio a priori |
|---|---:|---:|---:|---:|---:|---|
| Crawlee HTTP/Cheerio | 3 | 5 | 5 | 5 | 4 | Miglior framework Node quando servono queue, retry, concorrenza, sessioni e limiti per crawl |
| Scrapy | 3 | 1 | 5 | 5 | 3 | Framework molto completo e maturo; penalizzato dal runtime Python separato, da adottare solo per esigenze scheduler/middleware reali |
| Spider HTTP-only | 4 | 2 | 5 | 4 | 2 | Crawler integrato promettente e configurabile; build Rust/Android e dipendenze effettive restano il rischio dominante |
| CRW single binary | 4 | 3 | 5 | 3 | 2 | Ampia superficie API in un binario; distribuzione standalone perde Search e renderer JS preconfigurati, che richiedono servizi separati |
| markdown-crawler | 4 | 1 | 2 | 3 | 4 | Da conservare come controllo semplice, non come motore generale |
| Implementazione nativa minima Node | 5 | 5 | 3 | 4 | 5 | Deve essere il controllo sperimentale contro cui misurare il valore aggiunto dei framework |

**Lettura:** Crawlee ha il miglior allineamento architetturale con TermSearch, ma non è automaticamente la scelta migliore: se la frontier richiesta è piccola, una coda Node limitata può essere più economica e più facile da sottoporre alle guardie SSRF già esistenti. Spider e CRW possono offrire più funzioni integrate, ma la plausibilità Termux è bassa finché non si dimostrano build e funzionamento ARM64 nativi. Scrapy rimane una scelta valida se la complessità del crawl supera ciò che Crawlee o una coda minimale gestiscono con semplicità.

### 11.4 Browser e rendering JavaScript

| Candidato | Leggerezza | Fit Node | Copertura ruolo | Maturità | Plausibilità Termux | Giudizio a priori |
|---|---:|---:|---:|---:|---:|---|
| Lightpanda | 2 | 4 | 4 | 2 | 1 | Unico esperimento browser locale da mantenere; upstream distribuisce Linux ARM64 ma richiede glibc, non dimostra l'eseguibilità nativa in Termux |
| lightpanda-termux | 3 | 3 | 1 | 2 | 1 | Launcher/wrapper, non browser distinto; il suo successo dipende da binario, glibc runner e integrazione sul telefono |
| Playwright + browser | 1 | 5 | 5 | 5 | 1 | API matura ma browser e runtime associato troppo onerosi come dipendenza ordinaria sul telefono |
| Crawl4AI locale | 1 | 1 | 5 | 4 | 1 | Ottimo riferimento funzionale per Markdown, extraction e JS; stack Python/browser non proporzionato al runtime mobile |
| CRW + renderer esterno | 2 | 3 | 4 | 3 | 1–2 | Possibile solo amministrando anche il renderer; non attribuire al single binary le capacità del profilo Docker |
| crw-browse companion | 1 | 3 | 4 | 3 | 1 | Servizio distinto per browser actions stateful (click/form); non è incluso nel core API né nel single binary standalone; valutare solo su host separato |

**Lettura:** il requisito di copertura JavaScript non implica che il browser debba essere locale. La strategia più razionale resta: rilevare il fallimento del percorso HTTP, provare Lightpanda solo se disponibile e stabile, altrimenti scegliere tra limite dichiarato e fallback remoto autorizzato. Playwright e Crawl4AI sono benchmark di riferimento su host esterno, non candidati da installare ora sul telefono.

### 11.5 Provider cloud — confronto per capacità, non per brand

| Provider / prodotto | Operazione più adatta | Contenuto restituito | Punti forti | Limiti e costo architetturale |
|---|---|---|---|---|
| Exa Search + Contents | Ricerca semantica con text/highlights nella stessa chiamata | Risultati classificati con testo, highlights o summary | Unisce discovery e contenuto; riduce round-trip e scraping locale | Non è un crawler general-purpose di un sito noto; quote, pricing e qualità vanno misurati per query e modalità |
| Tavily Search | Ricerca orientata a risposte e agenti | Risultati con contenuto/chunk, eventuale raw content | Ricerca e filtri orientati al task; endpoint separati per operazioni successive | Search non equivale a Crawl; costi in crediti variano per profondità e endpoint |
| Tavily Extract | Estrazione di URL noti | Contenuto estratto per URL | Utile per batch di URL senza costruire un crawler locale | Non misura la capacità di discovery |
| Tavily Map / Crawl | Mappatura e traversata di un sito | URL scoperti e contenuti secondo profondità/limiti | Vera capacità di crawl remoto, con controllo di depth, breadth e limit | Trasferisce la navigazione a un servizio esterno; costo/crediti e policy dati sono determinanti |
| Brave Search | Search tradizionale | Titoli, URL e snippet | Indice indipendente e buon provider di discovery | Richiede fetch/estrazione successivi; non confonderlo con LLM Context |
| Brave LLM Context | Search per agenti/RAG | Chunk pre-estratti e metadata per URL, con budget token | Riduce il bisogno di scraping successivo e permette soglie di rilevanza e budget | È retrieval remoto, non crawl arbitrario di un URL/sito; costo include il contesto poi passato al modello |
| Jina Reader | Lettura di URL noto | Markdown/testo pulito; engine diretto o browser secondo configurazione | Fallback semplice per URL difficili; s.jina.ai offre un endpoint Search distinto | Dipendenza da servizio remoto; latenza e limiti cambiano con engine, cache e piano |
| Firecrawl Cloud | Scrape, batch scrape, Map, Crawl, Search e Interact | Markdown, HTML, link, dati strutturati e sessioni browser | Copertura API ampia e flussi asincroni per crawl | Più capacità di quante servano per il percorso ordinario; misurare costo per pagina utile, limiti e trattamento dei dati |
| CRW Cloud | Search, Scrape, Map, Crawl, Extract | Markdown, link, metadata e output strutturati | API unificata con self-hosted compatibile e crediti gratuiti dichiarati | Distinguere il piano cloud dal binario locale; quote e dipendenza da provider restano |
| crw-browse companion | Browser automation stateful: click, form fill e interazioni | Risultati di azioni browser e stato sessione | Copre interazioni che lo scraping HTTP non può svolgere | Servizio separato dal core CRW; non conteggiarlo come feature del single binary o come crawler leggero |

**Conclusione cloud:** non esiste un vincitore unico. Exa e Brave LLM Context sono forti per *search + contesto pronto*; Tavily e Firecrawl sono più adatti quando serve una vera operazione di crawl su sito; Jina Reader è un fallback pratico per una singola URL. Brave Search classico è discovery, non scraping. Il benchmark deve confrontare endpoint equivalenti: non confrontare una ricerca Exa con un crawl Firecrawl e dichiarare un vincitore.

Le quote gratuite non sono un criterio architetturale stabile: registrare data, piano, crediti consumati, rate limit e costo marginale durante il test. Le chiavi API restano solo in configurazione privata; nessun URL con cookie, token o sessione deve essere inviato ai provider.

### 11.6 Requisito trasversale che può cambiare la graduatoria: sicurezza del trasporto

TermSearch possiede già protezioni SSRF/DNS rebinding, validazione dei redirect e blocco delle destinazioni interne. Un crawler terzo che esegue le proprie richieste HTTP può aggirare accidentalmente queste protezioni anche se l'URL iniziale è stato validato.

Prima di promuovere Crawlee, Spider, CRW, Scrapy o qualsiasi crawler, verificare documentalmente e poi con test che **ogni richiesta e ogni redirect** passino attraverso un trasporto controllato oppure attraverso una policy equivalente applicata al livello di rete. Se il componente non permette di imporre tale controllo, va isolato e non deve ricevere URL arbitrari o input non fidati. La validazione iniziale dell'URL non è sufficiente.

Lo stesso principio vale per i provider cloud: l'invio di un URL a un servizio esterno è un'azione egress. Devono essere esclusi URL con credenziali, query tokenizzate, host privati o dati personali, e deve esistere una policy esplicita per provider e categoria di contenuto.

### 11.7 Priorità aggiornata prima del test fisico

1. **Baseline obbligatoria:** fetch/undici + parser Node; misurare prima il codice già presente e riutilizzare le guardie esistenti.
2. **Estrattore:** Trafilatura, confrontata su HTML identico con il parser Node e con il contenuto gold.
3. **Crawler Node:** implementazione minima Node contro Crawlee Cheerio; misurare il delta di complessità, non solo il throughput.
4. **Crawler integrati:** Spider HTTP-only e CRW standalone; prima verificare target ARM64, dipendenze, modalità di build e controllo del trasporto.
5. **Alternative specialistiche:** Scrapy se emerge un bisogno concreto di scheduler/middleware; markdown-crawler come baseline minimalista; Requests/HTTPX solo per confronti di primitive Python.
6. **JS:** Lightpanda e wrapper come esperimento separato; Playwright/Crawl4AI solo come riferimento su host esterno.
7. **Cloud:** prima definire task set distinti (search, URL extract, site map, crawl, browser interaction), poi confrontare Exa, Tavily, Brave, Jina, Firecrawl e CRW Cloud su richieste equivalenti.

### 11.8 Cosa si può concludere ora e cosa no

**Conclusioni documentali già solide:**
- non serve un framework per il fetch di una pagina singola;
- Node fetch/undici è il baseline coerente con il progetto;
- parser DOM ed estrattore editoriale sono funzioni differenti;
- Trafilatura è il candidato leggero più completo per estrazione/discovery;
- Crawlee è il framework più coerente con lo stack Node per crawl HTTP;
- Spider e CRW meritano prove locali ma non sono approvati per Termux;
- Lightpanda non può essere considerato compatibile solo perché esiste un wrapper;
- servizi cloud con capacità diverse vanno confrontati per endpoint, non per marchio;
- la sicurezza del trasporto è un gate di adozione, non una metrica secondaria.

**Non determinabile senza esecuzione:**
- velocità reale, RSS, picco RAM e consumo batteria sul OnePlus;
- stabilità e compatibilità di binari Rust/Lightpanda su Android;
- qualità relativa sul corpus italiano/inglese di TermSearch;
- vantaggio reale di Crawlee rispetto a una coda Node minimale;
- costo effettivo dei provider cloud per pagina utile con il piano e il carico reali.

## 12. Fonti aggiuntive verificate il 28 novembre 2026

- Spider feature flags e modalità smart HTTP→browser: https://docs.rs/spider/latest/spider/ e https://github.com/spider-rs/spider
- Crawlee CheerioCrawler e limiti di concorrenza/retry: https://crawlee.dev/js/api/3.13/cheerio-crawler/interface/CheerioCrawlerOptions e https://crawlee.dev/js/api/next/cheerio-crawler/class/CheerioCrawler
- Scrapy scheduler e architettura: https://docs.scrapy.org/en/latest/topics/architecture.html e https://doc.scrapy.org/en/latest/topics/scheduler.html
- Lightpanda release e requisito glibc su Linux ARM64: https://github.com/lightpanda-io/browser
- Exa Search + Contents: https://exa.ai/docs/reference/search
- Tavily Crawl, Map, Extract e Search: https://docs.tavily.com/documentation/api-reference/endpoint/crawl
- Brave LLM Context, contenuto pre-estratto, token budget e metadata: https://api-dashboard.search.brave.com/documentation/services/llm-context
- Jina Reader, engine direct/browser e Search endpoint separato: https://jina.ai/reader/
- Firecrawl Scrape/Search/Map/Crawl/Interact API: https://docs.firecrawl.dev/api-reference/endpoint/scrape
- CRW installazione, modalità standalone e Docker sidecar: https://docs.fastcrw.com/installation/ e https://docs.fastcrw.com/self-hosting/
