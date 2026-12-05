# Roadmap esecutiva e backlog — 27 novembre 2026

## Scopo

Questa roadmap ordina il lavoro necessario per portare Termoose da baseline documentata a sistema modulare verificabile e, solo in seguito, a deployment controllato su Termux.

È una roadmap di lavoro, non una dichiarazione di completamento. Le fasi distinguono codice nel repository, test CI, prove storiche e verifiche runtime. Nessuna attività documentale o CI autorizza modifiche al telefono.

## Principi di esecuzione

1. **Evidenza prima dell'implementazione:** ogni attività parte da una fonte, un requisito o un gap esplicito.
2. **Una fonte canonica per dominio:** evitare duplicazioni fra README, audit, inventari e configurazioni.
3. **Progetti esterni separati:** TermSearch e Goose mantengono repository e lifecycle propri; Termoose usa adapter e contratti.
4. **Fail closed per sicurezza e privacy:** un controllo indisponibile non deve degradare silenziosamente a un'azione più permissiva.
5. **No runtime changes implicite:** Termux, Goose, modelli, processi, porte e dati personali si modificano solo dopo piano, backup/rollback e autorizzazione esplicita.
6. **Ogni promozione richiede prove:** test automatici, test sintetici, verifica end-to-end e documentazione aggiornata.
7. **Tracciabilità:** decisione, fonte, implementazione, test e stato devono essere collegati.

## Quadro delle priorità

| Priorità | Workstream | Obiettivo | Stato iniziale |
|---|---|---|---|
| P0 | Knowledge base e provenienza | Riconciliare fonti, audit, cronologia e stato GitHub | Convergenza documentale completa; migrazione codice e runtime separati |
| P1 | Router: sicurezza e correttezza | Chiudere i finding critici e i gap di protocollo | Implementazione mantenuta + autenticazione Bearer e bootstrap da ambiente unite a main; migrazione runtime ancora da completare |
| P1 | PII e confine cloud | Progettare e validare il microservizio Python fail-closed | Decisione A acquisita; sorgenti ora disponibili; non integrato |
| P1 | Runtime Termux e Goose | Completare ProcessSpec, lifecycle e compatibilità provider | Agenda/Coding specificati; Chat/d1 e streaming da verificare |
| P2 | Agenda/Mindwtr | Portare lo snapshot storico a componente mantenuto verificato | Provenienza sorgente chiusa; difetti statici ancora aperti |
| P2 | TermSearch | Auditare il checkout locale e integrare via adapter | Progetto separato; modifiche locali da preservare |
| P2 | Modelli e benchmark | Inventario probatorio per file, hash, backend e test | Catalogo e audit esistenti; hash e presenza live incompleti |
| P3 | Liara e agent runtime | Validare il contratto nativo prima di un prototipo | Design e test plan; Fase 0 documentale ancora bloccante |
| P3 | Knowledge/RAG/memoria | Implementare retrieval con provenance e namespace separati | Direzione documentata, non sistema operativo |
| P4 | Council, Prompt/Language Manager, specialisti | Integrare solo dopo stabilizzazione del core | Decisioni e proposte, non baseline runtime |

## Fase 0 — Convergenza documentale e governance (P0)

### Attività

- [x] Acquisire e verificare l'export Termux lean v3 del 27-11.
- [x] Verificare hash e dimensioni di tutti i file dichiarati nel manifest v3.
- [x] Confermare che il router live catturato coincide con la sorgente già auditata.
- [x] Confermare la provenienza di `agenda.py` rispetto allo snapshot archiviato.
- [x] Recuperare nel bundle v3 la famiglia completa dei sorgenti PII.
- [x] Registrare nel repo l'export v3 come fonte esterna, con hash, ambito ed esclusioni; non committare l'archivio grezzo.
- [x] Aggiornare SOURCE_INVENTORY, PII audit, Agenda review e knowledge-base audit. Il confronto semantico di agenda.json resta un gate separato della Fase 4.
- [x] Acquisire il nuovo export integrale delle chat annunciato per il 27-11 e confrontarlo con la cronologia corrente: 58/59 nello ZIP, con TermSearch (7) recuperata separatamente; copertura testuale 59/59.
- [x] Riconciliare i filoni e le decisioni principali dell'export con DECISIONS.md, roadmap e documenti canonici; la copertura documentale è stata dichiarata completa per il corpus disponibile e revisionato.
- [x] Validare manifest, riferimenti, duplicati e stato delle fonti in CI dopo il merge delle PR #12, #37, #38 e #39; snapshot precedenti senza CI osservata sono superati.
- [x] Aggiornare issue #9 e #10 affinché descrivano attività residue, non attività già concluse (27-11).

