# Indice della documentazione Segretar IA

Questo indice è il punto di ingresso per la documentazione mantenuta in `docs/`. Il nome corrente del progetto è Segretar IA (forma breve: Segretar); Termoose è il nome precedente. L'inventario M1 del perimetro GitHub e M2 documentale sono completati; la CI Repository validation della tranche è SUCCESS. Lo slug `termoose` e gli identificatori tecnici restano invariati fino ai rispettivi gate. I percorsi sono relativi alla root del repository.

## Identità e transizione

- [Piano di transizione a Segretar IA](SEGRETAR_IA_MIGRATION_PLAN.md) — identità corrente adottata nei documenti; M1 completato e M2 completato, CI SUCCESS; slug e identificatori tecnici restano separati.
- [Inventario M1 — repository e riferimenti](SEGRETAR_IA_REPOSITORY_INVENTORY_2026-12-19.md) — struttura live, 180 branch, 108 PR aperte, occorrenze e raccomandazione di riorganizzazione in-place.

## Fonti canoniche per responsabilità

| Dominio | Fonte canonica | Responsabilità |
|---|---|---|
| Visione e architettura | [VISION.md](VISION.md), [ARCHITECTURE.md](ARCHITECTURE.md), [REPOSITORY_STRUCTURE.md](REPOSITORY_STRUCTURE.md) | Scopo, componenti, confini modulari e struttura target |
| Decisioni | [DECISIONS.md](DECISIONS.md) | Registro delle decisioni adottate; le proposte non approvate restano nei documenti di design |
| Piano di lavoro | [ROADMAP.md](ROADMAP.md) | Priorità operative correnti e gate del ciclo GitHub–Termux–GitHub |
| Baseline storica | [EXECUTION_ROADMAP_2026-11-27.md](EXECUTION_ROADMAP_2026-11-27.md) | Piano e priorità storiche del 27 novembre, conservate per provenienza |
| Audit repository | [REPOSITORY_AUDIT_2026-12-15.md](REPOSITORY_AUDIT_2026-12-15.md) | Snapshot del 15 dicembre di main/PR, inventario, divergenze e pulizia proposta |
| Migrazione identità | [SEGRETAR_IA_MIGRATION_PLAN.md](SEGRETAR_IA_MIGRATION_PLAN.md), [SEGRETAR_IA_REPOSITORY_INVENTORY_2026-12-19.md](SEGRETAR_IA_REPOSITORY_INVENTORY_2026-12-19.md) | Identità futura, inventario GitHub e fasi della transizione |
| Pulizia repository | [REPOSITORY_HYGIENE_PLAN.md](REPOSITORY_HYGIENE_PLAN.md) | Piano incrementale di classificazione, consolidamento, privacy e manutenzione |
| Stato storico e ricostruzione | [RECONSTRUCTION_STATUS.md](RECONSTRUCTION_STATUS.md), audit datati elencati sotto | Evidenze storiche, limiti e stato al momento della cattura |
| Contratti | [CONTRACTS.md](CONTRACTS.md) e `packages/contracts/v1/` | Schemi versionati; restano proposte finché producer e consumer indipendenti non li validano |
| Fonti e provenienza | [SOURCE_REGISTER.md](SOURCE_REGISTER.md), [SOURCE_INVENTORY.md](SOURCE_INVENTORY.md), [manifest.json](manifest.json) | Fonti, hash, destinazioni, file locali e provenienza esterna |

Quando due documenti si sovrappongono, prevale la responsabilità indicata qui: `ROADMAP.md` governa le priorità correnti; `DECISIONS.md` registra le scelte; i documenti tematici descrivono design e dominio; gli audit datati conservano le evidenze e non sostituiscono automaticamente la fonte canonica. `EXECUTION_ROADMAP_2026-11-27.md` è una baseline storica, non il piano operativo attuale.

## Istruzioni dell'assistente

