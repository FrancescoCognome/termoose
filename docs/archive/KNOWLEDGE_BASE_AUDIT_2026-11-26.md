# Audit di convergenza della knowledge base — baseline 26 novembre, aggiornamento 27 novembre 2026

> **Snapshot storico superato:** questo audit fotografa lo stato al 26 novembre e precede l'export chat del 27 novembre, il recupero separato di TermSearch (7), le PR #12/#37/#38/#39 unite e l'audit di copertura documentale finale. Le conclusioni negative qui riportate non descrivono lo stato documentale corrente. Per lo stato aggiornato consultare [KNOWLEDGE_BASE_AUDIT_2026-11-27.md](KNOWLEDGE_BASE_AUDIT_2026-11-27.md), [REPOSITORY_DOCUMENTATION_COVERAGE_AUDIT_2026-11-27.md](REPOSITORY_DOCUMENTATION_COVERAGE_AUDIT_2026-11-27.md) e [l'indice documentale](../README.md).

## Risposta sintetica

**No: la knowledge base non è ancora confluita tutta nel repository.** L'export Termux lean v3 del 27 novembre amplia la copertura e chiude alcune riconciliazioni di sorgente, ma non completa la convergenza. Il repository contiene una baseline documentale curata e una parte consistente degli audit/codice ricostruito, ma non una trasposizione completa e verificata di tutte le informazioni presenti nelle due esportazioni di chat, nella memoria Claude e negli audit Termux.

Questo è in parte intenzionale: le esportazioni integrali delle conversazioni non sono versionate nel repo per dimensione e privacy. Il manifest ne registra i nomi, ma il solo riferimento non equivale a ingestione semantica. La baseline del 22 novembre contiene 17 documenti curati; la manifestazione repo del 26 novembre ne elenca 30, oltre a inventari, audit e codice. La copertura è quindi ampia ma non completa.

**Coerenza:** la struttura e i confini architetturali del repo sono generalmente coerenti con la cronologia più recente, ma restano lacune e alcune affermazioni da riconciliare. In particolare, il confronto di `agenda.py` è ora chiuso ma `agenda.json` e i test restano da verificare; il working tree locale di TermSearch è stato acquisito ma non ancora revisionato; Rizzo-PII ha i sorgenti acquisiti ma non checkpoint/test/integrità egress verificati; Liara resta bloccata dalla ricostruzione del contratto di fine-tuning.

## Fonti esaminate in questo audit

| Fonte | Identificativo | SHA-256 | Uso |
|---|---|---|---|
| Conversazione Parte 1 | `Kai + Goose - Parte 1.md` | `3e70f7b3222ebfe3ebe6b222f309f409cfe1f26a6aef4b35c4751aa92f25d6b3` | Cronologia iniziale, modelli, architetture e decisioni poi evolute |
| Conversazione Parte 2 | `Kai + Goose - Parte 2.md` | `961a475ae7a24b9ccfea7e246d4c021f860c07c8939286f84b606aec6539e4b1` | Esperimenti Liara/Goose/router/agenda e passaggio al setup Termux |
| Memoria Claude | `Memoria Claude.txt` | `8c8c181816b8284d587703e67cafe1c1e836cc0e61971ed798c101b4f755766d` | Sintesi dello stato al 22 novembre; non sostituisce le prove primarie |
| Baseline documentale | `Kai_Termux_Documentazione_2026-11-22.zip` | `c97645e9b41711b863d6a43147d84d15c670f780bf318baf10a54c47f86fb84a` | 17 documenti Markdown e manifest |
| Cattura launcher/config | `termoose-launchers-audit-20261126-220758.tar.gz` | `aefd9957f76171b8620cdeb5e346bd0f6a2c49f830387a2042cdaeacc45f97b9` | Launcher, router, agenda.py e configurazione Goose attiva; acquisizione read-only |
| Cattura router | `termoose-router-audit-20261126-192451.tar.gz` | Registrato nel precedente audit router | Confronto sorgente router e configurazione storica; acquisizione read-only |
| Export Termux lean v3 | `termoose-lean-export-v3-20261127-105451.tar.gz` | `852721c9dd21064f0969c806eb449fe89ff46aeebe7031aabeee6dfc2ddf5c61` | Workspace kai-ecosystem e TermSearch; manifest verificato; dettagli in TERMUX_EXPORT_V3_AUDIT_2026-11-27.md |

Le esportazioni chat e gli archivi grezzi restano fuori dal repository. Gli hash sopra consentono di riconoscere esattamente le copie analizzate senza pubblicarne il contenuto integrale.

## Matrice di copertura

| Area | Copertura nel repo | Valutazione |
|---|---|---|
| Visione, principi e architettura | `VISION.md`, `ARCHITECTURE.md`, `DECISIONS.md` | Buona; distingue architettura target da implementazione |
| Goose/router | Patch history, ricostruzione, audit 26-11, `apps/router/`, test | Buona per la storia del router; non è deployment né test runtime attuale |
| Baseline Termux e configurazione Goose | `TERMUX_BASELINE.md`, `GOOSE_ROUTER_INTEGRATION.md`, export v3 | Parziale: configurazione Goose attiva acquisita; streaming e stato runtime non verificati |
| Agenda/Mindwtr/calendario | `AGENDA.md`, `AGENDA_REVIEW.md`, snapshot agenda v2, export v3 | Provenienza del codice chiusa: Git blob SHA-1 di `scripts/agenda.py` v3 identico allo snapshot archiviato; resta il confronto semantico di `agenda.json` e la validazione funzionale |
| Catalogo modelli e benchmark | `MODELS.md`, `MODEL_SOURCES.md`, `config/models.yaml` | Parziale: cronologia ricca, ma serve audit puntuale dei modelli scartati, installati, testati e solo pianificati |
| TermSearch | `WEB_SEARCH.md`, `MODELS.md`, `deps/external-projects.yaml`, schema JSON, export v3 | Buona copertura delle decisioni; working tree locale acquisito ma non riconciliato semanticamente: 9 file tracciati modificati e 23 percorsi non tracciati da preservare |
| Rizzo-PII/privacy | Decisione opzione A; catture Library 23-11; export v3 con sorgenti completi; PII_PIPELINE_AUDIT | Acquisizione codice sostanzialmente completa; checkpoint/tokenizer, dipendenze, test funzionali e integrazione egress ancora non verificati |
| Liara-EuroLLM | Documenti teorici, proposta e test plan Liara | Parziale: il repo conserva il disegno, ma la cronologia di caricabilità, tool-call e limiti osservati va collegata alle prove |
| Prompt, lingua e Council/fork | Documenti tematici | Buona come decisioni/target; non implementata nella baseline runtime |
| Knowledge/RAG/memoria personale | `KNOWLEDGE_BASE.md`, roadmap e proposte | Buona come direzione, non come sistema operativo installato |
| Dipendenze esterne e provenienza | `DEPENDENCIES.md`, registri YAML, source inventory | Buona; mantenere i repository esterni separati |

## Riconciliazioni necessarie

1. **TermSearch:** `WEB_SEARCH.md` e `MODELS.md` già contengono una ricostruzione sostanziale delle decisioni del 20–25 novembre: hybrid/Balanced, Qwen3.5-0.8B su 8093, reasoning, output F1–F8 + `SITES_AI:`, schema JSON non validato end-to-end, ruoli d1/AILO/Obsessive, escalation Quick/Balanced/Deep e provider Brave/Tavily non integrati. Questa copertura va mantenuta. Il gap non è principalmente documentale: il checkout locale TermSearch resta esterno, con modifiche non pubblicate da preservare, e non è stato riacquisito in questa sessione. I dati restano datati al 25 novembre, non sono una verifica live del 26 novembre.
2. **Launcher:** la cattura read-only del 26 novembre documenta launcher e parametri reali per Gemma-Cal, MiniCPM5, LFM2.5 e LLaMAntino, oltre al router e alla configurazione Goose attiva. Non prova che i modelli siano attualmente in esecuzione. Agenda/Coding sono processi singoli; Chat è una coppia upstream+proxy; d1 è avviato direttamente dal router storico.
3. **Agenda:** la cattura include `scripts/agenda.py` e `agenda.json`, ma il repo conserva uno snapshot 22-11. Prima di dichiarare equivalenza serve confronto hash/diff e revisione delle differenze.
4. **Rizzo-PII:** non confondere la presenza dell'adattatore nel bundle con una pipeline completa. La cattura non include tutte le dipendenze importate dall'adattatore; la suite PII non è stata eseguita nell'audit del router. La ZDR riferita per Groq non dimostra copertura di altri provider né sostituisce la valutazione dei flussi.
5. **Decisioni vs esperimenti:** le conversazioni contengono molte proposte iniziali poi superate (Alpine/Kai 9000/freebuff, allocazioni e porte provvisorie, modelli candidati). Vanno conservate nella cronologia, ma non elevate a decisioni correnti. La fonte più recente e una prova ripetibile prevalgono per lo stato operativo; i conflitti non vanno cancellati.
6. **Goose:** la configurazione attiva catturata il 26-11 usa provider `kai_router`, modello `kai-router`, endpoint loopback 8080 e `GOOSE_ENABLE_ROUTER=false`. Questo disabilita il router interno Goose, non il custom provider Kai. Il provider JSON non dichiara `supports_streaming`: la compatibilità streaming resta da provare con Goose 1.6.0.

## Cosa significa “confluita”

Il repository deve contenere **la conoscenza operativa curata**, non necessariamente le esportazioni integrali o i dati personali. Per considerare completata la convergenza, ogni informazione rilevante deve avere:
- una fonte identificabile (file, data, hash o riferimento);
- una classificazione: test, stato riferito, decisione, proposta, esperimento, superato o da verificare;
- un documento canonico o un artefatto di codice/test nel repo;
- un collegamento fra la cronologia e lo stato corrente;
- conflitti e lacune esplicitati, senza deduzioni silenziose.

## Piano di chiusura

1. Completare l'inventario delle conversazioni con mappa tema → documento canonico → fonte/data → stato.
2. **Agenda:** la copia archiviata 22-11 è stata confrontata esatta del contenuto dopo normalizzazione dei newline e rimozione della sola newline finale con il codice v2 nella Parte 2 (match esatto dopo normalizzazione dei newline e rimozione della sola newline finale). Resta da confrontare la cattura launcher del 26-11 e il suo agenda.json con lo snapshot archiviato.
3. Verificare che TermSearch e il registro modelli restino sincronizzati con l'ultimo round disponibile; preservare e non sovrascrivere il working tree esterno.
4. Completare il registro Rizzo-PII con componenti presenti/mancanti, dipendenze, flussi dati e limiti delle prove.
5. Aggiungere controlli CI che validino i riferimenti del manifest e segnalino documenti mancanti o stati contraddittori.
6. Solo dopo dichiarare la knowledge base convergente; ogni nuova chat/audit deve alimentare il registro con delta datati.

**Esito dell'audit:** convergenza parziale; nessuna dichiarazione di completezza. Il repository è una baseline di lavoro coerente in larga parte, ma non è ancora una rappresentazione completa e riconciliata di tutte le fonti caricate.


## Addendum — 27 novembre 2026

La ricostruzione cronologica delle due esportazioni è stata aggiunta in [CHAT_CHRONOLOGY_AUDIT_2026-11-27.md](CHAT_CHRONOLOGY_AUDIT_2026-11-27.md). Il documento collega tappe e decisioni alle righe delle fonti, distingue decisioni dell'utente da proposte dell'assistente e annota i test con il loro perimetro.

L'attività 1 del piano (“Completare l'inventario delle conversazioni”) è quindi **parzialmente completata** per la traiettoria Kai/Goose: sono state ricostruite le tappe principali dal 22 ottobre al 27 novembre. Non è un inventario esaustivo di ogni singolo turno e non copre la cronologia TermSearch oltre quanto già riportato in WEB_SEARCH.md e MODELS.md.

