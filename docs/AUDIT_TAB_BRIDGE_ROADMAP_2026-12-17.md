# Bridge GitHub–Termux (TAB): stato, gap e roadmap per la messa a punto

**Data audit:** 17 dicembre 2026 · **Autore:** assistente Z.ai (audit esterno su richiesta del proprietario) · **Destinatario primario:** ChatGPT, agente che ha sviluppato il progetto e che dovrà eseguire la roadmap
**Repository:** `FrancescoCognome/termoose` (privato) · **Baseline main:** `e4c8ce4d47c96c21d97e1c28a2661d9b9d58588b` (30/11) · **Baseline sviluppo:** `integration/tab-pr-driven-alpha-20261215` @ `b04940ef6f018f421ae6678e6f1087590f17f194` (PR #163, 152 file, +30.791/−35, consolidamento di 882 commit)

> **Come usare questo report.** È il piano operativo per portare il bridge GitHub–Termux alla messa a punto nel minor tempo possibile, rispettando i vincoli di sicurezza che il progetto si è dato da solo. Ogni gap è numerato (G…), ogni rischio (K…), ogni milestone (M0–M5) ha criteri di completamento oggettivi e stima di sforzo. Le azioni che toccano il telefono sono sempre marcate **[richiede autorizzazione utente]**. Fonti: ispezione read-only del 17/12/2026 (alberi, issue #47 con 79 commenti, #145, #92, PR #160/#161/#163/#167, documentazione di progetto sui branch).

---

## 1. Sintesi esecutiva

**Il bridge è costruito all'80% e operativo allo 0%.** La linea PR-driven (D-026/D-027/D-028) ha tutti i componenti software principali — intake GraphQL delle PR `tab:ready`, worktree detached al commit esatto, auditor trusted installato separatamente, publisher di commenti/label con token separato, kill switch di sicurezza — più una suite di ~419 test TAB verdi in CI sulle head sviluppate e prove fisiche su Termux (suite fino a 180 test eseguite su clone sacrificabile). Ma **nessun ciclo completo è mai stato eseguito dal vivo**: nessuna PR TAB è mai stata mergiata, nessun report è mai stato pubblicato da Termux su GitHub, e il round-trip resta "non ancora dimostrato" anche secondo la documentazione di progetto (PR #163, § Limiti).

**I tre blocchi concreti non sono di codice:**

1. **Baseline** — la PR #163 ha già fatto il lavoro più difficile (882 commit di storia impilata ridotti a un consolidamento singolo, mergeable su main), ma la CI privata sulla head fallisce "a livello job" senza step né log (run #2625/#2627/#2628, pattern ripetuto dal 13/12). Finché non si diagnostica e non si fa review, main resta fermo al 30/11.
2. **Round-trip** — la PR #167 ("inert TAB queue smoke-test marker", 1 riga HTML commentata, label `tab:ready`) è il test funzionale già pronto e in coda dal 16/12: manca solo di eseguire il verifier su Termux contro di essa e pubblicare il primo commento del bridge.
3. **Lifecycle** — il bridge si esegue oggi solo a mano (CLI one-shot); l'avvio affidabile sul telefono è irrisolto (issue #92: Termux:Boot non persiste il router legacy) e non esiste polling/dispatch per la coda PR.

**Stima realistica con la sequenza che segue:** primo round-trip read-only live (M0+M1) in **2–3 sessioni di lavoro**; ciclo informativo completo con artefatti (M2) in **1–2 settimane**; alpha affidabile con lifecycle (M3) in **2–4 settimane**. La "messa a punto" richiesta coincide con M1+M2; M3 la rende affidabile; M4/M5 sono le estensioni facoltative (esecuzione test/build del codice PR e Goose).

**L'ordine è vincolante e volutamente a basso rischio:** prima read-only end-to-end, poi artefatti, poi lifecycle, solo alla fine l'apertura del gate di esecuzione. Ogni step riutilizza componenti già scritti e testati; non è richiesta nessuna nuova architettura per arrivare a M2.

---

## 2. Contesto, definizioni e decisioni verificabili

### 2.1 Cosa *è* il bridge (e cosa non lo è)

Il progetto ha recentemente disambiguato due "bridge" diversi (decisioni del 12–15/12, registrate in `docs/CHATGPT_TERMOose_TERMUX_HYBRID_2026-12-12.md` e nel README aggiornato della baseline #163):

- **Execution bridge GitHub→Termux→GitHub (TAB PR-driven)** — l'oggetto di questo report. ChatGPT sviluppa su branch dedicati e apre PR draft su GitHub; TAB su Termux recupera il commit esatto, esegue operazioni allowlisted (audit, e in futuro test/build), e restituisce report redatti su GitHub. **Goose è opzionale e differito.**
- **Android companion bridge** — adapter fixed-purpose per diagnostica Android (Termux RunCommand → APK receiver → processo isolato; solo `status` e `isolated_probe`, metadata-only). Non esegue codice di repository. Probe riuscito sul dispositivo: "Bridge operativo / UID: 99120 / PID: 31153" (PR #142; Android 16, Termux 0.118.3). Issue #145 ne traccia il protocollo read-only versione-spec, ancora da implementare.

### 2.2 Le decisioni che governano la sequenza

| ID | Data | Contenuto (verificato nei documenti/issue) | Conseguenza per la roadmap |
|---|---|---|---|
| D-024 | 30/11 | Utente Android secondario (ID 10) come executor isolato | **Sospesa**: il bootstrap Termux ufficiale non è supportato nel profilo secondario (limite upstream documentato) |
| D-025 | 7/12 | Early alpha sul Termux principale, **rischio same-UID accettato consapevolmente** (non è una sandbox; VM/PRoot/profili alternativi esclusi) | I profili di esecuzione gireranno con l'UID dell'app: va aperto il gate solo dopo evidenze, con autorizzazione puntuale |
| D-026 | 11/12 | **La PR draft è l'unità di lavoro**; `tab:ready` marca la prontezza; TAB esegue solo operation ID/profili locali allowlisted | M1/M2 si costruiscono sulla PR, non sul vecchio inbox JSON |
| D-027 | 15/12 | **Il ciclo GitHub→Termux→GitHub è P0**; l'auditor isolato e l'integrazione Goose non sono la priorità | La roadmap allinea tutto a questo obiettivo |
| D-028 | 15/12 | Il bridge esegue **il codice pubblicato al commit SHA esatto** e riporta output/artefatti su GitHub legati a quel SHA | Criterio di done di M1/M2 |

Il vecchio percorso Goose-centered (protocollo inbox JSON v1, claim `tab/claims/*`, `orchestrator_cli plan/prepare/check/run/publish`, `poll-once`/`poll-bounded`, publisher legacy con branch `agent/goose/*`) è **conservato come legacy** in `coordination/PROTOCOL.md` e nei moduli, correttamente dichiarato non prioritario. Non va eliminato (riuso selettivo documentato), ma non va nemmeno esteso: ogni nuovo sviluppo del bridge va sulla linea PR-driven.

---

## 3. Stato attuale del bridge: mappa dei componenti

Tutti i componenti sotto vivono **solo su branch** (`integration/tab-pr-driven-alpha-20261215` e catena #148→#163): `coordination/` (28+ moduli Python, worker tree ~392 KiB), `tests/coordination/` (~49 test file), `deployment/` (8 manifest di bundle pin-nati), più `docs/` di supporto. Su main non esiste ancora nulla di tutto ciò.

### 3.1 La pipeline PR-driven (percorso prioritario)

| Modulo | Responsabilità (verificata dal codice/PR) | Stato |
|---|---|---|
| `pr_queue.py` / `pr_queue_cli.py` | Intake GitHub **GraphQL read-only e bounded**: solo PR draft/open del repository allowlisted con label `tab:ready`; valida numero/titolo/URL, stato draft, label (≤20), base/head ref e SHA; query limitata a 4 risultati (budget operativo: max 3 processate), risposta ≤ 1 MiB; qualsiasi errore/shape inattesa blocca l'intake fail-closed. Il token è letto da file privato sotto HOME e passa solo al client API e al subprocess Git fetch (header HTTP Basic `x-access-token:<PAT>`), mai in argv/log. | Implementato e testato offline; **compatibilità GraphQL+PAT su Termux non ancora provata live** (documentato in sospeso) |
| `pr_worktree.py` | Fetch del commit esatto in **mirror bare privato** + **worktree detached** dedicato per PR; con #161: tutti i worktree preparati **prima** di avviare audit/check; unshallow corretto (#166 in attesa) | Implementato e testato offline |
| `pr_audit.py` | Invoca l'**auditor trusted installato separatamente** (mai il codice auditor contenuto nella PR) con output/timeout bounded e cleanup del process group; preflight obbligatorio dal bundle: `--doctor --profile audit-only` e `--self-test --profile audit-only`; coerenza exit-code↔report centralizzata (`report_exit_code_matches`: audit passed=0/findings=1/blocked=2; doctor/self-test 0 o 2) | Implementato; auditor **R3.5.4 installato su Termux** in directory versionata con doctor 9/9 e self-test 5/5 audit-only superati (PR #157), **inattivo**: mai eseguito su un checkout reale |
| `pr_verifier_cli.py` | Coordina intake → worktree → audit in **una sola invocazione read-only**; il publisher viene invocato solo con `--publish-report`; i profili di test/build solo con `--check-profile <p> --execute-checks`; ricontrolla il gate prima di leggere token o contattare GitHub | Implementato e testato offline; **mai eseguito su una PR reale** |
| `pr_report_publisher.py` | Pubblica **commento redatto idempotente per PR+SHA** (≤16 KiB), riverifica head/base prima di pubblicare, rimuove la label `tab:ready` **solo dopo read-back**, tenta re-queue se rileva un head race; non fa push di codice; diagnostica 403 sicura (senza esporre token/path) | Implementato e testato offline; **nessuna pubblicazione live mai avvenuta** |
| `tab_devtools.py` / `tab_devtools_cli.py` | Profili fissi: repo-validation, router regression, TAB worker regression, CI-all. **Hard-disabled** da `TAB_DEVTOOLS_GATE… = False` (v. §4); dopo l'apertura richiederanno `--execute-checks` espliciti, ambiente ridotto senza credenziali, timeout/output cap | Codice presente, gate chiuso per decisione |
| `pr_token_setup.py` | Setup guidato dei PAT fine-grained con `--purpose read|publisher` e verifica `--check`; file 0600 in directory 0700 sotto HOME | Implementato; **nessun token provisioning ancora fatto sul telefono** (documentazione: "nessun token creato/installato") |

**Mancanza architetturale dichiarata:** il contratto "operation ID + parametri tipizzati" del dispatcher locale (D-027) non è ancora formalizzato come specifica versionata; i profili esistono come enum ma la mappatura profilo→comando verificabile è implicita nel codice. È l'unico pezzo di design veramente mancante per M2.

### 3.2 La coda e i suoi limiti operativi

- Trigger attuale: **nessuno**. Il verifier è una CLI one-shot invocabile a mano. Non esiste polling per PR (il `poll-bounded` esistente riguarda solo l'inbox legacy), né dispatch, né webhook/scheduler.
- Capacità per run: max 4 PR scannate, 3 processate. Con catene impilate di PR `tab:ready` la coda va svuotata in più run: accettabile per l'alpha, da segnare come vincolo.
- La PR **#167** (marker inerte, `tab:ready`, creata 16/12 ore 15:27) è **il primo elemento reale della coda**: esiste apposta per il primo run live. Non va chiusa né modificata.

### 3.3 Asset già dimostrati (evidence base su cui costruire)

| Prova | Evidenza | Data |
|---|---|---|
| Suite TAB verdi in CI | #148 head `ad1e32fe`: validator 286 file, router 110/110, **TAB worker 419/419** | 12/12 |
| Suite eseguite fisicamente su Termux (clone sacrificabile) | router 102/102; coordination 169–180 test, OK (1 skip hard-link) | 3–5/12 |
| Test mirati verifier su Termux | `test_pr_audit` + `test_pr_verifier_cli`: 21–22 test, 0 failure (commit `50cde1e`) | 13/12 |
| Auditor installato su Termux | R3.5.4: doctor 9/9, self-test audit-only 5/5, hash verificati, **non attivato** | 14–15/12 |
| Companion Android bridge | Probe `isolated_probe` riuscito (UID/PID/protocol v1), round-trip CLI→Activity→RunCommand→servizio isolato→file risposta | 9/12 |
| Auditor pubblico | `termoose-public` PR #1 (R3.5.3 curated): CI verde (run #25) | 13/12 |
| Pipeline legacy end-to-end sintetica | #90/#124: intake→policy→claim→workspace→check→publisher su bare remote + provider PR fittizio | 1–7/12 |

---

## 4. Modello di sicurezza e gate (lo stato che non va "corretto" ma rispettato)

Il bridge è deliberatamente **fail-closed su tre kill switch statici**, che né policy né flag CLI possono aprire:

| Gate | Valore | Cosa blocca |
|---|---|---|
| `GOOSE_INVOCATION_GATE_PASSED` | `False` | Ogni avvio del binario Goose (anche solo metadata probe/synthetic smoke) |
| `GOOSE_EXECUTION_GATE_PASSED` | `False` | L'esecuzione di task legacy via Goose (`execute`, V1-AD) |
| `TAB_DEVTOOLS_EXECUTION_GATE_PASSED` | `False` (PR #160) | L'esecuzione di test/build del codice delle PR da parte dei profili `tab_devtools` |

Igiene delle credenziali (PR #161): PAT **read** (Metadata/Contents/Pull requests read) per GraphQL e solo fetch; PAT **publisher** (Metadata/PR read + **Issues write**, nessun Contents write) caricato **solo** dopo audit/check, immediatamente prima della pubblicazione; read token azzerato in memoria prima di ogni subprocess che analizzi/esegua contenuto PR; nessun token in argv, log, report o workspace.

Altri principi già implementati e da conservare: lavoro solo su worktree detached al SHA esatto; contenuti remoti = input non attendibili (prompt injection dichiarata); segreti/egress mai nei report (≤16 KiB, redatti); `python -I` e `sys.dont_write_bytecode` per l'auditor; exit-code↔report consistency rifiutata per pubblicazione; rischi same-UID accettati solo per test sintetici controllati (D-025); binario Goose `$PREFIX` mai invocabile (provenienza community non certificata; si usa solo il v1.60.2 hash-pinned in staging, SHA-256 verificato).

**Questo modello è corretto e non va allentato per accelerare la messa a punto.** La roadmap di seguito arriva al round-trip completo *senza* aprire nessun gate: l'auditor read-only basta per il primo ciclo.

---

## 5. Gap analysis (con severità ed evidenza)

| # | Gap | Severità | Evidenza | Dove si chiude |
|---|---|---|---|---|
| G1 | **Nessuna baseline su main**: PR #163 consolidata ma CI in anomalia (run #2625/#2627/#2628 "failure senza step, log 404") e review cumulativa non fatta; main fermo al 30/11 senza `coordination/` | **BLOCKER** | PR #163 body; aggiornamenti #47 13–16/12 | M0 |
| G2 | **Round-trip live mai eseguito**: nessun report mai pubblicato da Termux su GitHub; il marker #167 è in coda da 16/12 | **BLOCKER** | PR #163 § Limiti ("Il round-trip live Termux → GitHub non è ancora dimostrato"); PR #167 | M1 |
| G3 | **Publisher senza artefatti**: il publisher pubblica solo commento/label; output/log/receipt di test non tornano su GitHub | **ALTA** | PR #163 body; tabella capacità audit interno 15/12 | M2 |
| G4 | **Contratto operation ID non formalizzato**: la mappatura profilo→comando verificabile e la specifica versionata non esistono | **ALTA** | Audit interno 15/12 §6 (blocco 2) | M2 |
| G5 | **Anomalia CI privata**: pattern "job senza step, log 404" su head multiple dal 13/12, senza diagnosi | **ALTA** (precondizione di G1) | #47 aggiornamenti 13/12, 15/12; PR #163 | M0 |
| G6 | **Lifecycle sul telefono non risolto**: nessun avvio/heartbeat/monitoring; issue #92 (Termux:Boot non persiste il processo) aperta e non diagnosticata | **ALTA** | Issue #92; README deploy ("progettazione, non implementato") | M3 |
| G7 | **GraphQL+PAT su Termux non verificato live** | **ALTA** (è il primo passo di M1) | worker README §"Intake PR selettivo" 13/12 | M1 |
| G8 | **Nessun token provisioning fatto** (PAT read/publisher da creare con `pr_token_setup.py`) | **ALTA** [richiede autorizzazione utente] | PR #161 § Sicurezza | M1 |
| G9 | **Coda limitata** (max 3 PR/run) e nessun backoff/handling di rate limit per il futuro polling | **MEDIA** | `pr_queue.py` (budget 4 scan/3 processate) | M3 |
| G10 | **Claim orfano legacy** `TAB-20261203-001` (branch `tab/claims/…`, `tab/inbox/…`) da chiudere con recovery supervisionato | **MEDIA** | #47 più volte ("non ricreare, non ripreparare"); branch esistenti | M0/M1 |
| G11 | **Documentazione del bridge dispersa** (36 file `TAB_*`, diari append-only fino a 216,8 KiB) — ostacola l'onboarding dell'agente stesso | **MEDIA** | Report gemello di igiene, §5 | piano P2 del report gemello |
| G12 | **Catena di ~97 PR draft aperte** da potare dopo il merge della baseline | **MEDIA** | Audit interno 15/12 (96 draft); listing 17/12 | piano P1 del report gemello |
| G13 | **Secret scanner euristico** con falsi positivi (audit R3.5.3: 134 candidati high-entropy su 96 righe = findings, non clean; R3.5.4 riduce i falsi strutturali) | **MEDIA** | `TAB_SECRET_TRIAGE_*`; PR #154/#155 | M2 (triage processuale) |
| G14 | **Specchio pubblico `termoose-public`** fermo a R3.5.3 con PR #1 draft aperta da 12/12 | **BASSA** | PR #163 § "CI pubblica" | decisione esplicita a M4 |

---

## 6. Rischi e mitigazioni

| # | Rischio | Scenario | Mitigazione (già in parte esistente) |
|---|---|---|---|
| K1 | Token GitHub compromesso o troppo ampio | Il telefono è un ambiente same-UID: qualunque processo può leggere file in HOME | PAT fine-grained **least-privilege** già specificati (read senza write; publisher senza Contents write); file 0600/0700; clearing del read token prima dei subprocess; rotazione periodica da aggiungere in M3; **mai** salvare token nel repo/chat (regola già scritta) |
| K2 | Rate limit / abuse GitHub (5000 req/h authenticated; GraphQL calcolo) | Polling frequente + fetch ripetuti | Coda bounded (≤3/run), query minimale già implementata; in M3 introdurre interval ≥5 min, backoff esponenziale su 429/5xx e `Retry-After` |
| K3 | Android Doze/battery/spegnimento | Il bridge parte tardi o muore a metà run | M3: `termux-wake-lock` durante la run (già in uso storicamente nel progetto), heartbeat, run al caricatore; il verifier one-shot è comunque idempotente per PR+SHA |
| K4 | Avvio non affidabile (issue #92) | Termux:Boot esegue lo script ma il processo scompare | M3: prima di automatizzare TAB, chiudere #92 sul router legacy; per TAB preferire avvio **manuale assistito** o widget in alpha (per design il bridge **non** deve partire da solo) |
| K5 | Egress non isolato durante i profili di test/build | Il codice PR eseguito fa richieste di rete | Gate `TAB_DEVTOOLS…` chiuso finché non esiste piano egress (M4); già documentato che worktree/ambiente ridotto NON sono sandbox |
| K6 | Same-UID leakage (KAI_ROUTER_KEY, GROQ_API_KEY nell'ambiente dei figli) | Credenziali ereditate da processi spawnati | PR #162: `PROCESS_ENV_ALLOWLIST` per i ProcessSpec router; `python -I`; estendere l'allowlist a ogni futuro profilo (M4) |
| K7 | Supply chain binario Goose | Il binario comunitario in `$PREFIX` non è certificato upstream | Regola già presa: non invocare il binario corrente; solo v1.60.2 hash-pinned in staging; a M5 rivalutare con build verificata |
| K8 | Complessità della catena di PR | Merge casuali rompono la storia viva | Riso con M0: dopo il merge della baseline consolidata, la catena smette di esistere come prerequisito (potatura del report gemello) |
| K9 | Anomalia CI non diagnostica | Il team non distingue failure di codice da failure di infrastruttura | M0/R1: diagnosi esplicita con `gh run view --log-failed` e api `jobs_url`; aggiungere al template PR l'ID run CI |
| K10 | Single-device SPOF | Il telefono si rompe = il bridge muore | M3: runbook + backup della config verifier (checkout dedicato + bundle versionato); M5: valutare secondo executor (runner GitHub-hosted già escluso da D-025 ma rientrabile come fallback "coding repository-only") |
| K11 | Falsi positivi secret-scan bloccano pubblicazioni | PR legittime con fixture ad alta entropia | Già mitigato in R3.5.4 (triage strutturale, marker `synthetic-no-secret`); in M2 definire processo di triage documentato per i findings residui |
| K12 | Foreground requirement del companion bridge | Il trasporto Android richiede Termux in foreground (Activity da background bloccata) | Documentato nel worker README; il bridge PR-driven **non** dipende dal companion: nessun impatto su M1/M2 |

---

## 7. Roadmap M0–M5

> Sforzo: **S** ≤ mezza giornata · **M** 1–3 giorni · **L** più di 3 giorni. Le durate assumono ChatGPT come esecutore e l'utente come supervisore/autore delle azioni sul telefono.

### M0 — Baseline reale (S/M — 1–2 sessioni) — chiude G1, G5, G10

1. **Diagnosi CI** (R1 del report gemello): `gh run list`, `gh run view <id> --log-failed`, ispezione `jobs_url`; se il job non ha step, rilanciare e verificare se è un problema di orchestrazione/concurrency/permessi. Documentare l'esito nell'audit repo esistente (append, non file nuovo).
2. **Review della PR #163** (152 file): checklist minima — i 5 commit hanno parent corretta; `coordination/` e `tests/coordination/` passano `python -m unittest discover -s tests/coordination`; i manifest `deployment/*.json` puntano a commit/tree raggiungibili; nessun segreto nel diff (segret-scan del validatore gira in CI); README/manifest/indice coerenti.
3. **Merge #163** in main (merge commit normale). Subito dopo: aggiornare la riga baseline del README di main (già predisposta su #163).
4. **Recupero del claim orfano** `TAB-20261203-001` con `inspect-recovery` read-only + decisione documentata del supervisore [richiede autorizzazione utente].
5. Potatura PR/branch come da report gemello (P1) — *dopo* il merge.

**Done di M0:** main contiene `coordination/`, `tests/coordination/`, `deployment/`; CI verde sulla head di main; README di main con baseline 17/12; #163 chiusa come merged; claim orfano risolto con decisione scritta.

### M1 — Primo round-trip read-only live (M — 2–3 sessioni) — chiude G2, G7, G8

Sequenza operativa, tutta read-only verso GitHub (nessun push di codice, nessuna esecuzione di codice PR):

1. **Provisioning token** [richiede autorizzazione utente]: PAT fine-grained *read* (Contents/PR/Metadata read) e *publisher* (PR/Metadata read + Issues write, senza Contents write) via `pr_token_setup.py --purpose read|publisher --check`; file in HOME con 0600.
2. **Preflight auditor su Termux**: `--doctor --profile audit-only` (9/9) e `--self-test --profile audit-only` (5/5) sul bundle R3.5.4 installato.
3. **Prima esecuzione live dell'intake**: `pr_queue_cli` deve vedere la PR #167 (draft, `tab:ready`, base main) e validarne repository/base/head SHA. Questo chiude il gap G7 (compatibilità GraphQL+PAT su Termux).
4. **Verifica completa della #167** con `pr_verifier_cli` (read-only di default): worktree detached al SHA `eb16a9aa4929d60447b12e1f4e6a02989f91a5d2`, auditor sul checkout, report redatto.
5. **Pubblicazione** con `--publish-report`: commento idempotente legato a PR+SHA e rimozione `tab:ready` dopo read-back [richiede autorizzazione utente per il primo uso del token publisher].
6. **Documentazione**: un'unica sezione "Stato attuale" aggiornata (nei documenti canonici indicizzati), con SHA della run, tempi, e i limiti osservati. Nessun nuovo file-diario.

**Done di M1:** sulla PR #167 esiste un commento del bridge generato da Termux, legato all'head SHA verificata; la label `tab:ready` è stata rimossa con read-back; il report redatto non contiene segreti; l'intero percorso è documentato con i tempi reali.

### M2 — Chiusura del ciclo informativo (M/L — 1–2 settimane) — chiude G3, G4, K11

1. **Contratto operation ID v1** (`docs/` corto + schema): versione, elenco dei profili (`audit-only`, poi `repo-validation`, `router-regression`, `tab-regression`), parametri tipizzati, limite di dimensione, sorgente del comando (path+hash nel bundle). Il verifier rifiuta operation non nel catalogo (già true per i check legacy: riusare il pattern).
2. **Receipt completo**: ogni report pubblicato contiene task/PR, base SHA, head SHA, operazioni eseguite, durate, esiti, hash del payload di report — legato idempotente a PR+SHA (meccanismo già presente nel publisher: estenderlo, non duplicarlo).
3. **Artefatti**: pubblicazione consentita e ridotta (es. report JSON ≤64 KiB come commento allegato o release asset del bundle auditor; **mai** file arbitrari della workspace). Gate di redazione riusato dal secret scanner.
4. **Test end-to-end sintetico del loop in CI**: estendere `tests/coordination/` con una PR fittizia `tab:ready` in repo sacrificale simulato (pattern già usato dalle fixture bare-remote) che attraversa intake→worktree→audit→publisher mockato.
5. **Processo di triage secret-scan** per i findings residui (chi li esamina, quando un finding blocca, marker consentiti).

**Done di M2:** una PR sintetica attraversa l'intero ciclo in CI; il publisher può pubblicare report+artefatto consentito legato al SHA; il contratto operation ID v1 è versionato e il verifier lo valida; una seconda PR reale `tab:ready` (piccola, fornita da ChatGPT) completa il ciclo live con artefatto.

### M3 — Affidabilità e osservabilità (L — 2–4 settimane) — chiude G6, G9, K1–K4

1. **Chiusura issue #92** (Termux:Boot): riprodurre dopo reboot reale, distinguere esecuzione dello script vs sopravvivenza del processo, aggiungere verifica post-avvio (processo vivo + health endpoint), correggere il solo meccanismo dedicato [richiede autorizzazione utente per ogni prova sul telefono]. *Nota: il router legacy non è TAB, ma la stessa fragilità di boot colpirebbe il bridge.*
2. **Polling bounded per PR**: estendere il pattern `poll-bounded` (già esistente per l'inbox: foreground, opt-in `--enable-scheduler`, max 10 cicli, intervallo/budget/timeout/stop-file) alla coda PR; mai un daemon; wake-lock durante la run; backoff su 429/5xx.
3. **Heartbeat**: una nota di stato periodica (issue dedicata "TAB heartbeat" o file su branch dedicato) con ultimo run, esito, versione auditor — una riga per run, ruotata.
4. **Runbook operativo** in `deploy/termux/health/` o nel README del verifier: avvio manuale, preflight, pubblicazione, recupero da esiti incerti (il recovery ispettivo esiste già), rotazione token, backup del checkout dedicato.

**Done di M3:** il ciclo gira due giorni consecutivi con avvio manuale assistito senza interventi di riparazione; esiste un heartbeat osservabile; il polling bounded PR è opt-in e limitato; #92 chiusa o dichiarata fuori-perimetro con motivazione.

### M4 — Decisione sull'esecuzione del codice PR (decisione + L) — chiude G5/K5 del gate

1. **Raccogliere evidenze** per l'apertura di `TAB_DEVTOOLS_EXECUTION_GATE_PASSED`: cosa può leggere/fare un processo same-UID, piano egress (deny-by-default o monitoring), inventario delle variabili d'ambiente per profilo (estendere `PROCESS_ENV_ALLOWLIST`).
2. **Decisione formale del supervisore** estendendo D-025: accettare il rischio same-UID per profili fissi (repo-validation/router-regression/tab-regression) **oppure** dichiarare l'alpha permanentemente audit-only. Nessuna via di mezzo implicita.
3. Se aperto: PR dedicata che cambia il gate **in codice** (come #160 lo ha chiuso), con test che provano che né flag né policy né PR possono ampliare i profili; il PAT publisher non è mai passato ai processi di test (già garantito da #161).
4. **Mirror pubblico**: decidere se/allineare R3.5.3 → R3.5.4 su `termoose-public` con processo esplicito (allowlist, fixture sintetiche, pin rigenerati — già prescritto nell'audit interno).

**Done di M4:** decisione documentata in DECISIONS.md con rischio accettato; se apertura: primo profilo (repo-validation) eseguito live su una PR `tab:ready` con output completo e redazione verificata.

### M5 — Alpha PR-driven completa e Goose opzionale (L)

1. Primo **incarico reale circoscritto** end-to-end: una PR con modifiche reali (es. pulizia dei duplicati documentali del report gemello) marcata `tab:ready`, verificata dal bridge con profili aperti in M4, report+artefatti pubblicati, iterazione.
2. Solo dopo: rivalutare **Goose** come esecutore facoltativo (gate `GOOSE_*` già predisposti e chiusi; preflight router già implementati: Bearer 401 obbligatorio con dummy token, modello `kai-router` richiesto, profilo isolato con estensioni disabilitate) e il **protocollo companion** dell'issue #145 (worker↔APK read-only, nonce/TTL/allowlist già specificati nell'issue) come diagnostica del dispositivo.

**Done di M5:** una PR reale completata interamente dal ciclo ChatGPT→GitHub→Termux→GitHub senza intervento manuale a bordo telefono se non l'avvio assistito.

---

## 8. Azioni immediate (i prossimi 3 passi concreti, in ordine)

**Passo 1 — Diagnosi CI (oggi, S).**
```bash
gh run list --repo FrancescoCognome/termoose --limit 25
gh run view <run-id> --repo FrancescoCognome/termoose --log-failed
gh api repos/FrancescoCognome/termoose/actions/runs/<run-id> --jq '{status, conclusion, jobs_url}'
```
Esito atteso da registrare: le run #2625/#2627/#2628 falliscono senza step → verificare orchestrazione/concurrency/permessi; se necessario rilanciare. Criterio: una run verde sulla head `b04940ef…` o una causa identificata e documentata.

**Passo 2 — Review e merge della PR #163 (S/M).** Diff dei 152 file con la checklist di M0.2; quindi merge normale e aggiornamento baseline README. Criterio: `main` contiene `coordination/`; `python -m unittest discover -s tests/coordination -p "test_*.py" -v` verde in CI su main.

**Passo 3 — Prima esecuzione su Termux contro la PR #167 (M, con l'utente).** Token setup (read+publisher) → doctor/self-test R3.5.4 → `pr_queue_cli` vede #167 → `pr_verifier_cli` read-only → `--publish-report`. Criterio: commento del bridge su #167 legato a SHA `eb16a9aa…`, label rimossa, tempi e limiti documentati nella sezione di stato corrente.

---

## 9. Appendice

### 9.1 Indice degli artefatti citati

- **Issue:** #47 (thread master TAB, 79 commenti, aperta) · #145 (protocollo companion read-only, aperta) · #92 (avvio Termux:Boot non affidabile, aperta, blocca M3) · #9/#10 (M1 router, aperte) · #13/#11 (Liara, parcheggiate) · #4 (TermSearch providers).
- **PR chiave:** #163 baseline consolidata (152 file, +30.791/−35, 5 commit da 882) · #167 marker coda (`tab:ready`, head `eb16a9aa4929d60447b12e1f4e6a02989f91a5d2`) · #160 gate esecuzione hard-disabled · #161 token read/publisher separati · #162 allowlist ambiente router · #124 orchestratore Git-only legacy consolidato · #146 Android bridge read-only · #142 probe companion riuscito · #123/#148/#155 catene di provenienza · #151/#152/#156/#164/#165/#166 da potare (report gemello).
- **Documenti canonici (sul branch sviluppo):** `docs/ROADMAP.md` (P0 = ciclo GitHub–Termux–GitHub) · `docs/TAB_CHATGPT_GITHUB_TERMUX_EXECUTION_LOOP_2026-12-11.md` (spec D-026) · `docs/TAB_GITHUB_PAT_SETUP_2026-12-11.md` (permessi PAT) · `docs/TAB_EXECUTION_TRUST_MODEL.md` · `coordination/README.md` e `coordination/worker/README.md` (stato implementativo) · `docs/REPOSITORY_AUDIT_2026-12-15.md` (audit interno baseline).
- **Deployment:** `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-14-r3.5.4.json` (bundle corrente) e i 7 manifest storici.
- **Repository pubblico:** `FrancescoCognome/termoose-public` — auditor R3.5.3 curated, PR #1 draft, CI verde (run #25).

### 9.2 Glossario minimo per l'agente esecutore

- **TAB (Termoose Agent Bridge):** infrastruttura di coordinamento supervisionato ChatGPT→GitHub→Termux→GitHub. Autonomia `supervised`: ogni risultato pubblicabile passa da branch dedicato e PR draft; mai merge/push a main automatici.
- **PR-driven alpha:** la PR draft GitHub è l'unità di lavoro; la head SHA è l'identità immutabile del codice verificato; un nuovo SHA richiede una nuova verifica.
- **`tab:ready`:** label che ChatGPT assegna quando la PR è pronta per l'audit; il bridge la rimuove dopo aver pubblicato il report (con read-back e re-queue su head race).
- **Auditor:** pacchetto trusted installato separatamente (R3.5.4) che esegue audit statico read-only (git status/diff/log, inventario bounded, sintassi Python/JSON, secret scan redatto). Non vede token, non scrive nel checkout.
- **Verifier (`pr_verifier_cli`):** CLI one-shot che orchestra intake→worktree→audit→(opzionale) profili→(opzionale) publisher.
- **Publisher:** modulo che pubblica commenti/label (e in M2 artefatti) con PAT dedicato Issues-write; non fa push di codice.
- **Gate (kill switch statici):** `GOOSE_INVOCATION_GATE_PASSED`, `GOOSE_EXECUTION_GATE_PASSED`, `TAB_DEVTOOLS_EXECUTION_GATE_PASSED` — tutti `False`; apribili solo con commit revisionato + autorizzazione del supervisore.
- **Tranche:** unità di lavoro incrementale del progetto (V1-*, R3.x); storicamente una PR ciascuna; da M0 in poi consolidabili.
- **Claim (legacy):** ref remoto `tab/claims/<task_id>` create-if-absent che riservava un task dell'inbox JSON; non è una lease; orfani bloccati finché il supervisore non decide.

### 9.3 Nota metodologica

Fonti: ispezione API GitHub del 17/12/2026 (read-only) su main e `integration/tab-pr-driven-alpha-20261215`, issue #47 (79 commenti letti integralmente), #145, #92, PR #160/#161/#163/#167 (body e file), documenti di progetto sui branch. Lo stato runtime del telefono (installazione R3.5.4, doctor 9/9, self-test 5/5, probe companion) è citato **così come documentato dal progetto stesso** in PR e documenti; non è stato eseguito alcun comando su Termux. Le stime di sforzo (S/M/L) sono giudizi professionali basati sulla dimensione dei componenti esistenti, non impegni contrattuali.
