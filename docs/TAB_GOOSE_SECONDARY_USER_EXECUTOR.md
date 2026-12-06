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

Il percorso V1-AD non è più descritto soltanto dalla PR #93: gate d'invocazione, controlli metadata, smoke sintetico, diagnostica e correzioni provider sono consolidati nella PR draft #122. La catena upstream conserva un blocker di divergenza (#93 rispetto alla head corrente #91: 60 ahead / 12 behind); la PR #122 non è pronta per merge autonomo su `main`. I gate d'invocazione e d'esecuzione restano chiusi e il profilo Android secondario ID 10 resta escluso.
