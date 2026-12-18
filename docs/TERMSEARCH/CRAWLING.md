# TermSearch — crawling e discovery

**Stato:** descrizione del codice upstream al ref `21d9758e253f1ff9d7c5943e1935b453e5e61cf3` e requisiti Termoose non implementati.

## Distinzioni

- **Search:** scopre risultati tramite indici/provider.
- **Fetch:** recupera un URL già noto.
- **Scraping/extraction:** trasforma una pagina recuperata in contenuto utile.
- **Crawling:** segue link e costruisce una frontier di URL con limiti di dominio, profondità, concorrenza e budget.
- **Browser rendering:** esegue JavaScript e interazioni per acquisire contenuto che il fetch HTTP non espone.

Queste capacità non sono intercambiabili e non vanno aggregate sotto l'etichetta generica «scraper».

## Capacità osservate nell'upstream

`src/fetch/document.js` esporta `scanSitePages(baseUrl, query, maxPages=4)`. La funzione:
- valida l'URL iniziale e scarica la homepage tramite `safeFetch`;
- limita il numero di pagine a un massimo di 8;
- cerca nel markup fino a 40 link con espressioni regolari;
- accetta link con lo stesso hostname;
- esclude alcuni percorsi/estensioni comuni (login, account, immagini, script, archivi e simili);
- assegna un punteggio semplice in base alle parole della query presenti nel pathname;
- recupera in parallelo fino a `maxPages - 1` pagine selezionate e restituisce homepage più documenti riusciti.

Questa è una scansione superficiale e limitata, non un crawler general-purpose: non dimostra sitemap/feed discovery, paginazione robusta, profondità ricorsiva, frontier persistente, ripresa dopo crash, scheduling, gestione robots, rendering JavaScript o browser interaction.

## Endpoint HTTP di scansione

Nel ref esaminato `src/api/routes.js` registra effettivamente `POST /api/scan`. La route:
- applica il rate limit generale;
- richiede `url` e `query`;
- limita `max_pages` a un massimo di 8;
- richiama `scanSitePages()`;
- restituisce URL, titolo e contenuto troncato a 3.000 caratteri per pagina.

La route è quindi presente e collegata all'helper. La capacità resta una scansione superficiale, non un crawler general-purpose. I toggle «Web Scrapers» del frontend sono invece provider di ricerca HTML (ad esempio Yandex, Ahmia e Marginalia), non controlli del site scan.

**Correzione di provenienza:** la precedente affermazione di assenza della route era errata. Il codice `src/api/routes.js` al ref `21d9758e253f1ff9d7c5943e1935b453e5e61cf3` contiene la registrazione OpenAPI intorno alle righe 266–272 e l'handler effettivo alle righe 684–693 ([registrazione](https://github.com/DioNanos/termsearch/blob/21d9758e253f1ff9d7c5943e1935b453e5e61cf3/src/api/routes.js#L266-L272), [handler](https://github.com/DioNanos/termsearch/blob/21d9758e253f1ff9d7c5943e1935b453e5e61cf3/src/api/routes.js#L684-L693)).

## Architettura di destinazione

La pipeline Termoose resta gerarchica e adattiva:

| Livello | Operazione | Percorso previsto |
|---|---|---|
| L0 | Fetch singolo | Node.js `fetch` / undici con trasporto controllato |
| L1 | Parsing/estrazione | Parser Node leggero; Trafilatura come candidato da benchmark |
| L2 | Discovery/crawl leggero | Link/sitemap/feed, frontier limitata e deduplicazione |
| L3 | Crawl articolato | Crawlee HTTP/Cheerio, Spider HTTP-only o CRW standalone solo dopo test |
| L4 | JavaScript | Lightpanda on-demand soltanto se verificato su Termux |
| L5 | Fallback remoto | Provider cloud specifico, se policy egress e configurazione lo consentono |

I livelli non sono una catena obbligatoria. Un URL noto parte da L0; una richiesta esplicita su una sezione può partire da L2; un browser o un provider remoto non devono essere avviati per default.

## Limiti deterministici obbligatori

Il planner può suggerire un livello ma non ampliare i limiti. Il codice deve imporre:
- allowlist/denylist e controllo SSRF su ogni URL e redirect;
- dominio, profondità, numero URL, byte, timeout, concorrenza e budget;
- policy robots e rate limit dove applicabili;
- deduplicazione con conservazione delle provenienze;
- arresto fail-closed in caso di schema planner invalido o policy non disponibile.

Nessun candidato crawler è approvato per Termux sulla sola base di documentazione upstream.