# TAB — stato d'integrazione e prossime azioni

**Snapshot storico:** 28 novembre 2026 (superato dagli aggiornamenti verificati del 30 novembre e 1 dicembre in fondo al documento).  
**Stato storico al 28 novembre:** collegamento GitHub da Termux verificato; TAB non ancora installato o operativo su Termux; Goose non invocato dal worker.  
**Ambito:** preparazione e revisione. Questo documento non autorizza merge, deployment, modifiche al dispositivo o esecuzione remota.

## Stato verificato

### GitHub da Termux

L'inventario comunicato il 28 novembre 2026 registra:

- Git 2.56.1, Python 3.14.8 e GitHub CLI 2.106.0.
- `gh auth login` completato per `github.com`; `gh auth status` ha confermato gli scope `gist`, `read:org`, `repo`, `workflow`.
- `gh repo view FrancescoCognome/termoose` ha restituito i metadati del repository.
- GitHub CLI ha segnalato che le credenziali sono conservate in `~/.config/gh/hosts.yml`; il file non deve essere letto/condiviso né versionato.

L'autenticazione `gh` non dimostra da sola che il trasporto Git HTTPS sia configurato: verificare il remote del checkout dedicato e, se necessario, configurare il credential helper con `gh auth setup-git`. Se il remote usa SSH, verificare separatamente la chiave/agent senza mostrarne il contenuto.

### PR e dipendenze

| PR | Tranche | Dipendenza | Stato rilevato |
|---|---|---|---|
| #43 | V1-A, protocollo e policy | — | aperta, draft |
| #44 | V1-B, worker offline | #43 | aperta, draft |
| #45 | V1-C, trasporto Git e PR draft | #44 | aperta, draft |
| #46 | D-022, Goose su Termux | #45 | aperta, draft |

Al controllo del 28 novembre 2026, le quattro PR non avevano review submission né thread inline. La CI #204 della PR #44 è fallita nello step manifest coverage; il log riporta che il benchmark crawling era presente nel checkout ma non indicizzato nel manifest della base usata dal merge ref. La correzione è stata aggiunta al branch #43; il nuovo esito CI non è ancora disponibile. La head di #46 (`49b0c0d6907e149bc9027135b9e7f636aa74f883`) aveva GitHub Actions run #197 conclusa con successo. Gli esiti CI storici delle altre tranche non sostituiscono una nuova verifica delle rispettive head dopo l'integrazione delle dipendenze.

**Ordine di revisione/inserimento:** #43 → #44 → #45 → #46. Nessuna PR va integrata solo perché il CI è verde; non sono previsti merge automatici.

### Allineamento delle branch

Il confronto GitHub tra le branch, dopo l'aggiornamento di #43, segnala divergenza in tutti e tre gli anelli successivi:

| Confronto base → head | Head avanti | Base avanti | Stato |
|---|---:|---:|---|
| #43 → #44 | 18 commit | 5 commit | diverged |
| #44 → #45 | 34 commit | 4 commit | diverged |
| #45 → #46 | 34 commit | 3 commit | diverged |

La PR #44 è stata rilevata `mergeable=false` dopo lo spostamento della base; non tentare il merge. Le branch stacked devono essere riallineate in ordine con merge commit non-forzati o con nuove branch sostitutive e review dei diff. Non usare force-push per “riparare” la catena. Il connettore GitHub disponibile in questa sessione non espone un'operazione sicura di rebase/update-branch per questa catena; il riallineamento richiede un checkout Git locale o un intervento GitHub esplicito. Con checkout pulito, la sequenza non-forzata è:

```bash
git fetch origin --prune

git switch feature/tab-v1b-offline-worker
git merge --no-ff origin/feature/termose-agent-bridge-v1
python scripts/validate_repo.py
python -m unittest discover -s tests/coordination -p 'test_*.py' -v
git push origin feature/tab-v1b-offline-worker

git fetch origin --prune
git switch feature/tab-v1c-git-adapter
git merge --no-ff origin/feature/tab-v1b-offline-worker
python scripts/validate_repo.py
python -m unittest discover -s tests/coordination -p 'test_*.py' -v
git push origin feature/tab-v1c-git-adapter

git fetch origin --prune
git switch docs/goose-termux-executor-architecture
git merge --no-ff origin/feature/tab-v1c-git-adapter
python scripts/validate_repo.py
git push origin docs/goose-termux-executor-architecture
```

Se una merge produce conflitti, fermarsi, risolverli e rieseguire tutti i test prima del push. Non usare `git push --force` o `--force-with-lease`. Se una branch locale non esiste, crearla tracciando il corrispondente `origin/<branch>`; non lavorare con modifiche locali non committate.

## Esiti della prima revisione statica

Questa è una prima passata sui diff e sui file principali, non una certificazione di sicurezza né una review esaustiva.

1. **V1-B — lettura del task non realmente bounded:** `coordination/worker/core.py::load_task` usa `Path.read_bytes()` e controlla i 64 KiB soltanto dopo aver caricato l'intero file. Il limite protegge la validazione logica, ma non l'allocazione iniziale. Prima dell'uso su input non fidato, controllare la dimensione prima della lettura e leggere al massimo `MAX_TASK_BYTES + 1` byte, gestendo anche file che cambiano durante la lettura.
2. **V1-B — cleanup del lock:** `WorkerLock.__exit__` chiude il descrittore e poi rimuove il path senza verificare che il file presente sia ancora quello creato dal worker. Rendere il cleanup identity-safe, così da non cancellare un lock sostitutivo creato da un altro processo.
3. **V1-C — responsabilità di pubblicazione:** `GitTransport.push_task_branch` verifica il pattern del nome e l'esistenza del ref locale, ma non conosce il task né confronta il diff con `scope.include/exclude`. Il futuro orchestratore deve imporre checkout pulito, base commit atteso, path scope, controllo segreti e test prima di invocare push/PR. Non considerare il metodo da solo un enforcement dello scope.
4. **V1-C — ambiente dei subprocess:** Git e gh ereditano l'ambiente completo del processo. Prima del worker operativo, definire un ambiente minimo e controllato, evitando variabili ambientali non necessarie e credenziali arbitrarie. L'autenticazione deve restare affidata al meccanismo locale approvato, mai ai task.
5. **Funzioni ancora assenti:** V1-C è una CLI esplicita, non un servizio di polling. Non esiste ancora un orchestratore che unisca validazione, claim, esecuzione, verifica, report e pubblicazione. Non esiste ancora un adapter Goose.

I punti 1 e 2 richiedono correzioni e test in V1-B; i punti 3 e 4 devono diventare invarianti/test dell'orchestratore e del deployment. Non aggirare questi rilievi modificando direttamente `main`.

## Gate Goose ancora aperto

Il gate `TAB_GOOSE_SECURITY_GATE.md` resta bloccante. Sono noti il percorso CLI e il profilo diretto/Kai, ma:

- la provenienza del binario corrente resta incongruente con i metadati dpkg/APT;
- il profilo TAB separato non è stato creato;
- non è stato dimostrato un confine OS su filesystem, processi figli e rete;
- non sono stati eseguiti test avversariali;
- non è autorizzata l'invocazione automatica di Goose da task remoti.

PRoot, working directory dedicata, prompt e approvazioni Goose non sono da soli una sandbox. Nessun aggiornamento/reinstallazione del binario è autorizzato da questo runbook.

## Azioni richieste all'utente su Termux

Eseguire i controlli in una shell Termux interattiva. Sono inventari read-only, salvo il comando `gh auth setup-git` indicato separatamente.

### A. Verificare il trasporto Git senza esporre credenziali

Nel checkout Termoose che si intende dedicare a TAB:

```bash
git -C /PERCORSO/DEL/CHECKOUT remote -v
git -C /PERCORSO/DEL/CHECKOUT status --short --branch
gh auth status --hostname github.com
```

Condividere solo URL remote senza userinfo/token e lo stato sintetico. Non condividere output di `git config --list`, `env`, `gh auth token` o file di credenziali.

Se il remote è HTTPS e Git non riesce ad autenticarsi, eseguire consapevolmente:

```bash
gh auth setup-git
```

È una modifica alla configurazione Git dell'utente, non al repository. Poi verificare con un fetch esplicito solo dopo aver identificato il checkout e il remote corretti. Se il remote è SSH, non eseguire il setup HTTPS per automatismo.

### B. Inventario delle possibilità di isolamento, senza installare nulla

```bash
printf '%s\n' '--- identity ---'
id
printf '%s\n' '--- kernel / Android ---'
uname -a
getprop ro.build.version.release
getprop ro.build.version.sdk
printf '%s\n' '--- available tools ---'
for x in bwrap unshare nsjail firejail proot proot-distro docker podman; do
  command -v "$x" 2>/dev/null || true
done
printf '%s\n' '--- Termux package metadata ---'
pkg list-installed | grep -iE '^(termux-tools|proot|proot-distro|root-repo|tsu)/' || true
```

Questi risultati sono solo ricognizione: la presenza di un comando non dimostra che fornisca isolamento. Non installare pacchetti, non attivare root e non modificare permessi.

### C. Confermare i metadati Goose senza leggere configurazioni

```bash
command -v goose
goose --version
goose info
```

Condividere solo versione e percorsi mostrati. Non condividere `config.yaml`, `secrets.yaml`, history, log, token o provider key. Non eseguire `goose update`, `pkg upgrade`, reinstallazioni o sessioni di test per questo controllo.

## Lavoro successivo nel repository

Dopo aver ricevuto gli esiti A–C:

1. correggere V1-B su un branch dedicato e aggiungere test per lettura bounded e lock cleanup identity-safe;
2. riallineare V1-C alla nuova head V1-B e rieseguire la CI della catena;
3. completare review di protocollo, schema, policy e Git transport; mantenere PR draft fino a chiusura dei rilievi;
4. progettare l'orchestratore Git-only senza invocare Goose, con ambiente controllato, scope enforcement, report e polling esplicitamente disattivato di default;
5. decidere l'isolamento in base alle capacità effettivamente dimostrate sul dispositivo;
6. solo dopo il superamento del gate, sviluppare e testare l'adapter Goose e pianificare separatamente il deployment.

## Confini non negoziabili

- Nessun push diretto su `main`, merge o auto-merge da TAB.
- Nessun takeover automatico di claim orfani.
- Nessuna modifica runtime, installazione, aggiornamento o accesso a dati personali tramite task.
- Nessuna credenziale nei task, report, log o repository.
- Nessuna invocazione automatica di Goose prima del superamento documentato del gate e dell'autorizzazione separata.


---

## Addendum — riallineamento V1-C/V1-D (28 novembre 2026, commit 3d894c5)

Questo addendum **supersede** le sezioni snapshot precedenti relative allo stato delle PR e all'allineamento delle branch. Le sezioni di inventario Termux e i rilievi statici restano evidenze raccolte in precedenza, salvo diversa indicazione.

### Stato GitHub verificato

- PR #43, #44, #45 e #46 risultano aperte e draft; nessuna è stata merged.
- PR #46 ha head `3d894c5e4b00582123bb2094098dc7464fdddf11`, base `feature/tab-v1c-git-adapter` alla head `27bf9c0afaebc1245d6dfc7c985940e3075591c6`.
- Compare #45 → #46: **41 commit ahead, 0 behind**. La precedente divergenza #45/#46 è risolta tramite merge commit non-forzato.
- PR #46 è riportata da GitHub come `mergeable=true`, `mergeable_state=clean`, ancora draft e non merged.
- GitHub Actions **run #218** (`Repository validation`) sul commit #46 `3d894c5`: **completed / success**.
- La CI verde non equivale a review completa né chiude i finding di sicurezza V1-C o il gate Goose.

### Verifiche locali sul commit 3d894c5

- `python scripts/validate_repo.py`: superato; 177 file tracciati, 39 Python, 8 shell; 8 esempi contratto e 4 schema.
- `python -m unittest discover -s tests/coordination -p 'test_*.py' -v`: **21/21 test superati** (8 Git adapter, 13 worker).
- `git diff --cached --check`: superato prima del commit.
- Merge commit: `3d894c5`, messaggio `Merge V1-C into TAB executor architecture`.
- Push effettuato su `docs/goose-termux-executor-architecture`; nessun push a `main`.

### Rilievi V1-C ancora aperti

La revisione statica già descritta sopra resta valida e non è stata chiusa dal riallineamento:

1. Definire un ambiente minimo e controllato per i subprocess Git/gh, evitando l'ereditarietà indiscriminata dell'ambiente del worker e mantenendo l'autenticazione nel meccanismo locale approvato.
2. Imporre nell'orchestratore/policy, prima del push, checkout pulito, base SHA atteso, enforcement effettivo di `scope.include/exclude`, secret scanning e test.
3. Definire recovery supervisionato per claim orfani; non introdurre takeover automatico.

### Stato operativo e prossime azioni

- V1-C resta una CLI esplicita: nessun polling continuo e nessuna invocazione Goose.
- TAB non è autorizzato a eseguire task remoti tramite Goose.
- Il gate `TAB_GOOSE_SECURITY_GATE.md` resta bloccante: isolamento OS e test avversariali non dimostrati.
- Mantenere tutte le PR draft; nessun merge/auto-merge, deployment o modifica runtime.
- Prossimo lavoro: chiudere e testare i rilievi V1-C, aggiornare la catena stacked quando necessario e mantenere il gate Goose separato.

---

## Addendum — hardening del Git adapter (28 novembre 2026)

La head della PR #46 contiene un primo hardening del trasporto V1-C:

- I subprocess Git e GitHub CLI usano un ambiente allowlist (PATH, HOME, TMPDIR, locale e SSH_AUTH_SOCK), senza ereditare variabili arbitrarie come GIT_DIR, GIT_CONFIG_COUNT, GIT_TRACE, GH_TOKEN o GITHUB_TOKEN. La configurazione Git di sistema e il prompt terminale sono disabilitati; autenticazione via SSH agent/credential helper locale e profilo gh.
- push_task_branch ora richiede base SHA completa e scope include/exclude; rifiuta checkout dirty (inclusi untracked), branch non discendenti dalla base, diff vuoto, path fuori include o coperti da exclude.
- Prima del push esegue un controllo euristico di pattern per chiavi private e token comuni GitHub/AWS/Slack. Non è un secret scanner completo e non va presentato come tale.
- La CLI publish richiede --expected-base, almeno un --include e accetta --exclude. I pattern devono essere approvati localmente e non copiati automaticamente dal task remoto.
- Aggiunti test per allowlist ambiente, push valido, path fuori scope, exclude, pattern segreti e checkout dirty.

Commit della tranche di hardening: 088b121, 2a05920, d7ffc9a, 5d03704, f40d89f (head aggiornata progressivamente durante la revisione).

**Stato delle verifiche:** la suite GitHub Actions deve essere valutata sulla head finale della PR, non sui commit intermedi. Non sono ancora dichiarati test verdi per questa head. I test sintetici non dimostrano l'autenticazione reale su Termux né l'efficacia completa del controllo segreti.

**Limiti residui:** non esiste ancora un orchestratore che derivi in modo verificabile lo scope da policy locale immutabile e dal task validato. Il chiamante della CLI deve quindi fornire pattern già approvati localmente; il task remoto non è autorizzazione. Prima dell'uso operativo restano necessari secret scanning dedicato, review dei pattern e dei casi limite Git, test su Termux in checkout sacrificabile e chiusura del gate Goose. Nessuna invocazione Goose, polling automatico, deployment, merge o modifica a main.

### Esito CI intermedio e correzione fixture

La run #222 (commit test `d7ffc9a`, merge ref della PR #46) ha superato repository validation e 102 test router, ma ha fallito 5 nuovi test Git adapter perché il clone sintetico `worker` non aveva `user.name`/`user.email` configurati prima di creare il commit fixture. La fixture è stata corretta nel commit `138ecf4`. Nel frattempo il metodo di push è stato ulteriormente irrobustito: verifica che HEAD coincida con il branch richiesto e pubblica/scansiona lo SHA esatto già verificato, evitando una risoluzione tardiva del ref locale.

La run #222 non certifica la head corrente `138ecf4`: è un esito negativo su un commit precedente. Non è stata rilevata una nuova run associata alla head corrente al momento di questo addendum. La CI finale resta quindi da ottenere e verificare.
### CI aggiornata — run #229

GitHub Actions run #229 (`Repository validation`) ha concluso `success` sul commit `faaf4c3`. Tutti gli step sono verdi: repository validator, router regression tests e TAB worker tests. La suite TAB su quel commit comprende i nuovi test per ambiente allowlist e pubblicazione controllata; la run precedente #222 resta un fallimento storico dovuto alla fixture priva di identità Git.

La head corrente `2a3a8bd` è successiva al commit verificato da #229 e aggiunge un test specifico per il rifiuto del protocollo remoto `ext::` e un aggiornamento documentale. Il codice di produzione in `git_adapter.py` è quello già validato da #229; il nuovo test aggiunto dopo #229 non è ancora incluso in una run CI. Non dichiarare quindi CI sulla head esatta.

Ulteriori protezioni incluse nel codice validato: remote limitati a HTTPS/SSH/SCP o path locali assoluti per fixture; protocollo Git ext rifiutato; hook del repository disabilitati nei subprocess; scope.exclude validato come lista; SHA del branch fissato prima dei controlli e usato per diff, secret-pattern scan e push.
### Verifica conclusiva CI sulla head corrente

GitHub Actions run #231 (Repository validation) sul commit esatto 76d03f5 della head PR #46 ha concluso success. Tutti gli step sono verdi: repository validator, router regression tests e TAB worker tests. La suite TAB ha eseguito 28 test, tutti superati. Questo esito supersede le note precedenti che indicavano l'assenza di CI sulla head finale.

Questo risultato certifica i test automatici del repository su GitHub Actions, non un test su Termux, non una certificazione di sicurezza e non chiude il gate Goose.
### CI finale sulla head documentale aggiornata

La run #232 (`Repository validation`) sul commit esatto `2188b31` ha concluso `success`. Tutti gli step sono verdi, inclusi repository validator, router regression tests e TAB worker tests: **28/28 test TAB superati**. La run #231 aveva già validato il codice di hardening; #232 conferma anche la head documentale aggiornata.

---

## Addendum — stato verificato e piano operativo (28 novembre 2026, head PR #46 f528651)

Questo addendum supersede gli snapshot precedenti di stato PR/CI e riallineamento contenuti in questo documento. Le evidenze storiche restano conservate, ma non descrivono lo stato corrente.

### Stato GitHub verificato

| PR | Tranche | Head verificata | CI sulla head | Stato |
|---|---|---|---|---|
| #43 | V1-A protocollo/policy | d3c61d8436c831419bf224300277afd4e24918c9 | run #215 success | open, draft, non-merged |
| #44 | V1-B worker offline | 579a7e3cd1ad574e6b629759ebcf0c4d506ee56d | run #216 success | open, draft, non-merged |
| #45 | V1-C Git adapter | 27bf9c0afaebc1245d6dfc7c985940e3075591c6 | run #217 success | open, draft, non-merged |
| #46 | V1-D architettura/hardening | f52865125c60783fbc37b7006c16ef776f7a853a | run #233 success | open, draft, non-merged |

- Compare #45 → #46: 58 commit ahead, 0 behind; GitHub riporta #46 mergeable.
- Review submission e thread inline: nessuno rilevato sulle PR #43–#46 al controllo.
- Nessuna PR è stata approvata o integrata. La CI verde non equivale a review o certificazione di sicurezza.
- La head PR #46 include l'hardening Git adapter: ambiente subprocess allowlist, remote/protocol restrictions, hook disabilitati, checkout/base SHA/scope checks e secret-pattern heuristic. La scansione segreti resta euristica e non sostituisce uno scanner dedicato.
- La verifica locale comunicata dall'utente sul checkout Termux ha superato repository validator (177 file tracciati, 39 Python, 8 shell), 8 esempi/4 schemi e 21/21 test TAB. Il checkout locale mostrato era pulito sul branch feature/tab-v1d, ma il suo SHA non va confuso con la head GitHub PR #46 finché non viene verificato un nuovo fetch/compare.

### Issue di coordinamento

