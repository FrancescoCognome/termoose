# TAB Read-Only Auditor — roadmap e criteri di rilascio

**Data:** 10 dicembre 2026

**Stato aggiornato al 13 dicembre 2026:** R0–R4 restano chiuse con il rischio residuo già documentato; l'ultimo audit noto mantiene `status=findings`, non clean. R5 è implementata nel repository, ma la persistenza completa resta bloccata su Termux in assenza della primitiva hard-link dir_fd. R3.5.3 è stata revisionata per ridurre l'allowlist da 28 a 9 moduli (150.609 byte), con initializer import-inert e pin aggiornati. I nove moduli corrispondono esattamente alla tranche pubblica PR #1, la cui CI push/PR è SUCCESS. Per decisione operativa, GitHub Actions/CI si esegue esclusivamente nel repository pubblico; nel privato si svolgono sviluppo, review e verifiche locali. R3.5.3 non è installata né attivata; il dispositivo resta invariato. I gate Goose restano chiusi.

**Dipendenza:** PR #146, feat/tab-android-readonly-protocol-20261209.

**Ambito:** repository. Questo documento non autorizza deployment, invocazione Goose, task remoti o modifiche al telefono.

## Obiettivo

Rendere TAB utile prima di aprire l'esecuzione agentica: un auditor locale, esplicito e one-shot, capace di ispezionare un checkout Termux, individuare problemi riproducibili e produrre un rapporto senza eseguire codice del repository o modificare i file analizzati.

L'auditor è la prima modalità operativa della futura architettura TAB, non un secondo orchestratore e non una scorciatoia per aprire i gate Goose.

## Stato di partenza verificato nel repository

- coordination/worker/static_checks.py contiene una registry trusted V1-J per workspace TAB già preparate: integrità workspace, scope, secret scan euristico, sintassi Python e JSON. Richiede WorkspaceReceipt, ExecutionPlan, LocalPolicy e task; non è un auditor autonomo di checkout.
- orchestrator_cli.py espone check TASK_ID, legato al lifecycle prepare/claim e alla workspace privata.
- V1-L persiste report e stato del task; non è un comando generale di audit e non è strettamente read-only sul disco.
- I controlli Python/JSON sono bounded per byte, ma in-process: non hanno hard CPU timeout né isolamento OS.
- Il secret scan è euristico e non garantisce l'assenza di segreti.
- Il bridge Android verificato è metadata-only. Non confina Goose né esegue task.
- I gate Goose invocation ed execution restano chiusi.

V1-J/V1-L sono riutilizzabili come base concettuale e parte del codice, ma non vanno esposti direttamente come auditor indipendente.

## Architettura target V1

Entry point distinto: python -m coordination.worker.readonly_auditor --repo /percorso/checkout

Il comando:
1. valida e canonizza il percorso del checkout;
2. acquisisce una fotografia bounded dello stato Git e dell'albero di lavoro;
3. applica esclusivamente controlli inclusi in una registry trusted e versionata;
4. restituisce un rapporto JSON su stdout e un riepilogo umano selezionabile;
5. termina con exit code stabile: 0=passed, 1=findings, 2=blocked/error.

Nessun task inbox, claim, polling, workspace prepare, Goose, MCP write, shell arbitraria, script repository, test dinamico, build, installazione, rete applicativa o pubblicazione.

### Comandi Git ammessi

Solo argv fissi definiti nel codice: status --porcelain=v1 -z --untracked-files=all, diff --no-ext-diff --no-textconv --check, diff --stat e un log breve con formato fisso. Non accettare subcommand, opzioni o pathspec dal chiamante.

Il subprocess Git usa shell=False, stdin chiuso, timeout, limite stdout/stderr, process group terminabile e ambiente allowlist. Disabilitare pager, prompt, hook, external diff/textconv, system/global config e optional index locks. Non caricare credenziali né abilitare fetch, push, remote helper o protocolli di rete. Se Git non è disponibile o il checkout è ambiguo, l'audit si blocca.

### Ispezione filesystem e parser

- Non seguire symlink; non attraversare .git, cache, virtualenv, node_modules e directory generated esplicitamente escluse.
- Limiti hard iniziali: 5.000 file, 50 MiB complessivi, 1 MiB per file, profondità e numero directory bounded.
- Rifiutare file speciali, traversal, path assoluti fuori root e cambi di inode/dimensione durante la lettura.
- Python: compilazione sintattica in memoria, mai import o esecuzione.
- JSON: parser strict, UTF-8, chiavi duplicate e costanti non standard rifiutate.
- Secret scan: regole euristiche redatte, output limitato a path/line/rule ID; mai conservare o stampare il valore trovato.
- Binari, file troppo grandi, encoding non supportati e file non ispezionati devono comparire come skipped/blocked, non essere dichiarati puliti.

### Rapporto

Schema versionato TAB-repository-audit-v1 con report ID e timestamp UTC, root canonica senza dati sensibili superflui, commit HEAD e stato dirty/clean quando disponibili, registry/versione check, conteggi file/byte e limiti, esiti passed/failed/blocked/skipped, findings redatti e invarianti execution=not-performed, goose=not-invoked, network=not-used, repository_mutations=none.

V1 stampa il report su stdout e non crea file nel checkout. La persistenza in una directory privata esterna al repository sarà una tranche separata, con permessi, retention, collision handling e test dedicati.

## Tranche e gate

### R0 — Contratto e baseline documentale
- [x] Definire obiettivo, confini, dipendenze, limiti e sequenza.
- [ ] Approvare il contratto CLI/report e la registry iniziale tramite review del codice.
- [x] Collegare la roadmap all'indice e al manifest.

Gate R0: documenti indicizzati e CI repository verde sulla head esatta.

### R1 — Core auditor e CLI
- [x] Aggiungere `coordination/worker/readonly_auditor.py`, indipendente dal task lifecycle, con CLI `python -m coordination.worker.readonly_auditor --repo PATH`.
- [x] Validare root assoluta/canonica, componenti symlink, owner, file speciali, traversal, limiti e race di lettura.
- [x] Aggiungere Git adapter read-only con argv fissi, `shell=False`, ambiente ridotto, timeout, output cap e process-group cleanup.
- [x] Implementare report JSON `TAB-repository-audit-v1` ed exit code 0/1/2.
- [x] Nessuna scrittura nel checkout e nessuna persistenza del report; output solo stdout.
- [x] Aggiungere test iniziali per non-mutazione, redazione secret, sintassi Python, symlink e root relativa.

Gate R1 repository/CI superato sulla head `f6d24c67b325ec50e61646259c358e45b59bc8a1`: run #1881 SUCCESS, inclusi validator, router regression e suite TAB worker. I test coprono non-mutazione, symlink, file mutato a dimensione invariata, Git config con helper ostili, output overflow, timeout/process-group cleanup, Git assente e diff whitespace. Resta senza hard CPU timeout o isolamento OS; questa validazione non è una prova Termux.

### R2 — Registry di controlli

R2 è implementata nella tranche repository/CI: `static_checks.py` espone ora funzioni pure sui payload già letti in sicurezza (`check_python_syntax_payloads`, `check_json_syntax_payloads`, `scan_secret_payloads`). Il percorso task V1-J/V1-M e il nuovo auditor usano gli stessi parser e lo stesso secret scanner; l'auditor non deve costruire WorkspaceReceipt, ExecutionPlan o LocalPolicy. I controlli path-scope/workspace-integrity restano specifici del lifecycle task. Restano possibili estensioni della classificazione dei file esclusi e della copertura adversarial; il controllo dei path sensibili e il secret scan sono euristici e non sostituiscono scanner professionali.
- [x] Riutilizzare i parser V1-J e lo scanner V1-M tramite funzioni pure su payload, senza task/receipt.
- [x] Sintassi Python/JSON strict e bounded.
- [x] Secret scan redatto con pattern provider ed euristica entropy, limite 100 findings e valori mai riportati.
- [ ] Inventory e policy checks repository-level non eseguibili.
- [x] Distinguere findings, skipped e blocked; file binari/oversized non producono un esito clean.

Gate R2 repository/CI superato sulla head `f6d24c67b325ec50e61646259c358e45b59bc8a1`: run #1881 SUCCESS, 297 test TAB worker, più validator e router regression. Sono presenti fixture positive/negative, redazione, binary/sensitive skip, policy path e limiti. I controlli restano euristici e non equivalgono a SAST/secret scanning completo.

