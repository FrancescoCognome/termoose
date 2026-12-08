# TAB — executor Goose nel profilo Termux principale

**Stato: adapter presente, task execution non abilitata.** Il percorso per il profilo Android principale (UID applicativo 0) è in revisione su PR stacked. `GOOSE_INVOCATION_GATE_PASSED = True` consente soltanto metadata probe e synthetic smoke fissi con grant one-shot; `GOOSE_EXECUTION_GATE_PASSED = False` mantiene bloccati i task remoti. Le PR restano draft e non mergeate.

## Ruolo previsto

Goose resta il braccio operativo di Termoose su Termux e l'esecutore materiale degli audit. Il profilo principale è il candidato operativo perché il bootstrap ufficiale Termux nel profilo Android secondario ID 10 non è risultato disponibile.

Questa scelta di collocazione non costituisce un'autorizzazione a eseguire task remoti. Non è stato dimostrato un confine OS per Goose: nello stesso UID il processo può raggiungere file, configurazioni, credenziali, processi e rete accessibili all'utente Termux. Non descrivere questa modalità come sandboxed.

## Gate e autorizzazioni

L'esecuzione TAB → Goose resta disabilitata finché:

1. `docs/TAB_GOOSE_SECURITY_GATE.md` non viene chiuso con evidenze e review;
2. il supervisore non concede un'autorizzazione one-shot separata, distinta dalla LocalPolicy;
3. l'eventuale accesso a servizi, rete, credenziali o dati non necessari non viene esplicitamente autorizzato.

La LocalPolicy esterna resta un ulteriore vincolo: `allow_goose_execution` è false per default e l'eventuale policy futura deve fissare `expected_android_user_id: 0`. La policy non può sostituire né il gate né l'autorizzazione del supervisore.

## Enforcement presente nel branch V1-AD

- `GOOSE_EXECUTION_GATE_PASSED = False` è un kill switch statico.
- CLI, API di esecuzione e preflight rifiutano prima di accedere al repository, leggere task, creare claim o avviare subprocess.
- Una policy locale permissiva e i flag CLI non possono superare il kill switch.
- Il percorso futuro richiederà anche due conferme one-shot: autorizzazione del supervisore e presa d'atto esplicita del rischio same-UID.
- Il codice non legge né inietta il token router condiviso `KAI_ROUTER_KEY` / `auth.env`.
- Pubblicazione, merge, deployment e modifiche runtime restano separati.

## Limiti

Workspace dedicata, prompt, branch Git, approval modes, timeout e limiti output non impediscono a Goose di accedere a risorse raggiungibili dallo stesso UID. Il process-group cleanup è best-effort, non un limite kernel. La configurazione Goose personale potrebbe contenere credenziali accessibili allo stesso UID: non è stata ispezionata né copiata.

## Stato operativo

- Codice executor: presente nella PR draft #93, ma hard-disabled.
- Test: sintetici; non provano il comportamento live di Goose o Termux.
- Gate d'invocazione: abilitato soltanto per metadata probe e synthetic smoke fissi; gate di task execution: chiuso.
- Autorizzazione supervisore: non concessa.
- Policy/estensioni Goose locali: non lette o modificate.
- Deployment e invocazioni reali: non eseguiti.

## Gate comune per metadata probe e synthetic smoke — 6 dicembre 2026

Il metadata preflight e il synthetic smoke sono invocazioni Goose, anche se non caricano task remoti. Entrambi passano da `require_goose_invocation_gate()`, che richiede autorizzazione one-shot del supervisore, presa d'atto del rischio same-UID e `GOOSE_INVOCATION_GATE_PASSED = True`. Il valore nel repository resta **False**. La CLI metadata richiede `--authorize-metadata-preflight` e `--acknowledge-unconfined-risk`; il synthetic smoke richiede `--authorize-synthetic-smoke` e `--acknowledge-unconfined-risk`. I flag non aprono il gate.

Questo gate è distinto da `GOOSE_EXECUTION_GATE_PASSED = False`, che continua a bloccare l'esecuzione di task. Nessun metadata probe o synthetic smoke viene avviato finché il gate documentale non è superato e il supervisore non ha dato l'autorizzazione separata applicabile. Nessun test Termux è stato eseguito in questa tranche. Il preflight metadata riferito dall'utente il 5 dicembre sulla precedente head #111 `ddbd9ff0249b330544cc1513dc8a79a06184fbf3` ha mostrato versione `1.60.2` e help CLI atteso; la trascrizione non riporta un exit code numerico. È evidenza storica limitata a quei due probe, non autorizzazione per nuove invocazioni.


## Stato live aggiornato — 7 dicembre 2026

