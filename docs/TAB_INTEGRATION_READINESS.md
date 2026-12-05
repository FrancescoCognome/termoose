# TAB — stato d'integrazione e prossime azioni

**Snapshot:** 28 novembre 2026.  
**Stato:** collegamento GitHub da Termux verificato; TAB non ancora installato o operativo su Termux; Goose non invocato dal worker.  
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

## Refresh live sincronizzazione TAB — 5 dicembre 2026

Questa verifica supersede la tabella del 4 dicembre per la catena iniziale e registra il primo successore riallineato.

| PR | Head verificata | Base verificata | Compare | CI sulla head indicata |
|---|---|---|---:|---|
| #43 | `24c509c0e191836d68222278430c38309555f8ae` | main `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` | 27 / 0 | #1017 push + #1018 pull_request success |
| #44 | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | #43 `24c509c0e191836d68222278430c38309555f8ae` | 20 / 0 | #1019 pull_request success |
| #45 | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | #44 `2fd60ce651fb18a9993b04d8aee043c334853cb8` | 36 / 0 | #1020 pull_request success |
| #46 | `26ef3dea3410fdb2c3397f523b0ae70e65202659` | #45 `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | 60 / 0 | #1021 pull_request success |
| #48 | sync merge commit `27c6c076fd8d71b0bac6e0add651e9e7e3a7d202` | #46 `26ef3dea3410fdb2c3397f523b0ae70e65202659` | 64 / 0 | #1024 push + #1025 pull_request success |

Le PR #43–#46 restano open/draft/non-merged/mergeable. #45 e #46 mantengono le review COMMENTED già documentate; nessuna review è stata approvata. PR #48 è open/draft/non-merged/mergeable e non ha review submission. Tutti i riallineamenti sono merge commit con vecchia head come primo parent e base aggiornata come secondo parent; nessun force-push, retarget, merge PR o aggiornamento di main.

### Prossimo blocco downstream

PR #49 (head `ce0e88604871ff2e320fcadd9d45a2fc16ab9ac2`) è ora **diverged: 21 ahead / 16 behind** rispetto alla nuova head di #48. PR #50 è 9 ahead / 0 behind rispetto alla head corrente di #49, ma eredita la stack da riallineare. Il prossimo intervento è quindi sincronizzare #49 con #48, verificare sovrapposizioni e CI, poi proseguire in ordine. Non considerare ancora consolidate le PR #49–#111.

Questa verifica è repository-side. Nessuna invocazione Goose, task remoto, modifica Termux/Android o deployment; il gate Goose resta aperto.

## Refresh live TAB stack fino a V1-G — 5 dicembre 2026

Questa sezione supersede il precedente stato che indicava #49 come diverged e registra il riallineamento V1-G.

| PR | Head verificata | Base verificata | Compare | CI sulla head indicata |
|---|---|---|---:|---|
| #43 | `24c509c0e191836d68222278430c38309555f8ae` | main `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` | 27 / 0 | #1017 push + #1018 pull_request success |
| #44 | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | #43 `24c509c0e191836d68222278430c38309555f8ae` | 20 / 0 | #1019 pull_request success |
| #45 | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | #44 `2fd60ce651fb18a9993b04d8aee043c334853cb8` | 36 / 0 | #1020 pull_request success |
| #46 | `26ef3dea3410fdb2c3397f523b0ae70e65202659` | #45 `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | 60 / 0 | #1021 pull_request success |
| #48 | `4c96ed7a18e44446bbf98a0e5a76574959805fb2` | #46 `26ef3dea3410fdb2c3397f523b0ae70e65202659` | 64 / 0 | #1026 push + #1027 pull_request success |
| #49 | `edc2b128649a4de7d28c4aeb62978d4dc8e31747` | #48 `4c96ed7a18e44446bbf98a0e5a76574959805fb2` | 22 / 0 | #1028 push + #1029 pull_request success |
| #50 | `ad243ccc3052b2fdfea3f76ac83a3ed8e9559d54` | #49 `edc2b128649a4de7d28c4aeb62978d4dc8e31747` | 10 / 0 | #1030 push + #1031 pull_request success |