### R3 — Pre-validazione deployment
- [x] `--doctor` read-only per Python, Git e primitive filesystem richieste.
- [x] `--self-test` su repository sintetico temporaneo; nessun task, credenziale o checkout utente coinvolto.
- [x] Bundle/version pin con source commit, package tree SHA-1 Git e blob SHA-1 per ogni modulo Python runtime.
- [x] Manifest deployment e piano di rollback conservativo (mai sovrascrivere una versione esistente; preservare config e dati utente).
- [x] Dry-run che verifica commit/tree/blob e mostra i 27 file/percorsi esatti, senza scrivere o installare.
- [ ] Matrice Termux: versioni Python/Git, path, permessi, symlink, filesystem, timeout e output; richiede una prova autorizzata sul dispositivo.

Runbook rollback previsto per R4: installazione in directory versionata nuova; attivazione separata e solo dopo self-test; rollback ripristinando il puntatore alla versione precedente. Se la nuova versione non è stata attivata, si rimuove esclusivamente la nuova directory versionata verificata. Non si eliminano configurazioni, report, workspace, cache o dati utente.

Gate R3 codice/CI superato sulla head `6e85c880907989b14450497f5d3b123f5f8a002f`: run #1901 SUCCESS, 306 test TAB worker. La CI verifica anche il manifest reale contro il commit/tree/blob pin-nato con history completa e il limite hard dell'output Git del dry-run. Sono validati doctor/self-test, pin Git commit/tree/blob e dry-run sintetico. La matrice Termux e la review finale restano aperte. Nessuna prova su telefono implicita.

### R4 — Prova controllata su Termux

Richiede autorizzazione esplicita separata dell'utente.
1. Inventario read-only del dispositivo e verifica spazio/checkout.
2. Backup dei soli file eventualmente interessati.
3. Dry-run e confronto hash.
4. Installazione in directory versionata separata, senza sovrascrivere checkout o configurazioni.
5. Self-test sintetico.
6. Un audit read-only su repository scelto esplicitamente.
7. Raccolta esito e rollback immediato se un invariant fallisce.

Gate R4: output device osservato, hash/versione registrati, nessuna modifica inattesa e rollback provato.

### R5 — Uso quotidiano e report privati

Solo dopo R4: persistenza atomica in area privata TAB fuori dal checkout, retention configurabile, consultazione e cleanup espliciti. Nessun upload remoto automatico.

### R6 — Estensione allo sviluppo controllato

Solo dopo auditor stabile: tool devtools con profili di test/build fissi, cwd fissa, ambiente allowlist, timeout/output bounded e process-group cleanup. Non esporre shell libera. La scrittura workspace rimane separata dall'audit.

Goose resta disabilitato finché i gate di invocazione/esecuzione e il trust model non siano rivalutati con review e autorizzazione separate.

## Implementazione R1 presente nel branch\n\n`coordination/worker/readonly_auditor.py` espone un audit one-shot e non importa moduli del lifecycle TAB. Usa Git per `rev-parse`, status porcelain NUL-delimited, `diff --check`, `diff --stat` e log breve; non effettua fetch/push o operazioni remote. La scansione filesystem esclude `.git` e directory cache/build note, rifiuta symlink e file speciali, applica limiti di 5.000 file, 10.000 directory, profondità 64, 50 MiB complessivi, 1 MiB/file e 10 MiB aggregati per parser. La scansione segreti è euristica e limitata a 100 findings redatti. Il report include commit, stato Git, inventory, limiti, checks, policy-path findings e invarianti di non-esecuzione/non-mutazione.\n\nLimiti ancora aperti: il processo Python/parser non ha hard CPU timeout; la scansione non è un SAST completo; i controlli V1-J non sono ancora riutilizzati direttamente; la directory `.git` e le directory generate esplicitamente escluse non vengono ispezionate; `diff --check` con exit nonzero produce finding senza distinguere tutte le cause. Nessuna prova Termux è stata eseguita.\n\n## Implementazione R1 presente nel branch

`coordination/worker/readonly_auditor.py` espone un audit one-shot e non importa moduli del lifecycle TAB. Usa Git per `rev-parse`, status porcelain NUL-delimited, `diff --check`, `diff --stat` e log breve; non effettua fetch/push o operazioni remote. La scansione filesystem esclude `.git` e directory cache/build note, rifiuta symlink e file speciali, applica limiti di 5.000 file, 10.000 directory, profondità 64, 50 MiB complessivi, 1 MiB/file e 10 MiB aggregati per parser. La scansione segreti è euristica e limitata a 100 findings redatti. Il report include commit, stato Git, inventory, limiti, checks e invarianti di non-esecuzione/non-mutazione.

Limiti ancora aperti: il processo Python/parser non ha hard CPU timeout; la scansione non è un SAST completo; i controlli V1-J non sono ancora riutilizzati direttamente; la directory `.git` e le directory generate esplicitamente escluse non vengono ispezionate; `diff --check` con exit nonzero produce finding senza distinguere tutte le cause. Nessuna prova Termux è stata eseguita.

### Bundle R3 attualmente pin-nato

Il manifest `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-10.json` è aggiornato alla versione `2026.12.10-r3.2`: pinna il source commit `9c3f64ab18844d2f645a200c20a463f541471d43`, il tree Git `21c5d0012d7c38883c00379f2221c8af3619628a` e 27 moduli Python runtime con Git blob SHA-1 (358.257 byte complessivi). Il verificatore `scripts/tab_auditor_deploy.py` resta dry-run-only. Per R4 è stato aggiunto `scripts/tab_auditor_install.py`: installazione esplicita in nuova directory sotto HOME, verifica dei blob, directory 0700 e file 0600; non attiva la versione né modifica configurazioni o checkout.

## Strategia di test e pre-validazione

Ogni tranche richiede unit test isolati e fixture sintetiche, test adversarial sui confini filesystem/processi, test di non-mutazione (hash snapshot, Git status/HEAD e file sentinel prima/dopo), validator repository e suite TAB complete, CI associata alla head esatta, review del diff e dei limiti residui, runbook e rollback aggiornati.

Un test CI non prova compatibilità Termux; un self-test non prova il comportamento su un checkout reale; un audit riuscito non prova assenza assoluta di segreti o vulnerabilità.

## Rischi e mitigazioni

| Rischio | Mitigazione V1 |
|---|---|
| Git config o helper ostili | env allowlist, config disabilitata, argv fissi, no remote/network |
| Symlink/path race | lstat, no-follow, inode e metadata recheck, root canonica |
| Output/process runaway | timeout, output cap, process group |
| Repository enorme | limiti file/byte/profondità e stato skipped |
| Falsi positivi/negativi secret scan | euristiche dichiarate, redazione, nessuna garanzia assoluta |
| Parser pathological input | limiti input; test adversarial; niente import/exec |
| Report con dati sensibili | stdout locale, findings redatti, nessuna persistenza/upload V1 |
| Falsa percezione di sandbox | dichiarazione esplicita: stesso UID, nessun isolamento OS |

## Non-obiettivi

Non è un task executor, coding agent o CI runner. Non invoca Goose o modelli. Non acquisisce né usa credenziali, calendari, Mindwtr, database personali o dati applicativi; i file con nomi credential-shaped sono segnalati e non aperti. Gli altri file regolari vengono letti solo in memoria per i controlli statici e non sono copiati nel report. Non installa pacchetti, modifica shell profile, processi, porte o configurazioni. Non effettua fetch/push, commit, PR, merge o deploy. Non sostituisce review umana, SAST/DAST completi o secret scanning professionale.

## Criterio di completamento del workstream

TAB Read-Only Auditor è operativo solo quando R1–R4 sono superate. R0 e CI verde da sole significano soltanto roadmap documentata e codice pre-validato nel repository; non significano installato o operativo sul telefono.

## Registro operativo R4 — 10 dicembre 2026

Autorizzazione utente ricevuta per installazione e verifica del solo auditor, in directory separata/versionata. Restano esclusi Goose, task, bridge invocation, router, claim, polling, shell arbitraria, pubblicazione e merge.

### Evidenze Termux

- Python 3.14.8 e Git 2.56.1; spazio disponibile rilevato 47 GB.
- Checkout originale `~/termoose`: HEAD `f037124555822b59598aed84946e3d575c47e35b`, detached; quattro file untracked preesistenti (`--policy`, `--repo`, `--task-ref`, `plan`) preservati.
- Clone di controllo separato in `~/.cache/termoose-auditor-r3.1-source/git`; il commit runtime pin-nato `c152929f5b321c6762c8ef242b40011bd216397c` è stato verificato e checkoutato senza modificare il checkout originale.
- `--doctor`: passed su Python, Git e primitive filesystem richieste.
- `--self-test`: passed; fixture Git temporanea rimossa, HEAD/index/source invariati.
- Primo audit di `~/termoose`: status `blocked`; HEAD e stato Git rilevati; quattro file untracked sopra indicati; Python syntax 74 file e JSON syntax 17 file passed; `git diff --check` passed. Sono emersi candidati secret-scan (valori redatti) e un file binario non sottoposto a secret scan. Nessun file del checkout è stato modificato.
- I quattro finding `private-key` in due test erano fixture sintetiche intenzionali ma incomplete (solo intestazione). Il pattern è stato ristretto a blocchi PEM completi con body e footer; i test costruiscono ora blocchi sintetici completi a runtime, senza incorporare l'intestazione completa nel sorgente. Un test dedicato verifica che una sola intestazione incompleta non sia classificata come chiave.
- Corretto il report: i file binari restano inventariati, ma bloccano esplicitamente `secret-scan`; `inventory.skipped` conta soltanto i file saltati dall'inventario. Aggiunto riepilogo `secret_scan.scanned_files/skipped_binary_files`.
- I candidati `high-entropy-token` non sono stati soppressi indiscriminatamente: richiedono ancora triage basato su path/line/rule, senza mostrare o copiare i valori.

