# TAB — storico del piano Goose su utente Android secondario

**Stato:** piano superato e non operativo. Non installare né usare Termux/Goose nel profilo Android secondario per TAB.

Il piano D-024 prevedeva un executor nel profilo Android user ID 10. Il bootstrap ufficiale Termux nel profilo secondario non è completabile sul dispositivo, quindi questa opzione è stata abbandonata. Le evidenze storiche e i riferimenti upstream sono conservati nel documento [TAB_TERMUX_ANDROID_SECONDARY_USER_BOOTSTRAP_BLOCKER.md](TAB_TERMUX_ANDROID_SECONDARY_USER_BOOTSTRAP_BLOCKER.md).

## Decisione corrente

Per l'early alpha TAB usa Goose direttamente nel profilo Termux principale (Android user ID 0), senza container, VM, PRoot, fork Termux o runner remoto. Il processo condivide i permessi del medesimo UID e non è una sandbox. Il rischio residuo è accettato per questa fase.

Il prototipo V1-AA richiedeva user ID 10 e rimaneva hard-disabled. È sostituito dall'adapter V1-AD nella PR draft stacked su V1-AC, che:
- accetta soltanto user ID 0;
- richiede `allow_goose_execution: true` e `expected_android_user_id: 0` nella LocalPolicy locale;
- esegue un task esplicitamente selezionato, una sola volta;
- mantiene limiti di tempo/output/turni e controlli post-esecuzione;
- non avvia polling o retry;
- mantiene la pubblicazione separata e limitata a branch/draft PR.

La scelta non autorizza deployment, modifica della policy locale, invocazione Goose o task remoto automatico. I controlli e i limiti sono descritti in [TAB_GOOSE_SECURITY_GATE.md](TAB_GOOSE_SECURITY_GATE.md) e [TAB_GOOSE_PRIMARY_TERMUX_EXECUTOR.md](TAB_GOOSE_PRIMARY_TERMUX_EXECUTOR.md).


## Stato aggiornato — 7 dicembre 2026

Il percorso V1-AD non è più descritto soltanto dalla PR #93: gate d'invocazione, controlli metadata, smoke sintetico, diagnostica e correzioni provider sono consolidati nella PR draft #122. La catena upstream #91 → #93 → #94 → #95 → #96 → #97–#106 → #111 → #114 → #117 → #122 è riallineata tramite merge commit non-forzati; tutte le PR restano draft e non mergeate. La PR #122 resta stacked, non va retargettata su `main`. I gate d'invocazione e d'esecuzione restano chiusi e il profilo Android secondario ID 10 resta escluso.


---

## Stato live aggiornato — 7 dicembre 2026

La catena TAB Goose è stata riallineata con merge commit non-forzati: #91 → #93 → #94 → #95 → #96 → #97–#106 → #111 → #114 → #117 → #122. Le PR della catena restano open/draft/non-merged; nessuna è stata retargettata su `main`.

La PR [#122](https://github.com/FrancescoCognome/termoose/pull/122) usa come base la head #117 `9c9c1f52ab4ad3c3cfee526d4836030233d6c983`. La head aggiornata #122 è `cf3f2bc794d471d50e09bd566fe666662abca14b`; compare base → head 44 ahead / 0 behind. CI sulla head esatta:
- push [#47785672926](https://github.com/FrancescoCognome/termoose/actions/runs/47785672926): success;
- pull_request [#47785682648](https://github.com/FrancescoCognome/termoose/actions/runs/47785682648): success.
- Repository validator: 227 file tracciati, 71 Python, 8 shell; router regression superata; TAB worker **222/222 test superati**.

L'integrazione conserva polling bounded foreground read-only (#91), recovery claim read-only (#106), profilo temporaneo e harness sintetico (#111/#114), gate d'invocazione (#115), diagnostica bounded e correzioni endpoint/CA-TLS (#117 e contenuti consolidati in #122). Il workaround keyring della #118 resta escluso perché inefficace sul dispositivo.

`GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano distinti e chiusi. I flag CLI e la LocalPolicy non possono aprirli. Nessuna invocazione Goose, metadata preflight, synthetic smoke, task remoto, deployment o modifica runtime Termux/Android è stata eseguita nel riallineamento. La CI verde non equivale a review o autorizzazione.
