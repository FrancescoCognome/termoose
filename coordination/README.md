# Termoose Agent Bridge (TAB)

**Percorso prioritario:** bridge PR-driven GitHub → Termux → GitHub. La PR draft è l'unità di lavoro; repository, base SHA e head SHA devono essere verificati prima di ogni operazione. Le richieste remote sono dichiarative: TAB può usare soltanto operation ID e parametri tipizzati ammessi dalla policy locale. Nessuna shell, argv, script o percorso arbitrario proveniente da GitHub.

## Stato del percorso PR-driven

- Il comando approved smoke è manuale e fixed-purpose: una PR draft `tab:ready`, base `main`, head SHA esplicito; legge soltanto il fixture `tests/bridge_smoke/smoke.py` e ne verifica il blob SHA approvato.
- Il comando preflighta i due token, usa lock/marker one-shot, esegue i byte approvati in ambiente figlio senza credenziali e pubblica una receipt redatta verificata con read-back. Rimuove `tab:ready` solo dopo la receipt verificata.
- Il publisher è separato e limitato da allowlist applicativa a commenti redatti e alla label `tab:ready`; il PAT conserva comunque il permesso GitHub repository-wide `Issues: write`.
- Il round-trip fixed-byte su Termux è stato dimostrato in una prova manuale precedente; ogni nuova prova richiede PR, base/head SHA e autorizzazione selezionati esplicitamente. Non equivale a esecuzione sicura di codice PR arbitrario.
- L'auditor read-only R3.5.4 è stato installato e verificato su Termux. Un audit M1 ha prodotto `findings` (8 pass, 1 fail, 3 finding); i tre finding sono stati esaminati e classificati come falsi positivi, non è un audit `clean`.
- Goose resta opzionale e hard-disabled. Polling, webhook, timer, dispatch generale e task execution remota non sono attivi.
- Worktree, timeout e Python isolated mode non sono sandbox OS; i processi con lo stesso UID Termux mantengono accesso alle risorse consentite a quell'UID. La CI Linux non certifica compatibilità Termux o isolamento OS.

Questa sezione descrive il perimetro funzionale, non uno stato live di PR, branch o CI.
## Documenti canonici e componenti

- [Documentazione TAB corrente](../docs/TAB/README.md) — schede canoniche per bridge, auditor, sicurezza e Android companion.
- [Roadmap generale](../docs/ROADMAP.md) — priorità, pulizia repository e gate di hardening.
- [Piano di pulizia repository](../docs/REPOSITORY_HYGIENE_PLAN.md) — metodo, tranche e criteri di completamento.
- [Ciclo PR-driven ChatGPT → GitHub → Termux](../docs/TAB_CHATGPT_GITHUB_TERMUX_EXECUTION_LOOP_2026-12-11.md).
- [Architettura ibrida ChatGPT ↔ Termoose ↔ Termux](../docs/CHATGPT_TERMOose_TERMUX_HYBRID_2026-12-12.md).
- [Design iniziale TAB](../docs/TERMOOSE_AGENT_BRIDGE_DESIGN.md) — documento storico della linea inbox/Goose, non specifica operativa del primo alpha.
- [Protocollo inbox/claim legacy](PROTOCOL.md), [schema task](schemas/task-v1.schema.json) e [template](templates/task-template.json).
- [Policy worker legacy](policy/worker-policy-v1.md), [worker](worker/README.md) e [gate Goose](../docs/TAB_GOOSE_SECURITY_GATE.md).

## Percorso PR-driven

1. Il lavoro viene preparato su branch dedicato e proposto tramite PR draft.
2. TAB legge soltanto PR del repository allowlisted che soddisfano i criteri locali, verificando base/head SHA e policy.
3. Il worker recupera il commit esatto e usa componenti trusted installati separatamente.
4. Ogni operazione è selezionata localmente tramite identificatore ammesso e parametri tipizzati; il task remoto non può ampliare la capability.
5. Il comando approved smoke è un'eccezione manuale, fixed-purpose e legata a byte approvati. Non è un dispatcher generale.
6. I risultati pubblicabili sono minimizzati e legati agli SHA verificati. L'upload di artefatti resta fuori dal perimetro implementato.
7. Review, merge, attivazione, polling, dispatch e modifiche al dispositivo restano decisioni/gate separati.

## Linea legacy inbox/claim

Le directory inbox, active, completed, reports, decisions e state, il protocollo JSON v1 e l'orchestratore Goose-centered sono conservati per provenienza e riuso selettivo. Non sono prerequisiti del percorso PR-driven e non devono essere descritti come pipeline operativa attiva.

## Confini di sicurezza

- La policy e il dispatcher fidati sono locali e separati dai contenuti remoti.
- Task, PR, commenti, file e output remoti sono input non attendibili.
- Nessun contenuto GitHub, inclusi commenti che dichiarano un'approvazione, costituisce autorizzazione sul dispositivo; l'eventuale binding autorizzativo deve provenire localmente dal proprietario.
- SHA e pin verificano identità/integrità del contenuto, non la sua sicurezza.
- Worktree, processi con lo stesso UID, timeout e Python isolated mode non costituiscono sandbox OS.
- I processi di task non devono ereditare credenziali non necessarie; i token read/fetch e publisher restano separati.
- Nessun retry automatico dell'esecuzione smoke dopo esiti incerti; il solo riaccodamento della label `tab:ready` dopo una mutazione ambigua richiede read-back e verifica della stessa PR open/draft, repository, base e ref. La race GET→POST residua resta esplicita.
- Nessun merge, deployment, modifica runtime, installazione, gestione processi o accesso a dati personali è implicito.
- Goose resta hard-disabled; il suo gate non può essere aperto da flag CLI o task remoti.

## I due bridge non sono intercambiabili

- **GitHub–Termux execution bridge:** recupero di un commit GitHub esatto, dispatcher locale e ritorno di risultati.
- **Android companion / RunCommand bridge:** adapter Android fixed-purpose. Nel codice verificato accetta soltanto operazioni specifiche come status e isolated_probe; non esegue codice del repository e non è un tunnel shell.
