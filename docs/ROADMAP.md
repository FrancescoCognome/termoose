# Roadmap

**Stato:** CANONICO

## MVP del primo ciclo operativo — allineamento owner, 28 dicembre 2026

L'obiettivo immediato è dimostrare un solo ciclo reale, circoscritto e supervisionato. Non è necessario completare in anticipo l'hardening esteso; restano però obbligatori i confini minimi già approvati: input remoto non attendibile, operazione locale esplicita, target e SHA verificati, conferma locale, nessuna shell o codice PR arbitrario, nessun retry su esito ambiguo.

### Percorso scelto per il primo ciclo

Il percorso di riferimento resta PR-driven: la Draft PR è l'unità di lavoro. ChatGPT prepara una modifica reale su branch dedicato e apre una Draft PR; Termux, avviato manualmente, verifica quella specifica PR tramite il consumer V1-A già implementato (repository, PR, base/head SHA pin-nati, fetch anonimo, HOME lease/grant session-bound, preview e conferma TTY, prepare e audit trusted); l'esito locale viene correlato alla stessa identità della PR. Per completare il ritorno GitHub → Termux → GitHub, la receipt deve poi essere pubblicata tramite V1-B; fino alla nuova autorizzazione V1-B il ciclo resta incompleto. Non viene eseguito codice contenuto nella PR.

Il publisher V1-B può riportare una receipt su GitHub soltanto come capability separata, one-shot e con una nuova autorizzazione esplicita del proprietario. La singola autorizzazione D-2 è stata consumata sulla fixture #311 e non si estende a un'altra pubblicazione. Nessun token publisher va letto e nessuna receipt va pubblicata in assenza di tale nuova autorizzazione.

### Cosa non va confuso con il ciclo operativo

Il task inbox V1 è un percorso distinto e non è, allo stato attuale, un esecutore di lavoro: `poll-once --anonymous-fetch` effettua soltanto intake read-only; `run_task_once()` esegue policy, claim, prepare, controlli statici e publication preflight, ma non modifica il contenuto della workspace né esegue il task; `publish_prepared_task()` può pubblicare soltanto una workspace già modificata e verificata. Il test composito offline usa una modifica di fixture, non task code. Goose resta hard-disabled e non è parte del primo ciclo.

Di conseguenza non serve costruire un dispatcher generale per dimostrare il percorso PR-driven già disponibile. Un futuro dispatcher per task inbox richiederà invece una capability concreta, parametri tipizzati, integrazione con l'autorizzazione locale e una decisione separata sui gate di attivazione; non va simulato creando task artificiali su `main`.

### Evidenza e criterio di completamento

La prova V1-A/V1-B sulla Draft PR fixture #311 dimostra il percorso manuale one-shot su Termux, ma non è ancora il primo incarico reale: la fixture non conteneva una modifica di prodotto e l'audit ha restituito `findings` (3/9), non `clean`. La prova anonima #320 ha verificato soltanto l'intake con inbox vuota. Il primo ciclo reale richiede quindi:
1. una Draft PR con una modifica utile e non di fixture, su branch dedicato;
2. una nuova esecuzione V1-A manuale su Termux, pin-nata alla head esatta, con esito e limiti registrati;
3. una nuova autorizzazione one-shot V1-B per pubblicare la receipt su GitHub, prima di qualsiasi lettura del token o POST; senza questo passaggio il ciclo non è end-to-end completo;
4. verifica finale della PR, della head e della CI esatta.

Il completamento di questo MVP non attiva polling continuo, dispatch remoto, esecuzione di codice PR, Goose o task notturni. L'hardening successivo potrà essere pianificato separatamente, senza promuovere automaticamente capability o automazioni.

## Verifica runtime bridge — 28 dicembre 2026