Le PR elencate restano open/draft/non-merged/mergeable. #43/#44/#48/#49/#50 non hanno review submission; #45/#46 mantengono i finding COMMENTED già documentati. main è invariato. I riallineamenti sono merge commit non-forzati con la vecchia head come primo parent e la nuova base come secondo parent; nessun retarget, merge PR o force-push.

### Prossimo blocco: V1-H workspace

PR #51 (head `0a0c5ab15bc95228b76bca6756cb5c23f6cfd402`) è **diverged: 20 ahead / 19 behind** rispetto alla nuova head di #50 `ad243ccc3052b2fdfea3f76ac83a3ed8e9559d54`. La CI storica #344/#345 appartiene alla vecchia head e non valida il riallineamento. Il prossimo intervento è sincronizzare #51 con #50, fondere in modo esplicito i due path sovrapposti (readiness e manifest), quindi eseguire CI sulla nuova head.

Nessuna invocazione Goose, nessun task remoto, nessuna modifica Termux/Android o deployment; il gate Goose resta aperto.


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

## Refresh live TAB stack fino a V1-H — 5 dicembre 2026

Questa sezione supersede lo stato precedente di #51, che riportava la head pre-riallineamento e le run #344/#345.

| PR | Head verificata | Base verificata | Compare | CI sulla head indicata |
|---|---|---|---:|---|
| #43 | `24c509c0e191836d68222278430c38309555f8ae` | main `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` | 27 / 0 | #1017 push + #1018 pull_request success |
| #44 | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | #43 `24c509c0e191836d68222278430c38309555f8ae` | 20 / 0 | #1019 pull_request success |
| #45 | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | #44 `2fd60ce651fb18a9993b04d8aee043c334853cb8` | 36 / 0 | #1020 pull_request success |
| #46 | `26ef3dea3410fdb2c3397f523b0ae70e65202659` | #45 `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | 60 / 0 | #1021 pull_request success |
| #48 | `4c96ed7a18e44446bbf98a0e5a76574959805fb2` | #46 `26ef3dea3410fdb2c3397f523b0ae70e65202659` | 64 / 0 | #1026 push + #1027 pull_request success |
| #49 | `edc2b128649a4de7d28c4aeb62978d4dc8e31747` | #48 `4c96ed7a18e44446bbf98a0e5a76574959805fb2` | 22 / 0 | #1028 push + #1029 pull_request success |
| #50 | `230697c1e7e5b48367a2afcbb41a50ced0279098` | #49 `edc2b128649a4de7d28c4aeb62978d4dc8e31747` | 10 / 0 | #1032 push + #1033 pull_request success |
| #51 | sync merge commit `a777fcac351cf134edd1d308441c080376bb77eb` | #50 `230697c1e7e5b48367a2afcbb41a50ced0279098` | 21 / 0 | #1034 push + #1035 pull_request success |

Le PR #43–#51 restano open/draft/non-merged/mergeable. #43/#44/#48/#49/#50/#51 non hanno review submission; #45/#46 mantengono i finding COMMENTED già documentati. main è invariato. Ogni riallineamento ha conservato la vecchia head come primo parent e la nuova base come secondo parent; nessun force-push, retarget, merge PR o aggiornamento di main.

### Prossimo blocco: V1-I workspace manifest

PR #52 (head `d47d1469ec57881a93c1a2c71f6c4b34b71200be`) è **diverged: 13 ahead / 21 behind** rispetto alla nuova head di #51 `a777fcac351cf134edd1d308441c080376bb77eb`. Le verifiche CI storiche sulla vecchia base non validano il riallineamento. Il prossimo intervento è sincronizzare #52, verificando esplicitamente le sovrapposizioni su readiness e manifest, poi CI sulla nuova head.

Le PR successive, incluse le tranche orchestrator e il profilo Goose, sono ancora a valle di #52 e non vanno considerate riallineate finché la propagazione sequenziale non è completata.


