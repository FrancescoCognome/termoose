# TAB V1-F — audit report primitives

**Stato:** implementate primitive di report JSON bounded e append-only. Non sono ancora collegate automaticamente al lifecycle CLI e non attestano controlli runtime.

## Contratto

- Schema: `TAB-audit-report-v1`.
- Correlazione: task ID, SHA-256 del task, commit inbox, policy ID e digest del piano.
- Scope: pattern include locali, include del task e pattern esclusi.
- Limiti: massimo file, durata e output dalla policy locale.
- Check: ID, stato enumerato e riepilogo breve (massimo 240 caratteri); non vengono accettati stdout/stderr o payload arbitrari.
- Stati ammessi: `passed`, `failed`, `blocked`, `skipped`, `not-run`.
- Il report dichiara sempre `execution=not-performed`, `goose=not-invoked`, `polling=not-started`, `publication=not-authorized`.

## Persistenza

`write_report(repository, report)` scrive un nuovo JSON sotto `.git/tab-reports/`:
- directory privata 0700, posseduta dall'UID corrente;
- file creato esclusivamente, senza sovrascrittura, con permessi 0600;
- limite 64 KiB e flush/fsync;
- `.git` deve essere una directory reale, non symlink, posseduta dall'utente e non scrivibile da gruppo/altri.

I report sono append-only. Una collisione o un report preesistente non viene sovrascritto; richiede una nuova emissione o ispezione manuale. Non sono ancora integrati in `plan_pending_tasks`, `claim_task` o nella CLI: il chiamante deve invocare esplicitamente `report_from_plan` e `write_report`.

## Test

`tests/coordination/test_report.py` verifica il contratto non-esecutivo, i limiti dei riepiloghi, la persistenza privata, la non-sovrascrittura e il rifiuto di un `.git` symlink.

## Limiti

Queste primitive non costituiscono un runner, uno scanner segreti, un workspace isolato o una prova di esecuzione. Non avviano Goose, polling o pubblicazione. La prossima tranche deve collegare i report al lifecycle senza introdurre output grezzo, poi implementare controlli statici trusted e workspace senza checkout/filtri/hooks non controllati.