Aperta [issue #47 — Complete the supervised Git-only orchestrator before Goose integration](https://github.com/FrancescoCognome/termoose/issues/47), che raccoglie sequenza, criteri di accettazione e gate.

### Piano prioritario

1. **Consolidamento PR:** review cumulativa #43 → #44 → #45 → #46; aggiornare descrizioni e dipendenze; mantenere draft finché i rilievi non sono chiusi. Nessun merge/auto-merge.
2. **Orchestratore Git-only one-shot:** integrare intake, validazione, policy locale indipendente, claim, workspace, controlli allowlist, report e pubblicazione branch/PR draft. Goose deve essere assente o hard-disabled in questa fase.
3. **Policy e pubblicazione:** lo scope effettivo proviene dalla policy locale; il task remoto può soltanto restringerlo. Imporre checkout pulito, base SHA attesa, include/exclude, limiti di risorse, scanner segreti dedicato e test prima del push.
4. **Lifecycle:** polling continuo non abilitato di default; nessun takeover automatico, retry di esecuzione incerta o doppia esecuzione; recovery claim solo supervisionato.
5. **Test:** unit e synthetic end-to-end con bare remote/fake runner, inclusi casi avversariali per path/symlink, env injection, hook/protocol, scope expansion, output overflow, timeout e claim concorrenti.
6. **Termux:** eseguire in seguito un test su checkout sacrificabile e verifica autenticazione senza mostrare credenziali. Nessuna installazione o modifica runtime in questa fase.
7. **Goose e deployment:** gate OS su filesystem/processi/rete e test avversariali prima di qualsiasi adapter reale; deployment rehearsal e autorizzazione separata solo dopo il gate.

### Limiti e confini attuali

- V1-C resta una CLI esplicita: non esistono ancora polling, orchestratore e report automatici end-to-end.
- Nessuna invocazione Goose è autorizzata; il gate in TAB_GOOSE_SECURITY_GATE.md resta bloccante.
- Nessuna modifica runtime Termux/Android, installazione/aggiornamento Goose, accesso a dati personali o credenziali.
- Nessun push a main, merge/auto-merge, force-push o takeover automatico.
- I task e i contenuti del repository restano input non attendibili. La policy locale non è modificabile da remoto.

### Stato attività programmata

Le istruzioni dell'attività “Controllo Termoose” sono state aggiornate per proseguire con implementazioni incrementali nel repository, test e PR draft, non soltanto controlli di stato. La configurazione restituita indica tuttavia l'attività disabilitata/pausata; non va considerata un'esecuzione notturna attiva finché non viene riabilitata dal supervisore.


---

## Addendum — V1-E prima tranche: policy locale e planning (29 novembre 2026)

La branch `feature/tab-v1e-local-policy` introduce una prima base dell'orchestratore Git-only:

- `coordination/worker/policy.py`: LocalPolicy immutabile, costruita dal chiamante locale fidato; allowlist dei controlli, include/exclude e limiti di risorse.
- `coordination/worker/orchestrator.py`: piano deterministico associato a task SHA-256 e policy ID; rifiuta check fuori allowlist e mantiene distinti i due insiemi include.
- Un path concreto deve soddisfare contemporaneamente include locale e include task; qualsiasi esclusione locale/remota prevale.
- `tests/coordination/test_orchestrator.py`: test per espansione scope, allowlist, hash, limiti file, esclusioni e mismatch tra piano/policy.
- Documentazione worker, indice e manifest aggiornati.

**Limite esplicito:** è soltanto planning. Non integra fetch Git, claim, workspace, runner, timeout/output enforcement runtime, secret scanner, report, pubblicazione o polling. Non invoca Goose. Il loader locale è ora implementato in policy_store.py: richiede un percorso assoluto fuori dal checkout, file regolare non symlink, ownership UID corrente, assenza di write per gruppo/altri, O_NOFOLLOW, limite 16 KiB e JSON rigoroso. Intake V1-C e piano policy sono ora collegati nel lifecycle one-shot: plan legge e classifica l'inbox senza claim; claim richiede un task ID esplicito, ripete il fetch, verifica lo stesso SHA-256, crea il ref remoto esclusivo e registra uno stato locale minimale sotto .git/tab-state. Non è integrato alcun runner, workspace o report end-to-end.

La branch deriva dalla head PR #46 `4039d625649e29c84085ff292daed032ca07c4a7`; la PR stacked V1-E deve avere come base `docs/goose-termux-executor-architecture`. Test e CI vanno dichiarati solo dopo l'esito sulla head esatta della PR. Nessun merge, push a main, deployment o modifica Termux.


### Verifica CI V1-E — codice e test

La head di codice `e15e66c90db4e021eb73be281363662f1e706ea6` ha superato:
- GitHub Actions run #249 (push) e #250 (pull_request), entrambe success.
- Repository validator: 181 file tracciati, 42 file Python, 8 shell; 8 esempi contratto e 4 schemi.
- Test router: 102/102.
- Test coordinamento TAB: 42/42, inclusi i nuovi test V1-E.

La suite verifica la policy locale immutabile, la congiunzione degli scope, il binding del piano a task/hash/policy e i limiti. Questi risultati non attestano un orchestratore end-to-end né test Termux/Goose.

L'aggiornamento documentale che ha prodotto la head 0caf28b63a889dfc79a20931030bd79c49160b5c è stato validato dalla run #251 (push), anch'essa success: 181 file tracciati, 42 Python, 8 shell, 8 esempi/4 schemi, 102 test router e 42 test TAB. La run #251 è riferita esattamente a quella head.


### Addendum — V1-E intake one-shot e claim supervisionato (29 novembre 2026)

La branch V1-E collega ora le primitive precedenti in un lifecycle esplicito, senza esecuzione:

- `plan_pending_tasks` esegue un fetch singolo, applica LocalPolicy e classifica i task come `ready-to-claim` o `blocked`; non crea claim.
- `claim_task` richiede un task ID esplicito, riapplica la policy e invoca il claim Git soltanto dopo esito positivo.
- Il claim rifà il fetch e verifica `expected_task_sha256`: una modifica del task tra planning e claim blocca l'acquisizione.
- Lo stato minimale viene scritto sotto `.git/tab-state`; checkout con .git non reale, metadata non posseduti dall'utente, directory non privata o stato preesistente vengono rifiutati.
- Un claim remoto incerto o una persistenza locale fallita richiedono ispezione manuale; nessun retry/takeover automatico.
- La CLI `coordination.worker.orchestrator_cli` espone soltanto `plan` e `claim TASK_ID`. Nessun runner, polling, Goose o pubblicazione orchestrata.

Verifica sulla head codice `969c9c894d4a9689acf6c0200fc539d20870dd87`:
- GitHub Actions run #296 (push): success.
- Repository validator: 186 file tracciati, 47 Python, 8 shell; 8 esempi contratto e 4 schemi.
- Router regression: 102/102.
- TAB coordination: 60/60.

La presente appendice aggiorna soltanto lo stato documentale; la nuova head richiede una nuova run CI prima di considerare aggiornata la readiness.


### Nota V1-E — controlli baseline obbligatori (29 novembre 2026)

La LocalPolicy richiede ora uno o più `required_checks`, che devono essere inclusi nell'allowlist locale. Il piano li aggiunge sempre ai controlli richiesti dal task: il task non può sopprimere i controlli baseline omettendoli da `requested_checks`.

Verifica sulla head `8d9665aba9b1417cfe6b09b8519db68dba7b98df`:
- GitHub Actions run #312 (push) e #313 (pull_request): success.
- Repository validator: 186 file tracciati, 47 Python, 8 shell; 8 esempi/4 schemi.
- Router regression: 102/102.
- TAB coordination: 62/62.

Questa nota è documentale; la head aggiornata deve superare una nuova run CI.


---

## Addendum — V1-H workspace snapshot non esecutiva (29 novembre 2026)

La branch `feature/tab-v1h-safe-workspaces`, stacked su V1-G, introduce `coordination.worker.create_workspace`:

- Verifica checkout dedicato, ownership e permessi di `.git`, identità dei commit e ancestry `source_commit` → `expected_base`.
- Legge l'albero tramite `git ls-tree` e i blob tramite `git cat-file --batch`, evitando checkout/worktree/archive, hook, filtri smudge e attributi `export-ignore/export-subst`.
- Crea una snapshot privata sotto `.git/tab-workspaces`, senza metadata Git, branch, remote o hook.
- Rifiuta symlink, submodule, mode non supportati, path non UTF-8/assoluti/traversal, componenti `.git`, duplicati e limiti file/byte superati.
- Nessun file viene eseguito. La snapshot non è una sandbox OS e non limita processi, rete o syscall.

Test aggiunti in `tests/coordination/test_workspace.py`: snapshot dal commit e non dal working tree, assenza di `.git`, permessi, rifiuto symlink/traversal, ancestry, limiti e protezione dagli attributi Git archive.

**Non ancora collegato:** lifecycle, claim, report, runner, commit/push e cleanup supervisionato. Non è stato eseguito alcun task né invocato Goose. La CI sulla head finale di V1-H deve essere verificata prima di dichiarare la tranche validata.


### Verifica CI V1-H — head esatta

Head PR #51: `11b825ec7afe6c8919db52350733110ea3f3d6cf`.
- GitHub Actions run #344 (push): success.
- GitHub Actions run #345 (pull_request): success.
- Repository validator: 193 file tracciati, 51 Python, 8 shell; 8 esempi contratto e 4 schemi.
- Router regression: 102/102.
- TAB coordination: 75/75, inclusi i 6 test workspace.
- Nessun ResourceWarning residuo nei test workspace.

La PR #51 resta draft/non-merged, 19 commit ahead e 0 behind rispetto alla base V1-G, mergeable=true, zero review thread. La CI verifica il comportamento sintetico su GitHub Actions; non prova isolamento OS, autenticazione Termux, esecuzione Goose o deployment.


---

## Addendum — V1-I manifest e rilevamento diff workspace (29 novembre 2026)

V1-I estende la snapshot V1-H con:
- sidecar JSON privato e append-only per workspace, contenente task ID, commit base/source, path, SHA-256, dimensione e bit eseguibile di ogni blob;
- digest SHA-256 del manifest incluso nella WorkspaceReceipt;
- `inspect_workspace_changes`, che valida il digest e restituisce added/modified/deleted con ordinamento deterministico;
- rifiuto di symlink, hardlink, file speciali, path non validi, ownership/perms non privati e limiti superati;
- test per diff, integrità manifest, symlink e hardlink.

La funzione è read-only e non esegue file. Il digest è un controllo d'integrità rispetto al receipt fidato, non un confine contro un processo ostile con lo stesso UID. Non è collegata al lifecycle, non effettua check statici, commit, push o pubblicazione. Cleanup supervisionato e gate OS restano aperti.


---

## Addendum — V1-J controlli statici trusted (29 novembre 2026)

La branch V1-J aggiunge `run_static_checks`, registry locale con implementazioni built-in per:
- integrity del manifest/filesystem;
- scope AND tra policy locale e task remoto;
- sintassi Python via tokenizer/compiler senza esecuzione;
- sintassi JSON UTF-8 con rifiuto chiavi duplicate e costanti non standard.

La policy deve richiedere `workspace-integrity` e `path-scope`. Check approvati ma non implementati (ad esempio `repository-validation`) vengono bloccati, mai delegati a script presenti nella workspace. I parser sono limitati a 1 MiB per file e 10 MiB complessivi, ma non hanno ancora hard CPU timeout né isolamento OS; non sono una sandbox contro exploit dei parser. I report possono essere persistiti localmente e continuano a dichiarare execution non avvenuta e Goose non invocato.

Nessun task code viene eseguito; nessun shell/subprocess, runner, test dinamico, secret scanner, commit, push, polling o Goose. La CI sulla head codice `f4cec5641bc0f2f55301a15faef3d803fe440b4a` è verde: run #358 (push) e #359 (pull_request) success; validator 197 file/53 Python/8 shell, 8 esempi/4 schemi; router 102/102; TAB 84/84.


### V1-J — hardening del contratto dei check

Il campo task `requested_checks` ora accetta esclusivamente ID lowercase (`[a-z][a-z0-9_-]{0,63}`), mai comandi shell o stringhe eseguibili. Lo schema v1, il core validator e il template sono allineati; aggiunto test negativo. Il protocollo chiarisce che gli ID senza implementazione trusted sono bloccati, non delegati a script nel repository.


---

## Addendum — V1-K preparazione supervisionata one-shot (29 novembre 2026)

V1-K collega claim e workspace in una CLI esplicita `prepare TASK_ID`:
- valida il task contro LocalPolicy;
- limita il campo task `base_ref` a `LocalPolicy.allowed_base_refs` (default main);
- fetch della base approvata e risoluzione a commit SHA completo prima del claim;
- crea claim remoto esclusivo legato al digest del task e del piano;
- ripete fetch e verifica task/plan digest;
- snapshot privata V1-H con manifest V1-I;
- persiste receipt workspace e base commit in `.git/tab-state`;
- scrive report locale `phase=claimed`, con base ref e commit SHA esatto, check `not-run`, execution non avvenuta e Goose non invocato.

Se il fetch base fallisce, il claim non viene creato. Se il claim remoto riesce ma la preparazione workspace/persistenza fallisce, lo stato resta claimed e richiede recovery manuale. Nessun retry/takeover. La CLI non esegue task, check, runner o Goose; non crea branch/commit/PR e non avvia polling. La workspace resta una snapshot non sandbox.


### Verifica CI V1-K — head codice

Head codice PR #54 `b6905b01ff8f96a6023d5b92c9a48d45de042b95`: run #410 (push) e #411 (pull_request) success; repository validator 198 file/53 Python/8 shell, 8 esempi/4 schemi; router 102/102; TAB coordination 96/96. La head successiva di sola documentazione richiederà la nuova CI automatica.


---

## Addendum — V1-L check one-shot (29 novembre 2026)

V1-L aggiunge `check TASK_ID` per task già claimed/prepared:
- verifica stato locale privato, task SHA-256, commit inbox esatto e plan digest rispetto alla policy corrente;
- ricostruisce il receipt workspace e verifica manifest/diff;
- invoca esclusivamente la registry statica V1-J;
- scrive report append-only e aggiorna stato a checks-passed/failed/blocked;
- exit code 0 solo per checks passed, 1 per failed/blocked, 2 per errore lifecycle.

Non crea claim, non effettua retry/polling, non esegue script/test del repository, codice task o Goose. I parser sono bounded ma in-process, senza hard CPU timeout o isolamento OS. CI sulla head codice `fbc0b11824cded6bccdd9e553634ebe53828782f` verde: run #420 (push) e #421 (pull_request) success; validator 199 file/53 Python/8 shell, 8 esempi/4 schemi; router 102/102; TAB 98/98.


---

## Addendum — V1-M secret scanner redatto (29 novembre 2026)

La registry V1-J include ora `secret-scan`, obbligatorio nella policy locale insieme a integrity e scope. Scansiona i file changed con regole provider per private key, AWS, GitHub, OpenAI, Anthropic, npm, Slack, Google, Stripe, Twilio, JWT e assegnazioni generiche; aggiunge euristica Shannon entropy. File sorgente max 1 MiB, totale 10 MiB. Findings esposti solo come path/line/rule; report contiene solo conteggio e riepilogo, lo stato solo il conteggio. Valori segreti non vengono registrati.

È uno scanner euristico non esaustivo, con possibili falsi positivi/negativi e file binari con NUL esclusi; non è garanzia di assenza segreti e non sostituisce Gitleaks/TruffleHog/GitHub secret scanning o review umana. Nessuna pubblicazione è autorizzata da questo check da solo. CI sulla head codice `f0cb3ae3f79087eb5948ddd549c903532accf157` verde: run #431 (push) e #432 (pull_request) success; validator 200 file/53 Python/8 shell, 8 esempi/4 schemi; router 102/102; TAB 101/101.


## Aggiornamento V1-N — 29 novembre 2026

La catena TAB prosegue oltre V1-M; le tranche più recenti sono PR #51–#56. V1-N aggiunge un gate di preflight della pubblicazione, senza effettuare pubblicazione.

- Verifica che il report sia della fase `checks` e abbia stato `passed`.
- Verifica task digest, plan digest, policy ID e base commit.
- Richiede il passaggio di tutti i controlli `required_checks`, incluso `secret-scan`.
- Ricontrolla lo scope e rifiuta diff vuoti o oltre il limite locale.
- Produce un candidato `agent/goose/TAB-...` e hash SHA-256 del diff e del report.

La CLI `publish-plan TASK_ID` ripete i controlli e restituisce il candidato. Non crea commit, non modifica branch, non esegue push, non apre PR e non invoca Goose. Il report mantiene `publication=not-authorized`.

### Gate ancora aperti

1. **Runner/Goose:** nessun task code viene eseguito. Serve un isolamento OS verificato su processi figli, filesystem e rete; PRoot, prompt e approval modes non bastano.
2. **Pubblicazione effettiva:** manca la conversione controllata della workspace verificata in commit, il push con base/diff ricontrollati e la creazione orchestrata della PR draft.
3. **Secret scanning:** V1-M resta euristico; non costituisce garanzia completa né sostituisce un controllo dedicato.
4. **Polling/recovery:** non implementati; nessun takeover o retry automatico.
5. **Termux deployment:** TAB non è installato né operativo sul dispositivo. Nessun comando operativo è richiesto all'utente in questa fase.

Non integrare le PR automaticamente solo perché la CI è verde. Nessun merge su `main`, nessuna invocazione Goose e nessuna modifica al runtime Termux.


---

## Addendum — preflight namespace Android/Termux (29 novembre 2026)

Il controllo Termux ha identificato `unshare` di util-linux 2.42.4 in `$PREFIX/bin/unshare`. Il tentativo combinato `--user --map-root-user` fallisce con `Invalid argument`. I tentativi precedenti di mount, PID e network erano tutti subordinati alla creazione del namespace utente e quindi non costituiscono test indipendenti.

Nel processo corrente sono leggibili i riferimenti `mnt:[4026535629]` e `net:[4026531840]`; i riferimenti user e pid non sono stati restituiti da `readlink`. I due sysctl `user.max_user_namespaces` e `kernel.unprivileged_userns_clone` non sono leggibili/disponibili da Termux. Questi dati non determinano da soli la causa del fallimento e non dimostrano che i namespace mnt/net siano creabili.

È documentato un successivo test read-only indipendente per `--user`, `--mount`, `--pid --fork` e `--net`, senza anteporre un user namespace agli ultimi tre. Fino a quando non saranno verificati isolamento filesystem/processi/rete e limiti di risorse, il gate Goose resta bloccante: nessuna esecuzione di task remoti, nessuna invocazione Goose e nessuna modifica runtime. Dettagli e output di riferimento: `docs/TAB_ANDROID_NAMESPACE_PREFLIGHT_2026-11-29.md`.


---

## Addendum — esito prove indipendenti namespace Android/Termux (29 novembre 2026)

Le prove indipendenti eseguite da Termux con util-linux 2.42.4 hanno restituito:

| Namespace | Risultato | Exit |
|---|---|---:|
| user (`--user`) | `Invalid argument` | 1 |
| mount (`--mount`) | `Operation not permitted` | 1 |
| PID (`--pid --fork`) | `Operation not permitted` | 1 |
| network (`--net`) | `Operation not permitted` | 1 |

I test mount/PID/network sono stati eseguiti senza un user namespace preliminare e quindi i risultati sono indipendenti. L'interpretazione è limitata al contesto Termux provato: user namespace fallisce con EINVAL, mentre mount/PID/network sono negati con EPERM. Non si conclude che il kernel sia privo del supporto; si conclude che il processo Termux corrente non può creare i namespace richiesti con questi comandi.

**Decisione:** la sandbox basata su `unshare` non è disponibile nel contesto verificato. Il gate Goose resta bloccante; nessuna esecuzione remota, invocazione Goose, polling operativo, escalation, installazione o modifica runtime. PRoot e approval modes non sono sostituti di un confine OS. Le alternative (TAB Git-only, executor remoto isolato o altro confine verificabile) restano da valutare, non approvate per deployment. Dettagli: `docs/TAB_ANDROID_NAMESPACE_RESULTS_2026-11-29.md`.


---

## Aggiornamento — modello di fiducia e piano esecuzione (29 novembre 2026)

Il piano distingue tre modalità che non devono essere confuse:

1. **TAB Git-only:** percorso di sviluppo immediato, non esegue codice dei task e non invoca Goose.
2. **Goose manuale supervisionato:** resta possibile come uso diretto dell'utente su Termux, ma non costituisce un executor confinato né abilita TAB.
3. **Goose automatico tramite TAB:** resta bloccato fino a un confine OS verificato su filesystem, processi, rete e risorse.

Le prove indipendenti `unshare` hanno escluso questa strategia nel contesto Termux testato. Non sono autorizzati workaround con root/escalation, PRoot come presunta sandbox, installazioni o modifiche runtime.

**Prossime tranche:**
- completare e rivedere la catena TAB Git-only indipendentemente da Goose;
- valutare soltanto a livello progettuale alternative di confinamento Android/Linux/remoto;
- documentare impatto sui servizi locali e sui trust boundary;
- sottoporre all'utente qualsiasi scelta di executor o revisione D-022;
- prototipo, Goose adapter e deployment solo dopo decisione e gate espliciti.

Dettagli e criteri di accettazione: [TAB_EXECUTION_TRUST_MODEL.md](TAB_EXECUTION_TRUST_MODEL.md). Nessun task remoto è stato eseguito e nessuna invocazione Goose è avvenuta.


## Revisione cumulativa V1-N — blocco publisher legacy (29 novembre 2026)

La review della catena Git-only ha rilevato un bypass concreto: `coordination/worker/git_cli.py publish` eseguiva push del branch e creazione PR usando pattern `--include/--exclude` passati dal chiamante, senza richiedere il report `checks=passed`, il plan digest, la policy locale caricata dal file fidato o l'evidenza `publish-plan` V1-N. Il controllo scope interno a `GitTransport.push_task_branch` non sostituisce il gate end-to-end.

**Mitigazione in PR V1-O:** il comando legacy `publish` è disabilitato e restituisce errore prima di inizializzare GitTransport, leggere il body file, effettuare push o contattare GitHub. Le primitive di trasporto restano API di basso livello e non sono un publisher autorizzato.

**Conseguenza:** V1-N produce ancora soltanto un candidato non mutante. Non esiste un publisher attivo. Un'eventuale integrazione futura deve consumare nel medesimo flusso il report verificato, plan/policy/task digest, base SHA, changed paths e secret scan; deve poi creare solo branch dedicata e PR draft. Merge e main restano esclusi.

La CI è stata estesa per includere le branch di trust model e V1-O, perché la configurazione precedente non attivava il workflow per tutte le PR stacked recenti.


## Revisione V1-P — integrità URL fetch/push Git (29 novembre 2026)

La review ha rilevato che il trasporto validava il solo URL restituito da `git remote get-url`, senza confrontarlo con gli URL di push effettivi. Una configurazione locale `remote.<name>.pushurl` differente poteva quindi instradare un eventuale push verso un endpoint diverso da quello usato per il fetch.

**Mitigazione in PR V1-P:** il costruttore `GitTransport` richiede esattamente un URL fetch e un URL push, identici dopo la risoluzione Git. Configurazioni multi-fetch, multi-push o con pushurl separato falliscono prima di ogni operazione remota. Aggiunti test sintetici per pushurl divergente e fetch URL multipli.

**Limiti residui:** la configurazione Git locale del checkout resta una radice di fiducia; questo controllo non impone un'allowlist di host, non neutralizza tutte le direttive di configurazione Git e non è un confine OS. Non usare checkout importati da task o repository non attendibili.


## Revisione V1-S — pulizia workspace se il claim non avviene (29 novembre 2026)

La sequenza V1-R crea e valida la snapshot prima del claim remoto. Se `claim_task()` si arresta con un errore locale certo prima della mutazione (per esempio uno stato locale già esistente), la snapshot appena creata e il manifest restavano però orfani in `.git/tab-workspaces`.

**Mitigazione in PR V1-S:** aggiunta una routine di cleanup che accetta soltanto la receipt appena prodotta e verifica directory privata, percorso atteso, ownership, tipo/permessi del manifest e SHA-256 prima della rimozione. Gli errori pre-mutation certi attivano la pulizia. Gli esiti remoti incerti e i fallimenti di persistenza successivi al claim conservano invece la snapshot per il recovery manuale.

Test di regressione: cleanup quando lo stato locale blocca il claim; conservazione della snapshot quando il trasporto segnala un esito remoto incerto.

**Limiti:** non è una protezione da processi ostili con lo stesso UID e non introduce recovery automatico. Goose, polling esecutivo e publisher restano disabilitati.


## Revisione V1-T — disattivazione del claim legacy fuori policy (29 novembre 2026)

La review cumulativa ha rilevato che `coordination.worker.git_cli claim` invocava direttamente `GitTransport.claim()`, senza passare dalla LocalPolicy né creare lo stato/workspace del lifecycle `prepare_task()`. Pur non eseguendo codice, il comando poteva creare un claim remoto permanente fuori dal percorso supervisionato e lasciare il task senza stato locale correlato.

**Mitigazione in PR V1-T:** il comando legacy `claim` ora fallisce chiuso prima di aprire il checkout o contattare GitHub. `list` resta disponibile in sola lettura. L'acquisizione dei task passa esclusivamente da `orchestrator_cli prepare`, che applica la policy locale e lega il claim al digest del task. È stato inoltre disabilitato il comando `orchestrator_cli claim` claim-only: pur applicando LocalPolicy, lasciava un task claimed senza workspace e non esisteva un percorso di completamento tramite `prepare`.

Test di regressione con percorso repository inesistente: il comando legacy restituisce exit code 2 senza accesso al repository. Nessun claim remoto è stato creato durante la verifica.


## Revisione V1-U — binding del preflight al commit inbox verificato (29 novembre 2026)

La CLI `publish-plan` eseguiva `check_prepared_task()` e poi rifetch dell'inbox per ricostruire il piano. Tra le due letture, il task poteva essere ri-committato con contenuto identico: il digest restava uguale, ma il commit di provenienza del report non coincideva più con quello usato dal piano.

**Mitigazione in PR V1-U:** prima di costruire il piano, la CLI confronta il commit inbox e il digest del task rifetched con i valori del report static-check. Ogni differenza blocca il preflight e richiede di ripetere i controlli. Test sintetico con commit differente e digest invariato.

Il controllo riduce una finestra di stale evidence nel preflight non mutante; non sostituisce la ri-validazione immediatamente prima di qualsiasi futura mutazione di pubblicazione.


## Revisione V1-V — blob segreti in commit intermedi del branch (29 novembre 2026)

La review della primitiva `GitTransport.push_task_branch()` ha confermato il limite V1-Q: lo scanner esaminava il diff del tree finale. Un segreto introdotto e poi rimosso in commit successivi non compariva nel diff finale, ma il blob sarebbe rimasto raggiungibile nella storia trasferita dal push.

**Mitigazione in PR V1-V:** la primitiva accetta soltanto un branch composto da un singolo commit snapshot con parent esattamente uguale al base SHA approvato. Storie multi-commit, merge o parent differenti sono rifiutati prima del diff e del push. Test sintetico: commit intermedio contenente una private-key marker, rimosso nel commit successivo; il push viene bloccato.

Questo riduce il rischio nella primitiva low-level, ma non la rende un publisher autorizzato. Il CLI publisher resta disabilitato; un futuro publisher deve creare lo snapshot dal workspace verificato, consumare report/policy e ri-validare immediatamente prima della mutazione.


## Revisione V1-W — classificazione esito del claim (29 novembre 2026)

La review di V1-S ha mostrato che `claim_task()` convertiva ogni `GitAdapterError` di `GitTransport.claim()` in esito remoto incerto. Anche errori avvenuti prima del push (per esempio task cambiato dopo il planning, lock o fetch fallito) lasciavano quindi workspace e manifest orfani, pur senza un claim creato dal worker.

V1-W introduce `ClaimNotCreatedError` per i rifiuti pre-mutation e per il caso in cui un altro worker abbia vinto il claim; `ClaimResultUncertainError` per errori dopo l'inizio del push o per verifica remota non conclusiva. Il lifecycle esegue cleanup receipt-bound solo per il primo tipo; preserva gli artefatti per il secondo e per errori adapter non classificati. I test sintetici verificano che il rifiuto certo rimuova workspace/manifest e che l'esito incerto li conservi.

La classificazione riduce residui locali e recovery manuale, ma non risolve claim orfani remoti né introduce takeover/retry automatici. Nessun task viene eseguito; Goose, polling e publisher restano disabilitati.


## Revisione V1-X — FETCH_HEAD condiviso tra operazioni concorrenti (29 novembre 2026)

`fetch_tasks()` e `fetch_commit()` usavano FETCH_HEAD come stato implicito condiviso senza un lock comune. Il claim aveva un lock proprio, ma le fetch read-only non lo rispettavano: un'altra invocazione TAB poteva sostituire FETCH_HEAD tra `fetch` e `rev-parse`/`ls-tree`/`cat-file`, mescolando commit e contenuti durante la lettura dell'inbox.

V1-X introduce un lock unico `.git/tab-worker.lock` per `fetch_tasks()`, `fetch_commit()` e `claim()`. Il claim chiama la variante interna non-locking di `fetch_tasks()` mentre detiene già il lock. Lock contention causa un errore fail-closed prima di iniziare la fetch o il claim; un vecchio lock nel path precedente viene rilevato dal claim e richiede recovery manuale. Test dedicati verificano che entrambe le fetch rispettino il lock e che il claim non crei un ref quando il lock è occupato.

Il lock coordina solo le operazioni TAB che lo rispettano nello stesso checkout; non protegge da comandi Git esterni che modificano FETCH_HEAD senza usare il lock. Il checkout deve quindi restare dedicato al worker. Nessun polling, Goose o task execution.


---

## Verification refresh and V1-Z implementation — 30 November 2026

This addendum supersedes earlier snapshot statements about the current GitHub PR/CI state. Historical device inventories and audit evidence retain their original dates and scope.

### Repository and stacked PR chain

- Default branch `main` was observed at `7e1d943e70db5f8a948bf1f842e3f36ced5fba20`.
- PRs #43–#46 are still open, draft and not merged. No review submissions or inline review threads were returned for these four PRs.
- Exact head CI was re-queried for each PR:
  - #43 `d3c61d8436c831419bf224300277afd4e24918c9` — run `46187220846`, completed/success.
  - #44 `579a7e3cd1ad574e6b629759ebcf0c4d506ee56d` — run `46190966370`, completed/success.
  - #45 `27bf9c0afaebc1245d6dfc7c985940e3075591c6` — run `46191305468`, completed/success.
  - #46 `4039d625649e29c84085ff292daed032ca07c4a7` — run `46196591835`, completed/success.
- GitHub compare reports the stacked links as non-diverged: #43 is 26 commits ahead of `main`/0 behind; #44 is 19 ahead of #43/0 behind; #45 is 35 ahead of #44/0 behind; #46 is 59 ahead of #45/0 behind. The compare base SHAs match the preceding PR heads. These counts do not constitute approval or merge authorization.
- PR #70 remains open/draft/non-merged at `c3dcdb38757dbd7ebcb37279a5d4e29db61c5f91`; run `46288240921` completed/success on that exact SHA.
- PR #71 remains open/draft/non-merged at `c71dac3dc65f57e4be0ddedb46b4a7603fc0cca2`, stacked on #70; run `46315933923` completed/success on that exact SHA. No review submissions or inline review threads were returned for #70 or #71.
- Issue #47 remains the coordination issue for completing the supervised Git-only orchestrator.

### Static review observations

- The #43→#46 dependency chain is now compare-clean in order; the earlier stale snapshot describing divergence is superseded.
- The V1-O legacy publish bypass remains disabled. V1-N is still non-mutating; low-level push/PR primitives are not an authorized publisher.
- The V1-T claim-only bypass remains disabled. `prepare` is the policy-bound acquisition path.
- V1-U binds publication preflight to the checked inbox commit and digest; V1-V restricts low-level publication to a single snapshot commit; V1-W distinguishes definite claim rejection from uncertain mutation; V1-X serializes TAB fetches sharing FETCH_HEAD.
- The claim path still needed to bind the full inbox commit, not only the JSON digest: identical task JSON can be re-committed under a different Git commit. V1-Z adds `expected_task_commit` checks at preparation, lifecycle claim and Git transport boundaries, before the remote claim mutation.

### V1-Z code implemented on the new stacked branch

Branch: `feature/tab-v1z-one-shot-orchestrator`, based exactly on PR #71 head `c71dac3dc65f57e4be0ddedb46b4a7603fc0cca2`.

- Added `coordination/worker/pipeline.py` and CLI `orchestrator_cli run TASK_ID`.
- The one-shot pipeline connects intake, independent LocalPolicy, exact commit/digest-bound prepare/claim, trusted static checks, report generation and the non-mutating publication preflight.
- A blocked task is reported and not claimed. Failed checks stop before publication preflight. A changed inbox commit/digest after checks blocks the candidate.
- The output explicitly remains `execution=not-performed`, `goose=not-invoked`, `polling=not-started`, `publication=not-authorized`.
- The command can create a supervised remote claim and private local workspace/reports, so it is an explicit operator command, not a scheduler. It does not execute task code, invoke Goose, create commits, push branches or open PRs.
- Added regression tests for same-content re-commit races, pipeline stop conditions and CLI dispatch. Added `docs/TAB_ORCHESTRATOR_V1Z.md`, worker README, docs index and manifest entries.
- Local test execution was unavailable: the container could not resolve `github.com` during a read-only `git ls-remote`; no local pass is claimed. GitHub Actions on the final PR head is required for CI evidence.

### Remaining gates

1. Obtain CI on the exact V1-Z PR head and inspect failures; no local test result is substituted.
2. Review the cumulative #43→#46 chain and later stacked PRs before any merge decision. All PRs remain draft; no merge/approval was performed.
3. Implement the supervised publisher as a separate tranche: local-only publication authorization, exact report/plan/task/base/diff revalidation, branch-only push and draft PR creation, with explicit handling of uncertain push/PR outcomes. No merge or push to `main`.
4. Keep Goose adapter, task execution, polling/scheduler and Termux deployment disabled. The Goose security gate and any separate supervisor authorization remain mandatory.


## V1-Z CI result — 30 November 2026

- PR #72 is open, draft, not merged and mergeable. It is stacked on PR #71; base SHA `c71dac3dc65f57e4be0ddedb46b4a7603fc0cca2`.
- Implementation/test head `ce1f9184f9c44c6f5408607fef1bc0ef9a8acbdb` passed GitHub Actions run `46348350372`.
- Repository validator: 212 tracked files, 59 Python files and 8 shell files.
- Router regression suite: 102/102 passed.
- TAB worker suite: 129/129 passed, including the new commit-binding, pipeline and CLI tests.
- No review submissions or inline review threads were returned for PR #72 at this check.
- The readiness/manifest documentation follow-up is a separate documentation-only commit after the tested implementation head; the final PR head must retain its own CI result. No runtime or Termux operation was performed.

---

## Verifica corrente — 30 novembre 2026 (fonte operativa aggiornata)

Questa sezione supersede gli snapshot GitHub precedenti del 28–29 novembre. Le evidenze runtime e i preflight Android conservano invece la propria data e il proprio perimetro: non sono stati ripetuti in questo controllo.

### Repository e catena PR

- `main` osservato a `7e1d943e70db5f8a948bf1f842e3f36ced5fba20`.
- Tutte le PR TAB elencate sotto sono open, draft, non merged e `mergeable=true` al momento del controllo.
- La catena #43 → #44 → #45 → #46 è lineare e non divergente: i base SHA coincidono esattamente con l'head della PR precedente; compare restituisce 0 commit behind per ciascun anello.
- Il successivo stack #48 → #72 mantiene le dipendenze dichiarate nei metadati delle PR. La PR #47 è l'issue di coordinamento, ancora aperta.
- Il branch `feature/tab-v1y-supervised-publisher` esiste già ma punta esattamente alla head #71 `c71dac3dc65f57e4be0ddedb46b4a7603fc0cca2`; rispetto alla head #72 è indietro di 20 commit. Non creare un branch omonimo. Prima di riutilizzarlo, fast-forward non-forzato con lease sullo SHA corrente, poi basare la tranche publisher sulla head #72.

### PR TAB: head e CI sulla revisione esatta

| PR | Head SHA completo | Workflow run sulla head | Esito |
|---:|---|---:|---|
| #43 | `d3c61d8436c831419bf224300277afd4e24918c9` | [46187220846](https://github.com/FrancescoCognome/termoose/actions/runs/46187220846) | success |
| #44 | `579a7e3cd1ad574e6b629759ebcf0c4d506ee56d` | [46190966370](https://github.com/FrancescoCognome/termoose/actions/runs/46190966370) | success |
| #45 | `27bf9c0afaebc1245d6dfc7c985940e3075591c6` | [46191305468](https://github.com/FrancescoCognome/termoose/actions/runs/46191305468) | success |
| #46 | `4039d625649e29c84085ff292daed032ca07c4a7` | [46196591835](https://github.com/FrancescoCognome/termoose/actions/runs/46196591835) | success |
| #48 | `029a30bf26ec15d187bb32719121748c3676d2d8` | [46244769716](https://github.com/FrancescoCognome/termoose/actions/runs/46244769716) | success |
| #49 | `ce0e88604871ff2e320fcadd9d45a2fc16ab9ac2` | [46245387477](https://github.com/FrancescoCognome/termoose/actions/runs/46245387477) | success |
| #50 | `0fefe416b3653f9a3e86f665f9b6bcffbb894a46` | [46245576194](https://github.com/FrancescoCognome/termoose/actions/runs/46245576194) | success |
| #51 | `0a0c5ab15bc95228b76bca6756cb5c23f6cfd402` | [46247867958](https://github.com/FrancescoCognome/termoose/actions/runs/46247867958) | success |
| #52 | `d47d1469ec57881a93c1a2c71f6c4b34b71200be` | [46248252589](https://github.com/FrancescoCognome/termoose/actions/runs/46248252589) | success |
| #53 | `86184c4638bda67ec513eece0aac300dfdc8787e` | [46248974888](https://github.com/FrancescoCognome/termoose/actions/runs/46248974888) | success |
| #54 | `05120d0b82aec3582fd83b98df1a2fc1d15386e5` | [46249822898](https://github.com/FrancescoCognome/termoose/actions/runs/46249822898) | success |
| #55 | `62b5726821161985132a70f72a8b6f64488cff45` | [46250271435](https://github.com/FrancescoCognome/termoose/actions/runs/46250271435) | success |
| #56 | `08787744f0969df8f5785dd3ed3f2dbe159aea3b` | [46250893969](https://github.com/FrancescoCognome/termoose/actions/runs/46250893969) | success |
| #57 | `5febf93a8c18eda51a756c77b611a00328eee9e5` | [46255374556](https://github.com/FrancescoCognome/termoose/actions/runs/46255374556) | success |
| #58 | `a7c5c99d767e1a0b68cebdebda625a16b02e93f1` | [46257545648](https://github.com/FrancescoCognome/termoose/actions/runs/46257545648) | success |
| #59 | `bf3daf469b35ee1e5dab72feabcb6058e2406571` | nessun run PR trovato | non verificato |
| #60 | `5748d0d4006147084eada907c5533040ab389f91` | nessun run PR trovato | non verificato |
| #61 | `4537f09c80830cb68daab916c1720f59a30e10b3` | [46260646365](https://github.com/FrancescoCognome/termoose/actions/runs/46260646365) | success |
| #62 | `f109555d381cfde00e1acd9b4a8887dde18b4356` | [46260819971](https://github.com/FrancescoCognome/termoose/actions/runs/46260819971) | success |
| #63 | `dc0d48b98b91d3999f5cdec6130538c1b84b0aa7` | [46269057709](https://github.com/FrancescoCognome/termoose/actions/runs/46269057709) | success |
| #64 | `420672cc25259a0122c3df30bf01cdbaa4920bf8` | [46286244166](https://github.com/FrancescoCognome/termoose/actions/runs/46286244166) | success |
| #65 | `bb25db7734f046e2e1f7e546eaa0cca510ee56bf` | [46286642867](https://github.com/FrancescoCognome/termoose/actions/runs/46286642867) | success |
| #66 | `8abeea59c8bd06c4c04a8e8ba53a08871d56a3c6` | [46286854764](https://github.com/FrancescoCognome/termoose/actions/runs/46286854764) | success |
| #67 | `b66909bc558574d05b87b525f74cbf206c859cf4` | [46287065300](https://github.com/FrancescoCognome/termoose/actions/runs/46287065300) | success |
| #68 | `6007cc21d25ffe863824b1f6e65db85124278d3c` | [46287691828](https://github.com/FrancescoCognome/termoose/actions/runs/46287691828) | success |
| #69 | `266d0f35b4f2c87d431ebafebec73019e38e1b1e` | [46287946958](https://github.com/FrancescoCognome/termoose/actions/runs/46287946958) | success |
| #70 | `c3dcdb38757dbd7ebcb37279a5d4e29db61c5f91` | [46288240921](https://github.com/FrancescoCognome/termoose/actions/runs/46288240921) | success |
| #71 | `c71dac3dc65f57e4be0ddedb46b4a7603fc0cca2` | [46315933923](https://github.com/FrancescoCognome/termoose/actions/runs/46315933923) | success |
| #72 | `c3361abf2c969f9281e8594b6a1d11f53af50f06` | [46348661856](https://github.com/FrancescoCognome/termoose/actions/runs/46348661856) | success |

I run #59 e #60 non sono stati trovati dall'endpoint dei workflow PR sulla rispettiva head; non vanno descritti come CI verde. Tutte le altre righe riportano un run completato con successo sulla SHA indicata.

### Review, issue e finding della catena

- Review submission vuote su #43, #44 e #48–#72, salvo i due COMMENT aggiunti in questo controllo a #45 e #46. Non è stata inviata alcuna APPROVE o REQUEST_CHANGES; nessuna PR è stata approvata o resa pronta.
- #45: commento di review sulla CLI publish V1-C, che nella tranche iniziale chiamava direttamente primitive di push/PR senza prova di policy/report/task scope.
- #46: commento di review sul fatto che --include/--exclude erano parametri del chiamante e che la scansione del solo diff finale non copriva blob in commit intermedi. Le mitigazioni sono nelle PR successive #61 (disabilitazione del publisher legacy) e #67 (unico commit snapshot parentato al base); non retroagiscono nei diff delle PR #45/#46.
- Issue [#47](https://github.com/FrancescoCognome/termoose/issues/47) resta aperta. È stato aggiunto un commento con lo stato V1-Z e i finding della review.
- Il branch search tab ha restituito 28 branch e nessuna pagina successiva. Sono presenti anche branch di fix V1-R/V1-S/V1-T/V1-U/V1-V/V1-W/V1-X e il branch V1-Y preesistente, che non ha una PR propria.

### V1-Z — stato implementativo verificato

PR [#72](https://github.com/FrancescoCognome/termoose/pull/72), branch `feature/tab-v1z-one-shot-orchestrator`, head `c3361abf2c969f9281e8594b6a1d11f53af50f06`, base esatta #71 `c71dac3dc65f57e4be0ddedb46b4a7603fc0cca2`.

Il comando `orchestrator_cli run TASK_ID` collega intake Git one-shot, LocalPolicy indipendente, prepare/claim legato a digest e commit inbox, controlli statici trusted, report e publication preflight non mutante. La run CI #46348661856 è completata con successo sulla head esatta; il job di validazione, la regressione router e la suite TAB risultano tutti verdi.

Limiti effettivi: `execution=not-performed`, `goose=not-invoked`, `polling=not-started`, `publication=not-authorized`. Il comando può creare claim remoto e workspace/report locali; non crea commit, non fa push e non apre PR. Il publisher integrato non è ancora implementato.

### Direzione Goose e gate OS

D-022 resta la direzione approvata: Goose è l'agente operativo locale su Termux e l'esecutore materiale degli audit; i servizi Termux esistenti non vengono ricollocati. La valutazione dell'utente Android secondario in PR #71 riguarda un possibile contesto separato per task remoti non attendibili, non sostituisce automaticamente l'istanza Goose operativa né dimostra che tale istanza possa auditare processi/dati privati dell'utente principale. Se i servizi primari devono essere verificati da un executor separato, servono interfacce/capability gateway esplicite; loopback, processi e VPN restano da provare.

Il gate `TAB_GOOSE_SECURITY_GATE.md` resta bloccante per l'invocazione automatica di Goose da task remoti. Le prove `unshare` del 29 novembre hanno fallito nel contesto Termux testato; PRoot, prompt, cwd, directory dedicate e approval modes non sono una sandbox. Nessuna invocazione Goose, nessun task remoto, nessun polling o deployment è avvenuto in questo controllo.

### Verifiche non eseguite e prossimo passo

- I test locali non sono stati eseguiti: il tentativo read-only di `git ls-remote` nel container non ha risolto `github.com`. La CI GitHub sulla head esatta è l'evidenza disponibile; non viene dichiarato un esito locale.
- Nessun controllo Termux è stato richiesto o eseguito; nessuna credenziale, dato personale o configurazione privata è stata letta.
- Prossimo intervento: riutilizzare il branch V1-Y esistente con fast-forward non-forzato fino alla head #72, quindi implementare un publisher one-shot supervisionato. Il comando dovrà richiedere `allow_publication` nella LocalPolicy locale (default false) e una invocazione esplicita; rifare check di task/plan/report/policy/base/diff/scope/secret-scan immediatamente prima della mutazione; creare un solo commit snapshot con parent esatto al base; creare il ref branch solo se assente; verificare il read-back; aprire e verificare una sola PR draft. Qualunque esito push/PR incerto resta in recovery manuale. Nessun Goose, polling, merge, force-push, push a `main` o deployment.


---

## Addendum V1-AA — Goose executor nel profilo Android secondario (30 novembre 2026)

Questo addendum supersede il precedente blocco assoluto dell'adapter in attesa di una sandbox OS perfetta. L'utente ha approvato D-024: usare l'utente Android secondario `termoose` (ID 10) come confine esterno per TAB/Goose, senza aggiungere FluxLinux, PRoot, Debian o container. Il profilo principale conserva Kai e i servizi Termux esistenti; il profilo 10 è dedicato a Termux/Goose/TAB.

### Stato repository

- PR [#74](https://github.com/FrancescoCognome/termoose/pull/74), branch `feature/tab-v1aa-goose-executor`, stacked su PR #73 (V1-Y), aggiunge `goose_executor.py`, `execution.py`, policy locale, CLI `execute`, test sintetici e documentazione D-024.
- `allow_goose_execution` è false per default; l'esecuzione richiede `expected_android_user_id: 10`. `allow_publication` resta un grant separato. Nessun task remoto può modificare i grant.
- L'adapter verifica CLI/versione e stdin support, usa `goose run -i -`, ambiente ridotto, timeout, output cap e cleanup process-group best-effort; poi riesegue i controlli statici trusted.
- La PR resta draft. Nessun merge, installazione, invocazione Goose reale, polling, task remoto o modifica Android/Termux.

### Confine e rischio residuo

Android multi-user è il confine tra il profilo principale e user 10. Dentro user 10 Goose conserva tutti i permessi del proprio UID Termux e la rete disponibile; prompt, cwd, scope e timeout non sono sandbox. Il profilo deve restare dedicato e senza dati personali, ADB/rish/Shevery o storage condiviso.

**Credenziali:** token GitHub/API key salvati nel HOME del profilo 10 sono leggibili da Goose e dai processi figli con lo stesso UID. Non installare token GitHub con permessi di scrittura né abilitare la pubblicazione finché questo rischio non è stato deciso esplicitamente o non esiste un credential broker separato. La LocalPolicy separa il grant di pubblicazione, ma non nasconde un token già accessibile al processo Goose.

### Evidenza CI

La prima run cumulativa V1-Y + V1-AA, #563 (`46407664088`), ha superato repository validation e router regression, ma la suite TAB ha fallito un'asserzione di test che cercava la parola `completed` nel receipt (campo status, non output grezzo). L'asserzione è stata corretta per verificare che stdout/stderr non siano inclusi nel receipt. La run #570 e #569 sono state avviate sulla head successiva; esito da acquisire sulla head finale dopo gli ultimi aggiornamenti.

### Intervento richiesto prima del runtime

Il prossimo gate non è altra progettazione: è il deployment autorizzato nel profilo 10. Servono installazione Termux/Goose, verifica UID Android 10 e HOME privato, assenza di canali ADB/rish/Shevery, controllo della configurazione/estensioni senza condividere segreti e task sintetico innocuo. La pubblicazione richiede inoltre una decisione sul rischio delle credenziali; nessun token write deve essere messo nel profilo prima di tale decisione.

Dettagli operativi: [TAB_GOOSE_SECONDARY_USER_EXECUTOR.md](TAB_GOOSE_SECONDARY_USER_EXECUTOR.md).


### Refresh verifica V1-AA — 30 novembre 2026

- PR #74 resta stacked su V1-Y, base esatta `1aaee4ea2f2e78a26b2febf21bd68f918eb01e28`. La head di codice `649c839325944eb776a5fe51efb1017f3ae12607` verificata dalla run #608 è seguita soltanto da commit documentali di readiness; nessun codice eseguibile è cambiato dopo la verifica.
- GitHub Actions run [#608](https://github.com/FrancescoCognome/termoose/actions/runs/46408469496) completata con successo sulla head di codice `649c839`: repository validator, router regression e TAB worker tests tutti verdi. Nessun codice eseguibile è cambiato dopo questa verifica.
- La prima run #563 aveva una sola asserzione errata sul receipt; corretta. Run #570/#569 verdi su head intermedia; #608 è la verifica finale dopo il gate di stato Goose e il preflight prima del claim.
- PR #74 resta draft, non approvata e non mergeata. PR temporanee #75–#80 usate solo per CI sono state chiuse senza merge.
- Nessun test locale o runtime Android è dichiarato. Nessuna installazione Termux/Goose, invocazione reale, task remoto o modifica al dispositivo.

**Stato del lavoro:** l'adapter e il ciclo one-shot sono implementati e CI-verificati. Il prossimo blocco è operativo e richiede l'intervento dell'utente: installare Termux/Goose nel profilo 10, verificare UID/HOME/assenza canali laterali e decidere come gestire le credenziali senza esporre un token write al processo Goose. L'esecuzione resta disabilitata per default; non attivare i grant prima di queste verifiche.


---

## Refresh GitHub e hard-disable Goose — 1 dicembre 2026

Questa sezione supersede le precedenti conclusioni sullo stato live delle PR e delle branch. Gli audit Android/Termux mantengono la data e il perimetro delle prove originali.

### Stato repository e PR #43–#46

- Branch main osservata a e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b.
- Tutte le PR #43–#46 sono open, draft e non merged.
- Il confronto live main...feature/termose-agent-bridge-v1 restituisce 26 commit ahead e 11 behind; stato diverged. GitHub segnala PR #43 mergeable=false / mergeable_state=dirty. Questo supersede la precedente nota del 30 novembre che riportava 0 behind. Non è stato eseguito alcun merge, retarget o aggiornamento forzato.
- Gli anelli stacked successivi risultano allineati rispetto alle rispettive basi: #44 19/0, #45 35/0, #46 59/0 (ahead/behind). #44, #45 e #46 sono riportate mergeable da GitHub; ciò non equivale ad approvazione.

| PR | Head SHA | Base | CI sulla head esatta | Review corrente |
|---:|---|---|---|---|
| #43 | d3c61d8436c831419bf224300277afd4e24918c9 | main | run #215 success | nessuna review submission/thread |
| #44 | 579a7e3cd1ad574e6b629759ebcf0c4d506ee56d | #43 | run #216 success | nessuna review submission/thread |
| #45 | 27bf9c0afaebc1245d6dfc7c985940e3075591c6 | #44 | run #217 success | COMMENTED: git_cli publish non lega il push a policy/report/base/scope approvati |
| #46 | 4039d625649e29c84085ff292daed032ca07c4a7 | #45 | run #234 success | COMMENTED: --include/--exclude caller-supplied e storia non vincolata a singolo snapshot/base |

I finding su #45/#46 sono review comment, non approval. Le tranche successive V1-O/V1-V introducono mitigazioni nei loro branch; non riscrivono né chiudono automaticamente i finding sulle head #45/#46. Mantenere tutte le PR draft e non trattare le primitive low-level come publisher autorizzato.

### Orchestratore e publisher Git-only già presenti

- PR #72 V1-Z: head 8b937749ab278003414c1940959a7df52d7f51e2, run #540 success. Pipeline one-shot intake → LocalPolicy → prepare/claim → controlli statici → publication preflight. Nessuna esecuzione task, Goose, polling, commit, push o PR.
- PR #73 V1-Y: head 1aaee4ea2f2e78a26b2febf21bd68f918eb01e28, run #548 success. Publisher supervisionato per branch + draft PR; richiede revisione cumulativa e test della catena prima di considerarlo operativo. Nessuna review submission/thread rilevata.
- PR #74 V1-AA: head precedente 9ea9b2b4df64c5420f4b8cc28faebf5e05efd5c7, run #620 failure. Il validator si è fermato perché TAB_TERMUX_ANDROID_SECONDARY_USER_BOOTSTRAP_BLOCKER.md non era nel manifest; i test router/TAB sono stati saltati. Il manifest è corretto nella revisione corrente e il prototipo Goose è hard-disabled; la nuova CI deve essere verificata sulla head aggiornata.

### Hard-disable obbligatorio per Goose

La PR #74 conserva il prototipo, ma non un percorso eseguibile:

- GOOSE_EXECUTION_ENABLED = False è un gate nel codice.
- preflight_goose() e execute_goose() falliscono prima di subprocess.run/Popen.
- execute_task_once() fallisce prima di fetch inbox, claim o preflight.
- LocalPolicy rifiuta allow_goose_execution: true.
- I test aggiornati verificano esplicitamente che nessun subprocess venga avviato.

Il prototipo non dimostra una sandbox. Il gate OS resta aperto; inoltre Termux ufficiale non ha completato il bootstrap nel profilo Android secondario ID 10. Nessun Goose è stato invocato, nessun task remoto eseguito e nessuna modifica al dispositivo è stata effettuata.

### Prossimi passi

1. Verificare la nuova CI della PR #74 sulla head aggiornata; mantenere il gate Goose chiuso.
2. Completare la review cumulativa dei diff #43–#46, con particolare attenzione alla divergenza di #43 da main e ai finding su #45/#46; nessun merge o cambio base automatico.
3. Rivedere V1-Z/V1-Y e i test end-to-end sintetici; il publisher deve restare supervised, branch-only e draft PR-only.
4. Solo dopo tale review, implementare polling inizialmente one-shot o scheduler opt-in disabilitato per default, con budget, timeout, stop e recovery claim supervisionato. Nessun takeover o retry automatico.
5. Mantenere separati gate Goose, autorizzazione supervisore e deployment Termux.

### Limiti di verifica di questo refresh

I test locali non sono stati eseguiti in questo ambiente perché non è disponibile un checkout di lavoro del repository. Gli esiti elencati sono esclusivamente GitHub Actions sulle SHA indicate. Nessun test Termux, invocazione Goose, deployment, merge o approvazione PR è stato effettuato.


### Correzione del primo CI dopo hard-disable — 1 dicembre 2026

La run #657 sul commit d14ee5a44f01878fc00e34775e27983fd6251a8c ha superato repository validator (219 file, 64 Python, 8 shell) e router regression, ma la suite TAB ha fallito 1 test su 140. Il solo errore era un test publisher preesistente che tentava di costruire una LocalPolicy con allow_goose_execution=true, ora intenzionalmente rifiutata. Nessun test ha avviato Goose; il test fallito è stato sostituito con un'asserzione che la policy rifiuti l'abilitazione prima della pubblicazione. La nuova head richiede una nuova run CI; non si dichiara ancora un esito verde.


### Esito CI dopo hard-disable Goose — 1 dicembre 2026

- Head codice/documentazione verificata: 9ad0008b1a04aabfab5a7fd2661ca13e617c4602.
- GitHub Actions run #659 (push) ha concluso success sulla SHA esatta: https://github.com/FrancescoCognome/termoose/actions/runs/46566452990.
- Repository validator: 219 file tracciati, 64 Python, 8 shell; 8 esempi contratto e 4 schemi.
- Router regression: 102/102.
- TAB coordination: 140/140, inclusi i test che verificano policy non abilitabile, preflight senza subprocess, executor senza process start e stop prima di inbox/claim.
- La run #657 sulla SHA precedente d14ee5a aveva un errore in un test publisher obsoleto; il test è stato sostituito. La run #658 è stata cancellata dalla concorrenza. La run #659 è quella valida sulla head 9ad0008.
- Questo esito attesta il codice e i test sintetici su GitHub Actions; non prova isolamento OS, non esegue Goose e non è un test Termux. Nessuna autorizzazione o deployment è implicito.


### CI sulla head finale V1-AA — 1 dicembre 2026

- Head PR #74 verificata: 692b0f2b2d2c25d39ef450fc5f993d3a3121ea01.
- GitHub Actions run #662 (push, 46566692247) e #663 (pull_request, 46566700838) hanno entrambe concluso success sulla SHA esatta.
- Repository validator: 219 file tracciati, 64 Python, 8 shell; 8 esempi contratto e 4 schemi.
- Router regression: 102/102; TAB coordination: 140/140.
- #659 aveva già validato il codice hard-disable; #662/#663 includono anche gli ultimi aggiornamenti documentali. La run #657 resta un fallimento storico superato dalla correzione del test publisher.
- PR #74 resta open/draft/non-merged. CI non dimostra isolamento OS, non invoca Goose e non autorizza deployment o task remoti.


### Refresh finale PR #74 — 1 dicembre 2026

- Head verificata al momento del controllo: 966e3795a3c49fe7853bf4ad028b018a2af0363d.
- GitHub Actions run #665 (push, 46567009790) e #666 (pull_request, 46567020324) hanno entrambe concluso success sulla SHA esatta.
- Repository validator: 219 file tracciati, 64 Python, 8 shell; 8 esempi contratto e 4 schemi. Router regression 102/102; TAB coordination 140/140.
- La head include hard-disable Goose, test di non-invocazione, fix manifest e documentazione del gate. Le successive modifiche a questo documento sono solo registrazione dell'esito; la CI del commit documentale risultante va verificata separatamente.
- PR #74 resta open/draft/non-merged. Nessuna review, approvazione, invocazione Goose, esecuzione remota o deployment.


### Verifica della head documentale corrente — 1 dicembre 2026

- Head verificata prima di questo addendum: 8b5093754bebfd158c1f678af0ef783e723d5f75.
- GitHub Actions run #668 (push, 46567236297) ha concluso success sulla SHA esatta. Repository validator 219 file/64 Python/8 shell, router 102/102, TAB 140/140.
- Non è stato restituito un run pull_request sulla stessa SHA; il run push ha comunque validato il commit esatto.
- Questo è un controllo del codice e della documentazione, non di isolamento OS o deployment. Nessun Goose invocato.


### Ulteriore chiusura del canale CLI Goose — 1 dicembre 2026

La revisione finale ha rilevato che il comando CLI execute, pur raggiungendo una guardia in execute_task_once, caricava prima LocalPolicy e costruiva GitTransport. La CLI è stata resa più restrittiva: execute ora rifiuta il comando subito dopo il parsing degli argomenti, prima di leggere policy, checkout o remote. Sono stati rimossi i parametri --goose-bin e --publish dal comando disabilitato. Un test verifica che load_local_policy e GitTransport non siano chiamati. Restano le guardie interne su LocalPolicy, preflight_goose, execute_goose ed execute_task_once. La nuova head deve superare la CI prima di considerare chiuso questo hardening.


---

## Refresh live GitHub — 1 dicembre 2026, 04:25 CET

Questa sezione supersede **tutte le precedenti conclusioni live** su branch, PR, confronti e CI. Gli audit Android/Termux mantengono invece la data e il perimetro delle prove originali. Verifica eseguita sul repository GitHub; nessun checkout locale o dispositivo è stato modificato.

### Stato della catena PR #43 → #46

main è attualmente a e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b. Le quattro PR sono ancora aperte, draft e non merged:

| PR | Base → head | Head SHA esatta | Compare live | CI sulla head esatta | Review |
|---:|---|---|---:|---|---|
| #43 | main → feature/termose-agent-bridge-v1 | d3c61d8436c831419bf224300277afd4e24918c9 | 26 ahead / 11 behind; diverged, mergeable=false | [#215](https://github.com/FrancescoCognome/termoose/actions/runs/46187220846), success | Nessuna review submission/thread |
| #44 | #43 → feature/tab-v1b-offline-worker | 579a7e3cd1ad574e6b629759ebcf0c4d506ee56d | 19 / 0 | [#216](https://github.com/FrancescoCognome/termoose/actions/runs/46190966370), success | Nessuna review submission/thread |
| #45 | #44 → feature/tab-v1c-git-adapter | 27bf9c0afaebc1245d6dfc7c985940e3075591c6 | 35 / 0 | [#217](https://github.com/FrancescoCognome/termoose/actions/runs/46191305468), success | COMMENTED: publisher legacy non legato a LocalPolicy/report |
| #46 | #45 → docs/goose-termux-executor-architecture | 4039d625649e29c84085ff292daed032ca07c4a7 | 59 / 0 | [#234](https://github.com/FrancescoCognome/termoose/actions/runs/46196591835), success | COMMENTED: scope passato dal chiamante e blob intermedi non coperti dal diff finale |

Il confronto main...feature/termose-agent-bridge-v1 è stato verificato nuovamente: PR #43 è **26 commit avanti e 11 dietro** rispetto a main corrente e GitHub la segnala non mergeable. Questo sostituisce le precedenti note che la descrivevano allineata. #44, #45 e #46 sono allineate alle rispettive basi, ma la catena non può essere integrata in ordine finché #43 resta divergente.

I due COMMENT su #45/#46 sono finding, non approvazioni. Le mitigazioni successive sono:
- PR #61 (V1-O): disabilita il comando legacy git_cli publish prima dell'accesso al repository/rete;
- PR #67 (V1-V): limita la primitiva di push a un singolo commit snapshot parentato esattamente al base approvato.

Queste mitigazioni non modificano retroattivamente i diff delle PR #45/#46. Nessuna review APPROVE, merge, retarget, force-push o riscrittura della storia è stata eseguita. Issue [#47](https://github.com/FrancescoCognome/termoose/issues/47) resta aperta.

### Pipeline Git-only e publisher successivi

| PR | Funzione | Base → head SHA | Compare | CI esatta | Stato |
|---:|---|---|---:|---|---|
| #72 (V1-Z) | Orchestratore one-shot run: intake, LocalPolicy, prepare/claim, check statici trusted, report e publication preflight non mutante | c71dac3dc65f57e4be0ddedb46b4a7603fc0cca2 → 8b937749ab278003414c1940959a7df52d7f51e2 | 21 / 0 | [#540](https://github.com/FrancescoCognome/termoose/actions/runs/46350842819), success | Open/draft/non-merged |
| #73 (V1-Y) | Publisher one-shot esplicito, grant locale allow_publication default false, snapshot singolo, branch create-if-absent e draft PR verificata | 8b937749ab278003414c1940959a7df52d7f51e2 → 1aaee4ea2f2e78a26b2febf21bd68f918eb01e28 | 4 / 0 | [#548](https://github.com/FrancescoCognome/termoose/actions/runs/46355034634), success | Open/draft/non-merged |
| #74 (V1-AA) | Prototipo executor mantenuto **hard-disabled**; comando execute ora fallisce prima di policy, checkout o remote | 1aaee4ea2f2e78a26b2febf21bd68f918eb01e28 → 270d6ac16088fae57b1b4192a3b8d86eddbe8ace | 72 / 0 | [#682](https://github.com/FrancescoCognome/termoose/actions/runs/46568311366), success | Open/draft/non-merged |

La CI #682 sulla head esatta #74 ha verificato:
- repository validator: 219 file tracciati, 64 Python, 8 shell;
- regressione router: 102/102;
- suite TAB: 141/141;
- tutti gli step del job Static validation conclusi con successo.

La head #74 270d6ac16088fae57b1b4192a3b8d86eddbe8ace include il fix che fa terminare orchestrator_cli execute con exit code 2 **prima** di caricare la LocalPolicy o costruire GitTransport. I test verificano che policy loader e trasporto non vengano chiamati. Restano inoltre GOOSE_EXECUTION_ENABLED=False, rifiuto di allow_goose_execution=true e preflight/executor che falliscono prima di subprocess.run/Popen. Questo è un hard-disable applicativo, non una sandbox OS.

La pipeline V1-Z può creare un claim remoto e workspace/report locali, ma non esegue codice task, non invoca Goose e non pubblica. Il publisher V1-Y è un comando distinto, supervisionato e non è stato eseguito contro un remote reale in questa verifica. Nessun polling/scheduler è attivo.

### Goose su Termux: D-022 e blocco D-024

D-022 resta la direzione architetturale: **Goose è il braccio operativo locale di Termoose su Termux e l'esecutore materiale degli audit**; i servizi già distribuiti non vengono ricollocati. Gli audit devono partire read-only; ogni remediation o operazione mutativa richiede scope e autorizzazione distinti.

D-024, che prevedeva Termux/Goose nell'utente Android secondario ID 10, è invece **sospesa**: il bootstrap del Termux ufficiale nel profilo 10 non è completabile, come registrato in TAB_TERMUX_ANDROID_SECONDARY_USER_BOOTSTRAP_BLOCKER.md. Non installare Goose in quel profilo e non tentare copie del prefisso, symlink o fork non verificati. Il blocco D-024 non cambia D-022 e non autorizza a ricollocare l'ecosistema.

L'uso operativo di Goose su Termux e l'invocazione automatica da task TAB remoti sono due cose diverse. Il gate TAB_GOOSE_SECURITY_GATE.md resta aperto per l'automazione: nessun task remoto viene passato a Goose finché il gate e l'autorizzazione separata non sono superati. Il prototipo V1-AA non è deployabile né autorizzato.

### Verifiche e prossimi passi

- Le verifiche CI elencate sopra sono su SHA esatte. I test locali non sono stati eseguiti in questo ambiente; non vengono dichiarati passaggi locali.
- Nessun controllo, installazione, modifica o avvio su Termux/Android è stato eseguito.
- Nessun Goose, task remoto, polling, publisher live, credenziale o dato personale è stato toccato.

Priorità operative aggiornate:

1. Risolvere la divergenza di #43 soltanto dopo aver ispezionato i 11 commit di main e l'overlap documentale/manifest; usare merge commit non-forzati su branch dedicati e propagare la sincronizzazione #43 → #44 → #45 → #46. Se emergono conflitti non risolvibili con evidenza, fermarsi e mantenere le PR draft.
2. Completare la review cumulativa V1-Z/V1-Y e aggiungere un test end-to-end sintetico che dimostri il ciclo fino alla draft PR con bare remote e provider fittizio, senza credenziali o rete reale.
3. Solo dopo, implementare polling/scheduler opt-in come comando one-shot o scheduler esplicitamente abilitato, default disabilitato, con budget, timeout, stop e recovery supervisionato. Nessun takeover o retry automatico.
4. Rivalutare il percorso di collegamento a Goose preservando D-022 e i servizi Termux esistenti. Nessuna invocazione automatica, deployment o modifica dispositivo finché gate e autorizzazioni non sono completati.


---

## Refresh live GitHub — 1 dicembre 2026, 04:38 CET

Questa sezione supersede il refresh delle 04:25 e tutte le precedenti conclusioni live su SHA, confronti, PR e CI. Gli audit Android/Termux conservano la data e il perimetro delle prove originali.

### Repository e catena PR #43 → #46

- \`main\`: \`e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b\`.
- #43: head \`d3c61d8436c831419bf224300277afd4e24918c9\`; compare \`main...head\` 26 ahead / 11 behind, diverged; GitHub riporta \`mergeable=false\`. Run #215 (\`46187220846\`) success sulla head esatta. Nessuna review submission/thread.
- #44: head \`579a7e3cd1ad574e6b629759ebcf0c4d506ee56d\`, base #43 esatta; compare 25 ahead / 0 behind. Run #216 (\`46190966370\`) success sulla head esatta. Nessuna review submission/thread.
- #45: head \`27bf9c0afaebc1245d6dfc7c985940e3075591c6\`, base #44 esatta; compare 35 / 0. Run #217 (\`46191305468\`) success sulla head esatta. Review \`COMMENTED\`: il publisher legacy V1-C non lega la pubblicazione a LocalPolicy, report, base e scope approvati.
- #46: head \`4039d625649e29c84085ff292daed032ca07c4a7\`, base #45 esatta; compare 59 / 0. Run #234 (\`46196591835\`) success sulla head esatta. Review \`COMMENTED\`: include/exclude caller-supplied e scansione del solo diff finale non coprono i blob segreti nei commit intermedi.

Tutte e quattro sono open/draft/non-merged. I due COMMENT sono finding, non approval. Le mitigazioni successive V1-O (#61) e V1-V (#67) sono in PR separate e non modificano retroattivamente #45/#46. #43 resta il blocco della catena: non aggiornare base, non integrare e non propagare merge finché non siano ispezionati i suoi 11 commit mancanti e l'overlap con la branch. Nessun force-push o riscrittura storia.

### Orchestratore, publisher e prototipo Goose

| PR | Head esatta | Base esatta | Compare base → head | CI sulla head esatta | Stato |
|---:|---|---|---:|---|---|
| #72 V1-Z | \`8b937749ab278003414c1940959a7df52d7f51e2\` | #71 \`c71dac3dc65f57e4be0ddedb46b4a7603fc0cca2\` | 21 / 0 | #540 (\`46350842819\`) success | open/draft |
| #73 V1-Y | \`1aaee4ea2f2e78a26b2febf21bd68f918eb01e28\` | #72 \`8b937749ab278003414c1940959a7df52d7f51e2\` | 4 / 0 | #548 (\`46355034634\`) success | open/draft |
| #74 V1-AA | \`a2531e38c48cf7a5794c486d6d9b07433f8d5681\` | #73 \`1aaee4ea2f2e78a26b2febf21bd68f918eb01e28\` | 77 / 0 | #690 (\`46569358115\`) success | open/draft |

Tutte non merged e senza review submission/thread al controllo. Per #74 la head corrente \`a2531e3\` e la run #690 supersedono la precedente riga 04:25 che riportava \`270d6ac\` / run #682.

- V1-Z \`run TASK_ID\` collega intake, LocalPolicy, prepare/claim, check statici trusted, report e publication preflight non mutante. Non esegue task code, Goose, polling o pubblicazione.
- V1-Y \`publish TASK_ID\` è separato, esplicito e protetto da \`allow_publication\` locale (default false); produce solo branch snapshot e draft PR. Nessuna pubblicazione live è stata eseguita in questo controllo.
- V1-AA conserva un prototipo executor hard-disabled: \`GOOSE_EXECUTION_ENABLED=False\`; LocalPolicy rifiuta \`allow_goose_execution=true\`; CLI \`execute\` termina prima di leggere policy/checkout/remote; preflight ed executor rifiutano prima di avviare subprocess. È un hard-disable applicativo, non una sandbox OS.

D-022 resta la direzione: Goose è il braccio operativo su Termux e l'esecutore materiale degli audit; i servizi già distribuiti non vengono ricollocati. Gli audit devono partire read-only; remediation e operazioni mutative richiedono scope e autorizzazione distinti. D-024 (Termux ufficiale nell'utente Android secondario ID 10) è sospesa per il blocco bootstrap documentato. Il gate per invocazione automatica da task remoti resta aperto; nessuna autorizzazione o deployment è implicito.

### Issue #47 e tranche V1-AB

Issue [#47](https://github.com/FrancescoCognome/termoose/issues/47) resta aperta e governa il completamento Git-only prima di Goose.

È stato creato il branch \`feature/tab-v1ab-e2e-synthetic\` dalla head #74 \`a2531e38c48cf7a5794c486d6d9b07433f8d5681\`. V1-AB aggiunge un test end-to-end sintetico che collega pipeline V1-Z e publisher V1-Y su bare remote locale e provider PR fittizio. La fixture modifica la workspace direttamente nel test harness; nessun codice del task viene eseguito. Il test verifica report, preflight, snapshot commit con parent base esatto, branch remoto, draft PR simulata e invarianza di \`main\`.

- **Stato del codice:** commit V1-AB appena preparato; CI non ancora verificata sulla nuova head.
- **Test locali:** non eseguiti in questo ambiente; non si dichiara un esito locale.
- **Goose/polling/runtime:** non invocati/avviati.
- **PR V1-AB:** da aprire come draft stacked su #74 dopo la pubblicazione del commit.

### Prossimi passi

1. Aprire PR draft V1-AB e verificare validator, regressione router e suite TAB sulla head esatta.
2. Completare la review cumulativa #43–#46 e risolvere la divergenza #43 soltanto con merge commit non-forzati e dopo ispezione dei commit mancanti; propagare in ordine se non emergono conflitti.
3. Mantenere polling disabilitato; dopo il test end-to-end, implementare soltanto un comando one-shot di polling o scheduler opt-in default-disabled, con budget, timeout, stop e recovery supervisionato.
4. Mantenere il gate Goose e l'autorizzazione separati. Nessun task remoto a Goose, deployment o modifica Termux/Android.



### Refresh V1-AB — CI end-to-end verificata, 1 dicembre 2026

La PR [#90](https://github.com/FrancescoCognome/termoose/pull/90) è stata aperta come draft stacked su #74:
- base esatta: \`a2531e38c48cf7a5794c486d6d9b07433f8d5681\`;
- head test: \`3c2f41b4d0a85c2c57ce287b98fdd356b13ebe79\`;
- stato live al controllo: open, draft, non merged, mergeable=true; nessuna review submission.

GitHub Actions run [#691](https://github.com/FrancescoCognome/termoose/actions/runs/46571284744) è **completed / success** sulla head esatta \`3c2f41b4d0a85c2c57ce287b98fdd356b13ebe79\`:
- repository validator: 219 file tracciati, 64 Python, 8 shell;
- router regression: 102/102;
- TAB coordination: 142/142, incluso \`test_one_shot_pipeline_to_verified_draft_pr_without_goose\`.

Il test end-to-end ha superato intake, LocalPolicy, claim, controlli statici/report, publication preflight e publisher sul bare remote sintetico; ha verificato il singolo snapshot commit, il parent base, la draft PR tramite provider fake e \`main\` invariato. Il mock di \`execute_goose\` non è stato chiamato. La fixture di modifica workspace è prodotta dal test harness: nessun codice del task viene eseguito.

Questa verifica CI non è un test locale o Termux e non autorizza il publisher su remote reali, Goose, polling, merge o deployment. La riga precedente che indicava PR V1-AB ancora da aprire e CI pending è superseduta da questo aggiornamento. Il successivo commit documentale, se presente, richiederà una propria verifica CI sulla nuova head.



### Verifica conclusiva V1-AB e overlap main/#43 — 1 dicembre 2026

La PR [#90](https://github.com/FrancescoCognome/termoose/pull/90) è open/draft/non-merged e mergeable al controllo; base #74 \`a2531e38c48cf7a5794c486d6d9b07433f8d5681\`. La head del codice/test V1-AB \`3c2f41b4d0a85c2c57ce287b98fdd356b13ebe79\` è stata verificata dalla run #691; la successiva head documentale \`35ad59adbd7335a56e5dfa14b87966f8b9a7d120\` è stata verificata dalla run [#692](https://github.com/FrancescoCognome/termoose/actions/runs/46571465021), completed/success sulla SHA esatta. La run #692 ha superato validator (219 file, 64 Python, 8 shell), router regression (102/102) e TAB coordination (142/142). Il nuovo test end-to-end è \`ok\`.

### Analisi dei 11 commit mancanti da main rispetto a PR #43

Il merge-base di #43 con \`main\` è \`7e1d943e70db5f8a948bf1f842e3f36ced5fba20\`; il confronto merge-base → main corrente \`e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b\` conferma 11 commit e 17 file modificati. I file sovrapposti con il diff di #43 sono soltanto \`README.md\` e \`docs/manifest.json\`; gli altri cambiamenti main riguardano router, provider e audit runtime. La sovrapposizione è quindi circoscritta, ma la propagazione richiede comunque merge tree coerenti lungo #43 → #44 → #45 → #46: #44–#46 aggiornano a loro volta README/manifest e non vanno spostate con un semplice ref update. Nessun merge è stato creato perché l'ambiente non dispone di checkout Git locale per eseguire e verificare una sequenza di merge commit non-forzati e i relativi test. Non c'è autorizzazione a retarget, force-push o riscrittura storia.

La run #692 valida il commit documentale/test \`35ad59a\`; eventuali successivi aggiornamenti di sola documentazione o del body PR devono essere valutati sulla nuova head e non vanno attribuiti retroattivamente a #692. Nessuna review/approval, merge, invocazione Goose, polling, publisher live o deployment è avvenuto.



### CI sulla head V1-AB documentale — 1 dicembre 2026

La head \`b974802a96d11c1e2adb32f72b81252809673707\` della PR #90 è stata verificata dalla run [#693](https://github.com/FrancescoCognome/termoose/actions/runs/46571796750), completed/success sulla SHA esatta. Risultati: repository validator 219 file tracciati / 64 Python / 8 shell; router regression 102/102; TAB coordination 142/142. Il test end-to-end V1-AB è passato. La PR resta open/draft/non-merged/mergeable, senza review submission. Nessun test locale/Termux, Goose, polling, publisher live o deployment è stato eseguito.



### Aggiornamento head V1-AB — 1 dicembre 2026

La PR #90 è ora sulla head \`a79283b38efae87f41cd44cae5e54f8581a2548c\`, base #74 \`a2531e38c48cf7a5794c486d6d9b07433f8d5681\`; resta open/draft/non-merged/mergeable e senza review submission. GitHub Actions run [#694](https://github.com/FrancescoCognome/termoose/actions/runs/46571967614) è completed/success sulla SHA esatta \`a79283b38efae87f41cd44cae5e54f8581a2548c\`: validator 219 file / 64 Python / 8 shell, router 102/102, TAB 142/142. Il test end-to-end V1-AB è passato. Questo aggiornamento è solo documentale; il successivo commit che lo registra verrà verificato separatamente. Nessun test locale/Termux, Goose, polling, publisher live o deployment.



---

## Refresh live GitHub — 2 dicembre 2026, 03:43 CET

Questa sezione supersede le precedenti conclusioni live su SHA, stato PR e CI. Gli audit Android/Termux mantengono le date e il perimetro delle prove originali.

### Catena documentale/worker #43 → #46

Il repository è privato, default branch `main`; head live di `main`: `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b`.

| PR | Head | Base | Compare live | CI verificata sulla head | Review |
|---:|---|---|---:|---|---|
| #43 | `d3c61d8436c831419bf224300277afd4e24918c9` | `main` | 26 ahead / 11 behind; diverged; mergeable=false | run #215, success | Nessuna review submission/thread |
| #44 | `579a7e3cd1ad574e6b629759ebcf0c4d506ee56d` | #43 esatta | 19 / 0 | run #216, success | Nessuna review submission/thread |
| #45 | `27bf9c0afaebc1245d6dfc7c985940e3075591c6` | #44 esatta | 35 / 0 | run #217, success | COMMENTED: publisher legacy non legato alla LocalPolicy/report |
| #46 | `4039d625649e29c84085ff292daed032ca07c4a7` | #45 esatta | 59 / 0 | run #234, success | COMMENTED: scope caller-supplied e blob segreti nei commit intermedi |

Run IDs: [#215](https://github.com/FrancescoCognome/termoose/actions/runs/46187220846), [#216](https://github.com/FrancescoCognome/termoose/actions/runs/46190966370), [#217](https://github.com/FrancescoCognome/termoose/actions/runs/46191305468), [#234](https://github.com/FrancescoCognome/termoose/actions/runs/46196591835). Tutte le PR restano open/draft/non-merged. I due COMMENT sono finding, non approvazioni. Le mitigazioni successive V1-O (#61) e V1-V (#67) non modificano retroattivamente #45/#46. La divergenza #43 resta bloccante; nessun merge, retarget, force-push o riscrittura della storia è stato effettuato.

### Orchestratore, publisher e prototipo Goose

| PR | Head esatta | Base esatta | CI |
|---:|---|---|---|
| #72 V1-Z | `8b937749ab278003414c1940959a7df52d7f51e2` | #71 `c71dac3dc65f57e4be0ddedb46b4a7603fc0cca2` | run #540 success |
| #73 V1-Y | `1aaee4ea2f2e78a26b2febf21bd68f918eb01e28` | #72 `8b937749ab278003414c1940959a7df52d7f51e2` | run #548 success |
| #74 V1-AA | `a2531e38c48cf7a5794c486d6d9b07433f8d5681` | #73 `1aaee4ea2f2e78a26b2febf21bd68f918eb01e28` | run #690 success |

Le run #540, #548 e #690 sono rispettivamente [#46350842819](https://github.com/FrancescoCognome/termoose/actions/runs/46350842819), [#46355034634](https://github.com/FrancescoCognome/termoose/actions/runs/46355034634) e [#46569358115](https://github.com/FrancescoCognome/termoose/actions/runs/46569358115). Le PR sono open/draft/non-merged e senza review submission al controllo.

La PR #90 V1-AB è open/draft/non-merged/mergeable, base #74 `a2531e38c48cf7a5794c486d6d9b07433f8d5681`, head `5e52836f3855afa4aae45774bd5c921a804a50f0`; run #695 ([46572103310](https://github.com/FrancescoCognome/termoose/actions/runs/46572103310)) è completed/success sulla head esatta. La suite TAB è 142/142, router 102/102 e validator 219 file / 64 Python / 8 shell. Nessuna review submission/thread. Issue [#47](https://github.com/FrancescoCognome/termoose/issues/47) resta aperta.

### V1-AC — polling one-shot

La branch `feature/tab-v1ac-one-shot-poll` è stata creata da #90 head `5e52836f3855afa4aae45774bd5c921a804a50f0`. La tranche implementa:

- `poll-once` come comando esplicito, non un servizio;
- scansione predefinita read-only; claim/preparazione soltanto per il task nominato da `--prepare-task-id`;
- confronto digest e commit inbox della scansione iniziale con il secondo intake prima del claim;
- limite di 100 task, budget 120 s e timeout Git per comando 15 s;
- stop file assoluto esterno al checkout, controllato tra operazioni Git;
- nessun task-code execution, shell generica, Goose, publisher, loop, timer o scheduler;
- recovery di claim/esiti incerti esclusivamente supervisionato.

**Stato codice:** implementazione sulla branch dedicata; CI sulla nuova head ancora da verificare.
**Test locali:** non eseguiti in questo ambiente.
**Termux/Android:** nessun controllo o cambiamento in questo passaggio.
**Goose:** non invocato; gate `TAB_GOOSE_SECURITY_GATE.md` ancora aperto.
**Autorizzazione/deployment:** non concessi e non eseguiti.



### V1-AC CI correction — 2 dicembre 2026

La prima run #697 sulla head `672252cf726a2663b5e1224aa3e7e85cdf8f8146` è fallita con 149/150 test superati. Il solo fallimento era un'aspettativa errata del test: la LocalPolicy rifiuta i check non allowlisted in fase di planning, mentre l'assenza di intersezione tra pattern include viene verificata sui path concreti durante i controlli successivi. La fixture è stata corretta per usare un check esplicitamente non allowlisted; non è stato allentato alcun controllo runtime. La nuova head e la CI successiva restano da verificare.


### V1-AC — verifica CI finale della tranche, 2 dicembre 2026

La PR [#91](https://github.com/FrancescoCognome/termoose/pull/91) è open/draft/non-merged/mergeable, stacked su #90. La head verificata è `9edfc6ddf5ee77d0cee2c7d5bbc18d604504d2a9`, base esatta `5e52836f3855afa4aae45774bd5c921a804a50f0`.

- Run #697 ([46798503498](https://github.com/FrancescoCognome/termoose/actions/runs/46798503498)) sulla prima head `672252cf726a2663b5e1224aa3e7e85cdf8f8146`: failure 149/150. Il solo errore era un'aspettativa non corretta del test sulla semantica della scope policy.
- Run #699 ([46798757164](https://github.com/FrancescoCognome/termoose/actions/runs/46798757164)) sulla head corretta `23ec3d8ed532ab4ffe3ce19ae1255e3bdbc91caa`: success; validator, router 102/102, TAB 150/150.
- Run #701 ([46798836840](https://github.com/FrancescoCognome/termoose/actions/runs/46798836840)) sulla head esatta `9edfc6ddf5ee77d0cee2c7d5bbc18d604504d2a9`: completed/success; validator superato, router 102/102, TAB 150/150. Il job Static validation e tutti i suoi step risultano success.

Il diff PR è stato controllato via patch GitHub: nessuna nuova riga aggiunta con whitespace finale. `git diff --check` locale non è stato eseguito perché non è disponibile un checkout locale in questo ambiente. I test CI sono sintetici; nessun test Termux/Android, Goose, publisher live, polling in background o deployment è stato eseguito. Questo addendum registra la verifica del codice V1-AC; ogni successivo commit documentale richiede la propria verifica CI.


### V1-AC — refresh della head PR #91, 2 dicembre 2026

La head corrente della PR #91 è `26d0eaeb2033af8e6eb2c2221ff4df79eee612d3`, base #90 `5e52836f3855afa4aae45774bd5c921a804a50f0`; PR open/draft/non-merged/mergeable. GitHub Actions run [#703](https://github.com/FrancescoCognome/termoose/actions/runs/46798986892) è completed/success sulla head esatta: validator superato (8 esempi contratto, 4 schemi), router 102/102, TAB 150/150. La head aggiunge soltanto la registrazione documentale della verifica già eseguita sul codice/test; nessuna modifica runtime o autorizzazione è intervenuta.


### V1-AC — minimizzazione dell'output inbox, 2 dicembre 2026

La head `0901d546b61539bdc31c7dfb2cf904dee40e911d` rimuove i titoli dei task remoti dall'output CLI: il polling restituisce identificativi, digest, commit e classificazione, senza riecheggiare testo libero controllato dal task. Un test dedicato verifica l'assenza del campo titolo. Run [#707](https://github.com/FrancescoCognome/termoose/actions/runs/46799363189) è completed/success sulla SHA esatta: validator, 8 esempi contratto/4 schemi, router 102/102 e TAB 150/150. Nessun'altra modifica runtime o autorizzazione.


### V1-AC — blocco preventivo di scope senza intersezione, 2 dicembre 2026

La review del primo test polling ha evidenziato che `plan_task` poteva classificare come ready-to-claim un task il cui include remoto aveva un prefisso letterale incompatibile con tutti gli include locali (esempio `src/**` contro `docs/**`). Questo avrebbe consentito un claim seguito da controlli statici destinati a fallire. La policy ora usa un controllo conservativo dei prefissi: rifiuta soltanto quando i prefissi letterali dimostrano che l'intersezione è impossibile; i pattern con wildcard restano ammessi per la verifica sui path concreti. Il test polling usa nuovamente il caso `src/**` e verifica che il claim non venga tentato. Questa modifica restringe l'ammissibilità e non amplia i privilegi remoti.


### V1-AC — CI dopo il blocco preventivo di scope disgiunta, 2 dicembre 2026

La head `65f227d53b0534b400e85b9c1f59cf22b33df7a3` aggiunge il rifiuto in planning dei task i cui prefissi letterali di scope non possono intersecare alcun include della LocalPolicy. Il controllo è conservativo: i pattern con wildcard non dimostrabilmente disgiunti restano soggetti ai controlli sui path concreti. Il test polling verifica che `src/**` contro `docs/**` venga bloccato prima del claim; il test orchestrator verifica la stessa regola nel planner.

Run [#711](https://github.com/FrancescoCognome/termoose/actions/runs/46799675310) è completed/success sulla SHA esatta: validator superato (8 esempi contratto, 4 schemi), router 102/102 e TAB 151/151. Nessun task remoto è stato eseguito; nessun claim reale è stato creato.


---

## Decisione V1-AD — executor Goose su Termux principale (2 dicembre 2026) [SUPERATO il 3 dicembre 2026]

**Snapshot storico non autorizzativo.** Questa sezione registrava una proposta di uso del profilo Termux principale e descriveva erroneamente il rischio same-UID come già accettato. Tale accettazione non era supportata da un'autorizzazione informata e separata del supervisore. La proposta non ha chiuso il gate e non ha autorizzato invocazioni Goose. I dettagli tecnici sottostanti sono conservati per tracciabilità, ma non descrivono lo stato operativo corrente.

La PR #93 V1-AD:
- collega il comando one-shot `execute TASK_ID --goose-bin ABSOLUTE_PATH` a `execute_task_once`;
- richiede LocalPolicy esterna e owner-controlled con `allow_goose_execution: true` e `expected_android_user_id: 0`; il default resta disabilitato;
- legge il solo `KAI_ROUTER_KEY` da `~/.config/kai-router/auth.env` senza eseguire il file;
- conserva limiti runtime/output/turni, workspace snapshot, controlli post-esecuzione e stato incerto senza retry automatico;
- mantiene la pubblicazione separata tramite `--publish` e `allow_publication: true`, limitata a branch e draft PR.

La PR #93 è draft, stacked su #91 e non mergeata. Il branch è allineato alla base (26 commit ahead, 0 behind al controllo corrente). Non è stata rilevata una GitHub Actions run sulla head finale; CI e test locali restano da verificare. Nessuna invocazione Goose reale, task remoto o modifica runtime Termux è stata effettuata.


---

## Correzione V1-AD — gate Goose e autorizzazione separata (3 dicembre 2026)

La precedente sezione del 2 dicembre che descriveva come già accettato il rischio same-UID è superseduta. La proposta di usare il profilo Termux principale non equivaleva a una chiusura del gate né a un'autorizzazione one-shot del supervisore.

La head precedente della PR #93, `85aa4f71be2f27aefbff77f51381edef9b0b8e00`, aveva CI run [#749](https://github.com/FrancescoCognome/termoose/actions/runs/47002498596) completed/success. Quella CI precede la correzione di sicurezza descritta qui e non valida le modifiche successive.

La correzione V1-AD:
- ripristina `GOOSE_EXECUTION_GATE_PASSED = False` come kill switch statico;
- blocca CLI, API e preflight prima di policy load, accesso Git, claim o subprocess;
- richiede in futuro, oltre al gate, due flag one-shot distinti per autorizzazione del supervisore e presa d'atto del rischio same-UID;
- rimuove la lettura/iniezione del token router condiviso `KAI_ROUTER_KEY` / `auth.env`;
- mantiene separati il grant LocalPolicy e l'eventuale grant di pubblicazione.

**Stato:** codice corretto in branch PR #93; CI sulla nuova head da verificare. Gate aperto; nessuna autorizzazione Goose, lettura di credenziali, invocazione, task remoto o modifica Termux/Android. Il successo CI #749 non va attribuito alla nuova head.


### V1-AD — correzione test CLI dopo il gate hard-disabled (3 dicembre 2026)

La run push #774 [47023128750](https://github.com/FrancescoCognome/termoose/actions/runs/47023128750) sulla head `270d9bc9aca006ae9602e676f174192ddec42cb4` ha superato validator e router regression, ma la suite TAB è fallita su un test CLI storico che si aspettava ancora che `execute` invocasse il dispatcher Goose. Il nuovo comportamento corretto è il rifiuto prima di policy e Git; il test obsoleto è stato rimosso e sostituito da `test_execute_rejects_before_policy_or_repository_access_even_with_flags`.

Commit della correzione test: `5e8ec7a8c1dc664ca3eb0c851dc6d27be0bec55d`. Al momento di questo aggiornamento non è ancora disponibile una run CI verificata sulla nuova head. Il fallimento #774 non viene nascosto né attribuito alla nuova revisione.


### V1-AD hardening — CI success sulla head verificata (3 dicembre 2026)

La GitHub Actions run [#779](https://github.com/FrancescoCognome/termoose/actions/runs/47023364347) è **completed / success** sulla head esatta `750e10893966b3b020c15a6fd7a56291f7174b2d`.

- Repository validator: 222 file tracciati, 66 Python, 8 shell.
- Router regression: 102/102.
- TAB coordination: 156/156.
- I test aggiunti verificano il kill switch statico, il blocco prima di policy/Git/subprocess, la separazione tra autorizzazione one-shot e LocalPolicy, e il percorso sintetico solo con gate simulato aperto e Goose mockato.

Questa run valida il codice e i test sulla SHA indicata. Il successivo commit che registra questo risultato nel readiness document è documentale e non viene attribuito retroattivamente alla run #779. Nessun test locale o Termux, invocazione Goose, task remoto o deployment è stato eseguito.


### V1-AD — CI sul refresh documentale readiness (3 dicembre 2026)

La run [#780](https://github.com/FrancescoCognome/termoose/actions/runs/47023610560) è completed/success sulla head esatta `43da9543137bab4b1a9a363c937f724cddf64a5b`, che include il precedente refresh readiness-only:
- validator: 222 file tracciati, 66 Python, 8 shell;
- router regression: 102/102;
- TAB coordination: 156/156.

Il successivo aggiornamento che registra questa run è a sua volta documentale; non viene dichiarato verificato da #780. La run #779 resta la verifica della head codice/test precedente.


## Refresh V1-AD / PR #94 — stato e prossimi gate (3 dicembre 2026)

### Catena di revisione

| PR | Tranche | Base | Head corrente al refresh | Stato |
|---|---|---|---|---|
| [#90](https://github.com/FrancescoCognome/termoose/pull/90) | V1-AB — pipeline Git-only end-to-end sintetica | V1-AA | `5e52836f3855afa4aae45774bd5c921a804a50f0` | draft, open, non-merged |
| [#91](https://github.com/FrancescoCognome/termoose/pull/91) | V1-AC — polling esplicito one-shot | #90 | `28233007fe328e9ef559f9c320519a788c9c2d0e` | draft, open, non-merged |
| [#93](https://github.com/FrancescoCognome/termoose/pull/93) | V1-AD — adapter Goose primario, hard-disabled | #91 | `c81d63546ec809ec9be92cc69fb3ad6b6b4c3530` | draft, open, non-merged |
| [#94](https://github.com/FrancescoCognome/termoose/pull/94) | Diagnostica inbox, accettazione same-UID circoscritta e test executor sintetici | #93 | `ff56baf9d958108a0fbcba2f916655ed351702d1` (head codice/test verificata; refresh doc successivo) | draft, open, non-merged |

Le PR sono una catena stacked: le head successive includono le rispettive basi, ma nessuna è stata integrata in `main`. La CI non sostituisce la review cumulativa né autorizza il merge.

### Verifiche aggiornate

- PR #90: CI #695 success sulla head esatta; pipeline `run_task_once` → publisher verificata su bare remote locale e provider PR fake, senza eseguire task code o Goose.
- PR #91: CI #713 success sulla head codice `85f6692e639f564c256a40b21e784c897529528d`; la head corrente `28233007fe328e9ef559f9c320519a788c9c2d0e` contiene successivi aggiornamenti documentali. `poll-once` è read-only per default; nessun loop o scheduler persistente.
- PR #93: CI #782/#783 success sulla head esatta `c81d63546ec809ec9be92cc69fb3ad6b6b4c3530`; kill switch statico ancora chiuso.
- PR #94: CI #791 success sulla revisione documentale `5795109ecac63c5ec9e6e8295dd508fd1e2c8464`. La successiva tranche ha aggiunto cinque test executor sintetici. Il primo tentativo CI #792 ha trovato un errore nelle fixture degli script sintetici; corretto in `6cefefa5f283826f0ecc3f48861802b20e4249f8`. Run #795 [47076722459](https://github.com/FrancescoCognome/termoose/actions/runs/47076722459) success sulla head codice/test esatta: router 102/102, TAB 163/163. Run #801 [47077020029](https://github.com/FrancescoCognome/termoose/actions/runs/47077020029) success sulla head documentale `7e900b2e85008f26447ece1beab576d94635d6fb`: validator, router 102/102, TAB 163/163. Le run #803 [47077329152](https://github.com/FrancescoCognome/termoose/actions/runs/47077329152) (push) e #804 [47077340550](https://github.com/FrancescoCognome/termoose/actions/runs/47077340550) (pull_request) sono completed/success sulla head esatta `71af92564f6a784bebd8f42ed3444d1a928addd2`; entrambe hanno superato validator, router 102/102 e TAB 163/163.

I nuovi test coprono rifiuto di workspace symlink/outside-HOME, ambiente subprocess minimizzato, esclusione di TMPDIR non attendibile, limite output e timeout con un eseguibile temporaneo. Non invocano Goose e non dimostrano isolamento kernel, accesso HOME/config o rete.

### Accettazione e gate

Il supervisore ha accettato il rischio same-UID, in assenza di sandbox, **soltanto per un eventuale test sintetico controllato** (3 dicembre 2026). Non è un'autorizzazione all'invocazione: il gate resta APERTO, `GOOSE_EXECUTION_GATE_PASSED = False`, e serve una distinta autorizzazione one-shot dopo i controlli preliminari. L'hardening OS più forte è rinviato, come TODO esplicito, a dopo l'automazione dello sviluppo.

### Lavoro ancora necessario prima dell'intervento sul dispositivo

1. Completare review cumulativa dei diff stacked e dei trust boundary; mantenere tutte le PR draft.
2. Completare la copertura avversariale repository-side per i casi non ancora provati (prompt injection, tentativi di lettura HOME/config, accessi di rete e integrità della policy).
3. La verifica del trasporto Git non va ripetuta: per `TAB-20261203-001` l'utente ha già eseguito `plan` e `prepare` con esito positivo. Sono documentati fetch inbox, claim remoto e creazione della workspace snapshot. Il successivo tentativo `execute` è stato bloccato dal preflight del vecchio codice e non ha invocato Goose. Il task resta claimed/non eseguito e non va ricreato, ripreparato o eseguito automaticamente.
4. **Intervento utente richiesto più avanti:** dopo la review e i controlli repository-side, eseguire un dry-run senza task code e condividere soltanto output non sensibile. Non ripetere i controlli Goose di versione/help/percorso già documentati né il fetch/claim Git già verificato.
5. Solo dopo dry-run e gate documentato, richiedere autorizzazione one-shot separata prima di qualsiasi test Goose sintetico sul dispositivo. Nessun task reale, merge o deployment.

Nessun test locale o Termux, invocazione Goose, modifica runtime o deployment è stato eseguito in questo refresh.


## Refresh PR #94 — HOME symlink hardening e CI (3 dicembre 2026)

La head codice/test verificata prima di questo aggiornamento documentale è `8540c2fc6959cae6d93d62e5ed7fc96d6d44f0d5`.

- Review statica: `_validate_home_and_binary()` risolveva `HOME` prima di controllare il tipo del percorso, rendendo inefficace il controllo contro un link simbolico finale. Il controllo ora esegue `lstat()` sul percorso fornito prima di `resolve()`, richiede un percorso assoluto e preserva le eccezioni diagnostiche `GooseExecutionError`.
- Aggiunto un test sintetico che fornisce un `HOME` simbolico e verifica che il preflight rifiuti il percorso prima di eseguire qualsiasi probe.
- Il primo ciclo CI #810/#811 ha rilevato l'eccezione diagnostica incapsulata; corretto in `eac0e85e554620e99df7970f6aa9c33679414ea1`. Il ciclo #812 ha evidenziato una race nel fixture del test output-limit (stdin non consumato); reso deterministico in `8540c2fc6959cae6d93d62e5ed7fc96d6d44f0d5`.
- Run #814 [47117940603](https://github.com/FrancescoCognome/termoose/actions/runs/47117940603) (push) e #815 [47117954092](https://github.com/FrancescoCognome/termoose/actions/runs/47117954092) (pull_request) sono completed/success sulla head esatta `8540c2fc6959cae6d93d62e5ed7fc96d6d44f0d5`: validator 222 file / 66 Python / 8 shell; router 102/102; TAB 164/164.
- I test aggiuntivi usano fixture sintetiche e non Goose. Nessun test locale/Termux, invocazione Goose, task remoto o modifica runtime è stato eseguito.

La PR #94 resta draft/open/non-merged e il gate Goose resta aperto: `GOOSE_EXECUTION_GATE_PASSED = False`.

### Test avversariale aggiuntivo — grant non fornibili dal task remoto

Il test `test_task_prompt_excludes_remote_policy_and_executor_grants` verifica che il prompt serializzi soltanto `task_id` e `objective`, escludendo campi remoti che tentano di fornire `allow_goose_execution`, Android user ID, autorizzazioni one-shot, grant di pubblicazione, percorso binario Goose o policy/allowlist alternativa.

Run #823 [47118383579](https://github.com/FrancescoCognome/termoose/actions/runs/47118383579) (push) e #824 [47118400892](https://github.com/FrancescoCognome/termoose/actions/runs/47118400892) (pull_request) sono completed/success sulla head esatta `ff56baf9d958108a0fbcba2f916655ed351702d1`: validator 222/66/8, router 102/102, TAB 165/165. Il test verifica la costruzione del prompt, non il comportamento runtime di Goose.


---

## Refresh cumulativo TAB — 3 dicembre 2026, dopo PR #98

Questo addendum aggiorna lo stato operativo delle sezioni storiche precedenti; non cancella le evidenze e le date dei controlli originari.

### Catena GitHub attiva

La catena di PR per l'automazione TAB è attualmente:

| PR | Tranche | Base | Head | Stato |
|---:|---|---|---|---|
| #90 | V1-AB, E2E sintetico pipeline → publisher | #74 | `5e52836f3855afa4aae45774bd5c921a804a50f0` | open / draft |
| #91 | V1-AC, polling one-shot | #90 | `28233007fe328e9ef559f9c320519a788c9c2d0e` | open / draft |
| #93 | V1-AD, adapter Goose hard-disabled | #91 | `c81d63546ec809ec9be92cc69fb3ad6b6b4c3530` | open / draft |
| #94 | Persistenza inbox ref e diagnostica | #93 | `49469f2c3183dd41a8f8793d564c54b30b0cd889` | open / draft |
| #95 | Workspace pulita nei controlli statici | #94 | `b056eacfcc30ff8e42c1840f9d909afeef4610c4` | open / draft |
| #96 | Listing inbox bounded/streaming | #95 | `f28bf4fdd73d16bbe0228abc86dc9bd28e46775f` | open / draft |
| #97 | Preflight Goose con output bounded/streaming | #96 | `d2fed808f282bc8aa15d3d5d2ef8abdd0226ab3f` | open / draft |
| #98 | Cleanup dei discendenti del preflight | #97 | `f20fdc0286bbf325f99a8abdf108a6e2e631f2dc` | open / draft |

Tutte le PR sopra risultano non-merged e mergeable al controllo GitHub del 3 dicembre. Le branch effettive sono allineate alla catena indicata. Non risultano review submission né thread inline sulle PR #90, #91, #93, #94, #95, #96, #97 e #98: lo stato draft e la CI verde non equivalgono a una review indipendente o ad approvazione.

### Verifiche CI e Termux

- #90: run PR #695 success sulla head V1-AB documentata.
- #91: run push #720 success.
- #93: push #782 e pull_request #783 success sulla head `c81d63546ec809ec9be92cc69fb3ad6b6b4c3530`.
- #94: push #850 e pull_request #851 success sulla head `49469f2c3183dd41a8f8793d564c54b30b0cd889`.
- #95: push #847 success sulla head corrente `b056eacfcc30ff8e42c1840f9d909afeef4610c4`; la run PR #844 copriva la precedente head di codice/test, mentre il commit successivo ha aggiornato il filtro workflow.
- #96: push #852 e pull_request #853 success sulla head `f28bf4fdd73d16bbe0228abc86dc9bd28e46775f`. Su clone Termux separato: router 102/102; coordination 169 passati, 1 skipped per hard-link non disponibile.
- #97: push #856 e pull_request #857 success sulla head `d2fed808f282bc8aa15d3d5d2ef8abdd0226ab3f`. Su clone Termux separato: 18/18 test mirati superati.
- #98: push #858 e pull_request #859 success sulla head codice/test `03d889942fe3b2ed9832c6393ae7b27d28fa79de`. Su clone Termux separato: 19/19 test mirati superati in 2.113 s, exit code 0; incluso il test che verifica la terminazione del discendente che mantiene stdout aperto. Successivamente sono stati aggiornati i documenti cumulativi; push #862 e pull_request #863 sono success sulla head documentale corrente `14705808619dee9087d0ab2e89c42cbfa0fd0f88`.

Le prove Termux sono state eseguite in clone separati e non hanno modificato il checkout operativo. I test Goose executor usano processi sintetici: il binario Goose installato non è stato invocato.

### Stato effettivo dell'automazione

- Il percorso Git-only one-shot include intake, policy locale, claim/prepare esplicito, workspace snapshot, controlli statici trusted, report, publication preflight e publisher branch/draft-PR.
- Il test end-to-end V1-AB copre pipeline e publisher su bare remote temporaneo e provider PR fittizio; non dimostra pubblicazione contro un remote reale.
- V1-AC fornisce soltanto polling one-shot. Nessun loop, scheduler o servizio persistente è attivo.
- Il listing inbox e il preflight CLI hanno ora limiti applicati durante lo streaming, non soltanto dopo la cattura completa.
- `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato. Goose non è stato invocato da TAB.
- L'accettazione del rischio same-UID resta limitata a un eventuale test sintetico controllato, dopo le verifiche previste e una nuova autorizzazione one-shot. Non autorizza task reali o uso continuativo.
- Il task storico `TAB-20261203-001` resta claimed e non eseguito; non ricrearlo, non riprepararlo e non ritentare execute.

### Prossimi lavori repository-side

1. Eseguire una review cumulativa approfondita dei diff e delle dipendenze #90 → #98, includendo i componenti precedenti #72–#74 e le tranche V1-E–V1-P che ne costituiscono la base.
2. Verificare che i workflow CI coprano in modo coerente push e pull_request per tutte le branch stacked e che i report dichiarino sempre SHA e run esatti.
3. Valutare i limiti residui del trasporto Git (in particolare output/stderr di altri comandi, config Git globale e credential helper) senza disabilitare meccanismi di autenticazione necessari e senza leggere segreti.
4. Completare test avversariali controllati per path traversal, symlink, task injection, HOME/config e rete, mantenendo il kill switch chiuso.
5. Preparare un dry-run senza task code e una proposta di test sintetico separata. Il test sul dispositivo richiede una nuova autorizzazione one-shot prima di qualsiasi invocazione Goose.

Nessun merge, retarget delle PR, push su main, modifica runtime, deployment o invocazione Goose è autorizzato o effettuato da questo aggiornamento.


---

## Addendum — dry-run del kill switch CLI in clone separato (3 dicembre 2026)

Il supervisore ha completato il probe CLI nel clone separato `~/termoose-probe-descendant-20261203`, branch `fix/goose-probe-descendant-cleanup-20261203`, HEAD codice/test `03d889942fe3b2ed9832c6393ae7b27d28fa79de`.

- Verifica statica: `GOOSE_EXECUTION_GATE_PASSED = False` presente in `coordination/worker/goose_executor.py`.
- Invocazione CLI con ID task fittizio `TAB-20990101-999`; il riferimento inbox era quello del task storico, ma il gate ha rifiutato prima di leggerlo.
- Output: `TAB ERROR: TAB Goose security gate is not passed; Goose invocation is hard-disabled`.
- Codice di uscita: `2`; condizione del probe: **PASS**.

L'ordine di enforcement nel codice colloca il controllo del gate prima del caricamento della LocalPolicy, dell'accesso al repository/inbox, del preflight e della creazione di subprocess. Il comando non ha letto la policy, contattato il remote, eseguito codice del task o avviato Goose. Non ha modificato il checkout operativo né il dispositivo.

Questo risultato conferma soltanto il rifiuto fail-closed della CLI nel clone di test. Non dimostra isolamento OS o di rete, non chiude il gate e non autorizza un'invocazione Goose. Il task storico `TAB-20261203-001` resta claimed e non eseguito; non ricrearlo, non riprepararlo e non ritentare execute.

**Stato invariato:** `GOOSE_EXECUTION_GATE_PASSED = False`; TAB resta Git-only. Un eventuale test sintetico con Goose richiede ancora verifiche avversariali e una distinta autorizzazione one-shot. Nessun merge, deployment, modifica runtime o push su `main`.


### Hash del binario Goose: confronto con l'archivio conservato (3 dicembre 2026)

L'utente ha eseguito un confronto SHA-256 read-only tra `$PREFIX/bin/goose` e il membro `goose` estratto in streaming da `~/goose-termux.tar.bz2`. I digest coincidono: l'eseguibile installato corrisponde esattamente al payload dell'archivio locale originario. Questo conferma la provenienza rispetto all'archivio conservato, non l'autenticità crittografica della release community, la sicurezza del binario o il suo stato di manutenzione.

La precedente voce che definiva la chain of custody incompleta va quindi precisata: l'identità dei byte rispetto all'archivio locale è verificata; non è verificata l'autenticità dell'archivio contro firma o hash indipendente.

Il confronto non ha invocato Goose e non ha modificato il dispositivo. I controlli avversariali runtime su HOME/config e rete sono ancora da completare; il gate resta chiuso e nessun task TAB può essere eseguito.


## Addendum — controllo XDG config symlink dangling (3 dicembre 2026)

La review repository-side ha individuato una lacuna in `_validate_home_and_binary()`: `Path.exists()` segue i link simbolici e restituisce `False` quando `$HOME/.config` è un symlink dangling. Il controllo `lstat()` veniva quindi saltato e il preflight poteva raggiungere i probe CLI. La correzione sostituisce il controllo condizionale con `lstat()` diretto, ammettendo soltanto l'assenza reale del percorso o una directory reale posseduta dall'utente. Un test sintetico verifica il rifiuto prima dei probe.

- PR #99: branch `fix/goose-config-dangling-symlink-20261203`, stacked su PR #98; draft da mantenere.
- Il test usa un link temporaneo verso un target inesistente; non legge configurazioni personali e non invoca Goose.
- `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato. Nessun task TAB, merge, deployment o modifica runtime.
- CI sulla nuova head da attendere; il risultato non è ancora verificato.


### CI conclusiva PR #98–#99 (3 dicembre 2026)

- PR #98, head workflow-filter a2034121b9991a5931d4e145deed23ea9e767282: push run [#881](https://github.com/FrancescoCognome/termoose/actions/runs/47219961789) e pull_request run [#882](https://github.com/FrancescoCognome/termoose/actions/runs/47219971895), entrambi completed/success.
- PR #99, head codice/test/documentazione a675af2ea9fefb84cd3dcd352718b3413ea61edb: push run [#883](https://github.com/FrancescoCognome/termoose/actions/runs/47219985885) e pull_request run [#884](https://github.com/FrancescoCognome/termoose/actions/runs/47219996230), entrambi completed/success.
- Il validator, la suite router e la suite TAB sono verdi su entrambe le run PR #99. Il test nuovo rifiuta il symlink dangling prima di qualsiasi probe.
- PR #99 resta open/draft/non-merged, stacked su PR #98. Il gate Goose resta chiuso; nessuna invocazione Goose, task remoto o modifica runtime.



## Addendum — listing Git dell'albero workspace bounded (3 dicembre 2026)

La review ha rilevato che `create_workspace()` catturava l'intero output di `git ls-tree` tramite `subprocess.run(capture_output=True)` e verificava il limite `max_files * 4200` soltanto dopo la cattura. Un commit remoto con un albero molto grande poteva quindi consumare memoria oltre il limite dichiarato prima del rifiuto.

PR #100 introduce una lettura streaming con limite applicato durante il trasferimento, timeout e terminazione best-effort del process group anche se il processo Git padre è già uscito ma un discendente mantiene stdout aperto. Il test usa un eseguibile Git sintetico che supera il limite e lascia un discendente con stdout ereditato; il marker differito deve restare assente.

La PR #100 è stacked su PR #99. Il kill switch Goose resta chiuso; nessun Goose, task remoto o checkout operativo è stato avviato o modificato. CI da verificare sulla nuova head.


### CI conclusiva PR #100 (3 dicembre 2026)

- Push run [#889](https://github.com/FrancescoCognome/termoose/actions/runs/47220573847) e pull_request run [#890](https://github.com/FrancescoCognome/termoose/actions/runs/47220603589) sono completed/success sulla head codice/test fa3d1ac782c11675a2d3d089b7a992e501657f36.
- Entrambe le run hanno superato repository validator, router regression e TAB worker tests.
- La nuova regressione usa un fake Git temporaneo, supera il limite di output e verifica che il discendente che eredita stdout non sopravviva per scrivere il marker.
- PR #100 resta open/draft/non-merged, stacked su PR #99. Nessun remote task, Goose o runtime device è stato coinvolto; il kill switch resta chiuso.



## Addendum — cleanup discendenti nel listing inbox Git (3 dicembre 2026)

La review ha trovato che il reader bounded dell'inbox in `GitTransport._git_bytes_bounded()` terminava soltanto il processo padre quando `poll()` lo indicava ancora attivo. Un wrapper Git che uscisse lasciando un discendente con stdout ereditato poteva quindi superare il timeout senza che il discendente fosse terminato.

PR #101 avvia il comando Git in una sessione dedicata e, per ogni lettura incompleta, termina il process group anche se il padre è già terminato. Il test sintetico riproduce il caso con un fake Git e un marker differito. La correzione non cambia il protocollo inbox né abilita l'esecuzione Goose.


### CI conclusiva PR #101 (3 dicembre 2026)

- Push run [#894](https://github.com/FrancescoCognome/termoose/actions/runs/47221073819) e pull_request run [#895](https://github.com/FrancescoCognome/termoose/actions/runs/47221103470) sono completed/success sulla head codice/test b1abc38ebcb889cd3d37f1cbda929cd85e2a6bd3.
- Entrambe le run hanno superato repository validator, router regression e TAB worker tests.
- La regressione sintetica conferma che il processo figlio che eredita stdout viene terminato dopo l'uscita anticipata del processo Git padre.
- PR #101 resta open/draft/non-merged, stacked su PR #100. Nessun remote task, Goose o runtime device è stato coinvolto.



## Addendum — symlink nei percorsi Goose annidati (3 dicembre 2026)

La review ha esteso il finding PR #99: verificare soltanto `$HOME/.config` non proteggeva da un link simbolico in `$HOME/.config/goose` o in `$HOME/.config/goose/config.yaml`, che sono i percorsi effettivamente usati da Goose. PR #102 aggiunge `lstat()` per entrambi, consente la loro assenza, ma rifiuta directory Goose non reale/non user-owned e file config non regolare, symlink, non user-owned o scrivibile da gruppo/altri. I test usano directory/file sintetici e verificano che nessun probe Goose venga invocato.

PR #102 è stacked su PR #101. Il gate resta `GOOSE_EXECUTION_GATE_PASSED = False`; nessuna configurazione personale viene letta e Goose non viene avviato.


### CI conclusiva PR #102 (3 dicembre 2026)

- Push run [#899](https://github.com/FrancescoCognome/termoose/actions/runs/47221558400) e pull_request run [#900](https://github.com/FrancescoCognome/termoose/actions/runs/47221584807) sono completed/success sulla head codice/test 4c8309812ba7a82e17b4a320719fdeb9857d8080.
- Entrambe le run hanno superato repository validator, router regression e TAB worker tests.
- I due casi di symlink annidato vengono rifiutati prima dei probe CLI; nessun file Goose personale è stato letto.
- PR #102 resta open/draft/non-merged, stacked su PR #101. Il gate resta chiuso.



## Addendum — errore nella raccolta output Goose (3 dicembre 2026)

La review ha individuato che `execute_goose()` trattava `OSError` da `os.read()` come EOF. Ciò poteva produrre una receipt con hash/byte count incompleti senza segnalare la perdita di output. PR #103 ora tratta l'errore come fallimento, termina il process group e non restituisce una receipt; la registrazione dei pipe è inclusa nel blocco protetto. Il test usa un processo sintetico e un marker differito per verificare la terminazione del discendente.

PR #103 è stacked su PR #102. Nessuna invocazione del Goose installato o task remoto; il gate resta `GOOSE_EXECUTION_GATE_PASSED = False`.


### CI conclusiva PR #103 (3 dicembre 2026)

- Push run [#908](https://github.com/FrancescoCognome/termoose/actions/runs/47222277884) e pull_request run [#909](https://github.com/FrancescoCognome/termoose/actions/runs/47222285268) sono completed/success sulla head codice/test 2631fcd739bc3072eaf2d7991421b82e17ad0e79.
- Entrambe le run hanno superato repository validator, router regression e TAB worker tests.
- Le prime due iterazioni del test sintetico hanno rilevato problemi nel fixture (patch di `os.read` applicata durante l'avvio Popen; successivamente import subprocess mancante); fixture corretto e nuova head verificata verde.
- PR #103 resta open/draft/non-merged, stacked su PR #102. Nessuna invocazione Goose installato o task remoto.



### Verifica completa Termux PR #103 (4 dicembre 2026)

L'utente ha eseguito la suite completa `tests/coordination` nel clone isolato `~/termoose-termux-review-103-20261203`, senza usare il checkout operativo:

- HEAD testata: `47a94b8f81826566c2e7c99a41179266050e6f4a` (head documentale PR #103; include il codice/test già validato in `2631fcd739bc3072eaf2d7991421b82e17ad0e79)).
- Comando: `python -m unittest discover -s tests/coordination -p 'test_*.py' -v`.
- Risultato riportato: 176 test eseguiti; 175 superati e 1 skipped perché la piattaforma non consente la creazione di hard link.
- La suite comprende Git adapter/CLI, Goose executor, lifecycle, policy planner/CLI, pipeline, policy store, polling, publication, publisher, audit report, static checks, worker e workspace.
- Inclusi i test recenti per cleanup dei processi discendenti, errori di lettura output, symlink Goose annidati/dangling e listing Git bounded.
- Nessun Goose installato invocato, nessun task remoto eseguito, nessuna configurazione personale letta/modificata e nessun checkout operativo toccato.
- Il risultato è un test della suite repository-side su Termux; non abilita l'execution gate. `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato.



### Review del percorso binario Goose (4 dicembre 2026)

La review ha rilevato che il preflight identificava il prefisso dalla sola directory padre chiamata `bin`, anziché confrontarlo con `$PREFIX/bin`; inoltre `resolve()` eliminava l'evidenza di un symlink sul file eseguibile. Il controllo poteva quindi accettare una CLI alternativa, ad esempio in `$HOME/.local/bin`, se passata esplicitamente come `goose_bin`.

La nuova PR #104 vincola il percorso al `PREFIX` reale dell'ambiente Termux e rifiuta binari symlink o non user-owned e directory del prefisso scrivibili da gruppo/altri. Sono aggiunti tre test sintetici per percorso fuori dal prefisso e symlink. Il controllo non autentica il binario community e non apre il gate. PR #104 è stacked su PR #103; CI da verificare.


### CI conclusiva PR #104 (4 dicembre 2026)

- Push run [#922](https://github.com/FrancescoCognome/termoose/actions/runs/47224500449) e pull_request run [#923](https://github.com/FrancescoCognome/termoose/actions/runs/47224507839) sono completed/success sulla head codice/test `ad1a782571e28cddd0912d90ebd38d5ee1deb3bd`.
- Entrambe le run hanno superato repository validator, router regression (102 test) e TAB worker tests (179 test).
- La regressione aggiunge tre casi: binario esterno al `$PREFIX/bin` effettivo, binario symlink e directory `PREFIX/bin` group-writable. Tutti i test rifiutano il caso prima di invocare il probe.
- Le prime iterazioni CI avevano evidenziato fixture senza `PREFIX` e un errore sintattico nel controllo dei permessi; sono stati corretti prima della head verde. La head intermedia `26fa4b09af18c5d1ff682016e54b4cd59e65f44e` aveva già superato entrambe le run, poi è stato aggiunto il controllo sulle directory scrivibili.
- PR #104 resta open/draft/non-merged, stacked su PR #103. Il gate Goose resta chiuso; nessuna invocazione Goose, task remoto o modifica runtime.



### Verifica completa Termux PR #104 (4 dicembre 2026)

L'utente ha eseguito la suite completa `tests/coordination` nel clone separato `~/termoose-termux-review-103-20261203`, dopo il fetch e checkout detached del branch PR #104.

- Risultato riportato: `Ran 179 tests in 51.374s`; `OK (skipped=1)`.
- 178 test sono stati eseguiti con esito positivo; un test è stato saltato perché la piattaforma non consente la creazione di hard link (`hard-link creation is unavailable on this platform`). Non risultano failure o errori.
- La suite include il nuovo hardening del percorso Goose: il binario deve trovarsi direttamente nell'esatto `$PREFIX/bin` reale, non essere un symlink, essere regolare/user-owned/eseguibile e non scrivibile da gruppo/altri; anche `PREFIX` e `PREFIX/bin` sono validati.
- Questa è una verifica repository-side completa su Termux, non un test del binario Goose installato: nessuna invocazione Goose, nessun task remoto e nessuna modifica al checkout operativo o al runtime.
- Il risultato non dimostra isolamento OS/rete e non modifica il gate: `GOOSE_EXECUTION_GATE_PASSED = False`.



### Hardening dei permessi delle directory di configurazione Goose (4 dicembre 2026)

Una review statica ha rilevato che il preflight controllava tipo e proprietario dei percorsi HOME/XDG/Goose ma non il bit di scrittura per gruppo/altri sulle directory. PR #105 aggiunge il rifiuto per `$HOME`, `$HOME/.config` e `$HOME/.config/goose` quando sono scrivibili da gruppo/altri, con test sintetici per tutti e tre i livelli. La misura evita la sostituzione del percorso da parte di soggetti che dispongono di quei permessi; non elimina ogni race TOCTOU e non isola processi con lo stesso UID. Il gate Goose resta chiuso.



## Addendum — ispezione recovery supervisionata (4 dicembre 2026)

La tranche TAB stacked su PR #105 aggiunge `orchestrator_cli inspect-recovery TASK_ID`, un comando esclusivamente read-only per classificare lo stato di un claim senza tentare di recuperarlo.

- Confronta la receipt privata già presente in `.git/tab-state/TASK_ID.json` con il solo ref remoto `refs/heads/tab/claims/TASK_ID`, interrogato tramite `git ls-remote`; non legge il task inbox.
- Non crea la directory di stato, non segue symlink, applica limiti di tipo/proprietà/link count/permessi e legge al massimo 64 KiB.
- Classifica: `no-claim`, `consistent`, `orphaned-remote-claim`, `local-state-without-remote-claim`, `claim-ref-mismatch`, `local-state-invalid` o `remote-inspection-unavailable`.
- Solo `no-claim` e `consistent` restituiscono exit code 0; ogni anomalia richiede revisione umana (exit code 1). Errori di invocazione/ispezione sono exit code 2.
- Nessun ref, file o workspace viene modificato; nessun retry, cleanup, resume o takeover automatico. Goose resta hard-disabled e non viene invocato.

La workflow CI è stata aggiornata nella base PR #105 per includere il branch di questa tranche sia nel filtro push sia nel filtro pull_request: senza il branch base nella seconda lista, una PR stacked successiva non avrebbe attivato il workflow. La CI va valutata sulla head esatta della PR #106; il controllo repository non equivale a test Termux o deployment.


## Verifica live della catena PR #43→#46 (4 dicembre 2026)

Questa verifica sostituisce le precedenti tabelle di allineamento e la nota storica che descriveva la catena come interamente compare-clean. SHA e confronti sono stati riletti dal remoto durante questo controllo; non è stato eseguito alcun merge o retarget.

| PR | Head SHA | Base | Compare base → head | CI sulla head | Review |
|---|---|---|---:|---|---|
| [#43](https://github.com/FrancescoCognome/termoose/pull/43) | `d3c61d8436c831419bf224300277afd4e24918c9` | `main` (`e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b`) | diverged: 26 ahead / 11 behind; merge-base `7e1d943e70db5f8a948bf1f842e3f36ced5fba20` | run #215 success | nessuna submission |
| [#44](https://github.com/FrancescoCognome/termoose/pull/44) | `579a7e3cd1ad574e6b629759ebcf0c4d506ee56d` | #43 | 25 ahead / 0 behind | run #216 success | nessuna submission |
| [#45](https://github.com/FrancescoCognome/termoose/pull/45) | `27bf9c0afaebc1245d6dfc7c985940e3075591c6` | #44 | 35 ahead / 0 behind | run #217 success | COMMENTED: il vecchio comando publish bypassava policy/report; V1-O successivo lo disabilita |
| [#46](https://github.com/FrancescoCognome/termoose/pull/46) | `4039d625649e29c84085ff292daed032ca07c4a7` | #45 | 59 ahead / 0 behind | run #234 success | COMMENTED: bypass policy/report e storia multi-commit; mitigazioni successive V1-O/V1-V non modificano la review storica |

Tutte e quattro le PR risultano ancora open, draft e non merged. #43 è il blocco di sincronizzazione con `main`; #44–#46 sono lineari rispetto alla rispettiva base stacked. Non risultano thread inline; le review COMMENTED di #45/#46 restano registrate e non sono approvazioni.

## Verifica PR #105 e recovery inspection PR #106 (4 dicembre 2026)

- PR #105 resta draft e stacked su PR #104. Il commit workflow `1dfd045ed3871bd63f05234cefaad3715584b64b` aggiunge il branch #105 e la nuova base stacked ai filtri push/pull_request. CI run #932: success sulla stessa SHA.
- PR #106 è draft e stacked su #105. Il primo commit di codice `819b01439beecbd86787e015a8739ff9b1b19910` ha superato push #937 e pull_request #938 (TAB 191/191). Il commit successivo `6c1299ec9daf0d5d65796acec53cc5a9b34a8071` aggiunge un test d'integrazione con bare remote reale, verificando che `ls-remote` legga il claim senza creare/modificare `FETCH_HEAD`; push run #941 e pull_request run #942: entrambe success sulla stessa SHA, TAB 192/192.
- La PR #106 aggiunge soltanto un'operazione read-only di ispezione; non implementa un'azione di recovery. Ogni stato non coerente richiede revisione umana e nessun claim viene preso in carico automaticamente.
- Questi risultati sono CI repository-side. Non sono test locali o Termux e non dimostrano l'isolamento OS del processo Goose. `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato; nessuna invocazione Goose, nessun task remoto e nessun deployment.


## Profilo Goose isolato: stato della tranche 5 dicembre 2026

La nuova branch `feat/tab-goose-isolated-profile-20261205`, stacked su PR #106, prepara il profilo temporaneo richiesto dal gate:

- `GOOSE_PATH_ROOT` usa una directory temporanea privata; HOME, XDG e TMPDIR sono separati dalla home personale.
- Il profilo genera una configurazione Goose effimera che disabilita Developer, Extension Manager, Summon, Top Of Mind e tutte le altre platform extensions note per v1.60.2.
- L'ambiente del processo è allowlist e non eredita variabili provider/secret né `GOOSE_ADDITIONAL_CONFIG_FILES`.
- Se `/etc/goose/config.yaml` esiste o non è possibile verificarne l'assenza, il preflight fallisce chiuso.
- Sono aggiunti test sintetici per isolamento del profilo, disabilitazione delle estensioni, mancata eredità di variabili arbitrarie e cleanup.

**Non è ancora un test end-to-end:** il profilo non contiene provider/model config e non abilita Developer. Il prossimo blocco è predisporre un provider sintetico esplicito, preferibilmente un mock locale, senza copiare la configurazione o i segreti personali. Il test di compatibilità runtime resta non autorizzato da questa modifica.

Stato invariato: `GOOSE_EXECUTION_GATE_PASSED = False`; nessuna invocazione Goose, nessun task remoto, nessun deployment o modifica al dispositivo. La CI va verificata sulla head esatta della nuova PR.


### CI PR #111 — profilo Goose temporaneo e binario hash-pinned (5 dicembre 2026)

- PR #111, head testata `7908d3cde9a80902ced015e44679304b9a156d10`, pull_request run [#987](https://github.com/FrancescoCognome/termoose/actions/runs/47457955839): **success**. Push run #986: success.
- `scripts/validate_repo.py`: success; router baseline: **102 test superati**; TAB worker suite: **197 test superati**, nessuno skip.
- I test aggiunti coprono il profilo temporaneo, l'esclusione della configurazione di sistema, il rifiuto di versioni Goose non verificate e l'allowlist del binario in staging con SHA-256 corretto/errato.
- PR #111 resta aperta, draft e non mergeata, stacked su PR #106. Il risultato è CI repository-side, non un test del binario su Termux.
- `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato. Goose non è stato invocato; nessun task remoto o modifica runtime/device.


### Preflight senza installare il binario — 5 dicembre 2026

Il percorso del candidato ufficiale v1.60.2 in staging è stato aggiunto all'allowlist dell'adapter: `$HOME/goose-official-staging-v1.60.2-retry/payload/goose`. Il preflight ne ricontrolla SHA-256 (`2b55d8166292bdb5ffa2f389f9e6e2fc4d9fde903892ade060088906aad71761`), proprietà, permessi e percorso esatto. Non è necessario installare o sostituire `$PREFIX/bin/goose`, evitando il conflitto con il pacchetto Termux Pressly Goose.

La modifica è solo repository-side: il file di staging non è stato letto né eseguito in questa sessione, e non sono state effettuate modifiche al dispositivo. Il prossimo passaggio operativo, dopo CI, sarà un preflight esplicitamente autorizzato (`--version` e `run --help`) sul binario hash-pinned; questo non equivale ancora a un test di inferenza o a un task TAB. Il gate resta chiuso.

## Aggiornamento — metadata-only Goose preflight (5 dicembre 2026)

PR #111 separa i due controlli informativi della CLI dal gate di esecuzione TAB.

- Nuovo entrypoint locale: `python -m coordination.worker.goose_metadata_preflight --goose-bin <percorso-assoluto>`.
- L'entrypoint non richiede `--repo` o `--policy`, non costruisce un Git transport e non legge task remoti.
- L'unico binario ammesso è quello ufficiale v1.60.2 già in staging, con path esatto e SHA-256 verificato dall'adapter.
- L'unica argv allowlist è `("--version",)` e `("run", "--help")`; il secondo probe parte soltanto dopo la verifica della versione.
- Il profilo temporaneo continua a non ereditare configurazione o credenziali personali.
- Test sintetici verificano l'allowlist, il rifiuto di argv arbitrarie e la permanenza del kill switch.

**Non ancora eseguito:** nessun probe Goose è stato eseguito in CI o dall'assistente. La CI repository-side sulla head `f09da5b91fc49edc06819bbc33401e9b812cab8b` è completata con successo: pull_request run #1002 e push run #1001. Il prossimo controllo resta il probe locale dell'utente in Termux, limitato ai due comandi informativi autorizzati. L'esecuzione di task, il gate TAB, il deployment e le modifiche al dispositivo restano non autorizzati e bloccati.

## Verifica live e correzione del gate Goose — 6 dicembre 2026

Questa sezione supersede gli snapshot precedenti sullo stato corrente delle PR #43–#46 e sulle autorizzazioni Goose. Le evidenze storiche restano conservate con la propria data e non sono una descrizione del runtime attuale.

### Catena primaria #43 → #46

Repository privato `FrancescoCognome/termoose`; default branch `main` osservata a `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b`.

| PR | Head esatta | Base esatta | Compare base → head | CI sulla head | Review |
|---|---|---|---:|---|---|
| [#43](https://github.com/FrancescoCognome/termoose/pull/43) | `24c509c0e191836d68222278430c38309555f8ae` | `main` `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` | 27 / 0 | push #1017 e PR #1018: success | nessuna submission |
| [#44](https://github.com/FrancescoCognome/termoose/pull/44) | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | #43 `24c509c0e191836d68222278430c38309555f8ae` | 20 / 0 | PR #1019: success | nessuna submission |
| [#45](https://github.com/FrancescoCognome/termoose/pull/45) | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | #44 `2fd60ce651fb18a9993b04d8aee043c334853cb8` | 36 / 0 | PR #1020: success | COMMENTED |
| [#46](https://github.com/FrancescoCognome/termoose/pull/46) | `26ef3dea3410fdb2c3397f523b0ae70e65202659` | #45 `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | 60 / 0 | PR #1021: success | COMMENTED |

Al controllo live tutte e quattro le PR risultano open, draft, non merged e mergeable. I compare confermano che la catena è allineata in ordine e nessun anello è dietro la propria base. Questo supersede le note precedenti che descrivevano #43 diverged o chiedevano ancora il riallineamento #44–#46.

I due finding di review restano distinti e aperti:
- #45: il vecchio comando `git_cli publish` bypassava il binding a LocalPolicy, report e task scope.
- #46: i pattern `--include/--exclude` erano caller-controlled e la scansione del solo diff finale non copriva blob segreti nei commit intermedi.

Le tranche successive hanno introdotto mitigazioni, ma non modificano retroattivamente il contenuto dei diff #45/#46. Le review restano COMMENTED, non APPROVE. #43 e #44 non hanno review submission. Nessuna PR è stata approvata o merged.

### Stato live della stack #48→#55

Il refresh live del 6 dicembre corregge la precedente nota che indicava #48 come diverged. Le PR #48–#54 risultano allineate in sequenza; la prima divergenza attuale è #55.

| PR | Head esatta | Base esatta | Compare base → head | CI sulla head | Review |
|---|---|---|---:|---|---|
| [#48](https://github.com/FrancescoCognome/termoose/pull/48) | `4c96ed7a18e44446bbf98a0e5a76574959805fb2` | #46 `26ef3dea3410fdb2c3397f523b0ae70e65202659` | 65 / 0 | #1026 push, #1027 PR: success | nessuna |
| [#49](https://github.com/FrancescoCognome/termoose/pull/49) | `edc2b128649a4de7d28c4aeb62978d4dc8e31747` | #48 `4c96ed7a18e44446bbf98a0e5a76574959805fb2` | 22 / 0 | #1028 push, #1029 PR: success | nessuna |
| [#50](https://github.com/FrancescoCognome/termoose/pull/50) | `230697c1e7e5b48367a2afcbb41a50ced0279098` | #49 `edc2b128649a4de7d28c4aeb62978d4dc8e31747` | 11 / 0 | #1032 push, #1033 PR: success | nessuna |
| [#51](https://github.com/FrancescoCognome/termoose/pull/51) | `8921f3d272ecdd4a60dbdfca3f1d9f4f355f4f4e` | #50 `230697c1e7e5b48367a2afcbb41a50ced0279098` | 22 / 0 | #1036 push, #1037 PR: success | nessuna |
| [#52](https://github.com/FrancescoCognome/termoose/pull/52) | `86357814679310b129dfa7ba0169d41d346ece34` | #51 `8921f3d272ecdd4a60dbdfca3f1d9f4f355f4f4e` | 15 / 0 | #1040 push, #1041 PR: success | nessuna |
| [#53](https://github.com/FrancescoCognome/termoose/pull/53) | `cfedd82962a7579d856c45f2d4cbed3ce4f1481a` | #52 `86357814679310b129dfa7ba0169d41d346ece34` | 28 / 0 | #1044 push, #1045 PR: success | nessuna |
| [#54](https://github.com/FrancescoCognome/termoose/pull/54) | `2915fffd58360be87bf4d832a607028b595a8ad1` | #53 `cfedd82962a7579d856c45f2d4cbed3ce4f1481a` | 45 / 0 | #1073 push, #1074 PR: success | nessuna |
| [#55](https://github.com/FrancescoCognome/termoose/pull/55) | `62b5726821161985132a70f72a8b6f64488cff45` | #54 `2915fffd58360be87bf4d832a607028b595a8ad1` | 18 / 30, diverged | #422/#423 success sulla head, ma prima dell'avanzamento base | nessuna |

Le PR #48–#54 sono open/draft/non-merged/mergeable. #55 è open/draft/non-merged/non-mergeable. Nessuna ha review submission. Il prossimo consolidamento downstream è #55: merge commit non-forzato della base #54 corrente, review delle sovrapposizioni e nuova CI sulla head risultante. Non fare takeover/recovery di claim durante il riallineamento.

- PR #111 metadata preflight/profile: head `79752422b37aa016c2c97cedb8129484b36a1f75`; CI pull_request #1083 success; gate task hard-disabled.
- PR #112 head `ae1e9081e564a344df69091df9191ae356653062`, base #111 `ddbd9ff0249b330544cc1513dc8a79a06184fbf3`; push #1022 e pull_request #1023 success. Chiarisce che i probe metadata avviano Goose e richiedono gate superato più autorizzazione separata.
- PR #113 head `7c04c3c8e416ab9c37920e6288b7ee3f0ddcc4e4`, stessa base; pull_request #1084 success. Registra il preflight Termux riferito dall'utente: versione `1.60.2`, help atteso, nessun exit code numerico nel transcript.
- PR #114 synthetic smoke harness: head `dfa2febe0ddf8a78e6cba181ca5ac0c67352ab4e`, base #111 `79752422b37aa016c2c97cedb8129484b36a1f75`, CI pull_request #1086 success. Il harness non è stato eseguito su Termux.

### Correzione del gate sintetico

La review statica del harness #114 ha trovato che i flag one-shot, da soli, consentivano di raggiungere il metadata preflight senza un gate statico specifico per il synthetic smoke. PR #115 aggiunge `GOOSE_INVOCATION_GATE_PASSED = False`, separato da `GOOSE_EXECUTION_GATE_PASSED = False`, e ne verifica il valore prima di qualsiasi ispezione runtime o subprocess. Il test aggiunto verifica che, anche con entrambi i flag true, il gate chiuso impedisca il metadata preflight.

Il gate sintetico potrà essere aperto soltanto in una modifica separata revisionata dopo il superamento documentato del gate e con autorizzazione one-shot del supervisore. Il comando metadata standalone richiede `--authorize-metadata-preflight` e `--acknowledge-unconfined-risk`; i flag restano insufficienti finché il gate statico comune è falso. La prova non è stata eseguita in questo run.

### Stato operativo

- Codice e test sintetici: implementati in branch/PR draft; la CI GitHub è l'evidenza disponibile.
- Review: #43/#44 senza submission; #45/#46 con finding COMMENTED; PR #115 da revisionare.
- Autorizzazione: nessuna nuova autorizzazione viene inferita da CI o dai flag del programma.
- Runtime/deployment: nessuna invocazione Goose, nessun task remoto, nessuna modifica/ installazione/avvio di processi o servizi Termux/Android, nessun accesso a credenziali o dati personali.
- Nessun merge, auto-merge, approvazione, force-push o push a `main`.

**Verifiche locali:** non eseguite in questo ambiente; non si dichiara `git diff --check` locale.

**CI code/test head PR #115:** push run [#1090](https://github.com/FrancescoCognome/termoose/actions/runs/47600151231) completed/success sulla head `70ad64a1bdf276af2929f0cfafc6b0406b285f0d`. Repository validator: 227 file tracciati, 71 Python, 8 shell, 8 esempi contratto e 4 schemi; router regression 102/102; TAB coordination 211/211. Nessun pull_request run è stato trovato: il workflow nel branch base #114 non include ancora il branch base stesso nel filtro pull_request; il push run sulla medesima SHA è l'evidenza CI disponibile. I successivi aggiornamenti documentali sono separati dal code/test head e richiedono la propria verifica CI.


## Consolidamento PR Goose — 7 dicembre 2026

La nuova PR d'integrazione è basata sulla head aggiornata della PR #117 (`8dceb01654f1c8edb6184bfa81f1553ea4d0e349`) per evitare la divergenza della PR #118. Include la diagnostica bounded #117, le correzioni endpoint e TLS delle PR #119/#120, il gate statico #115 e i test CLI #116. La modifica keyring di #118 è esclusa perché il test su Termux ne ha dimostrato l'inefficacia.

PR [#122](https://github.com/FrancescoCognome/termoose/pull/122), head `27b836c136f301338298a99d1432f3ebdb9d749b`, base #117 `8dceb01654f1c8edb6184bfa81f1553ea4d0e349`, compare 11 ahead / 0 behind. CI push [#47718303497](https://github.com/FrancescoCognome/termoose/actions/runs/47718303497) e pull_request [#47718307628](https://github.com/FrancescoCognome/termoose/actions/runs/47718307628): entrambi success. Validator: 227 file tracciati, 71 Python, 8 shell; router regression 102/102; TAB worker tests 217/217. Entrambi i gate statici restano `False`; nessuna invocazione Goose, task remoto o deployment è eseguito o autorizzato.


## Aggiornamento di dipendenze e CI — 7 dicembre 2026

La head corrente della PR #122 è `074dba66064cbbd24b8de35ff73ec03eef226216` (non la precedente `27b836c...` riportata nella fotografia CI precedente). Base immediata #117 `8dceb01654f1c8edb6184bfa81f1553ea4d0e349`; compare 25 ahead / 0 behind. CI push [#47718303497](https://github.com/FrancescoCognome/termoose/actions/runs/47718303497) e pull_request [#47718307628](https://github.com/FrancescoCognome/termoose/actions/runs/47718307628) entrambe success: validator 227 file, router 102/102, TAB worker 217/217.

La dipendenza immediata non risolta è più a monte: #117 → #114 → #111 → #106 → #105 → #104 → #103 → #102 → #101 → #100 → #99 → #98 → #97 → #96 → #95 → #94 → #93. La PR #93 usa una base #91 non più aggiornata; il confronto fra la head corrente #91 e la head #93 è 60 ahead / 12 behind (diverged). Il confronto diretto `main` → head #122 è 852 ahead / 11 behind. #122 non è quindi una PR autonoma e non va retargettata direttamente su `main` senza ricostruire e revisionare l'intera catena.

Le PR #115, #116, #118, #119, #120 e #121 sono state chiuse senza merge: le modifiche accettate sono nella #122, mentre la mitigazione keyring di #118 è esclusa perché inefficace sul dispositivo. #117 resta open/draft. Entrambi i gate statici Goose sono ancora `False`; CI verde non equivale a review, autorizzazione o deployment.


## Consolidamento dei chiarimenti metadata #112/#113 — 7 dicembre 2026

I chiarimenti delle PR documentali #112 e #113 sono recepiti nella linea #122: il metadata-only preflight avvia il binario Goose e resta un'invocazione soggetta al gate comune; il risultato storico Termux è limitato a versione `1.60.2` e help CLI, senza exit code numerico registrato, task, provider, prompt o modifiche runtime. Non è una prova di inferenza, isolamento OS o readiness task. Le PR #112/#113 saranno chiuse come superseded dalla documentazione aggiornata della #122, senza merge. Il gate corrente resta chiuso.


## Stato live finale — 7 dicembre 2026

PR [#122](https://github.com/FrancescoCognome/termoose/pull/122), head `ff6dafb4338504d9dd1dd1fa4eeca1e08ed67773`, draft/open/mergeable, base immediata #117. Compare base #117 → head: 38 ahead / 0 behind. CI sulla head esatta: push [#47718773735](https://github.com/FrancescoCognome/termoose/actions/runs/47718773735) e pull_request [#47718780410](https://github.com/FrancescoCognome/termoose/actions/runs/47718780410), entrambe success; validator 227 file (71 Python, 8 shell), router 102/102, TAB worker 217/217.

La catena upstream resta bloccata dalla divergenza #93 rispetto alla head corrente #91 (60 ahead / 12 behind) e presenta conflitti a tre vie in quattro file. Compare diretto `main` → head #122: 876 ahead / 11 behind, diverged. #122 non è una PR autonoma verso `main`; nessun merge è stato eseguito. Le PR #112, #113, #115, #116, #118, #119, #120 e #121 sono chiuse senza merge dopo il consolidamento dei contenuti applicabili; #117 resta aperta/draft come base della #122.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. Nessuna invocazione Goose, task remoto, deployment o modifica runtime Termux/Android è stata eseguita.


## Verifica live aggiornata — 7 dicembre 2026, 03:07 CET

Questa sezione supersede gli snapshot live precedenti contenuti in questo documento. La verifica è stata eseguita sul repository remoto; non descrive lo stato runtime del telefono.

### Catena primaria #43 → #46

`main` è a `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b`.

| PR | Head esatta | Base | Compare base → head | CI pull_request | Review |
|---|---|---|---:|---|---|
| [#43](https://github.com/FrancescoCognome/termoose/pull/43) | `24c509c0e191836d68222278430c38309555f8ae` | `main` | 27 / 0 | #1018 success | nessuna submission |
| [#44](https://github.com/FrancescoCognome/termoose/pull/44) | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | #43 | 20 / 0 | #1019 success | nessuna submission |
| [#45](https://github.com/FrancescoCognome/termoose/pull/45) | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | #44 | 36 / 0 | #1020 success | COMMENTED |
| [#46](https://github.com/FrancescoCognome/termoose/pull/46) | `26ef3dea3410fdb2c3397f523b0ae70e65202659` | #45 | 60 / 0 | #1021 success | COMMENTED |

Tutte e quattro risultano open/draft/non-merged/mergeable. #45 e #46 mantengono finding COMMENTED sui percorsi di pubblicazione; non sono approvazioni. Le mitigazioni successive non chiudono retroattivamente quei finding e non sono ancora integrate nella catena primaria.

### Linea Goose e dipendenze

- PR [#91](https://github.com/FrancescoCognome/termoose/pull/91): open/draft, head `5679bc9ccb2e5e093c8be61a44ec992efab0e5d1`, base #90 `5e52836f3855afa4aae45774bd5c921a804a50f0`.
- PR [#93](https://github.com/FrancescoCognome/termoose/pull/93): open/draft, non-mergeable; head `c81d63546ec809ec9be92cc69fb3ad6b6b4c3530`, base #91 alla vecchia SHA `28233007fe328e9ef559f9c320519a788c9c2d0e`. Compare head #91 corrente → head #93: 60 ahead / 12 behind, diverged. Le quattro sovrapposizioni sono `coordination/README.md`, `coordination/worker/README.md`, `coordination/worker/orchestrator_cli.py` e `tests/coordination/test_orchestrator_cli.py`.
- PR [#117](https://github.com/FrancescoCognome/termoose/pull/117): open/draft, head `8dceb01654f1c8edb6184bfa81f1553ea4d0e349`, base #114.
- PR [#122](https://github.com/FrancescoCognome/termoose/pull/122): open/draft/mergeable, branch `integrate/tab-goose-security-tls-gate-20261207`, head `39c62ed1be3e61fd9b09303cab4d96d4d2aba8f1`, base #117 `8dceb01654f1c8edb6184bfa81f1553ea4d0e349`. Compare #117 → #122: 40 ahead / 0 behind. Compare `main` → #122: 878 ahead / 11 behind, diverged; non è una PR autonoma pronta per `main`.

CI sulla head #122 `39c62ed1be3e61fd9b09303cab4d96d4d2aba8f1`:
- push run [#1196](https://github.com/FrancescoCognome/termoose/actions/runs/47733928270): success;
- pull_request run [#1197](https://github.com/FrancescoCognome/termoose/actions/runs/47733933859): success.
Entrambe hanno completato con successo validator, router regression e TAB worker tests. La nuova tranche aggiunge test CLI per il synthetic smoke; i test usano mock e non avviano Goose.

Le PR #115 e #116 sono chiuse senza merge dopo il consolidamento dei rispettivi contenuti in #122; la mitigazione keyring della #118 è esclusa perché inefficace sul dispositivo.

### Stato dei gate e del runtime

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. I flag CLI non li aprono. Nessuna invocazione Goose, metadata probe, synthetic smoke, esecuzione di task remoto, deployment o modifica Termux/Android è stata effettuata in questa verifica. La prova sintetica dispositivo documentata in precedenza riguarda esclusivamente il commit #120 e non dimostra isolamento OS.

Review PR #122: nessuna submission e nessun thread inline al controllo. CI verde non equivale a review, autorizzazione o deployment.

---

## Stato live aggiornato — 7 dicembre 2026, riallineamento della stack TAB Goose

Questa sezione supersede gli snapshot precedenti relativi alla divergenza #91/#93 e allo stato della PR #122. Le sezioni storiche restano conservate come cronologia; non descrivono più lo stato live.

### Catena stacked verificata

Le PR della linea sono tutte open, draft, non merged e mergeable. Le basi corrispondono alle head delle PR precedenti:

| PR | Head | Base |
|---|---|---|
| [#91](https://github.com/FrancescoCognome/termoose/pull/91) | `5679bc9ccb2e5e093c8be61a44ec992efab0e5d1` | #90 `5e52836f3855afa4aae45774bd5c921a804a50f0` |
| [#93](https://github.com/FrancescoCognome/termoose/pull/93) | `4c120bf9f5276e4239ac04ce9999255e7b4cba83` | #91 `5679bc9ccb2e5e093c8be61a44ec992efab0e5d1` |
| [#94](https://github.com/FrancescoCognome/termoose/pull/94) | `bad583e68f3313bfe66b8b77d56794fbbdbd365d` | #93 `4c120bf9f5276e4239ac04ce9999255e7b4cba83` |
| [#95](https://github.com/FrancescoCognome/termoose/pull/95) | `070fc460f5c220e4e4759520596dda2da84df287` | #94 `bad583e68f3313bfe66b8b77d56794fbbdbd365d` |
| [#96](https://github.com/FrancescoCognome/termoose/pull/96) | `bf5b1f6f42a816593e4cefff1fa82f9cf3b04f49` | #95 `070fc460f5c220e4e4759520596dda2da84df287` |
| [#97](https://github.com/FrancescoCognome/termoose/pull/97) | `771ad38eb558c41ac3a7e825bccb584a01e0226e` | #96 `bf5b1f6f42a816593e4cefff1fa82f9cf3b04f49` |
| [#98](https://github.com/FrancescoCognome/termoose/pull/98) | `9a52c5f998ad4763112afcff384f45d1aa2cf5b4` | #97 `771ad38eb558c41ac3a7e825bccb584a01e0226e` |
| [#99](https://github.com/FrancescoCognome/termoose/pull/99) | `cdf0a2aa884849721bba58fbc41423b32c14d147` | #98 `9a52c5f998ad4763112afcff384f45d1aa2cf5b4` |
| [#100](https://github.com/FrancescoCognome/termoose/pull/100) | `911a545aa445a6056357688a1026694ba0aedd97` | #99 `cdf0a2aa884849721bba58fbc41423b32c14d147` |
| [#101](https://github.com/FrancescoCognome/termoose/pull/101) | `acee1ee572483813f03827ee3f0ebbae83358cde` | #100 `911a545aa445a6056357688a1026694ba0aedd97` |
| [#102](https://github.com/FrancescoCognome/termoose/pull/102) | `29c6a769555ff59fd89bed9da1d000ddb78d0cb0` | #101 `acee1ee572483813f03827ee3f0ebbae83358cde` |
| [#103](https://github.com/FrancescoCognome/termoose/pull/103) | `c029e6eb87694ba3d8b18e6a536839171565f073` | #102 `29c6a769555ff59fd89bed9da1d000ddb78d0cb0` |
| [#104](https://github.com/FrancescoCognome/termoose/pull/104) | `2d1d6633b1d6694ff4c75cafd46e3e37083d182a` | #103 `c029e6eb87694ba3d8b18e6a536839171565f073` |
| [#105](https://github.com/FrancescoCognome/termoose/pull/105) | `415353f3ef058fee1cfeef9195b5d8a9ef8f9621` | #104 `2d1d6633b1d6694ff4c75cafd46e3e37083d182a` |
| [#106](https://github.com/FrancescoCognome/termoose/pull/106) | `c91026aab8c4562b74d9b11adf1713b8424d7a17` | #105 `415353f3ef058fee1cfeef9195b5d8a9ef8f9621` |
| [#111](https://github.com/FrancescoCognome/termoose/pull/111) | `78683320bf33f4df2f3dc1ec399e501b650e13f8` | #106 `c91026aab8c4562b74d9b11adf1713b8424d7a17` |
| [#114](https://github.com/FrancescoCognome/termoose/pull/114) | `e2112eb03687bdd49123505404d0933bf2d5c901` | #111 `78683320bf33f4df2f3dc1ec399e501b650e13f8` |
| [#117](https://github.com/FrancescoCognome/termoose/pull/117) | `9c9c1f52ab4ad3c3cfee526d4836030233d6c983` | #114 `e2112eb03687bdd49123505404d0933bf2d5c901` |
| [#122](https://github.com/FrancescoCognome/termoose/pull/122) | `25fedadbdf2844e59b974f365066e1e32931ac82` | #117 `9c9c1f52ab4ad3c3cfee526d4836030233d6c983` |

La #93 ora include entrambe le linee: il polling bounded foreground di #91 e l'executor Goose hard-disabled. Le PR #106, #111, #114 e #117 sono state propagate downstream con merge commit a due parent, senza rebase o force-push. Le divergenze precedenti sono state conservate tramite merge commit; non sono stati eliminati commit di nessuna delle due linee.

### CI GitHub Actions sulle head aggiornate

- #93–#106: push e pull_request success sulle head correnti.
- #111: push e pull_request success.
- #114: pull_request success.
- #117: push e pull_request success.
- #122: push [#47785890141](https://github.com/FrancescoCognome/termoose/actions/runs/47785890141) e pull_request [#47785899439](https://github.com/FrancescoCognome/termoose/actions/runs/47785899439), entrambi success.
- #91 non ha ricevuto modifiche in questo riallineamento; non è stata trovata una nuova run CI sulla sua head invariata.

Le PR #90/#91, #93–#106, #111, #114, #117 e #122 restano open/draft/non-merged. Nessuna PR è stata approvata o integrata in `main`. Il fatto che GitHub riporti le PR mergeable e la CI verde non equivale a review o autorizzazione di esecuzione.

### Integrazione funzionale e limiti

- #91/#93: `poll-bounded` è un loop foreground esplicito, massimo 10 cicli e budget massimo 600 secondi; resta read-only, non prepara né reclama task e non crea un servizio persistente.
- #106: recovery dei claim in sola lettura; nessun retry, cleanup o takeover automatico.
- #111–#117: profilo temporaneo, harness sintetico loopback, gate comune, diagnostica bounded, endpoint e CA/TLS.
- #122: conserva entrambe le linee e aggiorna la documentazione della stack.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. I flag CLI o la LocalPolicy non possono aprirli. Nessuna invocazione Goose, metadata preflight, synthetic smoke, task remoto, deployment o modifica runtime Termux/Android è stata eseguita durante questo riallineamento. Nessun segreto o token è stato letto o modificato.


### Verifica della head documentale — 7 dicembre 2026

La head di contenuto e test `25fedadbdf2844e59b974f365066e1e32931ac82` ha CI push #47785890141 e pull_request #47785899439 success: validator 227 file, router 102/102, TAB worker 222/222. Le successive correzioni di snapshot in questo commit sono esclusivamente documentali; la relativa CI viene eseguita sulla head aggiornata.


---

## Refresh operativo — PR #124, 7 dicembre 2026

La PR draft #124, stacked su #123, porta selettivamente nella catena #43–#46 i moduli e i test della linea TAB aggiornata fino a #122, senza importare la storia Git divergente né sovrascrivere router/config. Sono inclusi intake, LocalPolicy, lifecycle prepare/claim, workspace, check statici, report, pipeline one-shot, publisher supervisionato, polling one-shot/bounded, recovery read-only e adapter Goose hard-disabled.

La modalità poll-bounded resta foreground e read-only: massimo 10 cicli, budget massimo 600 secondi, stop file esterno; non crea claim, non prepara task, non esegue Goose e non diventa un servizio persistente. run TASK_ID termina al publication preflight; publish TASK_ID è un comando separato e richiede allow_publication=true, falso per default. Nessun task code viene eseguito dalla pipeline Git-only.

Per l'early alpha la destinazione è il Termux principale, con rischio same-UID accettato ma senza dichiarare sandbox. D-024 resta sospesa per il bootstrap non completabile nel profilo 10. I gate GOOSE_INVOCATION_GATE_PASSED e GOOSE_EXECUTION_GATE_PASSED restano false. Il task sintetico TAB-20261203-001 risulta claimed senza goose_execution_status: il tentativo autorizzato si è fermato al preflight prima dell'avvio Goose. Prima di un nuovo tentativo serve inspect-recovery read-only e una nuova autorizzazione one-shot.

**CI sulla nuova head:** vedi la verifica finale riportata sotto. Nessun merge, force-push, retarget, push a main, deployment, invocazione Goose o modifica runtime Termux/Android.


### CI finale della PR #124 — 7 dicembre 2026

La head `6c8bab2b2d50ed5a4b2ed70187e28b40e1ffb0a1` ha completato la workflow push [#1250](https://github.com/FrancescoCognome/termoose/actions/runs/47812314260) con esito success: repository validator 233 file tracciati (74 Python, 8 shell), router regression 110/110 e TAB worker 225/225. La workflow pull_request non ha prodotto una run separata su questa base; la validazione completa sulla head è stata eseguita dall'evento push. La PR resta draft e non merged.

---

## Refresh live verificato — 9 dicembre 2026

Questa sezione supersede gli snapshot precedenti relativi alle head, alle dipendenze, alle review e alla CI delle PR #43–#46 e delle integrazioni TAB #123–#124. Le sezioni storiche restano conservate come cronologia. I dati seguenti provengono da metadati GitHub, review e workflow runs verificati il 9 dicembre 2026.

### Baseline e catena primaria

- `main` è ancora a `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b`; non è stato modificato.
- Le PR #43–#46 sono tutte aperte, draft, non merged e riportate da GitHub come mergeable.
- Le dipendenze sono SHA-esatte e lineari: #44 parte dalla head #43; #45 dalla head #44; #46 dalla head #45.
- Compare `main...feature/termose-agent-bridge-v1`: 27 ahead / 0 behind.

| PR | Base SHA | Head SHA | Review live | Stato |
|---|---|---|---|---|
| [#43](https://github.com/FrancescoCognome/termoose/pull/43) | `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` | `24c509c0e191836d68222278430c38309555f8ae` | nessuna submission, nessun thread inline | open / draft / mergeable |
| [#44](https://github.com/FrancescoCognome/termoose/pull/44) | `24c509c0e191836d68222278430c38309555f8ae` | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | nessuna submission, nessun thread inline | open / draft / mergeable |
| [#45](https://github.com/FrancescoCognome/termoose/pull/45) | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | `COMMENTED`; finding sul publisher low-level non legato a LocalPolicy/report/base/diff | open / draft / mergeable |
| [#46](https://github.com/FrancescoCognome/termoose/pull/46) | `3aa559f773855de6b66ba4d8aee043c334853cb8` | `26ef3dea3410fdb2c3397f523b0ae70e65202659` | `COMMENTED`; finding su scope caller-supplied e storia multi-commit | open / draft / mergeable |

CI GitHub Actions sulla head esatta di ciascuna PR: #43 pull_request run [#1018](https://github.com/FrancescoCognome/termoose/actions/runs/47470810015) success; #44 [#1019](https://github.com/FrancescoCognome/termoose/actions/runs/47470956998) success; #45 [#1020](https://github.com/FrancescoCognome/termoose/actions/runs/47471086598) success; #46 [#1021](https://github.com/FrancescoCognome/termoose/actions/runs/47471195725) success. Gli esiti si riferiscono agli SHA della tabella, non a head successive o a test locali.

I thread inline risultano assenti su tutte e quattro le PR. Le review `COMMENTED` di #45 e #46 non sono approvazioni e non chiudono i finding. Non è stato eseguito alcun merge o aggiornamento delle basi.

### Mitigazioni e integrazione Git-only

La PR [#123](https://github.com/FrancescoCognome/termoose/pull/123) porta nella linea #43–#46 due mitigazioni circoscritte:

- `git_cli publish` fallisce chiuso prima di aprire il checkout o contattare GitHub;
- `push_task_branch` richiede un singolo commit snapshot con unico parent esattamente uguale alla base approvata, rifiutando storie multi-commit prima del push.

Stato live #123: base #46 head `26ef3dea3410fdb2c3397f523b0ae70e65202659`; head `eb75c9d234194b26fd9c09af8911bc8e8c5b705e`; open, draft, non merged, mergeable; nessuna review submission. GitHub Actions push run [#1248](https://github.com/FrancescoCognome/termoose/actions/runs/47802718288) sullo SHA esatto: success. La ricerca di workflow run `pull_request` per questo SHA non ha restituito run.

La PR [#124](https://github.com/FrancescoCognome/termoose/pull/124) è stacked su #123 e integra selettivamente il percorso Git-only senza importare la storia divergente delle linee successive:

- intake Git bounded e LocalPolicy locale indipendente;
- lifecycle prepare/claim, workspace privata, manifest e controlli statici trusted;
- report bounded/append-only e orchestrazione one-shot fino al publication preflight;
- publisher separato con ricontrolli, singolo snapshot commit e draft PR verificata;
- poll-once e polling foreground bounded;
- recovery esclusivamente read-only;
- adapter Goose presente ma hard-disabled.

Stato live #124: base #123 head `eb75c9d234194b26fd9c09af8911bc8e8c5b705e`; head `1596b929bff19d8b0b77d5df0826775801cafa6c`; open, draft, non merged, mergeable; nessuna review submission. CI sulla head esatta: push run [#1253](https://github.com/FrancescoCognome/termoose/actions/runs/47812721194) e pull_request run [#1254](https://github.com/FrancescoCognome/termoose/actions/runs/47812731282), entrambi success.

### Limiti operativi ancora vincolanti

- `poll-once` è read-only salvo selezione esplicita di un singolo task con `--prepare-task-id`.
- `poll-bounded` è foreground, opt-in, limitato a massimo 10 cicli e 600 secondi, con intervallo, budget, timeout Git e stop file esterno espliciti; non prepara né reclama task e non crea servizi persistenti.
- La PR [#144](https://github.com/FrancescoCognome/termoose/pull/144), stacked sulla #124, aggiunge il controllo del file di stop e del budget a intervalli massimi di un secondo durante l'attesa tra cicli. Head `01d18c6c56571d9dc9f56341cb04e55f983ac384`; CI push [#1608](https://github.com/FrancescoCognome/termoose/actions/runs/48217250922) e pull_request [#1609](https://github.com/FrancescoCognome/termoose/actions/runs/48217254577) success. Un comando Git già in corso resta limitato dal timeout/budget; nessun claim/prepare, Goose o servizio persistente.
- `inspect-recovery` è read-only: non riprende, pulisce, ritenta o prende possesso di claim orfani.
- Il publisher è separato da `run` e richiede `allow_publication: true` nella LocalPolicy locale esterna al checkout; il default è false. I test end-to-end usano remote bare temporaneo e provider PR fake, non dimostrano una pubblicazione live.
- `GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. Il gate di sicurezza Goose è aperto; l'accettazione del rischio same-UID del 3 dicembre vale soltanto per un eventuale test sintetico controllato e non autorizza nuove invocazioni.
- L'isolated bridge Android della PR [#142](https://github.com/FrancescoCognome/termoose/pull/142) è una linea sperimentale separata, non un prerequisito della pipeline Git-only. Head verificata `e8af1886a64cf34fa6f0a3e1770859fa5375e5ed`, base #140 head `16d2df5b5ed8791de8c38bcc85972a1744e94898`, open/draft/non-merged. Sulla head esatta risultano repository validation pull_request run [#1604](https://github.com/FrancescoCognome/termoose/actions/runs/48196386735) success e Android isolated bridge probe run [#105](https://github.com/FrancescoCognome/termoose/actions/runs/48196386839) success; repository validation push run #1603 è cancelled. La CI costruisce/verifica il probe, non dimostra installazione o funzionamento sul dispositivo. La PR documenta il trade-off della permission Termux `RUN_COMMAND`; nessuna installazione o invocazione è autorizzata da questo aggiornamento.

### Stato delle verifiche, autorizzazioni e deployment

- **Codice:** le modifiche sopra sono presenti nelle head delle rispettive PR draft.
- **CI:** soltanto gli esiti e gli SHA esplicitamente riportati sopra sono verificati; non sono test locali.
- **Review:** #43/#44 senza submission; #45/#46 con finding `COMMENTED`; #123/#124 senza submission. CI verde e mergeability non equivalgono a review o approvazione.
- **Autorizzazione:** nessuna autorizzazione runtime Goose/task è derivata da queste PR o dalla CI.
- **Deployment:** nessun merge, push a `main`, installazione APK, modifica Termux/Android o avvio di processi/servizi è stato eseguito.

Prossimo passaggio repository: completare la review tecnica dei finding #45/#46 verificando le mitigazioni #123 e l'integrazione #124 sulla loro head esatta; mantenere tutte le PR draft finché review, CI e autorizzazioni restano distinte.



---

## Addendum — Android isolated bridge device verification (9 dicembre 2026)

La PR draft [#142](https://github.com/FrancescoCognome/termoose/pull/142) ha superato la prima verifica end-to-end del proprio probe su dispositivo. L'utente ha installato il build Android #105 ed eseguito il pulsante di verifica; l'APK ha restituito:

```text
Bridge operativo
UID: 99120
PID: 31153
```

La prova conferma, per il dispositivo testato (Android 16, Termux 0.118.3), il percorso Termux RunCommand → stdin → broadcast same-user → receiver con capability one-shot → bind con application Context → Messenger ping/reply → restituzione di UID/PID del processo dichiarato `android:isolatedProcess=true`. La causa `ReceiverCallNotAllowedException` è quindi risolta nel build testato.

### Interpretazione corretta del risultato

Questa è una verifica del confine di processo Android e del trasporto di un probe metadata-only. **Non** dimostra che il worker TAB sia collegato all'APK, che Goose venga eseguito nel processo isolato, né che il processo Goose nel Termux principale sia confinato da quel processo. L'isolated service attuale restituisce esclusivamente UID, PID e protocol version; non riceve task, non accede al workspace, non ha shell/subprocess e non fornisce rete.

La PR #124 contiene il worker Git-only e l'adapter Goose separato, ma non contiene ancora un client/protocollo che colleghi il worker al companion APK. Il test su dispositivo non modifica lo stato dei gate: `GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False`. Nessun task è stato dispatchato o eseguito.

### Prossimo lavoro repository-side

Prima di qualunque invocazione Goose, la tranche di integrazione TAB/Android dovrà definire e testare un protocollo ristretto che:

1. esponga soltanto operazioni nominate e allowlisted (inizialmente status/diagnostica read-only), mai comandi shell o payload arbitrari;
2. autentichi ogni richiesta e leghi risposta, nonce e versione del protocollo alla singola richiesta;
3. applichi limiti espliciti a dimensione, timeout, output e numero di richieste;
4. mantenga il worker Git-only eseguibile senza Android e senza APK, con adapter opzionale e test mock;
5. non avvii polling, task code, Goose o pubblicazione in background;
6. registri gli esiti in report bounded senza token, segreti o output grezzo;
7. mantenga distinti probe Android, invocazione Goose e task execution gate.

La verifica device #105 costituisce una precondizione tecnica superata per progettare questa integrazione, non un'autorizzazione ad abilitarla sul dispositivo. Qualunque installazione/aggiornamento runtime, nuovo probe device, invocazione Goose o task reale resta soggetto al rispettivo consenso esplicito.


---

## Refresh live verificato — 10 dicembre 2026

Questa sezione supersede il refresh del 9 dicembre per head, dipendenze, CI e stato operativo. Gli snapshot precedenti restano conservati come cronologia; nessuna conclusione storica viene riutilizzata senza nuova verifica.

### Baseline e catena primaria #43 → #46

- `main` è a `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` e non è stato modificato.
- Le quattro PR sono open/draft/non-merged e GitHub le riporta mergeable. Le basi sono SHA-esatte e lineari.

| PR | Base SHA | Head SHA | CI head esatta | Review |
|---|---|---|---|---|
| [#43](https://github.com/FrancescoCognome/termoose/pull/43) | `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` | `24c509c0e191836d68222278430c38309555f8ae` | #1018 success | nessuna submission |
| [#44](https://github.com/FrancescoCognome/termoose/pull/44) | `24c509c0e191836d68222278430c38309555f8ae` | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | #1019 success | nessuna submission |
| [#45](https://github.com/FrancescoCognome/termoose/pull/45) | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | #1020 success | finding `COMMENTED` |
| [#46](https://github.com/FrancescoCognome/termoose/pull/46) | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | `26ef3dea3410fdb2c3397f523b0ae70e65202659` | #1021 success | finding `COMMENTED` |

I finding #45/#46 restano aperti: le mitigazioni successive non sono approvazioni retroattive. #45 riguarda il vecchio publisher non legato a LocalPolicy/report; #46 riguarda scope caller-supplied e storia multi-commit. Non risultano review submission formali o thread inline su #43–#46.

### Mitigazioni e orchestratore Git-only

- [PR #123](https://github.com/FrancescoCognome/termoose/pull/123): base #46 head `26ef3dea3410fdb2c3397f523b0ae70e65202659`, head `eb75c9d234194b26fd9c09af8911bc8e8c5b705e`; open/draft/non-merged/mergeable; push CI #1248 success. Disabilita il legacy `git_cli publish` prima di checkout/rete e vincola il push low-level a un singolo snapshot commit direttamente parentato alla base approvata.
- [PR #124](https://github.com/FrancescoCognome/termoose/pull/124): base #123 head `eb75c9d234194b26fd9c09af8911bc8e8c5b705e`, head `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`; open/draft/non-merged/mergeable; push CI [#1624](https://github.com/FrancescoCognome/termoose/actions/runs/48269883358) e pull_request CI [#1625](https://github.com/FrancescoCognome/termoose/actions/runs/48269895571) success sulla SHA esatta. Validator 233 file (74 Python, 8 shell), router 110/110 e TAB worker 225/225.
- #124 integra intake Git bounded, LocalPolicy locale indipendente, prepare/claim esplicito, workspace privata, static checks trusted, report bounded, pipeline one-shot fino al publication preflight, publisher separato, polling opt-in e recovery read-only. `run` non esegue task code; `publish` è separato e richiede `allow_publication=true` nella policy locale (default false).
- [PR #147](https://github.com/FrancescoCognome/termoose/pull/147), sibling draft stacked su #124: head `a4ff83dd930efb4cc71e1adb45e5d5944f696c11`, base `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`; push CI [#1823](https://github.com/FrancescoCognome/termoose/actions/runs/48454508781) e pull_request CI [#1824](https://github.com/FrancescoCognome/termoose/actions/runs/48454583888) success sulla SHA esatta. Validator 233 file, router 110/110, TAB worker 229/229. Aggiunge test sintetici per base-ref drift, revoca LocalPolicy dopo branch push, read-back push incerto e risposta PR incerta; gli esiti ambigui sono registrati e non ritentati automaticamente. Usa bare remote temporaneo e provider fake.

### Polling, recovery e bridge Android

- [PR #144](https://github.com/FrancescoCognome/termoose/pull/144), head `a13a0ac52c1d2d73c108d8273fdd481515152ce8`, base #124 head `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`: push CI [#1827](https://github.com/FrancescoCognome/termoose/actions/runs/48455168441) e pull_request CI [#1828](https://github.com/FrancescoCognome/termoose/actions/runs/48455173330) success; validator 233 file, router 110/110, TAB worker 227/227. Aggiunge stop reattivo durante l'attesa: file STOP e budget sono ricontrollati a intervalli massimi di un secondo. `poll-bounded` resta foreground, opt-in, massimo 10 cicli/600 secondi, senza claim/prepare e senza servizio persistente.
- `inspect-recovery` resta read-only: non riprende, pulisce, ritenta o prende possesso di claim orfani.
- [PR #146](https://github.com/FrancescoCognome/termoose/pull/146), head `b5e7f7474819a1dcfb87c334fd219cd4aaf6cd24`, base #124 head `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`, open/draft/non-merged/mergeable; pull_request CI [#1822](https://github.com/FrancescoCognome/termoose/actions/runs/48445824736) success. Il bridge Android espone operazioni read-only nominate e limiti di protocollo; il transport è foreground e fixed-purpose. La stessa PR contiene anche ulteriore codice di adapter Goose/MCP, ma resta non autorizzato e hard-disabled: la CI ha eseguito test offline/mock, non ha invocato Goose né il trasporto sul dispositivo, e non è stato installato o avviato nulla su Termux/Android.

### Gate, review, autorizzazione e deployment

- `docs/TAB_GOOSE_SECURITY_GATE.md` resta **non superato**. `GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi.
- La CI verde prova soltanto i test della head indicata; non costituisce review, autorizzazione runtime, isolamento OS o deployment.
- Nessuna invocazione Goose, nessuna esecuzione di task remoti, nessun takeover automatico, nessun merge/auto-merge, nessun push a `main`, nessuna installazione o modifica runtime Termux/Android è stata eseguita in questo aggiornamento.
- Il rischio same-UID resta: prompt, directory, branch e PRoot non sono sandbox. Il protocollo MCP è un limite applicativo di strumenti, non isolamento kernel.

---

## Refresh live verificato — 11 dicembre 2026

Questo addendum supersede il refresh del 10 dicembre per riferimenti GitHub, CI, review e stato del Read-Only Auditor. Gli snapshot precedenti restano cronologia; nessuna conclusione viene estesa a SHA differenti.

### Baseline e catena primaria #43 → #46

- `main` è ancora a `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b`.
- Tutte le PR #43–#46 risultano open/draft/non-merged e GitHub le riporta mergeable.
- I confronti sono stati ricalcolati sui commit esatti:

| PR | Base SHA | Head SHA | Confronto base → head | CI pull_request | Review live |
|---|---|---|---:|---|---|
| [#43](https://github.com/FrancescoCognome/termoose/pull/43) | `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` | `24c509c0e191836d68222278430c38309555f8ae` | 27 / 0 | [#1018](https://github.com/FrancescoCognome/termoose/actions/runs/47470810015) success | nessuna submission |
| [#44](https://github.com/FrancescoCognome/termoose/pull/44) | `24c509c0e191836d68222278430c38309555f8ae` | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | 20 / 0 | [#1019](https://github.com/FrancescoCognome/termoose/actions/runs/47470956998) success | nessuna submission |
| [#45](https://github.com/FrancescoCognome/termoose/pull/45) | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | 36 / 0 | [#1020](https://github.com/FrancescoCognome/termoose/actions/runs/47471086598) success | `COMMENTED` |
| [#46](https://github.com/FrancescoCognome/termoose/pull/46) | `3aa559f773855de6b66ba4d8aee043c334853cb8` | `26ef3dea3410fdb2c3397f523b0ae70e65202659` | 60 / 0 | [#1021](https://github.com/FrancescoCognome/termoose/actions/runs/47471195725) success | `COMMENTED` |

I thread inline sono assenti su tutte e quattro le PR. I finding `COMMENTED` di #45 e #46 restano aperti: non sono approvazioni e non vengono chiusi retroattivamente dalle mitigazioni successive.

### Mitigazioni e orchestratore Git-only

- [PR #123](https://github.com/FrancescoCognome/termoose/pull/123): base #46 alla SHA `26ef3dea3410fdb2c3397f523b0ae70e65202659`; head `eb75c9d234194b26fd9c09af8911bc8e8c5b705e`; open/draft/non-merged. Push CI [#1248](https://github.com/FrancescoCognome/termoose/actions/runs/47802718288) success sulla head esatta; nessuna run `pull_request` trovata per questa SHA. Disabilita il legacy `git_cli publish` prima dell'accesso al checkout/rete e richiede un singolo snapshot commit direttamente parentato alla base approvata.
- [PR #124](https://github.com/FrancescoCognome/termoose/pull/124): base #123 alla SHA `eb75c9d234194b26fd9c09af8911bc8e8c5b705e`; head `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`; open/draft/non-merged. Push [#1624](https://github.com/FrancescoCognome/termoose/actions/runs/48269883358) e pull_request [#1625](https://github.com/FrancescoCognome/termoose/actions/runs/48269895571) success sulla head esatta.
- La head #124 integra intake Git bounded, LocalPolicy esterna e indipendente, prepare/claim esplicito, workspace privata, static checks trusted, report bounded, orchestrazione one-shot, publication preflight e publisher separato. Il polling resta opt-in/foreground; recovery resta read-only; Goose non viene eseguito dal percorso Git-only.
- [PR #144](https://github.com/FrancescoCognome/termoose/pull/144), head `a13a0ac52c1d2d73c108d8273fdd481515152ce8`, base #124 alla SHA `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`: push [#1827](https://github.com/FrancescoCognome/termoose/actions/runs/48455168441) e pull_request [#1828](https://github.com/FrancescoCognome/termoose/actions/runs/48455173330) success.
- [PR #147](https://github.com/FrancescoCognome/termoose/pull/147), head `a4ff83dd930efb4cc71e1adb45e5d5944f696c11`, base #124 alla SHA `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`: push [#1823](https://github.com/FrancescoCognome/termoose/actions/runs/48454508781) e pull_request [#1824](https://github.com/FrancescoCognome/termoose/actions/runs/48454583888) success. I test sintetici coprono base-ref drift, revoca LocalPolicy, push/read-back incerto e creazione PR incerta; nessun retry automatico.

### Read-Only Auditor — stack separato #146 → #148

- [PR #148](https://github.com/FrancescoCognome/termoose/pull/148) è open/draft/non-merged, base #146 `feat/tab-android-readonly-protocol-20261209` alla SHA `b5e7f7474819a1dcfb87c334fd219cd4aaf6cd24`, head `f5012f3e5441f137571bc480d9b09aea03376663`. Non ha review submission.
- Sulla head esatta sono riuscite entrambe le workflow: push [#1978](https://github.com/FrancescoCognome/termoose/actions/runs/48675798290) e pull_request [#1979](https://github.com/FrancescoCognome/termoose/actions/runs/48675804665).
- Il modulo auditor è separato dal lifecycle task, usa Git read-only con argv fissi, inventario no-follow e report su stdout. Non esegue codice del repository, Goose, claim, task, polling o pubblicazione.
- Il report redatto R3.3 del repository (`1803d33030ab40a289a4398d8312f494`) documenta 237 file, 54 directory, 1.832.660 byte e 134 candidati high-entropy su 96 righe; un gzip è stato analizzato in memoria e nessun file binario è stato saltato. `secret-scan` è **failed** e lo stato complessivo è `findings`, non `passed`. I valori non sono inclusi; i candidati ambigui, in particolare nel campo `notes` del manifest, non sono tutti semanticamente chiusi. Nessuna allowlist o soppressione generale è stata aggiunta.
- Il report R3.3 e il corpo della PR #148 registrano l'uso del bundle installato `2026.12.10-r3.3` sul dispositivo. La precedente nota roadmap che lo descriveva come non installato è quindi superseduta da questa evidenza documentale. Questo run non ha interrogato Termux né verificato lo stato dispositivo corrente; il dato resta una registrazione storica del repository, non una nuova verifica live.
- Il tool di installazione presente nella PR #148 non è stato eseguito in questo run. Nessuna installazione, attivazione, modifica o avvio di processi/servizi su Termux/Android è stato effettuato.

### Gate, review, autorizzazione e deployment

- `GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi.
- Il superamento CI dell'auditor non risolve il secret scan e non prova isolamento OS, autorizzazione runtime o deployment.
- Nessun task remoto, claim, takeover, Goose, bridge invocation, merge, auto-merge, approvazione PR o push su `main` è stato eseguito.
- Il rischio same-UID resta esplicito: prompt, directory, branch e PRoot non sono sandbox.

**Prossimo passaggio:** review tecnica umana dei finding #45/#46 e dei downstream #123/#124; mantenere il gate Goose chiuso finché secret-scan e requisiti di isolamento/autorizzazione non siano risolti separatamente.


### Final head Read-Only Auditor — 11 dicembre 2026

Questo aggiornamento supersede i riferimenti precedenti alla head `f5012f3e5441f137571bc480d9b09aea03376663` della PR #148.

- [PR #148](https://github.com/FrancescoCognome/termoose/pull/148): base #146 `b5e7f7474819a1dcfb87c334fd219cd4aaf6cd24`; head finale `a46dfc29f9732a12331e7d6520cec93e36cbd66f`; compare 145 ahead / 0 behind; open/draft/non-merged/mergeable; nessuna review submission.
- Push CI [#1985](https://github.com/FrancescoCognome/termoose/actions/runs/48698907696) e pull_request CI [#1986](https://github.com/FrancescoCognome/termoose/actions/runs/48698912203): success sulla SHA finale. Validator, router regression e TAB worker suite hanno completato tutti gli step.
- La roadmap R3.3 ora supersede esplicitamente la precedente fotografia "preflight non installato" con il report redatto del bundle r3.3; lo stato dell'audit resta `findings`, non clean.
- Il README root nella branch #148 non contiene più il link TAB duplicato. Il patch check sui file aggiornati della PR #148 e sulla readiness non ha trovato whitespace finale aggiunto né marker di conflitto.
- Queste evidenze sono repository/CI. Nessun comando, installazione, aggiornamento o processo Termux/Android è stato eseguito in questo run; nessun valore candidato è stato letto o copiato.



---

## Refresh live verificato — 12 dicembre 2026

Questa sezione supersede il refresh dell'11 dicembre per riferimenti GitHub, confronti, CI e stato delle tranche TAB qui elencate. Gli snapshot precedenti restano cronologia e non sono usati come stato corrente. La verifica riguarda il repository remoto; non descrive il runtime del dispositivo.

### Baseline e catena primaria #43 → #46

- `main` resta a `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b`.
- Le PR #43, #44, #45 e #46 sono open, draft, non merged e riportate mergeable.
- I confronti sono stati ricalcolati sulle basi/head esatte; tutte le basi successive coincidono con la head della PR precedente.

| PR | Base SHA | Head SHA | Compare base → head | CI pull_request | Review |
|---|---|---|---:|---|---|
| [#43](https://github.com/FrancescoCognome/termoose/pull/43) | `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` | `24c509c0e191836d68222278430c38309555f8ae` | 27 / 0 | #1018 success | nessuna submission |
| [#44](https://github.com/FrancescoCognome/termoose/pull/44) | `24c509c0e191836d68222278430c38309555f8ae` | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | 20 / 0 | #1019 success | nessuna submission |
| [#45](https://github.com/FrancescoCognome/termoose/pull/45) | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | 36 / 0 | #1020 success | COMMENTED |
| [#46](https://github.com/FrancescoCognome/termoose/pull/46) | `3aa559f773855de6b66ba4d8aee043c334853cb8` | `26ef3dea3410fdb2c3397f523b0ae70e65202659` | 60 / 0 | #1021 success | COMMENTED |

Le review submission #45/#46 restano commenti, non approvazioni. I thread inline sono assenti su entrambe. Il finding #45 riguarda il vecchio comando di pubblicazione non vincolato a policy/report; #46 riguarda scope caller-supplied e storia multi-commit. I finding non sono chiusi retroattivamente dai successori o dalla CI.

### Mitigazioni e orchestratore Git-only

- [PR #123](https://github.com/FrancescoCognome/termoose/pull/123): head `eb75c9d234194b26fd9c09af8911bc8e8c5b705e`, base #46 alla head `26ef3dea3410fdb2c3397f523b0ae70e65202659`; open/draft/non-merged. Push CI #1248 success sulla head esatta. Disabilita il comando legacy `git_cli publish` prima dell'apertura del checkout o dell'accesso alla rete e richiede un singolo snapshot commit direttamente parentato alla base approvata.
- [PR #124](https://github.com/FrancescoCognome/termoose/pull/124): head `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`, base #123 alla head `eb75c9d234194b26fd9c09af8911bc8e8c5b705e`; open/draft/non-merged. Push CI #1624 e pull_request CI #1625 success sulla head esatta. Integra intake Git bounded, LocalPolicy locale indipendente, prepare/claim esplicito, workspace privata, static checks trusted, report bounded, pipeline one-shot, publisher separato, polling opt-in e recovery read-only. `run` non esegue task code; `publish` resta separato e richiede grant locale esplicito, falso per default.
- [PR #144](https://github.com/FrancescoCognome/termoose/pull/144): head `a13a0ac52c1d2d73c108d8273fdd481515152ce8`, base #124 alla head `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`, compare 6/0; push #1827 e pull_request #1828 success. Il polling bounded resta foreground, opt-in, massimo 10 cicli/600 secondi; file STOP e budget sono ricontrollati durante l'attesa. Nessun servizio persistente, claim o prepare automatico.
- [PR #147](https://github.com/FrancescoCognome/termoose/pull/147): head finale `e9a7b02db96278e70509bef0c7cfb7de9059afae`, base #124 alla head `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`, compare 5/0; open/draft/non-merged. Push #2441 e pull_request #2442 success sulla head esatta; validator e router regression superati, TAB worker 230/230. Oltre ai test publisher per base drift, revoca LocalPolicy ed esiti incerti senza retry, la tranche apre `.git`, `tab-state` e la receipt di recovery tramite directory descriptor verificati e `O_NOFOLLOW` su ogni componente. Il test `test_state_directory_symlink_swap_is_rejected_without_following_target` simula la sostituzione della directory con un symlink tra l'ispezione e l'apertura; l'esito resta invalid/manual-review e non segue il target. Un head intermedio `df24bb08a5c46bea0c780e812064c748dde51b5d` aveva fallito una sola asserzione del test harness perché il mock di `os.open` alterava anche `os.supports_dir_fd`; il test è stato corretto e le due run finali sulla head `e9a7...` sono verdi. Nessun takeover o retry è stato aggiunto.
- [PR #148](https://github.com/FrancescoCognome/termoose/pull/148): head `ad1e32fe74ad1237157747fdf6b34019526453b6`, base #146 alla head `b5e7f7474819a1dcfb87c334fd219cd4aaf6cd24`, compare 383/0; open/draft/non-merged. Push #2433 e pull_request #2434 success sulla head esatta. La tranche auditor/verifier e il report publisher sono codice repository-side; l'opt-in `--publish-report` non è stato invocato in questa verifica. La decisione R4 registrata nella descrizione accetta il rischio residuo per il set revisionato, **non** dichiara il secret scan clean; R5 report persistence è implementazione repository-side, mentre installazione/attivazione device resta separata e non autorizzata da questo refresh.

### Review, autorizzazione e deployment

- Le mitigazioni #123/#124 e i test #147 sono disponibili ai reviewer, ma non chiudono da sole i finding storici #45/#46.
- `docs/TAB_GOOSE_SECURITY_GATE.md` resta aperto: `GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False`.
- Nessuna invocazione Goose, esecuzione di task remoto, claim, takeover, pubblicazione task, merge/auto-merge, approvazione PR, push a `main`, installazione/aggiornamento/avvio Termux o modifica Android è stata eseguita da questo refresh.
- La CI certifica soltanto le head e gli eventi indicati; non equivale a review, autorizzazione runtime, isolamento OS o deployment. Prompt, cwd, directory dedicate e PRoot non sono sandbox.

### Indici e manifest

La tranche #147 modifica file già registrati nel manifest (`recovery.py`, `test_recovery.py`) e aggiorna la guida worker. Non è stato aggiunto un nuovo documento; `docs/README.md` e `docs/manifest.json` non richiedono una nuova voce. La readiness è stata aggiornata su questa branch draft; la nuova head documentale deve superare la propria CI prima di essere considerata validata.


### Correzione finale — PR #147 dopo l'integrazione CLI recovery E2E (12 dicembre 2026)

Questa correzione supersede esclusivamente i riferimenti #147 nel refresh live immediatamente precedente; gli altri riferimenti restano invariati.

- PR [#147](https://github.com/FrancescoCognome/termoose/pull/147), base #124 `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`, head finale `57ae09c15763196a324cdb76ff6a1380829e207c`.
- Compare base → head: 6 ahead / 0 behind.
- Push CI [#2445](https://github.com/FrancescoCognome/termoose/actions/runs/48918992416) e pull_request CI [#2446](https://github.com/FrancescoCognome/termoose/actions/runs/48919000702): entrambi SUCCESS sulla head esatta.
- Validator: 233 file tracciati (74 Python, 8 shell); router 110/110; TAB worker 231/231.
- Il test aggiuntivo `test_cli_inspect_recovery_is_read_only_against_real_bare_remote` invoca la CLI contro un bare remote temporaneo con claim remoto senza receipt locale. Verifica exit code 1/manual review, assenza di `.git/tab-state` e `FETCH_HEAD`, e invariabilità dei ref locali/remoti e del working tree.
- PR #147 resta open/draft/non-merged. Nessun claim reale, takeover, retry, Goose, task remoto o pubblicazione GitHub è stato eseguito.


---

## Refresh live verificato — 13 dicembre 2026

Questo addendum supersede i riferimenti precedenti alle head e alle verifiche TAB qui elencate. Gli snapshot storici restano conservati. La verifica riguarda GitHub e le tree repository; non costituisce una nuova verifica Termux.

### Catena primaria #43 → #46

- `main` resta a `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b`.
- Tutte le PR #43–#46 sono open/draft/non-merged e GitHub le riporta mergeable.
- Confronti live: #43 `27/0`, #44 `20/0`, #45 `36/0`, #46 `60/0`; ciascuna base coincide con la head della PR precedente.
- CI pull_request sulle head correnti: #1018, #1019, #1020 e #1021, tutte success.
- Review: #43/#44 senza submission; #45/#46 `COMMENTED`, senza thread inline. I finding restano aperti e non sono approvazioni.

Le mitigazioni restano separate:
- #123 head `eb75c9d234194b26fd9c09af8911bc8e8c5b705e`, push CI #1248 success; publisher legacy disabilitato e guard single-snapshot.
- #124 head `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`, push #1624 e pull_request #1625 success; orchestratore Git-only, LocalPolicy locale indipendente, claim esplicito, controlli trusted, report e publisher separato. Goose non è eseguito.

### Recovery supervisionato — PR #147

- Base #124: `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`.
- Head corrente: `27757a3fd5716157f714ae043437e638735ce0d1`; compare base → head: 9 ahead / 0 behind.
- `inspect_claim_recovery()` effettua due osservazioni consecutive read-only del ref remoto. Se differiscono, classifica `remote-claim-changed-during-inspection`, segnala revisione manuale e non restituisce un commit remoto stabile.
- Aggiunti `test_remote_claim_ref_change_between_observations_requires_manual_review` e `test_two_concurrent_recovery_inspections_remain_read_only`. Il test no-claim verifica ora entrambe le letture.
- La documentazione chiarisce che il doppio read rileva una variazione osservata tra le due letture, ma non è uno snapshot atomico né un lock remoto.

**CI sulla head corrente non verificata:** push run [#2552](https://github.com/FrancescoCognome/termoose/actions/runs/49058255580) e pull_request run [#2553](https://github.com/FrancescoCognome/termoose/actions/runs/49058259268) risultano `failure`, anche dopo un rerun. I record GitHub espongono il job `Static validation` con `runner_id=0` e zero step; il recupero dei log restituisce 404. Non è quindi disponibile un esito del validator o dei test e non si può attribuire la failure al codice. La precedente head #147 `57ae09c15763196a324cdb76ff6a1380829e207c` aveva CI #2445/#2446 success, ma tali run non verificano questa head. Nessun test locale o Termux è dichiarato.

### PR #148 — PR verifier / auditor

- Base #146: `b5e7f7474819a1dcfb87c334fd219cd4aaf6cd24`.
- Head corrente: `e4935bfa7121cc1547b934e3747d17372096d4f9`; compare base → head: 440 ahead / 0 behind.
- Push #2547 e pull_request #2548 risultano failure; i job non hanno runner assegnato (`runner_id=0`), zero step e log non disponibili (404). Non si dichiara CI verde né si inferisce un difetto del codice dal solo esito.
- La PR resta draft e non merged. Il nuovo flusso PR-driven resta distinto dal vecchio `poll-once` task-inbox; il codice dei worktree PR non è una sandbox OS e l'esecuzione di profili test resta esplicita e disabilitata per default.
- R3.5.3 resta repository-side secondo la descrizione PR; non viene dichiarata installazione/attivazione su Termux in questo aggiornamento.

### Gate e limiti

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano chiusi. Nessun Goose, task remoto, claim/takeover, publisher live, PAT, installazione, modifica o avvio di processi/servizi Termux/Android, merge, approvazione o push su `main` è stato eseguito.

Il prossimo lavoro repository resta il completamento dei test di recovery senza takeover e il consolidamento della review #45/#46. Le nuove CI devono essere ripetute soltanto quando il runner Actions è nuovamente disponibile; nel frattempo non si attribuiscono esiti di test non osservati.
