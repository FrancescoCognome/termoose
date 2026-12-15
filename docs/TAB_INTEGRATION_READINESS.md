# TAB — stato d'integrazione e prossime azioni

**Snapshot storico iniziale:** 28 novembre 2026 (contenuto storico conservato sotto).

**Ultima riconciliazione live:** 14 dicembre 2026 — vedere l'appendice finale, che supersede le conclusioni operative precedenti.

**Stato storico al 28 novembre 2026:** collegamento GitHub da Termux dichiarato; TAB non ancora installato o operativo su Termux; Goose non invocato dal worker.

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


## Riconciliazione live — 14 dicembre 2026

Questa appendice supersede le conclusioni operative dello snapshot del 28 novembre senza cancellarne la storia. Gli SHA e gli stati qui riportati sono stati riletti su GitHub il 14 dicembre 2026. La presenza di codice, CI verde, review, autorizzazione e deployment resta distinta.

### Main e catena primaria #43 → #44 → #45 → #46

La branch predefinita main è rimasta a **e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b**.

| PR | Base esatta | Head verificata per CI | Compare base → head a quella head | CI pull_request | Review |
|---|---|---|---:|---|---|
| #43 | main e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b | 24c509c0e191836d68222278430c38309555f8ae | 27/0 | run #1018, success | 0 submission, 0 thread |
| #44 | #43 24c509c0e191836d68222278430c38309555f8ae | 2fd60ce651fb18a9993b04d8aee043c334853cb8 | 20/0 | run #1019, success | 0 submission, 0 thread |
| #45 | #44 2fd60ce651fb18a9993b04d8aee043c334853cb8 | 3aa559f773855de6b66ba4d8eb99989e1da1bfe2 | 36/0 | run #1020, success | 1 COMMENTED, 0 thread |
| #46 | #45 3aa559f773855de6b66ba4d8eb99989e1da1bfe2 | 26ef3dea3410fdb2c3397f523b0ae70e65202659 | 60/0 | run #1021, success | 1 COMMENTED, 0 thread |

I quattro confronti sono stati ripetuti contro i ref correnti; ogni merge-base coincide con la base dichiarata. Le quattro PR risultano open, draft e non merged. Le run CI citate sono associate alle rispettive head esatte; non costituiscono review o autorizzazione. Per #46, 26ef3dea è la head code/documentation verificata dalla run #1021; i commit successivi su questa branch sono soltanto aggiornamenti documentali e non hanno una nuova CI. La head corrente della PR va letta dai metadati live GitHub, non dedotta da questa tabella storica di CI.

Le review esistenti restano finding, non approvazioni:

- **#45:** il vecchio comando git_cli publish non lega il push a LocalPolicy, report verificato, base attesa e scope del task. Il finding COMMENTED del 30 novembre resta aperto su questa PR.
- **#46:** scope include/exclude fornito dal chiamante e scansione del solo diff finale non escludono blob sensibili nei commit intermedi. Il finding COMMENTED del 30 novembre resta aperto su questa PR.
- **#43 e #44:** non risultano submission di review né thread inline; la review formale è ancora da effettuare.

Le mitigazioni presenti in branch successive, incluse la disabilitazione del publisher legacy e il vincolo single-snapshot, non chiudono retroattivamente i finding delle PR #45/#46. Serve conferma del reviewer sulla catena e sulle mitigazioni prima di qualsiasi promozione. Nessun merge è autorizzato.

### Workstream successivi e dipendenze

