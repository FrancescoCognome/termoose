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
3. Sul dispositivo, eseguire l'audit read-only della PR e pubblicare una receipt minimizzata. I finding vanno letti e classificati: una receipt non equivale a un esito `clean`.
4. Eseguire separatamente lo smoke manuale soltanto sui byte fissi approvati dal blob SHA `f42fc4630badf6df64906644c733737524ac0e88`; non eseguire codice PR arbitrario.
5. Verificare su GitHub receipt, repository, PR, base e head SHA. Le prove Android restano manuali.

## Stato e limiti verificati

- **Smoke ristretto:** i giri manuali fixed-byte associati a #173 e #203 e il B2 post-rotazione su [#209](https://github.com/FrancescoCognome/termoose/pull/209) sono terminati `passed` su Android. La receipt B2 [è stata pubblicata e riletta](https://github.com/FrancescoCognome/termoose/pull/209#issuecomment-7998181448); identifica la head `8ed9fd3d1f58bfc8b229237e511b331d9efd057f` e il blob approvato `f42fc4630badf6df64906644c733737524ac0e88`. Il comando ha riportato `label_removal.status=removed`; la cronologia eventi GitHub registra successivamente l'evento `unlabeled`, coerente con la rimozione della label. Questo riscontro dalla cronologia eventi non equivale a una GET indipendente dello stato corrente della label. Nessuna credenziale è stata passata al processo figlio; il gate generale è rimasto chiuso e Goose non è stato invocato. Tutte le prove coprono soltanto i byte del blob approvato, non test o codice PR arbitrario.
- **Audit read-only B3:** completato manualmente su Termux sulla PR [#204](https://github.com/FrancescoCognome/termoose/pull/204), con receipt [pubblicata su GitHub](https://github.com/FrancescoCognome/termoose/pull/204#issuecomment-7922809573): 8 controlli PASS, 1 FAIL e 6 finding. La successiva review contestuale ha ricondotto i sei hit a falsi positivi, ma la receipt originale resta `findings` e `secret-scan=failed`, non `clean`; Claude ha accettato la prova come soddisfacimento del gate B3. La PR di audit è stata chiusa senza merge. Questa prova dimostra l'audit read-only e la receipt per quella revisione, non un audit automatico ricorrente.
- **Hardening PR-pinned (24 dicembre 2026):** la PR #214 è integrata in `main` con merge commit `ce66214544ee16b2fc10c84c72a2a47a2c60a0c9`; CI #3022 è success sulla head esatta. Include limiti tree/fetch/worktree/auditor, pin del binario Git e controllo d'identità del report. Non è stata installata o verificata su Termux; il pin locale `trusted-git.json` non è stato creato. Il pin non copre helper esterni o librerie dinamiche.
- **Hardening:** preflight dei due token prima della worktree; il read token viene rimosso dal client prima dell'audit e nessuna credenziale passa ai processi figli. Lock e marker persistenti impediscono tentativi simultanei o retry automatici per la stessa revisione.
- **Publisher:** usa un'allowlist locale di endpoint, metodi e payload; receipt e report sono verificati con read-back. La rimozione di `tab:ready` avviene soltanto dopo receipt verificata. I test CI sono mock/offline e non dimostrano i permessi API effettivi o il runtime Termux.
- **Artefatti:** upload generalizzato non implementato né verificato.
- **Composizione cluster 1:** le PR [#241](https://github.com/FrancescoCognome/termoose/pull/241), #243, #245 e [#246](https://github.com/FrancescoCognome/termoose/pull/246) sono integrate in `main`. La #246 aggiunge ledger SQLite WAL/FULL, grant monouso e claim durevole per run, TTL e recovery `IN_DOUBT`; CI #3225 è PASSED sulla head finale e CI post-merge #3226 è PASSED su `main` (`d508396f291d4457eb61e1fdb8f04f009981f2b8`). Il consumer resta locale e non dispatchable; nessuna verifica Termux completa è implicata.
- **Confine B:** le PR #243 e #245 sono integrate in `main`. `preflight_pinned_request()` verifica snapshot/tree bounded, Git trusted e doctor/self-test senza token/fetch/workspace PR; `materialize_prepared_workspace()` legge il token READ e crea la workspace detached soltanto dopo preflight valido. Il claim durevole è integrato dalla #246 tra preflight e materializzazione, sotto lo stesso lease HOME.

## Gate e capability

- `TAB_DEVTOOLS_EXECUTION_GATE_PASSED = False`.
- `GOOSE_INVOCATION_GATE_PASSED = False`.
- `GOOSE_EXECUTION_GATE_PASSED = False`.
- Goose resta opzionale e hard-disabled.
- Polling, webhook, timer, dispatch generale e task execution remota non sono attivi.
- Worktree, timeout e ambienti ridotti non sono sandbox OS; i processi sotto lo stesso UID Termux possono raggiungere le risorse consentite a quell'UID.

## Documenti canonici

- [Bridge e runbook](BRIDGE.md)
- [Auditor read-only](AUDITOR.md)
- [Modello di sicurezza e autorizzazioni](SECURITY.md)
- [Android companion bridge](ANDROID_COMPANION.md)
- [Roadmap generale](../ROADMAP.md)
- [Decisioni approvate](../DECISIONS.md)
- [Piano di manutenzione documentale](../REPOSITORY_HYGIENE_PLAN.md)

## Proposte in revisione

- [Design del primo cluster operativo](FIRST_CLUSTER_DESIGN.md) — quattro ID registrati, tutti non-dispatchable; prepare/audit locali, read-back GET-only, consumer locale e grant ledger persistente integrato dalla PR #246. Dispatcher, polling e publisher non sono attivi. [Correlazione e grant monouso](GRANT_PROTOCOL.md), [trasporto receipt](RECEIPT_TRANSPORT.md) e [read-back GET-only](RECEIPT_READBACK.md) documentano contratti e limiti.

## Provenienza e prevalenza

Le specifiche e gli snapshot storici TAB sono tracciati nel catalogo documentale; possono contenere stati superati e non sono fonti operative. Per le decisioni prevale `docs/DECISIONS.md`, per le priorità `docs/ROADMAP.md`, per il bridge questa scheda e `BRIDGE.md`. Lo stato live di PR, branch e CI va sempre verificato su GitHub.


## Grant persistente del cluster locale

La PR #246, integrata in `main` con merge commit `d508396f291d4457eb61e1fdb8f04f009981f2b8`, aggiunge `preview_grant()` per mostrare il riepilogo con TTL effettivo e policy, `issue_grant()` vincolato e registrato tramite digest di conferma, il ledger SQLite WAL + `synchronous=FULL` e un claim durevole unico per run. Il consumer locale richiede un grant già confermato, lo consuma dopo il preflight e prima della materializzazione, quindi registra gli outcome di prepare e audit separatamente. TTL default 20 minuti con override locale bounded; clock `CLOCK_BOOTTIME` e boot ID; recovery senza replay, con gli stage pendenti in `IN_DOUBT`.

La tranche è integrata e CI-verificata, ma non è una capability dispatchable. Manca una UI/CLI locale di conferma; `preview_grant()` e `issue_grant()` sono API per un chiamante trusted. Su Termux sono stati verificati clock/boot ID e un test temporaneo SQLite WAL/FULL, permessi 0600 e flock; crash/power-loss, suspend/resume, recovery/concorrenza end-to-end restano da verificare. CI #3225 è PASSED sulla head finale e #3226 sulla main. Dispatcher, polling, publisher, Goose e modifiche al dispositivo restano esclusi.