### Chiarimento sul pin e sugli strumenti di deployment

Il manifest e gli strumenti `scripts/tab_auditor_deploy.py` / `scripts/tab_auditor_install.py` appartengono al branch di lavoro che contiene il deployment workflow. Il primo clone Termux è stato portato sul commit runtime `c152929...`, perciò non conteneva i successivi strumenti di deployment. Il manifest aggiornato r3.2 pinna il runtime commit `9c3f64...`: per dry-run e installazione il clone di controllo deve tornare al branch di lavoro più recente, che contiene sia gli strumenti sia l'oggetto Git pin-nato.

### Stato R4 al momento della revisione

- [x] Inventario read-only e preflight ambiente.
- [x] Doctor e self-test.
- [x] Audit del checkout scelto; risultato blocked, non clean.
- [x] Correzione del report binary-skip e fixture PEM sul branch repository.
- [x] Installer versionato aggiunto al repository: scrittura solo sotto HOME, destination nuova, directory 0700, file 0600, verifica Git blob e nessuna attivazione.
- [x] CI installer e regressioni PEM/binary-skip: run #1932 SUCCESS, 312 test TAB worker.
- [x] Dry-run del bundle r3.2 su Termux.
- [x] Installazione nella directory versionata.
- [x] Doctor/self-test e audit dalla directory installata.
- [x] Verifica hash, modalità e registrazione dell'esito.
- [x] Triage redatto dei candidati high-entropy eseguito; alcuni casi sono probabili falsi positivi ma non sono stati allowlistati.\n- [ ] Risoluzione dei candidati ambigui/credential-context e nuovo audit; il risultato attuale resta `blocked`.

L'installazione della versione `2026.12.10-r3.2` è stata completata nella directory privata versionata; la versione non è stata attivata come comando predefinito e non sono state modificate configurazioni. Nessuna modifica al checkout originale o ai dati utente. I gate Goose invocation/execution restano chiusi.


### Triage redatto dei candidati high-entropy

Il primo audit dalla directory installata ha restituito `blocked` per un file binario non sottoposto alla scansione testuale e `failed` per candidati `high-entropy-token`. Il file `archive/recovered-2026-11-22/router-last-tested.py.gz` è stato decompresso esclusivamente in memoria con limite 1 MiB: 23.356 byte, nessun finding. Rimane quindi il triage dei candidati nei file testuali.

È stato aggiunto `--triage-secrets PATH`:
- riutilizza lo stesso inventario no-follow, i limiti e i comandi Git read-only dell'auditor;
- esamina solo candidati high-entropy già individuati dalla stessa regex euristica;
- emette path, linea, lunghezza, entropia arrotondata, classi di caratteri e indicatori di contesto credenziale/documentazione;
- non emette né salva il valore, né hash/fingerprint del candidato;
- classifica il contesto come `credential-context`, `documentation-or-fixture-context` o `ambiguous-context`. La classificazione è un indizio, non una decisione automatica di sicurezza;
- limita il risultato a 500 candidati e non crea file; non modifica checkout, indice Git o configurazioni.

Esempio:
```bash
python -m coordination.worker.readonly_auditor --triage-secrets "$HOME/termoose"
```

Nessuna allowlist automatica viene generata. I casi documentali/test possono essere proposti per un'eventuale allowlist puntuale solo dopo revisione; i casi con contesto credenziale richiedono verifica e rotazione se si accerta che il valore sia reale. La nuova modalità ha superato la CI sulla head `d8e8b1b0e77e737c43a0151ac52c460065f2e523`: run #1945 SUCCESS, repository validation passed, router regression 110 test e TAB worker suite 314 test. L'uso sul dispositivo resta subordinato al refresh controllato del clone installato e alla verifica del report redatto.


### Esito successivo del triage strutturale

Dopo il report iniziale (134 candidati, nessun valore incluso), sono state effettuate verifiche read-only aggiuntive:

- I candidati nelle righe 5 e 7 di `.github/workflows/validate.yml` corrispondono ai valori degli elenchi YAML `branches` per `push` e `pull_request`; la verifica del contesto non ha trovato riferimenti espliciti a `secrets.*`, `vars.*`, `github.*` o `env.*` nelle righe esaminate. Sono falsi positivi probabili.
- Il candidato `credential-context` in `docs/manifest.json` ricade strutturalmente nell'array top-level `documentation`, composto da stringhe descrittive. Non sono state rilevate chiavi JSON con nomi indicativi di credenziali. È un falso positivo probabile dovuto al contesto testuale, non un caso certificato.
- Non è stata creata alcuna allowlist e nessuna regola high-entropy è stata soppressa.
- Il report del triage resta quello redatto `546b7225f2e74dfb88341cdac070ea75`; i 134 candidati non sono tutti chiusi dal solo controllo strutturale.

**Esito:** audit ancora `blocked`; restano candidati ambigui da risolvere e il file binario non sottoposto alla scansione testuale. Nessun valore è stato stampato o persistito. Checkout, index, configurazioni e dati utente sono rimasti invariati; Goose e task non sono stati invocati. Dettagli in [TAB_SECRET_TRIAGE_2026-12-10.md](TAB_SECRET_TRIAGE_2026-12-10.md).


### Integrazione triage strutturale — verifica mirata successiva

Una verifica read-only aggiuntiva sul checkout Termux ha approfondito la riga 189 di `docs/manifest.json` senza esporre valori:
- la riga appartiene al campo top-level `notes` (16.140 caratteri, 24 sequenze candidate);
- la sequenza 19 è un riferimento path-like di 47 caratteri, con due segmenti e separatori; non presenta forma URL, SHA-1/SHA-256 esatto, assegnazione di variabile d'ambiente o sintassi chiave/valore;
- la parola che aveva attivato il contesto credenziale è nella finestra testuale più ampia, non nella frase immediatamente contenente il candidato;
- il caso è un probabile falso positivo contestuale, ma resta non confermato e non viene allowlistato;
- le altre sequenze in `notes` non sono state tutte verificate semanticamente una per una.

Le due stringhe candidate dell'array `documentation` alla riga 79 non presentano indicatori di contesto credenziale. I candidati delle righe 5 e 7 del workflow sono valori degli elenchi YAML `branches`.

Il triage aggiornato è documentato in `docs/TAB_SECRET_TRIAGE_2026-12-10.md`. **R4 resta incompleta e l'audit resta blocked**: candidati high-entropy non tutti chiusi e file gzip non scansionato dal percorso ordinario. La decompressione in memoria già effettuata non ha prodotto finding, ma non cambia lo stato del controllo ordinario. Nessuna allowlist, modifica al checkout Termux, invocazione Goose o task.


### Secret scan — bounded gzip text support

Il branch aggiunge la scansione in memoria dei payload gzip UTF-8:
- solo file con suffisso `.gz` e magic header valido;
- massimo 1 MiB decompresso per archivio e 10 MiB aggregati, senza superare il budget del secret scanner;
- decompressione limitata a `MAX_FILE_BYTES + 1`/budget residuo, senza estrazione su disco;
- payload gzip malformati, troppo grandi, con NUL o non UTF-8 restano skipped e mantengono il gate bloccato;
- i finding riportano il path dell'archivio e la linea del payload decompresso; il report conta `compressed_files_scanned`.

Test di regressione includono token sintetico in gzip, gzip malformato, superamento del limite per-file e limite aggregato anti-decompression-bomb. Push CI run #1959 (`48668547223`) SUCCESS: validator repository, router regression e 317 test TAB.

La versione installata su Termux resta `2026.12.10-r3.2` e non contiene questa modifica. Il nuovo codice non è stato installato o attivato sul dispositivo. Un bundle successivo e una nuova autorizzazione R4 saranno necessari prima della verifica device. Anche dopo il refresh, i candidati high-entropy testuali dovranno essere risolti senza allowlist generalizzate; l'audit non è ancora clean.