- **PR #147:** head 27757a3fd5716157f714ae043437e638735ce0d1, base #124 1c40921eb5cb8f9bccf690bfeda4851c92e31a38, compare 9/0. I test aggiunti coprono cambio del ref remoto tra due osservazioni e due ispezioni concorrenti read-only. Push run #2552 e pull_request run #2553 sono failure; i job Static validation hanno zero step e il recupero dei log restituisce 404. Non è dimostrato un errore del codice, ma la nuova head non ha una validazione CI riuscita. Nessun test locale o Termux sulla head finale è dichiarato.
- **PR #148:** la branch feat/tab-readonly-auditor-roadmap-20261210 punta ad ac457cb85c8f67bdb17723574fb0147b7cec76ab, 472 commit avanti e 0 indietro rispetto alla base #146 b5e7f7474819a1dcfb87c334fd219cd4aaf6cd24. La CI privata non viene usata. La CI pubblica del bundle ristretto R3.5.3 è passata su FrancescoCognome/termoose-public, head 9f2e6310ac9b374ff152932a3af7d87ff5b03048, push run #24 e pull_request run #25; questo valida soltanto il bundle curato, non l'intera PR privata né il bridge. PR #148 resta open/draft/non-merged e non ha review submission o thread.
- **PR #149:** head c4c15526bdb685386403a785be5a8755885dcf67, base corrente #148 ac457cb85c8f67bdb17723574fb0147b7cec76ab, compare 23/0. I test mirati Termux 21/21 citati nella descrizione riguardano il commit codice 50cde1e7a3e993b18ccde3c97792d00c0daf6f82, non la head finale. La regressione nuova sulle cache bytecode e lo stato finale della branch non sono ancora stati eseguiti su Termux. Nessuna CI privata è stata avviata; nessuna review è registrata. La label tab:ready è attualmente presente e la sua descrizione autorizza soltanto audit TAB read-only; non autorizza test di task, publisher, polling o Goose.
- **PR #150:** head 7799268f60cab335da9a541257f5f7921f98b1cf; il confronto con la head corrente #149 c4c15526bdb685386403a785be5a8755885dcf67 è **diverged, 18 avanti / 6 indietro**, con merge-base 315ae193a13ccb1beadc205733b323c9628f494f. La branch non è quindi allineata al suo parent attuale. I test Termux riportati sulla head 7799268f60cab335da9a541257f5f7921f98b1cf sono 21 totali: 20 passati e 1 skipped perché os.link non è disponibile. Il precedente probe GraphQL a zero candidati era basato sull'assenza della label tab:ready; tale premessa è superata dalla label ora presente su #149. Non è stato eseguito un nuovo probe. Nessuna CI privata o review è registrata.

Prima di estendere ulteriormente lo stack #149 → #150, riallineare #150 a #149 con un normale merge commit, preservando la storia; niente force-push o retarget implicito. La label tab:ready resta limitata all'audit read-only e non può essere interpretata come autorizzazione all'esecuzione di task.

### Gate Goose, dispositivo e pubblicazione

Il gate docs/TAB_GOOSE_SECURITY_GATE.md resta bloccante. Non sono documentati come superati la verifica della versione/percorso Goose locale, il profilo separato, l'isolamento OS effettivo su filesystem/processi/rete e i test avversariali. Prompt, approvazioni Goose, working directory e PRoot non costituiscono sandbox. Nessun adapter operativo deve invocare Goose finché il gate e l'autorizzazione separata non siano entrambi superati.

Non risultano autorizzati o eseguiti in questo aggiornamento: intake autenticato live, test/build di codice PR, task remoti, claim/takeover, publisher, polling, Goose, installazione/attivazione Termux, modifiche Android, merge o push su main. La documentazione di installazione R3.5.3 non è prova di installazione sul dispositivo.

### Indice, manifest e limiti di verifica

docs/README.md già collega TAB_INTEGRATION_READINESS.md e TAB_GOOSE_SECURITY_GATE.md; docs/manifest.json registra entrambi. Non sono stati aggiunti nuovi documenti, quindi non è necessaria una modifica all'indice o al manifest per questa appendice.

Non è disponibile un checkout locale in questa sessione. Non sono stati eseguiti repository validator, suite locale o git diff --check. Non avviare CI privata: la documentazione corrente identifica il repository pubblico come unica sede CI per il bundle ristretto, non per l'intero repository privato. I risultati storici sopra sono riportati soltanto per gli SHA esatti indicati.

### Prossimi passi

1. Completare la review supervisionata di #43 e #44; rivalutare i finding COMMENTED di #45 e #46 senza approvare automaticamente.
2. Riallineare #150 a #149 con merge non-forzato e ripetere soltanto i test consentiti sulla head risultante.
3. Eseguire la regressione bytecode-cache di #149 sulla head finale in un ambiente locale controllato; mantenere il verifier e il publisher non invocati.
4. Proseguire l'orchestratore Git-only soltanto dopo aver consolidato intake, policy indipendente, claim, verifica e report; Goose resta hard-disabled.


## Correzione CI automatica sulla head documentale — 14 dicembre 2026

Questa nota supersede la frase precedente secondo cui non esisteva una run sulla head documentale #46.

