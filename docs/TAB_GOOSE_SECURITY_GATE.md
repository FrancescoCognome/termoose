# TAB — Goose execution security gate

**Stato: APERTO.** L'executor Goose V1-AD e le successive correzioni di invocazione, endpoint e CA/TLS sono consolidate nella PR draft #122, stacked sulla #117. Il gate resta hard-disabled; nessuna invocazione automatica da TAB è autorizzata.

## Ambito

Questo gate riguarda esclusivamente l'invocazione automatica di Goose da parte di TAB su task remoti o contenuti repository. L'uso manuale di Goose avviato direttamente dall'utente è distinto e non costituisce autorizzazione per TAB.

## Rischio tecnico noto

Nel profilo Termux principale Goose opera con i permessi del processo e dello stesso Android UID. Non è stato dimostrato un confine OS che limiti filesystem, processi e rete alla workspace TAB. Di conseguenza Goose potrebbe raggiungere file, configurazioni, credenziali, processi e servizi accessibili allo stesso UID.

Prompt, cwd, branch Git, LocalPolicy, approval modes Goose, directory dedicata e PRoot non sono una sandbox. Timeout, limiti output e terminazione process-group best-effort sono controlli applicativi, non confinamento kernel.

**Accettazione informata ricevuta il 3 dicembre 2026:** il supervisore accetta esplicitamente il rischio same-UID, in assenza di sandbox, limitatamente a un eventuale **test sintetico controllato** di TAB. L'accettazione tiene conto degli asset potenzialmente esposti descritti sotto. **Non** autorizza task reali, uso automatico continuativo, apertura del kill switch, esecuzione Goose, chiusura del gate, accesso a segreti o modifiche/deployment sul dispositivo. Prima del test restano necessari il completamento delle verifiche e dei test avversariali previsti, un dry-run senza task code e una distinta autorizzazione one-shot del supervisore. La precedente nota V1-AD che descriveva il rischio come già accettato è superseduta; questa è la prima accettazione esplicita e circoscritta registrata.

## Inventario degli asset potenzialmente esposti (evidenze storiche al 3 dicembre 2026)

Questa sezione rende concreto il rischio same-UID usando soltanto percorsi, metadati e inventari già documentati. **Non sono stati letti i contenuti di configurazioni, sessioni, log o segreti** e non si assume che i dati siano rimasti invariati dopo la data di osservazione.

| Asset / evidenza | Stato documentato | Implicazione se Goose gira con lo stesso UID |
|---|---|---|
| Configurazione Goose predefinita: `$HOME/.config/goose/config.yaml` | Percorso riportato da `goose info` il 28 novembre | Potenzialmente leggibile dal processo; può contenere impostazioni/provider non destinati ai task remoti. |
| Profilo Kai: `$HOME/goose-xdg/goose/config.yaml` e `custom_providers/kai_router.json` | Percorsi e file inventariati il 28 novembre; il wrapper `kai` imposta `XDG_CONFIG_HOME=$HOME/goose-xdg` | Configurazione e provider sono nello stesso spazio utente; non sono un confine di sicurezza. |
| `$HOME/goose-xdg/goose/secrets.yaml` | Presenza e dimensione (154 byte) osservate il 28 novembre; contenuto non letto | Asset sensibile potenzialmente accessibile allo stesso UID. Non leggerlo, copiarlo, stamparlo o inserirlo nel repository per completare il gate. |
| Sessioni e log Goose | Directory `$HOME/.local/share/goose/sessions` e `$HOME/.local/state/goose/logs` riportate da `goose info` il 28 novembre | Possono contenere cronologia, prompt, output o dati operativi; il loro contenuto non è stato ispezionato. |
| Estensioni Goose | Inventario read-only del 28 novembre: `developer enabled=true`, `autovisualiser enabled=true` | L'estensione `developer` rende particolarmente rilevante il rischio di accesso tramite strumenti. L'inventario è storico: lo stato attuale non è stato ricontrollato e non va dato per scontato. |
| Checkout Termoose, home Termux e policy locale | Checkout sotto `$HOME/termoose`; LocalPolicy in `~/.config/termoose/tab-policy.json` (mode 600, directory 700, evidenza locale precedente) | I permessi Unix 600/700 limitano altri UID, non un processo ostile che opera con lo stesso UID proprietario. |
| Workspace e stato TAB | Workspace sotto `$HOME/termoose/.git/tab-workspaces/`; stato e report sotto `$HOME/termoose/.git/tab-state/` e `tab-reports/` | I percorsi dedicati organizzano i dati ma non impediscono a un processo dello stesso UID di tentare accessi fuori workspace. |

### Cosa è accertato e cosa no

- È accertata la co-localizzazione storica, sotto la stessa home Termux, di checkout, policy, profili Goose e percorsi per sessioni/log.
- È accertata la presenza storica del file `secrets.yaml`, ma **non** il tipo o il valore dei segreti contenuti.
- È accertato che `developer` risultava abilitata il 28 novembre; non è accertato che l'inventario sia ancora identico oggi.
- Non è stato dimostrato che Goose possa leggere ogni singolo file: permessi specifici, processi e stato runtime andrebbero verificati con prove controllate. Il punto del gate è che non esiste un confine OS documentato che garantisca la negazione di tali accessi.
- Non è stata dimostrata né testata una capacità di accesso di Goose a rish/Shevery o ad altri servizi Android; non va presunta.
- Nessun contenuto sensibile è stato acquisito per questa analisi e nessun test runtime di accesso agli asset, isolamento filesystem/processi o rete è stato eseguito. Il successivo probe CLI del 3 dicembre, registrato sotto, ha verificato soltanto il rifiuto fail-closed del kill switch e non ha eseguito Goose.

**Valutazione:** il rischio residuo non è astratto: almeno configurazioni Goose, un file di segreti, sessioni/log e la policy locale si trovano in percorsi associati allo stesso account Termux. Le modalità di accesso effettive non sono state testate, ma i permessi di file e directory non costituiscono isolamento contro un processo con lo stesso UID. L'eventuale accettazione del rischio deve quindi essere consapevole di questi asset concreti, non formulata come accettazione di una sandbox.

### Revisione statica dell'adapter V1-AD

La lettura del sorgente `coordination/worker/goose_executor.py` sul branch base della PR #94 conferma i seguenti punti:

- Il kill switch `GOOSE_EXECUTION_GATE_PASSED = False` è controllato da `require_goose_execution_gate()`, chiamato prima del preflight e prima della creazione del subprocess. Con il valore corrente, il codice rifiuta l'invocazione; questo audit non ha chiamato `execute` né `preflight`.
- Se il gate venisse aperto in futuro, l'ambiente del processo Goose imposterebbe esplicitamente `HOME` alla home Termux completa e `XDG_CONFIG_HOME` a `$HOME/.config`. Non crea una home vuota o un profilo isolato: la configurazione Goose personale rimane nel percorso di ricerca del processo.
- Il processo riceverebbe `PATH=$PREFIX/bin:/system/bin` e lavorerebbe con `cwd` impostata sulla workspace. La working directory e il prompt che vieta di uscire dalla workspace sono istruzioni/controlli applicativi, non restrizioni filesystem.
- Il codice usa `shell=False`, ma ciò evita soltanto l'intermediazione di una shell per il subprocess avviato dall'adapter; non confina gli strumenti che Goose stesso può utilizzare.
- Il controllo dell'Android user ID verifica che il processo sia nel profilo primario (user 0); non cambia UID e non assegna un'identità Unix distinta a Goose.
- Il sorgente dichiara espressamente che timeout e terminazione del process group sono best-effort e che l'accesso di rete non è isolato.

**Esito della review statica:** il codice implementa un kill switch e limiti applicativi utili, ma non implementa un confine kernel per filesystem, processi o rete. In particolare, passare la home completa come `HOME` e `XDG_CONFIG_HOME` rende improprio descrivere il processo come confinato alla sola workspace. Il prompt non può correggere questo limite.

