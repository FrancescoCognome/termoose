# TermSearch — fetch e scraping

**Ref upstream:** `21d9758e253f1ff9d7c5943e1935b453e5e61cf3`.

## Implementazione attuale

Il modulo `src/fetch/document.js` implementa:
- `fetchReadableDocument(url)` per il recupero di un documento;
- `batchFetch(urls)` per un gruppo di URL;
- `scanSitePages(baseUrl, query, maxPages)` come helper di scansione superficiale;
- estrazione del titolo e conversione HTML→testo tramite funzioni locali.

Limiti osservati:
- massimo 180.000 byte acquisiti per documento;
- timeout predefinito 12 secondi;
- accetta `text/html`, `text/plain` e `application/xhtml+xml`;
- rifiuta altri content type;
- rimuove markup tramite trasformazioni testuali/regex, senza un parser editoriale dedicato nel modulo;
- limita il contenuto normalizzato a circa 12.000 caratteri;
- cache documenti opzionale, con TTL 45 minuti quando il risultato viene inserito dal fetcher;
- batch fetch parallelo con esito per URL, senza un contratto di crawl persistente.

Il risultato base è un oggetto con URL, titolo, contenuto e stato. Non è ancora un dossier probatorio con identificatore stabile, autore, data, canonical URL, lingua, checksum, provenienze multiple e riferimenti di citazione.

## Scraper specializzati

Il repository contiene `src/social/scrapers.js` e `src/torrent/scrapers.js`. Sono moduli per domini applicativi specifici (social e torrent); la loro presenza non dimostra uno scraper web general-purpose, un crawler di link o un renderer JavaScript.

## Cosa manca rispetto al requisito Termoose

- estrazione editoriale robusta e confrontabile con un gold corpus;
- parsing strutturato di metadata/canonical/link;
- supporto PDF e formati oltre HTML/plain/XHTML;
- estrazione strutturata di tabelle e dati;
- crawling con frontier, profondità, sitemap/feed e paginazione;
- rendering JS on-demand;
- conservazione di fonti multiple per lo stesso URL/contenuto;
- contratti di output stabili per l'aggregatore AI.

## Direzione

Mantenere Node fetch/undici come baseline perché TermSearch è Node-first. Confrontare il parser nativo con Trafilatura su HTML identico; introdurre un runtime Python solo se il vantaggio di qualità supera il costo operativo e installativo su Termux. I crawler esterni devono essere integrati dietro adapter e usare un trasporto che mantenga le garanzie SSRF/redirect.