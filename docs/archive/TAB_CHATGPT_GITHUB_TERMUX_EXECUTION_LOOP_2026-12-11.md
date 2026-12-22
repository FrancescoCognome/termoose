# TAB — ciclo operativo ChatGPT → GitHub → Termux

**Decisione architetturale approvata dall'utente il 11 dicembre 2026.** Definisce la direzione del prossimo alpha; non attesta che il ciclo sia già implementato o operativo.

## 1. Obiettivo

L'utente descrive una funzionalità; ChatGPT la progetta, scrive il codice e registra specifiche e modifiche su GitHub. Termux riceve il lavoro, esegue audit, test e build tramite il runner deterministico TAB (Goose è facoltativo e differito), carica automaticamente risultati ed eventuali artefatti appropriati su GitHub. ChatGPT esamina le evidenze e prepara la correzione successiva. Il ciclo si ripete fino al completamento o a un blocco che richiede una decisione dell'utente.

Il criterio di completamento è una prova end-to-end su una modifica reale, non distruttiva, in branch dedicato e PR draft.

## 2. Responsabilità

| Componente | Responsabilità |
|---|---|
| Utente | Definisce l'obiettivo, approva decisioni che richiedono il suo intervento e autorizza i confini operativi. |
| ChatGPT | Autorità di progettazione e sviluppo: analisi, architettura, codice/patch, specifiche, PR, revisione di diff/report/CI e iterazioni. |
| GitHub | Fonte di verità e canale asincrono: issue, PR, branch, commit, etichette, report e artefatti. |
| TAB | Worker locale subordinato: osserva le PR assegnate, verifica commit e policy, prepara checkout dedicati, esegue operazioni consentite e restituisce evidenze. |
| Termux | Ambiente locale per audit, test, build e strumenti deterministici. |
| Goose (facoltativo, differito) | Integrazione ausiliaria futura solo se utile; non è il runner standard, non decide policy e non è prerequisito del ciclo. |

TAB non deve duplicare l'intelligenza di ChatGPT né diventare un agente di sviluppo general-purpose. La policy locale applica i limiti: una PR o un suo contenuto non può ampliare da solo i permessi.


## 2-bis. Priorità esecutiva: TAB deterministico, Goose non necessario

Il requisito primario è un **braccio esecutore deterministico di ChatGPT su Termux**, realizzato da TAB. ChatGPT progetta il lavoro e interpreta i risultati; TAB esegue procedure esplicite, versionate e ripetibili. Il percorso standard non richiede Goose, un modello locale o un router.

TAB deve: leggere richieste autorizzate da GitHub; verificare PR/repository/base/head SHA e policy; recuperare il commit esatto; selezionare un entrypoint da un catalogo trusted locale; eseguire audit, test, build e procedure di manutenzione consentite; raccogliere exit code, output strutturato, log redatti e artefatti; pubblicare un report idempotente su GitHub riferito allo SHA effettivo. Deve fallire in modo chiuso se un identificatore, una capability o un prerequisito non è autorizzato.

Le richieste GitHub non contengono shell command, argv, script inline o path arbitrari. Contengono soltanto identificatori di operazioni e parametri tipizzati validati contro schema e policy locale. Le procedure sono codice versionato su GitHub, ma la scelta di cosa può essere eseguito resta nel dispatcher trusted e nella policy locale.

Goose è un'opzione futura e secondaria: non è il runner predefinito, non prende decisioni di policy, non riceve il PAT GitHub e non è necessario per il ciclo di sviluppo. Si potrà integrare dietro capability e gate separati solo se emerge un vantaggio concreto.

## 3. Scelta per il primo alpha: la Pull Request è l'unità di lavoro

Per evitare un secondo sistema di task JSON, claim e stato parallelo, il primo alpha usa la **PR draft GitHub come task envelope**.

