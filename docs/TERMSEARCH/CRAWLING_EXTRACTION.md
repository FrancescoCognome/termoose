# TermSearch — crawling, fetch ed estrazione

**Fonte:** `src/fetch/document.js`, `src/fetch/ssrf-guard.js` e `src/api/routes.js` upstream, consultati il 17 dicembre 2026.

## Fetch di URL

`fetchReadableDocument()`:
- valida URL HTTP/HTTPS e rifiuta destinazioni locali/private secondo il guard;
- usa `safeFetch()` per ricontrollare DNS alla connessione e ogni redirect;
- accetta HTML, XHTML e testo semplice;
- limita il corpo acquisito a 180.000 byte;
- rimuove script, style, noscript e markup;
- estrae titolo e alcuni metadati;
- restituisce testo ripulito, URL e titolo.

È una pulizia HTML leggera, non un estrattore editoriale semantico.

## Endpoint `POST /api/fetch`

Accetta un array di URL, richiede almeno un elemento, limita la richiesta a 10 URL e restituisce un risultato per ciascun URL, inclusi eventuali errori.

## Site scan `POST /api/scan`

L'API riceve `url`, `query` e `max_pages`; il limite lato API è al massimo 8 pagine.

`scanSitePages()`:
1. valida e scarica la homepage;
2. estrae link HTML relativi o assoluti;
3. mantiene link sullo stesso hostname;
4. filtra alcuni percorsi di autenticazione e file statici;
5. deduplica gli URL;
6. considera al massimo 40 link candidati;
7. assegna un punteggio semplice in base alle parole della query nel percorso URL;
8. recupera le pagine selezionate tramite il fetcher protetto.

La scansione è limitata alla homepage e a link raccolti da essa. Non è crawling ricorsivo multi-livello, non ha una frontier persistente, non dichiara gestione sitemap/robots e non esegue JavaScript.

## Gap osservati nel codice consultato

- Nessun rendering browser headless.
- Nessun crawler ricorsivo multi-livello con scheduler/frontier persistente.
- Nessun estrattore editoriale dedicato.
- Nessun contratto comune per crawl job asincroni, stato, cancellazione e ripresa.
- Nessun benchmark fisico Termux di throughput, RAM, CPU, batteria e qualità.

## Pipeline target proposta

1. Fetch HTTP controllato.
2. Estrazione HTML e metadati.
3. Estrattore editoriale dedicato se migliora la qualità.
4. Crawling limitato per dominio, profondità, URL, tempo e byte.
5. Rendering JavaScript soltanto quando il fetch leggero non basta.
6. Provider cloud come fallback selettivo e solo se l'egress è consentito.
7. Dossier evidenze con provenienza multipla, cache e output normalizzato.

Il planner può scegliere il livello minimo sufficiente, ma non può modificare i limiti di sicurezza. Qualunque crawler/estrattore deve usare il trasporto controllato da TermSearch o dimostrare un controllo equivalente su ogni richiesta e redirect.