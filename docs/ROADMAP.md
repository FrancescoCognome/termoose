# Roadmap

**Stato:** CANONICO

## Piano esecutivo corrente

Questa sezione governa le priorità e i gate correnti. Gli audit e le roadmap datate conservano la provenienza storica e non prevalgono sullo stato live. Il [modello di rischio](THREAT_MODEL.md) definisce la priorità di prevenzione degli errori; non apre gate runtime.

## Priorità operative correnti — 27 dicembre 2026

Questa fotografia sostituisce le precedenti note operative quando divergono; le evidenze storiche restano conservate.

**P0 — completare il bridge manuale V1-A/V1-B senza aprire dispatch generale.**

- **PR #270 — MERGED / VERIFIED:** commit `326f743730acb33a69427e5ee642980d940c4d54`; CI exact-head #3410 e post-merge #3417 **PASSED**. La riconciliazione dopo DELETE ambigua di `tab:ready` è GET-only: un head race non genera POST di riaccodamento. La separazione completa del publisher legacy (commento + DELETE) resta aperta nell'issue #249. Nota di processo: la PR è stata integrata con metodo squash, mentre `CONTRIBUTING.md` prescrive merge commit; scostamento registrato, senza impatto sul fix. Le prossime integrazioni seguiranno la convenzione merge commit; nessuna regola di governance è stata modificata.
- **V1-A — IMPLEMENTED / TESTED, runtime Termux BLOCKED / UNVERIFIED:** il login settimanale è stato configurato localmente; il primo tentativo sul target innocuo #269 è terminato `blocked` prima di prepare/audit/receipt. Nessun retry è stato eseguito. Il primo comando usava il pin iniziale `a0cdb14a7ea6caf59e1933c43affc12ffee570ad`; la branch target è poi avanzata per aggiornamenti documentali, e il suo head live corrente è `17fe33476c5e530c645ed2f66333083ec5ff019b` (il file target innocuo è invariato). La causa locale del blocco resta in diagnosi read-only. Non dichiarare V1-A end-to-end operativo finché un singolo run completo non produce una receipt verificata.
- **PR #283 — Draft:** integra il login settimanale sugli entrypoint manuali TAB sensibili e preserva il no-requeue di #270 nel fixed-byte smoke. Head `bc8e5fcdfb58cb3cb2c2bd19a5b74c45eb38a3a4`; creata su main `2c3d28b66cc7df8f139d72df71d784e462467089`. CI exact-head #3431 **PASSED**: 316 file tracked, 28 test documentali, 111 router, 907 TAB offline. Dopo il merge documentale #285, main è avanzato; il confronto live mostra 18 file nel diff e 2 commit behind (solo storia della PR roadmap), con `mergeable=false`. Prima del merge la branch va riallineata al main corrente e sottoposta a nuova CI exact-head. La PR non è ancora merged e il runtime V1-A resta bloccato.
- **PR #269 — target di test, Draft/open:** documento innocuo, base SHA `45b84fa8a195c441be65af932dcec3ae98ad9200`, head SHA corrente `17fe33476c5e530c645ed2f66333083ec5ff019b`. È un input temporaneo di audit, non va mergiato. Il primo tentativo è stato blocked; non ripetere finché la causa locale non è compresa. Un eventuale run futuro deve riconciliare live e usare il pin head corrente.
- **V1-B — PROPOSED / Draft, non attivo:** PR #284 aggiunge alla CLI l'opt-in `--publish-receipt` insieme a `--accept-repo-wide-issues-write`, e richiede `--anonymous-fetch` per impedire il riuso anticipato del PAT publisher nella fase V1-A. Il publisher usa grant e conferma TTY separati, legge il PAT dedicato soltanto dopo il claim, invia un solo commento e fa read-back GET-only; nessuna label operation o retry. Head `054a614db6933644952a1350b5595388cfb0289f`, stacked su #283 head `bc8e5fcdfb58cb3cb2c2bd19a5b74c45eb38a3a4`, diff 5 file/5 commit ahead-only. Il tree combinato clean-main #3425 ha superato 316 file tracked, 28 test documentali, 111 router e 914 TAB; non è una CI sulla SHA esatta di #284. Nessun token publisher è stato creato/letto e nessun POST live è stato eseguito.
- Il PAT richiesto da V1-B deve essere fine-grained e limitato al solo repository `FrancescoCognome/termoose`, con permesso `Issues: write`; GitHub applica comunque tale scope all'intero repository. L'accettazione resta esplicita per invocazione tramite flag locale e grant TTY. Nessun segreto va condiviso in chat o repository.
- Il catalogo `pr_cluster_operations.py` mantiene `dispatch_enabled=False` per tutte le operation. `dequeue_ready` e `requeue_ready` restano non registrati. Polling, dispatch automatico, codice PR arbitrario e Goose restano disabilitati/non autorizzati.

