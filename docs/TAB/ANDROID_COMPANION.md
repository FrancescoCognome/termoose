# TAB — Android companion bridge

**Stato della scheda:** ricostruzione documentale al 17 dicembre 2026; alcune evidenze non sono ancora riconciliate.

## Ruolo e separazione

L'Android companion bridge è un adattatore fixed-purpose separato dal bridge GitHub–Termux. Le operazioni documentate sono `status` e `isolated_probe`; non è un dispatcher di task, non riceve shell o comandi arbitrari e non abilita Goose.

La prova fixed-byte della PR #173 riguarda invece il comando `bridge_smoke_cli.py` eseguito da Termux. Non va usata come prova del trasporto Android companion: sono due percorsi distinti.

## Evidenze disponibili

- `../TAB_ANDROID_TERMUX_AM_FIX_2026-12-09.md` registra i tentativi del 9–10 dicembre. L'ultimo risultato descritto è un timeout senza file di risposta correlato; non è stato inviato alcun task payload e Goose non è stato invocato.
- `coordination/README.md` contiene una nota storica secondo cui una prova read-only su una build companion avrebbe completato il round-trip Python CLI → Activity → Termux RunCommand → isolated service → response writer/file → Python CLI.
- La documentazione disponibile non collega in modo univoco questa seconda affermazione a una receipt, a un artefatto e a una specifica build/PR verificabile nella stessa catena probatoria.

**Stato:** la riuscita del probe companion non viene qui dichiarata né negata. Le due evidenze devono essere riconciliate prima di usare il bridge o aggiornare il suo stato operativo.

## Limiti non superati

- Nessun task payload, dispatch generale o workspace operation è dimostrato da queste prove.
- Nessuna invocazione o esecuzione Goose è autorizzata.
- Il probe fixed-purpose non dimostra isolamento OS del processo Termux né controllo generale dell'egress.
- Una prova Android companion riuscita non equivale al round-trip GitHub → Termux → GitHub.

## Fonti da riconciliare

- `docs/TAB_ANDROID_TERMUX_AM_FIX_2026-12-09.md`
- `coordination/README.md` (nota storica sul probe companion)
- `coordination/worker/android_bridge.py`
- `coordination/worker/android_bridge_transport.py`
- Issue [#145](https://github.com/FrancescoCognome/termoose/issues/145)
- PR Android bridge #140 e #141

Prima di una nuova prova occorre identificare la build esatta, la relativa CI/artefatto, la receipt device e l'autorizzazione one-shot. Nessun retry o deployment è autorizzato da questa scheda.