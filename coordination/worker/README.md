**Percorso PR-pinned:** il verifier ChatGPT-led usa `pr_verifier_cli.py` per elaborare una sola PR selezionata esplicitamente con `--pr-number`, `--expected-base-sha` e `--expected-head-sha`; non usa la coda multi-candidate. Il GET REST è anonimo sul repository pubblico e valida numeric repository ID, owner/name, stato open/draft, ref consentiti e SHA esatti. Il vecchio intake GraphQL `tab:ready` resta disponibile nel percorso legacy `pr_queue.py` / `pr_queue_cli.py`, ma non seleziona candidati per il verifier PR-pinned. `pr_worktree.py` prepara un worktree detached sul commit esatto; `pr_audit.py` invoca un auditor trusted installato separatamente. `tab_devtools.py` espone profili fissi, ma il kill switch locale OS/egress resta `False`; `--check-profile` e `--execute-checks` da soli non possono aprire il gate.

**Protocollo e catalogo PR cluster:** `pr_cluster_protocol.py` contiene parsing JSON con rifiuto delle chiavi duplicate e correlazione request/receipt dopo la validazione separata degli schemi. `pr_cluster_operations.py` registra quattro ID del cluster audit-only (`snapshot`, `prepare_audit`, `audit_trusted`, `reconcile_receipt`) più il publisher receipt-only come quinta capability; tutti hanno `dispatch_enabled=False`. Snapshot/reconcile sono metadata-only, prepare/audit sono stage locali read-only, mentre publish è mutativo, grantable solo separatamente e protetto da policy locale default-disabled. `pr_cluster_snapshot.py` acquisisce una sola PR esplicitamente fissata; `pr_cluster_prepare.py` espone ora `preflight_pinned_request()` (snapshot/tree bounded, pin Git e doctor/self-test senza token/fetch/workspace PR) e `materialize_prepared_workspace()` (token READ e fetch trusted/workspace detached soltanto dopo un preflight tipizzato valido). `prepare_audit_workspace()` resta wrapper compatibile e mantiene un unico lease HOME durante le due fasi. `pr_cluster_audit_stage.py` verifica e audita una workspace già preparata senza rete o credenziali, usando una fixture sintetica temporanea nel preflight. `pr_cluster_receipt_readback.py` è un adapter separato GET-only anonimo bounded; il publisher receipt-only è implementato in moduli separati, mentre dequeue/requeue e lifecycle label restano non registrati. La PR #241 ha integrato un consumer locale in-process che compone gli stage; PR #359 aggiunge il routing locale foreground tramite handler statici, senza abilitare dispatch remoto. `pr_cluster_handoff.py` implementa ora l'helper puro `prepared_worktree_from_result()`: valida schema, operation ID, stato, identità repository/PR, ref+SHA, nome workspace deterministico, HEAD, flag detached/private, assenza di mutazioni GitHub, stato credenziale coerente con la modalità fetch (token scartato dopo fetch autenticato oppure nessun token letto in fetch anonimo) e metadati tree bounded; deriva `PreparedPrWorktree` soltanto da HOME locale fidato + nome verificato, senza accesso a filesystem/rete. Lo stage audit ripete i controlli reali sul filesystem. `pr_cluster_session_lock()` consente ora a un coordinatore trusted di mantenere un lease per HOME attraverso stage sequenziali; prepare e audit accettano il lease soltanto se è attivo e appartiene allo stesso HOME, processo e thread, senza acquisire flock annidati. Le chiamate standalone continuano ad acquisire autonomamente il lock. Il coordinamento resta locale allo stesso HOME e non è distribuito tra dispositivi. Il consumer è integrato dalla PR #241 e aggiornato dalla PR #246 per consumare il grant persistente locale; entrambe sono integrate in `main`. Resta un consumer locale foreground con grant esplicito. PR #359 aggiunge il routing locale statico V1-A/V1-B; non abilita dispatch remoto o capability automatiche.

**Prova ristretta:** il comando manuale approved smoke introdotto dalla PR #172 è in `bridge_smoke_cli.py`. La prova associata alla PR #173 ha completato su Termux l'esecuzione dei soli byte approvati dal blob SHA fissato e la pubblicazione della receipt GitHub. Una successiva prova B2 sulla PR #203 ha prodotto la receipt #7913079761 (`passed`, Android) sullo stesso blob approvato. Entrambe dimostrano soltanto un round-trip fixed-purpose, non l'esecuzione sicura di codice PR arbitrario, test/build generici, polling o dispatch. Entrambe le PR di prova sono state chiuse senza merge.

