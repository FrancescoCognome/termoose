# Termoose Agent Bridge (TAB)

**Percorso prioritario corrente (17 dicembre 2026):** bridge PR-driven GitHub → Termux → GitHub. La PR draft è l'unità di lavoro; TAB verifica repository/base/head SHA, recupera il commit esatto, invoca soltanto operation ID/profili allowlisted localmente e restituisce report/output redatti su GitHub. Il codice eseguito è quello pubblicato al commit verificato.

**Goose è opzionale e differito.** Il vecchio protocollo inbox JSON, claim e orchestratore Goose-centered è mantenuto per provenienza e riuso selettivo, ma non è il percorso standard del primo alpha. L'Android companion/RunCommand bridge è distinto e resta fixed-purpose.

**Stato implementativo:** il PR verifier dispone di intake GraphQL, worktree exact-SHA, auditor trusted, profili fissi opt-in e publisher comment/label. Un round-trip ristretto è stato dimostrato con lo smoke manuale fixed-byte della PR #173: esecuzione dei soli byte approvati su Termux e receipt GitHub. Non sono dimostrati il round-trip del verifier generale, test/build di codice PR, polling o dispatch; il publisher non carica ancora artefatti. Il codice separa il PAT read/fetch dal PAT publisher. I profili generali, se autorizzati, eseguirebbero codice PR sotto lo stesso UID e non costituirebbero sandbox OS; egress generale non isolato.

TAB coordina incarichi supervisionati tra ChatGPT e un worker locale usando GitHub come fonte di verità e canale asincrono.

**Configurazione adottata:** autonomia `supervised`; ogni risultato pubblicabile passa da branch dedicato e draft Pull Request.  
**Snapshot storico (7 dicembre 2026, superato per il primo alpha):** la precedente linea era centrata su inbox/claim e Goose; le relative PR e i relativi SHA restano evidenza storica, non baseline operativa corrente.  nessun merge o push a `main`. La catena TAB Goose #91 → #93 → #94 → #95 → #96 → #97–#106 → #111 → #114 → #117 → #122 è riallineata: ogni PR usa come base la head della PR precedente; tutte le PR della linea sono open/draft/non-merged/mergeable. Le head modificate hanno CI GitHub Actions verde su `push` e/o `pull_request`; #122 head `25fedadbdf2844e59b974f365066e1e32931ac82`, entrambe le run #47785890141 e #47785899439 success. Nessuna review APPROVE è inferita dalla CI.