---

## Addendum — V1-I manifest e rilevamento diff workspace (29 novembre 2026)

V1-I estende la snapshot V1-H con:
- sidecar JSON privato e append-only per workspace, contenente task ID, commit base/source, path, SHA-256, dimensione e bit eseguibile di ogni blob;
- digest SHA-256 del manifest incluso nella WorkspaceReceipt;
- `inspect_workspace_changes`, che valida il digest e restituisce added/modified/deleted con ordinamento deterministico;
- rifiuto di symlink, hardlink, file speciali, path non validi, ownership/perms non privati e limiti superati;
- test per diff, integrità manifest, symlink e hardlink.

La funzione è read-only e non esegue file. Il digest è un controllo d'integrità rispetto al receipt fidato, non un confine contro un processo ostile con lo stesso UID. Non è collegata al lifecycle, non effettua check statici, commit, push o pubblicazione. Cleanup supervisionato e gate OS restano aperti.

## Refresh live TAB stack fino a V1-I — 5 dicembre 2026

Questa verifica supersede il precedente stato che indicava #52 come diverged e registra il riallineamento V1-I.

| PR | Head verificata | Base verificata | Compare | CI sulla head indicata |
|---|---|---|---:|---|
| #43 | `24c509c0e191836d68222278430c38309555f8ae` | main `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` | 27 / 0 | #1017 push + #1018 pull_request success |
| #44 | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | #43 `24c509c0e191836d68222278430c38309555f8ae` | 20 / 0 | #1019 pull_request success |
| #45 | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | #44 `2fd60ce651fb18a9993b04d8aee043c334853cb8` | 36 / 0 | #1020 pull_request success |
| #46 | `26ef3dea3410fdb2c3397f523b0ae70e65202659` | #45 `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | 60 / 0 | #1021 pull_request success |
| #48 | `4c96ed7a18e44446bbf98a0e5a76574959805fb2` | #46 `26ef3dea3410fdb2c3397f523b0ae70e65202659` | 64 / 0 | #1026 push + #1027 pull_request success |
| #49 | `edc2b128649a4de7d28c4aeb62978d4dc8e31747` | #48 `4c96ed7a18e44446bbf98a0e5a76574959805fb2` | 22 / 0 | #1028 push + #1029 pull_request success |
| #50 | `230697c1e7e5b48367a2afcbb41a50ced0279098` | #49 `edc2b128649a4de7d28c4aeb62978d4dc8e31747` | 10 / 0 | #1032 push + #1033 pull_request success |
| #51 | `8921f3d272ecdd4a60dbdfca3f1d9f4f355f4f4e` | #50 `230697c1e7e5b48367a2afcbb41a50ced0279098` | 21 / 0 | #1036 push + #1037 pull_request success |
| #52 | `1a959135b1618fccf736fdf67896bb0e82a97758` | #51 `8921f3d272ecdd4a60dbdfca3f1d9f4f355f4f4e` | 14 / 0 | #1038 push + #1039 pull_request success |

Le PR #43–#52 restano open/draft/non-merged/mergeable. #43/#44/#48/#49/#50/#51/#52 non hanno review submission; #45/#46 mantengono i finding COMMENTED. main è invariato. I riallineamenti sono merge commit non-forzati con la vecchia head come primo parent e la nuova base come secondo parent; nessun retarget, merge PR o force-push.

### Prossimo blocco: V1-J static checks

PR #53 (head `86184c4638bda67ec513eece0aac300dfdc8787e`) è **diverged: 26 ahead / 23 behind** rispetto alla nuova head di #52 `1a959135b1618fccf736fdf67896bb0e82a97758`. La CI storica sulla base precedente non valida il riallineamento. Il prossimo intervento è sincronizzare #53, controllare le sovrapposizioni e verificare la nuova head con CI.

Nessuna invocazione Goose, nessun task remoto, nessuna modifica Termux/Android o deployment; il gate Goose resta aperto.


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

