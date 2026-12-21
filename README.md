# Segretar IA

**Personal agentic ecosystem for Android and Termux**

Segretar IA, formerly Termoose, is a personal ecosystem coordinating agents, local and remote models, deterministic tools, specialized services and an evolving knowledge system. It is developed first for its author's needs and hardware; Android/Termux is the current primary environment.

> **Project identity:** Segretar IA (short form: Segretar) is the current identity of the project; Termoose is its former name. The GitHub repository slug `FrancescoCognome/termoose` and established technical identifiers remain unchanged during the staged transition. See [the migration plan](docs/SEGRETAR_IA_MIGRATION_PLAN.md). No package, API, path, service or runtime rename is implied.
>
> **Repository status reconciled: 19 December 2026.** `main` includes the approved-smoke implementation from PR #172. Draft PR #181 is the consolidation candidate for #174 + #179: it includes local lock/marker, credential preflight, publisher API allowlist, reconciliation of ambiguous label mutations and durable reservation-directory creation. Its current head `254a1a8fde926075dce95094d4c8111d4f9f9341` passed Linux/offline CI ([run #50479368968](https://github.com/FrancescoCognome/termoose/actions/runs/50479368968), repository validation and offline router/TAB regression suites). The latest successful Codex review was on an earlier head (`c67454b7f0f55148d83bd586bbd2cfc8027ee862`); the review requested on the current head could not complete because of the review usage limit. The separate security review remains pending. PRs #174 and #179 remain open as source PRs and must not be merged separately while #181 is reviewed. This repository is not a live inventory of the phone: runtime details, ports, paths, installed models and provider configuration must be checked before operational changes.

## Project scope

The project is organized around three capabilities:

1. **Personal organization:** calendar, tasks and time planning, including Android calendar and Mindwtr integration.
2. **Agentic execution:** code, shell operations and device automation through explicitly authorized tools.
3. **Knowledge:** acquisition, organization, retrieval and gradual evolution of technical and, later, personal knowledge.

Cross-cutting services include routing, privacy/PII protection, mathematics, translation, web search, memory and model supervision.

## Current framing