- [CHATGPT_SYSTEM_PROMPT.md](CHATGPT_SYSTEM_PROMPT.md) — system prompt canonico esteso: bridge GitHub ↔ Termux, hardening e pulizia del repository come priorità coordinate; Goose differito.
- [CHATGPT_PROJECT_INSTRUCTIONS.md](CHATGPT_PROJECT_INSTRUCTIONS.md) — versione compatta per le istruzioni del progetto ChatGPT.

## Architettura e sistemi

- [TAB — documentazione operativa corrente](TAB/README.md) — indice delle schede canoniche su bridge, auditor, sicurezza e Android companion; gli snapshot estesi restano fonti storiche.
- [TAB bridge GitHub–Termux](TAB/BRIDGE.md) · [Auditor read-only](TAB/AUDITOR.md) · [Modello di sicurezza](TAB/SECURITY.md) · [Android companion](TAB/ANDROID_COMPANION.md).
- [TAB GitHub credential setup](TAB_GITHUB_PAT_SETUP_2026-12-11.md) — due PAT distinti read/fetch e publisher, permessi minimi e bootstrap locale; nessun token nel repository o in chat.
- [TAB execution bridge specification](TAB_EXECUTION_BRIDGE_SPEC.md) — contratto minimale GitHub–Termux, identità SHA, registry e LocalPolicy; proposta, non autorizzazione runtime.
- [Audit completo del repository — 15 dicembre 2026](REPOSITORY_AUDIT_2026-12-15.md) — fotografia datata, non inventario live.
- [Piano di pulizia del repository](REPOSITORY_HYGIENE_PLAN.md) — tranche H0–H5 e criteri di completamento.

