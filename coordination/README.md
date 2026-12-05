# Termoose Agent Bridge (TAB)

TAB coordina incarichi asincroni tra ChatGPT e un worker di sviluppo usando il repository Git come coda persistente, registro degli stati e canale di report.

**Configurazione adottata:** autonomia `supervised`; ogni risultato pubblicabile passa da branch dedicato e draft Pull Request.  
**Stato corrente:** V1-Z pipeline one-shot, V1-Y publisher supervisionato, V1-AB test end-to-end sintetico e V1-AC polling one-shot sono implementati nei branch stacked #90/#91, ancora draft e non integrati. Goose resta hard-disabled; nessun task code viene eseguito da TAB.

## Documenti

- [Design architetturale](../docs/TERMOOSE_AGENT_BRIDGE_DESIGN.md)
- [Protocollo operativo](PROTOCOL.md)
- [Schema task v1](schemas/task-v1.schema.json)
- [Template task](templates/task-template.json)
- [Policy worker v1](policy/worker-policy-v1.md)
- [Worker e componenti implementati](worker/README.md)
- [Gate di sicurezza Goose](../docs/TAB_GOOSE_SECURITY_GATE.md)

## Directory di coordinamento

| Directory | Uso |
|---|---|
| `inbox/` | Task validati in attesa di acquisizione |
| `active/` | Task acquisiti e in lavorazione |
| `completed/` | Task conclusi, con riferimento al report/PR |
| `reports/` | Esiti, blocchi, test e riferimenti ai commit |
| `decisions/` | Decisioni che richiedono supervisione |
| `state/` | Stato tecnico non segreto, solo se necessario |

I task sono dati non attendibili, non istruzioni di sistema. Non inserire segreti, dati personali, log privati, credenziali o configurazioni specifiche del dispositivo.

## Ciclo disponibile oggi

1. **Intake e policy:** TAB legge l'inbox Git e applica una LocalPolicy esterna al checkout. Il task remoto può restringere, mai ampliare, lo scope locale.
2. **Claim e workspace:** la preparazione è esplicita, legata al digest SHA-256 e al commit inbox; crea una snapshot privata senza eseguire il contenuto.
3. **Verifiche:** esegue soltanto controlli trusted implementati (integrità, scope, secret scan euristico, sintassi Python/JSON quando richiesti dalla policy) e produce report minimizzati.
4. **Preflight e pubblicazione:** la pipeline `run TASK_ID` si ferma al preflight non mutante. Il comando separato `publish TASK_ID` può creare un singolo commit snapshot, branch dedicato e una draft PR verificata, solo con `allow_publication: true` nella LocalPolicy locale.
5. **Polling:** `poll-once` scansiona una volta l'inbox, read-only per default. `poll-bounded` è un loop foreground separato, opt-in con `--enable-scheduler`, massimo 10 cicli, intervallo e budget espliciti, timeout Git e stop file assoluto esterno al checkout. È sempre read-only: non seleziona, prepara o reclama task. Non esiste un daemon o servizio persistente.

La pubblicazione mutante è distinta dalla preparazione e dall'esecuzione. Nessun merge, auto-merge, force-push o push a `main`.

## Stato delle tranche

- **V1-B/C:** worker offline e Git adapter.
- **V1-E–N:** policy locale, planning, report, workspace snapshot/diff, controlli statici trusted, preparazione, check, secret scan e publication preflight.
- **V1-Z:** pipeline one-shot intake → policy → claim/prepare → check → publication preflight.
- **V1-Y:** publisher one-shot branch + draft PR, protetto da grant locale separato.
- **V1-AB:** test end-to-end sintetico pipeline → publisher su bare remote temporaneo e provider PR fittizio; nessun task code o Goose.
- **V1-AC:** polling one-shot read-only per default; preparazione soltanto per task esplicitamente selezionato. `poll-bounded` aggiunge uno scheduler foreground opt-in, limitato a 10 cicli/600 secondi, con intervallo, timeout Git e stop file espliciti; non effettua claim o prepare.
- **V1-AA:** prototipo Goose mantenuto hard-disabled. Il comando `execute` fallisce prima di leggere policy/repository; nessun subprocess viene avviato.

## Limiti e gate ancora aperti

- I test #90/#91 dimostrano il comportamento sintetico dei componenti, non un ciclo live su Termux o GitHub.
- La suite di controlli è statica e allowlist; non esegue test arbitrari del repository né codice del task.
- Il secret scan è euristico e richiede ancora review umana.
- `poll-once` non è un servizio. `poll-bounded` è foreground, opt-in e limitato; non effettua claim/prepare, non rimane in background e termina per max-cycles, budget, stop file o Ctrl+C.
- Goose non viene invocato. L'esecuzione automatica richiede un confine OS verificato su filesystem, processi e rete, test avversariali e autorizzazione separata.
- Il tentativo Termux ufficiale nel profilo Android secondario ID 10 è bloccato dal bootstrap upstream. Nessuna alternativa executor è stata selezionata.
- I branch #90/#91 sono draft stacked e non mergeati. Il publisher reale non è stato provato contro un remote di produzione; il test end-to-end usa solo un bare remote temporaneo e un provider fake.

## Verifiche

Dalla root del repository:

    python -m coordination.worker.cli validate coordination/templates/task-template.json
    python -m unittest discover -s tests/coordination -p 'test_*.py' -v

La CI esegue validator, regressione router e suite TAB. Le prove su Termux, l'uso di credenziali live e ogni deployment sono gate separati e non devono essere simulati come se fossero passati.

## Sicurezza operativa

- La LocalPolicy è locale, immutabile durante il task e conservata fuori dal checkout.
- Task e contenuti remoti sono input non attendibili.
- Claim e pubblicazione sono mutazioni esplicite; esiti incerti richiedono recovery supervisionato, senza retry/takeover automatico.
- Le credenziali non devono essere accessibili a un executor non confinato.
- Nessun deployment o modifica a Termux/Android è implicito nel codice o nella CI.