Le altre lacune rimangono aperte: confronto dell'agenda catturata il 26-11 con lo snapshot 22-11; audit end-to-end Rizzo-PII; ledger probatorio modello-per-modello; nuova acquisizione read-only del working tree locale TermSearch. **La convergenza resta partial.**


## Addendum — Rizzo-PII, 27 novembre 2026

La cronologia ha chiarito che l'utente aveva approvato esplicitamente l'opzione A per Rizzo-PII: microservizio Python separato, da implementare in seguito (Parte 1, righe 17665–17667 e 17759–17761). L'opzione B non è la direzione approvata.

Il nuovo [PII_PIPELINE_AUDIT_2026-11-27.md](PII_PIPELINE_AUDIT_2026-11-27.md) collega questa decisione alle evidenze del router audit del 26-11: adapter presente nella cattura ma non importato dal router; dipendenza pseudonymizer assente dal bundle; suite PII non eseguita; log router con estratti di testo, risposte, reasoning e tool call. La ricerca nel tree del repository mantenuto non ha trovato un'applicazione PII integrata.

La ZDR di Groq spiega il rinvio temporaneo riportato il 20-11, ma non copre provider diversi né la persistenza locale nei log. La copertura PII resta incompleta e non deve essere dichiarata operativa.


## Addendum — inventario modelli, 27 novembre 2026

