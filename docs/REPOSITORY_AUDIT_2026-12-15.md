# Audit del repository Termoose — 15 dicembre 2026

**Repository privato:** `FrancescoCognome/termoose`  
**Repository pubblico CI:** `FrancescoCognome/termoose-public`  
**Tipo:** audit read-only di GitHub, documentazione, PR, struttura e sorgenti selezionate.  
**Non eseguito:** test locali, CI privata, comandi Termux, modifiche al dispositivo, polling, dispatch, task execution, publisher live o merge. È stata chiusa solo la PR #158 come superseded, senza cancellarne il branch.

## 1. Sintesi esecutiva

Il repository non è privo di valore né composto soltanto da codice inutile. Ha però un debito organizzativo elevato: `main` è indietro, il lavoro TAB vive in una catena molto lunga di PR draft, alcune architetture storiche restano presentate come correnti e l'inventario dei sorgenti non copre tutti i file presenti nei branch di sviluppo.

La cronologia decisionale recuperata e verificata nelle fonti del progetto è: 7 dicembre, pipeline TAB Git-only supervisionata; 11 dicembre, D-026 stabilisce la PR draft come unità di lavoro; 12 dicembre, l'architettura ibrida distingue execution bridge GitHub–Termux e Android companion e rinvia Goose; 15 dicembre, D-027 mette il ciclo GitHub–Termux al primo posto e D-028 chiarisce che il bridge deve eseguire il codice pubblicato al commit SHA esatto e riportarne l'output su GitHub. Le decisioni più recenti prevalgono sulla precedente direzione Goose/inbox.

La priorità architetturale attuale è il ciclo **GitHub → Termux → GitHub**:
- PR draft come unità di lavoro;
- fetch del commit esatto pubblicato;
- dispatcher TAB locale e deterministico;
- operation ID e parametri tipizzati, autorizzati dalla policy locale;
- esecuzione del codice del commit attraverso entrypoint/profili allowlisted;
- ritorno di output, report redatti e artefatti consentiti su GitHub;
- Goose facoltativo e differito.

La distinzione tra codice disponibile e capacità operativa è essenziale: il branch di sviluppo contiene componenti utili, ma il ciclo end-to-end non è ancora dimostrato sul dispositivo.

## 2. Baseline GitHub

### Repository privato

- `main` è il branch predefinito.
- HEAD osservata: `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b`, commit del 30 novembre 2026.
- Albero Git di `main`: 198 entry; nessuna directory `coordination/`; 17 entry sotto `apps/router/`.
- La documentazione su `main` dichiara ancora una baseline del 27 novembre e presenta Goose come agente operativo di Termux.
- Il branch della PR #157, `docs/tab-auditor-r354-termux-preflight-20261215`, HEAD `6ae03b851e5e2016910d0f3d750524b94934ace2`, contiene 348 entry. È una linea di sviluppo non ancora integrata in `main`.

**Conseguenza:** chi legge soltanto `main` non vede il codice TAB più recente. La baseline di sviluppo non deve essere descritta come già presente nel branch principale.

### Pull request

La rilevazione iniziale era di **93 PR aperte, tutte draft**. Dopo la creazione di #159, #160, #161 e #162 e la chiusura non-merged della #158 come superseded da #159, il totale corrente è **96 PR aperte, tutte draft**. Non c'è una PR non-draft pronta per l'integrazione. Le PR sono distribuite su molte basi stacked e rami paralleli.

