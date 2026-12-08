# Integrazioni Android

Adapter e contratti per Android, Termux:API, calendario, Shizuku/Shevery e bridge di sistema.

Le credenziali, i dati personali e i dettagli host-specifici non vanno versionati. Ogni comando privilegiato richiede permessi espliciti, gestione degli errori e verifica dell'effetto.

## TAB isolated bridge probe

The experimental companion project is in [isolated-agent](isolated-agent/README.md). It contains a minimal exported ContentProvider, an explicit ordered-broadcast receiver that authenticates Termux's originating UID on Android 14+, and an app-private `android:isolatedProcess=true` ping service.

It has no network/storage permissions, Goose binary, task execution, workspace access, shell or subprocess support. GitHub Actions compiles and statically validates the debug APK; it does not install it or run device tests. The Termux CLI `content call` route is blocked by Android's external-provider permission check; the documented broadcast probe requires separate device-test authorization.