**Credenziali e publisher:** nel percorso PR-pinned i GET REST di PR/commit/tree sono anonimi; il READ token è letto dopo il preflight e passato soltanto al processo Git fetch; i riferimenti applicativi vengono rimossi prima dell'audit, senza garanzia di zeroizzazione fisica della memoria Python. L'auditor trusted e gli eventuali test non ricevono token. Il percorso legacy GraphQL può usare il READ token anche per l'intake. Nel percorso legacy V1, il PAT publisher è separato ed è letto soltanto con `--publish-report`, che resta un'azione esplicita e mutativa: il vecchio publisher può creare un commento redatto e rimuovere `tab:ready`; non è receipt-only. Il nuovo publisher PR-cluster è separato e non esegue label operation. L'allowlist locale limita endpoint, metodi e payload, ma il permesso GitHub `Issues: write` resta repository-wide. Il preflight verifica file, formato e permessi locali, non i permessi API effettivi. Per la procedura operativa e il setup dei token consultare `docs/TAB/BRIDGE.md`.

**Approved bridge smoke manuale:** il comando resta one-shot, foreground e fixed-byte. Dopo il read-back positivo della receipt rimuove `tab:ready`; l'esito del cleanup è separato da quello della receipt. Se dopo una DELETE ambigua il read-back rileva un head race, l'esito è `head_changed` (esito incerto, da riconciliare manualmente); non viene mai eseguita una POST automatica di riaccodamento. Il riaccodamento è una capability separata, non registrata e subordinata a nuovo preflight e grant autonomo. La sequenza GET→POST non è atomica. Lock e marker proteggono soltanto processi sullo stesso HOME e richiedono riconciliazione manuale dopo errori/crash; non coordinano dispositivi diversi.

**Limiti:** per default il verifier è read-only. I profili generali eseguirebbero codice del commit PR sotto lo stesso UID Termux: ambiente ridotto, timeout e worktree non sono sandbox OS e non isolano l'egress generale. Il publisher non offre upload generale di artefatti. L'Android companion bridge è separato e fixed-purpose; la sua evidenza va consultata nella scheda dedicata.

**Approved bridge smoke manuale:** `bridge_smoke_cli.py` espone un comando manuale separato dal PR verifier. Accetta una sola PR draft `tab:ready` su `main`, vincolata allo SHA head indicato esplicitamente; legge dal commit esatto soltanto `tests/bridge_smoke/smoke.py` e ne verifica il Git blob SHA approvato `f42fc4630badf6df64906644c733737524ac0e88`. Prima di preparare la worktree o eseguire il payload legge e valida localmente entrambi i file token (ownership/permessi/formato). Questo controllo non verifica il permesso GitHub `issues:write` del publisher PAT: non viene eseguita una scrittura di prova. Se il token è formalmente valido ma non può creare commenti, lo smoke potrebbe essere già stato eseguito e la receipt non pubblicata; il marker persistente bloccherà il retry automatico e servirà riconciliazione manuale. Esegue quei byte soltanto con Python `-I -S -`, nonce casuale, directory temporanea, ambiente senza credenziali, timeout di 5 secondi e output esatto limitato a 256 byte. Prima di ogni esecuzione acquisisce un lock esclusivo locale e crea in `$HOME/.config/termoose/smoke-attempts/` un marker persistente per PR/base/head. Il lock impedisce invocazioni simultanee sullo stesso HOME; il marker sopravvive a errori e crash e blocca ogni retry automatico, anche se la receipt non è stata pubblicata. Il marker è in `$HOME/.config/termoose/smoke-attempts/<sha256(identity)>.started.json`, dove `identity` concatena repository, numero PR, head SHA e base SHA separati da newline: dopo aver verificato manualmente PR, SHA, stato dello smoke e receipt, e solo a processo terminato, si può rimuovere **quel solo file**; se l'esito non è dimostrabile, lasciarlo al suo posto. Non rimuovere il file `.lock`. Il meccanismo coordina un solo HOME locale e non è un lock distribuito tra dispositivi. Anche il controllo remoto della receipt (`GET` commenti seguito da `POST`) non è atomico: due dispositivi distinti potrebbero superare contemporaneamente il controllo e avviare entrambi lo smoke prima che una receipt sia visibile. Non invocare la stessa revisione PR da dispositivi diversi; questa implementazione non garantisce exactly-once distribuito. Pubblica una receipt redatta e verifica il commento con un read-back esatto di marker e body, sia dopo una risposta POST riuscita sia dopo un esito ambiguo; non ripete mai automaticamente il POST. Verifica nuovamente la PR e rimuove `tab:ready` soltanto dopo il read-back positivo. Anche il publisher dei report usa read-back bounded per riconciliare il commento e la DELETE. Se il read-back dopo DELETE rileva un head race, l'esito è `head_changed` (esito incerto, da riconciliare manualmente): non viene mai eseguita una POST automatica di riaccodamento. Il riaccodamento resta una capability separata, non implementata/registrata e subordinata a nuovo preflight, grant autonomo e decisione umana. Il cleanup è riportato separatamente (`removed`, `already_absent`, `head_changed`, `failed`) e non invalida la receipt già verificata. Non esegue altri file della PR, non apre il gate generale TAB/Goose e non abilita polling o dispatch. I test mock/offline coprono pin, token mancante prima dell'esecuzione, serializzazione locale, persistenza dopo interruzione, SHA discordanti, receipt esistente e pubblicazione; non sostituiscono la prova Termux. 