Questa è una review del sorgente, non una prova runtime o avversariale. Non dimostra che ogni asset elencato sia effettivamente leggibile; dimostra che l'adapter non fornisce un meccanismo OS che ne garantisca l'inaccessibilità.

## Condizioni per chiudere il gate

Prima di qualsiasi invocazione TAB → Goose devono essere documentate e verificate tutte le condizioni applicabili:

1. **Identità e configurazione:** versione/percorso CLI e lista delle estensioni abilitate, tramite ispezione read-only e minimizzata. Non acquisire né condividere valori di configurazione o segreti.
2. **Confine o rischio residuo:** dimostrare con test avversariali un confine OS effettivo su filesystem, processi e rete; oppure ottenere una decisione esplicita, informata e separata del supervisore che accetti il rischio same-UID dopo aver esaminato gli asset esposti. La seconda opzione non può essere descritta come sandbox.
3. **Segreti:** TAB non deve leggere, copiare, stampare o iniettare token general-purpose. L'executor non legge più `KAI_ROUTER_KEY` né `auth.env`. La configurazione Goose personale resta potenzialmente accessibile allo stesso UID: questo rischio deve essere trattato prima dell'uso.
4. **Processi e risorse:** verificare timeout, limiti output/turni, terminazione dei discendenti, comportamento su crash e stato incerto. Le misure best-effort devono essere dichiarate come tali.
5. **Task non attendibili:** testare prompt injection, scope escape, path traversal, symlink, tentativi di accesso a HOME/configurazioni e richieste di rete. La policy locale non deve essere modificabile dal task.
6. **Prova sintetica:** prima un dry-run senza task code, poi un test sintetico autorizzato in ambiente concordato; nessun task reale durante il gate.
7. **Autorizzazione separata:** dopo la chiusura documentata del gate, richiedere un'autorizzazione one-shot del supervisore distinta dalla LocalPolicy. L'autorizzazione alla pubblicazione resta separata.
8. **Deployment:** qualunque modifica a Termux/Android, configurazione Goose, servizi o policy locali richiede un'autorizzazione di deployment separata, backup e rollback.

## TODO — hardening dopo l'automazione dello sviluppo

- [ ] **Post-automazione:** valutare e implementare un confine di sicurezza più forte per l'executor Goose, con isolamento effettivo di filesystem, processi e rete rispetto alla home/profilo personale Termux.
- [ ] Confrontare le opzioni tecniche praticabili nell'ambiente Termux/Android e documentare limiti, compatibilità e costi operativi prima di scegliere un'implementazione.
- [ ] Aggiungere test avversariali e verifiche ripetibili per dimostrare che configurazioni, segreti, sessioni, log, policy e servizi non autorizzati non siano raggiungibili dal task.
- [ ] Mantenere il requisito di autorizzazione one-shot e la separazione tra esecuzione, pubblicazione e deployment.

**Priorità deliberata:** questo hardening è rinviato fino a quando il flusso di sviluppo TAB non sarà automatizzato. Il rinvio è una scelta di sequenziamento, non una dichiarazione che l'attuale esecuzione sia isolata o sicura. Fino a nuova decisione, l'uso same-UID resta accettato soltanto per l'eventuale test sintetico controllato sopra descritto; non per task reali.

### Test automatizzati supplementari (3 dicembre 2026)

