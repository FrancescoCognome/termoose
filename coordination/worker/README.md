# TAB worker — V1-B–V1-AD

**Stato:** componenti Git-only V1-B–V1-AC e adapter Goose V1-AD sviluppati in branch stacked e ancora in revisione. Il gate statico d'invocazione è aperto in modo limitato: consente soltanto i due probe metadata esatti e il synthetic smoke fisso su loopback, sempre con flag one-shot espliciti. `GOOSE_EXECUTION_GATE_PASSED = False` mantiene invece bloccata l'esecuzione dei task; LocalPolicy, CLI e task remoto non possono aprire questo gate.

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
- **V1-AD:** adapter Goose one-shot per il profilo Termux principale. Il gate d'invocazione consente esclusivamente metadata preflight e synthetic smoke fisso; entrambi richiedono autorizzazione one-shot e presa d'atto del rischio same-UID. Il gate di esecuzione task resta hard-disabled. Lo smoke usa prompt fisso, responder OpenAI-compatible su loopback, profilo temporaneo, binario staged hash-pinned e un solo turno; non legge inbox/task e non pubblica. Il preflight rifiuta HOME simbolico; i test impediscono al task remoto di fornire grant, binario o policy.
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
- `execute TASK_ID --goose-bin /absolute/path/to/goose`: resta hard-disabled dal gate statico di esecuzione task. Per task su un inbox branch diverso da `main`, passare sempre `--task-ref <branch>` prima del sottocomando; `prepare` registra il ref e il successivo caricamento lo verifica. L'eventuale uso futuro richiederà autorizzazione one-shot del supervisore, presa d'atto del rischio same-UID e grant LocalPolicy separato.
- `python -m coordination.worker.goose_synthetic_smoke --goose-bin /absolute/path/to/staged/goose --authorize-synthetic-smoke --acknowledge-unconfined-risk`: esegue soltanto il prompt sintetico fisso verso il responder loopback. È un'invocazione reale del binario Goose, non un test CI né una sandbox; non eseguirla senza una nuova autorizzazione one-shot esplicita. Non legge task remoti e non apre il gate di esecuzione.

Esempio di verifica locale:

    python -m coordination.worker.cli validate coordination/templates/task-template.json
    python -m unittest discover -s tests/coordination -p 'test_*.py' -v

## Limiti

- Nessun task code, shell generica, test arbitrario del repository o Goose viene eseguito.
- I controlli dinamici sono assenti: il registry accetta soltanto implementazioni trusted già presenti.
- Il secret scan è euristico e non sostituisce scanner dedicati e review.
- Il publisher è stato esercitato end-to-end soltanto su un bare remote temporaneo e provider fake; nessuna pubblicazione live è stata verificata in questa tranche.
- `poll-once` è one-shot; `poll-bounded` è un loop foreground opt-in, limitato a 10 cicli e 600 secondi, senza claim/prepare né servizio in background. La lettura dell'albero inbox usa output NUL-delimited e streaming con limite di byte; viene applicato anche un limite al numero totale di entry prima di leggere i blob dei task. Il preflight dei comandi Goose legge stdout/stderr in streaming, applica un limite combinato di 64 KiB e termina il process group in caso di overflow o timeout. Se il processo CLI termina lasciando discendenti con stdout aperto, il timeout del preflight termina comunque l'intera sessione di processi.
- Il codice non costituisce isolamento OS da processi con lo stesso UID: Goose potrebbe accedere alle risorse dell'utente Termux principale. Il rischio è stato accettato il 3 dicembre 2026 soltanto per un eventuale test sintetico controllato; non autorizza invocazioni, task reali o uso continuativo. Il kill switch resta chiuso.
- Il kill switch statico blocca l'esecuzione prima di policy load, accesso Git e subprocess; TAB non legge o inietta il token router condiviso.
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


## Evidenza live synthetic smoke su Termux — 7 dicembre 2026

Sulla head della PR #125 `f037124555822b59598aed84946e3d575c47e35b`, il supervisore ha eseguito una sola volta il comando `goose_synthetic_smoke` dopo la verifica dell'hash del binario staged Goose v1.60.2 e della leggibilità del bundle CA Termux.

Esito: `passed`, exit code 0, versione `1.60.2`, durata 595 ms, una richiesta al provider `openai-compatible-loopback` e marker `TERMoose synthetic smoke passed.`. Il risultato dichiara `task_fetched_or_executed: false` ed `execution_gate_opened: false`.

Questa evidenza sostituisce le precedenti note storiche che indicavano lo smoke come non ancora eseguito. Dimostra soltanto il funzionamento dell'invocazione sintetica e dello scambio locale; non dimostra sandbox o isolamento OS. `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato e l'esecuzione di task TAB resta hard-disabled. Nessun retry, task reale, polling esecutivo, recovery mutativo, cleanup, takeover, pubblicazione o deployment è autorizzato.

Dettagli e output integrale: [TAB_GOOSE_SYNTHETIC_SMOKE_EVIDENCE_2026-12-07.md](../../docs/TAB_GOOSE_SYNTHETIC_SMOKE_EVIDENCE_2026-12-07.md).


## Provider e filesystem MCP per Goose — PR #129

Il percorso trusted in-process è preparato nella PR #129: RouterApplication.execute_tab_task() passa la credenziale Kai Router direttamente in memoria al worker, dopo aver verificato il gate e l'autorizzazione one-shot. Il broker locale mantiene il token upstream; Goose riceve solo il token effimero di sessione. Il profilo temporaneo registra il provider custom senza segreti e abilita soltanto tab_workspace STDIO con i cinque strumenti filesystem e available_tools limitato.

L'executor deriva la lettura da LocalPolicy.allowed_include e la scrittura dall'intersezione con task.scope.include, sottraendo i percorsi negati dalla policy e dal task. La configurazione MCP privata è esterna alla workspace. Il launcher non è esposto dall'HTTP router e non legge credenziali da file o env nel worker.

**Stato:** codice e test repository-side, ancora in PR draft. GOOSE_EXECUTION_GATE_PASSED = False; nessuna invocazione Goose, task reale, richiesta provider live, modifica runtime, pubblicazione o deployment è autorizzata o avvenuta. Same-UID non è sandbox OS.


## Provider-backed synthetic smoke — PR #130

`python -m coordination.worker.provider_smoke --goose-bin "$HOME/goose-official-staging-v1.60.2-retry/payload/goose" --authorize-provider-backed-smoke --acknowledge-unconfined-risk` avvia una RouterApplication temporanea sul solo loopback e porta effimera, con cloud disabilitato. Il launcher controlla i due grant one-shot prima di leggere `KAI_ROUTER_KEY` dall'ambiente del processo fidato. Esegue un solo prompt fisso con Goose v1.60.2 staged e il broker sessione; Goose riceve soltanto il token effimero. Il profilo temporaneo disabilita tutte le estensioni e non espone strumenti a Goose; la directory di lavoro è temporanea e vuota sotto HOME. Nessun inbox/task Git viene letto, nessuna workspace di progetto viene aperta e nessun task viene eseguito. Il comando termina il router temporaneo e il broker, senza modificare il router mantenuto o la sua configurazione.

La prova raggiunge il backend locale chat configurato nel Router (default `127.0.0.1:8087`; classifier locale `127.0.0.1:8083`), non un responder sintetico. Il cloud routing è forzatamente disabilitato. Un backend locale non disponibile causa fallimento: nessun fallback cloud o retry viene avviato. È un singolo smoke one-shot; non ripetere automaticamente in caso di errore. `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato.
