# Architettura ibrida ChatGPT ↔ Termoose ↔ Termux

**Data:** 12 dicembre 2026  
**Decisione:** conferma dell'opzione C — collegamento ibrido mediato da GitHub.  
**Stato:** specifica di progetto; non equivale a installazione, attivazione o autorizzazione runtime.

## 1. Decisione

Il collegamento tra ChatGPT e Termux usa GitHub come piano di controllo asincrono e fonte di verità del codice. Il worker TAB installato su Termux si autentica verso GitHub con una credenziale fine-grained e opera esclusivamente sulle PR che rispettano la policy locale.

Non viene introdotto un endpoint pubblico né un canale entrante ChatGPT → Termux. Il canale GitHub–Termux è un execution bridge asincrono avviato dal dispositivo, con richieste dichiarative, SHA pin e dispatcher locale; non accetta comandi arbitrari. L'Android companion/RunCommand bridge resta un adapter distinto e fixed-purpose.

Questa è l'applicazione della decisione D-026 e del documento [TAB — ciclo operativo ChatGPT → GitHub → Termux](archive/TAB_CHATGPT_GITHUB_TERMUX_EXECUTION_LOOP_2026-12-11.md), non un protocollo concorrente.


## Chiarificazione del ciclo operativo — 12 dicembre 2026

Questa sezione precisa il significato operativo della decisione ibrida e prevale su ogni formulazione precedente che potesse ridurre TAB a un semplice verificatore passivo di PR.

Il flusso richiesto è **ChatGPT → GitHub → bridge di esecuzione su Termux → GitHub → ChatGPT**:

1. L'utente propone una funzionalità e la progetta con ChatGPT.
2. ChatGPT scrive e aggiorna il codice nel repository GitHub, su branch e PR dedicati.
3. Il worker/bridge locale TAB su Termux rileva la richiesta autorizzata, recupera il codice al commit SHA esatto e avvia su Termux le attività richieste: audit, test, build e, quando autorizzate, implementazioni o operazioni di manutenzione.
4. L'esecuzione produce risultati, report redatti, log selezionati, patch e/o artefatti. TAB li trasferisce su GitHub con il meccanismo di pubblicazione previsto.
5. ChatGPT legge le evidenze da GitHub, corregge il codice o la procedura e richiede un nuovo ciclo sul nuovo SHA. Il ciclo continua finché i criteri concordati sono soddisfatti o serve una decisione dell'utente.

Quindi **non basta** che TAB verifichi metadati, esegua soltanto l'auditor read-only e pubblichi un commento. Termux deve poter eseguire il codice di progetto scritto su GitHub, attraverso un livello di esecuzione controllato. La verifica PR resta un prerequisito del dispatcher, non il risultato finale del sistema.

### Due bridge distinti

- **GitHub–Termux execution bridge (da realizzare):** canale asincrono avviato dal dispositivo. TAB interroga GitHub, valida la richiesta e il commit, recupera il codice e invoca il runner locale autorizzato; al termine pubblica risultati e artefatti. Non richiede un endpoint pubblico né una connessione entrante verso Android.
- **Android companion / RunCommand bridge (esistente):** resta un adapter fixed-purpose per operazioni Android esplicitamente definite. Non deve essere confuso con il bridge GitHub–Termux e non diventa un tunnel shell generico.

### Modello di esecuzione

Il bridge non accetta comandi shell, argv, script inline o percorsi arbitrari dalla PR. La PR identifica attività e target tramite un contratto dichiarativo; un dispatcher trusted installato localmente mappa tali identificatori a entrypoint e profili versionati nel repository e approvati dalla policy locale.

Le capacità sono distinte:
- **Audit read-only:** inventario e controlli senza modifiche.
- **Test/build:** esecuzione del codice del commit PR in worktree dedicato, con ambiente ridotto, timeout, limiti output, senza credenziali e con i trasporti Git limitati al protocollo file. Questo non disabilita l'egress di rete generale: il codice PR può ancora aprire socket/connessioni dirette e non è confinato da una sandbox OS.
- **Implementazione/manutenzione:** operazioni che modificano un workspace esplicitamente autorizzato, con backup, allowlist dei percorsi, diff prima/dopo, verifica e rollback. Non possono modificare automaticamente il checkout personale, configurazioni sensibili, main o servizi attivi.
- **Pubblicazione:** componente separato che trasferisce report e artefatti consentiti su GitHub; le credenziali non sono ereditate dai processi eseguiti.

