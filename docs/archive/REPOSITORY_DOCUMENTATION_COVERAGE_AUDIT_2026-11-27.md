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

## Esito finale dopo la riconciliazione — 27 novembre 2026

**SÌ — documentazione consolidata in main.**

La verifica che in precedenza dava esito negativo è stata ripetuta dopo l'integrazione delle quattro pull request. Quello snapshot negativo è superato: i documenti mancanti nei branch PR sono ora presenti nel branch `main`.

### Integrazione GitHub verificata

| PR | Contenuto | Merge commit |
|---|---|---|
| #12 | Valutazione LanguageTool e relativi registri | `28ea63ae7ed988f185574a9442ed99be74e33f4d` |
| #37 | Export Termux v3, roadmap e riconciliazioni | `bbc3e3b5c44ebcb4c58c879aaf5d80605e3a52e7` |
| #38 | Stato controlli router e integrazione SSE | `dd853b14e2a6ce239cc838670d0a77161f6bc3a0` |
| #39 | Export chat OpenAI, audit di copertura, cronologia e sintesi dei filoni | `fcc6129b410a9a4d9dfc7af79359183852c769db` |

Tutte e quattro le PR risultano chiuse e unite. La #39 era stacked sulla #37: dopo il retarget su `main`, GitHub ha segnalato conflitti. Il branch è stato ricostruito a partire dal tree aggiornato di `main`, sovrapponendo i 22 file modificati dalla riconciliazione, senza alterare i contenuti della #38. La PR è stata quindi validata e unita.

### Validazione sul tree finale

- Commit di merge della PR #39: `fcc6129b410a9a4d9dfc7af79359183852c769db`. La baseline `main` è stata successivamente aggiornata al commit `64157aecbf16df4175eea53c1160fd9409f976ee` (27-11-2026).
- CI della PR #39: run [46037331347](https://github.com/FrancescoCognome/termoose/actions/runs/46037331347), conclusa con successo.
- CI sul commit di merge della PR #39: run [46037384665](https://github.com/FrancescoCognome/termoose/actions/runs/46037384665), conclusa con successo. La successiva baseline `main` (`64157aecbf16df4175eea53c1160fd9409f976ee`) è stata verificata dalla run [46037523271](https://github.com/FrancescoCognome/termoose/actions/runs/46037523271), conclusa con successo.
- Manifest JSON valido; 48 documenti registrati.
- 79 percorsi locali elencati nelle sezioni documentazione, configurazione, codice recuperato, codice applicativo e test: **0 mancanti**.
- Riferimenti a fonti esterne: 9; riferimenti ad audit esterni: 3. Sono riferimenti di provenienza, non file che il manifest dichiara presenti nel repository.
- Tutte le PR pertinenti (#12, #37, #38, #39) risultano `merged=true`.

### Copertura delle conversazioni e delle fonti

L'export OpenAI originale contiene 58 conversazioni su 59. La conversazione TermSearch (7), fallita nell'export, è stata recuperata separatamente e ricondotta al documento `TERMSEARCH_QWEN_REASONING_2026-11-25.md`. La copertura testuale effettiva è quindi **59/59**.

Le conversazioni non sono state copiate integralmente nel repository: decisioni, alternative, autorizzazioni, test, risultati negativi, limiti e stato sono stati sintetizzati nei documenti canonici, nella cronologia e nel registro delle fonti. Le fonti esterne e gli allegati privati sono registrati con la provenienza disponibile, senza fingere che siano file versionati.

Sono esclusi intenzionalmente dal repository:
- trascrizioni grezze e archivi contenenti dati personali o ridondanti;
- credenziali, chiavi, mapping PII, database, log, backup e dati personali;
- pesi dei modelli, cache e dipendenze installate;
- copie integrali dei progetti esterni mantenuti separati.

Queste esclusioni non costituiscono documentazione di progetto mancante: i contenuti rilevanti per decisioni e stato sono rappresentati nelle sintesi versionate, mentre gli originali restano fonti esterne/private.

### Distinzione tra completezza documentale e lavoro tecnico residuo

La documentazione è consolidata; ciò **non** significa che ogni componente sia implementato, migrato o verificato sul dispositivo. Restano attività tecniche e di governance già registrate, tra cui:
- riconciliazione e migrazione controllata di codice esterno o locale (TermSearch e famiglia Rizzo-PII);
- gate PII pre-egress del router, autenticazione locale e altri controlli residui;
- verifica dei runtime Termux, Goose, modelli e servizi, che non si deduce da audit statici o test storici;
- miglioramento della tassonomia delle dipendenze e della sincronizzazione automatica tra inventari YAML e documenti Markdown.

Questi elementi sono lavoro residuo esplicitamente documentato, non lacune nella migrazione della conoscenza documentale.

## Conclusione

**SÌ. Tutta la documentazione di progetto disponibile e pertinente è ora consolidata e versionata nel repository GitHub, branch `main`, con copertura testuale delle 59 conversazioni, fonti e allegati registrati, manifest senza percorsi mancanti e CI superata sul commit finale.**

La risposta non implica che i transcript grezzi, i segreti, i dati personali, i modelli o i repository esterni siano stati copiati nel progetto: sono esclusi intenzionalmente e la loro provenienza è documentata. Non restano PR documentali pertinenti aperte tra quelle esaminate in questo audit.


## Nota di stato e gerarchia

Questo audit fotografa la copertura documentale, non la migrazione del codice né il runtime. Il suo esito **SÌ** resta valido per il corpus di fonti disponibile e revisionato. I precedenti snapshot che riportavano PR aperte o CI non osservata sono storici e superati dalla tabella di merge e dalle verifiche successive sopra riportate. Per la navigazione corrente usare [l'indice documentale](../README.md); per gli stati indipendenti usare `docs/manifest.json` e la roadmap esecutiva.
