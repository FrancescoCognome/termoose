# Audit dell'export Termux lean v3 — 27 novembre 2026

## Identificazione

- **Archivio:** `termoose-lean-export-v3-20261127-105451.tar.gz`
- **SHA-256:** `852721c9dd21064f0969c806eb449fe89ff46aeebe7031aabeee6dfc2ddf5c61`
- **Dimensione compressa:** 522.807 byte
- **Manifest:** 201 membri TAR, 169 file dichiarati/acquisiti, 1.594.532 byte non compressi.
- **Data di creazione riportata:** 2026-11-27T10:55:07.037510+01:00
- **Aree incluse:** `~/kai-ecosystem` e `~/termsearch`.
- **Aree non trovate nell'export:** checkout Termoose e workspace `~/termux`.
- **Metodo:** acquisizione read-only; non sono stati avviati o fermati processi e non sono state modificate configurazioni sul dispositivo.

L'archivio grezzo non viene committato: il repository conserva questo audit e gli identificativi della fonte, non i file runtime o l'intero workspace esterno.

## Integrità dell'archivio

- Tutte le 168 voci file di `FILE_MANIFEST.tsv` sono state verificate: SHA-256 e dimensione corrispondono ai contenuti archiviati.
- I 32 file Python presenti superano il parsing AST; questo verifica la sintassi, non il comportamento.
- Non sono stati trovati mismatch tra manifest e file.
- L'archivio non include oggetti Git, bundle Git, pesi modello, dipendenze, cache, log, sessioni, database o directory runtime `run/`.
- L'albero sorgente llama.cpp non è stato copiato; è presente soltanto un rapporto di provenienza Git.
- Il controllo dei nomi sensibili ha segnalato una fixture di test API_KEY in `scripts/test_pii_service.py` e nel relativo backup; non è stata identificata come credenziale attiva.

## Kai ecosystem

Il workspace contiene 57 file sorgente, circa 291 KB. Non è un repository Git e non contiene un README o una provenienza Git di progetto.

### Router

- `scripts/router.py`: SHA-256 `7ae3ab12cb5505580190f74c45fcbc33dff0ad1fd49c85024f81d53223056b22`.
- L'hash coincide esattamente con il sorgente originale acquisito nell'audit read-only del 26-11.
- Non emerge una divergenza sorgente fra la cattura del 26-11 e l'export v3.
- Restano validi i finding statici del router: guardia distruttiva bypassabile nel ramo SSE; approvazione non legata alla specifica azione; tool-diet fail-open se la allowlist diventa vuota; controllo esclusività backend saltato quando la porta richiesta risulta già sana; concorrenza cloud non imposta da un semaphore di richiesta; assenza di autenticazione HTTP locale; nessun limite body; uso di `pkill -9 -f` e `shell=True` in un launcher; log con estratti di testo utente, output, reasoning e tool call.
- L'export non costituisce una nuova prova funzionale né una verifica dei processi attivi.

### Agenda

- `scripts/agenda.py` ha Git blob SHA-1 `36676b33e89f45ff38fd6bec70e133b40451cbb8`, identico al blob dello snapshot `archive/recovered-2026-11-22/agenda-v2.py` nel repository Termoose.
- La provenienza del codice catturato è quindi chiusa a livello di contenuto byte-per-byte.
- `agenda.json` è presente; contiene backend adb, calendari occupati 1/37/38, calendario scrittura 1, orario 08:00–21:00, slot minimo 30 minuti, sorgente `nextcloud:data.json` e timezone Europe/Rome.
- Il confronto della configurazione con snapshot/configurazioni precedenti e la verifica funzionale restano separati.

### Pipeline Rizzo-PII

L'export contiene la famiglia sorgente completa che non era presente nelle precedenti catture parziali:
- `pii_detector.py`
- `phone_detector.py` e backup
- `pii_context_validator.py`
- `pii_pseudonymizer.py`
- `pii_gateway.py`
- `pii_router_adapter.py`
- `pii_service.py` e backup
- test dell'adapter/servizio e script di valutazione.