L'esecuzione di codice PR è un confine di fiducia reale: il worktree separato non è una sandbox OS. Per questo test/build e implementazioni richiedono policy locale, profili/entrypoint approvati e autorizzazioni esplicite distinte. Nessun contenuto della PR può auto-concedersi capacità. Goose rimane opzionale e soggetto ai suoi due gate indipendenti.

La prima prova end-to-end dovrà dimostrare almeno: richiesta GitHub → fetch del commit pin → esecuzione reale su Termux di un entrypoint del repository → report/artefatto su GitHub → lettura del risultato e seconda iterazione ChatGPT. La sola prova read-only dell'auditor non soddisfa questo criterio.


## Decisione di priorità: esecutore deterministico TAB, Goose facoltativo

Il requisito primario non è integrare un agente conversazionale su Termux: è fornire a ChatGPT un **braccio esecutore locale deterministico**. TAB è il runtime/dispatcher controllato che riceve da GitHub richieste dichiarative, risolve gli identificatori in entrypoint versionati, esegue le procedure previste e restituisce evidenze. ChatGPT mantiene progettazione, scelta dei passi, interpretazione dei risultati e iterazione.

Il percorso standard non dipende da Goose, da un LLM locale o da un router. Le procedure TAB devono essere esplicite, ripetibili, versionate e verificabili: stessi commit, profilo, input e ambiente controllato devono produrre esecuzioni confrontabili, con exit code, output strutturato, log redatti e artefatti tracciati.

Goose è un'integrazione opzionale futura, non una priorità dell'alpha e non un prerequisito. Potrà essere invocato solo come capability aggiuntiva, dietro gate separati, per casi in cui un agente locale apporti un vantaggio concreto. Non deve decidere autonomamente il piano operativo, sostituire TAB, ricevere il PAT GitHub o essere necessario per test, audit, build e manutenzione deterministici.

### Responsabilità del braccio esecutore

- autenticarsi verso GitHub con credenziale locale least-privilege e leggere richieste/commit autorizzati;
- verificare repository, PR, base/head SHA, label, policy e profilo consentito;
- recuperare il commit esatto in workspace isolato e invocare entrypoint deterministici dal catalogo trusted;
- eseguire audit, test, build e procedure di manutenzione tramite capability distinte;
- applicare limiti di ambiente, timeout, output, rete e filesystem; non esporre credenziali ai processi figli;
- raccogliere exit code, risultati strutturati, log selezionati/redatti e artefatti;
- pubblicare il report su GitHub in modo idempotente e riferito allo SHA eseguito;
- interrompersi in modo esplicito quando policy, prerequisiti o autorizzazioni non sono soddisfatti.

Il bridge non è un terminale remoto generico: non interpreta comandi shell, testo libero o script arbitrari inviati da GitHub. Le richieste selezionano solo operazioni dichiarate che TAB sa già eseguire e che la policy locale consente.

## 2. Componenti e responsabilità

| Componente | Responsabilità | Non può |
|---|---|---|
| Utente | Definisce obiettivi e approva operazioni runtime, credenziali e azioni sensibili | Delegare implicitamente autorizzazioni future |
| ChatGPT | Analisi, progettazione, modifiche al branch, PR, revisione di diff, CI e report | Accedere direttamente al filesystem o ai processi Termux |
| GitHub | Conserva codice, branch, PR, SHA, label e report | Essere considerato prova che il codice sia sicuro o deployato |
| TAB su Termux | Verifica richieste/PR, prepara worktree esatti, esegue codice del repository tramite entrypoint e profili autorizzati, effettua audit/test/build e implementazioni con gate separati, pubblica risultati redatti | Eseguire shell/argv arbitrari forniti dalla PR, ampliare da solo le capability, fare push/merge/deploy non autorizzati |
| Goose | Integrazione facoltativa futura, non prioritaria e non necessaria al percorso standard | Essere prerequisito, sostituire TAB, ricevere PAT, decidere policy o avviare autonomamente il ciclo |
| Android companion bridge | Trasporto locale di richieste Android fixed-purpose già previste dal contratto | Diventare un tunnel shell o un canale per payload arbitrari |

