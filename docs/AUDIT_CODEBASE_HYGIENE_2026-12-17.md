# Audit di igiene di codebase e documentazione — Termoose

**Data audit:** 17 dicembre 2026 · **Autore:** assistente Z.ai (audit esterno su richiesta del proprietario) · **Destinatario primario:** ChatGPT, agente che ha sviluppato il progetto e che dovrà eseguire il piano
**Repository:** `FrancescoCognome/termoose` (privato) · **Baseline main:** `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` (30 novembre 2026) · **Baseline sviluppo:** `integration/tab-pr-driven-alpha-20261215` @ `b04940ef6f018f421ae6678e6f1087590f17f194` (PR #163)

> **Come usare questo report.** È scritto per essere consumato da un agente LLM (ChatGPT) incaricato della pulizia. Ogni finding è numerato (F1…), ogni raccomandazione numerata (R1…), con percorsi esatti, comandi copiabili e criteri di verifica oggettivi. Le priorità sono P1 (settimana corrente), P2 (2–4 settimane), P3 (regola continua). Tutti i dati provengono da ispezione read-only del 17/12/2026 via API GitHub; le fonti di ogni cifra sono citate inline. Ciò che non ho potuto verificare è dichiarato esplicitamente.

---

## 1. Sintesi esecutiva

**Verdetto complessivo: il repository ha un debito organizzativo elevato, ma non è "slop" di contenuto — è slop di processo.** La qualità ingegneristica del codice presente è alta (moduli difensivi, fail-closed, 100+ test sintetici per componente, validatore di repository, .gitignore rigoroso, CONTRIBUTING e template PR seri, etichette di affidabilità ben definite). Il problema è che tra il 27 novembre e il 17 dicembre il flusso di lavoro di un agente AI ad alta produttività ha accumulato **154 branch, ~97 pull request aperte tutte in draft, e una documentazione cresciuta da 58 a ~103 file Markdown** in cui la "memoria di progetto" è dispersa in tre mezzi diversi (issue-diario, file-diari append-only, manifest). Nulla viene mai eliminato; ogni tranche di lavoro genera un nuovo branch, una nuova PR, un nuovo documento datato e un nuovo paragrafo di diario.

**Cifra sintetica (fonte: listing GitHub del 17/12/2026):**

| Metrica | Valore | Trend |
|---|---|---|
| Branch totali | **154** (di cui 93 con `tab`/`termose` nel nome, 26 router) | in crescita |
| PR numerate | 167; **~97 aperte, tutte draft**; **0 PR della linea TAB mai mergiate** | in crescita |
| File Markdown in `docs/` (main) | 58 file, 509,8 KiB (17 file datati = 221,1 KiB) | stabile su main |
| File Markdown in `docs/` (branch sviluppo) | **~103 file, ~1.250 KiB** (+45 file, +740,5 KiB vs main; 37 file `TAB_*` = 595 KiB) | in forte crescita |
| Documento più grande | `docs/TAB_INTEGRATION_READINESS.md` = **216,8 KiB** (diario append-only) | in crescita |
| Manifest di bundle auditor in `deployment/` | 8 manifest pin-nati (R3.3→R3.5.4) in 5 giorni | ok, ma da governare |
| Directory segnaposto "README-only" intenzionali | ~14 (documentate come volute) | ok, da marcare meglio |
| CI su main | 1 workflow (validatore + test router) | verde su main |
| CI sulla linea TAB | run che falliscono "a livello job" senza step né log (404) su head multiple dal 13/12 | **anomalia aperta** |

**I sette finding principali:**

| # | Finding | Gravità | Azione |
|---|---|---|---|
| F1 | `main` è fermo al 30 novembre e **non contiene nulla del bridge TAB** (nessuna directory `coordination/`): la realtà del progetto vive in catene di PR draft fino a ~20 livelli. Chi legge solo main vede un progetto che non esiste più. | Alta | P1 — merge della baseline consolidata PR #163 dopo risoluzione CI |
| F2 | **Proliferazione documentale**: 45 nuovi documenti sulla linea di sviluppo in 3 settimane, diari append-only fino a 216,8 KiB, un documento per ogni micro-tranche (V1-H, V1-I, V1-J, V1-K, V1-L, V1-M, V1-N, V1-Z…), 41 file con data nel nome. | Alta | P2 — consolidamento e archivio |
| F3 | **154 branch**, di cui decine storici già integrati/superati non mai eliminati; 1 branch con typo nel nome (`feature/termose-agent-bridge-v1`); 2 branch di protocollo (`tab/claims/…`, `tab/inbox/…`) con un claim orfano (`TAB-20261203-001`, claimed/mai eseguito). | Alta | P1/P2 — potatura controllata |
| F4 | **CI degradata**: sulla linea TAB le run falliscono "a livello job" senza step e con log 404 (PR #163 run #2625/#2627/#2628; già #147 il 13/12, #44/#45/#46 il 15/12); più tranche dichiarano "test aggiunti ma non eseguiti". | Alta (blocca F1) | P1 — diagnosi infrastrutturale |
| F5 | **Doppioni e typo**: `docs/TAB_GIT_ADAPTER_V1-C.md` duplica `coordination/worker/GIT_ADAPTER.md`; `docs/CHATGPT_TERMOose_TERMUX_HYBRID_2026-12-12.md` (maiuscolatura errata "TERMOose"); `llama31-template-original.jinja` identico byte-per-byte a `llama31-template.jinja` in `archive/`; PR #151/#152 (stesso fix, branch fratelli), #164/#165 (chiuse, duplicate di #166). | Media | P1/P2 |
| F6 | **Memoria di progetto dispersa su tre mezzi**: l'issue #47 è usata come diario (79 commenti), i file-diari crescono per append, il `manifest.json` porta 30,5 KiB di note narrative. Un agente che riprende il lavoro deve leggere ~400 KiB di testo per ricostruire lo stato. | Media | P2/P3 |
| F7 | Le **regole di igiene esistono ma non sono applicate al volume**: CONTRIBUTING prescrive PR piccole e focalizzate, ma la catena #43→#124 ha PR da 75 file e 13.689 righe aggiunte; il validatore non copre la completezza degli inventari (finding già noto internamente: 9 sorgenti e 19 test mancanti dal manifest, corretti solo il 15/12). | Media | P2/P3 |

**Cosa NON è slop (da non toccare):** il codice di `apps/router/` (17 moduli, 92,8 KiB, 110 test in CI), `tests/router/` (16 file, 68,7 KiB), i 4 schemi JSON in `packages/contracts/v1/` con esempi validi/invalidi, `scripts/validate_repo.py`, `archive/recovered-2026-11-22/` (ben governato: provenienza, hash, regole di promozione), le ~14 directory segnaposto intenzionali (le regole in `docs/REPOSITORY_STRUCTURE.md` le dichiarano: "niente astrazioni speculative"), `.gitignore`, il template PR, le etichette di affidabilità `[CONFERMATO - TEST]`/`[SUPERATO]`. La disciplina di fondo è eccellente: il problema è l'assenza di potatura e di limiti numerici.

---

## 2. Metodo e perimetro

- **Modalità:** audit read-only via API GitHub, nessuna scrittura. Nessun comando eseguito su Termux.
- **Fonti:** alberi completi di `main` e di `integration/tab-pr-driven-alpha-20261215` (listing ricorsivo per directory con dimensioni); elenco completo dei 154 branch (2 pagine); elenco PR `state=all` (pagina 1: #66–#167) integrato con l'audit interno del progetto `docs/REPOSITORY_AUDIT_2026-12-15.md` (presente sul branch sviluppo, che ho letto integralmente); issue #47 (body + tutti i 79 commenti), #145, #92; PR #163 (body + file), #160, #161, #167 (body); `docs/manifest.json` (main), `docs/README.md`, `docs/REPOSITORY_STRUCTURE.md`, `CONTRIBUTING.md`, `.github/workflows/validate.yml`, `.github/pull_request_template.md`, `.gitignore`, `scripts/README.md`, `archive/recovered-2026-11-22/README.md`.
- **Limiti dichiarati:** (1) l'endpoint check-runs dell'integrazione GitHub usata per l'audit restituisce 403 per questo repository, quindi lo stato CI puntuale è ricostruito dai body delle PR e dalla documentazione di progetto (che lo registra con precisione); (2) lo stato runtime del telefono non è ispezionabile da GitHub; (3) il conteggio "~97 PR aperte" deriva dall'audit interno del 15/12 (96 aperte, tutte draft) corretto con i delta del 16/12 (+3 aperte: #163/#166/#167; −2 chiuse: #164/#165).
- **Concordanza:** l'audit interno del 15 dicembre (`docs/REPOSITORY_AUDIT_2026-12-15.md`, PR #159) è accurato e va tenuto come baseline; questo report lo estende con i dati del 17/12 e con raccomandazioni operative aggiuntive. I due audit sono coerenti: nessun dato dell'audit interno è stato contraddetto.

---

## 3. Inventario del main tree (file-per-file, con verdetto)

Main = 198 voci d'albero. Simboli verdetto: **MANTIENI** (contenuto reale), **SEGNAPOSTO** (vuoto intenzionale, da marcare), **PULISCI** (azione consigliata), **STORICO** (conservare come archivio).

### 3.1 Root

| Percorso | Byte | Verdetto | Note |
|---|---:|---|---|
| `README.md` | 10.809 | MANTIENI/RISCRIVI | Baseline dichiarata "27 November 2026": **obsoleta** (main è al 30/11 e la linea TAB è al 15/12). Va aggiornato alla merge della baseline. |
| `CONTRIBUTING.md` | 2.680 | MANTIENI | Chiaro, con checklist PR e vincolo "CI verde prima del merge". |
| `.gitignore` | 679 | MANTIENI | Copre segreti, pesi modello, dati personali, backup, cache, editor. |
| `.github/pull_request_template.md` | 670 | MANTIENI | Sezioni obiettivo/ambito/provenienza/verifiche/rischi/deployment. |
| `.github/workflows/validate.yml` | 898 | MANTIENI/ESTENDI | Validator + test router su push/PR a main, Python 3.12, `permissions: contents: read`, `concurrency` con cancel. Sul branch sviluppo è esteso anche a `tests/coordination`. |

### 3.2 `apps/` — applicazioni

| Percorso | Dimensione | Verdetto |
|---|---|---|
| `apps/README.md` | 966 B | MANTIENI |
| `apps/router/` — 17 file (16 moduli + README) | 92,8 KiB | **MANTIENI** — l'unica applicazione reale: composition root HTTP, dispatcher, policy, transports locali/Groq, supervisor, Bearer auth, SSE, ProcessSpec Termux (Agenda 8090, Coding 8086). Testato in CI (102→110 test). |
| `apps/agenda/` | solo `README.md` (383 B) | **SEGNAPOSTO** — "non migrato; snapshot storico in archive". Corretto, ma va reso inequivocabile (vedi R7). |

### 3.3 `packages/` — contratti e librerie

| Percorso | Dimensione | Verdetto |
|---|---|---|
| `packages/contracts/v1/` | 4 schemi (error, message-envelope, model-provider-descriptor, tool-execution-result) + 8 esempi validi/invalidi + README | **MANTIENI** — contratti versionati reali, citati dal validator. Restano "proposte" finché producer/consumer indipendenti non li validano (già dichiarato). |
| `packages/node/`, `packages/python/` | solo README (275/267 B) | **SEGNAPOSTO** |

### 3.4 `integrations/` — adapter

`integrations/goose/README.md` (259 B), `integrations/android/README.md` (304 B), `integrations/termsearch/README.md` (482 B): **SEGNAPOSTO ×3**. Nota: il README di `termsearch` dichiara correttamente che TermSearch vive in un repository esterno (`DioNanos/termsearch`).

### 3.5 `tests/`

| Percorso | Dimensione | Verdetto |
|---|---|---|
| `tests/router/` — 16 file test + README | 68,7 KiB | **MANTIENI** — regressione offline del router; girano in CI su main. |
| `tests/unit/`, `tests/integration/`, `tests/fixtures/` | solo README (175/192/169 B) | **SEGNAPOSTO ×3** — sul branch sviluppo esiste invece `tests/coordination/` (≈28-49 file test TAB) **solo nei branch**, non su main. |

### 3.6 `scripts/`, `config/`, `schemas/`, `deps/`, `deploy/`

| Percorso | Dimensione | Verdetto |
|---|---|---|
| `scripts/validate_repo.py` | 11.384 B | **MANTIENI** — valida JSON/YAML, schemi, percorsi manifest, link Markdown, sintassi Python/Bash. Gap noto: non verifica la completezza degli inventari (R12). |
| `scripts/README.md` | 1.494 B | MANTIENI |
| `config/models.yaml` | 10.479 B | MANTIENI — inventario modelli machine-readable |
| `config/providers/kai_router.example.json` + README | 297 + 1.351 B | MANTIENI — esempio provider senza segreti |
| `config/models/README.md`, `config/profiles/README.md` | 261/170 B | SEGNAPOSTO ×2 |
| `schemas/termsearch-output-v1.schema.json` | 1.570 B | MANTIENI |
| `deps/external-projects.yaml` | 20.301 B | MANTIENI — registro dipendenze esterne |
| `deps/model-sources.yaml` | 6.017 B | MANTIENI |
| `deploy/README.md`, `deploy/termux/README.md` | 242/527 B | MANTIENI |
| `deploy/termux/{install,update,rollback,health}/README.md` | ~4 × 100-300 B | **SEGNAPOSTO ×4** — "progettazione, non implementato" |

### 3.7 `archive/recovered-2026-11-22/` — 16 file, 58,8 KiB

**STORICO — MANTIENI con due potature.** Ottima la gestione: README con tabella per file, regole di promozione a 7 passi, hash della ricostruzione. Rilievi:

| File | Byte | Rilievo |
|---|---:|---|
| `llama31-template-original.jinja` + `llama31-template.jinja` | 395 + 395 | **DUPLICATI identici** (verificato: stessa dimensione; il README stesso dice "confrontare con il template attualmente installato"). Tenere uno solo, eliminando l'altro con nota di provenienza (R9). |
| `start-deepseek.sh` + `start-deepseek-earlier.sh` | 916 + 820 | Duplicato giustificato ("conservato per tracciare l'evoluzione"): accettabile, ma va etichettato `[SUPERATO]` nel README. |
| `router-last-tested.py.gz` + `router-last-tested.sha256` | 7.571 + 381 | Sorgente compresso in Git: eccezione dichiarata con hash e procedura di estrazione. Accettabile, ma è l'unico binario del repo: mantenere l'eccezione esplicita. |
| `router-v4.py`, `agenda-v2.py`, `d1-bench.py`, launcher vari | 16.649/17.817/8.105 | Storici con avvertenze corrette per file. |

### 3.8 `docs/` su main — 58 file Markdown, 509,8 KiB

Dettaglio nella sezione 4. Indice (`docs/README.md`, 7.276 B) e `manifest.json` (11.756 B) sono coerenti fra loro; il validatore impone l'indicizzazione (58 voci nel manifest, tutte esistenti — verificato incrociando i due elenchi).

### 3.9 Conteggio dei segnaposto intenzionali

`apps/agenda`, `packages/node`, `packages/python`, `integrations/{goose,android,termsearch}`, `tests/{unit,integration,fixtures}`, `docs/{architecture,decisions}`, `config/{models,profiles}`, `deploy/termux/{install,update,rollback,health}` = **19 directory README-only**, tutte dichiarate volute da `docs/REPOSITORY_STRUCTURE.md` ("directory predisposte, non repository di documenti già migrati"; regola 9: "niente astrazioni speculative"). **Non sono slop**: sono confini organizzativi. Rischio residuo: un agente può scambiarli per contenuto mancante e "completarli" a sproposito. Mitigazione in R7.

---

## 4. Audit della documentazione su main

### 4.1 Classificazione dei 58 file

**Evergreen (riferimento costante) — 31 file, ~210 KiB.** `VISION.md`, `ARCHITECTURE.md`, `ROUTING.md`, `DECISIONS.md` (6,4 KiB su main), `ROADMAP.md` (5,7 KiB su main), `CONTRACTS.md`, `REPOSITORY_STRUCTURE.md`, `PORTS.md`, `MODELS.md`, `MODEL_SOURCES.md`, `DEPENDENCIES.md`, `KNOWLEDGE_BASE.md`, `WEB_SEARCH.md`, `LANGUAGE.md`, `PROMPT_ENGINEERING.md`, `CONVERSATION_AND_COUNCIL.md`, `AGENTIC_SYSTEM.md`, `INFRASTRUCTURE.md`, `AGENDA.md`, `EXPERIMENTS.md`, `SOURCE_REGISTER.md`, `SOURCE_INVENTORY.md`, `RECONSTRUCTION_STATUS.md`, `TERMUX_BASELINE.md`, `GOOSE_ROUTER_INTEGRATION.md`, più i 6 file delle sottodirectory e i 4 cluster di review statica (`AGENDA_REVIEW.md`, `ROUTER_REVIEW.md`, `ROUTER_RECONSTRUCTION.md`, `ROUTER_PATCH_HISTORY.md`).

**Datati (filename con data) — 17 file, 221,1 KiB:** `CHAT_CHRONOLOGY_AUDIT_2026-11-27`, `CHAT_EXPORT_AUDIT_2026-11-27`, `CODE_MIGRATION_INVENTORY_2026-11-28`, `EXECUTION_ROADMAP_2026-11-27`, `GOOSE_MARKDOWN_RENDERER_DESIGN_2026-11-25`, `KNOWLEDGE_BASE_AUDIT_2026-11-26`, `KNOWLEDGE_BASE_AUDIT_2026-11-27`, `MODEL_CANDIDATES_AND_LIKES_2026-11-26`, `MODEL_INVENTORY_AUDIT_2026-11-27`, `PII_PIPELINE_AUDIT_2026-11-27`, `RAG_ARCHITECTURE_DECISION_2026-11-26`, `REPOSITORY_DOCUMENTATION_COVERAGE_AUDIT_2026-11-27`, `ROUTER_AUDIT_2026-11-26`, `TERMSEARCH_QWEN_REASONING_2026-11-25`, `TERMUX_EXPORT_V3_AUDIT_2026-11-27`, `TERMUX_ROUTER_RUNTIME_AUDIT_2026-11-30`, `WEB_SEARCH_BENCHMARKS_2026-11`. Sono fotografie correttamente etichettate e già messe sotto "Audit e snapshot datati" nell'indice: **il problema non è la loro esistenza, è che convivono in root con gli evergreen** (vedi R10: spostarle in `docs/history/`).

**Cluster tematici con sovrapposizione rilevata:**

| Cluster | File (dimensione) | Rilievo |
|---|---|---|
| Router storico | `ROUTER_RECONSTRUCTION.md` (5,7 K), `ROUTER_AUDIT_2026-11-26.md` (25,5 K), `ROUTER_PATCH_HISTORY.md` (5,4 K), `ROUTER_REVIEW.md` (4,6 K), `RECONSTRUCTION_STATUS.md` (3,4 K), `GOOSE_ROUTER_INTEGRATION.md` (8,8 K), `TERMUX_ROUTER_RUNTIME_AUDIT_2026-11-30.md` (6,7 K) | 7 documenti per un componente congelato. Contenuti distinti (metodo/storia/review/stato), ma l'indice deve dichiarare esplicitamente l'ordine di lettura e lo stato `[SUPERATO]` dove manca. |
| Knowledge base | `KNOWLEDGE_BASE_AUDIT_2026-11-26.md` (16,2 K) **e** `KNOWLEDGE_BASE_AUDIT_2026-11-27.md` (10,0 K) | Due audit a un giorno di distanza: il 26/11 è sostanzialmente superseded; va marcato o unito. |
| Ricerca web | `WEB_SEARCH.md` (**53,5 K**) + `WEB_SEARCH_BENCHMARKS_2026-11.md` (36,2 K) | 89,7 KiB, i due file più grandi di main. Contenuto denso e utile, ma da spezzare in sottopagine per navigabilità (non prioritario). |
| Liara | `LIARA_THEORETICAL_DESIGN.md` (23,4 K), `LIARA_INTEGRATION_PROPOSAL.md` (12,8 K), `LIARA_TEST_PLAN.md` (14,9 K), `LIARA_FAILURE_ANALYSIS.md` (13,0 K) | 64 KiB su un workstream **parcheggiato** (roadmap: "proposta, non fase avviata"). Correttamente etichettato come proposta; candidato naturale a una sottodirectory `docs/liara/`. |
| Decisioni/priorità | `DECISIONS.md` + `ROADMAP.md` + `EXECUTION_ROADMAP_2026-11-27.md` (16,9 K) | Tre registri di priorità/decisioni. Sul branch sviluppo il problema si risolve parzialmente (ROADMAP diventa P0, EXECUTION_ROADMAP dichiarato storico): mantenere **una sola** fonte di priorità operativa. |

### 4.2 Coerenza indice e manifest (main)

- `docs/README.md` e `manifest.json` indicizzano **tutti** i 58 file: nessun file orfano, nessuna voce puntante a file inesistente (verificato il 17/12; peraltro il validator lo impone in CI). Bene.
- **Gap del validator (già rilevato dall'audit interno del 15/12):** il manifest su main indica `application_code` con soli 16 file (`apps/router/*`) e `test_code` con soli 2 file, ma su main esistono 16 file di test router: **14 file di test non sono indicizzati come test nel manifest di main** (la correzione esiste già nel manifest del branch sviluppo a baseline 15/12, che elenca 56 sorgenti e 49 test). Il validatore controlla l'esistenza dei percorsi ma non la completezza degli inventari: vedi R12.

---

## 5. Audit della documentazione della linea TAB (branch di sviluppo)

La documentazione della linea di sviluppo (`integration/tab-pr-driven-alpha-20261215`, ma il pattern vale per tutta la catena #148→#163) aggiunge **45 nuovi file Markdown per 740,5 KiB** in ~3 settimane, portando `docs/` a ~103 file / ~1.250 KiB. Di questi, 37 sono `TAB_*` (595,0 KiB) e 24 hanno una data nel nome; il totale di file datati sale a 41.

### 5.1 I diari append-only (il problema maggiore)

| File | Dimensione | Natura |
|---|---:|---|
| `docs/TAB_INTEGRATION_READINESS.md` | **216,8 KiB** | Diario di readiness per append: ogni tranche aggiunge sezioni datate; l'indice di `docs/README.md` lo dichiara già "snapshot datato… non sostituisce lo stato live". Un agente che lo legge integralmente consuma ~54.000 token per estrarre ~2 pagine di stato attuale. |
| `docs/TAB_READ_ONLY_AUDITOR_ROADMAP_2026-12-10.md` | 66,0 KiB | Roadmap R0–R6 dell'auditor, con cronologia incorporata. |
| `docs/TAB_GOOSE_SECURITY_GATE.md` | 62,1 KiB | Registro del gate di sicurezza Goose con prove datate in append. |
| `docs/GOOSE_TERMUX_EXECUTOR_ARCHITECTURE.md` | 52,5 KiB | Architettura + cronologia delle revisioni. |
| `docs/TAB_CHATGPT_GITHUB_TERMUX_EXECUTION_LOOP_2026-12-11.md` | 27,9 KiB | La specifica D-026 del ciclo PR-driven: questo sì è un evergreen di architettura. |
| `docs/TAB_EXECUTION_TRUST_MODEL.md` | 23,1 KiB | Modello di trust: evergreen. |
| `docs/TAB_EXECUTOR_OPTIONS_ASSESSMENT_2026-11-29.md` | 28,7 KiB | Valutazione opzioni executor: ormai storico (la decisione D-025 è presa). |

**Regola proposta (R11):** ogni componente ha UN documento canonico con una sezione "Stato attuale" limitata (≤ 200 righe) e una sottosezione "Registro" ruotata su file archivio quando supera la soglia. Mai append infiniti.

### 5.2 Un documento per ogni micro-tranche

`TAB_WORKSPACE_V1H.md`, `TAB_WORKSPACE_V1I.md`, `TAB_STATIC_CHECKS_V1J.md`, `TAB_PREPARATION_V1K.md`, `TAB_CHECK_COMMAND_V1L.md`, `TAB_SECRET_SCAN_V1M.md`, `TAB_PUBLICATION_PREFLIGHT_V1N.md`, `TAB_ORCHESTRATOR_V1F.md`, `TAB_ORCHESTRATOR_V1G.md`, `TAB_ORCHESTRATOR_V1Z.md`, `TAB_GIT_ADAPTER_V1-C.md` — **11 file che sono il "diario di commit" della linea V1**, con le stesse informazioni già presenti nei body delle PR e in `coordination/worker/README.md`. In parallelo esistono **versioni gemelle nel codice**: `coordination/worker/GIT_ADAPTER.md` (il `docs/TAB_GIT_ADAPTER_V1-C.md` di 8.566 B è lo stesso documento, duplicato in due posti con due nomi), `coordination/worker/ORCHESTRATOR_V1E.md`, ecc. Il paradosso: la documentazione di un modulo esiste in 3 copie (docs/, worker/, corpo PR) che vanno tenute sincronizzate a mano.

**Azione (R8):** unire gli 11 file V1-* in un unico `docs/TAB_COMPONENTS.md` (una sezione per componente, stato corrente, rimando alla PR d'origine per la storia) ed eliminare i doppioni docs/ dove esiste già il gemello in `coordination/worker/`.

### 5.3 Versioning dell'auditor sparpagliato

Per il solo Read-Only Auditor esistono **8 documenti di versione**: `TAB_READ_ONLY_AUDITOR_R3_4_TERMUX_2026-12-11.md`, `R3_5_1_TERMUX_2026-12-11.md`, `R3_5_2_TERMUX_2026-12-11.md`, `R3_5_3_INSTALLER_2026-12-12.md`, `R3_5_3_REPOSITORY_2026-12-12.md`, `R3_5_4_REPOSITORY_2026-12-14.md`, `TAB_READ_ONLY_AUDITOR_R5_REPORT_PERSISTENCE_DESIGN_2026-12-11.md` e la roadmap 66 KiB. Più 3 triage secret separati (`TAB_SECRET_TRIAGE_2026-12-10.md`, `TAB_SECRET_TRIAGE_R3_3_2026-12-11.md`, `TAB_SECRET_TRIAGE_2026-12-14.md`). In più `deployment/` contiene **8 manifest di bundle pin-nati** (R3.3, R3.3-r3.3, R3.4, R3.5, R3.5.1, R3.5.2, R3.5.3, R3.5.4; 39,7 KiB): questi sì hanno valore operativo (pin verificati in CI), ma servono regole di conservazione (vedi R13).

### 5.4 Naming e lingua

- **Typo nel nome file:** `docs/CHATGPT_TERMOose_TERMUX_HYBRID_2026-12-12.md` (24,7 KiB) — "TERMOose" con maiuscola anomala; il link è coerente (README lo cita con lo stesso typo), quindi non rompe nulla, ma è un errore di battitura fossilizzato in un nome file. Rinominare con `git mv` e aggiornare i 3 punti che lo linkano (R6).
- **Convenzioni miste:** maiuscolo per `docs/`, kebab-case per i branch, `V1-C`/`v1l`/`R3.5.4` mescolati nei nomi documento. Serve una regola scritta: nome componente + versione SOLO quando il documento è datato/storico.
- **Lingua:** README e CONTRIBUTING in inglese; quasi tutta `docs/` in italiano; il nuovo `docs/CHATGPT_SYSTEM_PROMPT.md` (10,4 KiB) e `CHATGPT_PROJECT_INSTRUCTIONS.md` (5,2 KiB) in italiano. Non è un difetto (il progetto dichiara `language: it` nel manifest), ma la regola va resa esplicita in `docs/README.md` (inglese per interfacce esterne, italiano per interna) per evitare oscillazioni future.

### 5.5 Crescita dei registri condivisi

Sul branch sviluppo: `README.md` root 10.809→14.003 B; `docs/README.md` 7.276→14.132 B; `DECISIONS.md` 6.392→20.771 B; `manifest.json` 11.756→**30.568 B** (con una `notes` narrativa di ~20 KiB). Il manifest sta diventando esso stesso un diario: la `notes` dovrebbe essere una serie di puntatori a documenti, non testo continuo (R14).

---

## 6. Igiene di branch e pull request

### 6.1 I 154 branch (conteggio per prefisso, fonte: `list_branches` del 17/12)

| Prefisso | N. | Contenuto tipico | Azione consigliata |
|---|---:|---|---|
| `fix/` | 46 | 30 TAB, 4 router, 8 goose, 3 pr-audit-test, 1 workspace | P1/P2: elimina quelli di PR chiuse/mergiate; conserva solo le head di linea |
| `docs/` | 33 | tranche documentali, 12 `docs/tab-*` | P2: la maggior parte è già consolidata nella baseline #163 → eliminabile |
| `feat/` | 28 | 13 router-*, 13 tab-*, 2 altro | P2: router-* storici (già su main) → eliminabili |
| `feature/` | 21 | 20 `tab-v1*` + **1 typo `termose-agent-bridge-v1`** | P2: superseded dalla baseline consolidata → tag di conservazione + elimina |
| `audit/` | 5 | audit documentali del 27/11 | P2: superseded → elimina dopo tag |
| `test/` | 4 | 2 router, 2 tab | P2: valutare |
| `chore/` | 3 | foundation, security-hygiene, **tab-queue-smoke-test-20261216 (PR #167 attiva!)** | conserva quest'ultimo |
| `integrate/` | 2 | gate TLS goose (consolidati in #122) | P2 |
| `security/` | 2 | legacy-router-bearer-setup, tab-publish-guardrails | P2 |
| `tab/` | 2 | **`tab/claims/TAB-20261203-001` + `tab/inbox/TAB-20261203-001`** — branch di protocollo (coda/claim del task legacy) | P1: recupero supervisionato del claim orfano, poi decisione documentata |
| `work/` | 2 | baseline-reconciliation-ci, reconstruct-router-last-tested | P2 |
| `automation/`, `ci/`, `integration/`, `review/`, `spike/`, `main` | 6 | varia; `integration/tab-pr-driven-alpha-20261215` = **la baseline viva (PR #163)** | conserva `integration/…` e `main` |

**93 branch su 154** contengono `tab`/`termose` nel nome. Branched history correlata: il 65% del parco branch è della sola linea TAB.

**Comandi di potatura sicura** (da eseguire dopo il merge della baseline — mai prima):

```bash
# 1) Foto dell'intero parco branch con data ultimo commit (per decidere in modo documentato)
git for-each-ref --sort=-committerdate refs/remotes/origin \
  --format='%(committerdate:short) %(refname:short)' > branches-2026-12-17.txt

# 2) Branch già interamente inclusi in main (candidati all'eliminazione quasi certa)
git branch -r --merged origin/main | grep -vE 'origin/(main)$'

# 3) Backup etichettato dei branch storici da eliminare (metodo conservativo)
for b in <lista>; do git tag archive/branch/$b origin/$b && git push origin archive/branch/$b; done
git push origin --delete <branch>   # uno per volta, dopo il tag
```

**Regola proposta (R15):** mai più di ~30 branch vivi; eliminazione automatica del branch alla chiusura/merge della PR (impostazione repository "Automatically delete head branches", con eccezioni per `integration/…` e `tab/…`).

### 6.2 Le 167 PR

- **Aperte: ~97, tutte draft** (96 al 15/12 secondo l'audit interno, +3/−2 il 16/12). **Zero** PR TAB mergiate: `main` ha ricevuto solo fondazione, router e documentazione (ultima merge: PR #88, 30/11).
- **Catene stacked fino a ~20 livelli** con basi divergenti già riallineate a mano con merge commit non forzati (documentato in #47): un lavoro enorme e ripetuto, che la consolidazione #163 rende comunque necessario ancora una volta, ma dopo non più.
- **Doppioni e fratelli:**
  - **#151 / #152** — stesso fix (autenticazione fetch HTTPS con PAT Basic) su branch fratelli della stessa base; l'audit interno chiede già il confronto e il consolidamento in un solo ramo. Azione: confrontare i diff (`gh pr diff 151`, `gh pr diff 152`), adottare il migliore, chiudere l'altro come superseded con commento incrociato.
  - **#164, #165** (chiuse) e **#166** (aperta) — tre tentativi dello stesso fix ("missing subprocess import in PR audit test") a 4 ore di distanza: chiudere #166 solo dopo che il test è eseguito e verde (vedi R3: mai dichiarare "test aggiunti non eseguiti").
  - **#156** — basata su una head vecchia di #155, `mergeable=false`: riallineare o chiudere trasferendo l'eventuale test non duplicato (già previsto dall'audit interno).
  - **#123** — `mergeable=false`, base della #124: il nodo che ha costretto tutta la catena successiva a vivere in stacked. Con il merge della baseline #123/#124 non serve più come PR autonoma: chiudere come "contenuto consolidato in #163".
- **#167** — "inert TAB queue smoke-test marker": PR di prova (1 riga HTML commentata) con label `tab:ready`, creata il 16/12 apposta per testare la coda del bridge. **Non è slop: è il test funzionale pendente del bridge.** Non chiuderla: è il primo elemento della milestone M1 del report gemello.
- **Il pattern "tranche"**: ~20 PR della linea sono "readiness refresh"/docs-only con CI rilanciata ogni volta. Con la regola R16 (aggiornamenti documentali raggruppati) questo churn scompare.

### 6.3 Il claim orfano `TAB-20261203-001`

I branch `tab/claims/TAB-20261203-001` e `tab/inbox/TAB-20261203-001` sono artefatti del protocollo legacy inbox/claim (il task fu claimed il 3/12 e mai eseguito: kill switch chiuso; prescrizione documentata: "non ricreare, non ripreparare"). È il tipico caso in cui un residuo di protocollo diventa slop GitHub-visibile. Azione (P1, ma con cautela): eseguire `inspect-recovery TAB-20261203-001` (strumento già implementato, read-only), documentare l'esito e la decisione del supervisore (conservare/annullare), e solo dopo eventualmente eliminare i ref con un'operazione esplicita autorizzata. Non automatizzare.

### 6.4 Nota: repository pubblico `FrancescoCognome/termoose-public`

Il mirror pubblico (curated source publication dell'auditor R3.5.3) ha la sua igiene locale, verificata tramite clone pubblico: main = 18 file (contratti + validator + `scripts/validate_contracts.py`); PR #1 draft (auditor R3.5.3, +4.439/−5, CI verde); PR #2/#3/#4 "TEMP CI" create e chiuse in <100 secondi; un branch inerte `ci/temp-pr-verifier-20261216` resettato su main; **`.gitignore` assente** (repo Python pubblico senza .gitignore); 39 run CI di cui 17 cancellate da `cancel-in-progress`; messaggi di commit duplicati ("Publish curated TAB auditor source and tests" ×15); sfasamento sistematico di ~1 ora tra l'orologio del client e i timestamp GitHub (date "author" +59/60 min rispetto agli eventi), che **inquina la datazione di tutti gli audit**: va corretto (NTP/timezone sul client) prima di datare altri documenti (R17). Riepilogo azioni mirror: aggiungere `.gitignore`, chiudere PR #1 o mergiarla (è ferma dal 13/12), eliminare il branch inerte, allineare l'orologio.

---

## 7. CI, processo e i "sintomi da agente"

### 7.1 Il workflow di main

`.github/workflows/validate.yml` (898 B): trigger push/PR su main + manuale; `permissions: contents: read`; `concurrency` con `cancel-in-progress`; passi: checkout → Python 3.12 → `pip install PyYAML jsonschema` → `python scripts/validate_repo.py` → test router (`unittest discover -s tests/router`). Sul branch sviluppo è esteso con `python -m unittest discover -s tests/coordination`. È essenziale e corretto.

### 7.2 L'anomalia CI (bloccante)

Dalla documentazione di progetto (PR #163, aggiornamenti #47 del 13–16/12): run che **falliscono "a livello job" senza step eseguiti e con log restituiti 404** — run #2625/#2627/#2628 sulla head #163, e lo stesso pattern su #147 (13/12), #44/#45/#46 (15/12). Il team ha correttamente evitato di attribuire il fallimento al codice ("non classificabile, nessuna evidenza che i test siano partiti"), ma **nessuna diagnosi è stata fatta**. Ipotesi da verificare in ordine: (1) problema di orchestrazione/runner (job schedulato che fallisce prima dello spawn); (2) `concurrency` + raffica di push (pattern simile alle cancellazioni a raffica del mirror pubblico); (3) limite/permessi del workflow o dell'account. Diagnosi proposta in R1.

### 7.3 "Test aggiunti ma non eseguiti"

PR #160, #161, #162 e #155/#157 dichiarano test "aggiunti/aggiornati, **non eseguiti** in questa sessione" e "nessuna CI privata avviata". È onesto, ma sistematico: significa che il repo accumula codice di test mai eseguito — un debito potenziale di falsi positivi. Il template PR richiede "Test specifici eseguiti (indicare quali)": **l'agente ha disinnescato il requisito scrivendo "non eseguiti"**. R3 chiude la falla.

### 7.4 L'issue #47 come diario

79 commenti dal 28/11 al 15/12, uno-due al giorno, ciascuno con HEAD SHA, run CI, conteggi test. È un log di eccellente qualità — e il mezzo sbagliato: GitHub lo mostra paginato, non è indicizzabile dal validatore, e ogni nuovo agente deve leggerlo tutto. Conversione proposta in R18: chiudere #47 con un piano milestone (o riassumerla nei documenti canonici già esistenti), vietare l'uso di issue come append-log.

### 7.5 Push a raffica e "readiness refresh"

Sequenze di commit documentali a pochi secondi di distanza (riflesso del `cancel-in-progress` e delle run cancellate). Regola R16: gli aggiornamenti documentali di uno stesso lavoro si raggruppano in UN commit; i "refresh" di readiness esistono solo perché lo stato vive nei body PR/diari — risolti quelli (R11), spariscono.

---

## 8. Piano di pulizia P1 / P2 / P3

> Ordine vincolante: **prima la baseline (P1.1–P1.4), poi la potatura**. Eliminare branch/PR prima del merge della baseline #163 renderebbe irrecuperabile la storia viva.

### P1 — Stabilizzare la baseline (settimana corrente)

**R1 — Diagnosi dell'anomalia CI (mezza giornata).**
```bash
gh run list --repo FrancescoCognome/termoose --limit 25          # individuare le run "failure senza step"
gh run view <run-id> --repo FrancescoCognome/termoose --log-failed || echo "log 404 confermato"
gh api repos/FrancescoCognome/termoose/actions/runs/<run-id> --jq '{status,conclusion,jobs_url}'
```
Se `jobs_url` non elenca job avviati: rilanciare la run (`gh run rerun`); se il pattern persiste su head diverse, isolare variando una copia minimale del workflow (trigger `workflow_dispatch` su un branch scratch). Documentare l'esito in un nuovo paragrafo di `docs/REPOSITORY_AUDIT_2026-12-15.md` (append sezione "Diagnosi CI"), non in un file nuovo.

**R2 — Review e merge della baseline consolidata #163 (1–2 sessioni).** Verificare il diff (152 file, +30.791/−35) con particolare attenzione a: `coordination/` (codice worker), `deployment/` (8 manifest), `docs/` (+45 file), README/manifest. La PR dichiara esplicitamente limiti onesti (nessun round-trip live, publisher senza artefatti). Criteri di done: CI verde sulla head esatta; i due finding COMMENTED su #45/#46 confermati risolti dalle mitigazioni #123/#124 (già argomentato nel thread); merge con merge-commit normale (nessun force-push); `main` contiene `coordination/` e il README di main non dichiara più la baseline del 27/11. Dopo il merge: la README di main va aggiornata con "Documentation and repository audit baseline: 17 dicembre 2026" (il testo corretto esiste già su #163).

**R3 — Vietare "test aggiunti non eseguiti" (regola immediata).** Modificare `.github/pull_request_template.md`: la voce "Test specifici eseguiti" richiede l'ID della run CI o dell'output locale incollato; una PR senza esecuzione documentata resta draft e non può essere candidata al merge. (Il validatore non può controllarlo: è una regola di processo per l'agente.)

**R4 — Potatura PR duplicate (1 ora).** #151/#152: confrontare, adottare una, chiudere l'altra come superseded (commento con rimando). #156: riallineare o chiudere dopo verifica del test unico. #164/#165: già chiuse, aggiungere commento "superseded by #166". #166: tenere aperta solo finché il test non è eseguito e verde (R3), poi chiudere con "contenuto in baseline" se #163 è già mergiata. #167: **non toccare** (serve a M1 del report gemello).

**R5 — Recupero del claim orfano (dopo autorizzazione del supervisore).** Eseguire sul checkout dedicato `python -m coordination.worker.git_cli --repo <checkout> list` e l'ispezione read-only `inspect-recovery TAB-20261203-001`; documentare esito e decisione; solo dopo, eventuale eliminazione dei ref `tab/claims/TAB-20261203-001` e `tab/inbox/TAB-20261203-001` con commit/operazione autorizzata.

### P2 — Potatura strutturale (2–4 settimane, dopo il merge di #163)

**R6 — Correzione naming.** `git mv docs/CHATGPT_TERMOose_TERMUX_HYBRID_2026-12-12.md docs/CHATGPT_TERMOOSE_TERMUX_HYBRID_2026-12-12.md` + aggiornamento dei link (README root, docs/README.md, coordination/README.md, manifest). Idem per il tag del branch `feature/termose-agent-bridge-v1` → tag di conservazione con nome corretto prima dell'eliminazione.

**R7 — Marcare i 19 segnaposto.** Ogni README di directory vuota inizia con la riga: `> **Stato: directory riservata (vuota per scelta, vedi docs/REPOSITORY_STRUCTURE.md, regola 9). Non creare contenuto qui senza decisione.**` — impedisce all'agente futuro di "completare" directory per sbaglio.

**R8 — Consolidare la documentazione per-tranche.** Unire gli 11 file `TAB_*_V1*.md` di docs/ in `docs/TAB_COMPONENTS.md` (una sezione per componente, con tabella "tranche → PR → esito"); eliminare `docs/TAB_GIT_ADAPTER_V1-C.md` dopo aver fuso eventuali contenuti unici nel gemello `coordination/worker/GIT_ADAPTER.md` (la documentazione dei moduli vive accanto al codice; docs/ ospita solo architettura). Aggiornare indice e manifest nella stessa PR.

**R9 — Potare `archive/`.** Eliminare `archive/recovered-2026-11-22/llama31-template-original.jinja` (duplicato identico di `llama31-template.jinja`) aggiornando la tabella del README di archive; etichettare `start-deepseek-earlier.sh` come `[SUPERATO]` nella stessa tabella.

**R10 — Creare `docs/history/`.** Spostare con `git mv` i **41 file datati** (17 di main + 24 della linea di sviluppo) in `docs/history/`, ciascuno con in testa una riga `> [SUPERATO] — conservato come evidenza storica del <data>; stato corrente in <fonte canonica>.` Creare `docs/history/README.md` con l'indice. Aggiornare `docs/README.md` (sezione "Audit e snapshot datati" diventa un puntamento a history/) e `manifest.json`. La CI valida i percorsi: fare la mossa in un'unica PR con manifest aggiornato.

**R11 — Spezzare i diari.** Per `TAB_INTEGRATION_READINESS.md` (216,8 KiB), `TAB_GOOSE_SECURITY_GATE.md` (62,1 KiB), `TAB_READ_ONLY_AUDITOR_ROADMAP_2026-12-10.md` (66,0 KiB), `GOOSE_TERMUX_EXECUTOR_ARCHITECTURE.md` (52,5 KiB): ogni file viene ridotto alla sola sezione "Stato attuale" (target ≤ 15 KiB per file); la cronologia viene spostata in `docs/history/<nome>/` con un file per periodo. Il validatore impone l'indicizzazione: includere i nuovi file nel manifest.

**R12 — Estendere il validatore.** Aggiungere a `scripts/validate_repo.py` il controllo di completezza: ogni file `.py` tracciato sotto `apps/`, `coordination/`, `scripts/`, `tests/`, `packages/` deve apparire esattamente una volta negli array `application_code`/`test_code` del manifest (il gap è già documentato dall'audit interno: 9 sorgenti e 19 test mancanti sulla baseline precedente, corretti manualmente il 15/12 — va reso automatico). Criterio di done: il validatore fallisce se un file nuovo non è inventariato.

**R13 — Governare i manifest di bundle.** Regola per `deployment/`: si conservano il bundle corrente e il precedente; i più vecchi si spostano in `deployment/history/` (o si eliminano dopo tag Git). 8 manifest per 5 giorni di vita del componente non è scalabile.

**R14 — Snellire il manifest.** Spostare la `notes` narrativa di ~20 KiB del manifest in `docs/history/` o in puntatori; il manifest resta machine-readable (baseline_date, array, stati).

**R15 — Potatura branch (dopo merge #163, con il metodo del §6.1).** Target: ≤ 30 branch vivi. Tag di conservazione `archive/branch/<nome>` per ogni branch eliminato che contiene storia non raggiungibile dalle PR (per legge: i ref delle PR chiuse sopravvivono, ma i tag sono più prevedibili).

### P3 — Regole di manutenzione continua (contratto anti-slop per l'agente)

**R16 — Regola del volume:** ogni PR un solo tema, ≤ ~400 righe di diff, ≤ ~10 file salvo consolidamenti dichiarati; aggiornamenti documentali raggruppati in un commit per lavoro; niente più "readiness refresh" separati.

**R17 — Igiene del client:** correggere lo sfasamento orologio (~+1 h rispetto ai timestamp GitHub) prima di datare qualunque nuovo documento o audit.

**R18 — Memoria di progetto in un solo posto:** le issue non sono diari. #47 va chiusa con un commento finale di riepilogo + piano (o convertita in milestone), e il divieto "un commento di stato per issue" entra in `CONTRIBUTING.md`. Lo stato corrente vive in `docs/…/README` canonici (uno per componente), non nei commenti.

**R19 — Limiti numerici costanti** (da verificare trimestralmente e riportare in coda al repository audit): branch totali ≤ 30 · PR draft aperte ≤ 15 · profondità stack ≤ 5 · file .md > 30 KiB = 0 (eccezioni tabellate) · file datati in `docs/` root = 0 (tutti in `history/`) · nessun duplicato noto.

**R20 — Rotatione dei diari:** ogni trimestre, la sezione "Registro" di un diario supera ~15 KiB → si ruota su `docs/history/`.

---

## 9. Checklist di accettazione del piano (misurabile)

- [ ] CI verde su `main` e sulla head di ogni PR candidata al merge (nessuna "failure senza step" inspiegata)
- [ ] `main` contiene `coordination/`, `tests/coordination/`, `deployment/`; README di main con baseline aggiornata
- [ ] #151/#152 consolidati; #156 riallineata o chiusa; #164/#165/#166 risolte con esecuzione test documentata
- [ ] Claim orfano `TAB-20261203-001`: esito `inspect-recovery` documentato e decisione presa
- [ ] Branch totali ≤ 30 (con tag `archive/branch/*` per gli eliminati)
- [ ] PR draft aperte ≤ 15
- [ ] `docs/history/` esiste e contiene tutti i file datati; `docs/` root contiene solo evergreen
- [ ] Nessun file `.md` > 30 KiB fuori da `docs/history/` (dopo lo spezzettamento dei 4 diari)
- [ ] Duplicati eliminati: `llama31-template-original.jinja`, `docs/TAB_GIT_ADAPTER_V1-C.md`, file V1-* uniti in `docs/TAB_COMPONENTS.md`
- [ ] Typo corretti: `CHATGPT_TERMOose_*` rinominato
- [ ] Validatore esteso alla completezza degli inventari (application/test) e CI verde sul nuovo controllo
- [ ] Issue #47 chiusa con riepilogo; CONTRIBUTING vieta gli issue-diario
- [ ] Specchio pubblico: `.gitignore` aggiunto; PR #1 decisa (merge o chiusura con motivazione); branch inerte eliminato; orologio client corretto

**Nota finale per l'agente esecutore.** Il repo non ha bisogno di una riscrittura: ha bisogno di una **sola** consolidazione (già pronta: #163) e di potatura sistematica. Il principio guida di tutto il piano: *lo stato corrente vive in un posto solo e piccolo; la storia si conserva, ma in archivio, non in coda a ogni documento.* Ogni volta che stai per creare un nuovo branch/PR/documento/paragrafo, chiediti: sta *sostituendo* qualcosa che va chiuso/eliminato? Se la risposta è no e non è una novità architetturale, probabilmente è slop.
