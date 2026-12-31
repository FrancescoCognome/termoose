# Indice della documentazione Segretar IA

Questo indice è il punto di ingresso per la documentazione mantenuta in `docs/`. Il nome corrente del progetto è Segretar IA (forma breve: Segretar); Termoose è il nome precedente. L'inventario M1 del perimetro GitHub e M2 documentale sono completati. Lo slug `termoose` e gli identificatori tecnici restano invariati fino ai rispettivi gate. I percorsi sono relativi alla root del repository.

## Identità e transizione

- [Piano di transizione a Segretar IA](SEGRETAR_IA_MIGRATION_PLAN.md) — identità corrente adottata nei documenti; M1 e M2 completati; slug e identificatori tecnici restano separati.
- [Inventario M1 — repository e riferimenti](archive/SEGRETAR_IA_REPOSITORY_INVENTORY_2026-12-19.md) — snapshot GitHub del 19 dicembre 2026 (180 branch e 108 PR aperte in quella rilevazione), occorrenze e raccomandazione di riorganizzazione in-place; non è un inventario live.

## Fonti canoniche per responsabilità

| Dominio | Fonte canonica | Responsabilità |
|---|---|---|
| Visione e architettura | [VISION.md](VISION.md), [ARCHITECTURE.md](ARCHITECTURE.md), [STRATEGIC_GRILLING_SYNTHESIS.md](STRATEGIC_GRILLING_SYNTHESIS.md), [REPOSITORY_STRUCTURE.md](REPOSITORY_STRUCTURE.md) | Scopo, requisiti strategici, componenti, confini modulari e struttura target |
| Decisioni | [DECISIONS.md](DECISIONS.md) | Registro delle decisioni adottate; le proposte non approvate restano nei documenti di design |
| Piano di lavoro | [ROADMAP.md](ROADMAP.md) | Priorità operative correnti e gate del ciclo GitHub–Termux–GitHub |
| Migrazione identità | [SEGRETAR_IA_MIGRATION_PLAN.md](SEGRETAR_IA_MIGRATION_PLAN.md), [archive/SEGRETAR_IA_REPOSITORY_INVENTORY_2026-12-19.md](archive/SEGRETAR_IA_REPOSITORY_INVENTORY_2026-12-19.md) | Identità corrente, piano di transizione e snapshot GitHub del 19 dicembre 2026 (non live) |
| Pulizia repository | [REPOSITORY_HYGIENE_PLAN.md](REPOSITORY_HYGIENE_PLAN.md) | Piano incrementale di classificazione, consolidamento, privacy e manutenzione |
| Contratti | [CONTRACTS.md](CONTRACTS.md) e `packages/contracts/v1/` | Schemi versionati; restano proposte finché producer e consumer indipendenti non li validano |
| Fonti e provenienza | [SOURCE_REGISTER.md](SOURCE_REGISTER.md), [SOURCE_INVENTORY.md](SOURCE_INVENTORY.md), [manifest.json](manifest.json) | Fonti, hash, destinazioni, file locali e provenienza esterna |


## Istruzioni dell'assistente

- [CHATGPT_SYSTEM_PROMPT.md](CHATGPT_SYSTEM_PROMPT.md) — system prompt canonico esteso: bridge GitHub ↔ Termux, hardening e pulizia del repository come priorità coordinate; Goose differito.
- [CHATGPT_PROJECT_INSTRUCTIONS.md](CHATGPT_PROJECT_INSTRUCTIONS.md) — versione compatta per le istruzioni del progetto ChatGPT.

## Architettura e sistemi