- **Priorities: the supervised GitHub → Termux → GitHub bridge, prevention of operational errors and repository hygiene.** GitHub is the coordination/traceability channel; TAB is designed to provide a deterministic local dispatcher, but the general dispatcher is not yet verified as an operational end-to-end capability.
- The first alpha uses a dedicated draft PR as the work envelope. TAB must fetch the exact approved SHA and invoke only locally allowlisted operation IDs/profiles. The code being tested or built is the code published at that SHA; the PR cannot provide arbitrary shell commands, argv, scripts or paths.
- Results and redacted receipts must be tied to the exact executed SHA. A narrow manual round-trip has been demonstrated by the approved fixed-byte smoke associated with PR #173 (Android/Termux execution and GitHub receipt, status passed). This does not demonstrate arbitrary PR-code execution, a general dispatcher, polling, persistent authorization or OS isolation.
- **Goose is optional and deferred** for this workflow. The legacy Goose executor remains separate and hard-disabled; it is not required for audit, test, build or the bridge's first end-to-end cycle.
- The Android companion/RunCommand bridge is a separate fixed-purpose adapter, not the GitHub–Termux execution bridge.
- Local and remote models are selected according to task, quality, latency and resource constraints.
- Deterministic scripts and checks should perform and verify repeatable operations.
- **TermSearch is an independent external dependency of Segretar IA (formerly Termoose)**, with its own repository, codebase and development lifecycle ([DioNanos/termsearch](https://github.com/DioNanos/termsearch)). It handles hybrid web-search aggregation and evidence-preserving synthesis; it is not the Goose execution router.
- **The Kai assistant/interface is not implemented.** The historical Goose router and custom provider are named `kai_router`; their maintained replacement is being developed under `apps/router/`. Do not infer that a separate Kai assistant or Kai ↔ Termux interface exists.
- The architecture documents describe a mixture of tested components, decisions and target capabilities. Each document labels uncertainty and historical status. The HarnessMM/Agent Intelligence proposal and the proposal to evaluate Segretar IA as a future identity are documented in draft PRs #191 and #192; neither implies runtime integration, installation, repository renaming or device changes.

## Documentation

Start with the [central documentation index](docs/README.md), which defines canonical ownership and organizes the domain references below.

The curated baseline is in [docs/](docs/):

- [Current execution roadmap](docs/ROADMAP.md) — bridge, error containment, repository hygiene and acceptance gates
- [Threat model](docs/THREAT_MODEL.md) — prevention of operational errors, containment, authorization levels and residual risks
- [Repository audit — 15 December](docs/REPOSITORY_AUDIT_2026-12-15.md) — dated snapshot of GitHub structure, PR stack, code boundaries and cleanup findings
- [Repository hygiene plan](docs/REPOSITORY_HYGIENE_PLAN.md) — staged cleanup, archival and privacy controls
- [Segretar IA migration plan](docs/SEGRETAR_IA_MIGRATION_PLAN.md) and [M1 repository inventory](docs/SEGRETAR_IA_REPOSITORY_INVENTORY_2026-12-19.md) — future identity, live GitHub inventory and in-place reorganization recommendation
- [Historical execution roadmap — 27 November](docs/EXECUTION_ROADMAP_2026-11-27.md) — preserved baseline and historical workstream plan
- [Termux lean export v3 audit — 27 November](docs/TERMUX_EXPORT_V3_AUDIT_2026-11-27.md) — source integrity, router/Agenda provenance, PII source acquisition and TermSearch working tree
- [Knowledge-base convergence audit — 27 November](docs/KNOWLEDGE_BASE_AUDIT_2026-11-27.md) — updated source coverage, provenance, conflicts and remaining gaps
- [Repository documentation coverage audit — 27 November](docs/REPOSITORY_DOCUMENTATION_COVERAGE_AUDIT_2026-11-27.md) — source-to-canonical-document mapping and criteria for declaring the migration complete
- [Chat chronology and decision traceability — 27 November](docs/CHAT_CHRONOLOGY_AUDIT_2026-11-27.md) — dated user decisions, confirmed tests, superseded proposals and reconciliation gaps
- [Rizzo-PII egress pipeline audit — 27 November](docs/PII_PIPELINE_AUDIT_2026-11-27.md) — accepted Python-service decision, non-integration evidence and required security gates
- [Model inventory audit — 27 November](docs/MODEL_INVENTORY_AUDIT_2026-11-27.md) — evidence-backed model roles, tests, launcher discrepancies and unresolved hashes
- [Vision](docs/VISION.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Repository structure and development boundaries](docs/REPOSITORY_STRUCTURE.md)
- [Versioned cross-runtime contracts](docs/CONTRACTS.md)
- [Source inventory and migration gates](docs/SOURCE_INVENTORY.md)
- [Development workflow](docs/development/DEVELOPMENT_WORKFLOW.md)
- [Termux deployment design](docs/deployment/TERMUX_DEPLOYMENT_DESIGN.md)
- [Routing and Decision Engine](docs/ROUTING.md)
- [Router patch history](docs/ROUTER_PATCH_HISTORY.md)
- [Frozen last-tested router reconstruction](docs/ROUTER_RECONSTRUCTION.md)
- [Live router source audit — 26 November](docs/ROUTER_AUDIT_2026-11-26.md)
- [Goose ↔ Kai Router integration](docs/GOOSE_ROUTER_INTEGRATION.md)
- [Router application and policy core](apps/router/README.md)
- [Router offline regression tests](tests/router/README.md)
- [Confirmed Termux baseline](docs/TERMUX_BASELINE.md)
- [Router v4 static review](docs/ROUTER_REVIEW.md)
- [Reconstruction status and open gaps](docs/RECONSTRUCTION_STATUS.md)
- [Model catalogue and launch settings](docs/MODELS.md)
- [Model source register](docs/MODEL_SOURCES.md)
- [config/models.yaml](config/models.yaml) — machine-readable model/runtime inventory
- [deps/external-projects.yaml](deps/external-projects.yaml) — machine-readable external dependency register
- [External dependency inventory](docs/DEPENDENCIES.md) — roles, status and provenance
- [scripts/](scripts/README.md) and [archive/recovered-2026-11-22/](archive/recovered-2026-11-22/README.md) — code layout and recovered historical snapshots
- [Agentic system and Goose](docs/AGENTIC_SYSTEM.md)
- [Mercury Agent](docs/MERCURY_AGENT.md) — agente personale complementare a Goose; adozione documentale, non installato né attivato.
- [TAB ChatGPT → GitHub → Termux execution loop](docs/TAB_CHATGPT_GITHUB_TERMUX_EXECUTION_LOOP_2026-12-11.md) — PR draft as work envelope, exact SHA, trusted local dispatcher and Goose deferred.
- [Hybrid ChatGPT ↔ Termoose ↔ Termux architecture](docs/CHATGPT_TERMOose_TERMUX_HYBRID_2026-12-12.md) — explicit execution bridge, two distinct bridges, capabilities and gates.
- [Canonical assistant system prompt](docs/CHATGPT_SYSTEM_PROMPT.md) and [short project instructions](docs/CHATGPT_PROJECT_INSTRUCTIONS.md) — current operational rules.
- [Termoose Agent Bridge (TAB)](docs/TERMOOSE_AGENT_BRIDGE_DESIGN.md) — design iniziale Goose/inbox, mantenuto come storico; non è il percorso operativo del primo alpha.
- [TAB integration readiness](docs/TAB_INTEGRATION_READINESS.md) — snapshot datato della linea auditor/verifier; non sostituisce lo stato live delle PR né la roadmap corrente.
- [TAB Read-Only Auditor roadmap](docs/TAB_READ_ONLY_AUDITOR_ROADMAP_2026-12-10.md) — percorso R0–R6; bundle R3.5.4 installato in directory versionata su Termux, doctor/self-test audit-only superati, versione inattiva; audit di un checkout reale ancora da autorizzare.
- [TAB GitHub credential setup](docs/TAB_GITHUB_PAT_SETUP_2026-12-11.md) — PAT fine-grained least-privilege e bootstrap locale; nessun token nel repository o in chat.
- [Goose come esecutore locale su Termux](docs/GOOSE_TERMUX_EXECUTOR_ARCHITECTURE.md) — ruolo operativo, audit, accesso per capacità e gate di sicurezza.
- [Liara-inspired integration proposals](docs/LIARA_INTEGRATION_PROPOSAL.md) — tool runtime, Android/Mindwtr, filesystem, memory, MCP, email, RAG and vision (STT/TTS excluded)
- [Liara theoretical design](docs/LIARA_THEORETICAL_DESIGN.md)
- [Liara test plan](docs/LIARA_TEST_PLAN.md) — staged protocol, semantic-integrity, safety and Termux benchmark plan; not an execution report
- [Agenda, Android calendar and Mindwtr](docs/AGENDA.md)
- [Agenda adapter static review](docs/AGENDA_REVIEW.md)
- [Knowledge base](docs/KNOWLEDGE_BASE.md)
- [Second Brain architecture](docs/SECOND_BRAIN_ARCHITECTURE.md) — proposed ICM-based architecture for the overall knowledge system.
- [RAG Engine architecture](docs/SECOND_BRAIN/RAG/ARCHITECTURE.md) — proposed technical specification of the RAG subsystem.
- [Agent Intelligence and HarnessMM](docs/SECOND_BRAIN/AGENT_INTELLIGENCE/README.md) — proposed agentic decision-reuse capability, separate from KB/RAG.
- [TermSearch — dipendenza esterna indipendente](docs/TERMSEARCH.md) — schede canoniche per architettura, provider, crawling, scraping, estrazione, AI, sicurezza e benchmark.
- [Notex — integrazione Termux](docs/NOTEX_TERMUX_INTEGRATION_DESIGN.md) — architettura approvata, pilot gated e confini dell'adapter.
- [Team Agricolo](docs/TEAM_AGRICOLO.md) — proposta del dominio specialistico agricolo.
- [WEB_SEARCH.md](docs/WEB_SEARCH.md) e [benchmark 28 novembre](docs/WEB_SEARCH_BENCHMARKS_2026-11.md) — fonti storiche conservate per provenienza.
- [Language policy](docs/LANGUAGE.md)
- [Prompt engineering](docs/PROMPT_ENGINEERING.md)
- [Conversation Manager and Council](docs/CONVERSATION_AND_COUNCIL.md)
- [Infrastructure](docs/INFRASTRUCTURE.md)
- [Local port registry](docs/PORTS.md) — assigned, experimental, proposed and unassigned local endpoints
- [Decisions](docs/DECISIONS.md)
- [Roadmap](docs/ROADMAP.md)
- [Experiments](docs/EXPERIMENTS.md)
- [Source register](docs/SOURCE_REGISTER.md)
- [Documentation and source manifest](docs/manifest.json) — canonical documents, local configuration/code and external source references

Contributor guidance: [CONTRIBUTING.md](CONTRIBUTING.md). Pull requests use the repository template under `.github/`.

## Reliability labels

- **[CONFERMATO - TEST]** — explicitly successful test, with its date/context.
- **[DICHIARATO - DATA]** — status reported at a stated date, not verified now.
- **[DECISIONE]** — agreed architectural choice.
- **[PROPOSTA]** — candidate, not adopted.
- **[ESPERIMENTO]** — hypothesis or benchmark to repeat/evaluate.
- **[DA VERIFICARE]** — operational detail that may have changed or has conflicting evidence.
- **[SUPERATO]** — historical information retained to explain evolution.

Do not infer that a service is running because an old note lists a port, or that a feature is operational because it appears in the target architecture.

## Operating rules

1. Read this README, docs/ROADMAP.md, docs/DECISIONS.md and task-specific documents before work.
2. Inspect the live Termux environment before relying on historical paths, ports, processes or model state.
3. Separate audit, proposal, modification and verification.
4. Make one scoped change at a time.
5. Keep backups and a rollback path for runtime configuration and personal data.
6. Update documentation and experiment records only after results are verified.
7. For terminal work, provide one copy/paste-ready command block at a time and inspect its output before proceeding.

## Repository hygiene and privacy

Repository cleanup is a continuing workstream alongside hardening; see [the staged hygiene plan](docs/REPOSITORY_HYGIENE_PLAN.md). Commit source code, scripts, prompts, schemas, synthetic examples and curated documentation. Do **not** commit model weights (GGUF), API keys, credentials, personal databases, Mindwtr snapshots, calendar/task exports, private logs, device-specific runtime configuration or backups. See .gitignore. Historical evidence should be archived deliberately, not deleted in bulk.

## Near-term starting point

The immediate engineering priorities are the supervised TAB execution bridge, prevention and containment of operational errors, and repository hygiene. The approved fixed-byte smoke path has a narrow Termux/Android-to-GitHub receipt proof (PR #173); it does not certify arbitrary PR-code execution or a general execution loop. PR #181 is the current consolidation candidate for the mock/offline CLI/publisher lifecycle; its CI is not a Termux test and does not prove the publisher PAT's repository-wide `Issues: write` scope has been provisioned or verified. Artifact upload, general polling/dispatch, persistent authorization and OS-level isolation remain separate gates.

The maintained router under `apps/router/` now has an HTTP application composition root, request-level dispatcher, d1 classifier client, local/Groq provider transports, fail-closed tool policies, bounded request/response handling, an owned-process supervisor and Bearer authentication on its public API. The `python -m apps.router` entrypoint accepts the token through `KAI_ROUTER_KEY`; a matching Goose custom-provider example is in `config/providers/kai_router.example.json`. CI includes unit tests and loopback end-to-end HTTP authentication tests. The 26 November launcher capture has now been translated into configuration-only ProcessSpecs for Agenda (8090) and Coding (8086) in `apps/router/termux_specs.py`. Chat (upstream 8097 + proxy 8087) and the d1 classifier (8083) are intentionally not specified yet because their multi-process/independent lifecycle needs explicit modelling. No Termux deployment or runtime change has occurred. The new entrypoint is not yet a drop-in replacement for the historical `~/kai-ecosystem/scripts/router.py`; live backend, cloud-secret and PII integration must be audited before migration.

## Recent documentation reconciliation

- [OpenAI project chat export audit (58/59 nello ZIP; 59/59 testuali)](docs/CHAT_EXPORT_AUDIT_2026-11-27.md)
- [Knowledge-base convergence audit — 27 Nov](docs/KNOWLEDGE_BASE_AUDIT_2026-11-27.md)
- [Chronology and decision trace](docs/CHAT_CHRONOLOGY_AUDIT_2026-11-27.md)
- [Rizzo-PII pipeline audit](docs/PII_PIPELINE_AUDIT_2026-11-27.md)
- [Historical local-first RAG proposal — superseded](docs/RAG_ARCHITECTURE_DECISION_2026-11-26.md) — retained for provenance; current specification is under docs/SECOND_BRAIN/RAG/.
- [Model Likes and reranker candidates](docs/MODEL_CANDIDATES_AND_LIKES_2026-11-26.md)
- [Goose Markdown renderer design](docs/GOOSE_MARKDOWN_RENDERER_DESIGN_2026-11-25.md)
- [Local port registry](docs/PORTS.md)

## Repository direction

The `termoose` repository remains the source of truth for code developed directly for Segretar IA during the transition. External projects such as Goose and TermSearch remain separate dependencies and are integrated through adapters. The target modular-monolith layout and migration rules are defined in [docs/REPOSITORY_STRUCTURE.md](docs/REPOSITORY_STRUCTURE.md); the initial directory skeleton does not imply that archived components have been promoted. Contract schemas in [docs/CONTRACTS.md](docs/CONTRACTS.md) are proposals until real adapters and independent consumers validate them.

GitHub is the initial remote. The repository should remain portable to a future Gitea/Forgejo instance; avoid GitHub-only assumptions in project structure and documentation unless a feature explicitly requires them.