| PR | Stato e contenuto | Valutazione |
|---|---|---|
| #43–#46 | Prime tranche TAB, worker offline/Git adapter e design Goose | Catena storica iniziale; #46 formalizza la direzione Goose poi superata per il primo alpha |
| #123 | Hardening del publisher legacy | `mergeable=false`; è la base della #124 |
| #124 | Orchestrator Git-only: 75 file, +13.689 / -237 | Tranche molto ampia; CI success sulla head osservata, ma pipeline legacy si ferma al publication preflight e non esegue il codice del task |
| #146 | Android bridge read-only: 18 file, +2.995 / -19 | PR draft, CI success sulla head osservata; bridge fixed-purpose, non esecutore del codice GitHub |
| #148 | Auditor PR-driven e integrazione con #146 | PR draft; workflow failure senza dettagli step/log disponibili, quindi causa non classificata |
| #149–#155 | Intake PR, autenticazione Git fetch, publisher diagnostics, secret scanner e bundle R3.5.4 | Catena di miglioramenti dell'auditor/verifier; #155 non ha una run CI privata osservata |
| #157 | Documentazione installazione/preflight R3.5.4 | PR draft su #155; nessuna CI privata avviata |
| #158 | Prompt e priorità automazione | **Chiusa senza merge** come superseded da #159; prompt e D-027 integrati, addendum TAB gaps superato da D-027/D-028 |
| #159 | Riconciliazione documentale e inventario | Draft, 13 file, +497 / -26; base #157; mergeable true. Non modifica `main` |
| #160 | Kill switch statico per l'esecuzione di codice PR | Draft, 8 file; base #159; mergeable true. Il gate resta `False`; test aggiunti ma non eseguiti |
| #161 | Separazione credenziali read/fetch e publisher | Draft, 10 file; base #160; worktree prefetch e token clearing prima dei check; test aggiunti ma non eseguiti |
| #162 | Allowlist ambiente dei processi router | Draft, 2 file; base #161; test aggiunto ma non eseguito |

Altri rilievi sulla catena:
- #151 e #152 sono branch fratelli sulla stessa base e implementano modifiche sovrapposte allo stesso flusso di autenticazione Git HTTPS con PAT Basic. Occorre confrontare i diff finali e consolidare una sola soluzione prima di qualunque integrazione.
- #156 è basata su una vecchia head della #155 (`3328a520...`), mentre la #155 è avanzata a `1567b333...`; #156 è `mergeable=false`. Non va integrata senza riallineamento e revisione.
- #157 è basata sulla head corrente #155. #158, già chiusa come superseded da #159, era una linea parallela basata sulla #124; i suoi contenuti non vanno sommati automaticamente.
- Il fatto che #124/#146 risultino mergeable rispetto alle rispettive basi non rende integrabile l'intera catena: #123 è non-mergeable e tutte le PR restano draft.

### Linee e dipendenze delle PR

- **Radici su `main`:** #43 (TAB), #81 (regole ignore/security), #82 (diagnostica Goose) e #89 (Bearer auth del router legacy).
- **TAB storico:** #43 → #44 → #45 → #46; #48–#74 continuano la linea V1-E–V1-AA (policy, workspace, check statici, publisher e orchestrazione inbox). #90–#122 proseguono con polling, recovery, Goose/provider e relativi hardening.
- **Orchestrator Git-only:** #123 → #124. Sulla base #124 sono parallele #125 (Goose synthetic smoke), #143 (readiness), #144 (poll stop), #146 (Android bridge + profilo Goose dormiente) e #147 (recovery tests). #158 (prompt) è stata chiusa come superseded da #159. Queste PR non sono tutte prerequisiti del percorso PR-driven.
- **Android isolated bridge spike:** #140 → (#141, #142); issue #145 segue l'integrazione del protocollo read-only. È un percorso separato dall'execution bridge GitHub–Termux.
- **PR verifier/auditor:** #146 → #148 → #149 → #150 → (#151, #152) → #153 → #154 → #155 → (#156, #157) → #159 → #160 → #161. #151 è un ramo fratello non incluso nella catena di #153; #156 è stale/non-mergeable, mentre #157 è la base della pulizia attuale. #158 è chiusa come superseded da #159.
- **Router child-process environment:** #162 è una correzione separata basata su #161; limita le variabili ereditate dai processi llama-server e non entra nel percorso PR verifier.
- Le PR #126–#139 sono una linea di provider/Goose e Android isolated-process. Restano fuori dal primo alpha e non vanno confuse con il bridge di esecuzione.

La lista live delle issue aperte è di 5: #47 (priorità TAB), #145 (Android bridge read-only), #92 (startup router legacy), #13 e #11 (Liara). Solo #47 e #145 sono direttamente collegate alla linea TAB attuale; le altre restano workstream separati.

### CI osservata

- #124: workflow Repository validation success sulla head `1c40921...`.
- #146: workflow Repository validation success sulla head `b5e7f747...`.
- #148: workflow failure; il job disponibile non espone step né log, quindi non è possibile attribuire il fallimento al codice.
- #158: workflow failure senza step/log disponibili; PR successivamente chiusa come superseded da #159, non per il fallimento CI.
- #155, #157, #159, #160, #161 e #162: nessuna run privata osservata sulle head controllate; la documentazione di progetto indica che la CI privata non viene avviata per questa linea.
- Nessuna CI è stata avviata durante questo audit.

