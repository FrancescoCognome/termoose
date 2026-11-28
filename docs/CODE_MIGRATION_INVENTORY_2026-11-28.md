# Inventario di migrazione del codice e readiness d'integrazione

**Baseline:** 28 novembre 2026  
**Repository:** `FrancescoCognome/termoose`, branch di lavoro `docs/code-migration-inventory`  
**Metodo:** lettura dei file e dei registri già versionati; nessuna operazione su Termux, nessuna esecuzione di servizi e nessuna modifica a repository esterni.  
**Scopo:** separare il trasferimento di sorgenti esistenti dalla loro integrazione, dalla nuova implementazione, dall'adozione di dipendenze e dalla verifica runtime.

Questo documento integra `SOURCE_INVENTORY.md`: non lo sostituisce e non trasforma gli snapshot storici in codice approvato per il deployment.

## 1. Tassonomia degli stati

Gli stati sono indipendenti: uno stesso componente può avere sorgente acquisita ma non revisionata, oppure codice mantenuto ma non verificato sul dispositivo.

| Dimensione | Stati utilizzati | Significato |
|---|---|---|
| Migrazione sorgente | `not_applicable`, `candidate`, `captured`, `reviewed`, `migrated` | Trasferimento di codice preesistente nel monorepo. `migrated` significa che il sorgente è versionato nella destinazione mantenuta; non implica integrazione o deploy. |
| Integrazione | `not_started`, `partial`, `integrated`, `blocked` | Collegamento del componente a router, contratti o altri servizi Termoose. |
| Implementazione | `not_started`, `partial`, `implemented` | Realizzazione di funzionalità nuove, non recupero di sorgenti preesistenti. |
| Dipendenza esterna | `candidate`, `adopted`, `deferred`, `not_applicable` | Adozione e fissaggio di una dipendenza che mantiene il proprio repository/lifecycle. |
| Verifica runtime | `not_verified`, `historical_test`, `verified` | Evidenza operativa. `historical_test` non certifica lo stato attuale del dispositivo. |

Non usare `migrated` come sinonimo di `integrated`, né `implemented` come sinonimo di `runtime verified`.

## 2. Inventario per componente