La singola prova manuale autorizzata V1-A + V1-B è stata completata su Termux sulla PR fixture Draft [#311](https://github.com/FrancescoCognome/termoose/pull/311), base `234876d52b7fbe07e646afa2970bca07af6efbc8`, head `d05ed8d114da14ec2c9c731075436d2f263971f5`. Prepare è riuscito con fetch anonimo e workspace privata detached; l'audit trusted ha restituito `findings` (3/9), non clean. La persistenza R5 è stata disabilitata per questa prova; il profilo full è BLOCKED sul runtime Termux corrente perché il doctor segnala `fs-dir_fd_link: unavailable` e non è stato eseguito un round-trip. V1-B ha usato una sola volta il PAT publisher, con grant/preview/conferma TTY autonomi: un solo POST commento, iniziale read-back `missing` e stato `IN_DOUBT`; una successiva riconciliazione GET-only ha trovato la receipt esatta [#8147416917](https://github.com/FrancescoCognome/termoose/pull/311#issuecomment-8147416917). Nessun retry, duplicato rilevato o label mutation.

Questa è una verifica live del solo percorso manuale one-shot, non attivazione persistente. Il publisher resta default-disabled; tutti gli operation ID restano `dispatch_enabled=False`; polling, dispatch, webhook, esecuzione remota e Goose restano disabilitati. La singola autorizzazione D-2 è consumata e non autorizza ulteriori letture/usi del PAT. La receipt è self-reported, non attestazione del dispositivo.

## Verifica successiva del task orchestrator — 28 dicembre 2026

Il task orchestrator Git-only esistente non va riscritto né duplicato: `poll-once` senza selezione è read-only lato GitHub; localmente aggiorna `FETCH_HEAD` e object database e usa un lock temporaneo, mentre `run_task_once()` coordina policy, claim, prepare, controlli statici trusted e publication preflight; `publish_prepared_task()` resta un'azione separata e locale. La PR-cluster V1-A/V1-B è un percorso distinto, già provato manualmente su Termux.

Per rendere verificabile l'intake senza leggere credenziali Git è stata aggiunta una modalità opt-in `poll-once --anonymous-fetch`: remote HTTPS pubblico fissato al repository, ref `main`, credential helper/SSH/header/netrc/cookie/client certificate/proxy/redirect disabilitati, nessun `--prepare-task-id`. La modalità autenticata esistente resta invariata. Acceptance: regressioni complete CI sulla head esatta; review indipendente; prova foreground Termux su clone shallow temporaneo con cleanup automatico, con policy locale esistente, senza selezione task, claim, workspace, publisher o Goose. L'inbox live era vuota (solo `.gitkeep`), quindi la prova ha verificato l'intake anonimo e l'esito `no-pending-tasks`, non un task end-to-end.

**Stato corrente — 28 dicembre 2026:** `poll-once --anonymous-fetch` è IMPLEMENTED, CI-VERIFIED e VERIFIED su Termux tramite PR #320. La prova one-shot ha restituito `no-pending-tasks` e non ha creato claim, workspace, branch o PR. Nessuna credenziale, mutazione GitHub, dispatch automatico o codice task è stato usato. Il successivo ciclo task→claim→check→draft PR richiede una richiesta valida nell'inbox e la separata autorizzazione locale già prevista dalla policy; non va simulato con task inventati su `main`.

## Piano esecutivo corrente

Questa sezione governa le priorità e i gate correnti. Gli audit e le roadmap datate conservano la provenienza storica e non prevalgono sullo stato live. Il [modello di rischio](THREAT_MODEL.md) definisce la priorità di prevenzione degli errori; non apre gate runtime.

## Priorità operative correnti — 27 dicembre 2026

Questa sezione governa i confini architetturali e le priorità. Lo stato puntuale di PR, SHA, CI e singole prove runtime è tracciato nelle issue operative e nella documentazione tecnica; non va duplicato qui.

**P0 — completare il primo ciclo manuale V1-A/V1-B senza aprire il dispatch generale.**

- **Fondazioni integrate:** consumer PR-pinned locale, HOME lease, grant session-bound con claim monouso, stage prepare/audit trusted, receipt v1, read-back anonimo GET-only e publisher receipt-only separato. Tutte le operation restano non-dispatchable.
- **V1-A:** comando locale foreground e one-shot su PR esistente, con base/head pin-nati, fetch anonimo opt-in, workspace privata/detached, auditor trusted e receipt locale sanitizzata. I risultati runtime e i dettagli di eventuali findings vanno registrati nell'issue operativa; un audit con stato `findings` non è `clean` né `PASSED`. Non riutilizzare grant o request consumati.
- **Verifica Termux:** distinguere sempre prepare, invocazione auditor, stato audit e receipt. Le prove device devono usare dati temporanei isolati, preview e conferma locale; CI Linux/mock non sostituisce Android/Termux. Non ripetere un run per recuperare un report non persistito.
- **V1-B:** publisher receipt-only one-shot, grant autonomo, preview TTY, policy default-closed e read-back anonimo bounded. Nessuna label operation o retry. Il proprietario ha autorizzato il 28 dicembre 2026 una singola prova manuale bounded per completare il bridge, inclusa l'accettazione per-invocazione del rischio repo-wide `Issues: write`; questa autorizzazione non apre una policy persistente né abilita altri usi del token.
- **Login locale:** eventuali gate di presenza operatore sono controlli contro l'uso accidentale; non sostituiscono HOME lease, grant, preview, conferma esatta e claim monouso. Le modifiche devono preservare le CLI read-only e i contratti esistenti.
- **Capability generali:** `dequeue_ready` e `requeue_ready` restano fuori dal catalogo. Polling automatico, webhook, dispatch generale, esecuzione di codice PR arbitrario e Goose restano disabilitati.

**Sequenza operativa successiva:**
1. Mantenere l'evidenza runtime e i risultati puntuali nell'issue operativa; non ripetere grant/request già consumati.
2. Prima di integrare una branch, riallinearla al main corrente e verificare regressioni per fetch anonimo, handoff, receipt, limiti Android, lease e recovery.
3. Per la singola prova manuale autorizzata, usare V1-B soltanto con i flag accoppiati, fetch V1-A anonimo e grant TTY autonomo; non interpretare il flag locale da solo come autorizzazione permanente.
4. Conservare separati receipt-only, read-back GET-only e publisher legacy; nessuna modifica al lifecycle `tab:ready` senza decisione e capability dedicate.
5. Il task pipeline `run_task_once()` / `publish_prepared_task()` resta distinta (inbox → checks → branch/draft PR); V1-A verifica una PR esistente e V1-B pubblica solo la receipt. Non duplicare intake, policy o draft-PR publisher.
6. Tutte le operation restano non-dispatchable; niente polling automatico, dispatch, webhook, codice PR arbitrario o Goose.

## Fotografia precedente — 26 dicembre 2026

**P0 — F8 chiusa; preservare le evidenze senza ampliare i gate.** L'issue #197 è chiusa. F7 è integrata in `main`; il rapporto G5 definitivo post-F7 è stato acquisito da GLM: criteri PIANO-U1 raggiunti e 7/7 metriche a obiettivo, con limiti e riserve non bloccanti registrati nell'issue #197. La rotazione TAB e i controlli post-rotazione sono stati completati: READ verificato via GraphQL queue e Contents API; PUBLISHER verificato con letture API e pubblicazione/read-back della receipt B2. La prova B2 manuale su Android ha eseguito esclusivamente il blob fixed-byte approvato e la receipt è stata riletta da GitHub. La cronologia eventi GitHub della PR #209 registra `unlabeled` per `tab:ready` dopo la receipt: è evidenza dell'evento, non un GET indipendente dello stato della label. B3 resta l'audit read-only su #204 con esito `findings`, non `clean`.

La documentazione F8 è stata riconciliata con il merge della PR #210; la CI PR e post-merge sono verificate. Il proprietario ha deciso di conservare i due report unici nel branch `audit/codebase-bridge-reports-2026-12-17`, senza ulteriore pubblicazione, integrazione o cancellazione. I branch residui sono classificati nell'issue #197: non integrare branch storici/duplicati né riprodurre materiale legacy del router. La pulizia dei riferimenti residui resta subordinata alla classificazione, alla conservazione delle evidenze e all'autorizzazione esplicita del proprietario. L'eventuale indisponibilità di `delete-ref` in una specifica integrazione è un limite dello strumento, non un divieto generale del repository; usare soltanto capacità GitHub autorizzate, senza aggirare i controlli. Questa PR non autorizza cancellazioni.

**Limite noto di governance (verificato il 24 dicembre 2026):** il repository è pubblico; `main` non ha branch protection né ruleset e GitHub consente merge commit, squash e rebase, mentre `CONTRIBUTING.md` prescrive merge commit e D-026 vieta la scrittura diretta su `main`. La configurazione non impone quindi tutte le regole documentate. Nessuna impostazione viene modificata da questa PR: ogni intervento di governance richiede una decisione esplicita del proprietario. G-EXEC (CI GitHub per test delle PR reali) e G-REPO (nessuna rinomina del repository in questa fase) sono decisioni già prese. Termux Vault resta facoltativo e non blocca F8.

**P0 parallelo — mantenere il bridge limitato e verificabile.** Le prove fixed-byte su #173, #203 e #209 non aprono i gate generali, non attestano un dispatcher generale e non sostituiscono isolamento OS/egress. B3 resta un audit read-only con esito `findings`, non `clean`. Nessun polling, dispatch automatico, codice PR arbitrario o Goose è autorizzato.

**P0 parallelo — contenimento degli errori operativi.** Mantenere preflight, dry-run, autorizzazioni graduate, conferme per le operazioni distruttive, backup/rollback, idempotenza, recovery, timeout e audit. Input remoti e dipendenze restano non attendibili. Il modello canonico è [THREAT_MODEL.md](THREAT_MODEL.md).

**Fotografia operativa — 26 dicembre 2026 (storica V1-A/V1-B):**

- La CLI locale foreground `pr_cluster_audit_cli.py` è integrata (PR #256): carica configurazione trusted fissa, accetta soltanto repository/PR/ref/SHA e token file espliciti, invoca il consumer audit-only e stampa una receipt sanitizzata. Non espone publisher, dispatcher, polling, script o path arbitrari.
- I test di regressione del consumer per read-back post-claim incompleto/bloccato e timeout non valido sono integrati (PR #259). Le correzioni Trusted Git Android sono integrate: policy owner/group ristretta (PR #257), chiarimento documentale (PR #261) e compatibilità Bionic del solo sottoprocesso `git --version` (PR #262).
- **V1-A:** intake PR-pinned, validazione, conferma TTY legata alla sessione HOME, prepare/audit trusted, claim monouso e receipt locale sono **IMPLEMENTED / TESTED**. La CLI mantiene la modalità READ-token esistente e aggiunge `--anonymous-fetch`, opt-in soltanto per il repository pubblico allowlisted: nessun token viene letto e non esiste fallback autenticato. Le regressioni offline coprono entrambe le modalità. La prova manuale V1-A + V1-B su Termux del 28 dicembre (PR fixture #311) ha completato prepare e audit trusted, con audit `findings` (3/9), non clean; R5 era disabilitato esplicitamente. Il probe Trusted Git post-fix su Termux è **PASSED** (`written=false`, `provenance_verified=false`); la configurazione locale e il preflight auditor isolato (doctor + self-test) sono **VERIFIED / PASSED**. La provenienza completa di helper/librerie, crash/power-loss, suspend/resume, concorrenza e recovery end-to-end restano **UNVERIFIED**.
- **V1-B:** il read-back GET-only e il publisher receipt-only sono implementati e testati offline, ma la pubblicazione live era **BLOCKED** nella fotografia storica del 26 dicembre. La singola prova D-2 è stata poi autorizzata ed eseguita il 28 dicembre su PR #311; nessuna autorizzazione permanente o ulteriore uso del PAT ne deriva.
- Tutti gli operation ID restano `dispatch_enabled=False`; polling, dispatch, codice PR, Goose e lifecycle `tab:ready` restano disabilitati/non autorizzati.
- Vincolo di regressione: ogni hardening futuro deve preservare le funzionalità bridge già ottenute. Le modifiche devono essere incrementali e retrocompatibili, con test di regressione sulle funzionalità coinvolte; le modifiche a rischio non controllato vanno isolate/opt-in o non introdotte.

**Stato del primo cluster B/C:**
- L'hardening della milestone B1/B2 è avanzato con la PR #214, ma ciò non equivale al completamento del cluster operativo.
- Il catalogo `pr_cluster_operations.py` registra quattro ID del cluster audit-only (`snapshot`, `prepare_audit`, `audit_trusted`, `reconcile_receipt`) più `publish_receipt` come quinta capability separata. Tutti hanno `dispatch_enabled=False`; `snapshot` e `reconcile_receipt` sono `metadata_only`, prepare/audit sono stage locali read-only, mentre `publish_receipt` è `implemented_mutating_local`, grantable soltanto come operazione singola e protetto da policy locale default-disabled. `dequeue_ready` e `requeue_ready` restano non registrati.
- Le PR #222, #226, #228, #230 e #232 sono integrate in `main`; le PR #241, #246 e #251 hanno integrato consumer locale audit-only, grant persistente e conferma legata alla sessione. #228 implementa lo stage locale read-only `audit_trusted`; #230 integra envelope/parser/correlazione receipt v1; #232 integra il read-back GET-only anonimo bounded; #246 integra ledger SQLite WAL/FULL, TTL locale bounded, claim atomico e recovery conservativa; #251 aggiunge UUID per lease HOME, migrazione fail-closed, preview completa, prompt TTY esatto e ordine degli outcome. La PR #253 implementa il publisher receipt-only con POST fisso one-shot, grant autonomo, policy locale default-disabled, recheck PR/receipt post-claim e read-back GET-only. CI #51948792751 è PASSED sulla head esatta `683d49ed0b015eb8359e0cb487f77938402e0e76`: repository validation (309 file tracked, 149 Python, 8 shell), 28 test documentazione, 111 router e 848 TAB offline. Nessun token reale o API mutativa live è stato usato. Il vecchio publisher V1 combinato resta da migrare; l'issue #249 resta aperta. L'uso live del PAT `Issues: write` repo-wide e il lifecycle label restano decisioni separate.
- La PR #214 non è stata installata né testata su Termux. In una successiva verifica owner-authorized, la configurazione Trusted Git locale è stata predisposta e verificata (schema, proprietà, modalità, link, hash e versione) e il preflight isolato della release auditor trusted è passato; questo non prova l'installazione della PR #214 né la V1-A end-to-end. La provenienza completa di helper/librerie resta **UNVERIFIED**.
- La CLI V1-A `pr_cluster_audit_cli.py` (issue #255) carica configurazione locale fissa, costruisce la request canonica prepare→audit e stampa la receipt sanitizzata. La PR #306 è merged nel commit `5da46ec34e9036305d4299374dae5c8ca8d1cec9` e aggiunge l'opt-in manuale V1-B sulla stessa CLI, senza alterare il default V1-A: fetch anonimo obbligatorio, flag publisher accoppiati, receipt completata, grant autonomo e preview TTY. CI exact-head #3547 e post-merge #3548 sono PASSED; il round-trip live è stato verificato una sola volta su Termux il 28 dicembre sulla PR #311: un PAT letto, un solo POST e receipt ritrovata con successiva riconciliazione GET-only.

- **Finding grant post-merge #246 — chiuso in codice dalla PR #251 (issue #237):** UUID nuovo per ogni lease HOME; preview completa con digest; prompt locale che richiede `CONFERMA` su stdin/stdout TTY; grant e outcome vincolati alla stessa sessione; migrazione legacy fail-closed; outcome stage ordinati. La CI PR #51944491951 ha superato 818 test TAB offline sulla head esatta. Restano da verificare su Termux crash/power-loss, suspend/resume, concorrenza multiprocesso e recovery end-to-end. Il consumer resta locale e non-dispatchable; non è ancora una CLI autonoma.

**Stato del percorso implementato:**
- PR intake per PR draft `tab:ready`, validazione repository/base/head SHA e worktree detached: implementati; non costituiscono un dispatcher generale.
- Auditor read-only trusted R3.5.4: installato e verificato su Termux in profilo audit-only; resta inattivo salvo invocazione manuale autorizzata.
- Profili generali repo-validation/router/TAB tests: hard-disabled dal kill switch locale statico. Ambiente ridotto e worktree non sono sandbox OS; l'egress generale deve essere isolato prima di ogni ampliamento.
- Publisher V1 legacy: receipt redatte, PAT distinto dal READ/fetch e allowlist applicativa, ma il vecchio percorso combina ancora pubblicazione e label lifecycle. Il nuovo publisher PR-cluster è separato, non-dispatchable e default-disabled; il permesso GitHub `Issues: write` resta repository-wide.
- Android companion bridge: operazioni fixed-purpose `status` e `isolated_probe`; distinto dal bridge GitHub–Termux.
- Goose è facoltativo e hard-disabled; i gate legacy restano separati e chiusi.

**Consuntivo F8 e passaggio al primo cluster TAB:**
1. F8 è stata chiusa nell'issue [#197](https://github.com/FrancescoCognome/termoose/issues/197) il 24 dicembre 2026. Le evidenze storiche restano conservate nel branch dedicato e non vengono ripubblicate.
2. Dopo la chiusura di F8, il proprietario ha autorizzato una PR dedicata di hardening mirato del verifier. La [PR #214](https://github.com/FrancescoCognome/termoose/pull/214) è stata unita con merge commit `ce66214544ee16b2fc10c84c72a2a47a2c60a0c9`; la head verificata era `1bdcf8f824ab6a17b69db4eba94b7c1eb0b5643b`.
3. La CI #3022 / run `51609638015` è **completed / success** sulla head esatta della PR. Il corpo PR e la review GLM riportano 560 test TAB offline superati; non è una prova Termux. Il merge commit è verificato da GitHub.
4. Il lavoro hardening B ha aggiunto preflight tree bounded, fetch/worktree e auditor con budget, pinning del binario Git e verifica d'identità del report. Restano esplicitamente aperti: provenance completa del pacchetto Git e helper/librerie, retention massima worktree, grant locale monouso, receipt-only publisher, registry runtime dei sette operation ID, same-UID/egress e prova Termux.
5. Il prossimo incremento autorizzato è la specifica e la validazione mock/offline del primo cluster B/C, senza implementare ancora grant/arming, dispatcher generale, mutazioni GitHub o pubblicazione automatica. La durata del grant, D-1/D-2/D-3/D-5/D-6 e l'accettazione del rischio same-UID/egress restano decisioni separate del proprietario.
6. La [PR #216](https://github.com/FrancescoCognome/termoose/pull/216) è stata unita in `main` il 24 dicembre 2026 con merge commit `900ad06c36af9ffa728f794a32a8cf880bae6d4a`. I contratti request/receipt chiusi, gli esempi sintetici e i test mock/offline sono integrati, ma restano proposte non consumate da un runtime.
7. La [PR #217](https://github.com/FrancescoCognome/termoose/pull/217) ha completato la specifica mock/offline della correlazione request/receipt e del grant monouso; è integrata in `main` con merge commit `2150ea11cf3e7cdb88cf5d672ed5a6fe85b5cb2a`. La specifica non approva TTL, storage, clock, recovery o grant runtime.
8. La PR #218 ha integrato `coordination/worker/pr_cluster_protocol.py`: parsing JSON senza chiavi duplicate e correlazione pura request/receipt, senza I/O, credenziali, rete, autorizzazioni o dispatch. Merge commit `165b521f6aba6c48787d3e06e3995277b892de85`; CI PR #3052 e post-merge #3053 **completed/success** sulla head/merge esatti. Questo helper non valida autonomamente gli schemi, non autentica la receipt e non prova l'esecuzione locale.
9. La PR #220 ha integrato il catalogo metadata-only e non dispatchable dei primi tre ID; la PR #221 ha estratto la validazione pura dell'audit e CI #3060 ha superato 28 test documentazione, 111 router e 608 TAB offline sulla head esatta.
10. La PR #222 ha integrato lo stage read-only per lo snapshot PR, senza selezione automatica né nuove autorizzazioni; CI #3063 è PASSED sulla head esatta (28 documentazione, 111 router, 612 TAB offline), merge commit `1df3c2f5e142eed67350619160daab2a13c02cf4`.
11. La PR #226 ha integrato lo stage read-only `tab.pr.prepare_audit.v1` (`pr_cluster_prepare.py`) con merge commit `9b058389ccd410cf4c1e7b263c734714d3b4c639`; CI #51794391072 è PASSED sulla head esatta (28 documentazione, 111 router, 641 coordination). Lo stage usa GitHub GET-only ma crea una workspace privata locale bounded; riusa la catena d'identità, verifica tree/pin Git/preflight auditor, confina il token READ al fetch e restituisce una receipt sanitizzata. Non esegue codice PR e non apre dispatch.
12. La PR #228 ha integrato `tab.pr.audit_trusted.v1` (`pr_cluster_audit_stage.py`) con merge commit `9563532befa6c6755b257eff1768c9ed005293da`; CI #51801014305 è PASSED sulla head esatta `2cb73775655c2c34b7360717ed597f1d71b1075e` (25 test specifici e suite repository/docs/router/TAB). Lo stage verifica una workspace già preparata senza fetch, accesso GitHub o credenziali, riusa il verificatore read-only della worktree, controlla mirror/pin/auditor e valida l'identità del report. Compatibilità Termux e installazione restano non verificate.
13. La PR #230 ha integrato il trasporto receipt v1 (envelope canonico, marker, parser, schema e correlazione) con head `52c2a85d33a7ae7f506e133e75ca36f5070fa710`; CI #51809181388 è PASSED sulla head esatta (21 test specifici; 691 TAB offline). Non ha introdotto un publisher.
14. La PR #232 ha integrato il read-back GET-only anonimo bounded con merge commit `d295c8bb5f5afdd58337e9e2864a93c70e7a8788`; CI #51812097197 è PASSED sulla head esatta `aeb835a69902d154c32a7adf384897c0d518f14f`. Limiti: cinque pagine, 100 commenti per pagina, 1 MiB per risposta e 5 MiB totali; nessun token, Authorization, redirect, retry o mutazione. La paginazione non è atomica e la provenienza resta `self-reported`.
15. La PR #233 ha riconciliato la documentazione del cluster dopo le integrazioni #228, #230 e #232; merge commit `95ff9f5a76da501231358e6b4eb75a1e84db8ae7`, CI #51815994843 PASSED sulla head esatta. La tranche è documentale: non ha modificato capability runtime né aperto gate.
16. Fotografia storica precedente alle PR #241 e #246: il grant in-memory in `tests/coordination/test_tab_pr_cluster_protocol.py` era soltanto un modello test-side; non esistevano grant persistente o consumer integrato. Nessun polling, dispatch automatico, codice PR arbitrario, Goose o modifica del dispositivo era autorizzato.

17. La PR #246 ha integrato il grant persistente e il claim monouso: merge commit `d508396f291d4457eb61e1fdb8f04f009981f2b8`; CI #3225 PASSED sulla head finale e CI post-merge #3226 PASSED sul merge commit. Il test Termux temporaneo SQLite WAL/FULL, foreign keys, permessi 0700/0600 e flock è PASSED; crash/power-loss, suspend/resume e recovery/concorrenza end-to-end restano non verificati. La tranche non installa né attiva il consumer e non apre dispatcher, polling, publisher, operazioni label o Goose.

**Gate minimi non negoziabili:** task e codice PR non sono autorizzazioni; verificare repository, identità, schema, SHA e scope; ogni operazione deve corrispondere a un `operation ID` esplicitamente allowlisted con parametri validati e risorse autorizzate; nessuna shell/argv/script arbitrari remoti; credenziali non ereditate dai processi figli; timeout e output cap; report minimizzati; publisher separato; nessun deployment o modifica dispositivo automatica.

La roadmap del Read-Only Auditor governa il solo componente auditor. Goose resta opzionale e differito.

## Workstream Second Brain / Agent Intelligence — dipendenza da SB/KB

Questo workstream è architetturale e non modifica la priorità operativa P0 del bridge GitHub–Termux. La progettazione SB/KB deve precedere l'integrazione HarnessMM; non è necessario completare ogni funzionalità futura della KB, ma devono essere stabili i confini e i contratti minimi.

Sequenza proposta:
1. Consolidare la progettazione SB/KB: ICM, modello canonico, provenienza, versioning, governance e responsabilità del Knowledge Manager.
2. Definire e stabilizzare il contratto RAG e il Context Assembly, senza fissare prematuramente backend o modelli non ancora validati.
3. Stabilizzare i contratti agentici indipendenti da HarnessMM: Context Provider, Knowledge Reference, Execution Context, Tool Catalog e Execution Receipt.
4. Validare tali contratti con fixture e dispatcher mock. Questo prototipo sintetico non entra nei loop agentici reali.
5. Valutare HarnessMM upstream senza fork, fissando commit, licenza, packaging e test di compatibilità.
6. Prototipare prima l'adapter Mercury, dopo aver verificato il punto pre-modello e il dispatcher; progettare separatamente l'adapter Goose, subordinato alla disponibilità di un hook pre-dispatch stabile.
7. Eseguire benchmark separati per agente e famiglia di task. RSI resta disabilitato fino a un protocollo authoring/validation/test rigoroso e a un'autorizzazione specifica.

**Gate:** nessuna integrazione reale prima dei contratti stabili; nessuna callback senza dispatcher host; nessun bypass di policy o approvazioni; nessuna condivisione implicita tra agenti; nessun collegamento a TAB; nessuna promozione automatica di EDG/receipt nella KB.

## Regola

La roadmap è una sequenza di fasi con gate di verifica. Non implica che una fase sia conclusa in runtime. Bridge, hardening e pulizia repository sono priorità parallele: la pulizia documentale e l'inventario possono procedere subito, mentre refactor strutturali devono seguire l'analisi dei consumer e i test. Nessuna fase abilita automaticamente polling, dispatch o esecuzione remota.

## Fase -1 — Fondazioni del repository

- Adottare il monorepo modulare e fissare confini tra apps, packages, integrations e deploy.
- Separare codice proprietario da progetti esterni; definire adapter e contratti versionati.
- Stabilire configurazioni per ambiente, test sintetici e procedure di deployment/rollback.
- Migrare componenti solo dopo confronto con sorgenti live e test di regressione.

**Gate:** struttura e convenzioni documentate; CI valida manifest e sorgenti; nessuna promozione di snapshot storici senza verifica.

## Fase 0 — Baseline e audit

- Inventario runtime Termux, router, Goose, provider, porte, processi e script.
- Mappa dei flussi dati: richiesta, tool call, output, log, file e risposte.
- Verifica ZDR per ogni provider remoto.
- Verifica filtri/redazioni già presenti.
- Definizione dati da anonimizzare e casi di trasformazione reversibile.

**Gate:** mappa flussi e test baseline riproducibili.

## Fase 1 — Rizzo-PII

- Valutare runtime e interfaccia HTTP.
- Definire policy per dati personali e tecnici.
- Integrare soltanto sul confine di egress verso provider remoti, non nel percorso locale utente→modello.
- Preservare mapping locale solo se necessario e protetto.
- Testare falsi positivi/negativi, numeri, nomi, percorsi e codice.
- Verificare che log/errori non reintroducano dati originali.

**Gate:** test automatici e prova end-to-end con dati sintetici.

## Fase 2 — Uso quotidiano e osservabilità

- Comandi status/stop/avvio e controllo processi.
- Cold start, timeout, wake lock e processi orfani.
- Metriche router/modelli.
- Regressione guardia sicurezza, streaming e conferme.
- Analisi log d1 shadow e promozione graduale delle decisioni validate.

**Gate:** sessioni ripetibili e recovery documentato.

## Fase 3 — Offline/notturno e senior locale

- Preparare Spark-X2.6-4B e script di avvio/stop.
- Benchmark MiniCPM vs Spark e candidati.
- Policy offline e degradazione senza rete.
- Copertura guardia anche per streaming.
- Non caricare modelli pesanti oltre il budget RAM.

**Gate:** task offline verificati con rollback.

## Fase 4 — Specialisti

Integrare agenda, AILO, traduzione, matematica, embedding e altri specialisti secondo casi d'uso reali. Ogni integrazione richiede contratto API, preset, test e fallback.

## Fase 5 — Knowledge Base e autosufficienza

Agentic File Search locale, RAG con provenance, wiki strutturata (SiYuan/Graphify da valutare), Mirage per fonti di conoscenza autorizzate, ciclo errore-diagnosi-patch-test-formalizzazione.

## Fase 6 — Prompt, lingua e collaborazione

Prompt Manager statico e misurato, poi dinamico; Language Manager con benchmark; Conversation Manager con fork/stato; Council selettivo e verifiche indipendenti.

## Fase 7 — TermSearch

Aggregatore hybrid AILO + motori web + Qwen 3.5 0.8B + dossier con fonti, secondo le decisioni del progetto.

## Proposta trasversale — Runtime Liara e integrazioni personali

La proposta consolidata, che riunisce diagnosi storica, design di compatibilità, integrazione e piano di test, è in [LIARA.md](LIARA.md). È una direzione candidata, non una fase già avviata.

Ordine di dipendenze suggerito:
1. Runtime compatibile Liara-EuroLLM-1.7B: catalogo tool unico, ChatML, `# Tools`, `<tool_call>`/`<tool_response>`, loop ReAct, validazione e security/consent gate.
2. Agenda Android + Mindwtr.
3. Filesystem confinato e strumenti documentali.
4. Memoria personale cifrata e con provenienza.
5. MCP dinamico con allowlist e isolamento.
6. Email IMAP/SMTP con invio subordinato a conferma.
7. RAG documentale distinta dalla memoria personale.
8. Visione locale come estensione indipendente.

STT, VAD e TTS sono esplicitamente fuori ambito. L'implementazione resta subordinata a test di compatibilità, sicurezza, privacy e Termux; non si importa né vendorizza l'app Liara.

## Lavoro specifico su Liara

L'analisi dei difetti, il design di compatibilità e il protocollo di test sono consolidati in [LIARA.md](LIARA.md), tracciati nell'[issue #13](https://github.com/FrancescoCognome/termoose/issues/13).

Sequenza obbligatoria: completare Fase 0 documentale (contratto GGUF, prompt, catalogo e provenienza); verificare inventario Termux e memoria senza modifiche; eseguire T0 caricabilità/stabilità; soltanto dopo T1-T8 con tool mock e dati sintetici. Nessuna scrittura reale agenda/Mindwtr durante i benchmark. Un prototipo Node.js isolato è ammesso solo dopo i criteri di accettazione. Nessuna scrittura agenda deve dipendere da parametri Liara non validati e non verificati rispetto al messaggio originale.

## Criteri di avanzamento

Servono test ripetibili, esito verificato, limiti noti, rollback, documentazione aggiornata e separazione tra stato runtime e repository.