# Termoose Agent Bridge (TAB)

TAB coordina incarichi asincroni tra ChatGPT e un worker di sviluppo usando il repository Git come coda persistente, registro degli stati e canale di report.

**Configurazione adottata:** autonomia `supervised`; ogni risultato pubblicabile passa da branch dedicato e draft Pull Request.  
**Stato corrente (4 dicembre 2026):** V1-Z pipeline one-shot, V1-Y publisher supervisionato, V1-AB test end-to-end sintetico, V1-AC polling one-shot e V1-AD adapter Goose hard-disabled sono nella catena stacked #90/#91/#93. Le PR #94–#105 aggiungono diagnostica e hardening di inbox, workspace, preflight e configurazione Goose; la PR #106, stacked su #105, aggiunge l'ispezione read-only dei claim orfani e degli esiti incerti. Le PR TAB #90, #91 e #93–#106 restano open/draft/non-merged. La catena iniziale #43→#46 è ancora draft: #43 è diverged da main (26 ahead/11 behind), mentre #44–#46 sono lineari rispetto alla rispettiva base stacked. La head #106 `e19edbe552200836cc7a5ac6d2c7472db32e003c` ha CI push #951 e pull_request #952 success (router 102/102, TAB 192/192). Il kill switch Goose resta chiuso; nessun task remoto o invocazione Goose reale è stata eseguita da TAB.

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
5. **Polling:** `poll-once` scansiona una sola volta l'inbox. È read-only per default; `--prepare-task-id TASK_ID` prepara soltanto il task indicato esplicitamente. `poll-bounded` offre un loop foreground separato, opt-in con `--enable-scheduler`, massimo 10 cicli, intervallo 1–300 s, budget 1–600 s, timeout Git 1–30 s e stop file assoluto esterno al checkout. Rimane read-only: non prepara né reclama task. Nessun daemon o servizio persistente.

La pubblicazione mutante è distinta dalla preparazione e dall'esecuzione. Nessun merge, auto-merge, force-push o push a `main`.

## Stato delle tranche

- **V1-B/C:** worker offline e Git adapter.
- **V1-E–N:** policy locale, planning, report, workspace snapshot/diff, controlli statici trusted, preparazione, check, secret scan e publication preflight.
- **V1-Z:** pipeline one-shot intake → policy → claim/prepare → check → publication preflight.
- **V1-Y:** publisher one-shot branch + draft PR, protetto da grant locale separato.
- **V1-AB:** test end-to-end sintetico pipeline → publisher su bare remote temporaneo e provider PR fittizio; nessun task code o Goose.
- **V1-AC:** `poll-once` supervisionato e read-only per default; preparazione soltanto per task esplicitamente selezionato. `poll-bounded` aggiunge un loop foreground opt-in limitato a 10 cicli, con intervallo, budget, timeout Git e stop file espliciti; non effettua claim o prepare.
- **V1-AA:** prototipo iniziale basato sul profilo Android secondario ID 10, superato e non deployabile.
- **V1-AD:** adapter Goose nel profilo Termux principale, mantenuto dormiente. `GOOSE_EXECUTION_GATE_PASSED = False` blocca CLI, API e preflight prima di policy load, accesso Git o subprocess. Un futuro gate pass richiederà anche autorizzazione one-shot del supervisore, presa d'atto del rischio same-UID e grant LocalPolicy indipendente. Il token router condiviso non viene letto né iniettato.

## Limiti e gate ancora aperti

- I test #90/#91 dimostrano il comportamento sintetico dei componenti, non un ciclo live su Termux o GitHub.
- La suite di controlli è statica e allowlist; non esegue test arbitrari del repository né codice del task.
- Il secret scan è euristico e richiede ancora review umana.
- `poll-once` non è un servizio. `poll-bounded` è foreground, opt-in e limitato; non effettua claim/prepare, non rimane in background e termina per max-cycles, budget, stop file o Ctrl+C.
- Goose non può essere invocato da TAB: il kill switch statico è chiuso. Il processo same-UID non è una sandbox. L'accettazione informata del 3 dicembre riguarda soltanto un eventuale test sintetico controllato, non task reali o uso continuativo.
- Il profilo Android secondario ID 10 è abbandonato: il bootstrap Termux ufficiale non è supportato.
- La PR #106 aggiunge `inspect-recovery TASK_ID`, comando read-only che confronta la receipt locale con il ref claim remoto; anomalie richiedono revisione umana e non attivano recovery, retry o takeover.
- Le PR #90/#91/#93–#107 sono draft stacked e non mergeate. Il publisher reale non è stato provato contro un remote di produzione; il test end-to-end usa solo un bare remote temporaneo e un provider fake. Le PR #103–#105 hanno CI push/pull_request verde (rispettivamente #912/#913, #927/#928 e #932–#934). Le PR #96–#98 hanno anche test Termux su clone separati; le PR #103–#105 sono state verificate con suite Termux complete su clone separati.

## Verifiche

Dalla root del repository:

    python -m coordination.worker.cli validate coordination/templates/task-template.json
    python -m unittest discover -s tests/coordination -p 'test_*.py' -v

La CI esegue validator, regressione router e suite TAB. Le prove su Termux, l'uso di credenziali live e ogni deployment sono gate separati e non devono essere simulati come se fossero passati.

## Sicurezza operativa

- La LocalPolicy è locale, immutabile durante il task e conservata fuori dal checkout.
- Task e contenuti remoti sono input non attendibili.
- Claim e pubblicazione sono mutazioni esplicite; esiti incerti richiedono recovery supervisionato, senza retry/takeover automatico.
- Il processo Goose potrebbe leggere le risorse e le credenziali accessibili allo stesso UID; l'accettazione informata ricevuta il 3 dicembre è limitata a un eventuale test sintetico controllato e non apre il gate. Il kill switch resta chiuso.
- Nessun deployment o modifica a Termux/Android è implicito nel codice o nella CI.
