# TermSearch — sicurezza, SSRF ed egress

**Ref di codice ispezionato:** `21d9758e253f1ff9d7c5943e1935b453e5e61cf3`.

## Controlli osservati nel fetcher

Il modulo `src/fetch/ssrf-guard.js`:
- accetta soltanto URL HTTP/HTTPS;
- rifiuta hostname vuoto e `localhost`;
- risolve il DNS e rifiuta indirizzi IPv4/IPv6 classificati privati/interni;
- riapplica il controllo durante la risoluzione usata dalla connessione, riducendo il rischio DNS rebinding;
- usa un trasporto HTTP/HTTPS controllato;
- segue al massimo 5 redirect e rivalida ogni destinazione;
- applica un limite massimo di byte quando richiesto dal chiamante.

Il fetcher documentale usa `assertPublicUrl` e `safeFetch`. I test presenti nel tree coprono host guard e SSRF guard.

## Limiti della prova

Questi controlli sono un'importante base, non una certificazione completa di sicurezza:
- la logica di classificazione degli IP va mantenuta sotto test per tutti i range speciali IPv4/IPv6;
- non è dimostrato che ogni eventuale nuovo crawler o browser riutilizzi `safeFetch`;
- un URL iniziale validato non protegge automaticamente le richieste successive effettuate da un crawler terzo;
- i provider cloud introducono un percorso egress distinto;
- non risultano nel tree test specifici per crawl, redirect avversariali end-to-end, sitemap, browser rendering o adapter cloud.

Prima di integrare un crawler, ogni richiesta e redirect devono attraversare un trasporto controllato o una policy equivalente a livello di rete. Se non è possibile imporlo, non passargli URL arbitrari o input non fidati.

## Policy cloud

Exa, Tavily, Brave LLM Context, Jina, Firecrawl e CRW Cloud sono servizi remoti candidati, non componenti già attivi nel ref esaminato. L'invio di URL o contenuti è egress. Escludere URL con credenziali, cookie, token in query, host privati e dati personali; registrare provider, categoria dati, quota e costo. Le chiavi vanno solo nella configurazione privata.

## Planner AI

d1 può proporre il livello di acquisizione ma non è una security boundary. Non può ampliare allowlist, limiti, egress consentito, destinazioni o capability. Output invalido, timeout o confidenza insufficiente devono portare a fallback conservativo o stop.

## Verifiche mancanti

- suite SSRF per tutti i range IPv4/IPv6 e DNS con risposte miste;
- test redirect multi-hop e DNS rebinding end-to-end;
- verifica che crawler/browser riutilizzino il trasporto controllato;
- test di limiti byte/tempo/concorrenza e rate limiting;
- policy egress per ogni provider cloud;
- test di redazione di chiavi e URL sensibili nei log/report.