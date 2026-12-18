# TermSearch — provider di ricerca

**Ref upstream ispezionato:** `21d9758e253f1ff9d7c5943e1935b453e5e61cf3`.

## Provider diretti nel registry

Nel codice `src/search/engine.js` sono registrati i seguenti provider:

| Provider | Attivazione osservata nel codice | Ruolo |
|---|---|---|
| DuckDuckGo | Sempre abilitato | Ricerca web senza chiave |
| Wikipedia | Sempre abilitato | Ricerca enciclopedica |
| Brave Search | Richiede `enabled` e `api_key` | Search API remota |
| Mojeek | Richiede `enabled` e `api_key` | Search API remota |
| SearXNG | Richiede `enabled` e `url` | Metasearch self-hosted |
| Startpage | Abilitato salvo disattivazione | Search web |
| Qwant | Abilitato salvo disattivazione | Search web |
| Ecosia | Abilitato salvo disattivazione | Search web |
| Yandex | Abilitato salvo disattivazione | Search web |
| Ahmia | Abilitato salvo disattivazione | Search specializzata |
| Marginalia | Abilitato salvo disattivazione | Search alternativa |
| GitHub | Provider esplicito, non default | Ricerca GitHub |

Il `DEFAULTS.search.providers` contiene una lista storica breve; il piano effettivo del motore deriva dal `PROVIDER_REGISTRY` e dai relativi controlli `enabled`. Non usare il solo array di default per dedurre l'insieme effettivo dei provider interrogati.

Il motore gestisce alias e nomi di engine aggiuntivi per inoltrarli a SearXNG quando configurato. La presenza di un nome in `ALLOWED_ENGINES` non dimostra l'esistenza di un adapter diretto dedicato.

## Stato di provider e servizi candidati

| Prodotto | Funzione corretta | Stato per TermSearch |
|---|---|---|
| Brave Search | Discovery di risultati URL/snippet | Adapter presente nel codice; chiave e attivazione locali da verificare |
| Brave LLM Context | Ricerca con chunk e metadata già estratti | Non presente nel registry ispezionato; candidato remoto distinto |
| Mojeek API | Search | Adapter presente; chiave/attivazione locali da verificare |
| SearXNG | Metasearch federata | Adapter presente; istanza locale Termux non verificata |
| Tavily Search | Search cloud | Non presente nel codice ispezionato |
| Tavily Extract / Map / Crawl | Estrazione URL, mappatura/crawl cloud | Non integrati nel ref esaminato |
| Exa Search / Contents | Search semantica e contenuti | Non integrati nel ref esaminato |
| Jina Reader | Lettura URL → Markdown/testo remoto | Non integrato nel ref esaminato |
| Firecrawl Cloud | Scrape, Map, Crawl, Search cloud | Non integrato nel ref esaminato |
| CRW Cloud | Search, Scrape, Map, Crawl, Extract cloud | Non integrato nel ref esaminato |

Brave Search non va confuso con Brave LLM Context; Tavily Search non dimostra l'esistenza di Tavily Crawl; Jina Reader non è un crawler general-purpose; Exa Contents non è una frontier di crawling di un sito.

## Regole di integrazione

1. Un adapter per prodotto/endpoint, con schema di risposta normalizzato e capability dichiarata.
2. Ricerca, estrazione URL singolo, map, crawl e browser interaction sono operazioni diverse: benchmark separati.
3. Quote, rate limit, costo e policy dati vanno registrati per endpoint e piano, non per brand in astratto.
4. Chiavi API soltanto nella configurazione privata; non inserirle in repository, fixture o report.
5. L'egress verso provider cloud è una decisione di policy: non inviare URL con credenziali, query tokenizzate, host privati o dati personali.
6. Il fallback cloud non può essere attivato soltanto perché un modello lo propone; serve una configurazione esplicita e una policy deterministica.

## Fonti storiche

La valutazione comparativa completa dei candidati è in `../WEB_SEARCH_BENCHMARKS_2026-11.md`. Questa scheda riporta lo stato del codice upstream al ref indicato, non lo stato della configurazione locale Termux.