## 3. Piano di controllo: la PR è il task envelope

La prima versione usa la PR draft come unità di lavoro, evitando un secondo inbox JSON, claim ref e stato duplicato.

1. ChatGPT crea o aggiorna un branch dedicato e una PR draft.
2. La PR documenta obiettivo, criteri di accettazione e profili richiesti. I profili sono identificatori del catalogo locale, mai comandi o argv.
3. ChatGPT aggiunge `tab:ready` quando la modifica è pronta per la verifica.
4. TAB interroga GitHub con budget e paginazione limitati; accetta solo PR open/draft nello stesso repository, con base e prefissi branch allowlisted.
5. TAB verifica base SHA, head SHA, repository di origine e label; prepara un worktree detached sul commit esatto.
6. Il codice della PR viene trattato come input non attendibile. L'auditor è caricato da un bundle trusted installato separatamente, non dal worktree sottoposto a verifica.
7. Il dispatcher deterministico esegue soltanto entrypoint/profili versionati e allowlisted dalla policy locale. I test del codice PR richiedono un gate di esecuzione esplicito e un ambiente ridotto; il contenuto della PR non può introdurre nuovi comandi o ampliare il catalogo. L'ambiente attuale non impedisce connessioni di rete arbitrarie e non limita l'accesso filesystem/processi oltre i controlli applicativi; per codice non attendibile, un vero blocco egress richiede un confine OS verificato prima dell'esecuzione.
8. Il publisher, se abilitato separatamente, pubblica un commento redatto e idempotente legato a PR + base SHA + head SHA + versione auditor. Può rimuovere soltanto `tab:ready`; non scrive file o codice.
9. ChatGPT legge il report, corregge il branch e avvia un nuovo ciclo sul nuovo SHA.
10. Merge, release e deployment restano decisioni distinte e manuali.

Un cambio di base/head durante il ciclo, una risposta GitHub incerta, un worktree dirty o un audit blocked interrompono il flusso. Non si effettuano retry ciechi.

## 4. Autenticazione e capacità GitHub

Il worker usa un fine-grained PAT limitato al solo repository `FrancescoCognome/termoose`:

- Metadata: read;
- Contents: read;
- Pull requests: read;
- Issues: read/write, solo per leggere commenti e pubblicare commenti/label.

Sono esclusi Contents write, Actions, Workflows, Administration, Secrets e Deployments. Il PAT non è branch-scoped: il divieto di push è quindi applicato dal codice e va rafforzato con ruleset/branch protection quando disponibile.

Il token:
- viene inserito localmente con input nascosto, mai in ChatGPT;
- risiede in file 0600 sotto directory 0700, con no-follow, ownership e hardlink checks;
- non compare in argv, task, workspace, log o report;
- viene passato soltanto al client GitHub e al fetch HTTPS fisso;
- non viene ereditato da auditor, Goose o processi di test/build.

La creazione e il provisioning del token richiedono un'azione esplicita dell'utente. Il token non risulta provisionato per il solo fatto che il codice di setup esista nel repository.

## 5. Confini di sicurezza

### Codice remoto e test

- Il worktree è separato dal checkout personale e dal branch `main`.
- Il runner espone soltanto profili fissi, cwd nota, ambiente ridotto, timeout, output cap e cleanup del process group.
- Il PAT e le chiavi del router non vengono passati ai processi di test/build.
- Il runner non è una sandbox OS: codice di test eseguito sotto l'UID Termux può potenzialmente accedere ad altre risorse dello stesso UID. Questo rischio deve restare esplicito e i profili devono essere limitati a codice revisionato.
- Rete disabilitata per i profili, salvo eccezione specifica progettata e autorizzata.

### Goose — integrazione facoltativa

Goose non fa parte del percorso standard e non è una priorità per il primo alpha. TAB deve completare da solo il ciclo deterministico audit/test/build/report. I due gate di Goose rimangono indipendenti:

- `GOOSE_INVOCATION_GATE_PASSED = False`;
- `GOOSE_EXECUTION_GATE_PASSED = False`.

