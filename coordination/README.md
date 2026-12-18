# Termoose Agent Bridge (TAB)

**Percorso prioritario:** bridge PR-driven GitHub → Termux → GitHub. La PR draft è l'unità di lavoro; repository, base SHA e head SHA devono essere verificati prima di ogni operazione. Le richieste remote sono dichiarative: TAB può usare soltanto operation ID e parametri tipizzati ammessi dalla policy locale. Nessuna shell, argv, script o percorso arbitrario proveniente da GitHub.

## Stato verificato al 18 dicembre 2026

- **Round-trip ristretto dimostrato:** la prova manuale associata alla PR #173 ha eseguito su Termux/Android i byte approvati e ha pubblicato una receipt GitHub con esito passed. La receipt è nel [commento #7803402564](https://github.com/FrancescoCognome/termoose/pull/173#issuecomment-7803402564). Questa evidenza riguarda un singolo smoke test fixed-purpose e byte/pin specifici; **non** dimostra esecuzione sicura di codice PR arbitrario, polling, dispatch generale o isolamento OS.
- **Comando smoke approvato:** introdotto nella PR #172 e integrato in main. È manuale, limitato a una PR e a uno SHA esplicitamente selezionati, legge un singolo file dal commit esatto e ne verifica il blob SHA approvato. La pubblicazione produce una receipt redatta e blocca una seconda esecuzione per la stessa coppia PR/base/head.
- **Consolidamento CLI/publisher:** la PR draft [#181](https://github.com/FrancescoCognome/termoose/pull/181) è la candidata di consolidamento di #174 + #179; le PR sorgente restano aperte e non vanno unite separatamente. La head `c67454b7f0f55148d83bd586bbd2cfc8027ee862` ha CI Linux/offline SUCCESS ([run #50357114127](https://github.com/FrancescoCognome/termoose/actions/runs/50357114127)): router 111/111 e TAB 510/510. La candidata integra lock/marker locali, preflight dei token, rilascio del read PAT prima dello smoke, allowlist publisher di metodi/percorsi/payload, receipt verificata, cleanup post-receipt e riconciliazione read-back dopo DELETE/POST ambigui. Ogni directory di reservation sincronizza il parent; marker e directory finale sono sincronizzati prima dell'esecuzione. Codex ha revisionato la head corrente senza rilevare problemi maggiori; la security review richiesta non ha ancora restituito un esito. Sono test mock/offline: non provano chiamate GitHub live, permessi effettivi del publisher PAT o una nuova esecuzione Termux. La race GET→POST resta non atomica e non esiste lock cross-device.
- **Auditor R3.5.4:** installato e verificato su Termux con inventory/hash, doctor 9/9 e self-test 5/5. M1 è stata poi eseguita una volta su Termux contro la PR #167: report `findings` (8 pass, 1 fail, 3 finding), pubblicato su GitHub; i tre finding sono stati classificati come falsi positivi dopo spot-check. Non è un audit `clean` né un servizio continuo.
- **Publisher e permessi:** la candidata #181 applica un'allowlist applicativa per commenti redatti e sola label `tab:ready`; finché non è integrata, non va considerata presente in `main`. Il PAT `Issues: write` resta repository-wide, non endpoint-scoped, e il preflight non prova i permessi effettivi. L'upload di artefatti non è implementato/verificato.
- **Goose:** opzionale e hard-disabled. I gate d'invocazione/esecuzione non sono aperti.
- **Polling e dispatch generali:** non attivi. Nessun webhook, timer, autorizzazione persistente o automazione continua è stato attivato.
- **Confine OS:** worktree, timeout e ambienti Python ridotti non isolano processi che condividono lo stesso UID Termux. L'egress generale non è dimostrato come isolato. La CI Linux non certifica Termux o la sicurezza runtime.

Questa sezione descrive evidenze specifiche, non un inventario live del dispositivo. Per lo stato di PR, branch, SHA e CI prevalgono le verifiche GitHub correnti; per installazioni e processi locali serve una verifica esplicita su Termux.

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