Questo chiude il gap di acquisizione del codice, non quello di validazione:
- checkpoint ONNX e tokenizer non sono inclusi;
- presenza e caricabilità del modello non sono dimostrate;
- dipendenze e versioni runtime non sono ancora validate;
- il parsing AST non equivale a test unitari;
- non è provata l'integrazione dell'adapter nel router;
- non è provato un egress fail-closed end-to-end;
- la chiave runtime eventualmente presente nel precedente export v2 non è contenuta nel v3. Se la chiave v2 era attiva, va ruotata: il suo valore non è riportato qui.

## TermSearch

Il workspace contiene 71 file, circa 1,058 MB. Il checkout Git è su `main`, HEAD `21d9758e253f1ff9d7c5943e1935b453e5e61cf3`, tag `v0.3.16`, upstream `origin/main`, con divergenza commit `+0 -0`.

### Modifiche locali

- 9 file tracciati modificati rispetto a HEAD, con diff complessivo di 289 inserimenti e 57 cancellazioni.
- I file riguardano frontend build, lockfile, orchestrator, provider OpenAI-compatible, route, defaults, config manager e SSRF guard/test.
- È presente un modulo non tracciato `src/ai/providers/d1-systemone.js` con relativo test.
- Sono presenti copie di backup di alcuni file sorgente e della build frontend.
- I sei file che contengono una schermata help di `less` e il file `tatus --short` sono artefatti accidentali/non sorgente. Vanno esclusi dalla review funzionale, ma non cancellati dal checkout senza autorizzazione.

### Implicazioni

- Il checkout locale non è pulito e deve essere preservato.
- Non eseguire reset, clean, checkout distruttivi o sovrascritture.
- Non copiare TermSearch nel monorepo Termoose.
- Prima di ogni patch: creare una copia di sicurezza, produrre un diff leggibile, classificare modifiche intenzionali, backup e rumore.
- Il contratto JSON proposto in precedenza non è ancora dimostrato compatibile con il parser upstream che si aspetta marker testuali `[F1]`/ `SITES_AI:`.

## Configurazione Goose e stato processi

La configurazione attiva catturata è coerente con il custom provider `kai_router` su `http://127.0.0.1:8080/v1/chat/completions`, modello `kai-router`, context_limit 16384, modalità Goose auto e context strategy summarize. La proprietà `supports_streaming` non è dichiarata; la compatibilità streaming resta da verificare con Goose 1.6.0.

Il rapporto processi mostra processi Node, llama-server e servizi runsrv, ma l'export non consente di attribuire con certezza ciascun PID a un servizio specifico. Il file listeners è vuoto e non va interpretato da solo come prova definitiva di assenza di listener.

## Esclusioni e privacy

Il v3 esclude intenzionalmente directory `run/`, modelli, dipendenze, cache, backup, log, sessioni, database e nomi di credenziali noti. Questo riduce la superficie di esposizione, ma significa che checkpoint ONNX, stato runtime completo e segreti non sono parte dell'evidenza.

Il precedente export v2 aveva incluso `run/pii_service.key` (44 byte). Non è possibile stabilire dal solo nome se fosse una chiave attiva. Se era valida, ruotarla perché l'archivio v2 è stato caricato nella conversazione. Non riportare o ricostruire il valore.

## Esito e prossimi passi

| Area | Esito export v3 | Prossimo gate |
|---|---|---|
| Integrità | Verificata per tutti i file manifestati | Conservare hash archivio e manifest |
| Router | Hash identico alla cattura 26-11 | Aggiornare audit/provenienza; hardening resta |
| Agenda | Git blob identico allo snapshot archiviato | Confrontare config e pianificare test sintetici |
| PII | Sorgenti completi acquisiti | Checkpoint, dipendenze, unit test, integrazione e fail-closed |
| TermSearch | Working tree acquisito con modifiche locali | Review non distruttiva separata |
| Goose | Provider loopback documentato | Test streaming e contratto provider |
| Runtime | Processi parzialmente fotografati | Verifica live autorizzata solo se necessaria |

**Conclusione:** l'export v3 aumenta sensibilmente la copertura delle fonti e chiude la provenienza del router e di Agenda a livello di sorgente. Non dimostra lo stato operativo corrente, non valida la pipeline PII e non rende il checkout TermSearch pronto per l'integrazione. La knowledge base rimane parziale fino alla riconciliazione del nuovo export completo delle chat e dei gate indicati.