L'alpha PR verifier non invoca Goose. Una futura apertura richiede threat-model review, verifica del router mantenuto e autenticato, provisioning sicuro di `KAI_ROUTER_KEY`, verifica del modo cloud/local e autorizzazioni one-shot separate per invocazione ed esecuzione. Il PAT GitHub non viene mai fornito a Goose.

### Router e cloud

Il router storico Termux non è un sostituto del router mantenuto: usa un provider Goose senza Bearer auth e un launcher legacy che abilita il cloud per default. Il router mantenuto richiede `KAI_ROUTER_KEY`, mantiene il cloud disabilitato per default e non è ancora una sostituzione runtime completa. Nessun avvio sulla porta 8080 è consentito prima della parità dei lifecycle d1 e Chat+proxy, dei test di compatibilità e del rollback.

## 6. Piano di autorizzazione e rilascio

| Fase | Attività | Gate richiesto |
|---|---|---|
| 0 — Repository | Design, implementazione, test sintetici, CI e review via PR | Nessuna autorizzazione Termux |
| A — Read-only device | Installazione versionata del worker/auditor, doctor, self-test, intake e audit one-shot senza task code execution | Autorizzazione one-shot; baseline e backup; SHA CI-validato |
| B — Test controllati | Esecuzione di un profilo fisso su una PR sintetica e non distruttiva | Autorizzazione esplicita all'esecuzione di test sotto UID Termux |
| C — Report | Pubblicazione di un commento sintetico e gestione della sola label `tab:ready` | PAT locale verificato e autorizzazione esplicita alla mutazione GitHub |
| D — Polling | Poll-once, poi loop foreground bounded con stop file e budget; solo dopo valutare avvio pianificato | Autorizzazioni distinte per polling e per eventuale avvio automatico |
| E — Goose (facoltativo, differito) | Eventuale integrazione ausiliaria solo se un caso concreto la giustifica | Non blocca né precede il completamento dell'esecutore TAB; review sicurezza e due autorizzazioni indipendenti |
| F — Runtime router | Migrazione dal router storico al mantenuto | Audit, backup verificato, parità, credenziali, rollback e autorizzazione runtime dedicata |

Ogni installazione o modifica runtime deve:
1. identificare commit e bundle esatti;
2. eseguire un preflight read-only;
3. creare un backup versionato senza sovrascrivere l'installazione precedente;
4. verificare hash, ownership e permessi;
5. applicare una sola modifica per volta;
6. eseguire smoke test limitati;
7. verificare il rollback o mantenere il vecchio componente intatto;
8. registrare esito e limiti senza segreti o dati personali.

Il merge GitHub non autorizza il deployment. L'autorizzazione a installare non autorizza ad attivare; l'autorizzazione a eseguire test non autorizza Goose o task execution.

## 7. Stato rilevato nel repository al 12 dicembre 2026

La PR draft #148, branch `feat/tab-readonly-auditor-roadmap-20261210`, contiene già:
- intake PR read-only e validazione repository/base/head;
- worktree detached sul commit esatto;
- auditor trusted separato dal codice della PR;
- CLI one-shot;
- publisher di report redatto con opt-in;
- runner con profili fissi e opt-in `--check-profile` + `--execute-checks`;
- setup locale del PAT con input nascosto e file privato.

Stato non dimostrato o ancora da completare:
- PAT dedicato non provisionato;
- installazione del PR verifier e del runner su Termux non verificata;
- integrazione end-to-end su dispositivo non eseguita;
- polling automatico delle PR `tab:ready` non dimostrato; il polling esistente per il vecchio task inbox non equivale a questo;
- nessuna pubblicazione GitHub live del report da Termux verificata;
- nessuna invocazione Goose né task execution autorizzata;
- router mantenuto non promosso sul dispositivo.

Sulla head PR `255808885d30d7870228d405cbc62f73bd4d905f` risultano due check GitHub denominati Static validation con esito success. Non si deduce da questi due check il superamento dell'intera suite di test sulla stessa head; la verifica completa va ripetuta sulla head aggiornata.

## 8. Primo traguardo operativo