Le CI Linux, anche quando verdi, non certificano Termux, isolamento OS o sicurezza runtime.

## 3. Stato effettivo delle capacità TAB

| Capacità | Evidenza nel codice/documentazione | Stato corretto |
|---|---|---|
| Intake PR | `pr_queue.py` / `pr_queue_cli.py`, GraphQL bounded per PR draft `tab:ready` | Implementato nel branch, non verificato live su Termux |
| Verifica identità | Repository, base/head ref e SHA validati | Implementato nel branch |
| Fetch del commit | `pr_worktree.py`, mirror bare e worktree detached exact-SHA | Implementato nel branch |
| Audit | `pr_audit.py` invoca un auditor trusted installato separatamente | Implementato; R3.5.4 è documentato come installato e con doctor/self-test superati, ma inattivo e non eseguito su un checkout reale |
| Test/build | `tab_devtools.py` offre profili fissi repo-validation, router regression, TAB worker regression e CI-all | Nel branch auditato richiedeva soltanto flag espliciti e non aveva un kill switch OS/egress statico: finding di sicurezza. La PR di follow-up aggiunge il gate locale hard-disabled; anche dopo l'apertura eseguirà codice PR sotto lo stesso UID Termux |
| Isolamento | Ambiente ridotto, timeout, output cap, process group cleanup e worktree | Non è sandbox OS; l'egress generale non è bloccato dal codice mostrato |
| Pubblicazione report | `pr_report_publisher.py` commento redatto e label | Implementato nel branch; non carica ancora file/artefatti. La baseline #160 usava lo stesso PAT per intake/fetch e publisher; PR #161 introduce credenziali distinte, prepara tutti i worktree prima dei check e azzera i riferimenti al read PAT prima di avviare subprocess; carica il publisher PAT solo dopo audit/check, immediatamente prima della pubblicazione esplicitamente richiesta |
| Polling live PR-driven | Il verifier è invocabile da CLI; nessuna attivazione persistente provata | Solo invocazione manuale one-shot osservata nel codice; non attivo/verificato |
| Legacy inbox polling | `orchestrator_cli.py` espone `poll-once` e `poll-bounded`; quest'ultimo richiede `--enable-scheduler`, è foreground, limitato a 10 cicli e read-only. `poll-once` può preparare un task solo con `--prepare-task-id` esplicito | Codice legacy presente, nessun servizio/attivazione osservato; non è il percorso PR-driven. Non ha un kill switch OS/egress statico: non attivarlo senza decisione e gate separati |
| Android companion | `android_bridge.py` e transport consentono solo `status` e `isolated_probe`; rifiutano `execute` e campi shell | Bridge metadata/probe fixed-purpose, non execution bridge |
| Legacy task publisher | `publisher.py` può pubblicare branch snapshot e draft PR dopo check e LocalPolicy grant | Percorso inbox legacy, distinto dal publisher report PR-driven; non usato nel primo alpha |
| Goose invocation/execution | `goose_executor.py` richiede due static gate, entrambi `False`; `execute_task_once` richiede anche autorizzazioni one-shot e LocalPolicy | Hard-disabled; nessuna invocazione |
| Workspace MCP | `workspace_mcp.py` espone operazioni file limitate a scope, inclusi write/delete, usate dal profilo Goose | Codice legacy non collegato al PR verifier; inattivo con Goose hard-disabled |
| Goose | Adapter e orchestratore legacy presenti, gate statici chiusi | Facoltativo, differito, non prerequisito |
| Round-trip completo | Nessuna prova osservata di PR → esecuzione codice al commit → output/artefatto su GitHub → nuova iterazione | **Non verificato** |

La distinzione centrale è tra:
1. **GitHub–Termux execution bridge**, da completare: recupera codice dal commit esatto, esegue operazioni autorizzate e restituisce risultati;
2. **Android companion/RunCommand bridge**, già presente in forma fixed-purpose: trasporta soltanto richieste Android esplicitamente definite.

La PR draft è il task envelope del primo alpha. Il codice viene eseguito così come pubblicato al commit verificato, ma soltanto tramite operation ID e profili locali allowlisted. La PR non può fornire shell, argv, script inline o percorsi arbitrari.

## 4. Problemi documentali e inventario

### Contraddizioni e documenti storici

