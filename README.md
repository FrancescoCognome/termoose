# Segretar IA

**Personal agentic ecosystem for Android and Termux**

Segretar IA, formerly Termoose, is a personal ecosystem coordinating agents, local and remote models, deterministic tools, specialized services and an evolving knowledge system. It is developed first for its author's needs and hardware; Android/Termux is the current primary environment.

> **Project identity:** Segretar IA (short form: Segretar) is the current identity of the project; Termoose is its former name. The GitHub repository slug `FrancescoCognome/termoose` and established technical identifiers remain unchanged during the staged transition. See [the migration plan](docs/SEGRETAR_IA_MIGRATION_PLAN.md). No package, API, path, service or runtime rename is implied.
>
> **Repository coordination:** GitHub is the source of truth for branch, pull-request, review and CI status; consult the live repository rather than relying on status snapshots in this README. This document describes project scope and architecture, not a live inventory of the device. Runtime details, ports, paths, installed models and provider configuration must be checked before operational changes.

## Project scope

The project is organized around three capabilities:

1. **Personal organization:** calendar, tasks and time planning, including Android calendar and Mindwtr integration.
2. **Agentic execution:** code, shell operations and device automation through explicitly authorized tools.
3. **Knowledge:** acquisition, organization, retrieval and gradual evolution of technical and, later, personal knowledge.

Cross-cutting services include routing, privacy/PII protection, mathematics, translation, web search, memory and model supervision.

## Current framing