Il primo traguardo resta una PR sintetica, non distruttiva, creata da ChatGPT e verificata da TAB sul dispositivo:
- esatto head/base SHA;
- auditor trusted;
- profilo repository-validator;
- nessun Goose;
- nessuna modifica al checkout personale o a `main`;
- report redatto nella PR;
- una correzione di ChatGPT e un secondo ciclo sul nuovo SHA.

Solo dopo questa prova il collegamento sarà dichiarato end-to-end operativo. Fino ad allora è un'architettura in implementazione, non un servizio attivo.

## CI e stato repository — 12 dicembre 2026

La specifica dell'opzione C e i relativi indici sono stati aggiunti alla PR #148. Head `648a16f18784cd388b5f9513af7ddb06b4c3f8d6`.

- Push CI #2430: SUCCESS.
- Pull-request CI #2431: SUCCESS.
- Repository validation: 286 tracked files; 108 Python files; 8 shell files.
- Router baseline regression: 110 test superati.
- TAB worker suite: 419 test superati.

Il primo tentativo CI è fallito perché il nuovo documento non era indicizzato e il successivo per una differenza di maiuscole/minuscole nel percorso. Entrambi i problemi sono stati corretti; la CI completa è poi passata sulla head finale.

La verifica non equivale a prova end-to-end. Nessuna attività su Termux è stata eseguita in questa tranche: nessun PAT creato/provisionato, nessun worker installato o avviato, nessun polling, nessun report pubblicato, nessun test di codice PR, nessuna invocazione Goose, nessun router o deployment modificato. La PR resta draft e non merged.

## Riconciliazione operativa Termux — 12 dicembre 2026

Questa sezione aggiorna i punti sul provisioning e separa le evidenze del dispositivo dallo stato del codice GitHub.

### Evidenze confermate sul dispositivo

- Il fine-grained PAT dedicato al solo repository è stato installato localmente tramite `coordination.worker.pr_token_setup`; il controllo successivo ha restituito `status=passed`, directory `0700`, file `0600`. Il valore del token non è stato mostrato né trasferito in chat.
- Il clone cache `$HOME/.cache/termoose-auditor-r3.1-source/git` è stato portato, con autorizzazione esplicita, al commit `aa97b8b70aae1f9473434f49ee42830cac822dbb`; la verifica ha restituito HEAD esatto, working tree pulito e detached HEAD.
- Su quel checkout è stato eseguito l'auditor e il triage redatto. Il report complessivo è rimasto `findings`; la revisione contestuale dei candidati esaminati non ha identificato credenziali reali. Non è una certificazione di repository privato di segreti.
- Non risulta ancora installato sul dispositivo il PR verifier della PR #148, né il bundle auditor richiesto da questa versione del verifier. Non è stata eseguita una verifica PR end-to-end, una suite di test del codice PR o una pubblicazione live.

### Prerequisiti precisi per il primo PR verifier

La CLI presente nella PR #148 usa per default il bundle trusted `2026.12.11-r3.5.2`, nella directory:

```text
$HOME/.local/opt/termoose-auditor/2026.12.11-r3.5.2
```

Il manifest pin-nato è `deployment/TAB_READ_ONLY_AUDITOR_BUNDLE_2026-12-11-r3.5.2.json`; richiede il source commit `5951ba86c1b9d3383e579b5f522842069e187165` e il worker tree `824a35b90a5c9541ea0556d184b048bb8eddf8b3`. La versione R3.3 già verificata dopo il rollback R3.4 non soddisfa automaticamente questo pin: non va sostituita né attivata implicitamente.

Inoltre la PR #148 è basata su `feat/tab-android-readonly-protocol-20261209`, non su `main`. Il comando del verifier dovrà quindi specificare esplicitamente:

```text
--base-ref feat/tab-android-readonly-protocol-20261209
```

La coda accetta soltanto PR open con label `tab:ready`, repository sorgente uguale al repository allowlisted, base allowlisted e branch head con prefisso consentito. La PR #148 non va usata come prova automatica: il primo ciclo deve usare una PR sintetica dedicata e non distruttiva.

### Sequenza ancora necessaria