La GitHub Actions run [#795](https://github.com/FrancescoCognome/termoose/actions/runs/47076722459) è **completed / success** sulla head esatta `6cefefa5f283826f0ecc3f48861802b20e4249f8`. La suite TAB ha eseguito 163 test; router 102/102. Sono stati aggiunti test con un eseguibile sintetico temporaneo (non Goose) per verificare:

- rifiuto della workspace se è un symlink o si trova fuori da HOME;
- ambiente del subprocess costruito da allowlist, senza ereditare variabili arbitrarie e senza accettare un `TMPDIR` esterno;
- enforcement del limite di output e del timeout, con terminazione del processo sintetico.

Questi test esercitano i controlli applicativi e il comportamento del process group in CI. **Non** invocano Goose, non eseguono task remoti, non accedono alla configurazione/segreti personali, non verificano l'isolamento di rete e non dimostrano un confine kernel. Restano quindi aperti i test avversariali end-to-end elencati nelle condizioni del gate e la successiva prova sintetica sul dispositivo, che richiederà autorizzazione one-shot separata.

La run #814 [47117940603](https://github.com/FrancescoCognome/termoose/actions/runs/47117940603) (push) e la run #815 [47117954092](https://github.com/FrancescoCognome/termoose/actions/runs/47117954092) (pull_request) hanno superato la CI sulla head codice/test `8540c2fc6959cae6d93d62e5ed7fc96d6d44f0d5`: validator 222/66/8, router 102/102 e TAB 164/164. È stato aggiunto anche il rifiuto del `HOME` simbolico prima di `resolve()`, verificato da un test sintetico. Le run precedenti #810/#811 e #812 hanno fallito su problemi del nuovo test e sono state corrette prima delle run verdi. Nessuna di queste prove invoca Goose o dimostra isolamento kernel. La head codice/test successiva `ff56baf9d958108a0fbcba2f916655ed351702d1` aggiunge inoltre un test che esclude dal prompt i grant di esecuzione/pubblicazione, il percorso Goose e la policy forniti dal task remoto; CI #823/#824 success, TAB 165/165.

## Enforcement nel codice

- `GOOSE_EXECUTION_GATE_PASSED = False` è un kill switch statico nel modulo executor.
- CLI, API Python e preflight rifiutano l'invocazione prima di leggere la policy, accedere al repository, fare claim o avviare subprocess.
- LocalPolicy con `allow_goose_execution: true` non può aprire il gate.
- Anche dopo un futuro gate pass, il percorso richiederà flag espliciti one-shot per autorizzazione del supervisore e presa d'atto del rischio same-UID, oltre al grant locale.
- Il task remoto non può fornire né ampliare questi grant.
- La pubblicazione richiede un grant e un comando separati; resta limitata a branch e draft PR.

Il valore statico del gate può cambiare soltanto in una modifica successiva, dopo le evidenze richieste e una review dedicata. Non deve essere commutabile tramite environment variable, file task o policy remota.

## Stato verificato al 3 dicembre 2026

- [x] Il rischio same-UID e l'assenza di sandbox sono documentati.
- [x] Il codice TAB è stato modificato per rifiutare l'esecuzione prima di ogni accesso remoto quando il gate è chiuso.
- [x] L'executor non legge né inietta più il token router condiviso.
- [x] Versione e percorso CLI verificati read-only; inventario nomi/flag estensioni già acquisito il 28 novembre 2026 (autovisualiser e developer entrambe abilitate). Versione 1.6.0 e help riconfermati il 3 dicembre; l'inventario estensioni resta datato e non prova modifiche successive.
- [x] Accettazione informata del rischio same-UID ricevuta il 3 dicembre 2026, limitata a un eventuale test sintetico controllato; nessun confine OS è stato dimostrato.
- [ ] Test avversariali e prova sintetica indipendente completati.
- [ ] Gate formalmente chiuso con evidenze.
- [ ] Autorizzazione one-shot separata del supervisore.
- [ ] Autorizzazione separata per eventuale deployment Termux.


### Probe CLI del kill switch su Termux (3 dicembre 2026)

Il supervisore ha eseguito nel checkout Termux il comando `orchestrator_cli execute` per il task già preparato `TAB-20261203-001`, senza flag di autorizzazione e senza richiedere l'esecuzione del task. Output osservato:

```text
TAB ERROR: TAB Goose security gate is not passed; Goose invocation is hard-disabled
Codice di uscita: 2
OK: kill switch verificato.
```

**Esito: [CONFERMATO - TEST]** il CLI ha rifiutato l'operazione con il codice previsto dal probe. Il gate statico è rimasto chiuso; Goose non è stato invocato, il task non è stato eseguito e non è stata effettuata alcuna pubblicazione o modifica runtime. In base all'ordine di enforcement verificato nel codice, il rifiuto avviene prima del caricamento della LocalPolicy, dell'accesso al repository/inbox, del preflight Goose e della creazione di subprocess.

Questo probe verifica esclusivamente il percorso negativo del kill switch. **Non** è il dry-run richiesto per un futuro test sintetico, non verifica l'isolamento OS o la rete, non chiude il gate e non costituisce autorizzazione one-shot. Il task `TAB-20261203-001` resta claimed e non eseguito; non ricrearlo, non riprepararlo e non ritentare `execute`.

**Conclusione:** TAB resta Git-only. Nessun task remoto viene eseguito da Goose, nessun segreto viene letto e nessuna modifica runtime è autorizzata o effettuata.

## Limite dell'output nel preflight CLI — 3 dicembre 2026

La review ha rilevato che il precedente `_probe()` usava `subprocess.run(capture_output=True)` e verificava il limite di 64 KiB soltanto dopo il completamento del processo. Il controllo limitava l'output accettato, ma non la memoria consumata durante la cattura.

La correzione legge stdout e stderr combinati in streaming, interrompe il process group appena il totale supera 64 KiB e applica il timeout durante l'intera lettura. Il test usa un eseguibile sintetico che supera il limite scrivendo su stderr; non invoca Goose né accede al profilo reale.

Questo hardening riguarda esclusivamente il preflight e non cambia il gate statico: `GOOSE_EXECUTION_GATE_PASSED` resta `False`. Non dimostra isolamento OS, protezione dei file di configurazione o isolamento della rete.


## Discendenti del preflight CLI — 3 dicembre 2026

Una review successiva ha individuato un caso limite: il processo CLI padre può terminare lasciando un discendente con la pipe stdout ancora aperta. In tale situazione il preflight scade durante la lettura, ma il solo controllo `process.poll()` non rileva più il padre come attivo e può lasciare il discendente in esecuzione.

La correzione termina il process group/sessione per ogni preflight incompleto, anche quando il processo padre risulta già terminato. Un test sintetico avvia un discendente che mantiene aperta la pipe e tenta di scrivere un marker dopo il timeout; il marker deve restare assente. Il test non invoca Goose installato.

La terminazione del process group resta best-effort e non equivale a isolamento kernel; il gate Goose resta chiuso.


## Dry-run CLI del kill switch in clone separato — 3 dicembre 2026

Il supervisore ha eseguito il probe in `~/termoose-probe-descendant-20261203`, branch `fix/goose-probe-descendant-cleanup-20261203`, HEAD `03d889942fe3b2ed9832c6393ae7b27d28fa79de`. La verifica statica ha trovato `GOOSE_EXECUTION_GATE_PASSED = False`.

La CLI è stata invocata con l'ID fittizio `TAB-20990101-999` e ha restituito:

```text
TAB ERROR: TAB Goose security gate is not passed; Goose invocation is hard-disabled
Codice di uscita: 2
PASS: gate chiuso; nessun task, accesso Git o processo Goose avviato.
```

**Esito: PASS.** Il controllo ha confermato il rifiuto fail-closed prima del caricamento della LocalPolicy, dell'accesso al repository/inbox, del preflight e della creazione di subprocess. Il task storico è stato usato soltanto come valore di riferimento CLI; non è stato letto né eseguito. L'ID passato a `execute` era fittizio. Nessun remote è stato contattato e Goose non è stato avviato.

Questo è un probe del percorso negativo del kill switch, eseguito in un clone separato. Non è la prova sintetica Goose, non verifica l'isolamento filesystem/processi/rete, non chiude il gate e non costituisce autorizzazione one-shot. Il task `TAB-20261203-001` resta claimed e non eseguito; non ricrearlo, non riprepararlo e non ritentare execute.

`GOOSE_EXECUTION_GATE_PASSED = False` resta invariato. TAB resta Git-only.


## Provenienza storica del binario Goose su Termux — 3 dicembre 2026

La cronologia utente ricostruita in `docs/GOOSE_TERMUX_EXECUTOR_ARCHITECTURE.md` mostra che il binario AI dinamico AArch64 con versione `1.6.0` deriva con elevata plausibilità dall'asset community non ufficiale di shawn111 (`goose-termux-aarch64.tar.bz2`). La stessa cronologia distingue quel file dalla precedente CLI statica `1.56.0` in `~/.local/bin`.

Il path attuale `$PREFIX/bin/goose` è anche dichiarato dal pacchetto Termux `goose` (Pressly, installato `3.29.0-1`). Il mismatch MD5 riportato da `dpkg -V` è coerente con la sostituzione manuale del payload del pacchetto con il binario community. `dpkg -S` identifica il proprietario registrato del path, non l'origine dei byte attuali.

Non è conservato un hash dell'asset scaricato e non è stata effettuata una verifica crittografica del file corrente contro il rilascio: la chain of custody resta incompleta. Le fonti pubbliche classificano l'asset come non ufficiale e riportano che il suo autore aveva smesso di seguire il progetto all'inizio del 2026 ([Termux #25820](https://github.com/termux/termux-packages/issues/25820)); upstream non aveva previsto un target Android ufficiale nella pipeline release al 14 maggio 2026 ([Goose #6592](https://github.com/aaif-goose/goose/issues/6592)).

**Conseguenza:** non invocare il binario attuale per il test sintetico né per task TAB. Non aggiornare, reinstallare o sostituire il pacchetto/file: il path è condiviso con Pressly Goose e un upgrade potrebbe sovrascriverlo. Il kill switch resta chiuso. La verifica non ha eseguito comandi sul dispositivo e non ha modificato il runtime.


### Verifica SHA-256 dell'archivio conservato — esito riferito dall'utente (3 dicembre 2026)

L'utente ha eseguito un confronto read-only tra SHA-256 del binario corrente `$PREFIX/bin/goose` e SHA-256 del membro `goose` estratto in streaming dall'archivio locale originale `~/goose-termux.tar.bz2`. **I due digest coincidono.**

Questo chiude la discrepanza di provenienza a livello di identità dei byte rispetto all'archivio conservato: il binario installato è identico al payload Goose contenuto in quell'archivio. Non prova però che l'archivio o la release community siano firmati/autentici, sicuri, aggiornati o mantenuti; non è una verifica contro un hash pubblicato o una firma upstream.

La provenienza non è più classificata come ignota: è confermata rispetto all'archivio locale storico, che la cronologia collega al rilascio community non ufficiale di shawn111. Restano valide le cautele sul binario non ufficiale e datato e sulla collisione di path con il pacchetto Pressly. Nessuna invocazione Goose, modifica o installazione è stata eseguita durante il confronto.

**Il risultato non apre il gate TAB.** I test avversariali runtime su HOME/config e rete e la prova sintetica indipendente restano incompleti; non usare il task storico e non eseguire Goose prima del completamento dei gate e dell'autorizzazione one-shot prevista.


## Symlink simbolico dangling nella directory XDG config — 3 dicembre 2026

La review statica ha rilevato che il controllo precedente usava `Path.exists()` prima di `lstat()`. Per un link simbolico dangling, `exists()` restituisce `False`: il controllo saltava quindi la verifica del tipo del percorso e consentiva al preflight di proseguire verso i probe CLI. Non è stato dimostrato un accesso esterno riuscito; è una lacuna concreta nel controllo fail-closed della directory di configurazione.

La correzione usa direttamente `lstat()`: una directory assente resta ammessa, mentre qualsiasi oggetto presente che non sia una directory reale, user-owned e non simbolica viene rifiutato. Il test aggiunto crea un symlink dangling sintetico e verifica che il preflight fallisca prima di invocare il probe. Nessun file Goose personale o segreto viene letto.

Il kill switch statico resta `GOOSE_EXECUTION_GATE_PASSED = False`. Questo test repository-side non invoca Goose e non chiude il gate.


## Symlink nei percorsi Goose annidati (3 dicembre 2026)

Il controllo XDG ora valida anche `$HOME/.config/goose` e, se presente, `$HOME/.config/goose/config.yaml`. La sola validazione di `$HOME/.config` non era sufficiente: la directory Goose o il file di configurazione potevano essere link simbolici pur con la radice XDG reale. I percorsi annidati devono essere una directory reale posseduta dall'utente e un file regolare posseduto dall'utente, non scrivibile da gruppo/altri. L'assenza del percorso resta consentita. I test sintetici verificano rifiuto prima dei probe CLI per symlink della directory e del file.

Il gate Goose resta chiuso; nessun file di configurazione personale viene letto o stampato e nessuna invocazione Goose è effettuata.


## Errore di lettura dell'output durante l'esecuzione Goose (3 dicembre 2026)

La raccolta stdout/stderr di `execute_goose()` non deve confondere un errore `os.read()` con EOF. In precedenza l'errore veniva convertito in un buffer vuoto: il descriptor veniva deregistrato e il processo poteva terminare con una receipt apparentemente completa pur avendo output non acquisito. La correzione fa fallire l'esecuzione in modo esplicito, termina il process group e non restituisce una receipt di successo. Anche gli errori di registrazione/selector sono trattati come errore di raccolta. Un test sintetico inietta un errore di lettura e verifica che il discendente venga terminato.

Questo test esercita solo il processo sintetico: il kill switch reale resta chiuso e nessun Goose installato viene invocato.


## Percorso del binario Goose vincolato al Termux PREFIX — 4 dicembre 2026

La review ha rilevato che il controllo precedente verificava soltanto che il binario risolto si trovasse in una directory chiamata `bin`. Non confrontava il percorso con `$PREFIX/bin` effettivo e risolveva il file prima di controllare se fosse un symlink. Di conseguenza, anche una CLI alternativa in `$HOME/.local/bin/goose` poteva superare il controllo, pur non essendo il binario previsto dal profilo Termux; un symlink poteva inoltre nascondere la destinazione effettiva.

La correzione vincola il percorso al `PREFIX` assoluto fornito dall'ambiente Termux, richiede `PREFIX` e `PREFIX/bin` come directory reali, user-owned e non scrivibili da gruppo/altri, e richiede il file eseguibile come file regolare, user-owned, non symlink e non scrivibile da gruppo/altri. I test sintetici verificano il rifiuto di una CLI in `~/.local/bin` e di un symlink dentro `$PREFIX/bin`, entrambi prima di qualsiasi probe.

Questo controllo evita la selezione accidentale di una CLI diversa; non autentica la provenienza del binario né dimostra che il payload sia sicuro. Il binario community attuale resta non ufficiale e il kill switch resta chiuso.


### Suite completa di regressione su Termux PR #104 (4 dicembre 2026)

La suite `tests/coordination` è stata eseguita nel clone separato della branch PR #104: 179 test in 51.374 secondi, `OK (skipped=1)`. Lo skip riguarda esclusivamente la creazione di hard link non disponibile sulla piattaforma; non sono stati riportati failure o errori.

La suite verifica anche il vincolo del binario al vero `$PREFIX/bin`. Non è stata invocata la CLI Goose installata e non è stato eseguito alcun task. Questa verifica non è un test avversariale runtime, non prova isolamento filesystem/processi/rete e non chiude il gate. `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato.



## Directory permissions lungo il percorso della configurazione Goose (4 dicembre 2026)

La review ha rilevato che i controlli anti-symlink verificavano tipo e proprietario di `$HOME`, `$HOME/.config` e `$HOME/.config/goose`, ma non impedivano la scrittura da gruppo/altri sulle directory. Un processo con quei permessi avrebbe potuto sostituire un componente del percorso o il file di configurazione dopo il controllo iniziale. Il preflight ora rifiuta directory di questi tre livelli scrivibili da gruppo o altri; i test sintetici coprono ciascun livello e verificano il rifiuto prima dei probe CLI.

Questa modifica riduce il rischio di sostituzione tramite directory condivise, ma non elimina ogni race TOCTOU e non crea un confine contro processi con lo stesso UID. Il kill switch resta chiuso; nessun Goose installato viene invocato.



## Profilo Goose temporaneo per preflight e smoke test — 5 dicembre 2026

La tranche `feat/tab-goose-isolated-profile-20261205` introduce un profilo usa-e-getta per i probe CLI e per l'eventuale smoke test sintetico:

- Crea una directory temporanea privata sotto la HOME Termux validata e la usa come `GOOSE_PATH_ROOT`; `HOME`, XDG config/data/cache/state/runtime e `TMPDIR` puntano tutti a sottodirectory temporanee.
- Si basa sul comportamento verificato nel sorgente upstream Goose `v1.60.2`: `Paths::path_root()` legge `GOOSE_PATH_ROOT` e ricolloca config, data, state, plugin e agent directories sotto tale root ([sorgente](https://github.com/aaif-goose/goose/blob/v1.60.2/crates/goose/src/config/paths.rs)).
- Genera un `config/config.yaml` temporaneo che disabilita esplicitamente le estensioni platform note, incluse Developer, Extension Manager, Summon e Top Of Mind. Sono disabilitate anche le estensioni platform opzionali compilabili nella release. I default della release sono verificabili nel [registry delle platform extensions](https://github.com/aaif-goose/goose/blob/v1.60.2/crates/goose/src/agents/platform_extensions/mod.rs).
- Usa un ambiente allowlist: non eredita `GOOSE_ADDITIONAL_CONFIG_FILES`, chiavi provider o variabili arbitrarie del processo chiamante; disabilita il keyring e la telemetria.
- Il file di configurazione di sistema Unix `/etc/goose/config.yaml` viene controllato soltanto con `lstat()`. Se esiste, o non è possibile verificarne l'assenza, il profilo fallisce chiuso perché Goose lo unirebbe comunque alla configurazione utente.
- La directory temporanea viene eliminata al termine del probe/esecuzione, anche in caso di errore gestito.

**Limiti importanti:** il profilo non è una sandbox OS e non riduce i permessi del processo rispetto allo stesso Android UID. La disabilitazione delle estensioni è un controllo di configurazione, non un confine contro codice nativo vulnerabile o malevolo. Inoltre, il profilo non importa la configurazione provider né credenziali personali: finché non viene definito un provider sintetico esplicito, non è ancora possibile completare una prova di inferenza end-to-end. Developer resta disabilitata, quindi questo profilo non è destinato a eseguire task che modificano workspace.

Il kill switch resta `GOOSE_EXECUTION_GATE_PASSED = False`. Questa tranche non avvia Goose, non effettua richieste al provider, non legge configurazioni/segreti personali e non autorizza task reali, pubblicazione o deployment.


### Binario ufficiale in staging, senza installazione — 5 dicembre 2026

Il preflight ora accetta, oltre al normale `$PREFIX/bin`, soltanto il candidato ufficiale v1.60.2 nella directory di staging esatta `$HOME/goose-official-staging-v1.60.2-retry/payload/goose`. Per questo percorso verifica le directory con `lstat()`, proprietario e permessi, limita la dimensione a 200 MiB e ricalcola SHA-256 in streaming. Il digest richiesto è `2b55d8166292bdb5ffa2f389f9e6e2fc4d9fde903892ade060088906aad71761`, corrispondente al binario già verificato in staging.

Questa allowlist evita di dover copiare il candidato in `$PREFIX/bin` e quindi evita di sovrascrivere il path che il pacchetto Termux `goose` (Pressly Goose) dichiara di possedere. Il binario viene solo letto per il controllo hash; nessuna installazione, sostituzione o invocazione è eseguita da questa modifica. Il preflight continua a richiedere la versione CLI esatta `goose 1.60.2` e il gate resta chiuso.

## Addendum — metadata-only CLI preflight (5 dicembre 2026)

La PR #111 introduce un percorso distinto dal gate di esecuzione per verificare esclusivamente i metadati della CLI Goose:

- comando consentito 1: `goose --version`;
- comando consentito 2: `goose run --help`;
- binario ammesso: soltanto `$HOME/goose-official-staging-v1.60.2-retry/payload/goose`, con i controlli di ownership, permessi, tipo file, dimensione e SHA-256 già definiti dall'adapter;
- versione accettata: esclusivamente Goose AI CLI v1.60.2;
- profilo: temporaneo e isolato da HOME/XDG/configurazioni/provider personali; rifiuta la presenza o l'impossibilità di verificare `/etc/goose/config.yaml`;
- argv: allowlist chiusa nel codice. Ogni altro comando, inclusi `run` senza `--help`, `run --instructions`, `info`, `mcp` e recipe, viene rifiutato prima di creare un subprocess.

L'entrypoint dedicato è `python -m coordination.worker.goose_metadata_preflight --goose-bin <percorso-assoluto>`. Non richiede repository, policy, task, rete Git, claim, provider o prompt. Restituisce soltanto la versione e l'help del comando consentito.

**Separazione dei gate:** `require_goose_execution_gate()` resta invariato e `GOOSE_EXECUTION_GATE_PASSED = False`. `preflight_goose()`, `execute_goose()` e il percorso task TAB continuano a richiedere il gate di esecuzione. Il metadata preflight non modifica né abilita quel gate e non costituisce una prova di sandbox o di sicurezza runtime.

Questa aggiunta al codice non equivale a esecuzione già avvenuta. I due probe non sono stati lanciati durante lo sviluppo o la CI; l'eventuale invocazione locale resta limitata all'autorizzazione esplicita già fornita dall'utente per questi due metadati.


## Harness per smoke test sintetico Goose su loopback — 5 dicembre 2026

La tranche `feat/tab-synthetic-goose-loopback-smoke-20261205` aggiunge un percorso autonomo per una sola prova di inferenza sintetica, distinto da `execute_task_once()` e dal gate TAB:

- Avvia un server OpenAI-compatible effimero, in-process, associato esclusivamente a `127.0.0.1` e a una porta dinamica.
- Il server accetta soltanto `POST /chat/completions`, il modello fisso `tab-synthetic`, il prompt statico contenente il marker di test e la chiave fittizia `termoose-synthetic-no-secret`. Non effettua chiamate a provider esterni e non salva il contenuto delle richieste.
- Il profilo Goose temporaneo riceve soltanto le variabili `GOOSE_PROVIDER=openai`, `GOOSE_MODEL=tab-synthetic`, `OPENAI_HOST=http://127.0.0.1:<porta>`, `OPENAI_BASE_PATH=chat/completions` e la chiave fittizia. Nessuna variabile provider del chiamante viene ereditata.
- Il binario è ancora vincolato al payload ufficiale v1.60.2 in staging e passa prima dal metadata preflight già verificato.
- Workspace temporanea privata, un solo turno, timeout 45 secondi, output massimo 64 KiB; server e workspace vengono chiusi/rimossi al termine.
- Il comando richiede due flag espliciti one-shot: `--authorize-synthetic-smoke` e `--acknowledge-unconfined-risk`. Non accetta task ID, prompt, endpoint, credenziali o parametri di pubblicazione.

**Limiti:** il percorso invoca davvero la CLI Goose e quindi opera con lo stesso Android UID; il binding loopback del server non limita la rete del processo Goose. Il profilo non è una sandbox OS. Il test dimostra soltanto che la CLI può completare una richiesta sintetica verso il responder locale; non dimostra confinamento filesystem/processi/rete, sicurezza per task remoti o capacità di modifica workspace.

**Stato al 5 dicembre 2026:** harness e test repository-side aggiunti. La CI PR #114 sulla head `9b931c4c0090cd3fb191abffbf5f2a29053e5b6f` è completata con successo (run #47547247516, inclusi validazione statica, regressione router offline e suite TAB worker). La prova su Termux non è ancora stata eseguita. Nessun task remoto è stato letto o eseguito, nessun provider reale o segreto è stato caricato e nessuna modifica runtime/device è stata effettuata. `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato. La prova va eseguita soltanto dopo esito positivo della CI e con la distinta autorizzazione one-shot del supervisore.


## Diagnostica smoke Goose su Termux: keychain non disponibile (6 dicembre 2026)

La prima esecuzione reale dello smoke sintetico sul dispositivo ha superato i controlli preliminari e avviato il binario Goose ufficiale staged v1.60.2, ma il processo è terminato con exit code `1` prima che fosse confermata una richiesta al responder loopback. La diagnostica catturata è:

```text
Error builder error.
Please check your system keychain and run 'goose configure' again.
If your system is unable to use the keyring, please try setting secret key(s) via environment variables.
```

Il profilo temporaneo già esportava `GOOSE_DISABLE_KEYRING=true`; il sorgente upstream Goose v1.60.2 documenta sia la variabile d'ambiente sia la chiave di configurazione `GOOSE_DISABLE_KEYRING` per disabilitare il keyring. Come difesa ridondante, la correzione successiva scrive ora anche `GOOSE_DISABLE_KEYRING: true` nel `config.yaml` temporaneo, oltre a mantenere la variabile nell'ambiente del processo. Un test repository-side controlla la presenza dell'impostazione nel contenuto generato.

**Stato:** questa è una correzione proposta, non ancora verificata sul dispositivo. Il prossimo smoke dovrà dimostrare che Goose usa il profilo senza keychain e riceve esattamente una richiesta sintetica. Se l'errore persiste, non si dovrà aggirare il keyring né leggere/modificare configurazioni personali: si raccoglierà ulteriore diagnostica. Nessun task remoto è stato letto o eseguito; nessuna credenziale reale è stata usata; `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato.


## Validazione delle PR sovrapposte — 6 dicembre 2026

Il workflow repository-side include ora anche il branch base della PR diagnostica #117 tra le destinazioni del trigger `pull_request`. Questo consente alla PR #118, che è impilata sopra #117, di attivare la stessa suite di validazione senza retargettare le PR o creare una PR cumulativa verso `main`. La modifica al trigger è nella PR #117. La CI della PR #118 è stata eseguita con successo sulla head `d8aa98c7c42ec239d3f6872d06196cd45bacb8c9` (run #47648461664): validazione repository, regressione router e suite TAB worker superate; 210 test TAB worker completati in 11,585 secondi. Questo conferma la validazione repository-side, non ancora la correzione sul dispositivo.


## Second smoke su Termux: mitigazione keyring inefficace (6 dicembre 2026)

Il supervisore ha ripetuto lo smoke sul commit `2414fea4e5b0eafbe65287a781c6a0ffb347af85`, dopo aver verificato il checkout esatto della head PR #118. Anche con `GOOSE_DISABLE_KEYRING=true` nell'ambiente del subprocess e `GOOSE_DISABLE_KEYRING: true` nel `config.yaml` usa-e-getta, Goose v1.60.2 termina con exit code `1` e lo stesso errore keychain/keyring. La modifica introdotta dalla PR #118 è quindi **inefficace sul dispositivo** e non deve essere considerata una mitigazione verificata.

Il processo raggiunge il binario Goose ma non è confermata alcuna richiesta al responder loopback. Il messaggio generico non dimostra ancora quale componente stia inizializzando il keyring né quale percorso/configurazione venga effettivamente consultato durante la costruzione del provider. Non si aggiungeranno workaround speculativi e non si leggeranno o modificheranno configurazioni/segreti personali. Il prossimo passo è una diagnosi mirata del percorso di inizializzazione Goose v1.60.2, mantenendo provider sintetico e profilo temporaneo.

Nessun task remoto è stato letto o eseguito; nessuna credenziale reale è stata usata; nessuna configurazione personale è stata modificata. `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato.

## Correzione endpoint provider sintetico — 6 dicembre 2026

L'ispezione del sorgente upstream Goose v1.60.2 (crates/goose/src/providers/openai_def.rs) ha evidenziato un errore indipendente nella configurazione dell'endpoint sintetico: quando è impostato OPENAI_HOST, Goose lo tratta come override legacy e, in quel ramo, risolve OPENAI_BASE_PATH dalla configurazione anziché dall'ambiente. Il runner precedente impostava invece OPENAI_HOST insieme a OPENAI_BASE_PATH=chat/completions; di conseguenza il path richiesto dal client poteva non corrispondere a quello esposto dal responder loopback.

La correzione usa OPENAI_BASE_URL con un origin HTTP loopback senza path, lascia che Goose selezioni il path versionless chat/completions previsto da quel formato e passa esplicitamente --provider openai --model tab-synthetic alla CLI. Rimuove inoltre eventuali override legacy dall'ambiente sintetico. Un test unitario verifica questi valori e la conservazione del flag keyring disabilitato.

**Limite della diagnosi:** questa incongruenza spiega un possibile errore di instradamento della richiesta dopo la costruzione del provider; **non spiega né dimostra di risolvere** il messaggio keychain/keyring osservato sul dispositivo. Il nuovo smoke resta da validare su Termux dopo la CI. Non leggere né modificare configurazioni personali, non usare credenziali reali e non eseguire task remoti. GOOSE_EXECUTION_GATE_PASSED = False resta invariato.


## Terzo smoke su Termux: il messaggio keychain non identifica la causa (6 dicembre 2026)

Il supervisore ha eseguito lo smoke sulla head PR #119 `87012bdf7fb17a61a6a432f3f7954d375a52f689`. Anche dopo il passaggio a `OPENAI_BASE_URL` e agli argomenti CLI espliciti, Goose termina con exit code `1` e stampa ancora:

```text
Error builder error.
Please check your system keychain and run 'goose configure' again.
If your system is unable to use the keyring, please try setting secret key(s) via environment variables.
```

La correzione endpoint della PR #119 **non risolve il blocco**. Non è stata confermata alcuna richiesta al responder loopback; il gate TAB resta chiuso.

### Riesame del messaggio upstream

L'ispezione del sorgente Goose v1.60.2 ha rivelato che il testo sul keychain è un messaggio generico del wrapper CLI, non una diagnosi specifica:

- `crates/goose-cli/src/session/builder.rs`: `build_session()` aggiunge il suggerimento sul keychain a **qualsiasi** errore restituito da `try_build_session()`. Il testo viene quindi mostrato anche quando la causa non è il keyring.
- `crates/goose/src/config/base.rs`: `Config::default()` seleziona lo storage file quando `GOOSE_DISABLE_KEYRING` è presente nell'ambiente. Inoltre `get_secrets()` usa le variabili d'ambiente per tutte le chiavi richieste quando la chiave primaria è presente; lo smoke fornisce `OPENAI_API_KEY` sintetica.
- `crates/goose/src/providers/openai_def.rs` costruisce il provider OpenAI dopo aver risolto l'endpoint e le credenziali.
- `crates/goose-providers/src/api_client.rs`: `ApiClient::with_timeout_and_tls()` crea un client con `reqwest::Client::builder()` e chiama `.build()?`. Un errore in questa fase può propagarsi durante la costruzione del provider, prima di qualsiasi richiesta HTTP.

Di conseguenza, **non è corretto classificare il problema come un errore keyring accertato**. La stringa `builder error` coincide esattamente con il testo prodotto da `reqwest::Error` quando la sua categoria è `Kind::Builder` (sorgente reqwest v0.13.2, `src/error.rs`). Nel percorso OpenAI di Goose, `ApiClient::with_timeout_and_tls()` chiama `reqwest::Client::builder().build()?` prima di inviare la richiesta: questo è quindi un candidato concreto e coerente con l'errore osservato. La sola stringa non identifica però quale opzione o componente abbia fatto fallire la costruzione; serve ancora la catena della causa.

### Prossimo passo

Non ripetere lo smoke e non modificare `~/.config/goose`, `secrets.yaml`, keychain o altre configurazioni personali. Prima di un nuovo avvio serve una diagnostica statica o un percorso di logging controllato che esponga la catena dell'errore originale di `try_build_session()`, senza stampare segreti o intestazioni. La diagnosi dovrà distinguere almeno la costruzione del client HTTP dalla lettura delle credenziali. Nessun workaround keyring o TLS va introdotto senza una causa verificata.

Nessun task remoto è stato letto o eseguito; nessuna credenziale reale è stata usata; nessuna configurazione personale è stata modificata. `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato.


## Correzione del trust store TLS per il profilo isolato Termux — 6 dicembre 2026

Il riesame della release ufficiale Goose v1.60.2 ha individuato una causa concreta, più coerente con i tre smoke falliti rispetto alle ipotesi keyring o endpoint:

1. L'asset ufficiale scaricato è `aarch64-unknown-linux-musl`, quindi è un eseguibile Linux musl statico, non una build Rust `target_os=android`. Questo dato è già registrato nell'audit ELF del 4 dicembre.
2. Goose v1.60.2 usa Reqwest 0.13.2 con il backend `rustls`; il percorso `ApiClient::with_timeout_and_tls()` chiama `reqwest::Client::builder().build()?` mentre costruisce il provider.
3. Reqwest 0.13.2 inizializza il verifier Rustls durante la costruzione del client. Su Linux il `rustls-platform-verifier` usa il trust store Linux e il relativo caricamento può fallire già in `ClientBuilder::build()`, prima di qualunque richiesta HTTP, anche se la destinazione successiva è HTTP loopback.
4. Termux conserva il bundle CA in `$PREFIX/etc/tls/cert.pem`, non nei percorsi Linux standard. Il profilo isolato di Termoose costruiva un ambiente allowlist e ometteva `SSL_CERT_FILE`; di conseguenza il processo Goose non riceveva il percorso del bundle CA Termux.

Questo spiega con un unico meccanismo perché `goose --version` e `goose run --help` funzionassero (non costruiscono il provider HTTP), mentre lo smoke falliva in fase di costruzione della sessione con `builder error` e senza raggiungere il responder loopback. Il testo keychain resta un messaggio generico del wrapper CLI.

### Correzione proposta

La branch `fix/tab-goose-termux-rustls-ca-bundle-20261206` risolve il bundle CA esclusivamente dal percorso Termux noto `PREFIX/etc/tls/cert.pem`, verifica che il file risolva dentro PREFIX e sia un file regolare leggibile, e passa il percorso a Goose con `SSL_CERT_FILE` nel solo ambiente temporaneo. Non eredita `SSL_CERT_FILE` dal chiamante e non disabilita la verifica TLS. Se il bundle manca o risolve fuori PREFIX, il profilo fallisce prima di avviare Goose.

I test repository-side coprono il percorso CA, il rifiuto quando manca e la presenza di `SSL_CERT_FILE` nell'ambiente isolato. La correzione non modifica il binario, non tocca `~/.config/goose`, non legge segreti e non abilita il gate TAB.

**Stato:** causa radice altamente probabile e correzione implementata in una PR draft separata; resta da confermare sul dispositivo che il bundle locale esista e che lo smoke sintetico riceva esattamente una richiesta. Fino a tale verifica non considerare Goose collegato e non eseguire task remoti. `GOOSE_EXECUTION_GATE_PASSED = False` resta invariato.

Fonti tecniche:
- [Goose v1.60.2 Reqwest API client](https://github.com/aaif-goose/goose/blob/v1.60.2/crates/goose-providers/src/api_client.rs)
- [Goose v1.60.2 OpenAI provider](https://github.com/aaif-goose/goose/blob/v1.60.2/crates/goose/src/providers/openai_def.rs)
- [Reqwest v0.13.2 ClientBuilder](https://github.com/seanmonstar/reqwest/blob/v0.13.2/src/async_impl/client.rs)
- [Reqwest v0.13.2 TLS features](https://github.com/seanmonstar/reqwest/blob/v0.13.2/Cargo.toml)
- [rustls-platform-verifier deployment notes](https://github.com/rustls/rustls-platform-verifier)
- [rustls-native-certs: SSL_CERT_FILE handling](https://github.com/rustls/rustls-native-certs)
- [Termux OpenSSL trust store path](https://github.com/termux/termux-packages/blob/master/packages/openssl/build.sh)


### Esito smoke dispositivo e correzione endpoint — 6 dicembre 2026

Il primo smoke dopo la correzione CA ha superato la costruzione del provider e ha raggiunto il responder loopback. Il server ha ricevuto una richiesta a `/v1/chat/completions`, ma accettava solo `/chat/completions` e ha risposto 404. Questo conferma che il blocco precedente era superato e isola il problema successivo al solo percorso HTTP.

L'analisi di Goose v1.60.2 `crates/goose/src/providers/openai_def.rs` chiarisce che, quando viene usato `OPENAI_BASE_URL`, `OPENAI_BASE_PATH` letto dall'ambiente prevale sul percorso predefinito. Il precedente helper Termoose rimuoveva `OPENAI_BASE_PATH` invece di impostarlo: la supposizione che l'origine senza `/v1` avrebbe sempre selezionato il percorso versionless non era sufficientemente robusta nel contesto di configurazione effettivo del CLI.

La correzione nella stessa PR #120 imposta esplicitamente `OPENAI_BASE_PATH=chat/completions` insieme all'origine loopback e aggiorna il test unitario per vincolare tale comportamento. Il responder resta volutamente limitato al solo percorso versionless: così il prossimo smoke verifica davvero che l'override esplicito sia applicato, anziché accettare silenziosamente percorsi diversi.

**Stato:** CA/TLS e avvio provider verificati sul dispositivo; mismatch endpoint individuato e corretto nel repository, CI in attesa di completamento. Smoke sintetico da ripetere una sola volta dopo CI verde. Gate esecuzione TAB ancora chiuso.


### Esito finale smoke sintetico su Termux — 6 dicembre 2026

Il supervisore ha ripetuto lo smoke sul commit esatto `aa456db49e2a462f111cf3768aa8fe4260e97d62` della PR #120, dopo aver verificato il checkout detached e la corrispondenza SHA. Il comando ha terminato con exit code `0` e il risultato strutturato è:

```json
{
  "elapsed_ms": 775,
  "execution_gate_opened": false,
  "exit_code": 0,
  "goose_version": "1.60.2",
  "output_bytes": 209,
  "provider": "openai-compatible-loopback",
  "requests_received": 1,
  "response_marker": "TERMoose synthetic smoke passed.",
  "status": "passed",
  "task_fetched_or_executed": false
}
```

**Esito: [CONFERMATO - TEST SINTETICO DISPOSITIVO]** Goose v1.60.2 ha costruito il provider, inviato esattamente una richiesta al responder OpenAI-compatible associato a loopback e ricevuto il marker atteso. Il test conferma sul dispositivo il funzionamento combinato del trust store Termux (`SSL_CERT_FILE`) e del percorso esplicito `OPENAI_BASE_PATH=chat/completions`. Tempo osservato: 775 ms.

La prova usa esclusivamente provider, chiave, prompt e risposta sintetici; non usa credenziali reali né provider esterni. Non legge task remoti, non esegue task TAB, non modifica workspace e non effettua pubblicazioni o deployment. I campi `execution_gate_opened=false` e `task_fetched_or_executed=false` confermano che il gate operativo TAB è rimasto chiuso.

**Limite della prova:** dimostra una singola richiesta sintetica completata dalla CLI Goose verso il responder locale. Non dimostra isolamento OS di filesystem, processi o rete, né sicurezza rispetto a task remoti non attendibili. Il rischio same-UID resta quello già documentato; nessun gate viene aperto da questo risultato.

**Conclusione:** integrazione tecnica del solo smoke sintetico Goose su Termux confermata. TAB resta Git-only e hard-disabled per l'esecuzione Goose automatica. Qualunque successivo test con provider reale, task reale, apertura del gate o deployment richiede una decisione e autorizzazione separate.


## Gate comune d'invocazione Goose — integrazione 7 dicembre 2026

La linea integrata conserva `GOOSE_INVOCATION_GATE_PASSED = False`, distinto da `GOOSE_EXECUTION_GATE_PASSED = False`. `require_goose_invocation_gate()` viene verificato prima di UID/path inspection, metadata preflight e synthetic smoke; i flag one-shot CLI non possono aprire il gate statico. Il metadata preflight richiede `--authorize-metadata-preflight` e `--acknowledge-unconfined-risk`; lo smoke richiede le proprie conferme one-shot. Entrambi i gate restano chiusi. Nessuna invocazione Goose, task remoto o deployment è autorizzato da questa integrazione.


## Consolidamento della linea Goose senza workaround keyring — 7 dicembre 2026

La nuova linea d'integrazione parte dalla head aggiornata della PR #117, non dalla catena #118 → #119. La PR #118 è esclusa perché la doppia impostazione `GOOSE_DISABLE_KEYRING` (ambiente e `config.yaml` temporaneo) ha riprodotto lo stesso errore sul dispositivo e non è una mitigazione efficace. Il suo esito resta documentato come evidenza storica; non viene mantenuto il cambiamento che scrive `GOOSE_DISABLE_KEYRING: true` nel file di configurazione generato. La variabile d'ambiente già prevista dal profilo resta invariata.

La linea consolidata mantiene il profilo diagnostico bounded, l'override esplicito `OPENAI_BASE_PATH=chat/completions`, il trust store Termux `PREFIX/etc/tls/cert.pem` via `SSL_CERT_FILE` soltanto per processi provider-backed, il gate comune `GOOSE_INVOCATION_GATE_PASSED = False` e il gate task `GOOSE_EXECUTION_GATE_PASSED = False`. I test CLI verificano inoltre che i flag one-shot non superino il gate statico e che argparse richieda entrambe le conferme. Nessuna invocazione Goose o task remoto è stata eseguita durante il consolidamento.


**Verifica CI della linea consolidata — PR #122, 7 dicembre 2026:** head `27b836c136f301338298a99d1432f3ebdb9d749b`, base PR #117 `8dceb01654f1c8edb6184bfa81f1553ea4d0e349`, 11 ahead / 0 behind. Push [#47718303497](https://github.com/FrancescoCognome/termoose/actions/runs/47718303497) e pull_request [#47718307628](https://github.com/FrancescoCognome/termoose/actions/runs/47718307628) completati con successo: validator 227 file, router 102/102, TAB worker 217/217. La CI non esegue Goose e non apre i gate.


## Stato corrente della linea integrata — 7 dicembre 2026

La PR [#122](https://github.com/FrancescoCognome/termoose/pull/122) contiene il gate comune d'invocazione, i controlli CLI, il responder sintetico loopback, l'override esplicito `OPENAI_BASE_PATH=chat/completions` e il trust store Termux `PREFIX/etc/tls/cert.pem` per processi provider-backed. Head `074dba66064cbbd24b8de35ff73ec03eef226216`; CI push #47718303497 e pull_request #47718307628 success (router 102/102, TAB worker 217/217). La prova dispositivo sintetica documentata riguarda soltanto la head #120 testata e non prova isolamento OS.

La PR #122 resta draft e stacked sulla #117. La catena a monte include #114, #111 e #106–#93; #93 è diverged rispetto alla head aggiornata #91 (60 ahead / 12 behind). Il confronto diretto con `main` è 852 ahead / 11 behind: non è sicuro trattare #122 come PR autonoma verso `main`. Prima di qualsiasi merge occorre riallineare e revisionare la catena, compresi i finding già registrati nelle PR precedenti.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano separati e chiusi. Nessuna invocazione Goose, task remoto, deployment o modifica Termux/Android è stata eseguita o autorizzata da questa tranche.


### Evidenza storica metadata-only CLI preflight su Termux — 5 dicembre 2026

La PR documentale #113 registra che il supervisore eseguì il preflight nel clone separato `~/termoose-termux-review-103-20261203`, sul commit #111 `ddbd9ff0249b330544cc1513dc8a79a06184fbf3`, usando il binario ufficiale Goose v1.60.2 hash-pinned in staging. Output osservato: `--version` restituì `1.60.2` senza prefisso; `run --help` restituì la guida CLI attesa. La trascrizione non riporta il valore numerico di `$?`, quindi non si dichiara un exit code.

La prova era limitata ai due comandi informativi: nessun task, provider, prompt, fetch remoto o test d'inferenza; nessuna modifica a runtime o configurazione Termux. Il comando avvia comunque il binario Goose: è un'invocazione metadata-only, non una verifica puramente statica. Questa evidenza storica non apre il gate corrente, non autorizza nuove invocazioni e non dimostra isolamento OS.


## Stato live finale — 7 dicembre 2026

PR [#122](https://github.com/FrancescoCognome/termoose/pull/122), head `ff6dafb4338504d9dd1dd1fa4eeca1e08ed67773`, draft/open/mergeable, base immediata #117. Compare base #117 → head: 38 ahead / 0 behind. CI sulla head esatta: push [#47718773735](https://github.com/FrancescoCognome/termoose/actions/runs/47718773735) e pull_request [#47718780410](https://github.com/FrancescoCognome/termoose/actions/runs/47718780410), entrambe success; validator 227 file (71 Python, 8 shell), router 102/102, TAB worker 217/217.

La catena upstream resta bloccata dalla divergenza #93 rispetto alla head corrente #91 (60 ahead / 12 behind) e presenta conflitti a tre vie in quattro file. Compare diretto `main` → head #122: 876 ahead / 11 behind, diverged. #122 non è una PR autonoma verso `main`; nessun merge è stato eseguito. Le PR #112, #113, #115, #116, #118, #119, #120 e #121 sono chiuse senza merge dopo il consolidamento dei contenuti applicabili; #117 resta aperta/draft come base della #122.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. Nessuna invocazione Goose, task remoto, deployment o modifica runtime Termux/Android è stata eseguita.


## Refresh live del gate — 7 dicembre 2026, 03:07 CET

La PR [#122](https://github.com/FrancescoCognome/termoose/pull/122) è open/draft/mergeable sulla head `39c62ed1be3e61fd9b09303cab4d96d4d2aba8f1`, base #117 `8dceb01654f1c8edb6184bfa81f1553ea4d0e349`. Compare base → head 40/0; compare `main` → head 878/11, diverged. CI push [#1196](https://github.com/FrancescoCognome/termoose/actions/runs/47733928270) e pull_request [#1197](https://github.com/FrancescoCognome/termoose/actions/runs/47733933859) completate con successo.

La nuova copertura CLI del synthetic smoke verifica che i due flag espliciti non superino `GOOSE_INVOCATION_GATE_PASSED = False`: il comando ritorna errore prima di UID/path inspection, metadata probe o runner. Il test è mock-only e non invoca Goose.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano chiusi. Il blocco upstream #93/#91 (60 ahead / 12 behind, quattro file sovrapposti) impedisce di considerare #122 una PR autonoma verso `main`. Nessuna invocazione, task remoto o modifica runtime è autorizzata o avvenuta in questa tranche.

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


## Aggiornamento — provider Kai Router e workspace MCP circoscritta (10 dicembre 2026)

La PR #146 ora contiene un profilo di esecuzione che, quando i gate saranno separatamente approvati, configura il provider custom Goose `kai_router` / modello `kai-router` verso il router mantenuto su loopback e registra una sola estensione stdio MCP `tab_workspace`. La chiave `KAI_ROUTER_KEY` è richiesta solo nell'ambiente runtime, con minimo 32 caratteri ASCII senza spazi; la validazione e un probe diretto a `GET http://127.0.0.1:8080/v1/models` con token dummy deve prima ricevere HTTP 401 (per escludere il router storico senza autenticazione); soltanto dopo viene inviato il token reale e verificato il modello `kai-router`. Entrambi i controlli avvengono prima dell'intake e del claim. Il valore non viene scritto nel provider JSON o nei report. Il processo MCP rimuove la variabile all'avvio.

L'estensione Developer standard resta disabilitata. L'MCP espone soltanto listing, lettura, scrittura, creazione directory e cancellazione file entro l'intersezione degli scope locale/task, con limiti di dimensione, un tetto alle directory create (100) e il rispetto del limite `max_changed_files` della LocalPolicy prima di ogni nuova mutazione di file, oltre alle protezioni contro traversal e symlink. Non espone shell, subprocess, Git, rete o credenziali.

**Limite non negoziabile:** il processo Goose e il server MCP continuano a operare con lo stesso Android app UID Termux. Il confine MCP è un controllo applicativo sul set di strumenti, non un sandbox OS. Il processo Goose conserva accesso alle risorse e alla rete consentite allo stesso UID; il codice non applica un egress firewall. L'accettazione precedente del rischio same-UID non trasforma questo modello in isolamento.

**Blocco runtime ancora aperto:** la configurazione live acquisita in precedenza descrive il router storico con autenticazione disabilitata. Il router mantenuto richiede invece `KAI_ROUTER_KEY` e non è una sostituzione drop-in già distribuita. Prima di un test provider-backed occorre una distinta attività di deployment/configurazione autorizzata e la fornitura sicura dello stesso token al router e al processo Goose. Questa PR non legge segreti dal dispositivo e non modifica il runtime. Il router mantenuto imposta `KAI_CLOUD` disabilitato per default, ma il preflight TAB non verifica il valore live di tale variabile: non si dichiara quindi che un'istanza distribuita stia usando esclusivamente backend locali.

I test repository coprono il protocollo MCP, la superficie strumenti, i limiti/path scope, la rimozione della variabile dal processo MCP, il descrittore provider e il preflight della credenziale prima dell'intake. La CI va valutata sulla head finale dopo il completamento. Questi test non dimostrano la compatibilità live con Goose 1.60.2, con il router attualmente installato o con Termux.

I due gate statici restano **False**. Non sono stati eseguiti metadata preflight, synthetic smoke, Goose, task reali, pubblicazione, deployment o modifiche runtime.

### CI della nuova superficie provider/MCP — 10 dicembre 2026

Repository validation [#1820](https://github.com/FrancescoCognome/termoose/actions/runs/48445640230), head `fa95c18e1bfeeb8f8357ef1d47d3e6620ffbe06d`: success; TAB worker **281/281**, router baseline e static validation superati. La CI copre il protocollo MCP e i preflight mock, ma non avvia Goose, non autentica un router live, non dimostra l'effettiva configurazione cloud/local, non verifica Termux/Android e non apre i gate. Entrambi i gate statici restano False.


## Audit privacy e metadati del repository — 18 dicembre 2026

Questa sezione registra i riscontri della verifica indipendente su clone completo dichiarata da Claude il 18 dicembre; non modifica lo stato del gate Goose e non costituisce una certificazione autonoma del contenuto di ogni oggetto Git.

- **Copertura dichiarata:** 339 riferimenti (branch, tag e `refs/pull/*`), 2.982 commit e 3.083 blob unici; incluso il GZIP storico decompresso.
- **Segreti:** Claude dichiara di non aver trovato token GitHub/PAT, chiavi API, JWT, chiavi private, URL con credenziali, IP privati o email personali nei contenuti dei file. Le corrispondenze a pattern di assegnazioni e URL sono codice o test sintetici.
- **Archivio GZIP:** decompresso e ispezionato; esito dichiarato pulito, senza segreti o PII rilevati.
- **Metadati Git:** 5–6 commit riportano un indirizzo email personale come autore/committer. I commit risultano raggiungibili da circa 210 branch e da PR, ma non da `main`. Un nuovo commit non elimina i metadati dalle refs storiche; l'eventuale bonifica delle viste in cache richiederebbe la chiusura delle PR/branch interessate e una richiesta a GitHub Support. Non viene riportato l'indirizzo.
- **Altri riscontri:** confermati riferimenti documentali al percorso home Termux e a Nextcloud/WebDAV; il messaggio JSON contenente `claim_nonce` nel commit `382f5e2` è stato giudicato innocuo.
- **Valutazione:** non risultano segreti operativi confermati nella scansione dichiarata; resta una divulgazione di metadati email nella storia non-main. La presenza dei metadati non implica che l'indirizzo sia una credenziale.

La scansione e i relativi conteggi sono **DICHIARATI da Claude**; questa registrazione conserva il risultato e la provenienza senza riprodurre dati personali. Nessuna rotazione di credenziali è indicata dai riscontri riportati.