- **Priorities: the supervised GitHub → Termux → GitHub bridge, prevention of operational errors and repository hygiene.** GitHub is the coordination/traceability channel; TAB is designed to provide a deterministic local dispatcher, but the general dispatcher is not yet verified as an operational end-to-end capability.
- The first alpha uses a dedicated draft PR as the work envelope. TAB must fetch the exact approved SHA and invoke only locally allowlisted operation IDs/profiles. The code being tested or built is the code published at that SHA; the PR cannot provide arbitrary shell commands, argv, scripts or paths.
- Results and redacted receipts must be tied to the exact executed SHA. Manual fixed-byte smoke evidence includes PR #173, PR #203 and the post-rotation B2 run on PR #209 (23 December 2026); the #209 receipt was read back from GitHub and the PR was closed without merge. This remains a narrow proof for the approved blob only, not arbitrary PR-code execution, a general dispatcher, polling or OS isolation. The first cluster now has a session-bound local grant and a separate receipt-only publisher implementation. Three separately authorized manual Termux V1-A + V1-B proofs were completed on 28 December: fixture PR #311 (audit `findings`, 3/9), documentation-only PR #323 (audit `findings`, 5/9) and auditor-profile PR #329 (audit `findings`, 5/9). Each invocation used its own one-shot authorization, one publisher-token read and one comment POST; all three initially missing read-backs were later reconciled with GET-only without retry. The #323 receipt is self-reported and the PR is not a product-code task; the #329 receipt is self-reported and the PR is merged; its audit result remains findings (5/9), while R3.5.6 is PREPARED but not installed. PR #334 is merged with anonymous one-shot discovery, whose Termux runtime verification remains open. All three authorizations are consumed; the publisher remains default-disabled and all operation IDs remain non-dispatchable. No further PAT use is authorized.
- **Goose is optional and deferred** for this workflow. The legacy Goose executor remains separate and hard-disabled; it is not required for audit, test, build or the bridge's first end-to-end cycle.
- The Android companion/RunCommand bridge is a separate fixed-purpose adapter, not the GitHub–Termux execution bridge.
- Local and remote models are selected according to task, quality, latency and resource constraints.
- Deterministic scripts and checks should perform and verify repeatable operations.
- **TermSearch is an independent external dependency of Segretar IA (formerly Termoose)**, with its own repository, codebase and development lifecycle ([DioNanos/termsearch](https://github.com/DioNanos/termsearch)). It handles hybrid web-search aggregation and evidence-preserving synthesis; it is not the Goose execution router.

- The architecture documents describe a mixture of tested components, decisions and target capabilities. Each document labels uncertainty and historical status. Segretar IA is the current project identity; Termoose is the former name. This is a documentation/identity transition only: it does not rename the repository or imply runtime integration, installation or device changes.

## Documentation

Start with the [central documentation index](docs/README.md), which defines canonical ownership and organizes the domain references below.

The curated baseline is in [docs/](docs/):

- [Current execution roadmap](docs/ROADMAP.md) — bridge, error containment, repository hygiene and acceptance gates
- [Threat model](docs/THREAT_MODEL.md) — prevention of operational errors, containment, authorization levels and residual risks
- [Repository hygiene plan](docs/REPOSITORY_HYGIENE_PLAN.md) — staged cleanup, archival and privacy controls
- [Segretar IA migration plan](docs/SEGRETAR_IA_MIGRATION_PLAN.md) and [M1 repository inventory](docs/archive/SEGRETAR_IA_REPOSITORY_INVENTORY_2026-12-19.md) — current identity transition and in-place reorganization recommendation; the inventory is a 19 December snapshot, not live status.
- [Vision](docs/VISION.md)\n- [Sintesi strategica del grilling](docs/STRATEGIC_GRILLING_SYNTHESIS_2026-12-31.md) — requisiti concordati, principi trasversali e questioni ancora aperte.
- [Architecture](docs/ARCHITECTURE.md)
- [Repository structure and development boundaries](docs/REPOSITORY_STRUCTURE.md)
- [Versioned cross-runtime contracts](docs/CONTRACTS.md)
- [Source inventory and migration gates](docs/SOURCE_INVENTORY.md)
- [Development workflow](docs/development/DEVELOPMENT_WORKFLOW.md)
- [Termux deployment design](docs/deployment/TERMUX_DEPLOYMENT_DESIGN.md)
- [Router application and policy core](apps/router/README.md)
- [Router egress and PII audit](docs/archive/ROUTER_EGRESS_PRIVACY_AUDIT_2026-12-28.md) — audit sorgente del percorso cloud e dei log; nessuna protezione runtime dichiarata.
- [Router offline regression tests](tests/router/README.md)
- [Model catalogue and launch settings](docs/MODELS.md)
- [Model source register](docs/MODEL_SOURCES.md)
- [config/models.yaml](config/models.yaml) — machine-readable model/runtime inventory
- [deps/external-projects.yaml](deps/external-projects.yaml) — machine-readable external dependency register
- [External dependency inventory](docs/DEPENDENCIES.md) — roles, status and provenance
- [scripts/](scripts/README.md) and [archive/recovered-2026-11-22/](archive/recovered-2026-11-22/README.md) — code layout and recovered historical snapshots
- [Mercury Agent](docs/MERCURY_AGENT.md) — agente personale complementare a Goose; adozione documentale, non installato né attivato.
- [Canonical assistant system prompt](docs/CHATGPT_SYSTEM_PROMPT.md) and [short project instructions](docs/CHATGPT_PROJECT_INSTRUCTIONS.md) — current operational rules.
- [Agenda, Android calendar and Mindwtr](docs/AGENDA.md)
- [Liara — compatibility and runtime proposal](docs/LIARA.md) — historical diagnosis, adapter architecture, safety gates and test plan; no active runtime integration.
- [Knowledge base](docs/KNOWLEDGE_BASE.md)
- [Second Brain architecture](docs/SECOND_BRAIN_ARCHITECTURE.md) — proposed ICM-based architecture for the overall knowledge system.
- [RAG Engine architecture](docs/SECOND_BRAIN/RAG/ARCHITECTURE.md) — proposed technical specification of the RAG subsystem.
- [Agent Intelligence and HarnessMM](docs/SECOND_BRAIN/AGENT_INTELLIGENCE/HARNESSMM/ARCHITECTURE.md) — proposed agentic decision-reuse capability, separate from KB/RAG.
- [TermSearch — dipendenza esterna indipendente](docs/TERMSEARCH.md) — schede canoniche per architettura, provider, crawling, scraping, estrazione, AI, sicurezza e benchmark.
- [Notex — integrazione Termux](docs/NOTEX_TERMUX_INTEGRATION_DESIGN.md) — architettura approvata, pilot gated e confini dell'adapter.
- [Team Agricolo](docs/TEAM_AGRICOLO.md) — proposta del dominio specialistico agricolo.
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

The immediate engineering priorities are the supervised TAB execution bridge, prevention and containment of operational errors, and repository hygiene. On 23 December 2026, the owner completed the READ/PUBLISHER token checks and a manual post-rotation B2 smoke on Android using the approved fixed-byte blob; the receipt was read back from GitHub and PR #209 was closed without merge. The PUBLISHER's `Issues: write` permission was exercised through the allowlisted receipt publication only; this permission remains repository-wide, while the local allowlist is an application control rather than a GitHub permission boundary. The CLI reported `tab:ready` removal, but an independent label read-back was not available from the current connector. None of this certifies arbitrary PR-code execution or a general execution loop. As of 28 December, the first cluster's persistent grant/session confirmation and separate receipt-only publisher are implemented and CI-verified. Three separately authorized manual V1-A + V1-B Termux runs completed: fixture PR #311 (audit `findings`, 3/9), documentation-only PR #323 (audit `findings`, 5/9) and auditor-profile PR #329 (audit `findings`, 5/9), none clean. All three used `--no-report-persistence`; each used one publisher-token read and one receipt POST, later reconciled by GET-only read-back without retry. All three receipts are self-reported and their one-shot authorizations are consumed; the publisher policy remains disabled by default, and no further PAT use is authorized. PR #323 was documentation-only; PR #329 is merged with audit findings (5/9), and R3.5.6 remains uninstalled; PR #334 is merged, but its anonymous discovery has not yet been verified on Termux. General polling/dispatch, artifact upload and OS-level isolation remain separate gates.

The maintained router under `apps/router/` now has an HTTP application composition root, request-level dispatcher, d1 classifier client, local/Groq provider transports, fail-closed tool policies, bounded request/response handling, an owned-process supervisor and Bearer authentication on its public API. The `python -m apps.router` entrypoint accepts the token through `KAI_ROUTER_KEY`; a matching Goose custom-provider example is in `config/providers/kai_router.example.json`. CI includes unit tests and loopback end-to-end HTTP authentication tests. The 26 November launcher capture has now been translated into configuration-only ProcessSpecs for Agenda (8090) and Coding (8086) in `apps/router/termux_specs.py`. Chat (upstream 8097 + proxy 8087) and the d1 classifier (8083) are intentionally not specified yet because their multi-process/independent lifecycle needs explicit modelling. No Termux deployment or runtime change has occurred. The new entrypoint is not yet a drop-in replacement for the historical `~/kai-ecosystem/scripts/router.py`; live backend, cloud-secret and PII integration must be audited before migration.

## Recent documentation reconciliation

- [Local port registry](docs/PORTS.md)

## Repository direction

The `termoose` repository remains the source of truth for code developed directly for Segretar IA during the transition. External projects such as Goose and TermSearch remain separate dependencies and are integrated through adapters. The target modular-monolith layout and migration rules are defined in [docs/REPOSITORY_STRUCTURE.md](docs/REPOSITORY_STRUCTURE.md); the initial directory skeleton does not imply that archived components have been promoted. Contract schemas in [docs/CONTRACTS.md](docs/CONTRACTS.md) are proposals until real adapters and independent consumers validate them.

GitHub is the initial remote. The repository should remain portable to a future Gitea/Forgejo instance; avoid GitHub-only assumptions in project structure and documentation unless a feature explicitly requires them.