1. Aggiornare un checkout sorgente pulito al commit della head PR #148 e verificare che contenga il manifest R3.5.2 e il relativo source commit.
2. Eseguire il dry-run del manifest e, solo dopo aver verificato i pin, installare R3.5.2 in una nuova directory versionata. R3.3 deve restare intatto; nessuna attivazione automatica.
3. Eseguire doctor/self-test sul bundle installato.
4. Preparare una PR sintetica con label `tab:ready`, base allowlisted e un profilo read-only iniziale.
5. Eseguire il PR verifier senza `--check-profile` e senza `--publish-report`; verificare il report locale e gli SHA esatti.
6. Solo dopo esito coerente, decidere separatamente se autorizzare un profilo fisso di test e, in un passaggio successivo, la pubblicazione GitHub.

Nessun punto di questa sequenza è autorizzato dal solo provisioning del PAT. I test del codice PR restano un'esecuzione sotto UID Termux, non una sandbox OS; la pubblicazione resta una mutazione GitHub separata. Polling continuo, Goose, task remoti e shell arbitraria restano fuori dal primo traguardo.


## Analisi del blocco R3.5.2 su Termux — 12 dicembre 2026

Il blocco del doctor non dimostra che l'audit base stdout-only sia incompatibile con Termux. Nel codice pin-nato, `os.link` con `src_dir_fd` / `dst_dir_fd` è usato dal solo percorso di persistenza R5 per pubblicare report atomici senza overwrite. L'audit normale invocato dal PR verifier usa `--repo` senza `--persist-report` e restituisce il report su stdout.

Il gate attuale è però più ampio della singola funzione: `doctor_report()` considera obbligatorie tutte le primitive del report store e `self_test_report()` include obbligatoriamente un round-trip save/list/load/delete in HOME sintetica temporanea. Di conseguenza:
- doctor: 13 check passati, `fs-dir_fd_link` blocked, esito complessivo `blocked`;
- self-test: il percorso di audit sintetico viene eseguito prima del round-trip, ma il test si arresta sul salvataggio del report sintetico; non è un self-test completo passato;
- R5 resta non supportata e non deve essere degradata con rename/replace;
- il PR verifier non può ancora essere avviato perché il manifest installato richiede doctor e self-test completi.

La correzione da sviluppare nel repository è una separazione esplicita dei profili `audit-only` e `report-store`, senza rimuovere o indebolire i controlli R5. Il primo profilo deve escludere tutte le operazioni di persistenza e testare soltanto l'audit read-only; il secondo deve continuare a richiedere hard-link dir_fd e restare bloccato su questo dispositivo. Serve un nuovo bundle/versione con manifest e test dedicati; non modificare l'installazione R3.5.2 esistente.

La CI della precedente head `a98848ca8f8a7ab4e65e0b3379e768ef465fd2b4` è verde su push `48968151905` e pull_request `48968157045`. Questi run precedono la presente nota e non certificano la futura modifica. Nessuna prova PR end-to-end o esecuzione di codice PR è stata effettuata.


## Profili auditor separati — avanzamento repository-only (12 dicembre 2026)

La PR #148 ora implementa i profili `audit-only` e `full` nel doctor/self-test:
- `audit-only` richiede soltanto le primitive usate dall'inventario no-follow, dall'audit stdout-only e dalla gestione dei processi Git; non usa lo store privato R5;
- `full` conserva i check completi e il round-trip del report store, inclusa la garanzia hard-link no-overwrite;
- i test verificano che il profilo audit-only non invochi `save_report` e che il doctor possa passare anche se `os.link` manca, purché le primitive effettivamente usate dall'audit siano disponibili.

Push CI `48971351530` e pull_request CI `48971354056` sulla head `ce7f36e88e4ba7e09a9c190d1e8f524647e28bc4` sono entrambi SUCCESS. La successiva aggiunta al worker README è stata fatta dopo quei run e deve essere inclusa nella verifica CI della head aggiornata.

Il bundle R3.5.2 sul dispositivo non viene modificato e il PR verifier continua a usare il pin pubblicato R3.5.2. Prima di qualunque nuova prova Termux occorre generare un bundle R3.5.3 con manifest che pinni source commit, worker tree, blob SHA e dimensioni effettivi e dichiara esplicitamente il profilo `audit-only` per i gate del primo alpha. R5 full resta non supportata su questo runtime; non introdurre fallback a rename/replace.