**Sequenza operativa successiva:**
1. Completare la diagnosi locale read-only del blocco V1-A; nessun retry prima di conoscere la causa.
2. Eseguire una sola prova V1-A audit-only completa sul target #269, riconciliando live e usando base/head correnti, con conferma TTY esplicita.
3. Solo dopo esito V1-A verificato, completare review e integrare #283 con merge commit.
4. Configurare localmente il PAT publisher dedicato senza esporlo; completare CI exact-head/review di #284, integrarlo con merge commit e svolgere un singolo round-trip V1-B con doppio grant/TTY e read-back.
5. Valutare separatamente il lifecycle label legacy e i gate per eventuale dispatch. Nessun polling/dispatch/Goose prima di verificare isolamento OS, restrizioni egress, autenticazione, integrità/provenienza, auditing e recovery; l'autorizzazione generale non sostituisce questi gate tecnici.

## Fotografia precedente — 26 dicembre 2026

**P0 — F8 chiusa; preservare le evidenze senza ampliare i gate.** L'issue #197 è chiusa. F7 è integrata in `main`; il rapporto G5 definitivo post-F7 è stato acquisito da GLM: criteri PIANO-U1 raggiunti e 7/7 metriche a obiettivo, con limiti e riserve non bloccanti registrati nell'issue #197. La rotazione TAB e i controlli post-rotazione sono stati completati: READ verificato via GraphQL queue e Contents API; PUBLISHER verificato con letture API e pubblicazione/read-back della receipt B2. La prova B2 manuale su Android ha eseguito esclusivamente il blob fixed-byte approvato e la receipt è stata riletta da GitHub. La cronologia eventi GitHub della PR #209 registra `unlabeled` per `tab:ready` dopo la receipt: è evidenza dell'evento, non un GET indipendente dello stato della label. B3 resta l'audit read-only su #204 con esito `findings`, non `clean`.

La documentazione F8 è stata riconciliata con il merge della PR #210; la CI PR e post-merge sono verificate. Il proprietario ha deciso di conservare i due report unici nel branch `audit/codebase-bridge-reports-2026-12-17`, senza ulteriore pubblicazione, integrazione o cancellazione. I branch residui sono classificati nell'issue #197: non integrare branch storici/duplicati né riprodurre materiale legacy del router. La pulizia dei riferimenti residui resta subordinata alla classificazione, alla conservazione delle evidenze e all'autorizzazione esplicita del proprietario. L'eventuale indisponibilità di `delete-ref` in una specifica integrazione è un limite dello strumento, non un divieto generale del repository; usare soltanto capacità GitHub autorizzate, senza aggirare i controlli. Questa PR non autorizza cancellazioni.

**Limite noto di governance (verificato il 24 dicembre 2026):** il repository è pubblico; `main` non ha branch protection né ruleset e GitHub consente merge commit, squash e rebase, mentre `CONTRIBUTING.md` prescrive merge commit e D-026 vieta la scrittura diretta su `main`. La configurazione non impone quindi tutte le regole documentate. Nessuna impostazione viene modificata da questa PR: ogni intervento di governance richiede una decisione esplicita del proprietario. G-EXEC (CI GitHub per test delle PR reali) e G-REPO (nessuna rinomina del repository in questa fase) sono decisioni già prese. Termux Vault resta facoltativo e non blocca F8.

**P0 parallelo — mantenere il bridge limitato e verificabile.** Le prove fixed-byte su #173, #203 e #209 non aprono i gate generali, non attestano un dispatcher generale e non sostituiscono isolamento OS/egress. B3 resta un audit read-only con esito `findings`, non `clean`. Nessun polling, dispatch automatico, codice PR arbitrario o Goose è autorizzato.

**P0 parallelo — contenimento degli errori operativi.** Mantenere preflight, dry-run, autorizzazioni graduate, conferme per le operazioni distruttive, backup/rollback, idempotenza, recovery, timeout e audit. Input remoti e dipendenze restano non attendibili. Il modello canonico è [THREAT_MODEL.md](THREAT_MODEL.md).

**Fotografia operativa — 26 dicembre 2026 (storica V1-A/V1-B):**