- [Termoose Agent Bridge (TAB)](TERMOOSE_AGENT_BRIDGE_DESIGN.md) — design iniziale Goose/inbox, mantenuto come storico; non è il percorso operativo del primo alpha.
- [Ciclo PR-driven ChatGPT → GitHub → Termux](TAB_CHATGPT_GITHUB_TERMUX_EXECUTION_LOOP_2026-12-11.md) — PR draft come unità di lavoro, SHA esatto, dispatcher locale e operation ID/profili allowlisted.
- [Architettura ibrida ChatGPT ↔ Termoose ↔ Termux](CHATGPT_TERMOose_TERMUX_HYBRID_2026-12-12.md) — execution bridge GitHub–Termux, bridge Android distinto, report e gate.
- [TAB coordination protocol](../coordination/README.md) — documentazione del protocollo inbox/claim legacy; il percorso corrente usa PR draft e SHA esatto.
- [TAB worker](../coordination/worker/README.md) — verifier PR-driven, auditor trusted, profili fissi e publisher report; componenti inbox/Goose precedenti sono legacy e inattivi.
- [TAB V1-C Git adapter](TAB_GIT_ADAPTER_V1-C.md) — adapter storico del task inbox/claim; non è il protocollo del primo alpha PR-driven.
- [TAB V1-E policy e planning](../coordination/worker/ORCHESTRATOR_V1E.md) — tranche storica dell'orchestratore inbox; policy e scope sono riferimenti riutilizzabili previa review.
- [TAB V1-Z orchestratore one-shot](TAB_ORCHESTRATOR_V1Z.md) — pipeline storica inbox/claim e publication preflight; non è l'execution bridge PR-driven.
- [TAB Goose security gate](TAB_GOOSE_SECURITY_GATE.md) — gate legacy; kill switch d'invocazione ed esecuzione restano chiusi. Goose è differito e non richiesto dal bridge.
- [TAB Goose executor su Termux principale](TAB_GOOSE_PRIMARY_TERMUX_EXECUTOR.md) — integrazione futura/dormiente; non fa parte del percorso standard e non è autorizzata all'invocazione.
- [Goose come esecutore locale su Termux](GOOSE_TERMUX_EXECUTOR_ARCHITECTURE.md) — direzione storica D-022; Goose resta opzionale e differito per il primo alpha.
- [TAB execution trust model](TAB_EXECUTION_TRUST_MODEL.md) — design storico delle modalità Git-only/Goose; verificare contro D-026–D-028 prima di riutilizzarlo.
- [TAB Goose executor su utente Android secondario](TAB_GOOSE_SECONDARY_USER_EXECUTOR.md) — percorso D-024, ora sospeso perché il bootstrap ufficiale Termux nel profilo 10 non è completabile.
- [Blocco bootstrap Termux su utente Android secondario](TAB_TERMUX_ANDROID_SECONDARY_USER_BOOTSTRAP_BLOCKER.md) — evidenza, cause, limiti e alternative; il profilo 10 non è un executor TAB disponibile.
- [TAB executor options assessment — 29 novembre](TAB_EXECUTOR_OPTIONS_ASSESSMENT_2026-11-29.md) — confronto preliminare tra utente Android secondario, work profile e runner GitHub-hosted effimero; la scelta D-024 per il profilo secondario è ora sospesa per il blocco del bootstrap Termux.
- [TAB integration readiness](TAB_INTEGRATION_READINESS.md) — snapshot datato della linea auditor/verifier; non sostituisce la verifica live delle PR né la roadmap corrente.
- [TAB Read-Only Auditor roadmap](TAB_READ_ONLY_AUDITOR_ROADMAP_2026-12-10.md) — fonte storica del workstream R0–R6; per lo stato attuale del bundle e dell'audit M1 consultare [TAB/AUDITOR.md](TAB/AUDITOR.md). R3.5.4 è stato installato e sottoposto a doctor/self-test; M1 è poi stata eseguita una volta con esito `findings`, non `clean`.
- [TAB secret triage — Termux](TAB_SECRET_TRIAGE_2026-12-10.md) — snapshot storico del triage R4; non descrive lo stato live attuale.
- [TAB secret triage — PR verifier snapshot (14 dicembre)](TAB_SECRET_TRIAGE_2026-12-14.md) — snapshot storico #149/#154 basato sullo scanner R3.5.3, precedente al bundle R3.5.4.
- [TAB Read-Only Auditor R3.4 — verifica Termux](TAB_READ_ONLY_AUDITOR_R3_4_TERMUX_2026-12-11.md) — snapshot storico di installazione/rollback R3.4; superato da R3.5.x.
- [TAB Read-Only Auditor R3.5.1 — riconciliazione Termux](TAB_READ_ONLY_AUDITOR_R3_5_1_TERMUX_2026-12-11.md) — snapshot storico di riconciliazione, superato da R3.5.4.
- [TAB Read-Only Auditor R3.5.2 — compatibilità Termux](TAB_READ_ONLY_AUDITOR_R3_5_2_TERMUX_2026-12-11.md) — snapshot storico della compatibilità Termux, superato da R3.5.4.
- [TAB Read-Only Auditor R3.5.3 — preparazione repository](TAB_READ_ONLY_AUDITOR_R3_5_3_REPOSITORY_2026-12-12.md) — snapshot storico del bundle R3.5.3, superato da R3.5.4.
- [TAB Read-Only Auditor R3.5.4 — preparazione repository](TAB_READ_ONLY_AUDITOR_R3_5_4_REPOSITORY_2026-12-14.md) — documento di preparazione aggiornato dall'addendum Termux del 15 dicembre: installato e verificato, ma inattivo.
- [TAB Read-Only Auditor R3.5.3 — verifica Termux e stato bridge](TAB_READ_ONLY_AUDITOR_R3_5_3_REPOSITORY_2026-12-12.md#termux-verification-refresh-13-december-2026) — snapshot storico R3.5.3; non prova lo stato del bridge attuale.
- [TAB Read-Only Auditor R3.5.3 — installer Termux](TAB_READ_ONLY_AUDITOR_R3_5_3_INSTALLER_2026-12-12.md) — procedura storica di installazione R3.5.3, superata da R3.5.4.
- [TAB Read-Only Auditor R5 — persistenza privata](TAB_READ_ONLY_AUDITOR_R5_REPORT_PERSISTENCE_DESIGN_2026-12-11.md) — design proposto, non implementazione o capacità attiva.
- [TAB automation gaps and next steps — storico, superato](TAB_AUTOMATION_GAPS_AND_NEXT_STEPS_2026-12-07.md) — conserva la diagnosi del 7 dicembre; le priorità successive prevalgono.

- [ARCHITECTURE.md](ARCHITECTURE.md) — architettura complessiva.
- [AGENTIC_SYSTEM.md](AGENTIC_SYSTEM.md)
- [MERCURY_AGENT.md](MERCURY_AGENT.md) — agente personale complementare a Goose, con memoria propria e canali soggetti a gate separati.
- [ROUTING.md](ROUTING.md) — routing e decision engine.
- [GOOSE_ROUTER_INTEGRATION.md](GOOSE_ROUTER_INTEGRATION.md) — confine Goose/router.
- [CONVERSATION_AND_COUNCIL.md](CONVERSATION_AND_COUNCIL.md) — gestione conversazioni e Council.
- [CONTRACTS.md](CONTRACTS.md) — contratti tra componenti.
- [REPOSITORY_STRUCTURE.md](REPOSITORY_STRUCTURE.md) — struttura e confini del monorepo.
- [INFRASTRUCTURE.md](INFRASTRUCTURE.md) — infrastruttura e servizi.
- [PORTS.md](PORTS.md) — registro storico e dichiarato delle porte; non prova listener attivi.

## Domini funzionali

- [Team Agricolo](TEAM_AGRICOLO.md) — proposta architetturale del dominio agricolo, profilo aziendale, provenienza, capacità specialistiche e roadmap.
- [Notex — integrazione Termux](NOTEX_TERMUX_INTEGRATION_DESIGN.md) — architettura approvata e pilot gated; nessuna installazione o build effettuata.

- [AGENDA.md](AGENDA.md) — calendario, task e Mindwtr.
- [KNOWLEDGE_BASE.md](KNOWLEDGE_BASE.md) — knowledge base e gestione della conoscenza.
- [SECOND_BRAIN_ARCHITECTURE.md](SECOND_BRAIN_ARCHITECTURE.md) — proposta architetturale complessiva SB/KB basata su ICM.
- [Second Brain / Agent Intelligence](SECOND_BRAIN/AGENT_INTELLIGENCE/README.md) — area delle capacità agentiche distinte da KB e RAG.
- [HarnessMM](SECOND_BRAIN/AGENT_INTELLIGENCE/HARNESSMM/ARCHITECTURE.md) — architettura proposta e integrazione futura con Goose e Mercury.
- [TermSearch — dipendenza esterna indipendente](TERMSEARCH.md) — architettura upstream verificata, provider, fetch/crawling, SSRF, AI, dossier e limiti d'integrazione.
- [WEB_SEARCH.md](WEB_SEARCH.md) — specifica cumulativa storica, conservata per provenienza e superata come punto d'ingresso operativo.
- [WEB_SEARCH_BENCHMARKS_2026-11.md](WEB_SEARCH_BENCHMARKS_2026-11.md) — benchmark documentali del 28 novembre; nessun benchmark comparativo sul dispositivo.
- [LANGUAGE.md](LANGUAGE.md) — policy linguistica.
- [PROMPT_ENGINEERING.md](PROMPT_ENGINEERING.md) — prompt.
- [MODELS.md](MODELS.md) e [MODEL_SOURCES.md](MODEL_SOURCES.md) — catalogo e provenienza dei modelli.
- [DEPENDENCIES.md](DEPENDENCIES.md) — dipendenze esterne e relativi stati.
- [LANGUAGETOOL.md](LANGUAGETOOL.md) — valutazione e piano documentale LanguageTool.
- [LIARA_THEORETICAL_DESIGN.md](LIARA_THEORETICAL_DESIGN.md), [LIARA_INTEGRATION_PROPOSAL.md](LIARA_INTEGRATION_PROPOSAL.md), [LIARA_TEST_PLAN.md](LIARA_TEST_PLAN.md), [LIARA_FAILURE_ANALYSIS.md](LIARA_FAILURE_ANALYSIS.md) — design, proposta, test plan e failure analysis Liara.
- [Second Brain — indice dei sottosistemi](SECOND_BRAIN/README.md) — navigazione tra architettura generale e specifiche subordinate.
- [RAG Engine — architettura e specifica progettuale](SECOND_BRAIN/RAG/ARCHITECTURE.md) — specifica corrente proposta del sottosistema RAG.
- [Baseline RAG del 26 novembre](RAG_ARCHITECTURE_DECISION_2026-11-26.md) — proposta storica conservata per provenienza e superata dalla specifica corrente.
- [GOOSE_MARKDOWN_RENDERER_DESIGN_2026-11-25.md](GOOSE_MARKDOWN_RENDERER_DESIGN_2026-11-25.md) — design renderer Markdown Goose.

## Sviluppo e deployment

- [development/DEVELOPMENT_WORKFLOW.md](development/DEVELOPMENT_WORKFLOW.md) — workflow di sviluppo.
- [development/README.md](development/README.md) — ambito della directory di sviluppo.
- [architecture/README.md](architecture/README.md) e [decisions/README.md](decisions/README.md) — directory predisposte, non repository di documenti già migrati.
- [deployment/TERMUX_DEPLOYMENT_DESIGN.md](deployment/TERMUX_DEPLOYMENT_DESIGN.md) — design deployment Termux.
- [deployment/README.md](deployment/README.md) — ambito della directory deployment.
- [TERMUX_BASELINE.md](TERMUX_BASELINE.md) — baseline storica Termux.
- [ROUTER_PATCH_HISTORY.md](ROUTER_PATCH_HISTORY.md) — cronologia patch router.
- [ROUTER_RECONSTRUCTION.md](ROUTER_RECONSTRUCTION.md) — ricostruzione congelata del router storico.
- [EXPERIMENTS.md](EXPERIMENTS.md) — esperimenti e risultati.

## Audit e snapshot datati

Gli audit sono fotografie con data e perimetro dichiarati. Non vanno trattati come inventari live; quando uno snapshot è superato, la sua sezione di stato deve indicarlo esplicitamente.

- [REPOSITORY_DOCUMENTATION_COVERAGE_AUDIT_2026-11-27.md](REPOSITORY_DOCUMENTATION_COVERAGE_AUDIT_2026-11-27.md) — esito della migrazione documentale e mappa fonte-destinazione.
- [KNOWLEDGE_BASE_AUDIT_2026-11-27.md](KNOWLEDGE_BASE_AUDIT_2026-11-27.md) — convergenza documentale, fonti e distinzione dal lavoro tecnico.
- [CHAT_EXPORT_AUDIT_2026-11-27.md](CHAT_EXPORT_AUDIT_2026-11-27.md) — integrità e copertura dell'export chat.
- [CHAT_CHRONOLOGY_AUDIT_2026-11-27.md](CHAT_CHRONOLOGY_AUDIT_2026-11-27.md) — cronologia e tracciabilità delle decisioni.
- [TERMUX_EXPORT_V3_AUDIT_2026-11-27.md](TERMUX_EXPORT_V3_AUDIT_2026-11-27.md) — provenienza e integrità export Termux.
- [TERMUX_GIT_AND_ISOLATION_PREFLIGHT_2026-11-28.md](TERMUX_GIT_AND_ISOLATION_PREFLIGHT_2026-11-28.md) — checkout Git assente nella home, accesso GitHub CLI e inventario preliminare strumenti di isolamento.
- [PII_PIPELINE_AUDIT_2026-11-27.md](PII_PIPELINE_AUDIT_2026-11-27.md) — audit privacy e pre-egress.
- [MODEL_INVENTORY_AUDIT_2026-11-27.md](MODEL_INVENTORY_AUDIT_2026-11-27.md) — inventario probatorio modelli.
- [ROUTER_AUDIT_2026-11-26.md](ROUTER_AUDIT_2026-11-26.md) — audit sorgente router.
- [AGENDA_REVIEW.md](AGENDA_REVIEW.md), [ROUTER_REVIEW.md](ROUTER_REVIEW.md) — review statiche dei componenti.

## Collaborazione ChatGPT e doppio repository

- [CHATGPT_SYSTEM_PROMPT_DUAL_REPOSITORY_2026-12-12.md](CHATGPT_SYSTEM_PROMPT_DUAL_REPOSITORY_2026-12-12.md) — prompt storico del 12 dicembre; le istruzioni correnti sono in `CHATGPT_SYSTEM_PROMPT.md` e `CHATGPT_PROJECT_INSTRUCTIONS.md`.

## Decisioni e roadmap

- [THREAT_MODEL.md](THREAT_MODEL.md) — modello di rischio orientato alla prevenzione degli errori, contenimento, autorizzazioni e percorso verso l'indipendenza dal trasporto GitHub.
- [DECISIONS.md](DECISIONS.md) è il registro delle decisioni approvate.
- [ROADMAP.md](ROADMAP.md) è la fonte canonica delle priorità operative correnti. [EXECUTION_ROADMAP_2026-11-27.md](EXECUTION_ROADMAP_2026-11-27.md) è una baseline storica e non prevale sul piano operativo attuale.

## Registri e inventari

- [SOURCE_REGISTER.md](SOURCE_REGISTER.md) — registro narrativo delle fonti e delle loro destinazioni.
- [SOURCE_INVENTORY.md](SOURCE_INVENTORY.md) — inventario operativo di sorgenti e artefatti.
- [CODE_MIGRATION_INVENTORY_2026-11-28.md](CODE_MIGRATION_INVENTORY_2026-11-28.md) — stato per componente: migrazione sorgente, integrazione, nuova implementazione, dipendenze esterne e runtime.
- [documentation_catalog.json](documentation_catalog.json) — 125 record; struttura e copertura manifest/catalog sono validate dalla CI. 113 record attendono una review sostanziale; gli altri 12 sono distinti in 2 revisionati, 4 scritti/riconciliati e 6 distillati. Nessun record è privo di classificazione nominale.
- [manifest.json](manifest.json) — manifest machine-readable; i riferimenti esterni non implicano che gli originali siano versionati.
- [MODELS.md](MODELS.md), [MODEL_SOURCES.md](MODEL_SOURCES.md), [DEPENDENCIES.md](DEPENDENCIES.md), [PORTS.md](PORTS.md) — registri specifici di dominio.

## Stato e affidabilità

Le etichette `[CONFERMATO - TEST]`, `[DICHIARATO - DATA]`, `[DECISIONE]`, `[PROPOSTA]`, `[ESPERIMENTO]`, `[DA VERIFICARE]` e `[SUPERATO]` mantengono il significato definito nel [README principale](../README.md).

La completezza documentale, la migrazione del codice, l'implementazione e la verifica runtime sono stati distinti. La pulizia è un workstream continuativo insieme all'hardening; il relativo piano e i criteri sono in `REPOSITORY_HYGIENE_PLAN.md`. Un audit documentale completo non dimostra che servizi o modelli siano installati o attivi. Per lo stato sintetico consultare `manifest.json`; per le priorità tecniche correnti consultare `ROADMAP.md`.
