# Registro decisioni

**Baseline aggiornata:** 27 novembre 2026. La base storica runtime resta riferita al 22 novembre. Le decisioni più recenti prevalgono sulle note storiche, ma i conflitti vanno esplicitati.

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
| D-018 | Repository Termoose come fonte del codice proprietario e monorepo modulare (dettagli nella sezione D-018) | Consolidata, 26-11-2026 |
| D-019 | Rizzo-PII: microservizio Python separato; implementazione differita (dettagli nella sezione D-019) | Decisione tecnica utente; servizio standalone testato storicamente, router non integrato |
| D-020 | Goose: renderer Markdown nativo in tempo reale, estetica ibrida (dettagli nella sezione D-020) | Design approvato dall'utente; non implementato |
| D-021 | Termoose Agent Bridge: coordinamento Git-native ChatGPT ↔ Goose, autonomia supervised e pubblicazione via PR | Approvata per progettazione V1-A; worker non implementato |

## TermSearch come sottoprogetto

TermSearch appartiene a Termoose, con repository e ciclo di sviluppo propri. La sua responsabilità è ricerca web ibrida, aggregazione con provenienza e sintesi. Non sostituisce il router agentico Goose. Architettura fissata: hybrid, Balanced iniziale; repository https://github.com/DioNanos/termsearch. d1-omni-600M è il decisore primario e d1-3B il fallback. AILO-152M-v2-ITA prepara query italiane/Quick; Obsessive-1.7B è il ricercatore fattuale in inglese; Qwen3.5-0.8B estrae e sintetizza evidenze. Quick passa a Balanced se la revisione finale d1 è insufficiente; Balanced passa a Deep dopo il secondo round insufficiente; Deep non ha limite fisso e prosegue oltre tre tentativi se d1 lo ritiene utile. Le soglie d1 e i budget round/query restano parametri da validare.

## D-019 — Rizzo-PII: scelta tecnica, priorità e stato

Nella conversazione del 15–16 novembre l'utente ha scelto esplicitamente **l'opzione A: microservizio Python separato** per Rizzo-PII 0.3B, rimandandone l'implementazione a una fase successiva. La scelta è motivata dal fatto che Rizzo-PII è token classification, non un modello generativo GGUF per llama.cpp. L'opzione B basata su privacy-filter.cpp non è la direzione approvata.

Il 20 novembre la priorità è stata abbassata perché Groq risultava coperto da ZDR. La documentazione più recente ha poi rimesso al centro l'audit del percorso dati prima di implementare il filtro.

**Stato al 27 novembre:** decisione tecnica consolidata; il microservizio standalone ha test storici superati, ma il pacchetto d'integrazione non è stato installato e il router non ha una pipeline PII integrata. La cattura router del 26-11 mostra un adapter indipendente non importato dal router. Il test standalone non equivale a protezione egress.

ZDR non equivale ad anonimizzazione, non copre automaticamente provider diversi da Groq e non protegge i log locali. Prima dell'implementazione occorre completare l'audit di egress, provider, tool call e log. Dettagli ed evidenze: [PII_PIPELINE_AUDIT_2026-11-27.md](PII_PIPELINE_AUDIT_2026-11-27.md).

## D-018 — Repository proprietario e monorepo modulare

Il repository `FrancescoCognome/termoose` contiene il codice sviluppato direttamente per Termoose, i contratti, gli adapter, le configurazioni non segrete, i test e le procedure di deployment. Goose, TermSearch e gli altri progetti esterni mantengono repository e cicli di rilascio propri; Termoose li integra tramite adapter, senza vendorizzarli per default.

Si adotta un monorepo modulare: applicazioni in `apps/`, contratti in `packages/contracts/`, librerie condivise solo quando esiste riuso effettivo, adapter in `integrations/`, deployment in `deploy/` e test in `tests/`. Python e Node.js mantengono toolchain separate; i contratti tra runtime sono language-neutral. Termux è un target di deployment, non la fonte esclusiva del codice.

La decisione non autorizza la promozione automatica degli snapshot archiviati. Router e agenda saranno migrati solo dopo confronto con le sorgenti live, revisione, test e rollback. La struttura dettagliata è in `docs/REPOSITORY_STRUCTURE.md`.

## D-020 — Renderer Markdown Goose su Termux

Nella conversazione del 25 novembre l'utente ha scelto rendering in tempo reale e un'estetica ibrida, chiedendo di non mostrare i marcatori Markdown grezzi nel terminale. Figlet/Gangshit restano banner opzionali, non il motore di rendering. Il design è in `docs/GOOSE_MARKDOWN_RENDERER_DESIGN_2026-11-25.md`. La decisione non autorizza modifiche al binario attuale: prima servono sorgenti Goose 1.6.0, toolchain verificata, test streaming e rollback.

## Punti non congelati

Ruoli definitivi di Spark-X, Bonsai e LFM2.5; attivazione d1-3B; stack RAG/wiki/File Search; integrazione Kai ↔ router; Mirage; schema chat fork/Council; benchmark linguistici; soglie e budget router.

## Regola

Ogni nuova decisione riporta data, motivazione, alternative, conseguenze, stato e documenti da aggiornare.

## D-021 — Termoose Agent Bridge (TAB)

Il 28 novembre 2026 l'utente ha approvato la progettazione di TAB con **autonomia supervised** e **pubblicazione tramite Pull Request**. Il repository Termoose funge da coda persistente e registro di task, stati e report tra ChatGPT e Goose su Termux. Goose e TermSearch mantengono repository e lifecycle separati.

La V1 è suddivisa in tranche: specifica/contratti; worker locale offline; Git adapter; adapter Goose; eventuale deployment rehearsal. Il worker non può modificare la propria policy, fare merge o push su `main`, né effettuare modifiche runtime. Ogni task è input non attendibile e non costituisce un'autorizzazione. Claim ambigui, errori e stati incoerenti sono fail-closed; nessun takeover automatico di claim orfani.

La prima tranche V1-A contiene design, protocollo, schema JSON e policy. Non introduce codice eseguibile, non installa servizi e non modifica Termux o Goose. Le fasi successive richiedono PR, test, revisione e autorizzazione distinta per qualunque attività sul dispositivo. Riferimento: [design TAB](TERMOOSE_AGENT_BRIDGE_DESIGN.md) e [protocollo](../coordination/PROTOCOL.md).