### Bundle R3.3 pronto per preflight, non installato

È stato preparato il manifest versionato `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-10-r3.3.json` per includere il codice gzip scanner:
- versione: `2026.12.10-r3.3`;
- source commit pin: `4dde62861ea56aeed26d73404f9ac6c8bf5c85e7`;
- package tree Git SHA-1: `2cc61e8dc97e13f1f0be712cdb9b4b4741da7ce5`;
- 27 moduli Python, 365.823 byte complessivi, con Git blob SHA-1 per file;
- il manifest r3.2 resta conservato come evidenza della versione installata il 10 dicembre; il nuovo r3.3 è stato aggiunto a `docs/manifest.json`.

Il bundle è stato generato dai blob e dal tree Git del commit pin-nato; deve ancora superare il dry-run/install-preflight su Termux. Nessuna installazione o attivazione è stata eseguita. La versione presente sul dispositivo resta r3.2 finché l'utente non autorizza un nuovo R4.


### CI finale del branch e del PR

Sulla head `0d161668ab492fb11f413c7d286bfd1e72460dd8`:
- push run #1970, ID `48669107954`: SUCCESS;
- pull_request run #1971, ID `48669113292`: SUCCESS;
- repository validation: passed;
- router regression: 110 test OK;
- TAB worker suite: 317 test OK;
- `test_checked_in_bundle_manifests_match_their_pinned_source_trees` verifica sia il bundle r3.2 sia il nuovo r3.3, inclusi commit/tree/blob pin e dimensioni.

La base della PR #148 resta `feat/tab-android-readonly-protocol-20261209`; PR aperta, draft e non merged. Nessuna modifica a `main`.


---

## R3.3 reconciliation — 11 dicembre 2026

Questo addendum **supersede** la sezione precedente "Bundle R3.3 pronto per preflight, non installato" e la frase che indicava r3.2 come versione presente sul dispositivo. La sezione precedente resta conservata come fotografia del momento in cui fu scritta.

### Evidenza repository più recente

- Il corpo aggiornato della PR #148 registra l'installazione del bundle `2026.12.10-r3.3` nella directory versionata e l'esecuzione di doctor/self-test/audit dalla directory installata.
- Il report redatto [TAB_SECRET_TRIAGE_R3_3_2026-12-11.md](TAB_SECRET_TRIAGE_R3_3_2026-12-11.md), ID `1803d33030ab40a289a4398d8312f494`, dichiara di essere stato prodotto usando il bundle installato r3.3. La registrazione indica 237 file, 54 directory, 1.832.660 byte, 134 candidati high-entropy su 96 righe, un gzip analizzato in memoria e nessun file binario saltato.
- L'esito non è clean: `secret-scan=failed`, stato complessivo `findings`. I candidati ambigui non sono tutti semanticamente chiusi; nessuna allowlist o soppressione generale è stata aggiunta. Il report non contiene valori, hash o fingerprint dei candidati.
- Il bundle è pin-nato al source commit `4dde62861ea56aeed26d73404f9ac6c8bf5c85e7`, tree `2cc61e8dc97e13f1f0be712cdb9b4b4741da7ce5`, 27 moduli e 365.823 byte.

### Provenienza e limiti

Queste sono evidenze registrate nel repository e nel corpo della PR #148, non una nuova verifica del dispositivo in questo aggiornamento. Questo run non ha interrogato Termux, letto valori candidati, eseguito l'auditor sul telefono, installato/aggiornato/attivato bundle o modificato processi, servizi, configurazioni o checkout Android. Lo stato runtime corrente non viene inferito da report storici.

La head PR #148 verificata prima di questo addendum era `f5012f3e5441f137571bc480d9b09aea03376663`; push CI [#1978](https://github.com/FrancescoCognome/termoose/actions/runs/48675798290) e pull_request CI [#1979](https://github.com/FrancescoCognome/termoose/actions/runs/48675804665) risultavano success entrambe su quella SHA. Il nuovo commit documentale deve ricevere una nuova CI prima che la head aggiornata sia dichiarata validata.

I gate `GOOSE_INVOCATION_GATE_PASSED` e `GOOSE_EXECUTION_GATE_PASSED` restano entrambi `False`. Il risultato R3.3 non autorizza Goose, task remoti, claim, polling, pubblicazione o deployment.

---

## Bundle R3.4 — structural secret-candidate classifier (11 December 2026)

### Scope

R3.4 packages the structural classification change validated in the TAB worker code. Compared with the R3.3 runtime pin, the only changed file inside the 27-module runtime package is `coordination/worker/static_checks.py`; the other changes in this tranche are tests and documentation.

The classifier uses same-line syntax and narrowly recognized structural cues to distinguish repository references, Git refs/identifiers, and explicit synthetic fixtures from generic high-entropy strings. A candidate is suppressed only when its byte-safe span falls inside the recognized field value itself; an unrelated reference field elsewhere on the same line cannot suppress it. UTF-8 prefixes are accounted for when mapping byte offsets to decoded character offsets. Explicit credential assignments and dedicated V1-M secret signatures remain findings; ambiguous candidates remain findings. No entropy threshold was lowered and no path/value allowlist was introduced.

### Immutable bundle pin

- Manifest: [TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-11-r3.4.json](../deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-11-r3.4.json).
- Version: `2026.12.11-r3.4`.
- Source code commit: `647433d03b6fa290b8d069aa670d68264c795d9d`.
- Runtime package tree Git SHA-1: `31a7a7c11bb220c8b346cea0f5e5b0e2c979f514`.
- Runtime files: 27.
- Total runtime bytes: 370,212.
- Changed runtime module: `coordination/worker/static_checks.py` (26,295 bytes); the other 26 module blob pins are carried forward unchanged from R3.3.

The source commit is the final reviewed runtime-code commit; the manifest is updated afterward and does not change the pinned runtime source. Regression coverage includes an unrelated reference field on the same line and a non-ASCII UTF-8 prefix.

### Pre-validation and deployment boundary

The runtime-code commit `647433d03b6fa290b8d069aa670d68264c795d9d` is pinned by the manifest. The final PR head before this documentation refresh, `1c6ea5feef62a38b3ff2c32f0e8e102857145813`, passed push CI #2034 and pull-request CI #2035: repository validation passed (including the R3.4 manifest/source-tree dry-run regression), router regression passed (110 tests), and the TAB worker suite passed (322 tests). The additional regression cases verify that an unrelated same-line reference field cannot hide a candidate and that UTF-8 prefixes do not misalign candidate spans.

R3.4 is **prepared in the repository, not installed or activated on Termux**. The device remains on the previously installed inactive R3.3 directory until a separate R4 authorization. The next device sequence, after CI succeeds, is limited to dry-run, explicit installation into a new versioned directory, doctor, self-test and a read-only audit/triage. It must not overwrite R3.3, activate a default command, change shell configuration, invoke Goose, claim tasks, poll remote work or execute tasks.

The existing Termux checkout and four pre-existing untracked files remain outside this repository-only change. The historical R3.3 report is not retroactively altered; only a new device report can establish whether the new classifier changes the audit result. R3.4 CI does not establish Termux compatibility or prove the repository secret-free.

The Goose invocation and execution gates remain closed. Installation and device verification require separate explicit user authorization.


---

## R4 Termux installation and verification — 11 December 2026

This addendum supersedes the preceding statement that R3.4 was prepared but not installed. The earlier section remains as the repository state before the separately authorized device step.

### Installation

- Bundle `2026.12.11-r3.4` installed at `~/.local/opt/termoose-auditor/2026.12.11-r3.4`.
- Source commit: `647433d03b6fa290b8d069aa670d68264c795d9d`; package tree: `31a7a7c11bb220c8b346cea0f5e5b0e2c979f514`.
- 27 modules / 370,212 bytes; directory mode `0700`, file mode `0600`.
- Installer result `installed`; activation `not-performed`. R3.3 was not overwritten.
- `--doctor` and `--self-test` both passed on Termux (Python 3.14, Git 2.56.1).

### Device audit and triage

- Read-only audit report `b1d1cd4f431b436b8e531a4ecb5f9fc2`, generated 2026-12-11 17:54:04 UTC: 237 files, 54 directories, 1,832,660 bytes; inventory skips 0.
- Seven checks passed: Git read-only, filesystem, inventory, diff-check, Python syntax (74 files), JSON syntax (17 files), and policy paths.
- Secret scan remained failed with 48 redacted `high-entropy-token` findings. One gzip was scanned in memory; no binary files were skipped. Overall status is `findings`, not clean.
- Triage report `13124503b6a04190bac10429c8037814`, generated 17:54:36 UTC: 134 candidates on 96 source lines; 237 files and one gzip scanned; no truncation or limit reached; candidate values excluded.
- The 134 candidates have no `credential_context=true` entry. The same candidate set on this exact device snapshot was contextually reviewed: matches correspond to repository/documentation references, historical model/dependency paths, Git refs/integrity identifiers, TAB configuration/endpoint constants, static-check patterns and synthetic test fixtures. No credential/authentication material was identified in the reviewed contexts.
- This contextual review does not suppress the 48 scanner findings. No allowlist, suppression, regex relaxation or entropy-threshold reduction was introduced. The scan remains heuristic and non-exhaustive.

