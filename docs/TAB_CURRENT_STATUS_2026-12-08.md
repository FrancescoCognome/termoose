# TAB — stato corrente e prossimo gate

**Verifica GitHub:** 8 dicembre 2026, repository `FrancescoCognome/termoose`.  
**Ambito:** stato delle PR e della CI; nessuna operazione su Termux/Android oltre agli smoke sintetici one-shot descritti sotto.

Questo riepilogo integra gli snapshot storici di [TAB integration readiness](TAB_INTEGRATION_READINESS.md). Non li sostituisce per le evidenze raccolte in date precedenti.

## Stato delle PR recenti

| PR | Ambito | Stato |
|---:|---|---|
| [#130](https://github.com/FrancescoCognome/termoose/pull/130) | Smoke sintetico provider-backed one-shot | Open, draft, non merged. Primo tentativo sul dispositivo: exit code 1 dopo 365 ms. |
| [#131](https://github.com/FrancescoCognome/termoose/pull/131) | Contatori diagnostici broker | Open, draft, non merged. Contatori aggregati per richieste POST chat e rifiuti. |
| [#132](https://github.com/FrancescoCognome/termoose/pull/132) | Diagnostica model discovery | Open, draft, non merged. Base della correzione provider #134. |
| [#133](https://github.com/FrancescoCognome/termoose/pull/133) | Priorità TAB-first | Open, draft, non merged. Questo documento è aggiornato sul relativo branch. |
| [#134](https://github.com/FrancescoCognome/termoose/pull/134) | Correzione configurazione custom provider Goose e diagnostica completion | Open, draft, non merged; fix repository-only stacked su #132. |
| [#135](https://github.com/FrancescoCognome/termoose/pull/135) | Classificazione privacy-safe errori HTTP upstream | Open, draft, non merged; stacked su #134. |
| [#136](https://github.com/FrancescoCognome/termoose/pull/136) | Allineamento route/preflight dello smoke | Open, draft, non merged; stacked su #135. Smoke device success riportato sotto. |
| [#137](https://github.com/FrancescoCognome/termoose/pull/137) | Coerenza provenance Goose/execution nei report di pubblicazione | Open, draft, non merged; stacked su #136. Test end-to-end sintetico con executor stub. |
| [#138](https://github.com/FrancescoCognome/termoose/pull/138) | Correzione documentale dei gate Goose | Open, draft, non merged; stacked su #137. Chiarisce che il gate task resta chiuso. |

Tutte le PR sopra restano non approvate e non integrate. Le basi sono invariate; `main` non è stata modificata.

## Evidenza CI disponibile

- PR #132: GitHub Actions [run #47974799303](https://github.com/FrancescoCognome/termoose/actions/runs/47974799303), evento `push`, completed/success sulla head `d867b2e3fa5fa5d0abc8d15f01e377f5595a6bed`. Non risulta una run `pull_request` separata su quella head.
- PR #133: GitHub Actions [run #48061010584](https://github.com/FrancescoCognome/termoose/actions/runs/48061010584), completed/success sulla head documentale `e146f84d46747506ed6a2104851e10eacc6bb4c2`. La correzione del link locale non presente nella base della PR e dei separatori tabella è quindi validata.
- PR #134: GitHub Actions [run #48050487889](https://github.com/FrancescoCognome/termoose/actions/runs/48050487889), evento `pull_request`, completed/success sulla head di codice `defcf0eb88d2541c510b08c51a5e1b3b56d72c5a`. Validazione statica, router regression e tutti i 256 test TAB worker sono passati. La head successiva aggiunge solo la registrazione documentale dell'esito smoke.
- PR #137: push [run #48062026392](https://github.com/FrancescoCognome/termoose/actions/runs/48062026392) e pull_request [run #48062036112](https://github.com/FrancescoCognome/termoose/actions/runs/48062036112), entrambi completed/success sulla head `9858c9363c1ca98f3dce7047093306e108923d02`. Validazione statica, regressioni router e tutti i 258 test TAB worker superati, incluso il nuovo test sintetico execution → post-check → publication.
- PR #138: push [run #48062732979](https://github.com/FrancescoCognome/termoose/actions/runs/48062732979) e pull_request [run #48062756544](https://github.com/FrancescoCognome/termoose/actions/runs/48062756544), entrambi completed/success sulla head `6668a2603751b6679887d61eea23fc33064f59a4`. Validazione statica, router regressions e tutti i test TAB worker superati.
- Nessuna review submission o thread inline è stata restituita per #132, #133 o #134 all'ultimo controllo.

La CI verifica il repository e i test sintetici eseguiti da GitHub Actions. Non dimostra il runtime Termux, non invoca Goose e non apre gate operativi.

## Evidenza dei tentativi provider-backed

1. **Primo tentativo:** Goose exit code 1 dopo 365 ms. Il broker della versione allora invocata ha registrato zero POST chat, zero completion accettate, zero rifiuti e zero POST verso altri path. Quella versione non contava le GET: non si poteva escludere una richiesta di model discovery o un altro GET.
2. **Secondo tentativo, con diagnostica #132:** Goose exit code 1 dopo 144 ms. Contatori broker: `completion_attempts=0`, `completion_requests=0`, `completion_rejections={}`, `model_list_attempts=0`, `model_list_requests=0`, `model_list_rejections={}`, `other_get_routes=0`, `other_post_routes=0`. Non risulta alcuna richiesta ricevuta dal broker: Goose si è arrestato prima di raggiungerlo. Il risultato non dimostra un problema del backend LFM2.5 e non identifica la causa interna dell'uscita.
3. Il backend locale era stato verificato dall'utente immediatamente prima del secondo tentativo: porta 8087 HTTP 200 e porta 8097 HTTP 200; la variabile `KAI_ROUTER_KEY` risultava presente nell'ambiente del comando. Questi controlli di preflight non identificano la causa dell'uscita di Goose.
4. **Terzo tentativo, dopo la correzione `display_name` in #134:** Goose è stato invocato, ma lo smoke è fallito: 4 completion requests invece di esattamente una; 1 model discovery; nessun rifiuto broker; altri GET/POST 0/0. Goose exit code 1, elapsed 6733 ms. Le nuove metriche non erano ancora disponibili.
5. **Quarto smoke, con diagnostica upstream (fallito):** dopo il checkout della revisione `defcf0eb88d2541c510b08c51a5e1b3b56d72c5a`, Goose ha effettuato 1/1 model discovery e 4/4 completion. Tutte le quattro completion hanno avuto esito upstream `http_5xx`; non vi sono stati rifiuti broker né altri route GET/POST. Goose exit code 1, elapsed 7316 ms; output aggregato 634 byte, SHA-256 `ecfbe8b5fb7475183bd80223358934de07b6969b191187a7e5ae182d796434dc`. Le quattro richieste avevano forma anonima identica: 2 messaggi (1 system, 1 user), 1 tool dichiarato, 0 assistant tool calls, `tool_choice_kind=string`, `stream=absent_or_other`.
6. **Quinto smoke, dopo l'allineamento route/preflight della PR #136:** dopo una nuova autorizzazione esplicita one-shot, il worktree Termux è stato aggiornato alla head di codice `7040a410f53995fad6cea3862321b3d22d63dbb3`; l'utente ha confermato il backend locale acceso. Un solo smoke sintetico provider-backed con Goose v1.60.2 ha superato il contratto di accettazione: `status=passed`, `completion_requests=1`, `exit_code=0`, `elapsed_ms=49222`, `output_bytes=220`, SHA-256 `9fc525fb0051e1e40611ec137c194f2662baab504234c1f280f2c2a86cd88b9`, marker `TERMoose provider-backed smoke passed.`. Il broker si è chiuso correttamente.

L'output conferma inoltre: cloud disabilitato, execution gate non aperto, nessun task recuperato/eseguito, workspace non modificato e credenziale upstream non passata a Goose. Questo dimostra il successo del solo percorso sintetico provider-backed sul dispositivo, non l'operatività end-to-end di TAB. L'evidenza completa è registrata nella [PR #136](https://github.com/FrancescoCognome/termoose/pull/136).

La diagnostica #132 conta GET `/v1/models` e GET verso altri path in categorie finite. La diagnostica #134 aggiunge classi finite degli esiti upstream, forme anonime delle richieste e fingerprint/byte count dell'output Goose nei soli messaggi di errore. Lo spegnimento notturno per batteria esaurita resta una spiegazione possibile per il primo tentativo, non verificata; non va estesa come causa accertata degli altri tentativi.

## Gate correnti

- L'autorizzazione one-shot per lo smoke sintetico riuscito dopo la PR #136 è stata utilizzata ed è **consumata**. Nessun altro smoke o invocazione Goose è autorizzato senza una nuova autorizzazione esplicita.
- `GOOSE_EXECUTION_GATE_PASSED = False`: nessun task TAB reale può essere eseguito.
- Il gate di pubblicazione resta separato; nessun merge, push a `main` o deployment è implicito.
- Nessun polling esecutivo o modifica runtime è autorizzato da questo riepilogo.

## Diagnosi statica e correzione proposta

Il confronto del provider JSON generato da `ProviderSessionBroker.provider_config()` con il formato custom-provider ufficiale Goose v1.60.2 ha individuato un campo omesso: `display_name`. Il formato upstream lo include; la sua assenza poteva impedire il caricamento/registrazione di `tab_session_broker`, spiegando un'uscita anticipata con zero richieste al broker. Era un'ipotesi causale forte, non una diagnosi runtime confermata: lo stderr del secondo tentativo non è stato raccolto.

La correzione repository-only è nella [PR #134](https://github.com/FrancescoCognome/termoose/pull/134): aggiunge `display_name`, lo valida nella allowlist e aggiorna test/fixture. La PR include inoltre contatori aggregati privacy-safe per gli esiti upstream e le forme delle richieste completion, oltre a un fingerprint SHA-256 dell'output Goose nei soli messaggi di errore. La CI sulla head di codice `defcf0e...` è superata (run #48050487889).

L'ultimo smoke sposta il punto osservato del problema: model discovery è riuscita, mentre tutte e quattro le completion hanno ricevuto HTTP 5xx dal percorso upstream. È un'evidenza del fallimento del percorso di completion, non una diagnosi della causa del 5xx. Dettagli: [diagnosi provider](https://github.com/FrancescoCognome/termoose/blob/fix/tab-goose-custom-provider-config-20261208/docs/TAB_GOOSE_PROVIDER_CONFIG_DIAGNOSIS_2026-12-08.md).

## Prossimo passaggio

Il prossimo gate è la verifica end-to-end sintetica TAB: intake, claim, workspace, policy, esecuzione autorizzata, report e percorso di pubblicazione supervisionata. Va pianificata e autorizzata separatamente; il successo dello smoke non autorizza task reali, claim, publish, merge o deployment. Non eseguire altri smoke o invocazioni Goose: l'autorizzazione one-shot è consumata.

## Attività repository-only

- Allineati README e indice documentale, rimuovendo riferimenti a PR obsolete come se fossero lo stato corrente.
- Aggiornato questo riepilogo con gli esiti CI e con la nuova evidenza del quarto smoke.
- Registrato il nuovo esito provider-backed con i soli contatori aggregati non sensibili.
- La correzione provider-only e la diagnostica sono proposte separatamente nella PR #134; nessun codice runtime è stato eseguito sul dispositivo oltre agli smoke sintetici autorizzati.
- Nessuna modifica ai gate, alle basi delle PR o a `main`.

## Follow-up diagnostica upstream HTTP 5xx — 8 dicembre 2026

La PR draft [#135](https://github.com/FrancescoCognome/termoose/pull/135), stacked sulla PR #134, aggiunge una classificazione diagnostica privacy-safe:
- status HTTP esatto per le risposte di errore (400–599);
- codice `error.code` solo per envelope Termoose riconosciuti e codici inclusi in allowlist chiusa;
- nessun messaggio upstream, corpo grezzo, header, token o codice arbitrario conservato o inoltrato a Goose.

La motivazione è che il precedente smoke ha prodotto quattro esiti `http_5xx`, mentre il broker non distingueva i codici di errore già emessi dal router, come `BACKEND_UNAVAILABLE`, `UPSTREAM_FAILURE` e `INVALID_UPSTREAM_RESPONSE`. Il nuovo test usa un fake router e non interroga il backend reale.

La CI push [run #48053011133](https://github.com/FrancescoCognome/termoose/actions/runs/48053011133) e pull_request [run #48053020545](https://github.com/FrancescoCognome/termoose/actions/runs/48053020545) sono completate con successo sulla head `2746ac6067c090a08798532249c427db8c26e1ac`. La modifica è repository-only: nessun nuovo smoke, invocazione Goose, retry o task. L'autorizzazione one-shot precedente resta consumata e `GOOSE_EXECUTION_GATE_PASSED = False`.

### Follow-up: route del provider smoke — PR #136

L'analisi statica ha rilevato che Goose invia una richiesta con un tool dichiarato e `plan_route()` instrada ogni richiesta con `tools` non vuoto verso `coding`. La configurazione predefinita usa 8086 per `coding`, mentre il preflight dello smoke controlla soltanto `chat` su 8087. Il controllo positivo di 8087 quindi non garantiva la readiness del backend selezionato.

La PR draft [#136](https://github.com/FrancescoCognome/termoose/pull/136), stacked su #135, introduce un alias limitato alla configurazione del provider smoke: `coding` usa lo stesso endpoint chat 8087 già verificato dal preflight. Le route e i default di produzione non cambiano. È una spiegazione statica plausibile dei 5xx, non una causa runtime provata; i tentativi precedenti non hanno registrato l'identità del backend né il codice upstream.

CI push [run #48053416636](https://github.com/FrancescoCognome/termoose/actions/runs/48053416636) e pull_request [run #48053442269](https://github.com/FrancescoCognome/termoose/actions/runs/48053442269) completate con successo sulla head `7040a410f53995fad6cea3862321b3d22d63dbb3`; static validation, router regressions e tutti i 256 TAB worker tests sono passati. La CI della PR #135 è superata: push [#48053011133](https://github.com/FrancescoCognome/termoose/actions/runs/48053011133) e pull_request [#48053020545](https://github.com/FrancescoCognome/termoose/actions/runs/48053020545), entrambi success. Nessun nuovo smoke o invocazione Goose è stato eseguito.

## Aggiornamento dopo lo smoke riuscito — 8 dicembre 2026

La PR #136 è stata aggiornata con il risultato device e resta open/draft/non merged, con base invariata su PR #135. Il commit documentale `22d2db04eea4411b531c5602cef38574e79ff546` registra i contatori e i limiti dell'evidenza. Le verifiche CI già superate sulla head di codice #136 restano: push #48053416636 e pull_request #48053442269. Il nuovo commit modifica soltanto documentazione; non è stato avviato un ulteriore smoke, né una nuova invocazione Goose.

## Verifica repository successiva — 8 dicembre 2026

La verifica della head documentale precedente della PR #133 (`f039a56c381dfd84bebf293d85e20afd28870259`) ha rilevato una CI fallita: run [#48056746912](https://github.com/FrancescoCognome/termoose/actions/runs/48056746912), step "Validate manifests, schemas, links and source syntax". I test router e TAB worker non sono stati eseguiti perché lo step statico è fallito.

L'ispezione del branch ha individuato un collegamento Markdown relativo verso `TAB_GOOSE_PROVIDER_CONFIG_DIAGNOSIS_2026-12-08.md` che non esiste nella base della PR #133 (la diagnosi è introdotta nella successiva PR #136). Il riepilogo è stato corretto per puntare alla PR #136; sono stati inoltre corretti i separatori di riga della tabella PR, che contenevano sequenze letterali `\\n`.

Questa correzione è documentale e non modifica codice runtime o gate. La correzione è stata verificata: GitHub Actions [run #48060785273](https://github.com/FrancescoCognome/termoose/actions/runs/48060785273), sulla head esatta `ac8d2c3ce6205966041ee066445bc961dd803a2e`, è completed/success. Sono passati validazione statica di manifest/schemi/link/sintassi, regressioni router offline e tutti i test TAB worker. La correzione ha quindi risolto il blocco della validazione. Nessuna invocazione Goose, task, claim, publish, merge o deployment è stata eseguita.

La head corrente della PR #133 è `85b39e9c3e8fdda8b57a7eb1df0aca633aab7f7d`; la PR resta open/draft/non merged e mantiene la base PR #132. La run pull_request [#48062976622](https://github.com/FrancescoCognome/termoose/actions/runs/48062976622) sulla head corrente è completed/success, con validazione statica, regressioni router e tutti i test TAB worker superati.

## Follow-up execution → publication — PR #137

La PR draft [#137](https://github.com/FrancescoCognome/termoose/pull/137), stacked sulla #136, corregge una discrepanza nei report: quando `execute_task_once(..., publish=True)` terminava con receipt Goose completata e post-check superati, il publisher riportava erroneamente `execution=not-performed` e `goose=not-invoked`, e la draft PR affermava che nessun task code era stato eseguito. Ora i report intent/branch/final, il risultato del publisher e il testo PR distinguono il percorso Git-only da un'esecuzione completata e verificata.

Il test `test_synthetic_goose_execution_then_supervised_publication_preserves_provenance` percorre intake, policy locale, claim, workspace privata, executor sintetico stub, post-check, snapshot branch e fake draft-PR provider su bare remote temporaneo. Verifica che i report e il testo PR registrino `completed` / `invoked` e che `main` resti invariata. Il test non avvia il binario Goose e non esegue task code.

CI push [#48062026392](https://github.com/FrancescoCognome/termoose/actions/runs/48062026392) e pull_request [#48062036112](https://github.com/FrancescoCognome/termoose/actions/runs/48062036112) sono superate sulla head `9858c9363c1ca98f3dce7047093306e108923d02`; 258 test TAB worker passati. Il gate di produzione `GOOSE_EXECUTION_GATE_PASSED = False` resta chiuso; il test patcha il flag soltanto nel proprio processo isolato per verificare il bookkeeping successivo. Nessuna esecuzione reale, modifica Termux, merge o deployment.

## Gate Goose — chiarimento documentale PR #138

La PR [#138](https://github.com/FrancescoCognome/termoose/pull/138) corregge un'intestazione contraddittoria nel documento del security gate e allinea il riepilogo dell'executor Termux. Stato effettivo: `GOOSE_INVOCATION_GATE_PASSED = True` soltanto per metadata probe e synthetic smoke fissi con grant one-shot; `GOOSE_EXECUTION_GATE_PASSED = False` per ogni task remoto. Il rischio same-UID è stato accettato soltanto per il test sintetico controllato, non per task reali. Lo smoke provider-backed dell'8 dicembre ha superato una completion, ma non ha letto/eseguito task e la sua autorizzazione è consumata. CI push #48062732979 e pull_request #48062756544 sono entrambe verdi. Nessun gate operativo viene aperto da questa correzione documentale.

## Studio di fattibilità Android isolatedProcess — PR #138

La PR draft [#138](https://github.com/FrancescoCognome/termoose/pull/138) aggiunge `docs/TAB_ANDROID_ISOLATED_PROCESS_FEASIBILITY_2026-12-08.md`. La nota valuta un servizio Android locale con `android:isolatedProcess=true` come possibile confine OS, mantenendo Termux come coordinatore e senza introdurre profili Android alternativi, VM, PRoot o runner remoti. La documentazione Android conferma che il servizio isolato non ha permessi propri e comunica tramite Service API; le regole SELinux AOSP Android 14 consentono l'uso di socket e file descriptor già passati via IPC, ma vietano la creazione di nuovi socket e l'apertura diretta dei file privati. Fonti: https://developer.android.com/guide/topics/manifest/service-element e https://android.googlesource.com/platform/system/sepolicy/+/0d8e2fe39e92f22006460b45c7705cf06e3c30b1/private/isolated_app.te.

La fattibilità resta da dimostrare: Goose deve poter essere avviato nel processo isolato e il suo client HTTP deve poter usare una connessione preaperta passata via Binder; nessuna delle due condizioni è stata verificata. Nessun APK è stato creato/installato e nessun test sul dispositivo è stato eseguito. CI PR #138 push [#48063469579](https://github.com/FrancescoCognome/termoose/actions/runs/48063469579) e pull_request [#48063477859](https://github.com/FrancescoCognome/termoose/actions/runs/48063477859) entrambe completed/success. Il gate task resta chiuso.

## Esito spike Android isolatedProcess — PR #139

La PR draft [#139](https://github.com/FrancescoCognome/termoose/pull/139) conclude la verifica repository-only: **NO-GO per avviare l'attuale Goose v1.60.2 dentro un servizio `android:isolatedProcess=true`**. `goose_executor.py` avvia il binario tramite path sotto `$PREFIX`/staging Termux; la policy AOSP `isolated_app.te` vieta l'apertura diretta di `app_data_file` e non concede `execute` per un ELF passato come FD. Il provider broker corrente usa `ThreadingHTTPServer` su TCP loopback, mentre il processo isolated non può creare nuovi socket TCP/UDP; il client Goose non ha nel repository un trasporto che adotti un socket FD. La workspace MCP è avviata come subprocess STDIO e dovrebbe essere riprogettata come IPC Binder.

La decisione è limitata al riuso dell'attuale CLI/adapter: un agente Android nativo Binder sarebbe un progetto separato e non eseguirebbe codice task nella prima versione. Nessun APK o test runtime sono stati creati/eseguiti. Il gate `GOOSE_EXECUTION_GATE_PASSED = False` resta chiuso. CI PR #139 push [#48065005539](https://github.com/FrancescoCognome/termoose/actions/runs/48065005539) e pull_request [#48065024519](https://github.com/FrancescoCognome/termoose/actions/runs/48065024519) sono entrambe completed/success; l'aggiornamento successivo del protocollo Binder è stato validato da [run #48065381327](https://github.com/FrancescoCognome/termoose/actions/runs/48065381327), anch'essa completed/success. L'ultimo aggiornamento sul bootstrap ContentProvider è stato validato con esito positivo da [run #48065651867](https://github.com/FrancescoCognome/termoose/actions/runs/48065651867). Manifest coverage, link/syntax validation, router regressions e tutti i TAB worker tests superati.

La nota PR #139 specifica inoltre un possibile agente Android nativo Binder, distinto da Goose CLI: il coordinatore Termux conserva provider credentials, LocalPolicy, workspace enforcement e publication; il processo isolated riceverebbe soltanto capability per completion relay e operazioni file bounded. La prima versione non eseguirebbe codice task né test. È stato individuato un candidato per il bootstrap IPC: `/system/bin/content` con un ContentProvider esportato, che supporta `call` e streaming `read/write`; il provider deve autenticare `Binder.getCallingUid()` perché il package name del chiamante può essere null. La possibilità di invocarlo da Termux e l'UID effettivo restano da verificare sul dispositivo. Restano da dimostrare il canale risultati, lifecycle Binder e limiti delle transazioni. Nessun APK è stato creato o installato.

## Probe Android ContentProvider / isolatedProcess — PR #140

La PR draft [#140](https://github.com/FrancescoCognome/termoose/pull/140) è uno spike di companion APK con receiver broadcast ordinato esplicito, oltre al ContentProvider originario. Il percorso CLI `content call` è stato verificato una volta e ActivityManager ha negato `getContentProviderExternal()` a Termux perché manca `android.permission.ACCESS_CONTENT_PROVIDERS_EXTERNALLY`; il provider e il servizio isolated non sono stati raggiunti. Non ripetere quel percorso e non concedere permessi privilegiati.

Il fallback broadcast usa l'action `io.termoose.isolatedbridge.PING`. Il receiver, su Android 14/API 34+, acquisisce `BroadcastReceiver.getSentFromUid()` durante `onReceive`, verifica che l'UID appartenga esclusivamente a `com.termux` nello stesso Android user, rifiuta extras e broadcast non ordinati, quindi fa bind al servizio `android:isolatedProcess=true`. Il servizio restituisce soltanto UID/PID/versione protocollo; nessun Goose, task, workspace, file, rete, shell o subprocess.

L'utente ha installato il debug APK ed eseguito due tentativi broadcast separatamente autorizzati, entrambi con `cmd: Failure calling service activity: Failed transaction (2147483646)`. Il secondo tentativo scollegava stdin ma lasciava stdout/stderr collegati al PTY Termux; non ha quindi provato la soluzione completa. La diagnosi più precisa viene da [termux/termux-app issue #5397](https://github.com/termux/termux-app/issues/5397): un maintainer spiega che `am`/`pm` possono fallire se leggono/scrivono il PTY di Termux e funzionare con pipe anonime.

Il successivo comando pipe-backed, autorizzato una sola volta, ha superato il problema Binder/PTY e raggiunto `runSendBroadcast`, ma ActivityManager ha rifiutato il selettore utente predefinito:

```text
Permission Denial: broadcast asks to run as user -2 but is calling from uid u0a1243; this requires android.permission.INTERACT_ACROSS_USERS_FULL or android.permission.INTERACT_ACROSS_USERS
```

Questo è un errore distinto: Termux gira nell'utente Android 0 (UID app `u0a1243`), mentre `am broadcast` senza `--user` chiede di indirizzare l'utente speciale `-2` (current user), operazione per cui Termux non ha privilegi cross-user. Il comando ha raggiunto il parser/handler broadcast, ma non risultano dati di dispatch, receiver o isolated service. La prossima correzione candidata è `--user 0` esplicito, mantenendo la cattura stdout/stderr e stdin scollegato. Il comando corretto è documentato nella PR #140 ma **non è stato eseguito**: l'autorizzazione one-shot precedente è consumata e un nuovo tentativo richiede un nuovo consenso esplicito. Non chiedere né concedere `INTERACT_ACROSS_USERS` o `INTERACT_ACROSS_USERS_FULL`.

La CI repository sulla head precedente #140 `8f23ee2c2c37d6f3a07571c48303043b8f3d91e3` è completed/success: [run #48085017154](https://github.com/FrancescoCognome/termoose/actions/runs/48085017154), inclusi manifest/schema/link/syntax validation, Android bridge contract tests, router regressions e tutti i TAB worker tests. La PR #140 è stata aggiornata documentalmente sulla nuova head `6d0edae7966c0867fff88f8de410adecd2aabbba`; la nuova validazione CI deve ancora essere osservata. La PR resta open/draft/non merged, stacked su #139. Nessun Goose, task, workspace operation, merge, deploy o modifica runtime. `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato.


### Esito successivo probe broadcast Android — PR #140

Dopo aver indirizzato esplicitamente il broadcast all'utente Android 0 (`--user 0`), il comando pipe-backed è stato completato e ha restituito:

```text
Broadcast completed: result=1, data="unauthorized_sender"
```

Questo conferma che ActivityManager ha dispatchato il broadcast ordinato e che il receiver ha risposto. Nel codice corrente il marker viene impostato quando `isTermuxUid(context, getSentFromUid())` fallisce; quindi il controllo del mittente ha respinto la richiesta prima del bind al servizio isolated. Non sono stati restituiti UID/PID del processo isolated e non è dimostrato che il servizio sia stato avviato.

Il controllo corrente richiede: UID positivo, non shell/root, stesso Android user del companion, e mapping `PackageManager.getPackagesForUid(uid)` composto da un solo pacchetto `com.termux`. L'output non espone l'UID visto dal receiver né quale condizione sia fallita; non attribuire ancora la causa a `getSentFromUid()`, a pacchetti con UID condiviso o al confronto user.

Il documento dettagliato è aggiornato sulla [PR #140](https://github.com/FrancescoCognome/termoose/pull/140), commit `05462e64821d221a791fa0f5143dca0882d1d33d`. Il passo successivo è repository-only: aggiungere codici diagnostici finiti e privacy-safe per le singole cause di rifiuto, con test; non indebolire l'autenticazione e non accettare UID shell/root. La nuova autorizzazione one-shot è consumata: nessun altro test sul dispositivo senza un nuovo consenso esplicito. Nessun bind isolated confermato, Goose, task, workspace o gate di esecuzione coinvolto; `GOOSE_EXECUTION_GATE_PASSED = False`.


#### Diagnostica privacy-safe del sender — lavoro repository-only

Sulla PR #140 il receiver è stato aggiornato per distinguere le condizioni di rifiuto tramite codici statici finiti (`sender_uid_unavailable`, `sender_privileged_uid`, `sender_user_mismatch`, `sender_package_lookup_failed`, `sender_uid_unmapped`, `sender_uid_shared`, `sender_package_mismatch`). Non vengono restituiti UID grezzi né nomi/lista dei pacchetti; il controllo resta stretto e non accetta shell/root o UID condivisi. Implementazione commit `16e6eb62df4ab0163038362c04e70ef997b1b981`; test statici estesi commit `03c34373e1cdbd2da034c74687fe598f6f73f03f`; documentazione PR #140 commit `459ee53ba24f695812df0d1bb6c10a80a2555acf`. La CI per la nuova head deve essere verificata prima di una nuova build/installazione APK. Nessun altro comando dispositivo è autorizzato; il test precedente resta one-shot consumato.


#### CI verde e nuovo APK disponibile — PR #140

La compilazione Android della nuova diagnostica è riuscita: [workflow #48088384693](https://github.com/FrancescoCognome/termoose/actions/runs/48088384693), source commit `16e6eb62df4ab0163038362c04e70ef997b1b981`. Artifact `termoose-isolated-bridge-debug-apk`, ID `16180473341`, 809,796 byte, SHA-256 `3da56b809b56ed32f0f42d6e3d6ce9e6c1696e16ac5db9034ff9d31261a1c37f`, scadenza 11 dicembre 2026 15:03:38 UTC. Download: https://github.com/FrancescoCognome/termoose/actions/runs/48088384693 (sezione Artifacts).

Anche la validazione repository [run #48088432562](https://github.com/FrancescoCognome/termoose/actions/runs/48088432562) è completed/success sulla head documentale `459ee53ba24f695812df0d1bb6c10a80a2555acf`: validazione manifest/schema/link/sintassi, contratto Android con tutti i codici di rifiuto, regressioni router e tutti i TAB worker tests superati. L'APK è stato compilato dal commit con la modifica Java; i commit successivi hanno aggiunto soltanto test e documentazione.

Il prossimo intervento dell'utente è limitato a installare questo APK e autorizzare un singolo nuovo broadcast per leggere il codice diagnostico specifico. L'autorizzazione precedente è consumata. Nessun altro comando dispositivo è autorizzato automaticamente. Il servizio isolated non è ancora stato raggiunto e `GOOSE_EXECUTION_GATE_PASSED = False`.


### Aggiornamento bridge Termux RunCommand — PR #142 (8 dicembre)

La PR #142 introduce il percorso APK → servizio ufficiale Termux `RunCommandService`, con script fisso `bash -s`, stdin documentato e capability token casuale one-shot di 30 secondi. Il primo test sul dispositivo ha restituito timeout generico pur avendo verificato i prerequisiti documentati; il logcat filtrato non ha stabilito se Termux abbia avviato Bash.

L'analisi del sorgente upstream esatto Termux `v0.118.3` ha confermato il supporto sia a `RUN_COMMAND_STDIN` sia a `RUN_COMMAND_PENDING_INTENT`. PR #142 è stata quindi estesa con un callback PendingIntent mutabile one-shot e un receiver privato/non esportato che inoltra all'activity exit code, errori interni e stdout/stderr limitati. Questo rende osservabili gli stadi Termux senza affidarsi al solo timeout, ma non costituisce ancora una prova sul dispositivo.

Verifiche repository:
- Repository validation push #1551: success sulla head #142 `569c8b91dd4525c3be5512c9ed800c3e4a1683da`.
- Android debug APK build push #67: success sul commit applicativo #142 `f6f91a6553162018433c0c9542ad6b5acf67abf0`.
- Artifact APK #16184303655, 818,037 byte, SHA-256 `9e8aa45bd5cdcaf54e8cae4f1c14a6c94f38c72948cc8403bf294bd4f4d4e277`, scadenza 11 dicembre 2026 16:02:30 UTC. Download dalla sezione Artifacts: https://github.com/FrancescoCognome/termoose/actions/runs/48100570303.
- Diagnostica dispositivo e compatibilità API sono registrate in [TAB_DEVICE_DIAGNOSTICS_2026-12-08.md](https://github.com/FrancescoCognome/termoose/blob/feat/tab-termux-run-command-bridge-20261208/docs/TAB_DEVICE_DIAGNOSTICS_2026-12-08.md).

Il nuovo APK non è ancora installato né testato sul dispositivo. Il prossimo gate è l'intervento dell'utente per installare l'artifact e autorizzare un singolo nuovo probe. Nessuna invocazione Goose, task dispatch o apertura del gate: `GOOSE_EXECUTION_GATE_PASSED = False`. PR #142 resta draft, open e stacked su #140; non modificare base e non fare merge.