## Refresh live TAB stack fino a V1-J — 5 dicembre 2026

Questa sezione supersede il precedente stato che indicava #53 come diverged e registra il riallineamento dei controlli statici.

| PR | Head verificata | Base verificata | Compare | CI sulla head indicata |
|---|---|---|---:|---|
| #43 | `24c509c0e191836d68222278430c38309555f8ae` | main `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` | 27 / 0 | #1017 push + #1018 pull_request success |
| #44 | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | #43 `24c509c0e191836d68222278430c38309555f8ae` | 20 / 0 | #1019 pull_request success |
| #45 | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | #44 `2fd60ce651fb18a9993b04d8aee043c334853cb8` | 36 / 0 | #1020 pull_request success |
| #46 | `26ef3dea3410fdb2c3397f523b0ae70e65202659` | #45 `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | 60 / 0 | #1021 pull_request success |
| #48 | `4c96ed7a18e44446bbf98a0e5a76574959805fb2` | #46 `26ef3dea3410fdb2c3397f523b0ae70e65202659` | 64 / 0 | #1026 push + #1027 pull_request success |
| #49 | `edc2b128649a4de7d28c4aeb62978d4dc8e31747` | #48 `4c96ed7a18e44446bbf98a0e5a76574959805fb2` | 22 / 0 | #1028 push + #1029 pull_request success |
| #50 | `230697c1e7e5b48367a2afcbb41a50ced0279098` | #49 `edc2b128649a4de7d28c4aeb62978d4dc8e31747` | 10 / 0 | #1032 push + #1033 pull_request success |
| #51 | `8921f3d272ecdd4a60dbdfca3f1d9f4f355f4f4e` | #50 `230697c1e7e5b48367a2afcbb41a50ced0279098` | 21 / 0 | #1036 push + #1037 pull_request success |
| #52 | `86357814679310b129dfa7ba0169d41d346ece34` | #51 `8921f3d272ecdd4a60dbdfca3f1d9f4f355f4f4e` | 15 / 0 | #1040 push + #1041 pull_request success |
| #53 | `0649edfc03def87c0123d6868f13bfd0d4cefbd4` | #52 `86357814679310b129dfa7ba0169d41d346ece34` | 27 / 0 | #1042 push + #1043 pull_request success |

Le PR #43–#53 restano open/draft/non-merged/mergeable. #43/#44/#48/#49/#50/#51/#52/#53 non hanno review submission; #45/#46 mantengono i finding COMMENTED. main è invariato. I riallineamenti sono merge commit non-forzati; nessun retarget, merge PR o force-push.

### Prossimo blocco: V1-K preparazione supervisionata

PR #54 (head `05120d0b82aec3582fd83b98df1a2fc1d15386e5`) è **diverged: 41 ahead / 25 behind** rispetto alla nuova head di #53 `0649edfc03def87c0123d6868f13bfd0d4cefbd4`. La CI storica sulla vecchia base non valida il riallineamento. Il prossimo intervento è sincronizzare #54, controllando i path sovrapposti e la policy di preparazione, poi verificare la nuova head con CI.

Nessuna invocazione Goose, nessun task remoto, nessuna modifica Termux/Android o deployment; il gate Goose resta aperto.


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

## Refresh live GitHub — 5 dicembre 2026

Questa sezione supersede gli snapshot precedenti relativi a head, base, compare e CI delle PR TAB. Le evidenze runtime/Android mantengono invece il proprio perimetro e la propria data. Il repository è privato; default branch `main`, head verificata `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b`.

### Catena prioritaria #43 → #46

Le quattro branch sono ora linearmente allineate alle rispettive basi: nessuna divergenza e tutte le PR risultano open/draft/non-merged/mergeable.