All'audit baseline (#157) i seguenti disallineamenti erano presenti; le correzioni documentali sono state avviate in #159, senza modificare `main`:
- Il README su `main` e quello nel branch #157 presentavano Goose come agente operativo corrente. #159 aggiorna il README nel ramo di sviluppo; `main` resta invariato fino a un eventuale merge autorizzato.
- `DECISIONS.md` conteneva D-001/D-022 Goose-centered e D-026 PR-driven, ma non D-027/D-028. #159 aggiunge le due decisioni e chiarisce il loro ambito.
- `ROADMAP.md` dava precedenza al Read-Only Auditor. #159 riporta il ciclo GitHub–Termux–GitHub a P0 e mantiene l'auditor come componente.
- `coordination/README.md`, `coordination/worker/README.md` e `coordination/PROTOCOL.md` mescolavano snapshot legacy Goose/inbox con il percorso PR-driven. #159 separa esplicitamente le due linee.
- `TERMOOSE_AGENT_BRIDGE_DESIGN.md` e `TAB_AUTOMATION_GAPS_AND_NEXT_STEPS_2026-12-07.md` non segnalavano con sufficiente evidenza la loro natura storica. #159 aggiunge banner di superamento senza cancellare contenuti.
- `docs/README.md` conteneva un anchor R3.5.3 errato; #159 lo corregge.

### Manifest

Sul branch #157:
- `docs/manifest.json` aveva `baseline_date=2026-11-27`.
- Tutti i documenti Markdown sotto `docs/` risultavano indicizzati.
- Sulla baseline #157 mancavano dall'array `application_code` **9 file Python attivi/tooling** e dall'array `test_code` **19 test Python**.
- `scripts/validate_repo.py` controlla che i percorsi dichiarati esistano e che i documenti Markdown siano tutti indicizzati, ma non confronta l'inventario con tutti i sorgenti/test tracciati.

**Correzione in #159:** il manifest passa a `baseline_date=2026-12-15`, aggiunge tutti i 9 file e i 19 test mancanti e registra i nuovi documenti. La copertura verificata sul branch #159 è 56 file application/tooling, 49 test e tutti i 103 documenti Markdown sotto `docs/`; nessun percorso dichiarato mancante. Resta aperto il miglioramento del validatore affinché in futuro controlli anche la completezza degli inventari, non soltanto l'esistenza dei percorsi.

Queste omissioni erano problemi di tracciabilità/inventario; non dimostravano che i file mancanti fossero codice errato.

## 5. Repository pubblico e CI

`FrancescoCognome/termoose-public` è un repository indipendente, non un mirror:
- `main` contiene 28 entry.
- L'unica PR aperta è #1, draft, per il TAB Read-Only Auditor R3.5.3: 17 file, +4.439 / -5.
- La PR #1 documenta CI push #24 e pull_request #25 success sulla head `9f2e631...`.
- La tranche pubblica contiene auditor/deployment/test sintetici; non contiene il bridge privato completo né certifica Termux.
- Nessun trasferimento automatico dal privato al pubblico è stato rilevato o eseguito.

R3.5.4 e le modifiche private successive non vanno copiate nel pubblico senza allowlist, revisione privacy/sicurezza, fixture sintetiche e pin rigenerati sul repository pubblico.

## 6. Valutazione tecnica

### Router mantenuto — workstream separato dal P0 TAB

La review mirata dei 16 moduli `apps/router/` rileva una base modulare, ma non un runtime Termux verificato:
- Bearer auth fail-closed sulle API, `/status` pubblico e bind loopback imposto da `RouterRuntimeConfig`.
- Cloud disabilitato per default; l'opt-in richiede `GROQ_API_KEY`.
- Limiti su body/response/SSE, redazione degli errori, allowlist tool e guardia delle risposte non-streaming e streaming.
- La guardia distruttiva usa pattern euristici, non un parser shell. `ApprovalRegistry` è un primitivo in memoria e non è collegato al flusso HTTP: oggi le chiamate riconosciute vengono bloccate, non sottoposte a una conferma effettiva.
- `termux_specs.py` definisce solo Agenda e Coding; il lifecycle Chat e d1 resta escluso. I path/modelli derivano da una cattura storica e richiedono verifica sul dispositivo.
- **Finding:** `ProcessSupervisor` ereditava l'intero `os.environ` nei processi llama-server, includendo inutilmente `KAI_ROUTER_KEY` e `GROQ_API_KEY`. La PR #162 sostituisce l'ereditarietà completa con una allowlist di variabili Termux e un test sintetico; la modifica è ancora draft e non installata.
- Nessuna verifica CI/router prova il comportamento su Termux o autorizza la migrazione del servizio live.