Flusso:
1. L'utente e ChatGPT concordano comportamento, criteri di accettazione, rischi e limiti.
2. ChatGPT crea un branch dedicato, scrive il codice e apre/aggiorna una PR draft. La PR descrive obiettivo, criteri, test richiesti e limiti; i commit SHA identificano esattamente il codice da verificare.
3. ChatGPT aggiunge l'etichetta `tab:ready` quando la PR è pronta per la verifica locale.
4. TAB interroga periodicamente GitHub, legge solo PR draft aperte con etichetta `tab:ready` e repository/branch allowlisted.
5. TAB valida PR, base, head SHA, stato e label; registra localmente l'ultimo SHA verificato per evitare esecuzioni duplicate. Se la PR cambia durante l'operazione, il risultato è `uncertain` e non viene pubblicato come valido per il nuovo head.
6. TAB prepara un worktree dedicato al commit esatto, senza toccare il checkout personale o `main`.
7. TAB esegue audit read-only e profili di test/build fissi, selezionati da un catalogo trusted nel repository. La PR può richiedere soltanto identificatori di profilo già autorizzati localmente.
8. TAB pubblica un commento di verifica nella stessa PR: commit SHA verificato, profili eseguiti, exit status, durata, risultati, test saltati, finding redatti, limiti e artefatti. Aggiorna le label di stato (`tab:running`, `tab:passed`, `tab:failed`, `tab:blocked`).
9. ChatGPT legge il commento, il diff e la CI, scrive le correzioni e aggiorna la PR. Il nuovo head SHA viene verificato da TAB nel ciclo successivo.
10. La chiusura del lavoro e l'eventuale merge restano decisioni separate.

Questa scelta elimina dal primo alpha la necessità di un inbox custom, claim refs, task JSON separati e publisher che spinga codice scritto localmente. Il commit di codice è creato da ChatGPT su GitHub; Termux carica il risultato della verifica come commento/label. Se un futuro caso d'uso richiede output binari o file generati localmente, si aggiungerà una capacità di artifact upload separata, non si concederà subito push generico al worker.

### Contratto minimo della PR

- PR draft, open, nello stesso repository allowlisted.
- Branch head non protetto? Il worker non modifica mai il branch del codice; verifica soltanto il commit esatto.
- Label `tab:ready` aggiunta da ChatGPT dopo aver scritto criteri di accettazione e profili richiesti.
- Profili richiesti come identificatori, mai comandi/argv/script.
- Base branch e head SHA validati; `main` non è mai destinazione di push da Termux.
- Task/PR non contengono token, cookie, dati personali, log grezzi o credenziali.
- Un commento di report è idempotente per PR + head SHA; un nuovo head genera un nuovo ciclo.

Label proposte:
- `tab:ready`: pronto per audit/verifica;
- `tab:running`: worker ha iniziato;
- `tab:passed`: tutti i profili obbligatori sono passati;
- `tab:failed`: uno o più profili obbligatori sono falliti;
- `tab:blocked`: policy/prerequisiti/risorse non consentono la verifica.

Il worker non deve rimuovere o cambiare label di revisione umana e non deve mai interpretare `tab:passed` come approvazione o merge.

## 4. Credenziale GitHub

Per il primo alpha è sufficiente una credenziale ad hoc; **preferire un fine-grained Personal Access Token (PAT), non un cookie di sessione**.