Il documento [MODEL_INVENTORY_AUDIT_2026-11-27.md](MODEL_INVENTORY_AUDIT_2026-11-27.md) ricostruisce prove e configurazioni modello-per-modello. Sono state corrette alcune descrizioni: AILO ha un test JSON riuscito (ma restituisce una data relativa); MiniCPM usa 8192 token nel launcher catturato il 26-11, mentre 4096 e 16384 restano valori storici; d1-3B Q8 è stato testato su CPU e GPU/OpenCL, mentre Q4_K_M su GPU è fallito; il launcher Gemma-Cal richiede 99 layer ma usa LD_LIBRARY_PATH vuoto, quindi non prova l'offload GPU.

Le modifiche aggiornano MODELS.md e config/models.yaml senza dichiarare processi attivi. Hash dei pesi, stato live e alcuni path restano da verificare. La convergenza rimane partial.


## Addendum — inventario sorgenti Library, 27 novembre 2026

Il manifest e SOURCE_INVENTORY registrano anche due file della Library caricati il 23-11: Testo incollato.txt (benchmark e codice detector parziale) e Testo incollato(1).txt (router storico). I file non sono copiati nel repo: restano sorgenti esterne con riferimenti nel registro.

## Addendum — evidenze PII Library del 23 novembre 2026

