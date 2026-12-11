# TAB — ciclo operativo ChatGPT → GitHub → Termux → GitHub

**Decisione architetturale proposta il 11 dicembre 2026; approvata dall'utente in chat.** Questo documento ridefinisce la priorità e la divisione delle responsabilità per il prossimo alpha. Non attesta che il ciclo sia già implementato o operativo.

## 1. Obiettivo dell'utente

L'utente descrive una funzionalità; ChatGPT la progetta, scrive il codice e registra specifiche e modifiche su GitHub. Termux riceve il lavoro, esegue audit, test e build (con Goose soltanto se utile), carica automaticamente risultati ed eventuali artefatti appropriati su GitHub. ChatGPT esamina le evidenze e prepara la correzione successiva. Il ciclo si ripete fino al completamento o a un blocco che richiede una decisione dell'utente.

Il criterio di completamento non è una suite di componenti isolati: è una prova end-to-end di questo ciclo su una modifica reale, non distruttiva e limitata a un branch dedicato e a una PR draft.

## 2. Decisione: ChatGPT è l'autorità di sviluppo

La responsabilità di progettazione e sviluppo è centralizzata in ChatGPT. TAB, Termux e Goose sono esecutori subordinati, non agenti che decidono autonomamente l'architettura o ampliano lo scope.

| Componente | Responsabilità |
|---|---|
| Utente | Definisce l'obiettivo, approva decisioni che richiedono il suo intervento e autorizza i confini operativi. |
| ChatGPT | Analisi, progettazione, codice e patch, specifiche, task GitHub, revisione di diff/report/CI, decisioni e iterazioni. |
| GitHub | Fonte di verità e canale asincrono: task, branch, commit, PR draft, risultati, report e artefatti. |
| TAB | Worker locale leggero: legge task autorizzati, prepara checkout/workspace, invoca solo operazioni consentite, raccoglie evidenze e restituisce risultati a GitHub. |
| Termux | Ambiente locale per audit, test, build e strumenti deterministici. |
| Goose (opzionale) | Esecutore ausiliario solo quando serve; riceve istruzioni e scope espliciti da ChatGPT/TAB. Non decide requisiti, architettura o modifiche ulteriori. Il suo impiego non è prerequisito per il ciclo. |

TAB non deve duplicare l'intelligenza di ChatGPT né diventare un secondo sistema di sviluppo autonomo. La policy locale e il worker applicano i limiti; il contenuto del task GitHub non può ampliare da solo i permessi.

## 3. Ciclo end-to-end desiderato

1. **Definizione:** l'utente e ChatGPT concordano comportamento, criteri di accettazione, rischi e limiti.
2. **Pianificazione GitHub:** ChatGPT crea/aggiorna issue o task e prepara un branch dedicato. Le specifiche e i task non contengono credenziali o dati personali.
3. **Implementazione:** ChatGPT scrive il codice e registra patch/commit sul branch GitHub. Il task identifica in modo immutabile repository, branch, commit base, commit di lavoro, scope e controlli richiesti.
4. **Intake locale:** TAB interroga GitHub, valida schema, provenienza, policy, branch e commit; rifiuta task ambigui, duplicati, scaduti o fuori scope.
5. **Preparazione Termux:** TAB aggiorna un checkout/worktree dedicato senza toccare il checkout personale dell'utente o `main`; verifica che il commit corrisponda esattamente al task.
6. **Audit e verifica:** TAB esegue prima controlli read-only e poi i profili di test/build consentiti. I comandi sono catalogati e versionati nel repository, non forniti liberamente dal task. Timeout, output, processi figli, filesystem e rete sono limitati secondo il profilo.
7. **Goose facoltativo:** se un'attività richiede un esecutore agentico locale, TAB può invocare Goose solo dopo l'apertura dei relativi gate e con workspace, strumenti e scope espliciti. Goose non è il proprietario del codice né può pubblicare autonomamente.
8. **Raccolta risultati:** TAB produce un report strutturato con commit verificato, profili eseguiti, exit status, durata, log redatti, test, artefatti e finding. Non dichiara successo se un controllo è stato saltato o bloccato.
9. **Pubblicazione:** TAB invia report e metadati ad una PR draft/branch dedicato. Carica artefatti solo se previsti dal task e dal repository; non carica automaticamente build temporanee, dati personali, segreti o dump.
10. **Iterazione:** ChatGPT legge diff, report e CI, decide la correzione e prepara il commit successivo. TAB ripete intake, verifica e pubblicazione sul nuovo commit.
11. **Chiusura:** ChatGPT riepiloga evidenze e limiti. Merge, release, deploy, modifiche al dispositivo e operazioni esterne restano decisioni separate, salvo futura autorizzazione esplicita.