### Gate di uscita

**Stato documentale: completato per il corpus di fonti disponibile e revisionato.** Le attività di migrazione codice, implementazione e verifica runtime restano nelle fasi tecniche e non riaprono la Fase 0 documentale.

- Tutte le fonti disponibili hanno identificativo, hash quando applicabile, data, ambito e limiti.
- La cronologia non presenta contraddizioni non segnalate.
- Ogni area ha un'etichetta: implementato, testato, riferito, proposto o da verificare.
- Il manifest non presenta percorsi locali mancanti o classificazioni ambigue.
- Il nuovo export chat è stato esaminato prima di dichiarare completa la convergenza.

## Fase 1 — Router mantenuto e policy runtime (P1)

Aggiornamento 30-11-2026: Bearer auth (PR #86) e bootstrap environment-backed (PR #87) sono uniti a `main`; la CI #638 è superata sulla head finale della PR #87 (110 test router offline e validazione repository). L’audit read-only post-riavvio del 30-11 conferma che Termux usa ancora il router storico e il provider Goose senza auth. La migrazione runtime non è stata eseguita.

### Attività

- [ ] Tradurre i finding del router storico in test di regressione per ogni percorso HTTP, inclusi SSE e streaming.
- [x] Garantire che la policy distruttiva sia applicata anche allo streaming: `process_chat_request()` invoca `guard_sse_body()` prima di rilasciare la risposta; test HTTP/SSE dedicati verificano il blocco dei tool call distruttivi.
- [ ] Legare ogni approvazione a una specifica azione, payload e finestra temporale; eliminare il consenso generico riutilizzabile.
- [x] Rendere il tool-diet fail-closed: `apply_tool_policy()` usa l'intersezione delle allowlist e imposta `tools=[]`/`tool_choice=none` quando non resta alcun tool; test dedicati coprono intersezione vuota, tool non ammessi e scelta forzata non valida.
- [ ] Applicare limiti espliciti a body, output, timeout e concorrenza per ogni provider.
- [x] Serializzare le richieste cloud concorrenti nel dispatcher, così l'esecuzione sequenziale richiesta al modello è anche imposta dal runtime (30-11; limitata alla singola istanza).
- [x] Implementare Bearer auth fail-closed sulle API mantenute (`/v1/models`, `/v1/chat/completions`), con token provider iniettato, confronto constant-time, `401` per credenziali errate, `503` se il provider non è disponibile e `/status` pubblico; PR #86 unita a `main`, CI #634 superata.
- [x] Aggiungere entrypoint environment-backed (`KAI_ROUTER_KEY`, cloud opt-in) e provider Goose di esempio; PR #87 unita a main (squash `693e0a32bef712e552663e71d6a81e3cbb993104`), CI #638 superata sulla head finale (110 test).
- [x] Verificare read-only il router storico e la configurazione Goose effettivamente caricata (30-11, audit post-riavvio). Il launcher storico abilita cloud per default e Goose usa `requires_auth=false`; processi e porte erano spenti dopo il reboot. Termux:Boot è installato; la directory contiene script legacy dichiarati dall’utente obsoleti e da non usare. L’autostart del router resta non verificato; nessuno script è stato eseguito o rinominato. Nessuna sostituzione del servizio live senza confronto funzionale, backup e approvazione runtime.
- [ ] Completare ProcessSpec/lifecycle per d1 e Chat+proxy e collegarli all’entrypoint mantenuto; le specifiche attuali coprono solo Agenda e Coding e `serve.py` non passa ProcessSpec.
- [ ] Eliminare log di testo utente, reasoning e tool payload in chiaro; introdurre redazione e retention configurabile.
- [ ] Rendere esclusività backend e lifecycle processi indipendenti dalla mera disponibilità della porta.
- [ ] Eliminare shell execution non necessaria e process killing non circoscritto; mantenere il supervisor basato su processi posseduti.
- [ ] Aggiungere test di cancellazione, retry, errori parziali, provider indisponibile e richieste concorrenti.

### Gate di uscita

- Tutti i finding High hanno test di regressione e mitigazione verificata.
- Nessun percorso, incluso SSE, aggira policy o approvazioni.
- Test CI offline verdi e test HTTP end-to-end aggiornato.
- Il contratto API e i limiti operativi sono documentati.

## Fase 2 — Privacy e Rizzo-PII pre-egress (P1, gate per il cloud)

### Attività

- [ ] Inventariare tutti i file PII catturati nell'export v3, distinguendo sorgenti, test, backup e adapter.
- [ ] Verificare presenza e hash del checkpoint ONNX e del tokenizer; controllare versioni Python/ONNX Runtime/tokenizers.
- [ ] Eseguire i test unitari su fixture sintetiche e correggere lo scoring dei casi BOUNDARY.
- [ ] Definire un contratto versionato del microservizio Python: input, entità, span, testo pseudonimizzato, mapping opaco, errori, timeout e limiti.
- [ ] Isolare mapping e valori originali per richiesta; impedire serializzazione o invio al provider.
- [ ] Applicare il gate a ogni percorso cloud, incluse richieste, tool call, argomenti, retry e streaming.
- [ ] Applicare fail-closed su timeout, errore, modello assente o output invalido.
- [ ] Definire reidratazione controllata, log minimizzati, retention e permessi locali.
- [ ] Costruire test end-to-end con provider mock che dimostrino che il payload remoto contiene soltanto placeholder.
- [ ] Integrare il servizio nel router solo dopo il superamento dei gate.

### Gate di uscita

- Copertura misurata per categoria e correttezza degli offset.
- Nessun dato originale o mapping raggiunge provider, telemetria o log.
- Ogni route remota è coperta e fail-closed.
- Test end-to-end ripetibili con dati sintetici.
- Decisione esplicita prima di riabilitare o ampliare invii cloud con dati potenzialmente personali.

## Fase 3 — Runtime Termux, Goose e lifecycle (P1)

### Attività

- [ ] Verificare la compatibilità streaming di Goose 1.6.0 con il custom provider OpenAI Chat Completions su loopback.
- [ ] Definire ProcessSpec per Chat (llama-server + proxy) e d1 classifier, modellando dipendenze e lifecycle multi-processo.
- [ ] Verificare readiness, ownership, stop, restart, timeout, processi orfani e recovery.
- [ ] Specificare configurazioni senza segreti, con controlli su host, porte, librerie e percorsi.
- [ ] Definire un piano di deployment rehearsal non distruttivo e rollback.
- [ ] Solo dopo approvazione, eseguire verifiche live puntuali su Termux.

### Gate di uscita

- ProcessSpec coprono ogni servizio che il router deve gestire.
- Test dei lifecycle su processi mock e verifiche di compatibilità documentate.
- Configurazioni attive confrontate con quelle catturate.
- Nessuna modifica runtime senza backup, comando esplicito e rollback.

## Fase 4 — Agenda e Mindwtr (P2)

### Attività

- [x] Chiudere la provenienza di `agenda.py`: il blob Git corrisponde allo snapshot archiviato.
- [ ] Confrontare `agenda.json` catturato con la configurazione documentata e registrare i valori non sensibili.
- [ ] Correggere i finding critici dell'audit statico: concorrenza, restore verificato e integrità read-after-write.
- [ ] Correggere timezone, quoting/validazione shell, upload temporanei e parsing Content Provider.
- [ ] Creare fixture Mindwtr e mock rclone; simulare concorrenza, conflitti, restore e upload falliti.
- [ ] Testare calendario con provider mock e casi timezone/all-day.
- [ ] Separare adapter Android calendar e Mindwtr; verificare adb e rish come backend distinti.
- [ ] Promuovere il codice in `apps/agenda/` soltanto dopo test e review.

### Gate di uscita

- Nessuna perdita silenziosa di aggiornamenti.
- Mutazioni e restore verificati sul contenuto effettivo.
- Test sintetici per calendario e Mindwtr verdi.
- Nessun dato personale reale incluso nelle fixture o nel repository.

## Fase 5 — TermSearch esterno e ricerca ibrida (P2)

### Attività

- [ ] Preservare integralmente il working tree locale prima di qualsiasi modifica.
- [ ] Analizzare separatamente i 9 file tracciati modificati e i 23 percorsi non tracciati dell'export v3.
- [ ] Ignorare come rumore, senza cancellarli dal checkout, i sei file duplicati della schermata help di `less` e il frammento `tatus --short`.
- [ ] Verificare il modulo d1-systemone e i relativi test, provider OpenAI-compatible, orchestrator, route, config e protezione SSRF.
- [ ] Risolvere il disallineamento fra output JSON strutturato proposto e parser upstream che si aspetta marker testuali `[F1]`/ `SITES_AI:`.
- [ ] Definire e testare il contratto tra TermSearch e Termoose tramite adapter; non importare il progetto nel monorepo.
- [ ] Trattare Brave/Tavily come provider non operativi finché configurazione e test non lo dimostrano.
- [ ] Validare Quick/Balanced/Deep e la priorità Balanced con fixture e benchmark ripetibili.

### Gate di uscita

- Il checkout esterno è preservato e il diff è comprensibile.
- Contratto JSON e parser sono coerenti e validati end-to-end.
- Nessuna chiave viene committata o scritta nei log.
- CI del progetto esterno verde; integrazione Termoose coperta da test adapter.

## Fase 6 — Inventario e validazione modelli (P2)

### Attività

- [ ] Per ogni modello registrare repository/revisione, file, quantizzazione, SHA256, dimensione e posizione.
- [ ] Distinguere presente, caricabile, avviato, testato, adottato, sperimentale e scartato.
- [ ] Registrare backend effettivo (CPU/OpenCL), parametri, contesto, KV cache, porta e consumo RAM quando misurati.
- [ ] Ripetere solo i benchmark che influenzano una decisione architetturale o una specifica di processo.
- [ ] Non dedurre disponibilità live dal catalogo o da vecchi launcher.

### Gate di uscita

- Ogni ruolo attivo ha una prova datata e una configurazione riproducibile.
- Hash e stato file verificati separatamente dallo stato del processo.
- Benchmark confrontabili e relativi limiti documentati.

## Fase 7 — Liara e agent runtime (P3)

### Prerequisito bloccante

Completare la Fase 0 dell'issue #13: recuperare revisione GGUF, template ChatML, prompt e catalogo tool effettivi del fine-tuning. Il design teorico non sostituisce questa prova.

### Attività

- [ ] Chiudere il contratto nativo e registrare hash/provenienza.
- [ ] Implementare registry compatibilità separato dal registry Termoose.
- [ ] Generare prompt, parser, validatori e test da una fonte unica.
- [ ] Implementare loop ReAct limitato, security/consent gate e semantic integrity gate.
- [ ] Eseguire test T0-T8 con tool mock e fixture sintetiche.
- [ ] Confrontare Liara standalone, Liara con estrattore e MiniCPM5 secondo soglie definite.
- [ ] Nessuna scrittura reale su Agenda/Mindwtr durante i benchmark.

## Fase 8 — Knowledge, RAG, memoria e specialisti (P3/P4)

Ordine suggerito:

1. Retrieval documentale con provenance, citazioni e aggiornamento incrementale.
2. Separazione netta tra knowledge base tecnica, RAG documentale e memoria personale.
3. Storage locale protetto e procedure di export/restore.
4. Specialist tools (traduzione, matematica, embedding) con contratti e test.
5. Prompt Manager e Language Manager misurati su benchmark.
6. Conversation Manager, fork e Council selettivo con verifiche indipendenti.

Non iniziare un sistema di memoria personale prima di aver definito retention, cancellazione, cifratura, provenance e controllo dell'utente.

## Backlog trasversale

- [ ] Branch protection e governance del repository.
- [ ] Pin delle GitHub Actions e dipendenze di validazione riproducibili.
- [ ] Validator CI per manifest, path, hash dove applicabile, duplicati e tassonomia.
- [ ] Chiarire licenza/assenza di licenza del repository privato prima di un'eventuale pubblicazione.
- [ ] Consolidare i documenti duplicati solo dopo aver stabilito la fonte canonica.
- [ ] Aggiornare gli issue quando cambiano le evidenze; evitare issue parallele che duplicano lo stesso gate.

## Regola di chiusura di ogni attività

Un'attività è chiusa soltanto quando sono presenti:
- fonte e requisito identificabili;
- modifica circoscritta e revisionabile;
- test automatici o procedura manuale ripetibile;
- output osservato e datato;
- limiti residui espliciti;
- documentazione e manifest aggiornati;
- rollback per ogni eventuale cambiamento runtime.

**Stato complessivo al 27-11-2026:** la convergenza documentale è completata per il corpus disponibile e revisionato. Il repo è una base di sviluppo significativa, non un mirror di tutti i repository esterni né una prova del runtime attivo. I gate prioritari sono hardening del router, privacy pre-egress, migrazione controllata dei sorgenti e lifecycle Termux.
