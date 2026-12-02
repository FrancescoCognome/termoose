# Termoose Agent Bridge (TAB)

TAB coordina incarichi asincroni tra ChatGPT e un worker di sviluppo usando il repository Git come coda persistente, registro degli stati e canale di report.

**Configurazione adottata:** autonomia `supervised`; ogni risultato pubblicabile passa da branch dedicato e draft Pull Request.  
**Stato corrente:** V1-Z pipeline one-shot, V1-Y publisher supervisionato, V1-AB test end-to-end sintetico e V1-AC polling one-shot sono nei branch stacked #90/#91. V1-AD collega il comando one-shot `execute` a Goose nel profilo Termux principale, con grant esplicito LocalPolicy; PR #93 è draft e non integrata. Nessun task remoto o invocazione Goose reale è stata ancora eseguita da TAB.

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
5. **Polling:** `poll-once` scansiona una sola volta l'inbox. È read-only per default; `--prepare-task-id TASK_ID` prepara soltanto il task indicato esplicitamente. Non esiste un loop o scheduler persistente.

La pubblicazione mutante è distinta dalla preparazione e dall'esecuzione. Nessun merge, auto-merge, force-push o push a `main`.

## Stato delle tranche

- **V1-B/C:** worker offline e Git adapter.
- **V1-E–N:** policy locale, planning, report, workspace snapshot/diff, controlli statici trusted, preparazione, check, secret scan e publication preflight.
- **V1-Z:** pipeline one-shot intake → policy → claim/prepare → check → publication preflight.
- **V1-Y:** publisher one-shot branch + draft PR, protetto da grant locale separato.
- **V1-AB:** test end-to-end sintetico pipeline → publisher su bare remote temporaneo e provider PR fittizio; nessun task code o Goose.
- **V1-AC:** polling one-shot supervisionato, budget/timeout/stop file; read-only per default e preparazione solo su task esplicitamente selezionato.
- **V1-AA:** prototipo iniziale basato sul profilo Android secondario ID 10, superato e non deployabile.
- **V1-AD:** executor Goose nel profilo Termux principale. `execute TASK_ID --goose-bin ABSOLUTE_PATH` richiede `allow_goose_execution: true` e `expected_android_user_id: 0` nella LocalPolicy locale. Il token router condiviso viene letto da `~/.config/kai-router/auth.env` senza eseguire il file. Timeout, limiti output/turni e controlli post-esecuzione restano attivi; la pubblicazione è separata e richiede `--publish` più `allow_publication: true`.

## Limiti e gate ancora aperti

- I test #90/#91 dimostrano il comportamento sintetico dei componenti, non un ciclo live su Termux o GitHub.
- La suite di controlli è statica e allowlist; non esegue test arbitrari del repository né codice del task.
- Il secret scan è euristico e richiede ancora review umana.
- `poll-once` non è un servizio: nessun polling in background, scheduler o selezione automatica del task.
- Goose può essere invocato dal comando V1-AD soltanto con grant esplicito nella policy locale. Il processo condivide i permessi del medesimo UID Termux e non è una sandbox; il rischio residuo è accettato per early alpha e documentato.
- Il profilo Android secondario ID 10 è abbandonato: il bootstrap Termux ufficiale non è supportato.
- I branch #90/#91/#93 sono draft stacked e non mergeati. Il publisher reale non è stato provato contro un remote di produzione; il test end-to-end usa solo un bare remote temporaneo e un provider fake.

## Verifiche

Dalla root del repository:

    python -m coordination.worker.cli validate coordination/templates/task-template.json
    python -m unittest discover -s tests/coordination -p 'test_*.py' -v

La CI esegue validator, regressione router e suite TAB. Le prove su Termux, l'uso di credenziali live e ogni deployment sono gate separati e non devono essere simulati come se fossero passati.

## Sicurezza operativa

- La LocalPolicy è locale, immutabile durante il task e conservata fuori dal checkout.
- Task e contenuti remoti sono input non attendibili.
- Claim e pubblicazione sono mutazioni esplicite; esiti incerti richiedono recovery supervisionato, senza retry/takeover automatico.
- Il processo Goose può leggere le risorse e le credenziali accessibili allo stesso UID; questo rischio è esplicitamente accettato in early alpha. La policy locale non rende il processo sandboxed.
- Nessun deployment o modifica a Termux/Android è implicito nel codice o nella CI.
