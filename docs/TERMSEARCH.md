# TermSearch — dipendenza esterna indipendente

**Stato:** scheda consolidata della dipendenza e della sua integrazione prevista; non certifica il checkout locale né l'attivazione dei provider.
**Fonte upstream verificata:** `DioNanos/termsearch` @ [`21d9758e253f1ff9d7c5943e1935b453e5e61cf3`](https://github.com/DioNanos/termsearch/commit/21d9758e253f1ff9d7c5943e1935b453e5e61cf3), 11 giugno 2026.

## 1. Confine e provenienza

TermSearch è una **dipendenza esterna indipendente di Termoose/Segretar IA**: mantiene repository, codice e lifecycle propri. Il repository principale conserva soltanto decisioni, contratti, configurazioni non segrete e adapter necessari; le modifiche all'applicazione si sviluppano nell'upstream.

Il ref verificato dichiara package `0.3.16`, licenza Apache-2.0, Node.js `>=18` ed Express `^4.18.2` come unica dipendenza npm diretta. Il checkout locale `~/termsearch`, il commit effettivamente installato, le modifiche non committate e la configurazione Termux non sono verificati da questa ispezione repository-side.

## 2. Capacità upstream osservate

| Area | Moduli principali | Capacità osservata |
|---|---|---|
| Server/API | `src/server.js`, `src/api/routes.js` | Express, API HTTP e SSE |
| Search | `src/search/engine.js`, `providers/*` | Fan-out, merge, ranking per diversità, stato provider e cache |
| Cache | `src/search/cache.js` | Cache L1 in memoria e L2 su disco |
| Fetch | `src/fetch/document.js` | Fetch singolo/batch, estrazione testuale e scansione superficiale |
| SSRF | `src/fetch/ssrf-guard.js` | Validazione URL, DNS collegato alla connessione e redirect rivalidati |
| AI | `src/ai/orchestrator.js`, `summary.js` | Selezione URL, fetch e sintesi in due fasi |
| Client AI | `src/ai/providers/openai-compat.js` | Endpoint OpenAI-compatible e ramo Anthropic; streaming e separazione reasoning/content |
| Moduli specializzati | `src/social/*`, `src/torrent/*` | Scraper per domini specifici, non crawler web general-purpose |

L'orchestratore upstream usa un solo endpoint/modello AI per la sintesi: non implementa ruoli separati d1/AILO/Obsessive/Qwen né i profili Quick/Balanced/Deep. Il default osservato è `max_tokens=1200` e timeout 90 secondi; la selezione URL usa un passaggio AI con fallback e limiti di fetch configurabili. Il client gestisce `reasoning_content` e blocchi `<think>`, ma non espone parametri generici per `chat_template_kwargs`, `reasoning_format` o `reasoning_budget`.

## 3. Provider di ricerca

Il registry diretto di `src/search/engine.js` contiene:

| Provider | Condizione osservata nel ref |
|---|---|
| DuckDuckGo, Wikipedia | Sempre abilitati |
| Brave | Richiede `enabled` e `api_key` |
| Mojeek | Richiede `enabled` e `api_key` |
| SearXNG | Richiede `enabled` e `url` |
| Startpage, Qwant, Ecosia | Abilitati salvo disattivazione |
| Yandex, Ahmia, Marginalia | Abilitati salvo disattivazione |
| GitHub | Provider esplicito, non incluso nel default |

L'array `DEFAULTS.search.providers` non è sufficiente per dedurre il piano effettivo: il registry e i relativi controlli `enabled` determinano i provider disponibili. Alias aggiuntivi possono essere inoltrati a SearXNG; un alias non prova l'esistenza di un adapter diretto.

Brave Search e Mojeek hanno adapter nel codice; chiavi e attivazione locali restano da verificare. Tavily Search, Tavily Extract/Map/Crawl, Brave LLM Context, Exa, Jina Reader, Firecrawl e CRW Cloud non sono integrati nel ref esaminato. I toggle frontend «Web Scrapers» controllano provider di ricerca HTML, non il crawling di un sito.

## 4. Fetch, scraping e crawling

Queste capacità sono distinte:

- **Search:** scopre risultati tramite provider/indici.
- **Fetch/extraction:** recupera una pagina nota e la converte in testo.
- **Scraping:** acquisisce contenuto strutturato o specializzato da una pagina/sito.
- **Crawling:** segue link e costruisce una frontier con limiti di dominio, profondità, concorrenza e budget.

Il fetcher documentale restituisce `{url,title,content,status}`, estrae titolo e testo, tronca il contenuto e usa una cache documentale. Il timeout predefinito osservato è 12 secondi. I moduli social/torrent sono scraper verticali: non dimostrano un crawler general-purpose o un browser JavaScript.

### Endpoint `POST /api/scan`

La route è registrata in `src/api/routes.js`: applica il rate limit generale, richiede `url` e `query`, limita la query a 200 caratteri, porta `max_pages` a un massimo di 8 e richiama `scanSitePages()`. L'helper ha default 4 pagine, legge la homepage e seleziona link dello stesso host con una scansione HTML superficiale. Restituisce pagine con URL, titolo e contenuto limitato.

È una scansione superficiale e bounded, **non** un crawler general-purpose: il ref non dimostra sitemap/feed discovery, frontier ricorsiva persistente, ripresa dopo crash, scheduling, gestione robots, paginazione robusta, rendering JavaScript o browser interaction.

## 5. Sicurezza fetch ed egress

`assertPublicUrl` accetta soltanto HTTP/HTTPS, rifiuta hostname vuoto/localhost e indirizzi IPv4/IPv6 privati o interni. `safeFetch` riapplica la verifica DNS nel lookup usato dalla connessione, riducendo il rischio di DNS rebinding; segue al massimo 5 redirect e rivalida ogni destinazione. Il fetcher usa il trasporto controllato e può imporre un limite di byte.

Questi controlli sono una base, non una certificazione completa: non è dimostrato che ogni crawler/browser futuro li riutilizzi. Un URL iniziale validato non protegge richieste successive fatte da un crawler terzo. Ogni richiesta e redirect devono attraversare un trasporto controllato o una policy equivalente a livello di rete.

Provider cloud e browser remoti sono percorsi di egress distinti. Non inviare URL con credenziali, cookie, token in query, host privati o dati personali. Provider, categoria dati, quote, costi e retention richiedono policy esplicita. Un fallback cloud non può essere attivato soltanto perché lo propone un modello.

## 6. Estrazione e dossier delle evidenze — obiettivo Termoose

L'upstream restituisce documenti testuali semplici; il dossier strutturato è un obiettivo di integrazione, non una capacità già implementata. Ogni evidenza dovrà mantenere almeno ID stabile, query, URL, titolo, estratto/contenuto, data di acquisizione, provider, provenienza e versione dell'estrattore. La deduplicazione deve aggregare fonti equivalenti senza perdere l'elenco dei provider che hanno trovato la pagina.

Il contratto JSON 1.0 previsto include `direct_answer`, `key_points`, `conflicts`, `limitations` e `insufficient_evidence`. Output invalido, timeout o evidenza insufficiente devono produrre fallback conservativo o dichiarazione di insufficienza, non fatti inventati.

## 7. Architettura Termoose decisa, non integrata

La direzione concordata per l'integrazione nel progetto esistente è:

- aggregatore **hybrid**, priorità iniziale **Balanced**;
- d1-omni-600M come Decision Engine primario e d1-3B come fallback;
- AILO-152M-v2-ITA per preparazione query italiane e percorso Quick;
- Obsessive-1.7B come specialista di ricerca fattuale in inglese;
- Qwen3.5-0.8B per estrazione, confronto, verifica, conflitti e sintesi italiana;
- profili Quick/Balanced/Deep con escalation deterministica decisa da d1.

Questi ruoli e profili non sono implementati nel ref upstream esaminato e non certificano la presenza o l'attività dei modelli su Termux. Le soglie d1, i budget di query/round e il reasoning budget Qwen restano da validare.

## 8. Benchmark e criteri di adozione

Non risulta eseguito un benchmark comparativo sul dispositivo Termux. I numeri pubblicati dai vendor sono benchmark dichiarati, non prove indipendenti; Linux/x86_64 non certifica Android ARM64. Search, fetch, extraction, crawling e rendering JS vanno confrontati separatamente sullo stesso corpus.

Tra i candidati documentati: Trafilatura per estrazione editoriale; Spider HTTP-only e CRW standalone per crawling, subordinati a prove ARM64/Termux. Nessun crawler esterno è approvato sulla sola base della documentazione upstream.

Un componente entra nello stack soltanto dopo installazione riproducibile su ARM64/Termux, vantaggio misurabile, limiti di risorse rispettati, test SSRF/redirect, policy egress, licenza e manutenzione accettabili.

## Fonti upstream

- [Repository e ref verificato](https://github.com/DioNanos/termsearch/tree/21d9758e253f1ff9d7c5943e1935b453e5e61cf3)
- [package.json](https://github.com/DioNanos/termsearch/blob/21d9758e253f1ff9d7c5943e1935b453e5e61cf3/package.json)
- [Search registry](https://github.com/DioNanos/termsearch/blob/21d9758e253f1ff9d7c5943e1935b453e5e61cf3/src/search/engine.js)
- [API routes](https://github.com/DioNanos/termsearch/blob/21d9758e253f1ff9d7c5943e1935b453e5e61cf3/src/api/routes.js)
- [Document fetcher](https://github.com/DioNanos/termsearch/blob/21d9758e253f1ff9d7c5943e1935b453e5e61cf3/src/fetch/document.js)
- [SSRF guard](https://github.com/DioNanos/termsearch/blob/21d9758e253f1ff9d7c5943e1935b453e5e61cf3/src/fetch/ssrf-guard.js)
- [AI orchestrator](https://github.com/DioNanos/termsearch/blob/21d9758e253f1ff9d7c5943e1935b453e5e61cf3/src/ai/orchestrator.js)
