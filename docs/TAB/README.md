# TAB — documentazione operativa

**Stato:** CANONICO

**Ruolo:** indice della documentazione corrente del Termoose Agent Bridge (TAB).  
Per lo stato live di PR, branch, commit e CI consultare GitHub; questa scheda descrive il perimetro funzionale e i limiti permanenti.

## Scopo e limiti

TAB mira a collegare GitHub e Termux in un ciclo supervisionato:

1. GitHub ospita codice e richieste di lavoro tracciabili, identificati da repository, PR e SHA.
2. Termux verifica localmente identità, integrità, policy e operation ID ammessi.
3. Un dispatcher locale trusted risolve le operazioni dichiarative in capability predefinite.
4. Le operazioni autorizzate producono risultati minimizzati, legati agli SHA effettivamente verificati.
5. Un publisher separato restituisce receipt e, in futuro, soltanto artefatti ammessi.

Questo è il modello architetturale, non una capacità generale già attiva. Le richieste GitHub non sono autorizzazioni locali.

## Ciclo di sviluppo supervisionato

1. Aprire una PR draft verso `main`, sul repository autorizzato e con branch ammesso dalla policy locale.
2. Eseguire la CI Linux sulla head esatta; verificare il risultato prima di procedere.
3. Sul dispositivo, eseguire l'audit read-only della PR e valutare i finding: una receipt `findings` non equivale a un esito `clean`. La pubblicazione receipt-only è una capability separata, con policy locale default-closed e grant autonomo; le autorizzazioni live storiche sono consumate e non autorizzano nuove pubblicazioni.
4. **Non ripetere lo smoke fixed-byte storico.** Le prove e le autorizzazioni associate sono consumate; il vecchio `bridge_smoke_cli` combina pubblicazione receipt e mutazione della label `tab:ready`. Nessun percorso legacy va invocato senza una nuova decisione esplicita. Vedere [BRIDGE.md](BRIDGE.md) e issue [#249](https://github.com/FrancescoCognome/termoose/issues/249).
5. Verificare su GitHub receipt, repository, PR, base e head SHA. Le prove Android restano manuali.

## Stato e limiti verificati

- **Smoke ristretto:** i giri manuali fixed-byte associati a #173 e #203 e il B2 post-rotazione su [#209](https://github.com/FrancescoCognome/termoose/pull/209) sono terminati `passed` su Android. La receipt B2 [è stata pubblicata e riletta](https://github.com/FrancescoCognome/termoose/pull/209#issuecomment-7998181448); identifica la head `8ed9fd3d1f58bfc8b229237e511b331d9efd057f` e il blob approvato `f42fc4630badf6df64906644c733737524ac0e88`. Il comando ha riportato `label_removal.status=removed`; la cronologia eventi GitHub registra successivamente l'evento `unlabeled`, coerente con la rimozione della label. Questo riscontro dalla cronologia eventi non equivale a una GET indipendente dello stato corrente della label. Nessuna credenziale è stata passata al processo figlio; il gate generale è rimasto chiuso e Goose non è stato invocato. Tutte le prove coprono soltanto i byte del blob approvato, non test o codice PR arbitrario.
- **Audit read-only B3:** completato manualmente su Termux sulla PR [#204](https://github.com/FrancescoCognome/termoose/pull/204), con receipt [pubblicata su GitHub](https://github.com/FrancescoCognome/termoose/pull/204#issuecomment-7922809573): 8 controlli PASS, 1 FAIL e 6 finding. La successiva review contestuale ha ricondotto i sei hit a falsi positivi, ma la receipt originale resta `findings` e `secret-scan=failed`, non `clean`; Claude ha accettato la prova come soddisfacimento del gate B3. La PR di audit è stata chiusa senza merge. Questa prova dimostra l'audit read-only e la receipt per quella revisione, non un audit automatico ricorrente.
- **Hardening PR-pinned (24 dicembre 2026):** la PR #214 è integrata in `main` con merge commit `ce66214544ee16b2fc10c84c72a2a47a2c60a0c9`; CI #3022 è success sulla head esatta. Include limiti tree/fetch/worktree/auditor, pin del binario Git e controllo d'identità del report. La PR #214 non è stata installata come pacchetto sul dispositivo; il prepare V1-A ha successivamente superato il preflight Git trusted e completato il fetch. La provenienza completa di helper e librerie resta UNVERIFIED. Il pin non copre helper esterni o librerie dinamiche.
- **Hardening:** preflight dei due token prima della worktree; il read token viene rimosso dal client prima dell'audit e nessuna credenziale passa ai processi figli. Lock e marker persistenti impediscono tentativi simultanei o retry automatici per la stessa revisione.
- **Publisher V1 legacy:** usa un'allowlist locale di endpoint, metodi e payload; il percorso può pubblicare receipt/report e gestire `tab:ready`, quindi non è receipt-only. Il nuovo publisher PR-cluster è separato: un solo comment POST, grant autonomo, read-back GET-only, policy locale default-disabled e nessuna label operation. È stato usato in due prove manuali one-shot autorizzate separatamente su Termux il 28 dicembre (#311 e #323): un PAT letto e un solo POST per prova, con receipt trovate tramite riconciliazione GET-only successiva. Entrambe le autorizzazioni sono consumate; nessun ulteriore uso del PAT è autorizzato.
- **Artefatti:** upload generalizzato non implementato né verificato.
- **Composizione cluster 1:** il consumer resta locale e non dispatchable; la CLI manuale V1-A + V1-B è stata verificata su Termux il 28 dicembre su PR fixture #311 e poi su PR documentale #323. Prepare riuscito in entrambe; audit `findings` (3/9 su #311, 5/9 su #323), non `clean`; una receipt per prova è stata pubblicata con un solo POST e trovata tramite GET-only successivo. Entrambe le prove hanno usato `--no-report-persistence`. La PR #300 aggiunge il preflight full R5 e la persistenza privata con read-back dopo la validazione pinned; CI è PASSED, ma il profilo R5 full è BLOCKED sul runtime Termux corrente perché il doctor segnala `fs-dir_fd_link: unavailable`; non è stato eseguito un round-trip e non è ammesso un fallback rename/overwrite. Vedere `BRIDGE.md` e `AUDITOR.md`. Il publisher live è stato esercitato soltanto nelle due prove one-shot separate; nessuna label operation, dispatch, polling o Goose è stata eseguita.
- **Confine B:** le PR #243 e #245 sono integrate in main. `preflight_pinned_request()` verifica snapshot/tree bounded, Git trusted, doctor audit-only e self-test full con round-trip sintetico dello store R5 prima del grant; non legge token/fetch e non crea workspace PR. `materialize_prepared_workspace()` legge il token READ e crea la workspace detached soltanto dopo preflight valido. Il claim durevole è integrato dalla PR #246.

## Gate e capability

- `TAB_DEVTOOLS_EXECUTION_GATE_PASSED = False`.
- `GOOSE_INVOCATION_GATE_PASSED = False`.
- `GOOSE_EXECUTION_GATE_PASSED = False`.
- Goose resta opzionale e hard-disabled.
- Polling continuo/background, webhook, timer, dispatch generale e task execution remota non sono attivi. `poll-once` resta un comando foreground separato; la modalità anonima read-only è opt-in.
- Worktree, timeout e ambienti ridotti non sono sandbox OS; i processi sotto lo stesso UID Termux possono raggiungere le risorse consentite a quell'UID.

## Documenti canonici

- [Bridge e runbook](BRIDGE.md)
- [Evidenza operativa del ciclo receipt #370 — 31 dicembre 2026](../archive/E2E_RECEIPT_RECONCILIATION_2026-12-31.md) — readback GET live e stato della registrazione locale, con limiti espliciti.
- [Acquisizione controllata di sorgenti esterni](SOURCE_ACQUISITION.md) — capability manuale e pinned per Mercury Agent; non-dispatchable e non esegue codice.
- [Protocollo di revisione tecnica indipendente](INDEPENDENT_REVIEW_PROTOCOL.md)
- [Auditor read-only](AUDITOR.md)
- [Modello di sicurezza e autorizzazioni](SECURITY.md)
- [Android companion bridge](ANDROID_COMPANION.md)
- [Roadmap generale](../ROADMAP.md)
- [Decisioni approvate](../DECISIONS.md)
- [Piano di manutenzione documentale](../REPOSITORY_HYGIENE_PLAN.md)

## Architettura e proposte in revisione

- [Design del primo cluster operativo](FIRST_CLUSTER_DESIGN.md) — quattro ID del cluster audit-only più `tab.pr.publish_receipt.v1` con grant separato; tutti e cinque non-dispatchable. Prepare/audit locali, read-back GET-only, consumer e grant session-bound sono integrati; il publisher receipt-only è implementato, default-disabled e verificato live due volte su Termux con grant locale one-shot autonomo per ciascuna prova. Entrambe le autorizzazioni sono consumate; dispatcher, polling e label lifecycle restano esclusi.

## Provenienza e prevalenza

Le specifiche e gli snapshot storici TAB sono tracciati nel catalogo documentale; possono contenere stati superati e non sono fonti operative. Per le decisioni prevale `docs/DECISIONS.md`, per le priorità `docs/ROADMAP.md`, per il bridge questa scheda e `BRIDGE.md`. Lo stato live di PR, branch e CI va sempre verificato su GitHub.


## Grant persistente del cluster locale

La PR #246 (branch `feat/tab-persistent-run-grant-20261225`, ora integrata in main) aggiunge `preview_grant()`, `issue_grant()`, ledger SQLite WAL + `synchronous=FULL` e claim durevole unico per run. La PR #251 vincola preview, conferma, emissione, claim e outcome allo stesso lease HOME/session ID; il consumer audit-only esegue preflight → preview → conferma TTY → emissione → claim, quindi registra prepare/audit separatamente. TTL default 20 minuti con override locale bounded; clock `CLOCK_BOOTTIME` e boot ID; recovery senza replay, con gli stage pendenti in `IN_DOUBT`.

La tranche grant è integrata ma non è dispatchable. Il prompt TTY del grant è integrato nella CLI manuale V1-A; non esiste una CLI standalone per gestire grant arbitrari né una UI grafica. Su Termux sono stati verificati clock/boot ID e un test temporaneo SQLite WAL/FULL, permessi e flock; crash/power-loss, suspend/resume e recovery/concorrenza end-to-end restano non verificati. Il publisher receipt-only è implementato dalla PR #253 con grant separato, policy locale default-disabled, un solo POST per invocazione e read-back; due prove live V1-B separate sono state completate il 28 dicembre su PR #311 e #323. Entrambe le autorizzazioni sono consumate e non autorizzano ulteriori usi del token. Dispatcher, polling, label lifecycle, Goose e modifiche al dispositivo restano esclusi.

La review statica post-merge #246 del 26 dicembre (issue #237) aveva individuato due gap: grant `available` riutilizzabili dopo un restart same-boot e preview incompleta. Entrambi sono stati chiusi dalla PR #251, merged in main al commit `577d1f3fd61679f8659caf302ca6f58f57d28c3c`. CI PR #51944491951 è PASSED sulla head esatta: 28 test documentazione, 111 router e 818 TAB offline; CI post-merge #51944654180 è PASSED sulla main esatta.

## Session-bound grant — integrato in main

La PR #251 vincola preview, conferma locale, emissione, claim e outcome allo stesso lease HOME con UUID di sessione. La preview include descrizione, effetti, precondizioni, classe di rischio e credenziali per ogni stage grantabile; il digest copre il riepilogo completo e distingue preflight già completato dagli effetti successivi alla conferma. Prepare e audit sono grantabili nel cluster audit-only; `publish_receipt` è grantabile soltanto come operazione singola separata. Snapshot e reconcile restano non grantabili. La migrazione ledger v1→v2 invalida i grant AVAILABLE legacy e porta i run CLAIMED incompleti in IN_DOUBT. Il prompt locale neutralizza controlli/bidi e richiede esattamente `CONFERMA` con stdin e stdout TTY; input non interattivo annulla. Il ledger impone l'ordine prepare → audit. Tutti gli operation ID restano `dispatch_enabled=False`.

Il callback di conferma non è una CLI autonoma né una UI grafica: viene invocato dalla CLI manuale V1-A. Il run V1-A del 27 dicembre ha esercitato su Termux preview, conferma TTY, grant monouso, prepare e audit; l'audit ha restituito `findings` (3/9), non `clean`. Il 28 dicembre il percorso V1-A è stato ripetuto con `--no-report-persistence` su #311 e sulla PR documentale #323; gli audit hanno restituito rispettivamente `findings` (3/9) e `findings` (5/9), non `clean`. I test CI restano mock/offline per i casi di recovery. Crash/power-loss, suspend/resume, concorrenza multiprocesso e recovery end-to-end restano non verificati. Le due prove manuali V1-B receipt-only sono state eseguite con autorizzazioni one-shot distinte; entrambe sono consumate e non autorizzano altri usi del PAT. Polling, dispatch, Goose e modifiche a app/policy del dispositivo restano esclusi. Il codice publisher resta default-disabled.

## Aggiornamento bridge — 28 dicembre 2026

La CLI V1-A mantiene l'audit locale come comportamento predefinito. La PR [#306](https://github.com/FrancescoCognome/termoose/pull/306) è merged nel commit `5da46ec34e9036305d4299374dae5c8ca8d1cec9`. Collega in modo opt-in il publisher receipt-only V1-B: richiede `--anonymous-fetch`, `--publish-receipt` e `--accept-repo-wide-issues-write`; esegue V1-B soltanto dopo una receipt V1-A completata e usa un grant autonomo con preview TTY. CI exact-head #3547 e post-merge #3548 sono PASSED. Il publisher live è stato invocato una volta sulla PR fixture #311 e una volta sulla PR documentale #323, con autorizzazioni separate; entrambe le receipt sono state ritrovate con GET-only successivo. Nessun ulteriore uso del PAT è autorizzato.

Le prove Termux del 28 dicembre su #311 e #323 hanno usato la modalità `--no-report-persistence`; gli audit hanno restituito `findings`, non `clean` (3/9 e 5/9). La persistenza privata R5 introdotta da #300 è BLOCKED sul runtime Termux corrente: il doctor segnala `fs-dir_fd_link: unavailable`; non è stato eseguito un round-trip R5. Il PAT publisher è stato letto una volta per ciascuna prova e un solo POST commento è stato eseguito per prova; nessuna label operation è stata eseguita. Il publisher non è attivo per default; tutte le operation restano non-dispatchable e polling/dispatch/Goose restano disabilitati. R5 private report persistence resta BLOCKED sul runtime Termux corrente (`fs-dir_fd_link: unavailable`); nessun fallback rename/overwrite è ammesso.


## Acquisizione e ispezione controllata di sorgenti esterni

La capability `tab.source.acquire.v1` è integrata in main (PR #327) ed è stata VERIFIED su Termux il 28 dicembre 2026 per Mercury Agent v1.5.7: 2.694 file regolari, 63.278.030 byte, zero symlink e zero file eseguibili; manifest, pin e permessi privati verificati. Richiede TTY e conferma esatta, usa il Git trusted e i pin locali, applica limiti a tree/file/path/pack/tempo/spazio e non esegue il codice. Il tag upstream è unsigned; il pin non autentica l'autore. La sorgente è acquisita, ma Mercury non è installato, configurato o avviato.

La nuova capability `tab.source.inspect.v1` aggiunge una verifica locale read-only ripetibile del manifest, dei ref tag/commit/tree, dei path effettivi, dei permessi e dello SHA-1 Git di ogni blob già acquisito. Usa il bare repository locale, non fa rete e non scrive; non richiede TTY perché non muta lo stato. È registrata come `implemented_readonly_local`, ma resta non grantable e non-dispatchable. Nessuna delle due capability installa o avvia Mercury. Dettagli in [SOURCE_ACQUISITION.md](SOURCE_ACQUISITION.md).

## Task orchestrator Git-only

Il task inbox e il consumer PR-pinned sono due percorsi distinti. Il primo è già implementato con `poll-once`, `run_task_once()` e `publish_prepared_task()`; non va duplicato. La modalità opt-in `poll-once --anonymous-fetch` usa soltanto il remote pubblico allowlisted e il ref `main`, disabilita credential helper/SSH/header/cookie/netrc/client certificate/proxy e redirect, e rifiuta qualsiasi `--prepare-task-id`. È read-only lato GitHub: aggiorna metadati Git locali (`FETCH_HEAD`, il ref locale `refs/remotes/origin/main` e object database; lock temporaneo), non crea claim, workspace, branch o PR. La modalità autenticata esistente resta invariata. Stato: IMPLEMENTED, CI-TESTED e VERIFIED su Termux il 28 dicembre 2026 con esito `no-pending-tasks` (zero task); nessun claim, prepare o task execution. Vedere [BRIDGE.md](BRIDGE.md).