Il codice e i test della linea Goose sono nella PR [#122](https://github.com/FrancescoCognome/termoose/pull/122), head `074dba66064cbbd24b8de35ff73ec03eef226216`, draft e non merged. CI push #47718303497 e pull_request #47718307628: success. La PR conserva `GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False`. Nessun task TAB è stato eseguito. L'invocazione sintetica sul dispositivo resta evidenza storica limitata al commit #120 testato, non prova isolamento OS né autorizzazione per ulteriori invocazioni.


### Evidenza storica metadata-only CLI preflight su Termux — 5 dicembre 2026

La PR documentale #113 registra che il supervisore eseguì il preflight nel clone separato `~/termoose-termux-review-103-20261203`, sul commit #111 `ddbd9ff0249b330544cc1513dc8a79a06184fbf3`, usando il binario ufficiale Goose v1.60.2 hash-pinned in staging. Output osservato: `--version` restituì `1.60.2` senza prefisso; `run --help` restituì la guida CLI attesa. La trascrizione non riporta il valore numerico di `$?`, quindi non si dichiara un exit code.

La prova era limitata ai due comandi informativi: nessun task, provider, prompt, fetch remoto o test d'inferenza; nessuna modifica a runtime o configurazione Termux. Il comando avvia comunque il binario Goose: è un'invocazione metadata-only, non una verifica puramente statica. Questa evidenza storica non apre il gate corrente, non autorizza nuove invocazioni e non dimostra isolamento OS.


## Stato live finale — 7 dicembre 2026

PR [#122](https://github.com/FrancescoCognome/termoose/pull/122), head `ff6dafb4338504d9dd1dd1fa4eeca1e08ed67773`, draft/open/mergeable, base immediata #117. Compare base #117 → head: 38 ahead / 0 behind. CI sulla head esatta: push [#47718773735](https://github.com/FrancescoCognome/termoose/actions/runs/47718773735) e pull_request [#47718780410](https://github.com/FrancescoCognome/termoose/actions/runs/47718780410), entrambe success; validator 227 file (71 Python, 8 shell), router 102/102, TAB worker 217/217.

La catena upstream resta bloccata dalla divergenza #93 rispetto alla head corrente #91 (60 ahead / 12 behind) e presenta conflitti a tre vie in quattro file. Compare diretto `main` → head #122: 876 ahead / 11 behind, diverged. #122 non è una PR autonoma verso `main`; nessun merge è stato eseguito. Le PR #112, #113, #115, #116, #118, #119, #120 e #121 sono chiuse senza merge dopo il consolidamento dei contenuti applicabili; #117 resta aperta/draft come base della #122.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. Nessuna invocazione Goose, task remoto, deployment o modifica runtime Termux/Android è stata eseguita.


---

## Stato live aggiornato — 7 dicembre 2026

La catena TAB Goose è stata riallineata con merge commit non-forzati: #91 → #93 → #94 → #95 → #96 → #97–#106 → #111 → #114 → #117 → #122. Le PR della catena restano open/draft/non-merged; nessuna è stata retargettata su `main`.

La PR [#122](https://github.com/FrancescoCognome/termoose/pull/122) usa come base la head #117 `9c9c1f52ab4ad3c3cfee526d4836030233d6c983`. La head aggiornata #122 è `cf3f2bc794d471d50e09bd566fe666662abca14b`; compare base → head 44 ahead / 0 behind. CI sulla head esatta:
- push [#47785672926](https://github.com/FrancescoCognome/termoose/actions/runs/47785672926): success;
- pull_request [#47785682648](https://github.com/FrancescoCognome/termoose/actions/runs/47785682648): success.
- Repository validator: 227 file tracciati, 71 Python, 8 shell; router regression superata; TAB worker **222/222 test superati**.

L'integrazione conserva polling bounded foreground read-only (#91), recovery claim read-only (#106), profilo temporaneo e harness sintetico (#111/#114), gate d'invocazione (#115), diagnostica bounded e correzioni endpoint/CA-TLS (#117 e contenuti consolidati in #122). Il workaround keyring della #118 resta escluso perché inefficace sul dispositivo.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. I flag CLI e la LocalPolicy non possono aprirli. Nessuna invocazione Goose, metadata preflight, synthetic smoke, task remoto, deployment o modifica runtime Termux/Android è stata eseguita nel riallineamento. La CI verde non equivale a review o autorizzazione.


## Decisione D-025 — early alpha su Termux principale (7 dicembre 2026)

Il target operativo è il Termux principale, con rischio same-UID accettato consapevolmente ma senza dichiarare sandbox o isolamento OS. Non si perseguono VM, PRoot, Nix-on-Droid, FluxLinux, profili Android alternativi o runner remoti. D-024 resta sospesa per il blocco del bootstrap Termux nel profilo secondario.

Questa decisione non apre `GOOSE_INVOCATION_GATE_PASSED` né `GOOSE_EXECUTION_GATE_PASSED`: entrambi restano False. L'autorizzazione del 3 dicembre era limitata al task sintetico `TAB-20261203-001`; il preflight si fermò prima dell'avvio Goose e il task rimase claimed senza receipt di esecuzione. Prima di ogni nuovo tentativo è necessaria l'ispezione read-only del claim e una nuova autorizzazione one-shot. Nessun task reale, polling esecutivo o pubblicazione è autorizzato da quella prova.


## Aggiornamento — gate d'invocazione limitato (7 dicembre 2026)

`GOOSE_INVOCATION_GATE_PASSED = True` è abilitato soltanto per metadata preflight (`--version`, `run --help`) e per `goose_synthetic_smoke`, che invia un prompt fisso a un responder loopback temporaneo. I comandi richiedono flag one-shot espliciti; il binario deve essere quello staged v1.60.2 con hash verificato.

`GOOSE_EXECUTION_GATE_PASSED = False` resta invariato. Il comando `execute TASK_ID` continua a essere bloccato prima dell'accesso Git e dell'avvio di subprocess; nessun task remoto, claim, polling esecutivo o pubblicazione è abilitato da questa modifica.

La PR abilita il percorso per una prova futura, ma non autorizza né esegue metadata preflight o synthetic smoke sul dispositivo. Il rischio same-UID e l'assenza di isolamento OS restano espliciti. Una nuova autorizzazione one-shot sarà richiesta prima di qualsiasi invocazione reale da Termux.


## Evidenza live aggiornata — synthetic smoke su Termux (7 dicembre 2026)

La PR #125 ha aperto il gate d'invocazione in modo limitato; il gate di esecuzione task è rimasto chiuso. Dopo il controllo del binario staged Goose v1.60.2 (SHA-256 corrispondente al pin) e del bundle CA Termux, il supervisore ha autorizzato una sola esecuzione del comando synthetic smoke sulla head `f037124555822b59598aed84946e3d575c47e35b`.

Esito restituito: `passed`, exit code 0, versione Goose `1.60.2`, 595 ms, una richiesta al responder OpenAI-compatible loopback e marker atteso `TERMoose synthetic smoke passed.`. Il risultato dichiara `task_fetched_or_executed: false` e `execution_gate_opened: false`.

Questa evidenza aggiorna le precedenti note storiche che descrivevano il test come non eseguito. Conferma soltanto il funzionamento della specifica invocazione sintetica e dello scambio loopback. Non dimostra sandbox o isolamento OS e non autorizza ulteriori invocazioni. `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato; task reali, polling esecutivo, recovery mutativo, cleanup, takeover, pubblicazione e deployment restano non autorizzati.

Output completo: [TAB_GOOSE_SYNTHETIC_SMOKE_EVIDENCE_2026-12-07.md](TAB_GOOSE_SYNTHETIC_SMOKE_EVIDENCE_2026-12-07.md).


## Integrazione trusted del provider e MCP workspace — PR #129 (7 dicembre 2026)

La PR #129 aggiunge un launcher in-process al RouterApplication. Il launcher verifica prima il gate statico e l'autorizzazione one-shot, quindi legge la credenziale tramite lo stesso provider già usato dal router per autenticare le richieste HTTP. Passa il valore in memoria a execute_task_once; TAB non legge file segreti né variabili d'ambiente per recuperarlo. Il provider upstream è il router stesso su 127.0.0.1, modello fisso kai-router.

L'executor avvia un broker temporaneo che conserva la credenziale upstream e fornisce a Goose soltanto TAB_PROVIDER_SESSION_TOKEN. Nel profilo temporaneo viene scritto un JSON provider senza segreti e viene abilitata soltanto l'estensione MCP STDIO tab_workspace, con i cinque strumenti filesystem e available_tools esplicito. La configurazione MCP è derivata da LocalPolicy e dallo scope task; Developer e le altre estensioni di piattaforma restano disabilitate.

Questa è un'integrazione di codice e test, non una prova live: GOOSE_EXECUTION_GATE_PASSED resta False; il launcher non è invocabile finché il gate e l'autorizzazione one-shot non sono separatamente superati. Non sono stati avviati router/Goose né modificati Termux o Android. Il processo resta same-UID, non è una sandbox OS. Il token sessione è accessibile ai processi locali same-UID; il rilascio dei riferimenti Python non garantisce zeroizzazione sicura della memoria.


## Aggiornamento operativo — provider-backed smoke, 8 dicembre 2026

Il successivo smoke provider-backed sulla head PR #136 è passato con una sola completion e exit code 0; il dettaglio e l'hash di output sono registrati in [TAB_GOOSE_SECURITY_GATE.md](TAB_GOOSE_SECURITY_GATE.md) e nella diagnosi [PR #136](https://github.com/FrancescoCognome/termoose/pull/136). L'autorizzazione one-shot è consumata. La prova non ha letto né eseguito task remoti e non ha aperto il gate di task execution. `GOOSE_EXECUTION_GATE_PASSED = False` resta chiuso; l'uso automatico di Goose per task reali non è autorizzato.
