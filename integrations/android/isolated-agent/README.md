# Termoose Android isolated bridge — probe only

This is a minimal, non-production Android companion-app probe. It does **not** contain Goose, a model client, workspace access, task intake, file I/O, network access, shell, or subprocess support.

## Purpose

Verify two assumptions before designing a Binder-native agent:

1. Termux can invoke an exported ContentProvider using Android's `/system/bin/content call` while retaining its app UID.
2. The provider can bind to a service declared with `android:isolatedProcess="true"` and observe a distinct Android isolated UID.

The provider accepts exactly one method, `ping`. It authenticates the Binder caller UID by checking that the UID belongs to package `com.termux`; it does not trust a caller-supplied package name. The isolated service returns only its UID, PID and protocol version.

## Build

The GitHub Actions workflow builds the debug APK. It does not install or upload the APK and does not run device tests.

## Device probe — not yet authorized or executed

After a separate approval to install and test the companion app, the one-command probe would be:

```bash
/system/bin/content call --uri content://io.termoose.isolatedbridge.bridge --method ping
```

Expected fields include `caller_uid`, `host_uid`, `isolated_uid`, `uid_is_distinct=true` and `uid_is_android_isolated_range=true`. These are expected values, not observed results.

## Security boundary

- No `INTERNET`, storage, package-install or privileged permissions are declared.
- The provider is exported because Termux is a separate app; every supported method must perform its own caller UID check.
- No task payload, file descriptor, provider credential or workspace path is accepted.
- The isolated service exposes only a ping response.
- This probe does not establish that the current Goose CLI can run in the isolated process. PR #139 records why that path is NO-GO.