**Componenti legacy:** il task inbox JSON, claim, orchestrator V1-B–V1-AC e adapter Goose V1-AD sono conservati per provenienza/riuso selettivo. Goose resta hard-disabled e non è necessario al percorso standard.

**Dettaglio implementativo del PR verifier (contratto PR-pinned):** `pr_verifier_cli.py` richiede numero PR e SHA completi di base/head; verifica prima l'identità della PR via un singolo GET REST senza redirect e poi risolve il tree head con `GET /git/commits/{head_sha}` seguito da `GET /git/trees/{tree_sha}?recursive=1`. Il preflight bounded rifiuta tree troncati, path assoluti o traversal, componenti `.git`, symlink, submodule e modalità non regolari; applica limiti di entry, file, byte, profondità e lunghezza path. Dopo il fetch confronta lo SHA tree effettivo con quello del commit e verifica che la materializzazione worktree rispetti conteggi, byte e limiti, incluse le directory.

Il verifier richiede il pin dell'eseguibile Git locale `~/.config/termoose/trusted-git.json` (schema `TAB-trusted-git-v1`): path assoluto canonico del binario denominato `git`, SHA-256 e versione esatta. Il probe `trusted_git_probe.py` non scrive configurazioni e dichiara `provenance_verified: false`, ma per ottenere la versione esegue il candidato con `git --version`: prima di lanciarlo va verificato manualmente che il path punti al binario autentico del pacchetto Termux Git. Il probe non può garantire l'assenza di effetti collaterali di un eseguibile non attendibile. Il pin copre il solo eseguibile `git`, non gli helper esterni (per esempio `git-remote-https`) né le librerie dinamiche: il proprietario deve verificare la provenienza e l'integrità del pacchetto Termux Git completo e delle sue dipendenze prima di predisporre il pin. Il fetch usa `--depth=128` su mirror nuovi oppure una sola `--deepen=128` per invocazione su mirror già shallow, senza `--unshallow`; applica limiti OS per Git, monitor dei budget object DB/worktree e riserva disco minima; il superamento di un limite produce `blocked`, senza cleanup o retry automatici. Il percorso Git pin-nato viene propagato anche a doctor, self-test e auditor: il processo figlio riceve un `PATH` costruito con la directory dell'eseguibile verificato in prima posizione, senza fallback al `PATH` ambientale. L'auditor trusted e il controllo del diff hanno limiti di processo separati. Il READ token è letto soltanto dopo i preflight, passato al Git fetch e rilasciato prima dell'audit; auditor e test non lo ricevono.

Il verifier legacy resta read-only lato GitHub per default. `--publish-report` è un opt-in separato del percorso V1 che legge il PAT publisher e può pubblicare un commento redatto e rimuovere `tab:ready`; non è receipt-only né parte del percorso PR-pinned minimo. Il nuovo publisher receipt-only è una capability distinta, default-disabled e senza label operation. I profili `tab_devtools` richiedono `--check-profile` e `--execute-checks`, ma il kill switch OS/egress resta hard-disabled: il codice PR non viene eseguito. Same-UID/egress non sono isolati da una sandbox OS. Nessun polling, dispatch generale o Goose è attivato. Per limiti operativi, prerequisiti e gate residui consultare `docs/TAB/BRIDGE.md` e `docs/TAB/FIRST_CLUSTER_DESIGN.md`.

## Secret scanner — triage e classificazione

