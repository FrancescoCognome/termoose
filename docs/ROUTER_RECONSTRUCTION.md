# Ricostruzione del router Goose — ultima revisione testata

**Data di riferimento:** 22 novembre 2026  
**Fonti:** `Kai + Goose - Parte 2.md`, conversazione caricata dall'utente, e snapshot iniziale del router estratto da quella conversazione.  
**Natura:** ricostruzione deterministica della revisione storica più recente documentata. Il confronto read-only del 26 novembre ha dimostrato la corrispondenza esatta con il sorgente live dopo la normalizzazione di tre duplicazioni e della sanitizzazione; non è stata eseguita una prova runtime.

## Artefatto congelato

Il sorgente ricostruito è conservato compresso in:

`archive/recovered-2026-11-22/router-last-tested.py.gz`

Per estrarlo dalla radice del repository:

```bash
gzip -dc archive/recovered-2026-11-22/router-last-tested.py.gz > /tmp/router-last-tested.py
python3 -m py_compile /tmp/router-last-tested.py
sha256sum /tmp/router-last-tested.py
```

Hash e controlli sono in `archive/recovered-2026-11-22/router-last-tested.sha256`. L'hash si riferisce ai byte del sorgente decompresso; l'archivio gzip ha un hash distinto.

## Metodo di ricostruzione

1. Estratto il blocco completo `router.py` del 22 novembre dalla seconda conversazione, non lo snapshot router-v4.
2. Applicata la correzione Goose 1.6.0 per la delega in due passaggi: `dynamic_task__create_task` seguito da `subagent__execute_task`.
3. Sostituito il limitatore prudenziale con il saldo Groq `x-ratelimit-remaining-tokens`, replenishment e gestione 429.
4. Applicata la guardia per pattern distruttivi e la conferma utente che autorizza un singolo comando per 120 secondi.
5. Aggiornati i prompt worker/coordinatore con le istruzioni agenda/Mindwtr, verifica delle scritture e data/ora Europe/Rome.
6. Aggiornati i criteri d1 a `intent2` e aggiunto shadow logging asincrono in `decisions.jsonl`.
7. Aggiunta la dieta condizionata: agenda/matematica ricevono solo `developer__shell` se la confidenza d1 è almeno 0,7; in caso contrario i tool restano invariati.
8. Applicati i limiti finali: coordinatore `max_tokens=2000`, stima output limitata a 600 token, esecuzione sequenziale e output elenco limitato alle prime 40 righe più totale.

Le patch sono state applicate nell'ordine della conversazione. Le stringhe di ancoraggio attese sono state controllate durante la ricostruzione; il risultato finale è stato compilato staticamente.

## Verifiche eseguite in questa ricostruzione

- `python3 -m py_compile`: superato.
- Test delle regex di guardia: esempi `rm -rf`, `mkfs`, `shutdown` rilevati; `ls -la` non bloccato.
- Fixture di `apply_diet`: intento `agenda` restringe i tool a `developer__shell`.
- Generazione della data/ora locale: verificata.

Questi controlli sono statici/unitari e non sostituiscono le prove runtime originali.

## Risultati runtime storici associati

L'utente ha confermato che non ci sono state modifiche al router dopo i test del 22 novembre. I risultati restano quindi l'ultimo stato runtime noto:
- lettura task Mindwtr: 51 s;
- calcolo 18% di 2450 tramite comando: 43 s, risultato 441;
- elenco file: 92 elementi, totale corretto, 163 s con cold start;
- chiamate cloud/subagent con `execution_mode: sequential`;
- nessun `finish_reason=length` nella risposta cloud finale di quella prova.

La cattura del 26 novembre non ha verificato processi, porte o backend attivi e non ha eseguito richieste al router. Non dichiarare attivi oggi processi, porte o backend solo sulla base dei risultati storici.

## Limiti e rischi preservati

- La guardia di sicurezza non copre le risposte in streaming e non è una sandbox; i pattern non coprono tutte le varianti sintattiche.
- `KAI_ALLOW_DANGER=1` disabilita la guardia.
- La conferma è basata sul conteggio dei messaggi utente e sul testo della conferma; non equivale a un'autorizzazione robusta a livello di sistema.
- Nessun limite massimo al `Content-Length` e nessuna autenticazione locale sono documentati.
- L'avvio d1 usa `shell=True`; lo stop usa `pkill -9 -f`.
- Il relay non inoltra integralmente status/header del backend e la gestione della disconnessione client è incompleta.
- Log e tool call possono contenere dati sensibili.
- La dieta d1 non è una policy di sicurezza e il classificatore non autorizza comandi.

## Confronto con il sorgente live — 26 novembre 2026

Il bundle read-only acquisito da Termux ha registrato il sorgente originale live (`7ae3ab12cb5505580190f74c45fcbc33dff0ad1fd49c85024f81d53223056b22`, 24.349 byte). La copia sanitizzata è stata normalizzata in un file temporaneo: rimozione della seconda definizione `CONFIRM`, del secondo ramo di autorizzazione in `relay()` e del secondo blocco di conferma in `do_POST()`; ripristino del prefisso letterale `Bearer` nell'header, sostituito dal redattore.

Il risultato normalizzato è di 23.356 byte e ha esattamente l'hash del sorgente congelato: `ee2d868295fad35465548b08d233fd825e3081678cc2eeee48bbdc6028176b41`. Non restano differenze non spiegate. Le tre duplicazioni sono ridondanti e non modificano il flusso previsto; non sono state corrette sul dispositivo.

La cattura ha superato `py_compile` per i file Python e `bash -n` per gli script shell raccolti. Non sono stati avviati processi, effettuate richieste HTTP o ripetuti i test funzionali sul telefono. I dettagli e i rischi sono in [ROUTER_AUDIT_2026-11-26.md](ROUTER_AUDIT_2026-11-26.md).

## Regola di promozione

Questo artefatto è congelato per provenienza e confronto. Non copiarlo sopra il router live. Prima di un'eventuale promozione occorre completare hardening e test di regressione, definire il mapping ai contratti, documentare attivazione e rollback e ottenere autorizzazione esplicita al deployment. Il runtime non è stato modificato.