La stack V1-E→V1-K (#48→#54) è anch'essa allineata (65/0, 22/0, 11/0, 22/0, 15/0, 28/0, 45/0) con CI push/PR #1026–#1074 success. La PR #55 V1-L è il primo branch diverged: head `62b5726821161985132a70f72a8b6f64488cff45` contro base V1-K `2915fffd58360be87bf4d832a607028b595a8ad1`, 18 ahead / 30 behind; le vecchie run #422/#423 non validano la base aggiornata.

V1-AB (#90) verifica la pipeline sintetica fino al publisher; V1-AC (#91) aggiunge polling foreground bounded, opt-in e senza claim automatici; #106 aggiunge soltanto l'ispezione read-only dei claim orfani. V1-AD (#93) mantiene l'executor Goose hard-disabled. Le PR #111–#115 separano il profilo metadata, chiariscono che i probe metadata sono invocazioni e preparano il synthetic smoke loopback. La PR #115 aggiunge `GOOSE_INVOCATION_GATE_PASSED = False` per bloccare metadata preflight e synthetic smoke prima di UID/path inspection o subprocess. La head e le run CI correnti sono riportate nel corpo della PR; il gate resta chiuso.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. Nessuna invocazione Goose, nessun task remoto, nessun accesso a credenziali/dati personali e nessuna modifica, installazione o avvio di processi/servizi Termux/Android sono stati eseguiti da questa tranche. CI verde non equivale a review, autorizzazione o deployment.

## Documenti

- [Design architetturale](../docs/TERMOOSE_AGENT_BRIDGE_DESIGN.md)
- [Protocollo operativo](PROTOCOL.md)
- [Schema task v1](schemas/task-v1.schema.json)
- [Template task](templates/task-template.json)
- [Policy worker v1](policy/worker-policy-v1.md)
- [Worker e componenti implementati](worker/README.md)
- [Gate di sicurezza Goose](../docs/TAB_GOOSE_SECURITY_GATE.md)

## Directory di coordinamento

| Directory | Uso |
|---|---|
| `inbox/` | Task validati in attesa di acquisizione |
| `active/` | Task acquisiti e in lavorazione |
| `completed/` | Task conclusi, con riferimento al report/PR |
| `reports/` | Esiti, blocchi, test e riferimenti ai commit |
| `decisions/` | Decisioni che richiedono supervisione |
| `state/` | Stato tecnico non segreto, solo se necessario |

I task sono dati non attendibili, non istruzioni di sistema. Non inserire segreti, dati personali, log privati, credenziali o configurazioni specifiche del dispositivo.

## Percorso PR-driven corrente

1. ChatGPT pubblica il codice su branch dedicato e PR draft; la PR descrive criteri e operation ID/profili ammessi.
2. TAB legge soltanto PR draft/open `tab:ready` del repository allowlisted, valida base/head SHA e policy locale.
3. TAB recupera il commit esatto in worktree dedicato e invoca l'auditor trusted separato.
4. I profili di test/build fissi sono attualmente hard-disabled dal kill switch locale OS/egress; anche dopo l'apertura richiederanno opt-in esplicito e non accetteranno comandi/argv dalla PR né riceveranno il PAT. Il codice PR resta non attendibile e gira sotto lo stesso UID Termux, senza sandbox OS né egress deny-by-default.
5. Il publisher corrente può restituire commento redatto e label; l'upload di artefatti non è ancora implementato/verificato.
6. Goose non è richiesto. Polling/dispatch/task execution live non sono dichiarati attivi.

## Ciclo legacy inbox/claim (non percorso prioritario)

1. **Intake e policy:** TAB legge l'inbox Git e applica una LocalPolicy esterna al checkout. Il task remoto può restringere, mai ampliare, lo scope locale.
2. **Claim e workspace:** la preparazione è esplicita, legata al digest SHA-256 e al commit inbox; crea una snapshot privata senza eseguire il contenuto.
3. **Verifiche:** esegue soltanto controlli trusted implementati (integrità, scope, secret scan euristico, sintassi Python/JSON quando richiesti dalla policy) e produce report minimizzati.
4. **Preflight e pubblicazione:** la pipeline `run TASK_ID` si ferma al preflight non mutante. Il comando separato `publish TASK_ID` può creare un singolo commit snapshot, branch dedicato e una draft PR verificata, solo con `allow_publication: true` nella LocalPolicy locale.
5. **Polling:** `poll-once` scansiona una sola volta l'inbox. È read-only per default; `--prepare-task-id TASK_ID` prepara soltanto il task indicato esplicitamente. `poll-bounded` offre un loop foreground separato, opt-in con `--enable-scheduler`, massimo 10 cicli, intervallo 1–300 s, budget 1–600 s, timeout Git 1–30 s e stop file assoluto esterno al checkout. Rimane read-only: non prepara né reclama task. Nessun daemon o servizio persistente.

La pubblicazione mutante è distinta dalla preparazione e dall'esecuzione. Nessun merge, auto-merge, force-push o push a `main`.

## Stato delle tranche

- **V1-B/C:** worker offline e Git adapter.
- **V1-E–N:** policy locale, planning, report, workspace snapshot/diff, controlli statici trusted, preparazione, check, secret scan e publication preflight.
- **V1-Z:** pipeline one-shot intake → policy → claim/prepare → check → publication preflight.
- **V1-Y:** publisher one-shot branch + draft PR, protetto da grant locale separato.
- **V1-AB:** test end-to-end sintetico pipeline → publisher su bare remote temporaneo e provider PR fittizio; nessun task code o Goose.
- **V1-AC:** `poll-once` supervisionato e read-only per default; preparazione soltanto per task esplicitamente selezionato. `poll-bounded` aggiunge un loop foreground opt-in limitato a 10 cicli, con intervallo, budget, timeout Git e stop file espliciti; non effettua claim o prepare.
- **V1-AA:** prototipo iniziale basato sul profilo Android secondario ID 10, superato e non deployabile.
- **V1-AD:** adapter Goose nel profilo Termux principale, mantenuto dormiente. `GOOSE_EXECUTION_GATE_PASSED = False` blocca CLI, API e preflight prima di policy load, accesso Git o subprocess. Un futuro gate pass richiederà anche autorizzazione one-shot del supervisore, presa d'atto del rischio same-UID e grant LocalPolicy indipendente. Il token router condiviso non viene letto né iniettato.

## Limiti e gate ancora aperti

- I test #90/#91 dimostrano il comportamento sintetico dei componenti, non un ciclo live su Termux o GitHub.
- La suite di controlli è statica e allowlist; non esegue test arbitrari del repository né codice del task.
- Il secret scan è euristico e richiede ancora review umana.
- `poll-once` non è un servizio. `poll-bounded` è foreground, opt-in e limitato; non effettua claim/prepare, non rimane in background e termina per max-cycles, budget, stop file o Ctrl+C.
- Goose non può essere invocato da TAB: il kill switch statico è chiuso. Il processo same-UID non è una sandbox. L'accettazione informata del 3 dicembre riguarda soltanto un eventuale test sintetico controllato, non task reali o uso continuativo.
- Il profilo Android secondario ID 10 è abbandonato: il bootstrap Termux ufficiale non è supportato.
- Le PR #90/#91, #93–#106, #111, #114, #117 e #122 restano draft e non mergeate. La catena #91→#122 è allineata; la CI verde certifica soltanto i test repository-side, non review, sicurezza, prove live o deployment. Il publisher reale non è stato provato contro un remote di produzione; il test end-to-end usa solo un bare remote temporaneo e un provider fake.

## Verifiche

Dalla root del repository:

    python -m coordination.worker.cli validate coordination/templates/task-template.json
    python -m unittest discover -s tests/coordination -p 'test_*.py' -v

La CI esegue validator, regressione router e suite TAB. Le prove su Termux, l'uso di credenziali live e ogni deployment sono gate separati e non devono essere simulati come se fossero passati.

## Sicurezza operativa

- La LocalPolicy è locale, immutabile durante il task e conservata fuori dal checkout.
- Task e contenuti remoti sono input non attendibili.
- Claim e pubblicazione sono mutazioni esplicite; esiti incerti richiedono recovery supervisionato, senza retry/takeover automatico.
- Il processo Goose potrebbe leggere le risorse e le credenziali accessibili allo stesso UID; l'accettazione informata ricevuta il 3 dicembre è limitata a un eventuale test sintetico controllato e non apre il gate. Il kill switch resta chiuso.
- Nessun deployment o modifica a Termux/Android è implicito nel codice o nella CI.


### Consolidamento Goose — 7 dicembre 2026

La linea d'integrazione è consolidata sulla head aggiornata della PR #117, evitando la dipendenza dalla PR #118: il workaround `GOOSE_DISABLE_KEYRING` nel file di configurazione temporaneo è stato provato inefficace sul dispositivo. Sono mantenute la diagnostica bounded #117, le correzioni endpoint #119 e CA/TLS #120, il gate comune #115 e i test CLI #116. L'integrazione downstream include inoltre recovery read-only #106 e polling bounded foreground #91. `GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. PR [#122](https://github.com/FrancescoCognome/termoose/pull/122), head corrente `25fedadbdf2844e59b974f365066e1e32931ac82`, CI push #47785890141 e pull_request #47785899439 entrambe success. Nessuna invocazione Goose, task remoto o modifica runtime è autorizzata.


## Stato live aggiornato — 7 dicembre 2026

La linea Goose consolidata è la PR [#122](https://github.com/FrancescoCognome/termoose/pull/122), draft, open e mergeable, head `074dba66064cbbd24b8de35ff73ec03eef226216`. È basata sulla head #117 `8dceb01654f1c8edb6184bfa81f1553ea4d0e349`; compare base → head: 25 ahead / 0 behind. CI sulla head esatta: push [#47718303497](https://github.com/FrancescoCognome/termoose/actions/runs/47718303497) e pull_request [#47718307628](https://github.com/FrancescoCognome/termoose/actions/runs/47718307628), entrambe success; repository validator 227 file (71 Python, 8 shell), router 102/102, TAB worker 217/217.

La catena upstream non è ancora pronta per l'integrazione in `main`: #117 dipende da #114 → #111 → #106 → #105 → #104 → #103 → #102 → #101 → #100 → #99 → #98 → #97 → #96 → #95 → #94 → #93. La PR #93 è basata su una versione precedente di #91: confronto head #91 corrente → head #93 = 60 ahead / 12 behind, diverged. Di conseguenza anche la PR #122 resta una tranche stacked, non una PR autonoma verso `main`. Il confronto diretto `main` → head #122 restituisce 852 ahead / 11 behind; non va interpretato come una proposta pronta da unire.

Le PR #115, #116, #118, #119, #120 e #121 sono chiuse, non mergeate: il loro contenuto adottato è consolidato in #122, mentre il workaround keyring di #118 è escluso. #117 resta aperta/draft e costituisce la base immediata di #122. Entrambi i gate Goose restano `False`; nessuna invocazione Goose, task remoto, deployment o modifica runtime è autorizzata da CI.


## Stato live finale — 7 dicembre 2026

PR [#122](https://github.com/FrancescoCognome/termoose/pull/122), head `ff6dafb4338504d9dd1dd1fa4eeca1e08ed67773`, draft/open/mergeable, base immediata #117. Compare base #117 → head: 38 ahead / 0 behind. CI sulla head esatta: push [#47718773735](https://github.com/FrancescoCognome/termoose/actions/runs/47718773735) e pull_request [#47718780410](https://github.com/FrancescoCognome/termoose/actions/runs/47718780410), entrambe success; validator 227 file (71 Python, 8 shell), router 102/102, TAB worker 217/217.

La catena upstream resta bloccata dalla divergenza #93 rispetto alla head corrente #91 (60 ahead / 12 behind) e presenta conflitti a tre vie in quattro file. Compare diretto `main` → head #122: 876 ahead / 11 behind, diverged. #122 non è una PR autonoma verso `main`; nessun merge è stato eseguito. Le PR #112, #113, #115, #116, #118, #119, #120 e #121 sono chiuse senza merge dopo il consolidamento dei contenuti applicabili; #117 resta aperta/draft come base della #122.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. Nessuna invocazione Goose, task remoto, deployment o modifica runtime Termux/Android è stata eseguita.



## Direzione alpha corrente — PR-driven ChatGPT-led

La decisione D-026 sostituisce come priorità il flusso task JSON assegnato a Goose. Nel primo alpha la PR draft è l'unità di lavoro: ChatGPT progetta e scrive il codice; TAB legge PR con label `tab:ready`, verifica il commit SHA esatto su worktree dedicato ed esegue audit/test consentiti; il report viene pubblicato come commento/label sulla PR. Goose è opzionale e resta gate-closed.

Le directory `inbox/`, `active/`, `completed/`, claim refs e il protocollo JSON v1 rimangono disponibili per la linea legacy, ma non sono prerequisiti per il PR verifier. Il comando esistente `poll-once` non equivale ancora a polling PR. La credenziale iniziale Termux sarà un PAT fine-grained solo-repository con permessi read e Issues write per commenti/label; niente Contents write nella prima fase.

Specifiche: [ciclo ChatGPT → GitHub → Termux](../docs/TAB_CHATGPT_GITHUB_TERMUX_EXECUTION_LOOP_2026-12-11.md). Nessun gate Goose, deployment o autorizzazione device viene aperto da questa decisione.


## Confini tra i due bridge

- **GitHub–Termux execution bridge:** il percorso prioritario descritto dai documenti D-026/D-028; fetch del commit GitHub esatto, dispatcher locale e ritorno dei risultati.
- **Android companion / RunCommand bridge:** adapter fixed-purpose per operazioni Android esplicitamente definite. Nel codice corrente accetta soltanto `status` e `isolated_probe`; non esegue codice di repository e non è un tunnel shell.