Il secret scanner mantiene i pattern per credenziali note e l'euristica high-entropy. La classificazione strutturale riconosce soltanto contesti specifici: ref Git, riferimenti a file/artefatti, URL, espressioni di codice non letterali e il marker sintetico esatto `synthetic-no-secret` (eventualmente preceduto da `termoose-`), ammesso soltanto come valore completo; una sottostringa non esenta il candidato. Le assegnazioni credenziali letterali restano prioritarie; i candidati ambigui continuano a produrre finding. Non vengono usate allowlist globali o esclusioni per intere directory. I valori di fixture ad alta entropia sono costruiti a runtime, non incorporati come stringhe lunghe nel sorgente.

Il triage della PR #149 e l'audit read-only della PR #154 del 14 dicembre restano evidenze storiche: R3.5.3 ha usato il vecchio pin dello scanner e ha restituito `findings`, quindi non verifica la nuova logica scanner della PR #154. Il riepilogo R4 e i limiti dell'evidenza sono in `docs/TAB/AUDITOR.md`. Una nuova verifica richiede un bundle trusted pin-nato aggiornato.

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

Il prune è manuale e limitato ai report più vecchi della retention indicata; nessuna cancellazione automatica all'avvio. Non vengono caricati report o dati su servizi remoti. Design e stato implementativo consolidati: `docs/TAB/AUDITOR.md`. CI sulla head `9c868f525787a19082ff45090e9a638cc05e00b7` superata: push #2127 e pull_request #2128 SUCCESS, inclusa la regressione dry-run del bundle R3.5. Non è stato installato o attivato su Termux.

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


## Snapshot storico — 7 dicembre 2026 (non rappresenta lo stato corrente)

La tranche storica documentava il gate comune, la CLI metadata-only, la diagnostica bounded, gli endpoint loopback e il supporto CA/TLS per Termux. La relativa catena di integrazione era ancora in sviluppo e non costituiva un'autorizzazione al merge o all'esecuzione. Nessuna invocazione Goose o attività remota è attestata da questo snapshot.


### Confine del metadata-only preflight

Il modulo `goose_metadata_preflight` ammette esclusivamente `--version` e `run --help` sul binario hash-pinned v1.60.2 in staging. Avvia comunque il processo Goose, quindi è soggetto al gate comune d'invocazione e alle due conferme one-shot CLI; non legge task, provider o prompt e non apre il gate di task execution.


## Snapshot storico finale — 7 dicembre 2026 (non rappresenta lo stato corrente)

La tranche storica documentava una validazione statica e test sintetici per il worker, il router e il flusso TAB. Questi risultati descrivono esclusivamente il perimetro di test allora eseguito e non certificano il runtime Termux/Android, l'isolamento OS o l'autorizzazione all'esecuzione remota.

I gate di invocazione Goose e di esecuzione dei task sono distinti: il superamento di test sintetici non li apre. Nessuna invocazione Goose, attività remota, distribuzione o modifica del runtime Termux/Android è attestata da questo snapshot.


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

Il client genera request ID e nonce casuali per richiesta, applica TTL massimo 30 s, timeout predefinito 25 s (massimo 25 s), request ≤1 KiB e response ≤4 KiB. Il trasporto serializza le richieste con lock, valida la catena directory, rifiuta symlink e file non privati, legge solo file regolari dell'UID Termux e rimuove la risposta dopo la lettura. L'output del launcher Activity è acquisito incrementalmente e interrotto oltre 8 KiB; il limite viene applicato durante la lettura, non dopo aver bufferizzato tutto lo stdout. Il peer Android consuma una sola volta la coppia request ID/nonce. L'UID host è ricavato localmente da `os.getuid()`; la risposta remota contiene soltanto UID isolato, PID e versione del servizio.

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


