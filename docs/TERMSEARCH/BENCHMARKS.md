# TermSearch — benchmark e selezione dei componenti

**Stato:** revisione documentale upstream, 28 novembre 2026; benchmark comparativo su Android/Termux non eseguito.

## Regole di lettura

- I numeri dei maintainer sono benchmark vendor, non prove indipendenti.
- Un benchmark su Linux/x86_64 non certifica Android ARM64.
- Search, fetch, extraction, crawling e rendering JS sono task diversi: confrontarli separatamente.
- Nessun candidato è approvato senza installazione e prova riproducibile sul dispositivo target.

## Baseline e candidati

| Livello | Baseline/candidato | Valutazione |
|---|---|---|
| L0 fetch | Node.js fetch/undici | Baseline obbligatoria, già coerente con TermSearch |
| L1 parser | Parser Node/Cheerio | Confrontare su HTML identico |
| L1 extraction | Trafilatura | Candidato prioritario per qualità editoriale; costo Python da misurare |
| L2 crawl Node | Implementazione minima Node vs Crawlee HTTP/Cheerio | Misurare il valore aggiunto di queue, retry e concurrency |
| L2/L3 crawler | Spider HTTP-only e CRW standalone | Prove ARM64/Termux condizionali; non approvati |
| L3 alternativa | Scrapy | Solo se servono scheduler/middleware non coperti dagli altri |
| L4 browser | Lightpanda + launcher Termux | Esperimento separato; compatibilità e footprint non verificati |
| L5 cloud | Exa, Tavily, Brave Search/LLM Context, Jina, Firecrawl, CRW Cloud | Adapter per singola capacità; policy egress, quote e costi |

Crawl4AI, Playwright e Firecrawl self-hosted non sono candidati al runtime ordinario sul telefono per il costo del browser o l'infrastruttura richiesta; restano riferimenti funzionali/host esterno.

## Benchmark pubblici storici

La revisione del 28 novembre riportava:
- Trafilatura 1.2.2 su corpus di 750 documenti (18 maggio 2022): F-score 0,900–0,909 secondo modalità; dati storici upstream, non Termux.
- CRW su dataset Firecrawl scrape-content-dataset-v1 (1.000 URL, concorrenza 5): truth-recall dichiarato 63,74% contro Crawl4AI 59,95% e Firecrawl 56,04%; p50 1.914 ms per CRW. È un benchmark pubblicato dal vendor CRW, non indipendente.
- Lightpanda: 123 MB contro 2 GB e 5 s contro 46 s su 100 pagine secondo il progetto; non prova compatibilità Android.

Non sommare questi dati o usarli per decretare un vincitore: dataset, ambiente e task differiscono.

## Protocollo Termux

1. Registrare modello dispositivo, Android, Termux, Node/Python/Rust, commit, configurazione, rete, temperatura e spazio.
2. Usare un corpus versionato con articolo statico, pagina boilerplate, SPA, lazy loading, sitemap/feed, paginazione, redirect, PDF e pagina bloccata.
3. Ripetere almeno 5 volte, a freddo e a caldo; riportare mediana e p95.
4. Misurare install success, startup, RSS idle/picco, CPU, wall time, throughput, byte rete, qualità precision/recall/F1, metadata accuracy, link recall, crawl coverage, JS success, errori/retry, batteria/temperatura e costo per 1.000 pagine utili.
5. Isolare le fasi: stesso HTML per gli estrattori; stessi seed/limiti per i crawler; stessi URL per provider Extract; stessa query per provider Search.
6. Usare soltanto pagine pubbliche e URL privi di credenziali/sessioni; ogni provider remoto richiede policy egress esplicita.

## Ordine prove

1. Node fetch + parser nativo.
2. Trafilatura.
3. Baseline crawler Node contro Crawlee Cheerio.
4. Spider HTTP-only e CRW standalone.
5. Scrapy solo se emerge un requisito concreto.
6. Lightpanda isolato.
7. Provider cloud per operazioni equivalenti.

## Gate di promozione

Un componente entra nello stack solo se: si installa riproducibilmente su ARM64/Termux; dimostra un vantaggio misurabile sul corpus; rispetta limiti di risorse; passa i controlli SSRF/redirect e policy; ha licenza e manutenzione accettabili. Fino ad allora resta candidato o esperimento.