Poiché Termux non deve pubblicare il codice sorgente, il primo profilo PAT deve essere il più ristretto possibile:
- Repository access: solo `FrancescoCognome/termoose`.
- Metadata: read (permesso obbligatorio).
- Contents: read, per leggere/clonare il repository.
- Pull requests: read, per enumerare PR draft e leggere base/head.
- Issues: write, per commenti e label sulle PR (le PR condividono l'API issue per commenti/label).
- Nessun Contents write, Actions write, Administration, Workflows o altri permessi nella prima versione.

Verificare i permessi effettivi con un test API read-only e una sola pubblicazione sintetica di commento/label prima dell'uso reale. Se la API GitHub richiede un permesso diverso per una specifica operazione, documentarlo e concedere soltanto quello indispensabile. Scadenza esplicita e rinnovo manuale. PAT custodito in file/credential store privato sotto HOME, mode restrittiva, no symlink; non in prompt, task, workspace, argv, log o report. È usato dai client GitHub API e, per supportare anche repository privati, passato soltanto al processo Git fetch HTTPS autenticato tramite variabili Git config (mai argv); il manager cancella il riferimento dopo il fetch. Non viene passato all'auditor, a Goose né ai processi di test/build.

Il publisher è un componente separato e accetta solo commenti/label derivati da report strutturati. Il token non viene ereditato dai processi figli. La creazione e il provisioning del PAT sul dispositivo richiedono l'intervento dell'utente; ChatGPT non chiederà mai di incollarlo in chat.

Un PAT con accesso al repository non è limitato crittograficamente a un branch: il divieto di scrivere su `main` deve essere applicato dal codice e, dove possibile, da ruleset/branch protection GitHub. Se in futuro servirà upload di file generati da Termux, Contents write sarà una capability distinta, da valutare e autorizzare separatamente.

## 5. Runner e sicurezza

- Repository, branch, base e percorsi allowlisted.
- Checkout/worktree dedicato; nessuna modifica al checkout personale.
- Il task non fornisce shell command, argv, URL, endpoint, path assoluti, variabili d'ambiente o script arbitrari.
- Catalogo iniziale di profili fissi: repository validator, test TAB mirati, test router mirati e build Android solo quando necessaria.
- Ogni profilo usa cwd fissa, ambiente ridotto, timeout, limiti stdout/stderr, process group cleanup e Git è limitato al protocollo file, ma ciò non blocca socket o traffico di rete avviato direttamente dal codice PR; l'egress generale non è isolato.
- I processi di test/build non ricevono il PAT.
- I report redigono segreti e dati personali; non caricano dump o log integrali.
- Nessun push a `main`, force-push, merge, auto-merge, release o deployment automatico.
- Goose resta disabilitato finché i gate di invocazione ed esecuzione non siano superati separatamente. La stessa UID Android non è sandbox OS.
- Risultati incerti, cambio head durante la verifica, timeout non classificabili o collisioni di stato si fermano; niente retry ciechi.

## 6. Polling e automazione

Il polling one-shot esistente è un punto di partenza, non equivale a un servizio automatico persistente. Per l'alpha:
1. implementare e verificare prima `poll-once`;
2. aggiungere un loop foreground bounded con stop file e budget;
3. solo dopo, integrare un avvio pianificato su Termux/Android (preferibilmente Termux:Boot/JobScheduler dove compatibile), con lock, stop, backoff, log redatti e comportamento fail-closed.

Android può sospendere processi in background e il polling non può essere dichiarato affidabile finché non è verificato sul dispositivo. Il servizio non deve eseguire task o processi non autorizzati dopo un riavvio senza una policy locale esplicita.

## 7. Fasi e criteri di accettazione

### Fase A — PR verifier read-only
- Enumerazione PR draft con label `tab:ready`.
- Validazione repository/base/head SHA e deduplicazione per PR + SHA.
- Worktree dedicato sul commit esatto.
- Auditor read-only e report strutturato.
- Prima prova manuale one-shot, nessun task code execution e nessun Goose.

**Accettazione:** una PR sintetica creata da ChatGPT viene trovata, verificata sul commit esatto, sottoposta ad audit e riceve un report di esito su GitHub senza modificare il checkout personale o `main`.

### Fase B — runner controllato
- Catalogo `tab_devtools` con `list_checks`, `run_check`, `get_check_result`.
- Profili fissi, timeout, output cap, serializzazione, env minimo, nessuna installazione automatica di pacchetti.
- Test sintetici per timeout, output, process cleanup e PR head cambiato.

**Accettazione:** TAB esegue un profilo noto sulla head richiesta, raccoglie exit code e log redatti e pubblica il risultato; nessun comando arbitrario è eseguibile.

### Fase C — polling automatico e report publisher
- PAT fine-grained dedicato con soli permessi read/issue-comment-label necessari.
- Polling one-shot, poi foreground bounded, infine trigger Android verificato.
- Commenti/label idempotenti legati alla PR + head SHA.
- Nessun Contents write nella prima versione.

**Accettazione:** Termux rileva una PR pronta senza input manuale, verifica la head, pubblica il report e non può scrivere il codice o modificare `main`.

### Fase D — Goose opzionale e iterazione
- Apertura separata dei gate Goose dopo review del threat model e test device.
- Goose può eseguire solo operazioni circoscritte; ChatGPT resta autore e revisore delle modifiche.
- TAB ripete i profili su ogni nuovo SHA e pubblica nuove evidenze.

**Accettazione finale:** una funzionalità reale attraversa il ciclo ChatGPT → GitHub → Termux → GitHub → ChatGPT, con almeno una iterazione correttiva verificata. Nessun merge/deploy automatico.

## 8. Componenti esistenti da riutilizzare

- Read-Only Auditor R3.x: riutilizzabile per audit; R5 report persistence locale non blocca la Fase A, perché i report possono inizialmente essere pubblicati come commento Markdown/JSON.
- Android bridge: il vecchio isolated ping è stato verificato; il nuovo percorso CLI/request-response non è ancora verificato sul dispositivo e non è prerequisito per il PR verifier se GitHub polling funziona direttamente da Termux.
- Workspace MCP: implementato/testato in CI; non necessario per la prima Fase A.
- V1 task inbox/claim/publisher e Goose executor: componenti legacy sperimentali, non il percorso minimo iniziale. Vanno riutilizzati solo dopo review di compatibilità; non duplicarli né considerarli già operativi.
- `pr_queue.py` e `pr_queue_cli.py`: intake GraphQL read-only con campi minimi, valida PR draft `tab:ready`, same-repository, base/head refs e SHA; il client API legge il PAT dal file privato e lo mantiene in memoria, senza passarlo a subprocess. La CLI emette JSON metadata-only e blocca quando la pagina API è troncata.
- `pr_worktree.py`: prepara un mirror bare privato e un worktree detached sul commit PR esatto; fetcha separatamente ref PR e base, confronta entrambi gli SHA, rifiuta ref insicuri, origin inatteso, destinazioni preesistenti e worktree non puliti. Soltanto il subprocess Git del fetch HTTPS riceve il PAT tramite header HTTP Basic (`x-access-token:<PAT>` codificato Base64) nell'ambiente; il riferimento al token viene azzerato dopo il fetch e i successivi comandi Git, auditor e test/build non lo ricevono. Non modifica il checkout personale né il branch remoto.
- `pr_audit.py`: esegue il Read-Only Auditor da una directory installata separatamente e verificata sotto HOME, non il codice Python presente nella PR. Usa Python isolated mode, environment ridotto, timeout/output cap e cleanup del process group. La PR viene trattata come dati, non importata/eseguita.
- `pr_verifier_cli.py` collega intake → worktree → auditor trusted in un comando one-shot con budget massimo di 3 PR. Il runner `tab_devtools` è integrato come opzione esplicita: `--check-profile <profilo> --execute-checks`; senza entrambi, nessun codice della PR viene eseguito. La pubblicazione è integrata dietro `--publish-report`; senza il flag il comando non muta GitHub. Paginazione troncata o candidati oltre budget bloccano prima di creare worktree.
- `pr_report_publisher.py` pubblica commenti sintetici redatti, con marker idempotente per PR+head SHA; verifica lo stato PR/head/base prima e dopo il commento, rimuove soltanto `tab:ready` e prova a riaccodare la PR se rileva un cambio head nella finestra di rimozione. Non esegue push del codice. Il publisher è un modulo separato e non è ancora invocato dalla CLI.
- Test offline coprono intake/API mock, credenziale, validazione ref, worktree sintetico, separazione auditor trusted/codice PR, timeout/output cap, symlink, orchestrazione CLI, runner a profili fissi e pubblicazione idempotente/redatta con race head. La suite è eseguita dalla CI repository. I componenti non sono ancora installati o verificati nel runtime Termux; polling continuo e prova end-to-end su dispositivo restano da implementare.
- Il blocco Termux `os.link` resta fail-closed e non va aggirato indebolendo la pubblicazione atomica.

## 9. Stato iniziale e limiti

Al momento della decisione:
- Read-Only Auditor R3.5.2 installata ma inattiva; doctor e self-test bloccano correttamente la persistenza report perché `os.link` non è disponibile.
- R5 report persistence locale non operativa su questo runtime, ma non è prerequisito per Fase A.
- TAB V1 contiene task inbox, claim, workspace, controlli statici e publisher Git/PR, ma il modello corrente è centrato su Goose e non realizza ancora il PR verifier ChatGPT-led.
- `poll-once` e `poll-bounded` esistono per la vecchia inbox task; non interrogano PR con label `tab:ready`.
- `tab_devtools.py` e `tab_devtools_cli.py` sono implementati e integrati in `pr_verifier_cli.py` dietro `--execute-checks`; l'esecuzione di codice PR resta esplicitamente autorizzata, non sandboxata a livello OS e non ancora verificata sul dispositivo.
- PAT dedicato Termux non provisionato; CLI PR verifier, worktree, auditor, publisher e devtools non eseguiti su dispositivo; polling continuo e iterazione end-to-end non implementati/verificati. Runner test e integrazione opt-in sono implementati ma non ancora provati su Termux.
- Goose invocation/execution gates: entrambi `false`.

**Primo traguardo:** Fase A, PR verifier read-only. Non serve installare o attivare R5, invocare Goose o modificare il runtime per iniziare lo sviluppo repository-only. La prova su Termux richiederà autorizzazione esplicita separata.


### Integrity recheck after every test — 11 December 2026

The fixed-profile runner now re-verifies the PR worktree immediately after every check, including checks that fail or are blocked. A failing test can itself dirty the checkout; such a worktree is marked `blocked` and is not eligible for another check. Regression coverage asserts this path. This does not provide OS isolation: PR-controlled test code still runs under the Termux UID.


### Conferma dell'opzione ibrida — 12 dicembre 2026

L'utente ha confermato l'opzione C per il collegamento ChatGPT, Termoose e Termux. La decisione viene attuata come **bridge asincrono mediato da GitHub**, coerente con D-026: ChatGPT sviluppa sul branch/PR; TAB su Termux legge PR autorizzate, verifica SHA e policy, esegue soltanto audit e profili fissi autorizzati e restituisce report alla PR.

Non viene introdotto un endpoint ChatGPT → Termux per comandi arbitrari. Il bridge Android RunCommand resta separato e fixed-purpose; non trasporta prompt, task o shell. Goose resta opzionale e i gate di invocazione/esecuzione non cambiano.

La specifica consolidata, con confini di fiducia, permessi, fasi e stato effettivo, è in [Architettura ibrida ChatGPT ↔ Termoose ↔ Termux](../CHATGPT_TERMOose_TERMUX_HYBRID_2026-12-12.md). La conferma architetturale non autorizza installazione, provisioning PAT, polling, test sul dispositivo, invocazione Goose o modifiche runtime.

## Chiarificazione del bridge di esecuzione — 12 dicembre 2026

Il ciclo non si esaurisce nel PR verifier read-only. Il comportamento desiderato è: l'utente e ChatGPT progettano una funzionalità; ChatGPT scrive il codice su GitHub; TAB su Termux riceve tramite il GitHub–Termux execution bridge la richiesta legata a un commit SHA preciso, recupera ed esegue il codice del repository per audit, test, build e, con autorizzazione distinta, implementazioni/manutenzione; pubblica risultati e artefatti consentiti su GitHub; ChatGPT li legge e ripete/corregge il ciclo.

La PR resta l'unità di lavoro e GitHub il piano di controllo. TAB non deve limitarsi a leggere la PR e avviare un elenco chiuso di controlli read-only: deve poter lanciare entrypoint di progetto versionati nel commit richiesto, tramite dispatcher trusted e profili/capability locali. La PR può indicare identificatori dichiarativi, mai comandi shell, argv, script inline o path arbitrari.

Il bridge GitHub–Termux è avviato in uscita da Termux (polling/poll-once o successivo loop bounded): non serve un endpoint pubblico o una connessione entrante sul telefono. È distinto dall'Android companion/RunCommand bridge, che resta fixed-purpose per API Android.

Le classi operative sono separate:
- audit read-only;
- test/build del codice PR in worktree dedicato, ambiente ridotto, timeout/output cap, rete disabilitata per default e senza token;
- implementazione/manutenzione in workspace esplicitamente autorizzato, con backup, allowlist, diff e rollback;
- pubblicazione GitHub separata, con credenziali non ereditate dai processi eseguiti.

La prima prova end-to-end deve eseguire davvero un entrypoint del repository su Termux e riportare il risultato su GitHub; una prova del solo intake/auditor read-only non basta. L'esecuzione di codice PR resta un rischio concreto perché worktree separato non equivale a sandbox OS: test/build e soprattutto implementazioni richiedono autorizzazioni e policy locali esplicite. Goose non è un prerequisito e i suoi gate restano indipendenti.


## Stato software aggiornato — 12 dicembre 2026

La head `aa97b8b70aae1f9473434f49ee42830cac822dbb` ha superato entrambi gli eventi CI: push run `48949717937` e pull_request run `48949721063`, entrambi SUCCESS. Questo conferma la validazione automatica del repository su quella head, non l'installazione o l'esecuzione su Termux.

Implementato nella linea PR #148; l'intake GraphQL bounded è la sostituzione proposta nella follow-up #150:
- intake GitHub GraphQL read-only per PR draft `tab:ready`, repository/base/head SHA allowlisted e PAT letto da file privato;
- fetch del commit esatto in worktree dedicato, con auditor trusted installato separatamente;
- catalogo locale di profili fissi (`repo-validation`, `router-regression`, `tab-worker-regression`, `ci-all`), invocabili dalla CLI soltanto con doppio opt-in `--check-profile` + `--execute-checks`;
- ambiente ridotto senza credenziali, rete Git limitata al protocollo file per i test, timeout/output cap, cleanup del process group, log privati e verifica del worktree dopo ogni profilo;
- publisher integrato dietro `--publish-report`, con commento redatto/idempotente e rimozione della sola label `tab:ready` dopo i controlli previsti.

Non ancora realizzato/verificato: polling PR continuo/bounded, deduplicazione persistente tra riavvii, esecuzione automatica da dichiarazione di profilo nella PR, build Android, capability di manutenzione/implementazione con backup/rollback, artifact upload, e prova end-to-end su Termux. I profili attuali eseguono test del repository sotto l'UID Termux: il worktree e l'ambiente ridotto non costituiscono sandbox OS. Nessun token è stato creato o installato; nessuna operazione Termux è stata eseguita in questa tranche.

### Primo intervento richiesto all'utente

Prima di installare o autenticare TAB serve un inventario read-only del clone cache Termoose previsto per il bootstrap: percorso, branch/HEAD, stato Git sintetico, disponibilità di Python/Git e spazio libero. Non leggere né mostrare credenziali o configurazioni. Dopo aver verificato il clone e il pin, il passo successivo sarà il PAT fine-grained descritto in [TAB GitHub credential setup](../TAB_GITHUB_PAT_SETUP_2026-12-11.md); il token va inserito soltanto nel prompt locale nascosto di Termux, mai in ChatGPT.

## Aggiornamento tecnico — 13 dicembre 2026: coerenza degli esiti

Questa nota aggiorna lo stato del codice del PR verifier; non dichiara completato o verificato il bridge su Termux.

Il runner `pr_audit.py` deve associare in modo deterministico lo stato del report all'exit code:
- audit: `passed=0`, `findings=1`, `blocked=2`;
- doctor e self-test: `passed=0`, `findings/blocked=2`.

Un report JSON valido accompagnato da un exit code incoerente viene classificato `blocked`; il report non viene restituito come risultato utilizzabile. `pr_verifier_cli.py` ripete il controllo e impedisce in caso di mismatch l'avvio dei profili di test e la pubblicazione. Le regressioni coprono mismatch per audit/doctor/self-test e il blocco degli effetti successivi.

La correzione è nella PR privata #149, branch `fix/tab-pr-audit-exit-status-20261213`, basata sull'HEAD verificato della PR #148. HEAD verificato dopo la correzione: `50cde1e7a3e993b18ccde3c97792d00c0daf6f82`. Il 13 dicembre 2026 sono stati eseguiti in Termux i soli test mirati `tests.coordination.test_pr_audit` e `tests.coordination.test_pr_verifier_cli`: 21/21 superati. Il primo tentativo ha individuato la creazione di `__pycache__` nel package trusted; il bootstrap è stato corretto impostando `sys.dont_write_bytecode = True` prima dell'importazione. Nessuna CI privata è stata avviata. Il bridge non è ancora attivato e non è stata eseguita una verifica PR reale tramite il verifier.

### Priorità successive del bridge

1. Ottenere l'intervento dell'utente per il bootstrap/authentication locale quando richiesto; il PAT resta soltanto su Termux.
2. Eseguire la prima verifica one-shot di una PR reale, con base-ref esplicito quando diverso da `main`.
3. Verificare la pubblicazione opt-in del report sulla stessa PR e il read-back da GitHub.
4. Implementare polling PR: prima one-shot, poi foreground bounded con checkpoint/deduplicazione; in seguito trigger Android o loop supervisionato. Il polling è parte dell'obiettivo e non è stato escluso.
5. Estendere progressivamente il dispatcher deterministico a profili/entrypoint dichiarativi e autorizzati, poi alla pubblicazione degli artefatti consentiti.

Il risultato atteso resta il ciclo ChatGPT → GitHub PR → Termux → report/artefatti su GitHub → ChatGPT. Il passaggio da una fase alla successiva dipende da evidenze reali; codice presente, test configurati, installazione, attivazione e funzionamento end-to-end restano stati distinti.


## Aggiornamento tecnico — cache bytecode del package trusted

Il preflight si bloccava quando Python aveva già creato `__pycache__` nell'installazione R3.5.3: la validazione ammetteva soltanto moduli `.py`. La correzione nella PR privata #149 consente esclusivamente directory `__pycache__` nei livelli `coordination/` e `worker/`, verificandone tipo, owner e permessi; non considera attendibile né enumera il contenuto. Il processo figlio imposta `sys.pycache_prefix = os.devnull` prima degli import, così le cache locali non vengono consultate, e mantiene `sys.dont_write_bytecode = True` per non crearne di nuove.

Il test di regressione costruisce un `.pyc` timestamp-based valido ma riferito a sorgente diverso, con dimensione e timestamp coincidenti, e verifica che venga eseguito il sorgente verificato. Sul commit `c4c15526bdb685386403a785be5a8755885dcf67` sono stati eseguiti su Termux 22 test mirati, tutti superati: 10 per `test_pr_audit` e 12 per `test_pr_verifier_cli`. Anche il preflight reale contro l'installazione R3.5.3 è passato: doctor 9/9 e self-test 5/5. Nessuna cache dell'installazione reale è stata cancellata o modificata.

## Aggiornamento tecnico — 13 dicembre 2026: intake PR bounded

Il listing REST precedente scaricava fino a 100 oggetti PR completi, inclusi body e descrizioni, e poteva superare il limite locale di 1 MiB. Il limite non viene aumentato. Il client `coordination/worker/pr_queue.py` usa una query GraphQL read-only che richiede soltanto i campi necessari all'intake e omette il body della PR.

I limiti sono espliciti: risposta massima 1 MiB, `first:4` per le PR (la quarta è una sentinella che consente di rilevare il superamento del budget di tre candidate utilizzabili) e `first:20` per le label di ciascuna PR. La query usa `is:pr`, `is:open`, `draft:true` e `label:tab:ready` soltanto per restringere i risultati. Errori GraphQL, shape inattese, paginazione non gestita, label troncate o risposta oltre budget causano `blocked` prima del preflight trusted e della creazione di worktree. Il client applica nuovamente i controlli locali su label `tab:ready`, stato draft/open, repository senza fork, base-ref, head prefix e SHA esatti: il filtro di ricerca non sostituisce alcun controllo di autorizzazione.


La modifica è proposta nella PR privata draft #150, impilata sulla #149. Prima del rebase, i test mirati su Termux avevano dato 20 passati e 1 skipped (il test che richiede `os.link`, non disponibile nell'ambiente). Una prova GraphQL inline aveva restituito HTTP 200 e una risposta di 663 byte, ma non costituiva una verifica end-to-end del client. Il verifier one-shot si era bloccato nel preflight perché la vecchia base non includeva il fix `__pycache__` della #149. Il rebase corrente porta quel fix nella base della #150: test e preflight devono essere ripetuti sul nuovo HEAD prima di considerare verificato il flusso. Nessuna CI privata, publisher o Goose è stato eseguito.