| PR | Head esatta | Base esatta | Compare live | CI sulla head | Review |
|---:|---|---|---:|---|---|
| #43 | `24c509c0e191836d68222278430c38309555f8ae` | main `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` | 27 / 0 | #1017 push + #1018 pull_request success | Nessuna |
| #44 | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | #43 `24c509c0e191836d68222278430c38309555f8ae` | 20 / 0 | #1019 pull_request success | Nessuna |
| #45 | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | #44 `2fd60ce651fb18a9993b04d8aee043c334853cb8` | 36 / 0 | #1020 pull_request success | COMMENTED: publisher legacy non legato a LocalPolicy/report |
| #46 | `26ef3dea3410fdb2c3397f523b0ae70e65202659` | #45 `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | 60 / 0 | #1021 pull_request success | COMMENTED: scope CLI non fidato e blob intermedi |

Le review su #45/#46 sono finding statici, non approvazioni. Le mitigazioni successive V1-O e V1-V sono presenti nelle branch successive, ma non modificano retroattivamente il contenuto delle PR originarie. Nessun merge, retarget, force-push o aggiornamento di `main`.

### Stack policy e lifecycle #48 → #54

| PR | Head esatta | Base esatta | Compare | CI sulla head |
|---:|---|---|---:|---|
| #48 V1-E | `4c96ed7a18e44446bbf98a0e5a76574959805fb2` | #46 `26ef3dea3410fdb2c3397f523b0ae70e65202659` | 64 / 0 | #1026 push + #1027 pull_request success |
| #49 V1-F | `edc2b128649a4de7d28c4aeb62978d4dc8e31747` | #48 `4c96ed7a18e44446bbf98a0e5a76574959805fb2` | 22 / 0 | #1028 push + #1029 pull_request success |
| #50 V1-G | `230697c1e7e5b48367a2afcbb41a50ced0279098` | #49 `edc2b128649a4de7d28c4aeb62978d4dc8e31747` | 10 / 0 | #1032 push + #1033 pull_request success |
| #51 V1-H | `8921f3d272ecdd4a60dbdfca3f1d9f4f355f4f4e` | #50 `230697c1e7e5b48367a2afcbb41a50ced0279098` | 21 / 0 | #1036 push + #1037 pull_request success |
| #52 V1-I | `86357814679310b129dfa7ba0169d41d346ece34` | #51 `8921f3d272ecdd4a60dbdfca3f1d9f4f355f4f4e` | 15 / 0 | #1040 push + #1041 pull_request success |
| #53 V1-J | `cfedd82962a7579d856c45f2d4cbed3ce4f1481a` | #52 `86357814679310b129dfa7ba0169d41d346ece34` | 28 / 0 | #1044 push + #1045 pull_request success |
| #54 V1-K | `c74819cb753fb00599646b3787b48b955dbc2775` | #53 `cfedd82962a7579d856c45f2d4cbed3ce4f1481a` | 44 / 0 | #1071 push + #1072 pull_request success |

#48–#54 risultano open/draft/non-merged/mergeable e senza review submission al controllo. Il codice V1-E–K copre policy locale, planning/report, workspace snapshot/manifest, controlli statici trusted e preparazione one-shot. Non esegue task code, Goose o polling e non costituisce isolamento OS.

### Primo successore da riallineare — PR #55 V1-L

La branch `feature/tab-v1l-check-command` è ferma alla head `62b5726821161985132a70f72a8b6f64488cff45`; la sua base nominale è `feature/tab-v1k-supervised-preparation`, ora avanzata a `c74819cb753fb00599646b3787b48b955dbc2775`.

Compare live aggiornato: **18 ahead / 29 behind**, mergeable=false. Le run #422 push e #423 pull_request sono verdi soltanto sulla vecchia head e non validano la combinazione con la base corrente. Nessuna review submission. Il prossimo intervento sulla catena core è riallineare V1-L con merge commit non-forzato o checkout locale controllato, verificare i conflitti su readiness/manifest/workflow e rieseguire la CI sulla nuova head. Non creare una seconda PR V1-L e non cambiare la base.

### Recovery e gate Goose — branch parallele