**Punti recuperabili**
- PR intake e validazione SHA;
- mirror/worktree detached;
- auditor trusted separato;
- profili fissi per validator e test;
- publisher di commenti/label;
- policy locale e separazione del PAT dai processi di test;
- suite di test sintetici già presenti.

**Blocchi concreti verso il ciclo richiesto**
1. Unificare la linea PR-driven con i componenti realmente necessari, evitando che il vecchio task inbox/claim/Goose resti il percorso principale.
2. Rendere esplicito e verificabile il contratto operation ID + parametri tipizzati e la mappatura nel dispatcher locale.
3. Collegare l'esecuzione del codice esatto del commit al receipt, senza introdurre comandi arbitrari dal payload.
4. Completare la pubblicazione degli output e degli artefatti consentiti; il publisher attuale pubblica soltanto commenti/label.
5. Dimostrare una prova end-to-end sintetica e ripetibile su Termux, poi un incarico reale strettamente circoscritto.
6. Prima di attivare polling/dispatch/task execution reali, superare e autorizzare i gate OS-isolation/egress previsti. Worktree, environment ridotto e process group non sono sandbox.
7. Il gate OS/egress deve essere applicato nel codice trusted, non soltanto nella documentazione o tramite un flag CLI. La PR #160 introduce `TAB_DEVTOOLS_EXECUTION_GATE_PASSED = False` sia nel runner sia nel verifier CLI; i test lo aprono soltanto tramite patch in-process su fixture sintetiche. #160 è ancora draft e non è stata integrata né installata su Termux.

**Debito organizzativo**
- 96 PR draft aperte (93 iniziali; #159/#160/#161/#162 aggiunte, #158 chiusa come superseded);
- catene stacked lunghe e basi divergenti;
- almeno due linee parallele per modifiche documentali/auth;
- documentazione corrente mescolata a snapshot storici;
- manifest incompleto sulla baseline #157, corretto in #159; resta da rafforzare il validatore affinché controlli anche la copertura degli inventari.

## 7. Pulizia avviata in questa tranche

Le PR #159, #160, #161 e #162 avviano una prima riconciliazione non distruttiva:
- #159 chiarisce la priorità GitHub–Termux–GitHub e il ruolo differito di Goose;
- distingue execution bridge e Android companion bridge;
- marca i documenti Goose/inbox precedenti come storici;
- porta nel branch i prompt breve/esteso aggiornati;
- corregge il link Markdown rotto;
- completa gli elenchi del manifest per sorgenti e test;
- registra l'audit e la baseline corrente;
- #160 aggiunge il kill switch OS/egress per impedire che i flag CLI da soli eseguano codice PR;
- #161 separa i PAT, prefetch tutti i worktree e azzera il read token prima dei subprocess; carica il publisher token solo dopo audit/check, immediatamente prima della pubblicazione richiesta;
- #162 limita l'ambiente ereditato dai processi router, escludendo credenziali non necessarie.

Non sono stati eliminati file né effettuati merge. È stata chiusa soltanto la PR #158 come superseded da #159, senza cancellarne il branch. Non sono stati avviati workflow o modificato il dispositivo; `main`, Termux e il repository pubblico restano invariati. La consolidazione del codice e la potatura delle PR richiedono una tranche separata, dopo review dei diff e test.

## 8. Passi successivi

1. Revisionare questa PR documentale e verificare il diff/manifest.
2. Confrontare #151 e #152 e consolidare la correzione Basic PAT in un solo ramo.
3. Riallineare #156 alla head corrente #155 oppure chiuderla soltanto dopo aver trasferito/verificato l'unico test non duplicato.
4. Risolvere la base non-mergeable #123 e rivedere la catena #124 → #146 → #148 senza merge automatici.
5. Definire una nuova baseline PR-driven autonoma da `main`, selezionando solo i componenti necessari e lasciando Goose/task inbox legacy fuori dal percorso standard.
6. Implementare la capability di ritorno artefatti e il dispatcher, quindi preparare la prova end-to-end; l'attivazione live resta subordinata ai gate e all'autorizzazione.
