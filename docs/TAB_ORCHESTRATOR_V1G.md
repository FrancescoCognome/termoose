# TAB V1-G — persist audit reports during planning

**Stato:** la CLI `plan` persiste ora un report locale per ogni task classificato, sia `ready-to-claim` sia `blocked`. La persistenza è locale e non crea claim.

## Flusso

`plan_pending_tasks(..., persist_reports=True)` usa il fetch già eseguito per costruire il report:
- task consentito: `report_from_plan`, con task SHA-256, commit inbox, policy ID, plan digest, scope e limiti;
- task bloccato dalla policy: `report_from_blocked_task`, con identità task/policy, scope e reason sintetica non sensibile;
- tutti i controlli approvati ma non eseguiti sono registrati come `not-run`;
- il percorso del report viene restituito nel risultato come `report_path`.

La CLI `python -m coordination.worker.orchestrator_cli ... plan` abilita la persistenza per default. I report vengono creati sotto `.git/tab-reports`, non vengono committati né pubblicati.

## Semantica

Il comando `plan` ora effettua una scrittura locale append-only oltre al fetch remoto. Non effettua claim, checkout, workspace, check, runner, polling, Goose o pubblicazione. Se il report non può essere scritto, il comando fallisce senza creare claim.

I report mantengono i marcatori:
- `execution=not-performed`
- `goose=not-invoked`
- `polling=not-started`
- `publication=not-authorized`

La modalità API `plan_pending_tasks` conserva `persist_reports=False` come default per non introdurre scritture implicite nei chiamanti esistenti; il CLI esplicito abilita la persistenza.

## Test

I test lifecycle verificano report per task ammessi e bloccati, assenza di claim e marcatori non-esecutivi. La CI sulla head PR è il gate per la validazione.
