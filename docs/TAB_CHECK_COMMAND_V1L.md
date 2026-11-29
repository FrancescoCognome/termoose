# TAB V1-L — comando check per workspace preparate

**Stato:** aggiunge un comando one-shot che carica lo stato locale di un task già claimed/prepared, verifica task e plan digest, ricostruisce il receipt workspace e invoca esclusivamente la registry statica V1-J, incluso il secret-scan redatto obbligatorio V1-M.

## Flusso

`check_prepared_task`:
1. verifica il file di stato locale privato in `.git/tab-state`;
2. rifetch inbox e confronta task SHA-256 e commit inbox esatto;
3. ricalcola il piano con la policy locale corrente e confronta plan digest/base ref;
4. ricostruisce il receipt workspace da stato locale;
5. verifica manifest e filesystem e rileva il diff V1-I;
6. esegue soltanto i check built-in V1-J;
7. scrive un report append-only e aggiorna lo stato a `checks-passed`, `checks-failed` o `checks-blocked`.

## CLI

`python -m coordination.worker.orchestrator_cli --repo /path/to/checkout --policy /absolute/local/policy.json check TAB-YYYYMMDD-NNN`

Exit code 0 solo quando il report ha status `passed`; exit code 1 per check failed/blocked; exit code 2 per errore di lifecycle o stato incoerente.

## Confini

Nessun claim nuovo, retry, polling, task code, shell, script repository, test dinamico o Goose. Il comando legge workspace e task, scrive report e stato locali. Se il task inbox o la policy sono cambiati, il check viene bloccato e richiede recovery manuale.

I parser Python/JSON restano bounded ma in-process: nessun hard CPU timeout e nessun isolamento OS. Non è un runner di task né un gate di sicurezza OS.

Il check locale richiede che `secret-scan` sia required dalla policy. I findings riportano solo path/line/rule, mai il valore; scanner euristico non esaustivo.