### Checkout integrity and execution boundary

The checkout remained at `f037124555822b59598aed84946e3d575c47e35b`; only the four pre-existing untracked entries (`--policy`, `--repo`, `--task-ref`, `plan`) were reported and preserved. Both reports record no repository mutations, no network use, no Goose invocation and no execution. R3.4 remains installed but inactive. No configuration, runtime service or checkout was changed. Goose invocation and task-execution gates remain closed.

Detailed redacted device record: [TAB_READ_ONLY_AUDITOR_R3_4_TERMUX_2026-12-11.md](TAB_READ_ONLY_AUDITOR_R3_4_TERMUX_2026-12-11.md).


---

## Stato aggiornato R4 e gate successivi — 11 dicembre 2026

### R4 — evidenze verificate su Termux

La registrazione dettagliata è in [TAB_READ_ONLY_AUDITOR_R3_4_TERMUX_2026-12-11.md](TAB_READ_ONLY_AUDITOR_R3_4_TERMUX_2026-12-11.md).

- [x] Installazione R3.4 in directory versionata nuova, senza sovrascrivere R3.3: 27 moduli, 370.212 byte, directory 0700, file 0600; attivazione non eseguita.
- [x] `--doctor` e `--self-test` superati.
- [x] Audit read-only del checkout scelto e triage redatto: report `b1d1cd4f431b436b8e531a4ecb5f9fc2` e `13124503b6a04190bac10429c8037814`.
- [x] HEAD del checkout invariato (`f037124555822b59598aed84946e3d575c47e35b)); i quattro file untracked preesistenti preservati.
- [ ] Audit clean: non raggiunto. Il secret scan segnala ancora 48 finding euristici; la revisione contestuale dei 134 candidati non ha identificato materiale di autenticazione, ma i finding restano nel report e non sono stati soppressi.
- [x] Prova di rollback R3.4: completata su autorizzazione esplicita. Il comando guarded ha restituito `ROLLBACK_OK: rimossa solo R3.4; R3.3 e configurazioni non toccate`. R3.4 non era stata attivata.
- [ ] Verifica indipendente post-rollback di R3.3: non ancora eseguita.

**Valutazione gate:** installazione, verifiche funzionali e rollback R3.4 completati. Il rollback sub-gate è superato in base all'output fornito dal dispositivo; resta una verifica indipendente di R3.3. Il gate R4 complessivo rimane aperto finché non è definito/accettato il criterio per i 48 finding euristici residui e non è verificata la conservazione di R3.3. Non dichiarare l'audit clean.

### CI della head repository

La head PR `700b5321b7fb4c9cd2e9b5e24afb5abef9e395f9` ha superato entrambi gli eventi:
- Push run #2044: SUCCESS.
- Pull-request run #2045: SUCCESS.

La PR #148 resta open/draft/non-merged, base invariata su `feat/tab-android-readonly-protocol-20261209`; nessuna modifica a `main`.

### R5 — report privati: non avviata

R5 dipende dalla chiusura del gate R4. Non implementare ancora persistenza, retention o cleanup dei report. Prima occorre:
1. verificare in modo read-only che R3.3 sia ancora presente e superi `--doctor` e `--self-test`;
2. decidere se mantenere l'esito secret-scan `findings` come condizione di blocco oppure definire un criterio di accettazione documentato, senza allowlist generalizzate o riduzione della soglia;
3. aggiornare la matrice Termux e registrare il gate R4 finale.

### R6 — sviluppo controllato: non avviata

R6 resta subordinata a R4 e R5 secondo la sequenza approvata. Non abilitare shell libera, Goose, task remoti o devtools in questa tranche. I gate `GOOSE_INVOCATION_GATE_PASSED` e `GOOSE_EXECUTION_GATE_PASSED` restano chiusi.


### Addendum rollback R3.4 — 11 dicembre 2026

L'utente ha autorizzato esplicitamente il rollback limitato alla directory versionata R3.4. Il comando di Termux ha restituito:

```text
ROLLBACK_OK: rimossa solo R3.4; R3.3 e configurazioni non toccate
```

La prova di rollback R3.4 è quindi completata sulla base dell'esito fornito dal dispositivo. R3.4 non era stata attivata. Nessun altro percorso o configurazione è stato interessato dal comando. La verifica indipendente post-rollback di R3.3 resta da eseguire.

Il rollback chiude il relativo sotto-gate, non l'intero R4: restano i 48 finding high-entropy non soppressi del precedente audit e la decisione documentata sul loro trattamento. Il report dettagliato è aggiornato in [TAB_READ_ONLY_AUDITOR_R3_4_TERMUX_2026-12-11.md](TAB_READ_ONLY_AUDITOR_R3_4_TERMUX_2026-12-11.md). Goose invocation ed execution restano disabilitati.


### Verifica post-rollback R3.3 e CI — 11 dicembre 2026

La verifica read-only della versione conservata R3.3 è stata eseguita dall'utente dopo il rollback di R3.4:
- `--doctor`: `passed`; Python 3.14, Git 2.56.1 e tutte le primitive filesystem/process-group richieste disponibili.
- `--self-test`: `passed`; synthetic Git init, sintassi Python/JSON, secret-scan, ripetibilità read-only e invarianti HEAD/index/source superati. Fixture temporanea rimossa.
- Entrambi i report indicano `execution=not-performed`, `goose=not-invoked`, `network=not-used`, `repository_mutations=none`.

La verifica conferma il funzionamento di R3.3 dopo la rimozione di R3.4. Non è stato eseguito un nuovo audit completo del checkout e non cambia l'esito precedente: 48 finding euristici high-entropy restano non soppressi; lo stato dell'ultimo audit rimane `findings`, non clean. La decisione sul criterio di accettazione di tali finding resta aperta.

Sulla head precedente `ccb4190c661d4b64521c75e2251833d0ee955e75`:
- Push CI #2050: SUCCESS.
- Pull-request CI #2051: SUCCESS.

Questi run verificano la head `ccb4190c661d4b64521c75e2251833d0ee955e75`; i successivi aggiornamenti documentali richiederanno CI sulla nuova head. R3.4 è stata rimossa e non attivata; R3.3 resta la versione conservata e verificata. Goose invocation/execution restano chiusi.


## Decisione esplicita sul rischio residuo e chiusura R4 — 11 dicembre 2026

L'utente ha approvato il criterio di accettazione proposto. Questa sezione è la decisione operativa corrente e **supersede** le precedenti note che lasciavano aperta la decisione sui 48 finding o subordinavano R4 a un audit `clean`.

### Criterio di accettazione

R4 si considera completata con rischio residuo esplicitamente accettato, non con esito secret-scan pulito, perché sono soddisfatte congiuntamente queste condizioni:

1. Installazione versionata R3.4, verifiche e rollback limitato sono stati eseguiti; R3.4 non è mai stata attivata ed è stata rimossa.
2. La versione conservata R3.3 ha superato `--doctor` e `--self-test` dopo il rollback.
3. I 134 candidati del triage (96 righe) sono stati sottoposti a revisione contestuale redatta sullo snapshot Termux; nei contesti esaminati non è stato identificato materiale di autenticazione.
4. I 48 finding high-entropy del report automatico restano integralmente registrati e non soppressi. Non sono state introdotte allowlist, eccezioni per path/valore o riduzioni di soglia.
5. Il report mantiene lo stato `findings`, non `passed/clean`. La revisione contestuale riduce l'incertezza sui candidati esaminati, ma non dimostra che il repository sia privo di segreti o vulnerabilità.

### Rischio accettato e condizioni di riapertura

Si accetta il rischio residuo di falsi positivi e falsi negativi dello scanner euristico, limitatamente allo snapshot e ai candidati effettivamente revisionati. Qualsiasi nuovo audit con candidati aggiuntivi, modifiche del checkout o finding non coperti da questa revisione **non** è automaticamente accettato: i nuovi candidati devono essere triagiati e revisionati prima di estendere l'accettazione. Un candidato con contesto di credenziali/autenticazione, un valore non spiegato, un finding non revisionato o un'anomalia d'integrità riapre il gate e richiede indagine. Non si deve mai trasformare questa decisione in una soppressione automatica del secret scan.

### Stato e tranche successive

- [x] R3.4 rollback completato; R3.4 rimossa e mai attivata.
- [x] R3.3 post-rollback `--doctor` e `--self-test` superati.
- [x] Revisione contestuale dei 134 candidati registrata; nessun materiale auth identificato nei contesti esaminati.
- [x] Accettazione esplicita del rischio residuo dei 48 finding, mantenuti visibili e non soppressi.
- [x] **Gate R4 chiuso con rischio residuo accettato; audit non clean.**
- [ ] R5 — persistenza privata dei report: ora sbloccata per progettazione/implementazione repository-only, con test e CI; installazione o attivazione su Termux richiederà autorizzazione separata.
- R6 resta subordinata alla stabilizzazione e validazione di R5; Goose invocation/execution restano chiusi e non sono autorizzati da questa decisione.

Questa decisione non autorizza nuovi comandi sul dispositivo, attivazione di bundle, Goose, task, rete applicativa, pubblicazione o merge. La base PR resta invariata.


### R5 — prima tranche implementata nel repository (11 dicembre 2026)

La decisione R4 sopra riportata sblocca R5. È stata aggiunta una prima implementazione repository-only:

- `coordination/worker/audit_report_store.py`: store fisso `$HOME/.termoose/audits/`, directory 0700 e file 0600, ownership corrente, no-follow, hardlink count 1, JSON strict/bounded, limite 4 MiB/report, 64 MiB aggregati e 1.000 report, scrittura temporanea fsync e pubblicazione atomica senza overwrite.
- CLI auditor: `--persist-report` esplicito (solo con audit), `--list-reports`, `--show-report ID`, `--delete-report ID`, `--prune-reports --retention-days N`. Default stdout-only invariato; nessun cleanup automatico; storage disgiunto dal checkout; retention manuale 1–3650 giorni.
- Doctor esteso alle primitive dir_fd per mkdir/link/unlink/stat e fsync; self-test ora verifica round-trip, permessi, listing e cancellazione esplicita su HOME sintetica temporanea.
- Test dedicati per opt-in, permessi, symlink, collisioni/no-overwrite, checkout overlap, JSON corrotto/oversized, retention e comandi di consultazione/cancellazione.
- Bundle R3.5: source commit `21624cc8e4eb9c5b5f360943da97e8d394fc1c14`, worker tree `7c790bfa4c97ca9656bfc8a73a9b85d3ed9d9388`, 28 moduli / 392.110 byte; il manifest è incluso nei test dry-run del deployer.
- CI sulla head di implementazione/test sintetici precedente all'aggiunta del manifest: push #2104 e pull_request #2105 SUCCESS. La head corrente, che aggiunge bundle R3.5 e regressione del deployer, deve completare CI prima di considerare R5 validata.

**Stato R5:** implementazione repository e CI superate sulla head `9c868f525787a19082ff45090e9a638cc05e00b7`: push #2127 SUCCESS e pull_request #2128 SUCCESS. Il bundle R3.5 è verificato dal dry-run regression test. Nessuna installazione o attivazione Termux eseguita. La sola tranche residua è la prova device, che richiede autorizzazione separata e sarà limitata a dry-run, installazione versionata non attiva, doctor/self-test e storage sintetico; nessun nuovo audit del checkout. R6 resta subordinata alla verifica device R5; i gate Goose restano chiusi.


## R3.5 Termux — riconciliazione dei pin e revisione R3.5.1 — 11 dicembre 2026

La prima installazione device etichettata R3.5 è stata completata e ha superato doctor/self-test, ma il manifest utilizzato proveniva dal checkout del commit `21624cc8...` e puntava ancora al runtime precedente `fe087ca1...`. Il controllo del tree sul dispositivo ha confermato che il commit `21624cc8...` contiene invece il worker tree `7c790bfa...`.

Il manifest corrente del branch PR #148 è stato verificato separatamente e pinna:
- source commit `21624cc8e4eb9c5b5f360943da97e8d394fc1c14`;
- worker tree `7c790bfa4c97ca9656bfc8a73a9b85d3ed9d9388`;
- 28 moduli / 392.110 byte.
La prima installazione su Termux contieneva 28 moduli / 390.480 byte e tree `280fc25ffb0889cbf384aefa970664f9d99f1bb4`. La differenza rilevante è nel modulo `audit_report_store.py` (15.369 contro 16.999 byte). Doctor/self-test già superati si riferiscono soltanto al bundle effettivamente installato, non alla revisione corrente.

Per evitare collisioni di versione e non sovrascrivere l'installazione esistente:
- [x] Pubblicato manifest distinto `2026.12.11-r3.5.1`, con source/tree/blob pin correnti.
- [x] Aggiunto il manifest R3.5.1 alla regressione dry-run del deployer.
- [x] Registrata la riconciliazione in [report R3.5.1 Termux](TAB_READ_ONLY_AUDITOR_R3_5_1_TERMUX_2026-12-11.md).
- [ ] Eseguire CI sulla nuova head.
- [ ] Dopo CI verde e nuova autorizzazione, fetch del commit aggiornato nel clone cache, dry-run, installazione in `~/.local/opt/termoose-auditor/2026.12.11-r3.5.1`, doctor e self-test.

La directory R3.5 già installata resta intatta e inattiva. R3.5.1 non è ancora installata. Nessun audit reale, persistenza su HOME reale, attivazione, Goose, task, bridge o router. R6 e i gate Goose restano chiusi.


## R3.5.2 — compatibilità filesystem Termux — 11 dicembre 2026

La verifica device di R3.5.1 ha mostrato che il Python Termux in uso non espone `os.link`. Il doctor precedente terminava con `AttributeError`; la persistenza privata R5 dipende invece da hard-link atomico no-overwrite e non può essere degradata a un rename potenzialmente sovrascrivente.

- [x] Doctor difensivo: assenza di `os.link` → `fs-dir_fd_link=blocked`, report complessivo `blocked`, senza traceback.
- [x] Report store fail-closed prima di creare directory o file se hard-link non disponibile.
- [x] Test regressione per doctor e report store in assenza della primitiva.
- [x] CI push run `48873490708` e pull_request run `48873497496` SUCCESS sulla head `5951ba86c1b9d3383e579b5f522842069e187165`; 341 test eseguiti e superati.
- [x] Bundle R3.5.2 distinto: source commit `5951ba86c1b9d3383e579b5f522842069e187165`, worker tree `824a35b90a5c9541ea0556d184b048bb8eddf8b3`, 28 moduli / 392.511 byte.
- [ ] Dry-run, installazione separata e verifica device R3.5.2, previa autorizzazione esplicita.

R3.5.1 resta installata ma inattiva e la sua verifica doctor/self-test è fallita; nessuna sovrascrittura. R5 non è verificata su Termux: il doctor R3.5.2 deve esporre il blocco e il self-test completo non deve dichiarare successo se il round-trip del report store è impossibile. R6 resta subordinata; i gate Goose restano chiusi.


## R3.5.2 — verifica Termux completata, R5 bloccata dal runtime — 11 dicembre 2026

Questa sezione supersede la checklist R3.5.2 precedente, che indicava ancora dry-run/installazione/verifica come pendenti.

- [x] Dry-run R3.5.2: `passed`; bundle e hash verificati.
- [x] Installazione in directory distinta `~/.local/opt/termoose-auditor/2026.12.11-r3.5.2`: 28 moduli / 392.511 byte, directory `0700`, file `0600`; source commit `5951ba86c1b9d3383e579b5f522842069e187165`, worker tree `824a35b90a5c9541ea0556d184b048bb8eddf8b3`.
- [x] Doctor: comportamento fail-closed confermato; `fs-dir_fd_link=blocked`, stato complessivo `blocked`, nessun traceback.
- [x] Self-test invocato: restituisce `status=blocked` e l'errore `atomic hard-link publication is unavailable on this platform`; non dichiara superato il round-trip del report store.
- [x] R3.5.2 resta inattiva. R3.5.1 resta intatta, installata e inattiva; nessuna sovrascrittura o rimozione.

**Esito:** il codice R3.5.2 e il suo comportamento fail-closed sono verificati su Termux, ma **R5 non è operativa su questo runtime** perché Python 3.14 non fornisce `os.link` con il supporto `dir_fd` richiesto. Non si introduce un fallback a rename/replace, che indebolirebbe la garanzia atomica no-overwrite. Non è stato eseguito alcun audit reale né usata la HOME reale per la persistenza.

Tutti gli output device riportano `execution=not-performed`, `goose=not-invoked`, `network=not-used`, `repository_mutations=none`. Nessuna attivazione, modifica a configurazioni/checkout, task, bridge o router. R6 resta subordinata; i gate Goose invocation/execution restano chiusi.

Dettagli: [report R3.5.2 Termux](TAB_READ_ONLY_AUDITOR_R3_5_2_TERMUX_2026-12-11.md).


## Priorità aggiornata — ciclo ChatGPT/GitHub/Termux (11 dicembre 2026)

La decisione architetturale corrente è descritta in [TAB ChatGPT → GitHub → Termux execution loop](TAB_CHATGPT_GITHUB_TERMUX_EXECUTION_LOOP_2026-12-11.md). Essa sostituisce come priorità di prodotto il completamento di TAB come agente general-purpose: ChatGPT è l'autorità di progettazione e sviluppo e scrive le modifiche; TAB è un worker locale subordinato che riceve task espliciti da GitHub, prepara checkout dedicati, esegue audit/test/build consentiti e pubblica report. Goose è facoltativo e non decide autonomamente requisiti o architettura.

Ordine di lavoro:
1. Fase A: task protocol GitHub, intake one-shot/polling controllato, verifica SHA, checkout dedicato, audit read-only e report su PR draft.
2. Fase B: `tab_devtools` con profili di test/build fissi e bounded.
3. Fase C: publisher Termux con PAT fine-grained dedicato al solo repository, separato da Goose e dai processi di test.
4. Fase D: Goose opzionale dopo apertura separata dei gate, quindi iterazione end-to-end ChatGPT → GitHub → Termux → GitHub → ChatGPT.

R5 report persistence locale non blocca la Fase A: report JSON/Markdown possono inizialmente essere pubblicati nella PR draft. Il blocco `os.link` resta fail-closed e non va aggirato con un rename meno sicuro. Il primo traguardo è un task sintetico non distruttivo, auditato e verificato su Termux, con report pubblicato su branch/PR draft; nessun merge, deployment o modifica di `main`.

Questa priorità non apre i gate Goose, non autorizza task reali o installazioni e non modifica il perimetro di sicurezza esistente. Lo stato effettivo e i criteri di accettazione sono nel documento di ciclo operativo.


## TAB ChatGPT-led execution bridge — stato repository aggiornato (12 dicembre 2026)

Questa sezione supersede le precedenti note della roadmap che indicavano il runner profili o l'integrazione CLI→publisher come non implementati.

La PR #148 contiene ora questi componenti repository-only:
- intake GitHub PR draft `tab:ready` e validazione repository/base/head SHA;
- worktree detached sul commit esatto e auditor trusted separato dal codice PR;
- runner `tab_devtools` con catalogo fisso di profili e limiti di processo/output;
- integrazione del runner in `pr_verifier_cli.py` dietro `--check-profile` e `--execute-checks` espliciti;
- publisher PR integrato dietro `--publish-report`, senza permesso Contents write e senza push del codice;
- test sintetici per intake, worktree, runner, publisher, race e failure modes.

La head `aa97b8b70aae1f9473434f49ee42830cac822dbb` ha superato push CI #2453 (run `48949717937`) e pull_request CI #2454 (run `48949721063`).

Restano fuori dal perimetro implementato: polling PR persistente/bounded, deduplicazione cross-restart, richiesta di profilo dichiarativa nella PR, build Android, capability di implementazione/manutenzione con backup/diff/rollback e upload artefatti. La prima prova device richiede ancora inventario read-only del clone cache, provisioning locale del PAT e autorizzazione esplicita per l'esecuzione del primo profilo. L'esecuzione di test PR è codice non attendibile sotto UID Termux: nessuna sandbox OS è stata dimostrata. Goose resta facoltativo e i gate restano chiusi.


### Nota di sicurezza sul runner dei test — 12 dicembre 2026

La restrizione `GIT_ALLOW_PROTOCOL=file` riguarda soltanto Git. Non equivale a un firewall e non impedisce al codice eseguito nei test di aprire socket o connessioni di rete dirette. L'ambiente ridotto rimuove le credenziali note e limita variabili/path, ma i processi restano sotto lo stesso UID Termux e conservano accesso alle risorse consentite a quell'UID. Fino a quando non sarà dimostrato un confine OS con egress controllato, l'esecuzione di codice PR deve restare un'azione manuale, esplicitamente autorizzata e limitata a sorgenti revisionate; non attivare polling che esegua test automaticamente.


## R3.5.2 — distinzione tra audit base e persistenza R5 su Termux (12 dicembre 2026)

La verifica del codice pin-nato chiarisce la causa del blocco osservato sul dispositivo:

- `audit_report_store.save_report()` usa `os.link(..., src_dir_fd=..., dst_dir_fd=...)` per pubblicare un report completo in modo atomico e senza sovrascrittura. La capability `fs-dir_fd_link` è quindi necessaria alla persistenza R5; non è una dipendenza del normale audit stdout-only.
- `doctor_report()` attualmente aggrega tutte le capability in un unico esito e considera obbligatoria anche `dir_fd_link`. Perciò il doctor restituisce `blocked` anche quando le altre 13 verifiche sono passate.
- `self_test_report()` esegue prima due audit sintetici e verifica HEAD/index/fixture, poi effettua obbligatoriamente il round-trip del report store. Su questo Termux si interrompe al salvataggio sintetico perché il report store non può garantire hard-link no-overwrite. Il self-test completo non può quindi essere dichiarato `passed`.
- `pr_audit.run_trusted_readonly_audit()` avvia invece l'auditor trusted con `--repo`, senza `--persist-report`. Il PR verifier non richiede la persistenza locale R5 per il proprio audit stdout-only; tuttavia il manifest R3.5.2 impone oggi doctor e self-test completi come gate di deployment.

Non va rimosso il check globale né introdotto un fallback a rename/replace. La modifica corretta, se si decide di proseguire con la Fase A senza R5, è una nuova revisione repository-only che separi esplicitamente i profili/capability:
1. profilo `audit-only`: doctor limitato alle primitive realmente usate dall'audit stdout-only e self-test che esercita solo audit sintetico, stabilità di HEAD/index/fixture e non-mutazione;
2. profilo `report-store`: mantiene obbligatoriamente hard-link relativo a directory, round-trip, permessi, collisioni e no-overwrite; resta `blocked` su questo runtime.

La distinzione deve essere espressa nel manifest e nei report, con test che dimostrino che il profilo `audit-only` non può salvare, elencare, eliminare o ripulire report e che l'assenza di `dir_fd_link` non viene mai presentata come compatibilità R5. Il bundle R3.5.2 già installato non va patchato né riutilizzato con gate aggirati: serve una nuova versione pin-nata e una nuova installazione autorizzata, in directory distinta.

La CI della head PR `a98848ca8f8a7ab4e65e0b3379e768ef465fd2b4` è stata verificata: push run `48968151905` e pull_request run `48968157045`, entrambi SUCCESS; il job Static validation ha completato validazione manifest/sintassi, router regression e TAB worker tests. Questa CI valida la head precedente a questa nota e non valida ancora la modifica di profilo proposta.

**Stato operativo:** R5 resta bloccata su Termux; Fase A non è ancora eseguita sul dispositivo. Nessun audit PR live, test di codice PR, commento/label GitHub, polling o Goose è stato eseguito. Per procedere serve prima la revisione repository-only con profili separati e la relativa CI; successivamente servirà una distinta autorizzazione per installare la nuova versione sul dispositivo.
 

### Aggiornamento implementazione profili — 12 dicembre 2026

La separazione descritta sopra è stata implementata repository-only nella PR #148:
- `doctor_report(profile="audit-only")` controlla le primitive effettivamente richieste dal percorso auditor stdout-only; `dir_fd_link` e le altre primitive specifiche dello store R5 restano nel profilo `full`.
- `self_test_report(profile="audit-only")` esercita soltanto repository sintetico, audit ripetuto e invarianti HEAD/index/fixture; non importa né invoca il percorso di persistenza report.
- I profili `full` restano invariati come requisito per R5 e non possono passare su un runtime privo di hard-link dir_fd.
- Aggiunti test per doctor CLI audit-only, capability set e assenza di chiamate allo store nel self-test audit-only.

La CI push `48971351530` e pull_request `48971354056` sulla head `ce7f36e88e4ba7e09a9c190d1e8f524647e28bc4` è SUCCESS per entrambe; il job Static validation ha completato validazione, router regression e TAB worker tests. La documentazione dei profili è stata aggiunta al worker README dopo questa head e richiede CI sulla head successiva.

**Non ancora pronto per Termux:** il bundle R3.5.2 già installato resta immutato. Serve generare e verificare un manifest R3.5.3 con il source commit e il package tree esatti, dichiarando `audit-only` come profilo richiesto da doctor/self-test per il primo percorso Fase A e mantenendo R5 full separatamente bloccato. La CLI PR verifier continua a puntare al bundle R3.5.2 finché il nuovo manifest non è pubblicato e validato. Nessuna modifica o comando sul dispositivo è stato eseguito.


## R3.5.3 — bundle e preflight PR verifier repository-only (12 dicembre 2026)

Questa sezione supersede la precedente nota che richiedeva ancora la generazione del manifest R3.5.3 e il mantenimento del verifier su R3.5.2.

- Manifest aggiunto: `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-12-r3.5.3.json`.
- Versione: `2026.12.12-r3.5.3`; source commit `d75d1c2ccbf0a1fabaa5038170ea328faccd365e`; worker tree `fb0e3cec1e4bb1342e812471b9a285c8eb4eb5ed`; 28 moduli / 393.905 byte.
- Tutti i 28 blob SHA-1 e le dimensioni sono ricavati dal commit pin-nato; il manifest richiede `doctor_profile=audit-only`, `self_test_profile=audit-only` e `report_persistence=disabled`. Il validatore rifiuta profili diversi.
- `pr_audit.py` ora supporta tre operazioni fisse: audit del worktree, doctor e self-test. Doctor e self-test vengono eseguiti dal bundle trusted separato, con argomenti fissi `--profile audit-only`, output/timeout bounded e cleanup del process group.
- `pr_verifier_cli.py` richiede entrambi i preflight prima di preparare qualsiasi worktree PR. Un preflight non avviabile o non superato produce `blocked` e nessuna mutazione GitHub, audit PR, test/build o pubblicazione.
- Il normale audit resta stdout-only. R5 full e la capability hard-link dir_fd non sono stati indeboliti; nessun fallback rename/replace.
- Aggiunte regressioni per i due preflight, il fail-closed, la policy manifest e il dry-run del nuovo bundle. La CI sulla head finale di questa tranche deve ancora essere verificata.

**Stato dispositivo:** R3.5.3 non è installato né attivato. Il checkout Termux resta al commit precedente; il fetch del commit pin-nato ha lasciato HEAD e worktree invariati. Dry-run, installazione, doctor/self-test sul bundle installato e qualsiasi modifica runtime richiedono autorizzazione esplicita separata. Goose, polling automatico, test PR automatici e task execution restano chiusi.

Dettagli: [preparazione repository R3.5.3](TAB_READ_ONLY_AUDITOR_R3_5_3_REPOSITORY_2026-12-12.md).


## Revisione allowlist R3.5.3 e sede CI — 13 dicembre 2026

Questa sezione supersede i pin e il conteggio moduli riportati nella prima preparazione R3.5.3 del 12 dicembre.

- Manifest corrente: `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-13-r3.5.3.json`.
- Versione: `2026.12.13-r3.5.3`.
- Il manifest del 12 dicembre è stato rimosso dal branch perché conteneva l'allowlist più ampia; resta consultabile solo nella cronologia Git.
- Source commit: `b3c85749c3847a4302a0e791e4c2d7d64af64a30`.
- Worker tree: `aef7b917992db38dc7c0baeea9418fbd911d963f`.
- Allowlist: 9 moduli / 150.609 byte, ridotta da 28 moduli / 393.905 byte.
- `coordination/worker/__init__.py` non importa più lifecycle, polling, publisher, bridge o Goose.
- Il dependency closure dell'auditor comprende solo `readonly_auditor`, `audit_report_store`, `static_checks`, `workspace`, `report`, `orchestrator`, `policy`, `core` e l'initializer.
- Manifest e pin sono stati riconciliati con gli oggetti Git del commit indicato. I nove blob corrispondono esattamente ai nove file runtime di public PR #1.

**CI — sede unica pubblica:** public PR #1, head `f7ac1b57bd071c4d09c81e766bbdf973550fc3a2`, push run #20 (`49024141595`) e pull_request run #21 (`49024147670`) SUCCESS. Entrambi hanno completato contract validation, compileall, auditor regression, deployment dry-run e installer tests. Non è stata avviata CI nel repository privato. La CI pubblica valida la tranche selezionata e non certifica Termux o il repository privato completo.

**Stato dispositivo:** il nuovo source commit non è stato ancora fetchato nel clone Termux; R3.5.3 non è installata né attiva. R3.5.2 e il resto dello stato dispositivo restano intatti. Il prossimo passaggio richiede autorizzazione esplicita per il dry-run/installazione e successivi doctor/self-test audit-only. Nessun polling, task, Goose, publisher o esecuzione remota è autorizzata.


### Esito finale regressione import-inert e CI pubblica — 13 dicembre 2026

Aggiunto il test `test_worker_package_import_has_no_module_side_effects`, che verifica in un processo Python pulito che l'import di `coordination.worker` non carichi sott moduli worker. I primi run pubblici #22/#23 hanno rilevato soltanto un errore nel test (import `sys` mancante); il test è stato corretto in entrambi i repository.

Sulla head pubblica corretta `9f2e6310ac9b374ff152932a3af7d87ff5b03048`:
- Push #24 (`49092466710`): SUCCESS.
- Pull_request #25 (`49092469729`): SUCCESS.
- Auditor 35 test, deploy dry-run 10 test, installer 6 test; tutti passati in entrambi i run.
- Nessuna GitHub Actions/CI privata è stata avviata.

Questa CI convalida la tranche pubblica e il codice identico dei nove moduli runtime; non sostituisce la verifica del manifest privato, il dry-run sul clone Termux o doctor/self-test sul bundle installato. R3.5.3 resta non installata e inattiva.

## R3.5.4 — aggiornamento bundle e stato di verifica (15 dicembre 2026)

R3.5.4 è la versione corrente preparata nel repository privato, ma resta non installata e non attivata su Termux.

- Manifest: `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-14-r3.5.4.json`.
- Source commit: `d094b8abb1d50a9a4992a8163b064770124da88d`.
- Worker tree: `0311cacc186d886c3dc36b63880d523c410b8b0e`.
- Allowlist runtime: 9 moduli / 152.485 byte; `static_checks.py` è l'unico blob runtime diverso rispetto a R3.5.3.
- Doctor/self-test restano `audit-only`; dry-run obbligatorio; nessun overwrite, attivazione automatica o fetch di rete.
- Il PR verifier e il publisher usano R3.5.4 come default senza fallback automatico a R3.5.3.

La suite Termux dei tre moduli deploy/verifier/publisher, eseguita sul pre-fix HEAD #155 `d61b87cb298fb4a35113cbedac222165f082a26b`, ha prodotto 32/38 test superati, 4 failure e 2 errori. Cinque esiti publisher erano dovuti al default non allineato tra builder R3.5.4 e `publish()` R3.5.3; il default e il test del marker POST effettivo sono stati consolidati nella PR #155. Il secondo errore era dovuto all'assenza del source commit `d094b8a` nel clone Git shallow e richiede il fetch selettivo dell'oggetto prima della ripetizione.

Nessuna CI privata è stata avviata; sulle head verificate non risultavano run pull_request né status. Nessuna installazione, attivazione, audit live, publisher live, polling, Goose o modifica runtime è stata eseguita. Il gate immediato è ripetere i tre moduli autorizzati sulla head aggiornata con la history Git necessaria, quindi verificare il dry-run non scrivente e revisionare il diff.


## R3.5.4 — installazione e preflight Termux (15 dicembre 2026)

Addendum che aggiorna lo stato repository-only riportato nelle sezioni precedenti.

- Installazione autorizzata e verificata in `$HOME/.local/opt/termoose-auditor/2026.12.14-r3.5.4`.
- Versione `2026.12.14-r3.5.4`; source commit `d094b8abb1d50a9a4992a8163b064770124da88d`; worker tree `0311cacc186d886c3dc36b63880d523c410b8b0e`.
- Inventory indipendente: 9/9 file, 152.485 byte, manifest verificato, nessun file extra e nessun symlink; directory 0700 e file 0600.
- Doctor `audit-only`: passed, 9/9 controlli.
- Self-test `audit-only`: passed, 5/5 controlli; fixture Git sintetica temporanea rimossa.
- Nessuna attivazione, audit su checkout reale, persistenza report, rete, Goose, polling, publisher o modifica al repository.

Il primo avvio diretto del file Python ha fallito per import relativi senza package parent. L'entrypoint dichiarato dal manifest è `python -m coordination.worker.readonly_auditor`; l'avvio come modulo con `PYTHONPATH` impostato sulla root installata ha superato doctor e self-test.

**Stato:** bundle installato, integrità verificata, doctor/self-test superati, ma inattivo. Il gate successivo è un singolo audit read-only su un checkout scelto esplicitamente, senza `--persist-report`; richiede autorizzazione separata. Il risultato non è anticipabile dal self-test e non va dichiarato clean prima dell'output effettivo.