**Receipt v1:** `pr_cluster_receipt_transport.py` implementa envelope canonico, parsing e correlazione puri. `pr_cluster_receipt_readback.py` aggiunge l'adapter GET anonimo bounded per una PR selezionata: cinque pagine da 100 commenti al massimo, response byte-bounded, Link URL verificati, nessun redirect e nessun header Authorization. Il risultato distingue found/missing/conflict/incomplete/blocked e conserva `provenance=self-reported`. L'ID `tab.pr.reconcile_receipt.v1` resta metadata-only e `dispatch_enabled=False`; il consumer audit-only non pubblica. Il publisher receipt-only separato è implementato in `pr_cluster_receipt_publisher.py` e `pr_cluster_publish_consumer.py`, con grant singolo `tab.pr.publish_receipt.v1`, policy locale default-disabled, un POST e read-back GET-only; resta non-dispatchable; è stato verificato live due volte su Termux il 28 dicembre (#311 e #323), ciascuna con autorizzazione one-shot autonoma, un POST e read-back GET-only successivo. Nessun ulteriore uso del PAT è autorizzato.

## Consumer locale audit-only del cluster PR

`pr_cluster_consumer.py` espone `run_audit_only_cluster()` come coordinatore esplicito in-process: valida una request già fornita dal chiamante locale, acquisisce un solo lease HOME, invoca prepare, handoff e audit nell'ordine canonico e costruisce la receipt locale v1 con il builder puro. Il lease viene passato a entrambi gli stage; non si eseguono snapshot duplicati perché prepare include già il preflight pinned.

La funzione non legge una coda, non scarica richieste, non effettua polling, non espone CLI/dispatcher e non pubblica receipt. Richiede un grant locale già confermato e registra il claim e gli outcome nel ledger SQLite. Il chiamante deve fornire localmente request, selezione repository, validator degli schemi, ID receipt e timestamp. Il client GitHub deve essere anonimo; il solo accesso remoto è quello GET bounded già implementato da prepare. Gli effetti locali restano la workspace privata bounded e la fixture sintetica temporanea del doctor/self-test.

La receipt resta in memoria e `provenance=self-reported`; non è attestazione del dispositivo. In caso di blocco del prepare, la receipt registra il solo outcome prepare. Un errore di handoff diventa un outcome audit `blocked`, senza retry. Se la validazione iniziale, il lock o la costruzione della receipt falliscono, il consumer restituisce `blocked` senza inventare una receipt.

Il consumer audit-only è un seam locale manualmente invocabile, non una capability remota: il grant è locale e monouso; non include publisher o mutazioni GitHub. Il publisher receipt-only è implementato come consumer separato con grant autonomo, policy default-disabled e `dispatch_enabled=False`.

`pr_cluster_dispatcher.py` aggiunge il routing locale foreground verso due consumer statici: la sequenza V1-A prepare→audit e l'operazione V1-B receipt-publish separata. Per V1-A il dispatcher valida la sequenza operation ID della request contro il catalogo locale; per V1-B risolve l'operation ID locale di pubblicazione, mentre il consumer receipt valida request, schema, pin e parametri; non legge una coda, non fa polling, non crea grant e non accetta handler/command/argv da richieste remote. Policy, preview, TTY confirmation, grant, lease, claim e recovery restano nei consumer esistenti.

### CLI locale V1-A — comando unico foreground

`pr_cluster_audit_cli.py` espone il comando locale one-shot V1-A: carica configurazione e schemi trusted locali, accetta soltanto repository/PR/ref/SHA espliciti e una modalità fetch tra token READ e `--anonymous-fetch`, costruisce la request canonica prepare→audit e la inoltra al dispatcher locale `dispatch_local_pr_cluster_audit()`. La CLI è manuale, foreground e monouso; richiede preview e conferma TTY `CONFERMA` legata alla sessione HOME, grant persistente e claim atomico. V1-A resta il default. La stessa CLI espone V1-B soltanto con `--anonymous-fetch --publish-receipt --accept-repo-wide-issues-write`: i flag publisher devono essere accoppiati, l'audit deve produrre una receipt completata e il publisher usa grant/preview TTY autonomi. Non espone script o path remoti, dispatch remoto o polling persistente e non passa dal legacy `pr_verifier_cli --publish-report`. La modalità anonima non legge credenziali né fa fallback autenticato. **Persistenza report:** il default resta R5 `private`, con self-test full sintetico, salvataggio del report redatto completo dopo la validazione pinned e read-back di ID/contenuto. Il flag locale `--no-report-persistence` seleziona invece il percorso senza persistenza: il preflight usa doctor e self-test `audit-only`, mentre l'audit resta il normale audit trusted read-only con le verifiche pinned. Non legge né scrive il report store e non produce un `report_id`. La selezione compare nella preview del grant, nel digest dei componenti e nell'output (`report_persistence=disabled`); non è un parametro della request GitHub. Non esiste fallback automatico tra i profili. **Evidenza Termux 27 dicembre 2026:** il prepare riuscì e l'audit storico restituì 3 findings su 9 (`findings`, exit code 1), ma i dettagli non furono persistiti; il run è consumato e non recuperabile. R5 è IMPLEMENTED/TESTED in CI ma UNVERIFIED su Termux per l'assenza di `os.link` nel runtime Python osservato. La modalità senza persistenza è un percorso di compatibilità proposto per il primo ciclo, ancora da testare su dispositivo. Nessun publisher token, POST, label, dispatch, polling o Goose. V1-B resta separata e default-disabled.

### Confine B preflight/materializzazione

Il proprietario ha approvato la separazione tra preflight_pinned_request() e materialize_prepared_workspace(). Il primo esegue verifiche bounded PR-pinned, pin Git e doctor/self-test senza token/fetch/workspace PR. Il secondo accetta il risultato tipizzato del preflight. La PR #246, integrata in main, colloca il claim durevole tra le due fasi, mantenendo un solo lease HOME.

Il ledger SQLite/TTL/clock/recovery è integrato in main dalla PR #246; session binding, preview completa e prompt terminale sono integrati dalla PR #251. CI #3225/#3226 per #246 e #51944491951/#51944654180 per #251 sono PASSED; su Termux sono passati controlli preliminari e un test temporaneo SQLite WAL/FULL, permessi e flock. Crash/power-loss, suspend/resume, concorrenza e recovery end-to-end restano non verificati. Tutti e cinque gli operation ID registrati restano `dispatch_enabled=False`; PR #359 implementa il routing locale foreground V1-A/V1-B tramite handler statici, ma non abilita dispatch remoto. Polling, operazioni label e attivazione Termux restano esclusi. Il publisher receipt-only resta default-disabled; due prove manuali live separate su PR #311 e #323 sono state completate il 28 dicembre. Ciascuna ha usato un'autorizzazione one-shot, una lettura del PAT e un solo POST, poi riconciliato con GET-only; nessun ulteriore uso del PAT è autorizzato. La CI Linux non certifica il runtime Android/Termux.


## Ledger grant persistente

`pr_cluster_grant.py` espone `preview_grant()` con TTL effettivo e policy, richiede e persiste il digest del riepilogo confermato in `issue_grant()` e implementa un ledger SQLite locale in WAL con `synchronous=FULL` e claim atomico per run. Il claim include l'identità completa della request e la sequenza ordinata degli operation ID; gli esiti di stage sono transizioni monotone e rispettano l'ordine prepare → audit. Il consumer `run_audit_only_cluster()` esegue preflight, preview, conferma locale, emissione e claim sotto lo stesso lease HOME, prima della materializzazione, quindi registra prepare/audit separatamente. La recovery `recover_abandoned_runs()` va chiamata solo sotto il lock HOME esclusivo e rende `IN_DOUBT` i run non terminali delle sessioni precedenti.

Questo codice fornisce un prompt terminale locale predefinito, non una CLI autonoma né una UI grafica. Il prompt richiede esattamente `CONFERMA`, verifica il digest e rifiuta input non interattivo senza stdin/stdout TTY. I test CI sono mock/offline. Su Termux sono passati controlli preliminari clock/boot ID e un test temporaneo SQLite WAL/FULL, permessi e flock; crash/power-loss, suspend/resume, concorrenza e recovery end-to-end restano non verificati. Consultare `docs/TAB/GRANT_PROTOCOL.md` per il contratto e i limiti.

## Publisher receipt-only — capability separata

`pr_cluster_receipt_publisher.py` espone soltanto un POST a `/issues/{number}/comments` con envelope receipt v1 validato; non espone GET, DELETE, label endpoint, metodo HTTP generico, redirect o retry. Il token è one-shot e il client non può essere riutilizzato dopo il tentativo. `pr_cluster_publish_consumer.py` congela request e receipt, acquisisce il lease HOME, verifica PR e receipt, presenta una preview per il solo publisher ID con SHA-256 della receipt esatta, richiede conferma TTY, reclama il grant vincolato al digest, ripete read-back e snapshot PR prima del token, riafferma il lease HOME prima delle credenziali e del POST, effettua un POST e riconcilia con il read-back GET-only.

`ReceiptPublisherPolicy` è trusted e locale: `allow_receipt_post` e `owner_accepted_repo_wide_issues_write` sono entrambi false per default. Il PAT ha scope repo-wide `Issues: write`; due prove live V1-B autorizzate separatamente sono state eseguite il 28 dicembre su Termux (#311 e #323): ciascuna ha usato una lettura del PAT e un solo POST commento, senza label mutation; entrambe le receipt sono state ritrovate con riconciliazione GET-only successiva e senza retry. Le due autorizzazioni sono consumate e nessun ulteriore uso del PAT è autorizzato. Il client non modifica label; dequeue/requeue restano non registrati. Il vecchio `GitHubPrReportPublisher` V1 combinato non è modificato da questa tranche.

## Session-bound grant confirmation

Il consumer non riceve più un grant ID emesso fuori banda. Acquisisce il lease HOME, inizializza e recupera il ledger, esegue il preflight e presenta al callback trusted la preview completa; solo una conferma esatta `True` consente emissione e claim nella stessa sessione. Ogni scrittura del ledger richiede il lease attivo. L'UUID di sessione è generato dal lease; i grant AVAILABLE di sessioni precedenti scadono anche sullo stesso boot e i run CLAIMED non terminali diventano IN_DOUBT. Il callback predefinito `confirm_grant_interactively()` in `pr_cluster_confirmation.py` usa `render_grant_preview()` per verificare il digest e mostrare la preview completa nel terminale; richiede esattamente `CONFERMA`, mentre EOF o qualsiasi altra risposta annullano. Non è ancora un comando CLI autonomo né una UI grafica. La tranche è integrata in main dalla PR #251 (merge `577d1f3fd61679f8659caf302ca6f58f57d28c3c`); CI PR #51944491951 e post-merge #51944654180 sono PASSED, con 818 test TAB offline.

### CLI V1-A → V1-B

La CLI V1-A resta audit-only per default. L'opzione receipt-only richiede `--anonymous-fetch`, `--publish-receipt` e `--accept-repo-wide-issues-write` nella stessa invocazione. V1-B parte soltanto dopo una receipt V1-A completata, usa un grant e una preview TTY separati e può eseguire un solo POST di commento, seguito da read-back GET-only. Nessuna label operation o retry. L'accettazione del rischio `Issues: write` è per-invocazione e non riduce lo scope repo-wide del PAT.


### Poll-once anonimo — sola lettura

Per una scansione foreground dell'inbox pubblica senza usare credenziali Git: Il comando usa un clone shallow temporaneo di `main`, senza credenziali Git, e lo rimuove all'uscita.

```bash
(
tmpdir="$(mktemp -d "$HOME/.cache/segretar-tab-pollonce.XXXXXX")" &&
trap 'cd "$HOME" && rm -rf -- "$tmpdir"' EXIT &&
env -i PATH="$PATH" HOME="$HOME" PREFIX="$PREFIX" TMPDIR="${TMPDIR:-$HOME/.cache}" LD_PRELOAD="${LD_PRELOAD:-}" LD_LIBRARY_PATH="${LD_LIBRARY_PATH:-}" ANDROID_DATA="${ANDROID_DATA:-}" ANDROID_ROOT="${ANDROID_ROOT:-}" LANG="${LANG:-C}" LC_ALL="${LC_ALL:-}" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_ALLOW_PROTOCOL=https GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=false git \
  -c credential.helper= \
  -c http.extraHeader= \
  -c http.proxy= \
  -c http.sslVerify=true \
  -c http.followRedirects=false \
  -c http.netrc=false \
  -c http.cookieFile= \
  -c http.sslCert= \
  -c http.sslKey= \
  -c http.sslCAInfo= \
  -c http.sslCAPath= \
  -c credential.interactive=false \
  clone --depth=1 --single-branch --branch main --no-tags --no-recurse-submodules \
  https://github.com/FrancescoCognome/termoose.git "$tmpdir" &&
cd "$tmpdir" &&
python -m coordination.worker.orchestrator_cli --repo "$tmpdir" --policy "/percorso/privato/tab-policy.json" \
  poll-once --anonymous-fetch --budget-seconds 120 --git-timeout-seconds 15 --max-tasks 100
)
```

La modalità accetta soltanto il remote HTTPS canonico del repository Segretar IA e il ref `main`; disabilita SSH agent, credential helper, header HTTP, netrc, cookie, client certificate, proxy e redirect. Non accetta `--prepare-task-id`: esegue soltanto un fetch bounded, legge l'inbox e valuta i task contro la policy locale. Aggiorna metadati Git locali (`FETCH_HEAD` e object database; lock temporaneo), ma non crea claim/workspace/branch/PR, non pubblica e non esegue codice. Nessun task viene selezionato automaticamente. La modalità standard autenticata resta il default per gli altri comandi.


## Scoperta PR anonima one-shot — proposta in revisione

La CLI V1-A può usare `--discover-ready --anonymous-fetch` per individuare una sola PR candidata con label `tab:ready`, senza chiedere numero PR o SHA da copiare. Il client esegue una ricerca GitHub REST anonima GET-only, limitata a quattro risultati; per ogni risultato rilegge la PR sul relativo endpoint REST e verifica repository numerico, repository base/head, stato open, draft, label, base `main`, prefisso branch e SHA completi. Risultati incompleti, più di quattro candidati o zero/più di una PR eleggibile bloccano la selezione.

La label è soltanto un filtro di scoperta, mai un'autorizzazione. La PR selezionata passa comunque al preflight pinned e alla preview/grant locale session-bound con conferma TTY esatta. La modalità richiede fetch anonimo, rifiuta token e opzioni publisher, non legge credenziali, non effettua POST/DELETE, non avvia polling, scheduler o dispatch e non esegue codice della PR. Il percorso esplicito con numero e SHA resta invariato.

Esempio foreground V1-A, senza persistenza report (profilo già usato nelle prove Termux):

```bash
python -m coordination.worker.pr_cluster_audit_cli --repository FrancescoCognome/termoose --anonymous-fetch --discover-ready --no-report-persistence
```

La modalità è one-shot: non resta in ascolto e non seleziona automaticamente una PR se la ricerca è ambigua o incompleta. La conferma locale continua a essere obbligatoria.

## Handoff manuale task publisher → PR-cluster V1-A

Il modulo `pr_task_audit_adapter.py` aggiunge il seam locale `audit_published_task_pr_once()` tra il risultato restituito da `publish_prepared_task()` e il consumer PR-cluster già esistente. Non sostituisce né duplica `run_task_once()`, il publisher, il ledger o gli stage PR-pinned.

Il chiamante deve passare il risultato trusted del publisher e il client GitHub anonimo locale. L'adapter accetta esclusivamente una pubblicazione `published / draft-pr-created` con task ID valido, branch esatto `agent/goose/<task-id>`, base/head SHA completi e URL canonico della PR nel repository allowlisted. Rilegge la PR con `get_pinned_pr()` e richiede PR open/draft, same-repository, base `main`, branch e SHA identici; poi costruisce e valida la request canonica e invoca `run_audit_only_cluster()`.

Il percorso è fissato a V1-A: fetch anonimo, nessun token READ, persistenza report disabilitata, operation IDs soltanto `prepare_audit` e `audit_trusted`. La conferma predefinita TTY `CONFERMA`, il grant session-bound e il claim durevole restano quelli del consumer. L'adapter non espone callback sostitutive per consumer o conferma.

Il prefisso `agent/goose/` viene ammesso soltanto nei parser/validator PR-pinned necessari a questo handoff e nello schema della request. La discovery `tab:ready` conserva la sua allowlist precedente; non seleziona automaticamente PR di task. Il prefisso è un nome storico del branch del publisher e **non significa che Goose sia stato invocato**.

Il modulo adapter non invoca da solo la pipeline o il publisher. La CLI foreground `task_pr_audit_cli.py` parte da un task già preparato: il claim/workspace e le modifiche devono esistere localmente, e lo stato deve essere `checks-passed`. La CLI invoca `publish_prepared_task()`, che ricarica la LocalPolicy, verifica nuovamente task/commit/manifest, diff non vuoto, scope, controlli statici e base richiesta `main` prima del push; poi collega la Draft PR al consumer V1-A. Non crea un nuovo claim né una workspace vuota. Richiede task ID esplicito, TTY, `--publish-draft`, LocalPolicy con `allow_publication=true` e `allow_goose_execution=false`. Se una fase dopo push/creazione PR è incerta, non effettua retry o cleanup automatico. Il GitTransport rifiuta un remote diverso dall'URL HTTPS canonico `https://github.com/FrancescoCognome/termoose.git`; i comandi `gh pr list/create/view` ricevono inoltre `--repo FrancescoCognome/termoose` esplicito.

Esempio (il task deve già essere preparato, modificato e controllato nella workspace locale):

```bash
python -m coordination.worker.task_pr_audit_cli \
  --repo "/percorso/checkout/termoose" \
  --policy "/percorso/privato/tab-policy.json" \
  --publish-draft \
  TAB-YYYYMMDD-NNN
```

La CLI non espone publisher receipt-only né token READ/PUBLISHER. Dopo la creazione della Draft PR, il consumer richiede la normale preview/grant TTY. Se pipeline, push, creazione PR o consumer restituiscono errore/ambiguità, il comando non ripete automaticamente e stampa soltanto un riepilogo sanitizzato. Nessun receipt POST, label operation, polling, dispatch, webhook o Goose. La CLI è implementata in revisione; nessuna prova runtime Termux è ancora stata eseguita.

**Acquisizione e ispezione sorgenti:** `source_acquire.py` / `source_acquire_cli.py` acquisiscono soltanto il target Mercury fissato, con TTY e conferma esplicita, senza eseguire il codice. `source_inspect.py` / `source_inspect_cli.py` verificano in sola lettura il manifest, i pin Git, l'inventario del tree, i permessi e lo SHA-1 di ogni blob già materializzato. L'ispezione non usa rete, non scrive file e non richiede TTY; resta locale, non grantable e non dispatchable. Nessuna delle due capability installa o avvia Mercury.

