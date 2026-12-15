# Audit del repository Termoose — 15 dicembre 2026

**Repository privato:** `FrancescoCognome/termoose`  
**Repository pubblico CI:** `FrancescoCognome/termoose-public`  
**Tipo:** audit read-only di GitHub, documentazione, PR, struttura e sorgenti selezionate.  
**Non eseguito:** test locali, CI privata, comandi Termux, modifiche al dispositivo, polling, dispatch, task execution, publisher live, merge o chiusura PR.

## 1. Sintesi esecutiva

Il repository non è privo di valore né composto soltanto da codice inutile. Ha però un debito organizzativo elevato: `main` è indietro, il lavoro TAB vive in una catena molto lunga di PR draft, alcune architetture storiche restano presentate come correnti e l'inventario dei sorgenti non copre tutti i file presenti nei branch di sviluppo.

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

La ricerca live ha restituito **93 PR aperte; tutte 93 sono draft**. Non c'è una PR non-draft pronta per l'integrazione. Le PR sono distribuite su molte basi stacked e rami paralleli.

| PR | Stato e contenuto | Valutazione |
|---|---|---|
| #43–#46 | Prime tranche TAB, worker offline/Git adapter e design Goose | Catena storica iniziale; #46 formalizza la direzione Goose poi superata per il primo alpha |
| #123 | Hardening del publisher legacy | `mergeable=false`; è la base della #124 |
| #124 | Orchestrator Git-only: 75 file, +13.689 / -237 | Tranche molto ampia; CI success sulla head osservata, ma pipeline legacy si ferma al publication preflight e non esegue il codice del task |
| #146 | Android bridge read-only: 18 file, +2.995 / -19 | PR draft, CI success sulla head osservata; bridge fixed-purpose, non esecutore del codice GitHub |
| #148 | Auditor PR-driven e integrazione con #146 | PR draft; workflow failure senza dettagli step/log disponibili, quindi causa non classificata |
| #149–#155 | Intake PR, autenticazione Git fetch, publisher diagnostics, secret scanner e bundle R3.5.4 | Catena di miglioramenti dell'auditor/verifier; #155 non ha una run CI privata osservata |
| #157 | Documentazione installazione/preflight R3.5.4 | PR draft su #155; nessuna CI privata avviata |
| #158 | Prompt e priorità automazione | Branch parallelo basato su #124; workflow failure senza dettagli step/log. Il contenuto documentale utile è stato incorporato selettivamente in questo riordino |

Altri rilievi sulla catena:
- #151 e #152 sono branch fratelli sulla stessa base e implementano modifiche sovrapposte allo stesso flusso di autenticazione Git HTTPS con PAT Basic. Occorre confrontare i diff finali e consolidare una sola soluzione prima di qualunque integrazione.
- #156 è basata su una vecchia head della #155 (`3328a520...`), mentre la #155 è avanzata a `1567b333...`; #156 è `mergeable=false`. Non va integrata senza riallineamento e revisione.
- #157 è basata sulla head corrente #155; #158 è una linea parallela basata sulla #124. I contenuti non vanno sommati automaticamente.
- Il fatto che #124/#146 risultino mergeable rispetto alle rispettive basi non rende integrabile l'intera catena: #123 è non-mergeable e tutte le PR restano draft.

### CI osservata

- #124: workflow Repository validation success sulla head `1c40921...`.
- #146: workflow Repository validation success sulla head `b5e7f747...`.
- #148: workflow failure; il job disponibile non espone step né log, quindi non è possibile attribuire il fallimento al codice.
- #158: workflow failure; anche qui non sono disponibili step/log per classificare la causa.
- #155 e #157: nessuna run privata osservata sulle head controllate; la documentazione di progetto indica che la CI privata non viene avviata per questa linea.
- Nessuna CI è stata avviata durante questo audit.

Le CI Linux, anche quando verdi, non certificano Termux, isolamento OS o sicurezza runtime.

## 3. Stato effettivo delle capacità TAB

| Capacità | Evidenza nel codice/documentazione | Stato corretto |
|---|---|---|
| Intake PR | `pr_queue.py` / `pr_queue_cli.py`, GraphQL bounded per PR draft `tab:ready` | Implementato nel branch, non verificato live su Termux |
| Verifica identità | Repository, base/head ref e SHA validati | Implementato nel branch |
| Fetch del commit | `pr_worktree.py`, mirror bare e worktree detached exact-SHA | Implementato nel branch |
| Audit | `pr_audit.py` invoca un auditor trusted installato separatamente | Implementato; R3.5.4 è documentato come installato e con doctor/self-test superati, ma inattivo e non eseguito su un checkout reale |
| Test/build | `tab_devtools.py` offre profili fissi repo-validation, router regression, TAB worker regression e CI-all | Implementato con opt-in esplicito; esegue codice della PR sotto lo stesso UID Termux |
| Isolamento | Ambiente ridotto, timeout, output cap, process group cleanup e worktree | Non è sandbox OS; l'egress generale non è bloccato dal codice mostrato |
| Pubblicazione report | `pr_report_publisher.py` commento redatto e label | Implementato nel branch; non carica ancora file/artefatti generati |
| Polling live | Il verifier è invocabile da CLI; nessuna attivazione persistente provata | Non attivo/verificato |
| Android companion | `android_bridge.py` e transport consentono solo `status` e `isolated_probe`; rifiutano `execute` e campi shell | Bridge metadata/probe fixed-purpose, non execution bridge |
| Goose | Adapter e orchestratore legacy presenti, gate statici chiusi | Facoltativo, differito, non prerequisito |
| Round-trip completo | Nessuna prova osservata di PR → esecuzione codice al commit → output/artefatto su GitHub → nuova iterazione | **Non verificato** |