## 4. Contratto GitHub minimo

Il primo protocollo deve essere deliberatamente semplice e versionato. Ogni task deve almeno identificare:

- `schema_version`, `task_id`, stato e scadenza;
- repository allowlisted, branch dedicato e SHA esatto del commit da verificare;
- SHA della base attesa e relazione ammessa tra base e head;
- obiettivo e criteri di accettazione scritti da ChatGPT;
- profili di audit/test/build scelti da un catalogo trusted;
- timeout e limiti di output compatibili con i massimi locali;
- policy di rete e artefatti, entrambi deny-by-default;
- PR draft di destinazione o regole per crearla;
- nonce/identificatore di consegna e chiave di idempotenza per impedire replay.

Gli stati devono distinguere almeno: `queued`, `accepted`, `running`, `passed`, `failed`, `blocked`, `uncertain`. Un timeout dopo una mutazione remota non autorizza retry ciechi. Il report deve legare risultato e commit SHA esatti.

Il protocollo non è un message broker né un confine di sicurezza: il worker rivalida localmente ogni campo contro policy installata e allowlist.

## 5. Pubblicazione GitHub e credenziale dedicata

La soluzione preferita è un **fine-grained Personal Access Token (PAT) dedicato** al solo repository Termoose, non un cookie di sessione.