- PR #106, ispezione read-only dei claim: head `e19edbe552200836cc7a5ac6d2c7472db32e003c`, base #105 `1dfd045ed3871bd63f05234cefaad3715584b64b`; run #951 push e #952 pull_request success. Nessuna review submission. L'ispezione non acquisisce, elimina o recupera claim.
- PR #111, profilo Goose temporaneo e metadata preflight: head `ddbd9ff0249b330544cc1513dc8a79a06184fbf3`; run #1012/#1013 success.
- PR #112, chiarimento che `--version` e `run --help` avviano comunque il binario: head `ae1e9081e564a344df69091df9191ae356653062`; run #1022/#1023 success.
- #106, #111 e #112 sono open/draft/non-merged e senza review submission.

Il gate `docs/TAB_GOOSE_SECURITY_GATE.md` resta aperto. `GOOSE_EXECUTION_GATE_PASSED = False`. L'autorizzazione one-shot per il test sintetico citata in #109 risulta inutilizzata e non copre metadata probe, task reali o deployment. Nessuna invocazione Goose è stata eseguita; il profilo temporaneo non è una sandbox OS e non confina stesso UID o rete.

### Polling bounded — PR #91, stack separato

La PR #91 resta stacked su #90 (head base `5e52836f3855afa4aae45774bd5c921a804a50f0`). La nuova head dopo l'aggiunta di `poll-bounded` è `88588841928683cd7e249bb1b674ad7112369ce5`.

`poll-bounded` è foreground e solo opt-in: richiede `--enable-scheduler`, 1–10 cicli, intervallo 1–300 s, budget 1–600 s, timeout Git 1–30 s, massimo 100 task per ciclo e stop file assoluto esterno al checkout. È read-only: non prepara, non reclama, non seleziona automaticamente task e non avvia servizi persistenti.

La CI #1063 push e #1064 pull_request è fallita sulla precedente head `a3f56018949eb91fa1c3d3841e43fbfa8609c0bb` per un fixture di test che non impostava `max_tasks`. Il fixture è stato corretto nella head `88588841928683cd7e249bb1b674ad7112369ce5`; al momento del refresh non risultava ancora una run CI sulla head corretta. Non dichiarare V1-AC bounded validata finché la nuova CI non termina con successo.

### Confini delle evidenze

Le run GitHub Actions verificano repository validator, regressione router e suite sintetiche TAB; non sono review, autorizzazioni, test Termux o deployment. In questo ambiente non è disponibile un checkout locale: `git diff --check` locale non è stato eseguito. Nessuna modifica/installazione/avvio su Termux o Android, nessun accesso a credenziali/dati personali, nessun task remoto eseguito, nessun merge o push a `main`.


### V1-AC bounded scheduler — refresh CI finale, 5 dicembre 2026

Questa nota supersede la frase nel precedente addendum che indicava la CI di V1-AC bounded ancora pendente sulla head `88588841928683cd7e249bb1b674ad7112369ce5`.

La PR #91 ha completato la correzione del fixture e la pulizia whitespace. Head finale verificata: `5679bc9ccb2e5e093c8be61a44ec992efab0e5d1`, base #90 `5e52836f3855afa4aae45774bd5c921a804a50f0`; open/draft/non-merged/mergeable.

- Push run #1069: [47473707278](https://github.com/FrancescoCognome/termoose/actions/runs/47473707278), success sulla head esatta.
- Pull-request run #1070: [47473713305](https://github.com/FrancescoCognome/termoose/actions/runs/47473713305), success sulla head esatta.
- Validator: 221 file tracciati, 66 Python, 8 shell; 8 esempi contratto e 4 schemi.
- Router regression: 102/102.
- TAB coordination: 161/161.
- Patch GitHub: nessuna nuova riga con trailing whitespace e nessun marker di conflitto.

Il bounded scheduler resta foreground, read-only, opt-in, limitato a 10 cicli/600 s, con budget/timeout e stop file espliciti. Nessun claim/prepare automatico, task code, Goose o servizio persistente. Test locali e Termux non eseguiti.