La distinzione centrale è tra:
1. **GitHub–Termux execution bridge**, da completare: recupera codice dal commit esatto, esegue operazioni autorizzate e restituisce risultati;
2. **Android companion/RunCommand bridge**, già presente in forma fixed-purpose: trasporta soltanto richieste Android esplicitamente definite.

La PR draft è il task envelope del primo alpha. Il codice viene eseguito così come pubblicato al commit verificato, ma soltanto tramite operation ID e profili locali allowlisted. La PR non può fornire shell, argv, script inline o percorsi arbitrari.

## 4. Problemi documentali e inventario

### Contraddizioni e documenti storici

- Il README su `main` presenta Goose come agente operativo corrente. Il README nel branch di sviluppo conserva ancora questa formulazione, nonostante i documenti D-026 e l'architettura del 12 dicembre definiscano Goose opzionale.
- `DECISIONS.md` contiene D-001/D-022 Goose-centered e D-026 PR-driven, ma manca ancora D-027 sulla priorità automazione e non registra la chiarificazione del 15 dicembre sul codice GitHub eseguito e il ritorno dell'output.
- `ROADMAP.md` dà precedenza al Read-Only Auditor; l'auditor è un componente, non l'obiettivo finale del bridge.
- `coordination/README.md` e `coordination/worker/README.md` contengono snapshot del 7 dicembre e descrizioni Goose/inbox non sufficientemente separate dal percorso corrente.
- `coordination/PROTOCOL.md` descrive task JSON e stati Goose; contiene un addendum D-026 che lo definisce legacy, ma il titolo non lo segnala.
- `TERMOOSE_AGENT_BRIDGE_DESIGN.md` e `TAB_AUTOMATION_GAPS_AND_NEXT_STEPS_2026-12-07.md` sono documenti storici Goose-centered senza un avviso iniziale sufficientemente visibile.
- `docs/README.md` contiene un anchor non valido verso la scheda R3.5.3: il titolo produce `termux-verification-refresh-13-december-2026`, mentre il link usava un doppio trattino.

### Manifest

Sul branch #157:
- `docs/manifest.json` ha `baseline_date=2026-11-27`.
- Tutti i documenti Markdown sotto `docs/` risultano indicizzati.
- Mancano dall'array `application_code` **9 file Python attivi/tooling**: i tre moduli Android bridge, i due moduli Goose preflight/smoke, `publisher.py`, `workspace_mcp.py`, `scripts/tab_auditor_install.py` e `scripts/validate_repo.py`.
- Mancano dall'array `test_code` **19 test Python**: 6 test TAB/bridge e 13 test router.
- `scripts/validate_repo.py` controlla che i percorsi dichiarati esistano e che i documenti Markdown siano tutti indicizzati, ma non confronta l'inventario `application_code`/`test_code` con tutti i sorgenti/test effettivamente tracciati. Perciò queste omissioni non vengono rilevate dalla validazione attuale.

Queste omissioni sono problemi di tracciabilità/inventario; non dimostrano che i file mancanti siano codice errato.

## 5. Repository pubblico e CI

`FrancescoCognome/termoose-public` è un repository indipendente, non un mirror:
- `main` contiene 28 entry.
- L'unica PR aperta è #1, draft, per il TAB Read-Only Auditor R3.5.3: 17 file, +4.439 / -5.
- La PR #1 documenta CI push #24 e pull_request #25 success sulla head `9f2e631...`.
- La tranche pubblica contiene auditor/deployment/test sintetici; non contiene il bridge privato completo né certifica Termux.
- Nessun trasferimento automatico dal privato al pubblico è stato rilevato o eseguito.

R3.5.4 e le modifiche private successive non vanno copiate nel pubblico senza allowlist, revisione privacy/sicurezza, fixture sintetiche e pin rigenerati sul repository pubblico.

## 6. Valutazione tecnica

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

**Debito organizzativo**
- 93 PR draft aperte;
- catene stacked lunghe e basi divergenti;
- almeno due linee parallele per modifiche documentali/auth;
- documentazione corrente mescolata a snapshot storici;
- manifest incompleto per codice e test.

## 7. Pulizia avviata in questa tranche

Questa PR propone soltanto una prima riconciliazione documentale e di inventario:
- chiarisce la priorità GitHub–Termux–GitHub e il ruolo differito di Goose;
- distingue execution bridge e Android companion bridge;
- marca i documenti Goose/inbox precedenti come storici;
- porta nel branch i prompt breve/esteso aggiornati;
- corregge il link Markdown rotto;
- completa gli elenchi del manifest per sorgenti e test;
- registra l'audit e la baseline corrente.

Non sono stati eliminati file, chiusi PR, modificati branch esistenti, effettuati merge, avviati workflow o modificato il dispositivo. La consolidazione del codice e la potatura delle PR richiedono una tranche separata, dopo review dei diff e test.

## 8. Passi successivi

1. Revisionare questa PR documentale e verificare il diff/manifest.
2. Confrontare #151 e #152 e consolidare la correzione Basic PAT in un solo ramo.
3. Riallineare #156 alla head corrente #155 oppure chiuderla soltanto dopo aver trasferito/verificato l'unico test non duplicato.
4. Risolvere la base non-mergeable #123 e rivedere la catena #124 → #146 → #148 senza merge automatici.
5. Definire una nuova baseline PR-driven autonoma da `main`, selezionando solo i componenti necessari e lasciando Goose/task inbox legacy fuori dal percorso standard.
6. Implementare la capability di ritorno artefatti e il dispatcher, quindi preparare la prova end-to-end; l'attivazione live resta subordinata ai gate e all'autorizzazione.