Dopo il commit documentale b938d19fec3d84fbae82a4680c1fb140fa4c3c19 GitHub ha avviato automaticamente la pull_request workflow run [#2617](https://github.com/FrancescoCognome/termoose/actions/runs/49198150755). Il job Static validation è terminato failure senza eseguire alcuno step; il recupero dei log restituisce 404. L'evidenza non consente di diagnosticare un errore del codice né di dichiarare test superati. Non è stato richiesto un rerun.

Per evitare altri avvii automatici della workflow privata durante le sole correzioni documentali, questo commit usa il marcatore GitHub [skip ci]. La nuova head documentale non avrà una CI privata associata; il codice/CI head #46 resta 26ef3dea3410fdb2c3397f523b0ae70e65202659 con run #1021 success. Non interpretare il fallimento senza step come validazione del nuovo contenuto.


---

## Riconciliazione live — 15 dicembre 2026

Questa appendice aggiorna lo stato operativo dopo una nuova lettura dei ref GitHub. Supersede le sole conclusioni precedenti che riguardano gli SHA, i confronti e gli stati qui riportati; gli snapshot storici restano conservati. La verifica è repository-only: non sono stati eseguiti comandi su Termux.

### Catena primaria #43 → #44 → #45 → #46

Main è ancora a `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b`.

| PR | Base | Head rilevata prima della prima scrittura dell'appendice | Compare base → head | CI pull_request sulla head rilevata | Review |
|---|---|---|---:|---|---|
| #43 | main `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` | `24c509c0e191836d68222278430c38309555f8ae` | 27/0 | run #47470810015, success | 0 submission, 0 thread |
| #44 | #43 `24c509c0e191836d68222278430c38309555f8ae` | `2fd60ce651fb18a9993b04d8aee043c334853cb8` | 20/0 | run #47470956998, success | 0 submission, 0 thread |
| #45 | #44 `2fd60ce651fb18a9993b04d8aee043c334853cb8` | `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | 36/0 | run #47471086598, success | 1 COMMENTED, 0 thread |
| #46 | #45 `3aa559f773855de6b66ba4d8eb99989e1da1bfe2` | `b0e5fcca40879e8fdcc229e1ef0adf1dfafeeecf` | 66/0 | nessuna run push o pull_request trovata sulla head corrente | 1 COMMENTED, 0 thread |

I quattro confronti sono stati ricalcolati contro gli SHA esatti immediatamente prima della prima scrittura di questa appendice; ogni merge-base coincide con la base dichiarata. Tutte le PR restano open, draft, non merged e segnalate mergeable da GitHub. La head #46 rilevata prima della scrittura era `b0e5fcca40879e8fdcc229e1ef0adf1dfafeeecf`; la prima scrittura documentale ha poi creato il commit `88ffd2a4c618fb5020eb1a6df4dba7f30bd566d5`. Né la head rilevata né il nuovo commit documentale hanno una CI riuscita sulla head corrente. La run #1021 copre soltanto la precedente head `26ef3dea3410fdb2c3397f523b0ae70e65202659`; la run #2617, già descritta sopra, è un failure senza step su una head documentale precedente.

Le review non sono approvazioni:
- #45 conserva il finding COMMENTED del 30 novembre: il comando legacy `git_cli publish` non lega da solo il push a LocalPolicy, report verificato, base attesa e scope del task.
- #46 conserva il finding COMMENTED del 30 novembre: include/exclude passati dal chiamante non sono una policy indipendente; il controllo del solo diff finale non dimostra l'assenza di contenuti sensibili nei commit intermedi.
- #43 e #44 non hanno ancora submission di review né thread inline.

Le mitigazioni presenti nelle PR successive, inclusa la disabilitazione del publisher legacy e il vincolo single-snapshot, sono evidenze separate: non chiudono automaticamente i finding sulle PR originali. Nessuna review APPROVED o merge è stata effettuata.

### Orchestratore Git-only e stack successivo

- **PR #124 — V1-Z / orchestratore one-shot:** base `security/tab-publish-guardrails-20261207` a `eb75c9d234194b26fd9c09af8911bc8e8c5b705e`; head `automation/tab-git-only-orchestrator-20261207` a `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`; open/draft; CI pull_request #48269895571 success sulla head esatta. La documentazione V1-Z descrive intake, LocalPolicy locale, prepare/claim legato a commit e digest, workspace, controlli statici trusted e publication preflight. Il comando `orchestrator_cli run TASK_ID` termina senza eseguire codice del task, invocare Goose, avviare polling, creare commit, fare push o aprire PR. Può creare claim/workspace/report locali e quindi resta un comando deliberato, non uno scheduler.
- **PR #147:** base #124 `1c40921eb5cb8f9bccf690bfeda4851c92e31a38`; head `27757a3fd5716157f714ae043437e638735ce0d1`; open/draft. La run pull_request #49058259268 è failure; non è una validazione riuscita della nuova head. Nessun test locale/Termux sulla head finale è stato eseguito in questa verifica.
- **PR #149 → #150:** #149 head `c4c15526bdb685386403a785be5a8755885dcf67`; #150 head `dcc5fc45903c3c9e7fb333b56c0c9bb3eee9b75d`. Il confronto aggiornato #149 → #150 è ora **38 avanti / 0 indietro**, merge-base `c4c15526bdb685386403a785be5a8755885dcf67`. Questo supersede il precedente snapshot 14 dicembre che descriveva #150 come diverged 18/6.
- **PR #151 e #152:** due branch alternativi per l'autenticazione Git HTTPS con PAT Basic, entrambi basati sul commit #150 `dcc5fc45903c3c9e7fb333b56c0c9bb3eee9b75d`. Il confronto #151 → #152 è diverged 5/4: non sono una singola catena lineare. #153 è invece stacked sulla head #152 `c724f8f0ac3732837ded39a89c8d03d04a068eec`; non integra automaticamente #151.
- **PR #154 → #155 → #156:** catena attualmente allineata per gli SHA dichiarati. #154 head `8f0000f62a4c2d7666613643522d0e3fe0de8fc2`; #155 base #154 e head `3328a520ae3a3ae2477de2f8c06be9fd60478abc`; #156 base #155 e head `0046bf8d8dd67828150320add51b6bce5032aaaf`. Tutte open/draft; nessuna submission di review o thread inline e nessuna run push/pull_request trovata sulle tre head correnti.
  - #154 descrive la riduzione dei falsi positivi strutturali del secret scanner. La descrizione PR riporta 51/51 test Termux sul commit codice `f2f488707b3648f4f10d90d9bdb77cc2fba3a975`; non è una CI e non è stata ripetuta in questa verifica.
  - #155 prepara il bundle trusted R3.5.4 con allowlist runtime invariata a nove moduli. La descrizione dichiara ancora da eseguire i test del dry-run del manifest e dei moduli verifier/publisher sul bundle R3.5.4.
  - #156 allinea il default di `GitHubPrReportPublisher.publish()` a `2026.12.14-r3.5.4` e aggiunge un'asserzione sul marker effettivamente pubblicato. Il test non è stato eseguito in questa sessione; la PR dichiara che i test Termux sul branch non sono ancora stati eseguiti.

### Gate, autorizzazioni e deployment

Il gate `docs/TAB_GOOSE_SECURITY_GATE.md` resta bloccante. La presenza del codice V1-Z e del bundle R3.5.4 non prova un isolamento OS, un'installazione o un'esecuzione sul dispositivo. Goose resta non invocato; task code execution, publisher live, polling, takeover, deployment e modifiche Android/Termux non sono autorizzati né eseguiti.

### Indici e verifiche

`docs/README.md` già collega `TAB_INTEGRATION_READINESS.md` e `TAB_GOOSE_SECURITY_GATE.md`; `docs/manifest.json` contiene entrambi. Non sono stati aggiunti nuovi documenti, quindi non occorre modificare gli indici o il manifest.

Questa modifica è documentazione soltanto e usa il marcatore `[skip ci]` per non avviare la CI privata, che non è il canale di validazione previsto per questo repository. Non è stato eseguito un checkout locale, il repository validator, `git diff --check` o test Termux. La patch va considerata non CI-verificata sulla nuova head.


---

## Correzione del perimetro dello snapshot — 15 dicembre 2026

La tabella e il confronto della sezione precedente fotografano i ref letti **prima** della prima scrittura documentale: in quel momento la head #46 era `b0e5fcca40879e8fdcc229e1ef0adf1dfafeeecf`. La prima scrittura ha creato `88ffd2a4c618fb5020eb1a6df4dba7f30bd566d5`; una correzione di etichetta/snapshot è stata poi registrata nel commit `e4549c69153a35ef9e60a640031379d4992dfd83`. Entrambi i commit documentali usano `[skip ci]` e non hanno run push/pull_request associate. La head #46 successiva alla correzione deve essere letta dai metadati PR live; non è coperta da CI, validator locale o test Termux in questa sessione.


---

## Nuovo finding di review su V1-B — 15 dicembre 2026

Dopo lo snapshot pre-scrittura della sezione precedente è stata inviata una review `COMMENTED` sulla PR [#44](https://github.com/FrancescoCognome/termoose/pull/44), review ID restituito dall'API `6343620006`, ancorata alla head esatta `2fd60ce651fb18a9993b04d8aee043c334853cb8` (non è un'approvazione).

Il finding inline è su `coordination/worker/core.py:63`:
- `created_by` e `priority` provengono dal JSON non attendibile, ma vengono usati direttamente in membership test contro un set;
- valori JSON array/object sono non hashable e possono sollevare `TypeError`, non `TaskValidationError`;
- `coordination/worker/cli.py::main` cattura soltanto `OSError` e `TaskValidationError`, quindi il caso esce dal percorso deterministico `INVALID` con un'eccezione non gestita.

Correzione richiesta: verificare esplicitamente che i due campi siano stringhe prima del membership test (o normalizzare tutte le shape error a `TaskValidationError`) e aggiungere regressioni per valori array/object. La review non modifica il codice e non autorizza merge. La tabella precedente descrive correttamente lo stato review di #44 prima di questo commento; questa sezione ne aggiorna lo stato corrente.


---

## V1-B type-validation fix and stacked-chain reconciliation — 15 dicembre 2026

Questa sezione supersede lo stato precedente della review V1-B e dei ref #44–#46. Gli SHA sono stati verificati sui branch dopo la correzione; nessuna base PR è stata retargettata.

### Correzione implementata su #44

La review COMMENTED inviata il 15 dicembre alle 02:58:46 sulla precedente head #44 `2fd60ce651fb18a9993b04d8aee043c334853cb8` ha rilevato che `created_by` e `priority` potevano essere array/object JSON non hashable, causando `TypeError` non catturato dalla CLI.

La correzione è ora presente sulla head #44 `f40e3ee3cef9c498df3984d60af2661555f395b7`:
- `validate_task` verifica che `created_by` sia stringa prima del membership test;
- `validate_task` verifica che `priority` sia stringa prima del membership test;
- `tests/coordination/test_worker.py` aggiunge regressioni per valori array e object in entrambi i campi.

La review inline resta non risolta e outdated sulla vecchia riga/head; il finding è coperto dal nuovo codice/test, ma non viene dichiarato chiuso senza verifica CI e successiva conferma di review. Nessuna APPROVED review è stata inviata.

### Catena stacked riallineata con merge commit non-forzati

| PR | Base corrente | Head corrente | Compare | Merge-base | Stato |
|---|---|---|---:|---|---|
| #43 | main `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` | `24c509c0e191836d68222278430c38309555f8ae` | 27/0 | main | open/draft |
| #44 | #43 `24c509c0e191836d68222278430c38309555f8ae` | `f40e3ee3cef9c498df3984d60af2661555f395b7` | 22/0 | #43 head | open/draft |
| #45 | #44 `f40e3ee3cef9c498df3984d60af2661555f395b7` | `27f3ab74fd1473deb1d8ef4c8a325ea86006403f` | 38/0 | #44 head | open/draft |
| #46 | #45 `27f3ab74fd1473deb1d8ef4c8a325ea86006403f` | `fc66ac28adb91b662db6de1c62433f0492b80844` | 72/0 | #45 head | open/draft |

Tutte e quattro le PR risultano non merged e mergeable. #45 e #46 sono state aggiornate con normali merge commit a due genitori, preservando la storia; non è stato usato force-push e le basi dichiarate sono rimaste invariate. #45 ora include la head completa #44 (compreso il commit dei test); #46 include la nuova head #45.

### CI sulle nuove head

| PR | Head | Run pull_request | Job | Steps | Log |
|---|---|---:|---|---:|---|
| #44 | `f40e3ee3cef9c498df3984d60af2661555f395b7` | #49451338770 | failure | 0 | 404 |
| #45 | `27f3ab74fd1473deb1d8ef4c8a325ea86006403f` | #49451457497 | failure | 0 | 404 |
| #46 | `fc66ac28adb91b662db6de1c62433f0492b80844` | #49451466021 | failure | 0 | 404 |

I tre job `Static validation` sono terminati prima di eseguire step; il recupero dei log restituisce 404. Questo non prova un errore del codice, ma neppure un esito positivo del validator o dei test. Non è stato eseguito un rerun. Le CI verdi precedenti (#43 run #47470810015, #44 #47470956998 sulla vecchia head, #45 #47471086598 sulla vecchia head, #46 #1021 sulla vecchia head) non certificano le nuove head.

### Limiti e gate

Non è disponibile un checkout locale in questa sessione: nessun repository validator, suite locale o `git diff --check` è stato eseguito. Nessun test Termux è stato eseguito. La correzione è implementata e pubblicata, ma non è ancora test-CI-verified.

Il gate Goose resta chiuso; nessun adapter Goose, task remoto, polling, publisher live, claim, takeover, deployment o modifica Android/Termux è stato eseguito. Main resta invariato a `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b`. Il documento readiness e il gate Goose sono già registrati in docs/README.md e docs/manifest.json; gli indici non richiedono modifiche.
