# TAB worker — componenti legacy e PR-driven alpha

**Percorso corrente:** il PR verifier ChatGPT-led usa `pr_queue.py` / `pr_queue_cli.py` per leggere PR draft `tab:ready`, `pr_worktree.py` per preparare un worktree sul commit esatto, `pr_audit.py` per invocare un auditor trusted installato separatamente e `pr_verifier_cli.py` per coordinare la verifica. `tab_devtools.py` espone profili fissi, ma il kill switch locale OS/egress resta `False`; `--check-profile` e `--execute-checks` da soli non possono aprire il gate. `pr_report_publisher.py` pubblica commenti redatti e aggiorna la label nei percorsi esplicitamente abilitati; non carica artefatti o sorgenti.

**Prova ristretta:** il comando manuale approved smoke introdotto dalla PR #172 è in `bridge_smoke_cli.py`. La prova associata alla PR #173 ha completato su Termux l'esecuzione dei soli byte approvati dal blob SHA fissato e la pubblicazione della receipt GitHub. Questo dimostra un round-trip fixed-purpose, non l'esecuzione sicura di codice PR arbitrario, test/build generici, polling o dispatch. La PR #173 è stata chiusa senza merge.

**Credenziali:** il PR verifier separa read/fetch PAT e publisher PAT; prepara i worktree prima dei check e azzera il riferimento al read token prima di analizzare i contenuti. Il publisher PAT del verifier viene letto soltanto dopo audit/check quando è richiesta `--publish-report`. Nella baseline integrata in `main` (PR #172), il comando approved smoke legge il publisher token dopo l'esecuzione: se manca, lo smoke può concludersi senza receipt. La PR draft #181 è la candidata di consolidamento: integra il preflight token di #174 con lock/marker locali e cleanup post-receipt `tab:ready` di #179. Legge e valida entrambi i token prima della worktree; azzera `read_publisher.token` prima della preparazione e, dopo il fetch, `manager.fetch_token`, `client.token` e il riferimento locale al read token prima di eseguire i byte approvati. Il processo figlio non riceve credenziali. La head corrente #181 `c67454b7f0f55148d83bd586bbd2cfc8027ee862` ha CI Linux/offline SUCCESS ([run #50357114127](https://github.com/FrancescoCognome/termoose/actions/runs/50357114127), router 111/111, TAB 510/510); la head corrente applica anche un'allowlist locale a metodi, percorsi e payload del publisher. GLM ha revisionato la precedente head `a67ad8c74e`, segnalando F1–F5; tutte le osservazioni sono state corrette e coperte da test sulla head corrente. Codex ha revisionato la head corrente senza rilevare problemi maggiori; la security review separata resta in attesa. #181 resta draft e non integrata; #174 e #179 restano aperte come PR sorgente e non vanno unite separatamente. La CI non sostituisce una nuova prova Termux né dimostra i permessi effettivi `issues:write` del publisher PAT.

**Approved bridge smoke manuale:** il comando resta one-shot, foreground e fixed-byte. Dopo il read-back positivo della receipt rimuove `tab:ready`; l'esito del cleanup è separato da quello della receipt. Se un head race viene rilevato dopo la DELETE, il riaccodamento richiede una nuova lettura che confermi la stessa PR open/draft, repository e base, con il solo head SHA cambiato. La sequenza GET→POST non è atomica. Lock e marker proteggono soltanto processi sullo stesso HOME e richiedono riconciliazione manuale dopo errori/crash; non coordinano dispositivi diversi.

**Limiti:** per default il verifier è read-only. I profili generali eseguirebbero codice del commit PR sotto lo stesso UID Termux: ambiente ridotto, timeout e worktree non sono sandbox OS e non isolano l'egress generale. Il publisher non offre upload generale di artefatti. L'Android companion bridge è separato e fixed-purpose; la sua evidenza va consultata nella scheda dedicata.

**Approved bridge smoke manuale:** `bridge_smoke_cli.py` espone un comando manuale separato dal PR verifier. Accetta una sola PR draft `tab:ready` su `main`, vincolata allo SHA head indicato esplicitamente; legge dal commit esatto soltanto `tests/bridge_smoke/smoke.py` e ne verifica il Git blob SHA approvato `f42fc4630badf6df64906644c733737524ac0e88`. Prima di preparare la worktree o eseguire il payload legge e valida localmente entrambi i file token (ownership/permessi/formato). Questo controllo non verifica il permesso GitHub `issues:write` del publisher PAT: non viene eseguita una scrittura di prova. Se il token è formalmente valido ma non può creare commenti, lo smoke potrebbe essere già stato eseguito e la receipt non pubblicata; il marker persistente bloccherà il retry automatico e servirà riconciliazione manuale. Esegue quei byte soltanto con Python `-I -S -`, nonce casuale, directory temporanea, ambiente senza credenziali, timeout di 5 secondi e output esatto limitato a 256 byte. Prima di ogni esecuzione acquisisce un lock esclusivo locale e crea in `$HOME/.config/termoose/smoke-attempts/` un marker persistente per PR/base/head. Il lock impedisce invocazioni simultanee sullo stesso HOME; il marker sopravvive a errori e crash e blocca ogni retry automatico, anche se la receipt non è stata pubblicata. Il marker è in `$HOME/.config/termoose/smoke-attempts/<sha256(identity)>.started.json`, dove `identity` concatena repository, numero PR, head SHA e base SHA separati da newline: dopo aver verificato manualmente PR, SHA, stato dello smoke e receipt, e solo a processo terminato, si può rimuovere **quel solo file**; se l'esito non è dimostrabile, lasciarlo al suo posto. Non rimuovere il file `.lock`. Il meccanismo coordina un solo HOME locale e non è un lock distribuito tra dispositivi. Anche il controllo remoto della receipt (`GET` commenti seguito da `POST`) non è atomico: due dispositivi distinti potrebbero superare contemporaneamente il controllo e avviare entrambi lo smoke prima che una receipt sia visibile. Non invocare la stessa revisione PR da dispositivi diversi; questa implementazione non garantisce exactly-once distribuito. Pubblica una receipt redatta e verifica il commento con un read-back esatto di marker e body, sia dopo una risposta POST riuscita sia dopo un esito ambiguo; non ripete mai automaticamente il POST. Verifica nuovamente la PR e rimuove `tab:ready` soltanto dopo il read-back positivo. Anche il publisher dei report usa il medesimo criterio di read-back e la stessa riconciliazione fail-closed del riaccodamento. Il cleanup è riportato separatamente (`removed`, `already_absent`, `requeued`, `failed`) e non invalida la receipt già verificata. Un head race dopo la DELETE consente il riaccodamento soltanto se una nuova lettura conferma la stessa PR ancora open/draft, lo stesso repository e la stessa base, con il solo head SHA cambiato; altrimenti non riaggiunge la label. Non esegue altri file della PR, non apre il gate generale TAB/Goose e non abilita polling o dispatch. I test mock/offline coprono pin, token mancante prima dell'esecuzione, serializzazione locale, persistenza dopo interruzione, SHA discordanti, receipt esistente e pubblicazione; non sostituiscono la prova Termux. 

**Componenti legacy:** il task inbox JSON, claim, orchestrator V1-B–V1-AC e adapter Goose V1-AD sono conservati per provenienza/riuso selettivo. Goose resta hard-disabled e non è necessario al percorso standard.

**Dettaglio implementativo del PR verifier:** `pr_queue.py` e `pr_queue_cli.py` aggiungono intake GitHub GraphQL read-only e bounded per PR draft `tab:ready`; il token fine-grained è letto da file privato sotto HOME; viene usato nel client API e passato soltanto al processo Git fetch tramite header HTTP Basic (`x-access-token:<PAT>` codificato Base64) nella configurazione d'ambiente, mai in argv/log. Il fetch è l'unico subprocess che riceve il PAT; auditor, test/build e Goose non lo ricevono. `pr_worktree.py` prepara inoltre un worktree detached sul commit PR esatto in mirror bare privato; `pr_audit.py` invoca l'auditor installato e verificato separatamente, mai il codice auditor contenuto nella PR, con output/timeout bounded e cleanup del process group. Prima di elaborare candidati, `pr_verifier_cli.py` esegue dal bundle trusted separato `--doctor --profile audit-only` e `--self-test --profile audit-only`; se uno dei due non passa, si blocca prima di creare worktree o avviare audit/test/pubblicazione. `pr_verifier_cli.py` collega intake → worktree → audit in una sola invocazione read-only; `pr_report_publisher.py` pubblica un commento sintetico redatto, idempotente per PR+SHA, verifica nuovamente head/base prima della pubblicazione e rimuove soltanto la label `tab:ready` dopo read-back; se rileva un head race dopo la rimozione tenta di riaccodare la PR. Il publisher non esegue push di codice. `pr_verifier_cli.py` invoca il publisher soltanto con l'opzione esplicita `--publish-report`; per default resta read-only lato GitHub. `tab_devtools.py`/`tab_devtools_cli.py` offrono profili fissi repo-validation, router regression, TAB worker regression e CI-all; l'esecuzione è attualmente hard-disabled dal kill switch OS/egress; dopo l'apertura richiederà anche `--execute-checks`, ambiente ridotto senza credenziali, timeout/output cap e log privati. `pr_verifier_cli.py` può invocarli soltanto con `--check-profile <profilo> --execute-checks`; per default non esegue codice della PR. I test eseguono codice della PR sotto lo stesso Android UID: non è una sandbox OS. La linea Goose corrente è consolidata nella PR draft #122, basata su #117; il percorso d'invocazione resta hard-disabled da `GOOSE_INVOCATION_GATE_PASSED = False`, e l'esecuzione task da `GOOSE_EXECUTION_GATE_PASSED = False`. LocalPolicy e flag CLI non possono aprire i gate.

## Secret scanner — triage e classificazione

Il secret scanner mantiene i pattern per credenziali note e l'euristica high-entropy. La classificazione strutturale riconosce soltanto contesti specifici: ref Git, riferimenti a file/artefatti, URL, espressioni di codice non letterali e il marker sintetico esatto `synthetic-no-secret` (eventualmente preceduto da `termoose-`), ammesso soltanto come valore completo; una sottostringa non esenta il candidato. Le assegnazioni credenziali letterali restano prioritarie; i candidati ambigui continuano a produrre finding. Non vengono usate allowlist globali o esclusioni per intere directory. I valori di fixture ad alta entropia sono costruiti a runtime, non incorporati come stringhe lunghe nel sorgente.

Il triage della PR #149 e l'audit read-only della PR #154 del 14 dicembre sono documentati in [TAB secret triage — PR verifier snapshot](../../docs/TAB_SECRET_TRIAGE_2026-12-14.md). L'audit R3.5.3 ha usato il vecchio pin dello scanner e ha restituito `findings`; non verifica la nuova logica scanner della PR #154. Serve una nuova versione trusted pin-nata prima di ripetere l'audit.

## Componenti

- **V1-B:** parsing JSON UTF-8 bounded, rifiuto chiavi duplicate, validazione task v1, state machine, lock esclusivo e stato atomico.
- **V1-C:** trasporto Git esplicito e fetch inbox; i vecchi comandi claim/publish che bypassavano il lifecycle sono disabilitati.
- **V1-E–G:** LocalPolicy immutabile caricata da file privato esterno al checkout, planning one-shot e report JSON bounded/append-only.
- **V1-H/I:** workspace snapshot privata da oggetti Git, manifest SHA-256 e diff read-only; symlink, submodule e path non sicuri sono rifiutati.
- **V1-J:** registry di controlli statici trusted: integrità, scope, sintassi Python e JSON. Check sconosciuti sono bloccati, mai eseguiti tramite shell.
- **V1-K/L:** prepare/claim esplicito e check one-shot, entrambi legati a digest e provenienza inbox.
- **V1-M:** secret scan redatto su file modificati con pattern provider ed euristiche entropy; non è uno scanner completo.
- **V1-N:** publication preflight non mutante, vincolato a policy, report, base, manifest, diff e controlli.
- **V1-Z:** pipeline one-shot intake → policy → prepare/claim → controlli statici → publication preflight.
- **V1-Y:** publisher separato che, con `allow_publication: true` nella LocalPolicy locale, crea un singolo commit snapshot, branch dedicato e una draft PR verificata. Non fa merge o push a `main`; esiti incerti richiedono recovery manuale.
- **V1-AB:** test end-to-end sintetico che collega pipeline e publisher su bare remote locale temporaneo con provider PR fittizio. La modifica workspace è una fixture del test harness, non task code.
- **V1-AC:** comando `orchestrator_cli poll-once`. Scansiona l'inbox una sola volta; read-only per default. `--prepare-task-id` seleziona esplicitamente un solo task per claim/prepare. Digest e commit inbox sono confrontati prima del claim. Budget default 120 s, timeout Git 15 s, massimo 100 task, stop file assoluto esterno al checkout. `poll-bounded` aggiunge un loop foreground separato, opt-in con `--enable-scheduler`, massimo 10 cicli, intervallo 1–300 s, budget 1–600 s, timeout Git 1–30 s e stop file esterno al checkout; resta read-only e non fa claim/prepare.
- **V1-AD:** adapter Goose one-shot per Termux principale, ancora hard-disabled dai due kill switch statici. Il profilo usa il provider custom `kai_router` / modello `kai-router`, token runtime `KAI_ROUTER_KEY` e un preflight autenticato del router loopback prima di intake/claim. Aggiunge un solo server MCP stdio `tab_workspace` con listing, lettura, scrittura, creazione directory e cancellazione limitati all'intersezione degli scope LocalPolicy/task, con limiti di byte e mutazioni; Developer, Extension Manager e le altre platform extension restano disabilitate. Questo è un confine applicativo di strumenti, non una sandbox OS: Goose e MCP conservano il medesimo Android app UID Termux. La configurazione live del router storico non è compatibile con il requisito di autenticazione del router mantenuto; deployment e token provisioning restano prerequisiti separati.
- **PR #94:** persistenza del ref inbox nel prepared state, diagnostica dei mismatch e test sintetici aggiuntivi per workspace, ambiente subprocess, output e timeout.

## Policy e lifecycle

La policy è fornita dal chiamante locale fidato, non dal task né dal repository remoto. Il task può restringere allowlist e scope, mai ampliarli; i required_checks definiti dalla policy locale restano obbligatori.

`check` accetta anche una workspace integra senza modifiche: l'insieme vuoto dei percorsi non viola lo scope locale/task e il secret scan non trova file da esaminare. Questo comportamento riguarda il controllo statico pre-esecuzione; la validazione delle modifiche effettive nei percorsi di esecuzione/pubblicazione continua a richiedere almeno un percorso.

Comandi principali:

- `plan`: fetch e classificazione senza claim.
- `prepare TASK_ID`: claim esplicito e workspace privata.
- `check TASK_ID`: soltanto controlli statici trusted sulla workspace.
- `run TASK_ID`: ciclo one-shot fino al publication preflight non mutante.
- `publish TASK_ID`: mutazione remota separata, consentita soltanto con grant locale.
- `poll-once`: una scansione; per default non fa claim. La preparazione richiede `--prepare-task-id TASK_ID`.
- `poll-bounded --enable-scheduler --max-cycles N --interval-seconds N --budget-seconds N --git-timeout-seconds N --stop-file /absolute/path`: polling foreground limitato e read-only; non prepara né reclama task.

- **Recovery supervisionato:** `inspect-recovery TASK_ID` confronta in sola lettura la receipt locale privata con il ref remoto `tab/claims/TASK_ID`. Classifica assenza, coerenza, claim remoto orfano, stato locale isolato, mismatch o remote non disponibile. Non crea directory, non modifica ref/stato, non pulisce artefatti, non ritenta e non effettua takeover.
- `execute TASK_ID --goose-bin /absolute/path/to/goose`: hard-disabled finché il gate statico non viene chiuso in una modifica revisionata. Per task su un inbox branch diverso da `main`, passare sempre `--task-ref <branch>` prima del sottocomando; `prepare` registra il ref e il successivo caricamento lo verifica. In futuro richiederà anche autorizzazione one-shot del supervisore, presa d'atto del rischio same-UID e grant LocalPolicy separato. La pubblicazione resta un'azione distinta.

Esempio di verifica locale:

    python -m coordination.worker.cli validate coordination/templates/task-template.json
    python -m unittest discover -s tests/coordination -p 'test_*.py' -v

### Preflight e bundle R3

- `python -m coordination.worker.readonly_auditor --doctor`: verifica read-only di Python, Git e primitive filesystem richieste.
- `python -m coordination.worker.readonly_auditor --self-test`: crea un repository sintetico temporaneo, esegue due audit e verifica che HEAD, index e fixture restino invariati; la directory temporanea viene rimossa.
- `python scripts/tab_auditor_deploy.py --repo /percorso/assoluto/checkout --destination /percorso/esterno/2026.12.10-r3.1 --dry-run`: verifica commit/tree/blob pin e stampa il piano esatto, senza copiare o installare file.
- Il bundle è pin-nato nel manifest `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-10.json`; usa Git object SHA-1 e commit/tree pin. Il tool di deployment esiste solo in modalità dry-run: installazione, attivazione e rollback operativo non sono implementati.
- R3.5.3 per il PR verifier: manifest corrente `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-13-r3.5.3.json`, source commit `b3c85749c3847a4302a0e791e4c2d7d64af64a30`, worker tree `aef7b917992db38dc7c0baeea9418fbd911d963f`, 9 moduli / 150.609 byte. L'allowlist comprende solo l'auditor e la sua chiusura di dipendenze; polling, publisher, Goose e Android bridge non sono inclusi. Il manifest richiede doctor/self-test `audit-only` e persistenza report disabilitata; i pin dei nove blob e le dimensioni sono stati riconciliati con Git.

### Auditor locale indipendente

Il nuovo modulo `coordination.worker.readonly_auditor` è separato dal lifecycle task e non invoca Goose:

    python -m coordination.worker.readonly_auditor --repo /percorso/assoluto/checkout

Emette un singolo report JSON su stdout: exit code 0 = passed, 1 = findings, 2 = blocked. Il comportamento predefinito non persiste report e non scrive nel checkout. Non usa inbox, claim, polling, task workspace, MCP write o rete applicativa. I controlli includono Git status/diff/log read-only, inventory bounded, policy check sui path sensibili senza attraversare directory credential-shaped né aprire file credential-shaped, sintassi Python/JSON e secret scan V1-M redatto. Il modulo riusa le funzioni pure V1-J/V1-M esposte da `static_checks.py`, senza costruire task, receipt o policy. I file binari o oltre il limite vengono marcati skipped/blocked, non clean. La scansione secret è euristica; il parser non ha hard CPU timeout e non costituisce isolamento OS.

### Persistenza privata R5 — opt-in

La tranche R5 aggiunge il modulo `audit_report_store.py` e mantiene stdout-only come default. La persistenza richiede `--persist-report` insieme a `--repo` o `--triage-secrets`; usa soltanto `$HOME/.termoose/audits/`, directory 0700 e report 0600, no-follow, limiti di dimensione/conteggio e pubblicazione atomica senza overwrite. Lo storage deve essere disgiunto dal checkout. Consultazione e cleanup sono comandi espliciti:

    python -m coordination.worker.readonly_auditor --list-reports
    python -m coordination.worker.readonly_auditor --show-report REPORT_ID
    python -m coordination.worker.readonly_auditor --delete-report REPORT_ID
    python -m coordination.worker.readonly_auditor --prune-reports --retention-days 90

Il prune è manuale e limitato ai report più vecchi della retention indicata; nessuna cancellazione automatica all'avvio. Non vengono caricati report o dati su servizi remoti. Design e matrice test: `docs/TAB_READ_ONLY_AUDITOR_R5_REPORT_PERSISTENCE_DESIGN_2026-12-11.md`. CI sulla head `9c868f525787a19082ff45090e9a638cc05e00b7` superata: push #2127 e pull_request #2128 SUCCESS, inclusa la regressione dry-run del bundle R3.5. Non è stato installato o attivato su Termux.

## Limiti

- Nessun task code, shell generica, test arbitrario del repository o Goose viene eseguito.
- I controlli dinamici sono assenti: il registry accetta soltanto implementazioni trusted già presenti.
- Il secret scan è euristico e non sostituisce scanner dedicati e review.
- Il publisher del verifier è stato esercitato end-to-end soltanto su un bare remote temporaneo e provider fake; nessuna prova live dei permessi publisher PAT è stata verificata. La receipt fixed-byte della PR #173 è una prova separata e circoscritta.
- `poll-once` è one-shot; `poll-bounded` è un loop foreground opt-in, limitato a 10 cicli e 600 secondi, senza claim/prepare né servizio in background. La lettura dell'albero inbox usa output NUL-delimited e streaming con limite di byte; viene applicato anche un limite al numero totale di entry prima di leggere i blob dei task. Il preflight dei comandi Goose legge stdout/stderr in streaming, applica un limite combinato di 64 KiB e termina il process group in caso di overflow o timeout. Se il processo CLI termina lasciando discendenti con stdout aperto, il timeout del preflight termina comunque l'intera sessione di processi.
- Il codice non costituisce isolamento OS da processi con lo stesso UID: Goose potrebbe accedere alle risorse dell'utente Termux principale. Il rischio è stato accettato il 3 dicembre 2026 soltanto per un eventuale test sintetico controllato; non autorizza invocazioni, task reali o uso continuativo. Il kill switch resta chiuso.
- Il kill switch statico blocca l'esecuzione prima di policy load, accesso Git e subprocess. Solo dopo l'apertura autorizzata dei gate il percorso esecutivo legge `KAI_ROUTER_KEY` dall'ambiente, non da file, la valida e la passa al processo Goose; il token non entra nel prompt, provider descriptor, receipt o log. Il server MCP rimuove la variabile all'avvio.
- Nessun task può modificare la policy, scegliere il binario Goose, ampliare lo scope o autorizzare merge/deployment.
- Stato live 7 dicembre 2026: PR #90/#91, #93–#106, #111, #114, #117 e #122 restano open/draft/non-merged. La catena #91 → #93 → #94 → #95 → #96 → #97–#106 → #111 → #114 → #117 → #122 è riallineata con merge commit non-forzati; tutte le PR della linea risultano mergeable. CI sulle head modificate è verde; per #122 head `25fedadbdf2844e59b974f365066e1e32931ac82`, push #47785890141 e pull_request #47785899439 success. #106 aggiunge l'ispezione read-only dei claim; #111 prepara un profilo temporaneo con estensioni disabilitate; #114 contiene un harness loopback sintetico non eseguito su Termux. `GOOSE_INVOCATION_GATE_PASSED` e `GOOSE_EXECUTION_GATE_PASSED` restano false. Nessuna invocazione Goose o esecuzione di task remoto è autorizzata o avvenuta.


### Limite del listing dell'albero Git

Il builder della workspace legge ora l'output di `git ls-tree` in streaming e applica il limite di metadati durante la lettura, anziché catturare l'intero output e controllarlo soltanto dopo. In caso di overflow, timeout o errore di lettura termina best-effort l'intera sessione del processo Git. Questo limita la memoria usata per un albero remoto eccessivamente grande; non costituisce isolamento OS.


### Cleanup dei discendenti nel listing inbox

Il reader bounded dell'albero inbox avvia Git in una nuova sessione e, in caso di timeout, overflow o errore di lettura, termina il process group anche se il processo Git padre è già uscito lasciando stdout aperto. La terminazione resta best-effort e non è isolamento OS.

### Ispezione recovery (read-only)

`inspect-recovery TASK_ID` non richiede `--policy` e non legge l'inbox. Legge soltanto l'eventuale receipt `.git/tab-state/TASK_ID.json` se privata, regolare, bounded e priva di symlink; interroga il solo ref remoto di claim con `git ls-remote`. Exit code 0 indica nessun claim o receipt/ref coerenti; exit code 1 richiede revisione umana; exit code 2 indica errore d'ispezione. Nessun risultato autorizza resume, cleanup, retry o takeover.

## Gate di invocazione separato dal task execution

Il harness loopback della PR #114 è codice preparato, non un test già eseguito su Termux. La PR #115 aggiunge `GOOSE_INVOCATION_GATE_PASSED = False` e lo controlla prima di qualsiasi metadata probe standalone o smoke subprocess. I flag one-shot `--authorize-synthetic-smoke` e `--acknowledge-unconfined-risk` sono necessari ma non sufficienti: finché il gate statico comune alle invocazioni resta falso, il binario Goose non viene invocato. Il comando metadata standalone richiede `--authorize-metadata-preflight` e `--acknowledge-unconfined-risk`; anche questi flag non aprono il gate statico. Questo gate non apre `GOOSE_EXECUTION_GATE_PASSED` e non autorizza task remoti.

### Metadata-only Goose CLI preflight — gate chiuso

Il codice `goose_metadata_preflight` ammette soltanto `--version` e `run --help` sul binario hash-pinned; avvia comunque il binario e quindi conta come invocazione.

Esempio CLI, utilizzabile soltanto dopo il superamento documentato del gate e una distinta autorizzazione one-shot:

    python -m coordination.worker.goose_metadata_preflight \
      --goose-bin /absolute/path/to/goose \
      --authorize-metadata-preflight \
      --acknowledge-unconfined-risk

Il comando passa da `require_goose_invocation_gate()`; `GOOSE_INVOCATION_GATE_PASSED = False` blocca attualmente il probe anche quando i flag sono presenti. Nessuna invocazione è stata eseguita da questa tranche.


## Stato live aggiornato — 7 dicembre 2026

La PR [#122](https://github.com/FrancescoCognome/termoose/pull/122) integra gate comune, metadata CLI, diagnostica bounded, endpoint loopback e CA/TLS Termux. Head `074dba66064cbbd24b8de35ff73ec03eef226216`; CI push #47718303497 e pull_request #47718307628 success (router 102/102, TAB worker 217/217). PR #122 è draft e stacked sulla #117; la dipendenza a monte #93 è diverged rispetto alla head corrente #91 (60 ahead / 12 behind). Non è pronta per merge in main. I gate restano chiusi e nessuna invocazione Goose o task remoto è stata eseguita.


### Confine del metadata-only preflight

Il modulo `goose_metadata_preflight` ammette esclusivamente `--version` e `run --help` sul binario hash-pinned v1.60.2 in staging. Avvia comunque il processo Goose, quindi è soggetto al gate comune d'invocazione e alle due conferme one-shot CLI; non legge task, provider o prompt e non apre il gate di task execution.


## Stato live finale — 7 dicembre 2026

PR [#122](https://github.com/FrancescoCognome/termoose/pull/122), head `ff6dafb4338504d9dd1dd1fa4eeca1e08ed67773`, draft/open/mergeable, base immediata #117. Compare base #117 → head: 38 ahead / 0 behind. CI sulla head esatta: push [#47718773735](https://github.com/FrancescoCognome/termoose/actions/runs/47718773735) e pull_request [#47718780410](https://github.com/FrancescoCognome/termoose/actions/runs/47718780410), entrambe success; validator 227 file (71 Python, 8 shell), router 102/102, TAB worker 217/217.

La catena upstream resta bloccata dalla divergenza #93 rispetto alla head corrente #91 (60 ahead / 12 behind) e presenta conflitti a tre vie in quattro file. Compare diretto `main` → head #122: 876 ahead / 11 behind, diverged. #122 non è una PR autonoma verso `main`; nessun merge è stato eseguito. Le PR #112, #113, #115, #116, #118, #119, #120 e #121 sono chiuse senza merge dopo il consolidamento dei contenuti applicabili; #117 resta aperta/draft come base della #122.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. Nessuna invocazione Goose, task remoto, deployment o modifica runtime Termux/Android è stata eseguita.


## Verifica CLI synthetic smoke — 7 dicembre 2026

`goose_synthetic_smoke.main(argv)` accetta ora un argv esplicito per test deterministici dell'entrypoint. I test verificano che:
- anche con entrambi i flag one-shot presenti, il gate statico chiuso blocchi il comando prima di UID inspection, metadata preflight e runner;
- l'assenza dei flag richiesti venga rifiutata da argparse prima di chiamare il runner.

Questi test usano mock; non avviano il binario Goose e non aprono alcun gate. La modifica è nella PR [#122](https://github.com/FrancescoCognome/termoose), head `39c62ed1be3e61fd9b09303cab4d96d4d2aba8f1`; CI push #1196 e pull_request #1197 entrambe success.

## Decisione D-025 — early alpha su Termux principale (7 dicembre 2026)

Il target operativo è il Termux principale, con rischio same-UID accettato consapevolmente ma senza dichiarare sandbox o isolamento OS. Non si perseguono VM, PRoot, Nix-on-Droid, FluxLinux, profili Android alternativi o runner remoti. D-024 resta sospesa per il blocco del bootstrap Termux nel profilo secondario.

Questa decisione non apre `GOOSE_INVOCATION_GATE_PASSED` né `GOOSE_EXECUTION_GATE_PASSED`: entrambi restano False. L'autorizzazione del 3 dicembre era limitata al task sintetico `TAB-20261203-001`; il preflight si fermò prima dell'avvio Goose e il task rimase claimed senza receipt di esecuzione. Prima di ogni nuovo tentativo è necessaria l'ispezione read-only del claim e una nuova autorizzazione one-shot. Nessun task reale, polling esecutivo o pubblicazione è autorizzato da quella prova.


## Android bridge read-only protocol and Termux transport — 9 dicembre 2026

`android_bridge.py` definisce un client opzionale per le sole operazioni `status` e `isolated_probe`. `android_bridge_transport.py` aggiunge il trasporto Termux foreground-Activity: invoca esclusivamente l'Activity manager fornito da Termux (`$PREFIX/bin/am`) verso il componente debug noto. Non usa `/system/bin/am`: da Android 14 il binario di sistema richiede il package privilegiato `com.android.shell`, mentre il wrapper Termux opera nel contesto app Termux., con azione ed extra fissi, senza shell e senza command/path payload. Attende la risposta in `$HOME/.cache/termoose/android-bridge/responses/<request-id>.json`.

Il client genera request ID e nonce casuali per richiesta, applica TTL massimo 30 s, timeout predefinito 25 s (massimo 25 s), request ≤1 KiB e response ≤4 KiB. Il trasporto serializza le richieste con lock, valida la catena directory, rifiuta symlink e file non privati, legge solo file regolari dell'UID Termux e rimuove la risposta dopo la lettura. Il peer Android consuma una sola volta la coppia request ID/nonce. L'UID host è ricavato localmente da `os.getuid()`; la risposta remota contiene soltanto UID isolato, PID e versione del servizio.

I test `tests/coordination/test_android_bridge.py` e `test_android_bridge_transport.py` usano trasporti e launcher mock. La prova device read-only sulla build companion #167 ha confermato il round-trip completo Python CLI → Activity → Termux RunCommand → isolated service → response writer/file → Python CLI; il servizio restituisce soltanto metadata protocollo v1.

Il trasporto richiede Termux in foreground perché Android può bloccare l'avvio di Activity da background. Non è integrato nella CLI/orchestrator e non abilita task, workspace, Goose, polling o pubblicazione. Issue di tracciamento: [#145](https://github.com/FrancescoCognome/termoose/issues/145). I gate Goose e task execution restano chiusi.


### Comando read-only

Dalla root del checkout Termoose, con Termux in foreground e il debug companion APK installato:

```bash
python -m coordination.worker.android_bridge_cli isolated_probe
```

Il comando avvia soltanto il probe Android e stampa UID host/isolato, PID e versione protocollo. Non richiede `--repo` o policy, non legge l'inbox e non esegue task. `status` è disponibile come alternativa diagnostica. La prova read-only sulla build #167 è riuscita; la relativa autorizzazione one-shot è consumata. Non ripetere il probe senza una nuova autorizzazione.

## Provider e workspace MCP — 10 dicembre 2026

Il profilo temporaneo di esecuzione, quando i gate saranno separatamente approvati:

- crea un provider descriptor senza segreto per `kai_router`, endpoint `127.0.0.1:8080/v1/chat/completions`, autenticazione obbligatoria tramite `KAI_ROUTER_KEY`;
- prima dell'intake invia un token dummy a `GET /v1/models` e richiede HTTP 401; soltanto dopo invia il token runtime e richiede il modello `kai-router`. Questo rifiuta il router storico non autenticato prima di trasmettere il token reale;
- crea una sola estensione MCP stdio con cinque strumenti filesystem circoscritti alla workspace, senza shell, process execution, Git, rete o credenziali;
- rispetta include locale/task, deny paths, limiti 64 KiB read / 256 KiB write, `max_changed_files` della policy e massimo 100 directory create;
- rimuove `KAI_ROUTER_KEY` dall'ambiente del processo MCP.

Il preflight verifica autenticazione e modello, non la configurazione live `KAI_CLOUD`: il router mantenuto ha cloud disabilitato per default, ma non si dichiara che una specifica istanza live sia local-only. Inoltre il processo Goose mantiene lo stesso Android app UID Termux e accesso rete non confinato: non è sandbox OS né egress firewall.

Il router mantenuto richiede un token di almeno 32 caratteri ASCII senza spazi; la configurazione live storica acquisita in precedenza non soddisfa questo contratto. Serve una separata attività autorizzata di deployment/configurazione e token provisioning. Nessuna modifica runtime è stata eseguita.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano chiusi. Nessun metadata preflight, synthetic smoke, Goose, task remoto, pubblicazione o deployment è stato eseguito in questa tranche.


### Bundle R3.5 — R5 private report storage

Il bundle pin-nato per la tranche R5 è `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-11-r3.5.json`: source commit `21624cc8e4eb9c5b5f360943da97e8d394fc1c14`, worker tree `7c790bfa4c97ca9656bfc8a73a9b85d3ed9d9388`, 28 moduli Python / 392.110 byte. Include `audit_report_store.py` e la CLI aggiornata; doctor verifica le primitive dir_fd/fsync richieste e self-test esegue un round-trip sintetico save/list/load/delete in HOME temporanea. La CI include un dry-run del manifest R3.5 contro i pin Git. Il bundle è preparato nel repository; non è installato né attivato su Termux.


### Profili runtime auditor — R3.5.3 installata, non attivata

Il doctor e il self-test distinguono ora due profili, senza fallback tra le capability:

- `--doctor --profile audit-only` controlla Python/Git, no-follow, apertura directory, open relativo a directory descriptor, scandir su descriptor, metadata no-follow, timestamp nanosecondi e cleanup dei process group. Non richiede le primitive usate esclusivamente dallo store R5.
- `--self-test --profile audit-only` crea un repository Git sintetico temporaneo, esegue due audit, verifica HEAD/index/fixture invariati e rimuove la fixture. Non crea né usa HOME report-store e non salva, elenca, carica, elimina o ripulisce report.
- `--doctor --profile full` e `--self-test --profile full` restano i default e mantengono tutti i controlli R5, incluso hard-link atomico no-overwrite. Su Termux dove manca `os.link(..., dir_fd=...)` il profilo full deve restare `blocked`.

Il profilo audit-only non certifica la persistenza R5. Il manifest corrente R3.5.3 dichiara `doctor_profile=audit-only`, `self_test_profile=audit-only` e `report_persistence=disabled`; il PR verifier usa il bundle trusted separato e richiede entrambi i preflight prima di preparare una worktree. Il profilo full/report-store resta invariato e fail-closed in assenza di hard-link dir_fd. Su Termux R3.5.3 è installata in directory versionata e i nove moduli sono stati verificati tramite hash; doctor audit-only 9/9 e self-test audit-only 5/5 sono passati. L'installazione non equivale ad attivazione: il bridge non è ancora attivato. La CI è eseguita esclusivamente nel repository pubblico; la CI pubblica non valida i componenti privati del verifier.

## Coerenza tra report ed exit code — 13 dicembre 2026

Il runner trusted non considera sufficiente un JSON formalmente valido: verifica anche che l'exit code del processo corrisponda allo stato dichiarato nel report. La mappatura è centralizzata in `report_exit_code_matches` e riutilizzata dal verifier, evitando regole duplicate.

| Operazione | Stato report | Exit code atteso |
|---|---|---:|
| audit | passed | 0 |
| audit | findings | 1 |
| audit | blocked | 2 |
| doctor / self-test | passed | 0 |
| doctor / self-test | findings o blocked | 2 |

Una discrepanza rende l'operazione `blocked`, scarta il report come risultato utilizzabile e impedisce al verifier di avviare profili di test o pubblicare quel report. `pr_verifier_cli.py` ripete il controllo prima di ogni effetto successivo, come difesa aggiuntiva.

Sono state aggiunte regressioni per le discrepanze nelle tre operazioni e per il blocco di test/pubblicazione nel verifier. Il 13 dicembre 2026, su Termux, sono stati eseguiti i due moduli mirati `tests.coordination.test_pr_audit` e `tests.coordination.test_pr_verifier_cli`: 21 test superati, 0 failure, 0 error. Il primo tentativo aveva evidenziato la creazione di bytecode cache nel package trusted; il bootstrap ora imposta `sys.dont_write_bytecode = True` prima dell'importazione. La ripetizione dei test sul commit `50cde1e7a3e993b18ccde3c97792d00c0daf6f82` è riuscita. Non è stata avviata CI privata; la validazione automatica resta esclusivamente nel repository pubblico e non copre i componenti privati del bridge.


## Cache bytecode nel package trusted

Il verificatore ammette una directory `__pycache__` soltanto nei livelli `coordination/` e `coordination/worker/`, verificandone tipo, proprietario e permessi privati. Il contenuto delle cache non è considerato attendibile e non viene enumerato né eseguito. Prima di importare il package, il processo figlio imposta `sys.pycache_prefix = os.devnull` e `sys.dont_write_bytecode = True`: le cache locali preesistenti non vengono lette e non vengono create nuove cache nel package installato. I moduli sorgente restano sottoposti ai controlli di tipo, ownership, permessi, hard-link e dimensione.

È stato aggiunto un test sintetico con bytecode timestamp-based valido ma obsoleto, mantenendo invariati dimensione e timestamp del sorgente, per verificare che venga eseguito il sorgente fidato. La regressione è stata eseguita su Termux insieme ai test mirati del verifier: 22 test superati, 0 failure, 0 error.

## Intake PR selettivo — aggiornamento 13 dicembre 2026

Il client `pr_queue.py` usa GitHub GraphQL read-only invece del REST listing completo delle PR. La query richiede soltanto numero/titolo/URL, stato draft, label e riferimenti base/head; non scarica body, descrizioni estese o altri campi non necessari. La query è limitata a 4 risultati, con la quarta come sentinella oltre il budget operativo CLI di massimo 3; le label sono limitate a 20 per PR. La risposta resta limitata a 1 MiB. Errori GraphQL, shape inattese, label paginate, risposta oltre il limite, superamento del budget o una pagina PR successiva non letta bloccano l'intake prima di worktree/preflight. Non viene aumentato il limite byte e non si considera completa una coda troncata.

La selezione continua a validare `tab:ready`, PR open/draft, repository base/head identico all'allowlist, base-ref consentita, branch prefix ammesso e SHA esatti. Il client non esegue codice e non muta GitHub. La compatibilità effettiva dell'endpoint GraphQL con il PAT fine-grained su Termux resta da verificare con un successivo tentativo read-only autorizzato; nessun test API live è stato eseguito da questa modifica.


## Diagnostica API del publisher

Gli errori HTTP del publisher riportano soltanto metodo, endpoint logico, status, request ID GitHub e messaggio JSON GitHub normalizzato e limitato. Path grezzi, query, header, token e body arbitrari non vengono esposti; valori che corrispondono a PAT vengono redatti. In caso di uncertain, prima di riprovare verificare lo stato remoto di commenti e label con una lettura separata.