- La CLI locale foreground `pr_cluster_audit_cli.py` è integrata (PR #256): carica configurazione trusted fissa, accetta soltanto repository/PR/ref/SHA e token file espliciti, invoca il consumer audit-only e stampa una receipt sanitizzata. Non espone publisher, dispatcher, polling, script o path arbitrari.
- I test di regressione del consumer per read-back post-claim incompleto/bloccato e timeout non valido sono integrati (PR #259). Le correzioni Trusted Git Android sono integrate: policy owner/group ristretta (PR #257), chiarimento documentale (PR #261) e compatibilità Bionic del solo sottoprocesso `git --version` (PR #262).
- **V1-A:** intake PR-pinned, validazione, conferma TTY legata alla sessione HOME, prepare/audit trusted, claim monouso e receipt locale sono **IMPLEMENTED / TESTED**. La CLI mantiene la modalità READ-token esistente e aggiunge `--anonymous-fetch`, opt-in soltanto per il repository pubblico allowlisted: nessun token viene letto e non esiste fallback autenticato. Le regressioni offline coprono entrambe le modalità; questo non costituisce prova runtime su Android. Il probe Trusted Git post-fix su Termux è **PASSED** (`written=false`, `provenance_verified=false`); la configurazione locale e il preflight auditor isolato (doctor + self-test) sono **VERIFIED / PASSED**. La provenienza completa di helper/librerie e il runbook V1-A end-to-end restano **UNVERIFIED**.
- **V1-B:** il read-back GET-only e il publisher receipt-only sono implementati e testati offline, ma la pubblicazione live resta **BLOCKED** in attesa della decisione D-2 sull'uso del PAT repo-wide `Issues: write`. Nessun token reale, POST live o mutazione label è autorizzato da questa roadmap.
- Tutti gli operation ID restano `dispatch_enabled=False`; polling, dispatch, codice PR, Goose e lifecycle `tab:ready` restano disabilitati/non autorizzati.
- Vincolo di regressione: ogni hardening futuro deve preservare le funzionalità bridge già ottenute. Le modifiche devono essere incrementali e retrocompatibili, con test di regressione sulle funzionalità coinvolte; le modifiche a rischio non controllato vanno isolate/opt-in o non introdotte.

**Stato del primo cluster B/C:**
- L'hardening della milestone B1/B2 è avanzato con la PR #214, ma ciò non equivale al completamento del cluster operativo.
- Il catalogo `pr_cluster_operations.py` registra quattro ID del cluster audit-only (`snapshot`, `prepare_audit`, `audit_trusted`, `reconcile_receipt`) più `publish_receipt` come quinta capability separata. Tutti hanno `dispatch_enabled=False`; `snapshot` e `reconcile_receipt` sono `metadata_only`, prepare/audit sono stage locali read-only, mentre `publish_receipt` è `implemented_mutating_local`, grantable soltanto come operazione singola e protetto da policy locale default-disabled. `dequeue_ready` e `requeue_ready` restano non registrati.
- Le PR #222, #226, #228, #230 e #232 sono integrate in `main`; le PR #241, #246 e #251 hanno integrato consumer locale audit-only, grant persistente e conferma legata alla sessione. #228 implementa lo stage locale read-only `audit_trusted`; #230 integra envelope/parser/correlazione receipt v1; #232 integra il read-back GET-only anonimo bounded; #246 integra ledger SQLite WAL/FULL, TTL locale bounded, claim atomico e recovery conservativa; #251 aggiunge UUID per lease HOME, migrazione fail-closed, preview completa, prompt TTY esatto e ordine degli outcome. La PR #253 implementa il publisher receipt-only con POST fisso one-shot, grant autonomo, policy locale default-disabled, recheck PR/receipt post-claim e read-back GET-only. CI #51948792751 è PASSED sulla head esatta `683d49ed0b015eb8359e0cb487f77938402e0e76`: repository validation (309 file tracked, 149 Python, 8 shell), 28 test documentazione, 111 router e 848 TAB offline. Nessun token reale o API mutativa live è stato usato. Il vecchio publisher V1 combinato resta da migrare; l'issue #249 resta aperta. L'uso live del PAT `Issues: write` repo-wide e il lifecycle label restano decisioni separate.
- La PR #214 non è stata installata né testata su Termux. In una successiva verifica owner-authorized, la configurazione Trusted Git locale è stata predisposta e verificata (schema, proprietà, modalità, link, hash e versione) e il preflight isolato della release auditor trusted è passato; questo non prova l'installazione della PR #214 né la V1-A end-to-end. La provenienza completa di helper/librerie resta **UNVERIFIED**.
- Il comando locale V1-A `pr_cluster_audit_cli.py` (issue #255) chiude il gap di integrazione PR-pinned del cluster audit-only: singolo comando foreground che carica la configurazione locale fissa (repository allowlisted, policy grant `tab-audit-cluster-policy-v1` TTL 1200/7200, auditor root locale, schemi v1), costruisce e valida la request canonica prepare→audit dai soli argomenti espliciti, invoca direttamente `run_audit_only_cluster()` e stampa solo la receipt sanitizzata con dichiarazioni negative esplicite. Nessun publisher, dispatch, polling, lifecycle label o percorso `pr_verifier_cli --publish-report`; la conferma resta il prompt TTY session-bound del consumer. Test mock/offline; la verifica runtime resta una prova manuale separata su Termux del proprietario. V1-B (round-trip GitHub della receipt) resta bloccata sulla decisione D-2.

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