Le catture Library Testo incollato.txt e Testo incollato(1).txt sono state aggiunte al registro fonti. La prima contiene uno script di benchmark sintetico (24 casi TARGA/DOCID/ID_DOC), il sorgente di un phone detector contestuale e un estratto incompleto del detector ONNX; non contiene output del benchmark né pseudonimizzatore. La seconda contiene un router che inoltra direttamente il body a Groq e registra testo utente (primi 300 caratteri) nei log shadow.

Queste fonti rafforzano la conclusione di non-integrazione, ma non dimostrano l'esistenza del checkpoint ONNX né l'accuratezza del detector. È stato inoltre rilevato che lo scoring BOUNDARY esclude tali casi dalla precision, rendendola ottimistica rispetto all'esattezza degli span. Il documento PII_PIPELINE_AUDIT_2026-11-27.md è stato aggiornato con questi limiti e riferimenti.


## Addendum — provenienza sorgente Agenda, 27 novembre 2026

Il file archive/recovered-2026-11-22/agenda-v2.py è stato confrontato direttamente con il blocco di codice v2 della conversazione Parte 2 (a partire dalla riga 5824). Il confronto normalizzato per newline e newline finale ha restituito una corrispondenza esatta del contenuto dopo normalizzazione dei newline e rimozione della sola newline finale del contenuto (17.810 caratteri). Questo dimostra che lo snapshot archiviato riproduce esattamente il codice condiviso nella chat.

Non chiude il confronto con scripts/agenda.py e agenda.json della cattura launcher del 26-11: quei file non sono stati acquisiti nuovamente in questa sessione e l'equivalenza resta da verificare.

## Aggiornamento delle evidenze — export v3 del 27 novembre

L'export lean v3 è identificato da SHA-256 `852721c9dd21064f0969c806eb449fe89ff46aeebe7031aabeee6dfc2ddf5c61`; tutti i file del manifest sono stati verificati per hash e dimensione. L'archivio è read-only e non prova lo stato runtime. I dettagli sono in [TERMUX_EXPORT_V3_AUDIT_2026-11-27.md](TERMUX_EXPORT_V3_AUDIT_2026-11-27.md).

Riconciliazioni chiuse o avanzate:
1. **Router:** `scripts/router.py` ha lo stesso SHA-256 della cattura 26-11; nessuna divergenza sorgente rilevata. I finding di sicurezza restano aperti.
2. **Agenda:** il Git blob di `scripts/agenda.py` coincide esattamente con lo snapshot `agenda-v2.py` archiviato; il confronto della configurazione `agenda.json` e i test restano aperti.
3. **PII:** ora sono acquisiti detector, phone detector, validator, pseudonymizer, gateway, adapter, service e test. Non sono inclusi checkpoint ONNX e tokenizer; sintassi Python verificata, ma non test funzionali. Nessun gate egress risulta integrato.
4. **TermSearch:** il checkout locale è acquisito con modifiche non committate. Va preservato e revisionato in modo separato; nessuna promozione nel monorepo.

La knowledge base resta **parziale**: il nuovo export integrale delle chat annunciato dall'utente deve ancora essere confrontato con la cronologia curata, e i gate runtime/PII/TermSearch restano aperti.
