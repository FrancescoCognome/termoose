# Audit di copertura documentale del repository — 27 novembre 2026

## Domanda e criterio

Domanda di controllo: **«Tutta la documentazione del progetto è nel repository GitHub?»**

La risposta va distinta in due livelli:

1. **Contenuto documentale:** ogni fonte rilevante deve essere stata esaminata, ricondotta a uno o più documenti canonici e classificata; non è necessario pubblicare trascrizioni grezze, dati personali, segreti o archivi runtime.
2. **Pubblicazione effettiva:** i documenti devono essere presenti nel branch principale `main`, indicizzati nel manifest, raggiungibili dal README e validati. Una PR aperta o un branch non equivale a contenuto già integrato in `main`.

Questo audit valuta la documentazione e la sua provenienza. Non certifica la completezza del codice migrato, il runtime del telefono o lo stato live dei servizi.

## Fonti esaminate e destinazione canonica

| Fonte | Identità / copertura | Destinazione canonica nel repository | Esito |
|---|---|---|---|
| `Kai + Goose - Parte 1.md` | SHA-256 `3e70f7b3222ebfe3ebe6b222f309f409cfe1f26a6aef4b35c4751aa92f25d6b3`; cronologia dal 22 ottobre | `CHAT_CHRONOLOGY_AUDIT_2026-11-27.md`, VISION, ARCHITECTURE, MODELS, AGENDA, ROUTING, DECISIONS e documenti tematici | Sintesi cronologica e riferimenti alle righe; trascrizione grezza esclusa |
| `Kai + Goose - Parte 2.md` | SHA-256 `961a475ae7a24b9ccfea7e246d4c021f860c07c8939286f84b606aec6539e4b1`; Goose, router, Agenda e test fino al 22 novembre | Cronologia, audit router/Agenda, ricostruzione e archivio sorgenti, MODELS, EXPERIMENTS, AGENTIC_SYSTEM | Sintesi e prove principali ricondotte ai documenti canonici |
| `Memoria Claude.txt` | SHA-256 `8c8c181816b8284d587703e67cafe1c1e836cc0e61971ed798c101b4f755766d`; ultima data visibile 22 novembre | CHAT_CHRONOLOGY_AUDIT, KNOWLEDGE_BASE_AUDIT, MODELS, AGENDA, ROUTING, INFRASTRUCTURE | Informazioni trattate come memoria secondaria, non come prova primaria |
| Baseline `Kai_Termux_Documentazione_2026-11-22.zip` | SHA-256 `c97645e9b41711b863d6a43147d84d15c670f780bf318baf10a54c47f86fb84a`; 17 documenti Markdown e manifest | 16 documenti tematici confluiti nei corrispondenti `docs/*.md`; README rielaborato nel README root; manifest evoluto in `docs/manifest.json` | Tutti i 17 titoli hanno una destinazione; il README caricato separatamente è byte-identico al membro README dello ZIP (SHA-256 `7c64c99db945232b9e9fea1a12af6b4e39f4239875104be21e0c628c5b6e26bd`) |
| Export chat OpenAI Termoose | SHA-256 `f90aa3d9ea749e7a97b39749e89b085013dcd9a9a035e7e327250a22ec8a4d20`; 58 conversazioni su 59 nello ZIP | CHAT_EXPORT_AUDIT, CHAT_CHRONOLOGY_AUDIT, KNOWLEDGE_BASE_AUDIT e documenti canonici Rizzo-PII, TermSearch, RAG, modelli, LanguageTool, Liara, porte e Goose renderer | 58/59 nello ZIP; copertura testuale 59/59 grazie al recupero separato di TermSearch (7) |
| TermSearch (7), recuperata separatamente | ID `6b072373-3168-83ed-97e4-97cdac92d7c7`, testo integrale fornito il 27 novembre | `TERMSEARCH_QWEN_REASONING_2026-11-25.md`, CHAT_EXPORT_AUDIT, CHAT_CHRONOLOGY_AUDIT, MODELS e PORTS | Registrata separatamente; non altera l'hash dello ZIP originale |
| Cattura router read-only 26 novembre | `termoose-router-audit-20261126-192451.tar.gz` | ROUTER_AUDIT, ROUTER_RECONSTRUCTION, ROUTER_PATCH_HISTORY, PII_PIPELINE_AUDIT e test di baseline | Hash/provenienza e limiti documentati; archivio grezzo non pubblicato |
| Cattura launcher/config read-only 26 novembre | `termoose-launchers-audit-20261126-220758.tar.gz`; SHA-256 `aefd9957f76171b8620cdeb5e346bd0f6a2c49f830387a2042cdaeacc45f97b9` | TERMUX_BASELINE, SOURCE_INVENTORY, MODELS, GOOSE_ROUTER_INTEGRATION e ProcessSpecs | Parametri e provenienza documentati; non è prova di processi attivi |
| Export Termux lean v3 | SHA-256 `852721c9dd21064f0969c806eb449fe89ff46aeebe7031aabeee6dfc2ddf5c61`; workspace kai-ecosystem e TermSearch | TERMUX_EXPORT_V3_AUDIT, SOURCE_INVENTORY, PII_PIPELINE_AUDIT, AGENDA_REVIEW, PORTS e roadmap esecutiva | Integrità dei file manifestati verificata; archivio grezzo e runtime esclusi |
| Catture Library PII del 23 novembre | `Testo incollato.txt` (15.497 byte, 535 righe) e `Testo incollato(1).txt` (13.309 byte, 238 righe) | SOURCE_REGISTER, SOURCE_INVENTORY e PII_PIPELINE_AUDIT | Estratti e limiti descritti; sorgenti PII completi successivamente acquisiti nel v3 |
| Conversazioni e materiali tematici 20–27 novembre | 58 file export + TermSearch (7) recuperata separatamente | CHAT_EXPORT_AUDIT e documenti RAG, MODEL_CANDIDATES, TERMSEARCH_QWEN, GOOSE_MARKDOWN_RENDERER, PORTS, LIARA e LANGUAGE TOOL | Ogni filone identificato ha una destinazione documentale; proposte e decisioni restano distinte |

