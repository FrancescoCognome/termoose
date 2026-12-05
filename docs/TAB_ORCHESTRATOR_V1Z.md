# TAB V1-Z — orchestratore one-shot supervisionato

**Stato:** implementato nel branch di lavoro; in attesa di CI sulla head finale e review. Non installato su Termux. Nessun task remoto è stato eseguito.

## Scopo

V1-Z aggiunge un comando esplicito che collega le tranche Git-only già presenti, senza introdurre un runner:

`orchestrator_cli run TASK_ID`

Il comando è one-shot e termina dopo il preflight di pubblicazione. Non esegue codice del task, non invoca Goose, non avvia polling, non crea commit, non fa push e non apre PR.

## Sequenza

1. **Intake e policy:** legge una sola volta l'inbox Git e valuta il task con la LocalPolicy caricata da un file locale esterno al checkout. I task bloccati producono un report e non vengono acquisiti.
2. **Prepare e claim:** per un task ammesso, passa a `prepare_task` il digest SHA-256 e il commit esatti osservati durante l'intake. La preparazione li ricontrolla prima di creare workspace o claim; `claim_task` e `GitTransport.claim` ripetono il binding fino alla mutazione remota.
3. **Workspace:** recupera la base in allowlist locale, crea la snapshot privata e registra stato/report. Il claim resta esclusivo; non esiste takeover automatico.
4. **Verifica:** esegue esclusivamente la registry di controlli statici trusted già implementata. Nessun comando, script o test proveniente dal task viene eseguito.
5. **Publication preflight:** se i controlli passano, rifà il fetch dell'inbox e confronta commit e digest con report e claim. Solo allora costruisce il candidato V1-N, senza autorizzare la pubblicazione.

## Provenienza e race condition

Il digest del task non basta a identificare la provenienza: lo stesso JSON può essere ri-committato in un nuovo commit. V1-Z aggiunge quindi `expected_task_commit` al percorso prepare → claim → trasporto Git. Una modifica o un re-commit tra intake, planning e claim viene rifiutato prima del push del claim. Dopo i controlli, un commit/digest diverso blocca il preflight e richiede una nuova verifica.

Se il trasporto non può determinare con certezza l'esito di un claim dopo l'inizio della mutazione, gli artefatti restano disponibili per recovery supervisionato. Non vengono ritentati né acquisiti claim orfani.

## Output e limiti

Il risultato riporta intake, receipt di prepare, report statico, diff, findings redatti e candidato di pubblicazione. Gli stati restano espliciti:

- `execution=not-performed`
- `goose=not-invoked`
- `polling=not-started`
- `publication=not-authorized`

Il comando può creare un claim remoto, una workspace privata e report locali: va quindi invocato deliberatamente dall'operatore, non da uno scheduler. Non esiste un comando continuo né un servizio persistente.

V1-Z non implementa ancora il publisher mutante. Il passo successivo è un publisher separato, con autorizzazione locale indipendente e conferma esplicita, che consumi nello stesso flusso report, plan, policy, task commit/digest, base SHA e diff verificato; potrà creare soltanto un branch dedicato e una PR draft. Merge, auto-merge, push a `main`, deployment e Goose restano esclusi.

## Verifiche

La suite aggiunge test per:
- binding del claim al commit inbox, anche quando il contenuto JSON resta identico;
- stop del pipeline su task bloccato o controlli falliti;
- rifiuto di un re-commit tra i controlli e il preflight;
- output CLI con esecuzione e pubblicazione disabilitate.

I test devono essere considerati superati solo quando la CI termina sulla head esatta della PR. L'ambiente di questa tranche non dispone di accesso DNS a GitHub per eseguire un clone e test locali; non viene dichiarato alcun esito locale.

## Confini

Nessuna invocazione Goose, nessun task code execution, nessun polling/scheduler, nessuna credenziale o dato personale, nessuna modifica Termux/Android. Il gate `TAB_GOOSE_SECURITY_GATE.md` resta bloccante per qualsiasi adapter Goose.


## Addendum V1-Y / V1-AB — 1 dicembre 2026

Il publisher V1-Y è una seconda invocazione esplicita (\`orchestrator_cli publish TASK_ID\`), distinta dal preflight \`run\`: richiede \`allow_publication: true\` nella LocalPolicy locale esterna al checkout (default false), rifà i controlli e pubblica soltanto un commit snapshot su branch nuovo seguito da una draft PR verificata. Non esegue codice del task e non invoca Goose.

V1-AB aggiunge a \`tests/coordination/test_publisher.py\` un test end-to-end sintetico che collega \`run_task_once\` e \`publish_prepared_task\` su un bare remote locale con provider PR fittizio. Il test modifica la workspace soltanto tramite fixture Python, verifica report e preflight, poi controlla branch, singolo commit parentato alla base, draft PR simulata e invarianza di \`main\`. Il test non esegue task code, Goose, rete reale o credenziali. La CI sulla nuova head deve essere verificata prima di dichiarare superata questa tranche.



## V1-AC — scansione inbox one-shot (2 dicembre 2026)

La tranche V1-AC aggiunge `orchestrator_cli poll-once`, senza scheduler né processo persistente.

- La modalità predefinita esegue un solo fetch e una classificazione LocalPolicy, senza claim o scritture locali.
- La preparazione è opt-in tramite `--prepare-task-id TASK_ID`: il comando non sceglie automaticamente tra task eleggibili. Il digest del task e il commit inbox osservati nella scansione iniziale sono confrontati con il secondo intake prima del claim; qualsiasi differenza blocca.
- La preparazione usa il lifecycle già verificato di V1-Z e termina dopo controlli statici/report/preflight. Nessun task code, shell, test del repository, Goose o publisher viene eseguito.
- Budget massimo 120 s, timeout Git per comando 15 s e massimo 100 task per scansione; tutti i subprocess Git sono limitati dal budget residuo.
- Un file stop assoluto esterno al checkout può interrompere l'operazione tra comandi Git. Gli esiti incerti restano da recuperare manualmente.
- Nessun retry, takeover, polling continuo, scheduler, servizio o deployment.

La CI della PR stacked verifica i test sintetici. Nessun test locale o Termux è dichiarato in questa tranche.
