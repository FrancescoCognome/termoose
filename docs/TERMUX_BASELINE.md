# Baseline confermata Termux e TermSearch

**Aggiornata:** 26 novembre 2026  
**Natura:** baseline documentale basata sulle conversazioni e sulle conferme esplicite dell'utente, integrata da una cattura read-only del sorgente router il 26 novembre. Non è una verifica live dell'esecuzione dei servizi.

## Regola temporale

L'utente ha confermato il 26 novembre 2026 che non ci sono state modifiche dopo:
- i test del router/Goose e dell'agenda del 22 novembre;
- il round 14 della conversazione TermSearch.

Di conseguenza, gli esiti di quei test restano l'ultimo stato operativo noto e non devono essere declassati a obsoleti solo perché la verifica risale al 22 novembre. Restano comunque **test storici**, non una nuova verifica eseguita oggi. Una successiva modifica, verifica o contraddizione esplicita potrà sostituire questa baseline.

## Router Goose e agenda

L'utente ha confermato che dopo i test del 22 novembre:
- non sono state apportate modifiche al router;
- non sono state modificate `agenda.py` o la relativa configurazione;
- non è stata ricostruita llama.cpp né modificata la configurazione backend/modelli;
- non sono stati eseguiti ulteriori audit da terminale dopo le conversazioni caricate.

Restano quindi l'ultimo esito noto i test documentati di Goose/Groq, delega sequenziale e guardie, oltre ai test dell'agenda con Mindwtr/WebDAV/Nextcloud/rclone e calendario Android. I risultati e i limiti sono descritti in ROUTING.md, ROUTER_PATCH_HISTORY.md, AGENDA.md e nelle rispettive review statiche. Non dedurre che processi o porte siano attualmente attivi.

### Acquisizione sorgente router — 26 novembre

È stato acquisito in sola lettura `~/kai-ecosystem/scripts/router.py` con launcher e configurazioni selezionate. Il sorgente live, dopo aver rimosso tre duplicazioni ridondanti e invertito la sola sostituzione di sanitizzazione dell'header, coincide byte-per-byte con la ricostruzione congelata (`ee2d868295fad35465548b08d233fd825e3081678cc2eeee48bbdc6028176b41`).

La cattura non ha riavviato processi né modificato file. Compilazione Python e sintassi shell sono state superate sulla copia acquisita. Non sono stati verificati processi/porte attivi, esecuzione Goose o comportamento end-to-end. Il bundle non include metadati Git del checkout locale.

I rischi rilevati e il confronto degli hash sono descritti in `ROUTER_AUDIT_2026-11-26.md`.

## Intervento Shevery/rish

L'unica modifica successiva riferita riguarda l'esportazione da Shevery di `rish` e `rish_shizuku.dex` in `/storage/emulated/0/Shizuku`, con modifica del package ID in `rish` per usare `com.termux`.

L'utente riferisce che rish non è diventato operativo. Questa è un'intervento tentato senza effetto operativo dimostrato; non prova che il bridge funzioni e non modifica lo stato verificato dei test router/agenda/modelli del 22 novembre. Shevery resta alla versione 14.6.1; non è pianificato alcun aggiornamento.

## TermSearch

L'utente ha confermato che non ci sono state modifiche dopo il round 14. La configurazione Qwen3.5-0.8B descritta in WEB_SEARCH.md resta quindi l'ultimo stato locale riportato, non una verifica live attuale.

Non è noto se il checkout locale `~/termsearch` contenga ulteriori modifiche non pubblicate oltre a quelle già documentate. Questa incertezza va mantenuta aperta: prima di qualsiasi modifica al checkout occorre acquisire commit, working tree e diff, preservando tutte le modifiche locali.

### Provider Brave e Tavily

L'utente ha chiarito esplicitamente il 26 novembre che **né Brave né Tavily sono ancora integrati nel proprio setup TermSearch**. Entrambi sono pianificati, non provider locali attivi o verificati. L'eventuale presenza di codice o hook parziali nell'upstream Brave non equivale a configurazione, attivazione e test nel checkout locale. Tavily non risultava integrato nel codice v0.3.16 esaminato.

## Criteri per aggiornare questa baseline

1. Distinguere sempre test storico, stato riferito dall'utente, ispezione statica del repository e verifica live.
2. Non eseguire aggiornamenti o interventi sul dispositivo per il solo fatto che la documentazione è datata.
3. Prima di intervenire su TermSearch, acquisire e preservare il checkout locale.
4. Registrare ogni nuova modifica con data, fonte, comando/patch, risultato osservabile e rollback.