Permessi minimi da valutare e verificare con una prova reale:
- Metadata: read (permesso obbligatorio per l'accesso al repository);
- Contents: read/write, per fetch e push di branch/commit;
- Pull requests: read/write, per creare/aggiornare PR draft;
- Actions: read soltanto se il worker deve interrogare gli esiti GitHub Actions via API. Non concederlo nella prima versione se non serve.

Il token deve avere scadenza e accesso limitati al solo repository. Il worker publisher lo legge da un file/credential store privato sotto HOME, con permessi restrittivi e senza symlink; non lo inserisce in argomenti CLI, prompt, task, workspace, log o report. Non lo passa a Goose né ai processi di test/build. Il publisher deve essere un componente separato e ristretto, che accetta soltanto operazioni e ref già validati.

Non usare cookie di sessione: non sono il meccanismo adatto a un publisher Git automatizzato e possono avere una superficie di accesso più ampia. Non riutilizzare automaticamente il token personale GitHub CLI già presente sul dispositivo: la credenziale dedicata deve essere distinta e verificata. La creazione e l'inserimento del PAT sul dispositivo richiederanno intervento esplicito dell'utente; ChatGPT non deve chiedere che venga incollato in chat.

## 6. Regole di sicurezza e pubblicazione

- Mai push su `main`, force-push, merge, auto-merge o release automatici.
- Solo repository, branch e percorsi allowlisted.
- Il task non può fornire shell command, argv, URL, endpoint, path assoluti, variabili d'ambiente o script arbitrari.
- Il runner espone profili fissi e versionati (inizialmente validator repository, test TAB mirati, test router mirati e build Android quando necessario).
- Ogni profilo usa cwd fissa, ambiente ridotto, timeout, limiti stdout/stderr, process group cleanup e rete disabilitata salvo eccezione specifica.
- I processi di test/build non ricevono il PAT.
- Goose resta disabilitato finché i gate di invocazione ed esecuzione non siano superati separatamente. La stessa UID Android non è sandbox OS.
- Il publisher verifica nuovamente policy, task, commit, diff e report prima di pubblicare; operazioni incerte si fermano per recovery.
- I risultati sono redatti; segreti, file privati e dati personali non vengono caricati.
- L'utente mantiene il controllo su merge, deploy, installazioni, configurazioni e azioni non reversibili.

## 7. Implementazione incrementale e criteri di accettazione

### Fase A — GitHub task protocol e worker read-only
- Schema task e report versionati.
- Poll/intake one-shot con idempotenza, allowlist e verifica SHA.
- Checkout/worktree dedicato e audit read-only.
- Report pubblicato su branch/PR draft.
- Nessun Goose, task code execution o PAT di scrittura nella prima prova.

**Accettazione:** TAB riceve un task creato da ChatGPT, verifica il commit corretto, esegue audit e pubblica un report legato a quello SHA senza modificare il checkout personale.

### Fase B — runner controllato
- Catalogo `tab_devtools` con `list_checks`, `run_check`, `get_check_result`.
- Profili fissi, timeout, output cap, serializzazione, env minimo, nessun package install automatico.
- Test sintetici per timeout, output e cleanup.

**Accettazione:** un task autorizzato avvia un profilo noto, TAB raccoglie exit code e log redatti e pubblica il risultato; nessun comando arbitrario è eseguibile.

### Fase C — publisher dedicato
- PAT fine-grained dedicato, custodito localmente e mai esposto ai processi figli.
- Push branch/report e creazione/aggiornamento PR draft con verifica read-back.
- Retry idempotenti e recovery per risultati incerti.

**Accettazione:** Termux pubblica report e commit su un branch dedicato, crea/verifica una PR draft e non può modificare `main`.

### Fase D — Goose opzionale e iterazione automatica
- Apertura separata dei gate Goose dopo review del threat model e test device.
- Invocazione soltanto per task che ne hanno bisogno, su workspace dedicata e con strumenti limitati.
- ChatGPT resta autore e revisore delle modifiche; Goose esegue solo istruzioni circoscritte.
- TAB ripete i profili dopo ogni nuovo SHA e pubblica nuove evidenze.

**Accettazione finale:** una funzionalità reale attraversa il ciclo completo ChatGPT → GitHub → Termux → GitHub → ChatGPT, con almeno una iterazione correttiva verificata. Nessun merge/deploy automatico.

## 8. Priorità e lavoro preesistente

Questa decisione sostituisce come priorità di prodotto l'obiettivo di completare un TAB autonomo general-purpose. Il Read-Only Auditor rimane un componente riutilizzabile, ma R5 report persistence non deve bloccare il ciclo: i report possono inizialmente essere pubblicati come file Markdown/JSON nella PR draft, con storage locale opzionale. Il blocco Termux `os.link` resta documentato e non va aggirato indebolendo la pubblicazione atomica.

I componenti V1 già presenti (Git transport, task intake, claim, policy, workspace, controlli statici e publisher supervisionato) vanno riutilizzati solo dopo una verifica di compatibilità con questo modello semplificato; non vanno duplicati. La loro presenza nel repository non prova che siano installati o operativi su Termux.

I gate Goose restano chiusi finché non sono esplicitamente superati. Non sono autorizzati da questo documento task reali, installazioni, attivazioni, invocazioni Goose, modifiche di configurazione o merge.

## 9. Stato iniziale

Al momento della decisione:
- bridge Android isolato: vecchio flusso di ping verificato; nuovo protocollo CLI/request-response non ancora verificato sul dispositivo;
- Read-Only Auditor: R3.5.2 installata ma inattiva; doctor e self-test bloccano correttamente la persistenza report perché `os.link` non è disponibile;
- R5 report persistence: non operativa su questo runtime, ma non è un prerequisito del ciclo;
- workspace MCP: implementato e testato in CI, non dimostra un ciclo Goose operativo;
- Goose invocation/execution gates: entrambi `false`;
- `tab_devtools` integrato nel ciclo: non ancora disponibile;
- polling automatico, publisher Termux con PAT dedicato e iterazione end-to-end: non ancora verificati.

**Primo traguardo:** Fase A, non una nuova espansione del sistema di audit. La prova deve usare un task sintetico e non distruttivo, branch dedicato e PR draft; nessun merge o deployment.
