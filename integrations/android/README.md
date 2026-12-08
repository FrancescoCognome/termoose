# Integrazioni Android

Adapter e contratti per Android, Termux:API, calendario, Shizuku/Shevery e bridge di sistema.

Le credenziali, i dati personali e i dettagli host-specifici non vanno versionati. Ogni comando privilegiato richiede permessi espliciti, gestione degli errori e verifica dell'effetto.

## TAB isolated bridge probe

The experimental companion project is in [isolated-agent](isolated-agent/README.md). It contains only an exported, caller-UID-checked ContentProvider and an `android:isolatedProcess=true` ping service. It has no network/storage permissions, no Goose binary, no task execution and no workspace access.

GitHub Actions compiles the debug APK only. It does not install or upload it. A device probe through `/system/bin/content call` requires separate authorization.
