# TermSearch — documentazione corrente

**Stato della scheda:** distillazione documentale, 17 dicembre 2026.  
**Repository upstream verificato:** [DioNanos/termsearch](https://github.com/DioNanos/termsearch).  
**Ref upstream:** `main` @ `21d9758e253f1ff9d7c5943e1935b453e5e61cf3` (commit del 11 giugno 2026).  
**Versione package:** `0.3.16` · **Licenza:** Apache-2.0 · **Runtime dichiarato:** Node.js ≥18, Express come unica dipendenza npm diretta.

Questa directory sostituisce `docs/WEB_SEARCH.md` come punto di ingresso operativo. Il documento originale e il benchmark storico restano conservati senza modifiche durante questa tranche.

## Stato sintetico

- **CONFERMATO — upstream:** TermSearch è un'applicazione Node.js/Express separata, con ricerca multi-provider, cache L1/L2, fetch documentale, protezione SSRF, summary AI in due fasi e API SSE.
- **OSSERVATO — codice upstream:** il branch `main` è al commit indicato sopra; il repository dichiara `pushed_at` 12 giugno 2026. Non risultano commit più recenti nel branch esaminato.
- **DA VERIFICARE — dispositivo:** versione e working tree realmente installati in Termux, configurazione locale, processi, endpoint e budget Qwen attivi. Le prove storiche non attestano lo stato corrente del telefono.
- **OSSERVATO — distinzione README/codice:** i toggle «Web Scrapers» del frontend controllano provider di ricerca HTML (tra cui Yandex, Ahmia e Marginalia), non il crawling di siti. Il README descrive `POST /api/scan` e la route è effettivamente registrata in `src/api/routes.js`: richiama `scanSitePages`, applica rate limit e limita `max_pages` a 8. La scansione resta superficiale e non equivale a un crawler general-purpose.
- **DECISO MA NON INTEGRATO — Termoose:** aggregatore hybrid, priorità Balanced, ruoli d1/AILO/Obsessive/Qwen, schema JSON 1.0, modalità Quick/Balanced/Deep ed escalation.
- **PROPOSTA — pipeline acquisizione:** livelli L0–L5 con fetch locale, estrazione, crawl controllato, rendering JS on-demand e fallback cloud autorizzato. Nessun crawler esterno è selezionato o installato sulla base della sola documentazione.

## Schede

- [Architettura e stato effettivo](ARCHITECTURE.md)
- [Provider di ricerca](SEARCH_PROVIDERS.md)
- [Crawling e discovery](CRAWLING.md)
- [Scraping e fetch](SCRAPING.md)
- [Estrazione e dossier delle evidenze](EXTRACTION.md)
- [Aggregazione AI e modelli](AI_AGGREGATION.md)
- [Sicurezza, SSRF ed egress](SECURITY.md)
- [Benchmark, candidati e protocollo Termux](BENCHMARKS.md)

## Fonti canoniche e storiche

- [Specifiche consolidate precedenti](../WEB_SEARCH.md) — fonte storica cumulativa, 28 novembre 2026.
- [Benchmark e protocollo originari](../WEB_SEARCH_BENCHMARKS_2026-11.md) — revisione documentale del 28 novembre; nessun benchmark comparativo sul telefono è attestato.
- [Qwen3.5 thinking e budget](../TERMSEARCH_QWEN_REASONING_2026-11-25.md) — prova storica 512 riuscita e decisione 1536 non verificata.
- [Registro decisioni](../DECISIONS.md) e [dipendenze](../DEPENDENCIES.md).

## Regola di prevalenza

Per lo stato del codice upstream prevalgono i file del repository upstream al commit indicato, non gli snapshot conversazionali. Per lo stato Termux prevale una verifica locale recente fornita dal proprietario. Per le scelte Termoose prevalgono le decisioni approvate; una decisione non integrata non è una feature. Se cambia il ref upstream, aggiornare le schede e il catalogo documentale, conservando il precedente pin come provenienza.