| Componente | Tipo di lavoro | Sorgente / provenienza | Destinazione Termoose | Migrazione sorgente | Integrazione | Implementazione | Dipendenza esterna | Runtime | Gate successivo |
|---|---|---|---|---|---|---|---|---|---|
| Goose router | Codice proprietario mantenuto | Ricostruzione e catture read-only; snapshot storico in `archive/recovered-2026-11-22/` | `apps/router/` | `migrated` | `partial` | `partial` | `not_applicable` | `historical_test` | Chiudere hardening residuo, testare contratti e percorsi HTTP/SSE; nessuna promozione runtime senza gate e autorizzazione |
| Agenda | Recupero e promozione di codice esistente | `agenda-v2.py` archiviato; export v3 contiene `scripts/agenda.py` e `agenda.json`; blob SHA-1 registrato: `36676b33e89f45ff38fd6bec70e133b40451cbb8` | Snapshot in `archive/recovered-2026-11-22/agenda-v2.py`; futura app `apps/agenda/` non ancora popolata | `captured` | `not_started` | `partial` | `not_applicable` | `historical_test` | Confrontare semanticamente `agenda.json`; correggere i finding critici 1–9 di `AGENDA_REVIEW.md`; fixture e test mock prima della promozione |
| Rizzo-PII | Migrazione di sorgenti esistenti + nuova integrazione privacy | Famiglia sorgente presente nell'export Termux v3; bundle esterno registrato negli audit; checkpoint ONNX escluso/non verificato | Futura `apps/privacy/` e adapter/router pre-egress; oggi non esiste applicazione PII mantenuta | `captured` | `not_started` | `not_started` | `not_applicable` | `historical_test` | Inventariare file e hash dal bundle, verificare tokenizer/checkpoint e dipendenze, ricostruire contratto, test sintetici, gate fail-closed su ogni route cloud |
| Launcher e ProcessSpec Termux | Recupero selettivo e modellazione lifecycle | Launcher storici archiviati; cattura read-only launcher/config del 26-11 | `apps/router/termux_specs.py` e `archive/recovered-2026-11-22/` | `partial` | `partial` | `partial` | `not_applicable` | `not_verified` | Completare lifecycle Chat e d1; verificare readiness/ownership/stop/restart con processi mock |
| TermSearch | Integrazione di progetto esterno | Repository separato `DioNanos/termsearch`; checkout locale con modifiche non pubblicate da preservare | Adapter e contratto nel monorepo; nessuna copia del progetto | `not_applicable` | `not_started` | `not_started` | `adopted` | `historical_test` | Prima di qualsiasi patch: backup e confronto del checkout dirty; definire adapter, schema e test. Nessun reset, clean o copia automatica |
| Goose (agent CLI) | Integrazione di progetto esterno | Progetto e binario esterni | Confine Goose/router e configurazione Termoose | `not_applicable` | `partial` | `partial` | `adopted` | `historical_test` | Fissare versione/interfaccia e verificare streaming/provider; mantenere repository e lifecycle esterni |
| Kai | Applicazione Android esterna | Repository/app esterna | Eventuale adapter futuro, non parte del runtime mantenuto attuale | `not_applicable` | `not_started` | `not_started` | `deferred` | `not_verified` | Definire un caso d'uso e un contratto prima di pianificare integrazioni |
| Liara Toolkit / Liara-EuroLLM | Analisi upstream e compatibilità tool-call | Toolkit Rust/Tauri esterno e model card; design e test plan in `docs/LIARA_*.md` | Futuro compatibility layer Node.js e tool registry Termoose | `not_applicable` | `not_started` | `not_started` | `candidate` | `historical_test` | Fase 0: ricostruire il contratto nativo esatto del modello (tool, schema, prompt, marker); non vendorizzare il toolkit |
| LanguageTool | Adozione di dipendenza | Upstream `languagetool-org/languagetool`; scheda di valutazione | Futuro servizio locale opzionale + adapter | `not_applicable` | `not_started` | `not_started` | `candidate` | `not_verified` | Selezionare release/Java compatibili, benchmark italiano e risorse; installazione solo dopo approvazione esplicita |
| RAG documentale | Nuova implementazione | Decisione architetturale e design in `RAG_ARCHITECTURE_DECISION_2026-11-26.md` | Futuri moduli retrieval/storage e API | `not_applicable` | `not_started` | `not_started` | `candidate` | `not_verified` | Definire prima un vertical slice locale, schema di provenienza, test retrieval e backend offline |
| Goose Markdown renderer | Nuova implementazione | Design approvato in `GOOSE_MARKDOWN_RENDERER_DESIGN_2026-11-25.md`; nessun renderer sorgente disponibile | Futuro renderer nativo Termux | `not_applicable` | `not_started` | `not_started` | `not_applicable` | `not_verified` | Implementare parser/render incrementale con fixture per Markdown, tabelle, code e resize terminale |
| Modelli e pesi | Acquisizione/gestione artefatti, non migrazione di codice applicativo | Model card, cataloghi e inventari; pesi e checkpoint esclusi dal repository | Configurazioni e riferimenti in `config/` e `deps/` | `not_applicable` | `partial` | `not_applicable` | `candidate` | `not_verified` | Verificare separatamente file, hash, licenza, backend e presenza runtime; non committare pesi |

### Note di interpretazione

- Per Agenda, `captured` significa che la provenienza del codice è chiusa e lo snapshot è archiviato. Non significa che la futura app `apps/agenda/` sia stata creata né che il codice sia pronto.
- Per Rizzo-PII, `captured` si riferisce alla famiglia sorgente presente nel bundle v3 esterno; non afferma che ogni file sia già stato estratto, revisionato e versionato in GitHub. I test standalone 14/14 e adapter 6/6 sono evidenze storiche, non prova d'integrazione.
- Per TermSearch, `adopted` indica la decisione di mantenere il progetto come dipendenza separata. Non autorizza a modificare il checkout dirty né a copiarne i file.
- Per Goose, lo stato storico si riferisce alla configurazione/test documentati; non certifica che il processo sia attivo ora.
- Liara, LanguageTool, RAG e renderer appartengono a categorie differenti: rispettivamente compatibilità con progetto/modello esterno, dipendenza candidata, nuova implementazione e nuova implementazione. Non sono gap di migrazione del codice preesistente.
- Le directory vuote o scaffold, da sole, non dimostrano che un componente sia stato migrato.

