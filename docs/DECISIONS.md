# Registro decisioni

**Baseline aggiornata:** 26 novembre 2026. La base storica runtime resta riferita al 22 novembre. Le decisioni più recenti prevalgono sulle note storiche, ma i conflitti vanno esplicitati.

## Decisioni architetturali

| ID | Decisione | Stato |
|---|---|---|
| D-001 | Goose è l'agente operativo su Termux; i modelli decidono e Goose esegue | Consolidata |
| D-002 | Orchestrazione probabilistica, esecuzione deterministica ove possibile | Consolidata |
| D-003 | d1 è decisore trasversale, non autorità di sicurezza | Consolidata |
| D-004 | Routing gerarchico con retry, cambio strategia, escalation e stop | Consolidata |
| D-005 | Prompt Manager con preset per modello, task, contesto e risorse | Consolidata |
| D-006 | Budget adattivo di input, output e workflow | Consolidata |
| D-007 | Language Manager: scegliere lingua in base a benchmark e costi | Consolidata |
| D-008 | Index-Translate non obbligatorio; traduzione selettiva | Consolidata |
| D-009 | Conversation Manager con fork e messaggi intermodello | Consolidata |
| D-010 | Council con modalità parallel, sequential, debate, review, specialist e consensus | Consolidata |
| D-011 | Council/fork selettivi, non default | Consolidata |
| D-012 | Knowledge base inizialmente focalizzata sull'ecosistema | Consolidata |
| D-013 | Soluzioni ricorrenti formalizzate in script/test/procedure | Consolidata |
| D-014 | Un solo modello pesante alla volta | Storica, da verificare |
| D-015 | TermSearch è un sottoprogetto di Termoose, distinto dal router operativo Goose | Consolidata |
| D-016 | TermSearch usa modalità hybrid e priorità Balanced iniziale, con Quick/Balanced/Deep | Consolidata |
| D-017 | TermSearch: d1-600M primario, d1-3B fallback; AILO italiano, Obsessive ricerca fattuale inglese, Qwen estrazione/sintesi | Decisione architetturale; implementazione parziale |
| D-018 | Il repository Termoose è la fonte ufficiale del codice proprietario; progetti esterni restano dipendenze separate. Struttura monorepo modulare, senza microservizi preventivi | Consolidata, 26-11-2026 |

## TermSearch come sottoprogetto

TermSearch appartiene a Termoose, con repository e ciclo di sviluppo propri. La sua responsabilità è ricerca web ibrida, aggregazione con provenienza e sintesi. Non sostituisce il router agentico Goose. Architettura fissata: hybrid, Balanced iniziale; repository https://github.com/DioNanos/termsearch. d1-omni-600M è il decisore primario e d1-3B il fallback. AILO-152M-v2-ITA prepara query italiane/Quick; Obsessive-1.7B è il ricercatore fattuale in inglese; Qwen3.5-0.8B estrae e sintetizza evidenze. Quick passa a Balanced se la revisione finale d1 è insufficiente; Balanced passa a Deep dopo il secondo round insufficiente; Deep non ha limite fisso e prosegue oltre tre tentativi se d1 lo ritiene utile. Le soglie d1 e i budget round/query restano parametri da validare.

## Priorità Rizzo-PII: conflitto temporale

La memoria del 22 novembre riportava Rizzo-PII in fondo alle priorità perché Groq risultava coperto da ZDR. Nella conversazione più recente l'utente aveva accettato di iniziare la fase successiva con il filtro dati personali.

**Decisione corrente documentata:** prossimo punto di implementazione, preceduto da audit del percorso dati e della ZDR effettiva. L'audit può concludere che il filtro è ridondante per alcuni flussi e necessario per altri. Non assumere che ZDR equivalga ad anonimizzazione o copra provider diversi da Groq.

## D-018 — Repository proprietario e monorepo modulare

Il repository `FrancescoCognome/termoose` contiene il codice sviluppato direttamente per Termoose, i contratti, gli adapter, le configurazioni non segrete, i test e le procedure di deployment. Goose, TermSearch e gli altri progetti esterni mantengono repository e cicli di rilascio propri; Termoose li integra tramite adapter, senza vendorizzarli per default.

Si adotta un monorepo modulare: applicazioni in `apps/`, contratti in `packages/contracts/`, librerie condivise solo quando esiste riuso effettivo, adapter in `integrations/`, deployment in `deploy/` e test in `tests/`. Python e Node.js mantengono toolchain separate; i contratti tra runtime sono language-neutral. Termux è un target di deployment, non la fonte esclusiva del codice.

La decisione non autorizza la promozione automatica degli snapshot archiviati. Router e agenda saranno migrati solo dopo confronto con le sorgenti live, revisione, test e rollback. La struttura dettagliata è in `docs/REPOSITORY_STRUCTURE.md`.

## Punti non congelati

Ruoli definitivi di Spark-X, Bonsai e LFM2.5; attivazione d1-3B; stack RAG/wiki/File Search; integrazione Kai ↔ router; Mirage; schema chat fork/Council; benchmark linguistici; soglie e budget router.

## Regola

Ogni nuova decisione riporta data, motivazione, alternative, conseguenze, stato e documenti da aggiornare.