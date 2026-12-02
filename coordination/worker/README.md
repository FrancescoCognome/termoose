# TAB worker — V1-B–V1-AC

**Stato:** componenti Git-only V1-B–V1-AC e adapter Goose V1-AD sviluppati in branch stacked e ancora in revisione. L'adapter richiede un grant esplicito nella LocalPolicy locale; nessuna invocazione Goose o deployment Termux è implicito.

## Componenti

- **V1-B:** parsing JSON UTF-8 bounded, rifiuto chiavi duplicate, validazione task v1, state machine, lock esclusivo e stato atomico.
- **V1-C:** trasporto Git esplicito e fetch inbox; i vecchi comandi claim/publish che bypassavano il lifecycle sono disabilitati.
- **V1-E–G:** LocalPolicy immutabile caricata da file privato esterno al checkout, planning one-shot e report JSON bounded/append-only.
- **V1-H/I:** workspace snapshot privata da oggetti Git, manifest SHA-256 e diff read-only; symlink, submodule e path non sicuri sono rifiutati.
- **V1-J:** registry di controlli statici trusted: integrità, scope, sintassi Python e JSON. Check sconosciuti sono bloccati, mai eseguiti tramite shell.
- **V1-K/L:** prepare/claim esplicito e check one-shot, entrambi legati a digest e provenienza inbox.
- **V1-M:** secret scan redatto su file modificati con pattern provider ed euristiche entropy; non è uno scanner completo.
- **V1-N:** publication preflight non mutante, vincolato a policy, report, base, manifest, diff e controlli.
- **V1-Z:** pipeline one-shot intake → policy → prepare/claim → controlli statici → publication preflight.
- **V1-Y:** publisher separato che, con `allow_publication: true` nella LocalPolicy locale, crea un singolo commit snapshot, branch dedicato e una draft PR verificata. Non fa merge o push a `main`; esiti incerti richiedono recovery manuale.
- **V1-AB:** test end-to-end sintetico che collega pipeline e publisher su bare remote locale temporaneo con provider PR fittizio. La modifica workspace è una fixture del test harness, non task code.
- **V1-AC:** comando `orchestrator_cli poll-once`. Scansiona l'inbox una sola volta; read-only per default. `--prepare-task-id` seleziona esplicitamente un solo task per claim/prepare. Digest e commit inbox sono confrontati prima del claim. Budget default 120 s, timeout Git 15 s, massimo 100 task, stop file assoluto esterno al checkout. Nessun loop, timer, servizio o scheduler.

## Policy e lifecycle

La policy è fornita dal chiamante locale fidato, non dal task né dal repository remoto. Il task può restringere allowlist e scope, mai ampliarli; i required_checks definiti dalla policy locale restano obbligatori.

Comandi principali:

- `plan`: fetch e classificazione senza claim.
- `prepare TASK_ID`: claim esplicito e workspace privata.
- `check TASK_ID`: soltanto controlli statici trusted sulla workspace.
- `run TASK_ID`: ciclo one-shot fino al publication preflight non mutante.
- `publish TASK_ID`: mutazione remota separata, consentita soltanto con grant locale.
- `poll-once`: una scansione; per default non fa claim. La preparazione richiede `--prepare-task-id TASK_ID`.
- `execute TASK_ID --goose-bin /absolute/path/to/goose`: esegue un solo task con Goose, soltanto se la LocalPolicy esterna al checkout contiene `allow_goose_execution: true` e `expected_android_user_id: 0`. La pubblicazione richiede anche `--publish` e il grant separato `allow_publication: true`.

Esempio di verifica locale:

    python -m coordination.worker.cli validate coordination/templates/task-template.json
    python -m unittest discover -s tests/coordination -p 'test_*.py' -v

## Limiti

- Nessun task code, shell generica, test arbitrario del repository o Goose viene eseguito.
- I controlli dinamici sono assenti: il registry accetta soltanto implementazioni trusted già presenti.
- Il secret scan è euristico e non sostituisce scanner dedicati e review.
- Il publisher è stato esercitato end-to-end soltanto su un bare remote temporaneo e provider fake; nessuna pubblicazione live è stata verificata in questa tranche.
- Il polling è one-shot; scheduler e background service sono disabilitati.
- Il codice non costituisce isolamento OS da processi con lo stesso UID: Goose può accedere a tutto ciò che è accessibile all'utente Termux principale. Questo rischio residuo è accettato per l'early alpha, senza dichiarare il processo sandboxed.
- Restano obbligatori policy locale esplicita, workspace dedicata, task non attendibile, timeout, limiti output, controlli post-esecuzione e pubblicazione separata.
- Nessun task può modificare la policy, scegliere il binario Goose, ampliare lo scope o autorizzare merge/deployment.
- PR #90/#91 e la nuova PR V1-AD sono draft stacked, non mergeate. La CI verde non equivale a test locali o runtime live.