## 3. Regole per promuovere sorgenti nel monorepo

Una sorgente candidata può essere promossa a codice mantenuto solo quando sono registrati:

1. percorso e identificativo della fonte originale;
2. hash del file originale e hash del file importato, con algoritmo dichiarato;
3. confronto con l'ultima versione effettivamente usata e spiegazione delle divergenze;
4. licenza e attribuzione, se la sorgente non è proprietaria;
5. dipendenze, configurazione e segreti esclusi;
6. contratto input/output, errori, timeout e limiti;
7. test automatici ripetibili con dati sintetici;
8. revisione sicurezza/privacy e confini di autorizzazione;
9. piano di attivazione, compatibilità, backup e rollback;
10. documentazione aggiornata e CI verde.

Non importare archivi runtime, database personali, snapshot Mindwtr, calendari, log, API key, checkpoint o pesi di modelli. Non vendorizzare TermSearch, Goose, Kai o Liara Toolkit per comodità.

## 4. Sequenza consigliata

1. **Rizzo-PII — recupero e revisione sorgenti.** È il candidato più importante per un confine privacy, ma prima servono file esatti, hash, dipendenze e test ripetibili. Nessuna integrazione cloud prima del gate fail-closed.
2. **Agenda — promozione controllata.** La provenienza è già verificata; il lavoro residuo è confronto configurazione, correzioni e test. Evitare di confondere questa fase con la sola copia del file.
3. **Router/ProcessSpec — completamento tecnico.** Il router è già nel monorepo: si tratta di hardening e lifecycle, non di migrazione di un nuovo repository.
4. **TermSearch — adapter isolato.** Preservare il checkout separato e dirty; definire prima contratto e fixture.
5. **Liara — compatibilità contrattuale.** Ricostruire il contratto del modello prima del prototipo.
6. **LanguageTool — valutazione dipendenza.** Benchmark e costi precedono installazione e adapter.
7. **RAG e renderer — implementazioni nuove.** Pianificarle come feature distinte, con scope e criteri di accettazione propri.

L'ordine è una raccomandazione tecnica, non un'autorizzazione a modificare il dispositivo o i repository esterni.

## 5. Relazione con gli stati globali

Il valore globale `code_migration: partial` resta corretto ma poco descrittivo: indica che non tutte le sorgenti preesistenti candidate sono state migrate nel codice mantenuto. Non deve includere come “migrazione incompleta” nuove implementazioni (RAG, renderer), adozione di dipendenze (LanguageTool) o integrazione di progetti esterni mantenuti separatamente (TermSearch, Goose, Kai, Liara).

Il valore `implementation: partial` descrive invece funzionalità e integrazioni non ancora realizzate. `runtime_execution: not_verified` resta indipendente e non può essere promosso sulla base di CI o test storici.

Per lo stato aggiornato dei singoli gate consultare anche:
- [SOURCE_INVENTORY.md](SOURCE_INVENTORY.md)
- [EXECUTION_ROADMAP_2026-11-27.md](EXECUTION_ROADMAP_2026-11-27.md)
- [PII_PIPELINE_AUDIT_2026-11-27.md](PII_PIPELINE_AUDIT_2026-11-27.md)
- [AGENDA_REVIEW.md](AGENDA_REVIEW.md)
- [LIARA_INTEGRATION_PROPOSAL.md](LIARA_INTEGRATION_PROPOSAL.md)
- [LANGUAGETOOL.md](LANGUAGETOOL.md)
- [RAG_ARCHITECTURE_DECISION_2026-11-26.md](RAG_ARCHITECTURE_DECISION_2026-11-26.md)
- [GOOSE_MARKDOWN_RENDERER_DESIGN_2026-11-25.md](GOOSE_MARKDOWN_RENDERER_DESIGN_2026-11-25.md)