## Copertura della baseline documentale del 22 novembre

I 17 documenti della baseline sono tutti rappresentati nel repository:
- AGENDA, AGENTIC_SYSTEM, ARCHITECTURE, CONVERSATION_AND_COUNCIL, DECISIONS, EXPERIMENTS, INFRASTRUCTURE, KNOWLEDGE_BASE, LANGUAGE, MODELS, PROMPT_ENGINEERING, ROADMAP, ROUTING, SOURCE_REGISTER, VISION e WEB_SEARCH hanno corrispondenti documenti canonici in `docs/`.
- Il README della baseline è stato rielaborato nel README root di Termoose; la copia caricata separatamente coincide byte-per-byte con quella contenuta nello ZIP.
- Il manifest della baseline è stato sostituito dal manifest evoluto `docs/manifest.json`, che include documentazione, configurazioni, codice recuperato, codice applicativo, test e riferimenti alle fonti esterne.

## Filoni delle chat recenti

L'export audit identifica i filoni e i documenti di destinazione: Rizzo-PII, TermSearch, repository Termoose, memoria progetto, RAG, reranker, Likes Hugging Face, LanguageTool, porte, Liara Toolkit e renderer Markdown Goose. Le conversazioni recenti non sono state copiate integralmente: decisioni, test, risultati negativi, autorizzazioni e limiti sono sintetizzati nei documenti canonici e nella cronologia.

Le conversazioni esterne all'export OpenAI sono mantenute solo quando rilevanti per Termoose. La conversazione SayWhen del 19-11 è registrata nella voce #21 del SOURCE_REGISTER: descrive un parser Kotlin locale/offline che crea eventi Android da frasi, senza integrazione Tasks.org documentata e senza decisione di adozione Termoose. Non si deduce un'integrazione non documentata.

## Esclusioni intenzionali

Non vanno copiati nel repository:
- trascrizioni integrali delle chat e archivi grezzi quando contengono dati personali, dettagli privati o materiale ridondante;
- API key, credenziali, chiavi di servizio, mapping PII, database, snapshot Mindwtr, esportazioni calendario/task, log e backup;
- pesi GGUF, checkpoint ONNX, cache e dipendenze installate;
- interi repository esterni (Goose, TermSearch, Liara Toolkit e altri) quando la decisione è mantenerli separati.

L'esclusione è corretta solo se il repository conserva provenienza, hash quando disponibile, data, ambito, limiti e una sintesi sufficiente a ricostruire decisioni e stato. Il manifest distingue ora `source_references` ed `external_audit_references` dai file effettivamente versionati: questi campi registrano fonti esterne, non percorsi che il repository dichiara di contenere. Il validator controlla la forma e l'unicità di questi riferimenti e verifica anche i percorsi `test_code`.

## Lacune documentali e distinzioni

## Differenze tra main e i branch PR aperti

Snapshot di `main` verificato: commit `7c6653efcbace0499273ac1e3b25eb254572129b`. I seguenti contenuti risultano nei branch di PR, ma non sono ancora pubblicati in `main`:

| PR | Branch / dipendenza | Contenuto rilevante non ancora in main |
|---|---|---|
| #12 | `docs/languagetool-evaluation`, base `main` | `docs/LANGUAGETOOL.md` (140 righe), valutazione, requisiti e piano; aggiornamenti a README, DEPENDENCIES, manifest e registro esterni |
| #37 | `docs/roadmap-v3-reconciliation-2026-11-27`, base `main` | `docs/EXECUTION_ROADMAP_2026-11-27.md`, `docs/TERMUX_EXPORT_V3_AUDIT_2026-11-27.md` e riconciliazioni di PII, inventario fonti, roadmap e manifest |
| #38 | `docs/router-maintained-status-2026-11-27`, base `main` | Aggiornamento di `docs/ROUTER_AUDIT_2026-11-26.md` e correzione in `apps/router/sse.py` |
| #39 | `audit/full-chat-export-reconciliation-2026-11-27`, base PR #37 | Audit export chat, copertura documentale, cronologia aggiornata, Qwen reasoning, RAG, modelli Likes, renderer Goose, aggiornamenti ai registri e validator |

PR #39 è stacked sulla #37. La sua assenza di workflow run è coerente con il workflow attuale, che attiva le pull request solo quando il target è `main`; dopo il merge della #37 dovrà essere retargettata e validata. PR #12, #37 e #38 hanno workflow conclusi con successo sui rispettivi head verificati.

1. **Main non sincronizzato:** al momento della verifica, PR #12, #37, #38 e #39 sono aperte. Le nuove sintesi di PR #37/#39 e il documento LanguageTool della #12 non sono ancora pubblicati in `main`; la PR #39 è stacked sulla #37.
2. **CI PR #39 assente:** per l'head `e29264ab52ee4c1e5377566c37f4d7f1defd597f` non risulta un workflow run. PR #12, #37 e #38 hanno invece workflow di validazione conclusi con successo sui rispettivi head verificati.
3. **README sincronizzato nel branch PR #39:** baseline aggiornata al 27 novembre, audit knowledge base corrente, copertura 58/59 nello ZIP e 59/59 testuale, collegamento al manifest e all'audit di copertura.
4. **Roadmap Fase 0 riallineata nel branch PR #39:** export chat, registrazione v3 e aggiornamento dei documenti sono marcati completati; restano la CI sul branch finale; gli issue #9/#10 sono stati aggiornati il 27-11 per distinguere attività concluse e residui.
5. **Registro fonti:** la voce #10 è ora marcata esplicitamente come rinvio alla #6, non come fonte distinta; la serie TermSearch non viene conteggiata due volte.
6. **Fonti esterne e codice non migrato:** il working tree locale TermSearch resta esterno e dirty; la famiglia PII è acquisita nell'export ma non promossa in `apps/privacy/`. Questi sono gap di codice/revisione, non documenti mancanti: il loro stato e i gate sono registrati.
7. **Ridondanze dipendenze/decisioni:** nel branch PR #39 è stata rimossa la seconda voce YAML di LanguageTool, unificata la riga duplicata di rendergit, separato Tasks.org da SayWhen e chiarito che le righe D-018/D-019/D-020 sono indici sintetici delle sezioni di dettaglio. La tassonomia complessiva delle dipendenze e la sincronizzazione automatica tra YAML e Markdown restano migliorabili.\n8. **Stato runtime:** non è una lacuna documentale da colmare inventando verifiche. Le fonti distinguono correttamente audit statici, test storici, CI e runtime non verificato.

## Criteri per il «sì» definitivo

La risposta potrà essere **SÌ** solo quando:
- ogni fonte elencata nel registro ha una destinazione canonica e una classificazione di affidabilità;
- ogni filone delle chat è collegato a decisioni, prove, documenti e lacune;
- README, manifest, source register e roadmap descrivono la stessa baseline;
- i documenti delle PR pertinenti sono integrati nel branch `main`, non soltanto presenti in branch aperti;
- la CI di validazione passa sul commit finale di `main`;
- un ultimo controllo non trova link rotti, percorsi manifest mancanti, duplicazioni fuorvianti o decisioni prive di fonte;
- le esclusioni di privacy e i progetti esterni sono espliciti, senza fingere che file non committati siano presenti.

## Esito al 27 novembre 2026

**NO, non ancora.** La copertura delle fonti è ampia e la baseline storica e le 59 conversazioni testualmente disponibili sono state ricondotte a documenti canonici. Tuttavia, una parte della documentazione più recente è ancora confinata a PR aperte; la PR #39 non ha ancora una CI osservata e alcuni indici/checklist devono essere sincronizzati. Il prossimo gate è consolidare la documentazione nei branch corretti, validarla e poi integrarla in `main` con autorizzazione esplicita al merge.