- [TAB — documentazione operativa corrente](TAB/README.md) — indice delle schede canoniche su bridge, auditor, sicurezza e Android companion; gli snapshot estesi restano fonti storiche.
- [TAB bridge GitHub–Termux](TAB/BRIDGE.md) · [Auditor read-only](TAB/AUDITOR.md) · [Modello di sicurezza](TAB/SECURITY.md) · [Android companion](TAB/ANDROID_COMPANION.md).
- [Evidenza del ciclo receipt #370 — 31 dicembre 2026](archive/E2E_RECEIPT_RECONCILIATION_2026-12-31.md) — prova live GET-only e riconciliazione locale, senza attivazione del dispatch.
- [TAB execution bridge specification](TAB_EXECUTION_BRIDGE_SPEC.md) — contratto minimale GitHub–Termux, identità SHA, registry e LocalPolicy; proposta, non autorizzazione runtime.
- [Design TAB del primo cluster](TAB/FIRST_CLUSTER_DESIGN.md) — proposta PR-pinned aggiornata dopo #228/#230/#232: stage locali e receipt read-back presenti ma non dispatchable (prepare crea workspace privata bounded; audit usa una fixture sintetica temporanea); consumer locale e grant persistente integrati dalla PR #246; dispatcher e polling non implementati. [Protocollo grant](TAB/GRANT_PROTOCOL.md), [trasporto receipt](TAB/RECEIPT_TRANSPORT.md) e [read-back GET-only](TAB/RECEIPT_READBACK.md) descrivono i confini.
- [Piano di pulizia del repository](REPOSITORY_HYGIENE_PLAN.md) — tranche H0–H5 e criteri di completamento.

- [TAB coordination protocol](../coordination/README.md) — documentazione del protocollo inbox/claim legacy; il percorso corrente usa PR draft e SHA esatto.
- [TAB worker](../coordination/worker/README.md) — verifier PR-driven, auditor trusted, profili fissi e publisher report; componenti inbox/Goose precedenti sono legacy e inattivi.
- [TAB V1-E policy e planning](../coordination/worker/ORCHESTRATOR_V1E.md) — tranche storica dell'orchestratore inbox; policy e scope sono riferimenti riutilizzabili previa review.

- [ARCHITECTURE.md](ARCHITECTURE.md) — architettura complessiva.
- [STRATEGIC_GRILLING_SYNTHESIS.md](STRATEGIC_GRILLING_SYNTHESIS.md) — sintesi canonica delle decisioni, dei requisiti e delle questioni aperte emerse dal grilling.
- [Audit egress e privacy del router](archive/ROUTER_EGRESS_PRIVACY_AUDIT_2026-12-28.md) — payload remoto, logging e gap Rizzo-PII.
- [MERCURY_AGENT.md](MERCURY_AGENT.md) — agente personale complementare a Goose, con memoria propria e canali soggetti a gate separati.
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
- [HarnessMM](SECOND_BRAIN/AGENT_INTELLIGENCE/HARNESSMM/ARCHITECTURE.md) — architettura proposta e integrazione futura con Goose e Mercury.
- [TermSearch — dipendenza esterna indipendente](TERMSEARCH.md) — architettura upstream verificata, provider, fetch/crawling, SSRF, AI, dossier e limiti d'integrazione.
- [LANGUAGE.md](LANGUAGE.md) — policy linguistica.
- [PROMPT_ENGINEERING.md](PROMPT_ENGINEERING.md) — prompt.
- [MODELS.md](MODELS.md) e [MODEL_SOURCES.md](MODEL_SOURCES.md) — catalogo e provenienza dei modelli.
- [DEPENDENCIES.md](DEPENDENCIES.md) — dipendenze esterne e relativi stati.
- [LANGUAGETOOL.md](LANGUAGETOOL.md) — valutazione e piano documentale LanguageTool.
- [Liara — compatibilità e proposta di runtime](LIARA.md) — diagnosi storica, architettura adapter, gate di sicurezza e piano di test; nessuna integrazione runtime attiva.
- [RAG Engine — architettura e specifica progettuale](SECOND_BRAIN/RAG/ARCHITECTURE.md) — specifica corrente proposta del sottosistema RAG.

## Sviluppo e deployment

- [development/DEVELOPMENT_WORKFLOW.md](development/DEVELOPMENT_WORKFLOW.md) — workflow di sviluppo.
- [deployment/TERMUX_DEPLOYMENT_DESIGN.md](deployment/TERMUX_DEPLOYMENT_DESIGN.md) — design deployment Termux.
- [EXPERIMENTS.md](EXPERIMENTS.md) — esperimenti e risultati.



## Decisioni e roadmap

- [THREAT_MODEL.md](THREAT_MODEL.md) — modello di rischio orientato alla prevenzione degli errori, contenimento, autorizzazioni e percorso verso l'indipendenza dal trasporto GitHub.
- [DECISIONS.md](DECISIONS.md) è il registro delle decisioni approvate.

## Registri e inventari

- [SOURCE_REGISTER.md](SOURCE_REGISTER.md) — registro narrativo delle fonti e delle loro destinazioni.
- [SOURCE_INVENTORY.md](SOURCE_INVENTORY.md) — inventario operativo di sorgenti e artefatti.
- [documentation_catalog.json](documentation_catalog.json) — registro machine-readable della documentazione; manifest e catalogo sono validati dalla CI. I conteggi di copertura sono mantenuti nel catalogo e verificati dal validatore; non duplicarli manualmente in questo indice. Distingue classificazione nominale, review sostanziale dei contenuti e distillazione; per i conteggi correnti consultare i campi e la sezione `coverage`.
- [manifest.json](manifest.json) — manifest machine-readable; i riferimenti esterni non implicano che gli originali siano versionati.
- [MODELS.md](MODELS.md), [MODEL_SOURCES.md](MODEL_SOURCES.md), [DEPENDENCIES.md](DEPENDENCIES.md), [PORTS.md](PORTS.md) — registri specifici di dominio.

## Stato e affidabilità

Le etichette `[CONFERMATO - TEST]`, `[DICHIARATO - DATA]`, `[DECISIONE]`, `[PROPOSTA]`, `[ESPERIMENTO]`, `[DA VERIFICARE]` e `[SUPERATO]` mantengono il significato definito nel [README principale](../README.md).

La completezza documentale, la migrazione del codice, l'implementazione e la verifica runtime sono stati distinti. La pulizia è un workstream continuativo insieme all'hardening; il relativo piano e i criteri sono in `REPOSITORY_HYGIENE_PLAN.md`. Un audit documentale completo non dimostra che servizi o modelli siano installati o attivi. Per lo stato sintetico consultare `manifest.json`; per le priorità tecniche correnti consultare `ROADMAP.md`.
