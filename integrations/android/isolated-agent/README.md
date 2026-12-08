# Termoose Android isolated bridge — probe only

This is a minimal, non-production Android companion-app probe. It does **not** contain Goose, a model client, workspace access, task intake, file I/O, network access, shell, or subprocess support.

## Purpose

Verify that Termux can invoke an explicit companion-app broadcast while preserving its app UID, and that the companion app can bind to a service declared with `android:isolatedProcess="true"` and observe a distinct Android isolated UID.

The exported receiver accepts exactly one ordered action, `io.termoose.isolatedbridge.PING`, with no extras. On Android 14/API 34 or later it authenticates the originating broadcast UID using `BroadcastReceiver.getSentFromUid()`, then checks that the UID belongs exclusively to `com.termux` in the same Android user. It does not trust a caller-supplied package or UID. The receiver binds to the app-private isolated service and returns only UID/PID/protocol metadata in the ordered-broadcast result.

The original exported ContentProvider remains a separate probe surface, but the `content call` CLI path is blocked on this device because Android requires `ACCESS_CONTENT_PROVIDERS_EXTERNALLY` before it dispatches the provider call. The broadcast path does not use that API.

## Build

GitHub Actions compiles the debug APK and runs static capability-contract tests. It does not install the APK or run device tests.

## Device probe — requires separate authorization

After a separately authorized install/test, invoke from Termux:

```bash
out="$(PATH=/system/bin:$PATH /system/bin/am broadcast --receiver-foreground -a io.termoose.isolatedbridge.PING -n io.termoose.isolatedbridge.debug/io.termoose.isolatedbridge.TermuxPingReceiver 2>&1 </dev/null)"; printf '%s\\n' "$out"
```

The command must capture stdout and stderr in command substitution, not merely redirect stdin: Termux's PTY can cause Android system commands to fail with `Failed transaction (2147483646)`. See [Termux issue #5397](https://github.com/termux/termux-app/issues/5397). The corrected probe has **not** been run on-device; a separate one-shot authorization is required.

Expected output is an ordered-broadcast result with `result=0`, `data="isolated_ping_ok"` and extras including `sender_uid`, `host_uid`, `isolated_uid`, `isolated_pid`, `uid_is_distinct=true` and `uid_is_android_isolated_range=true`. These values are expected, not observed. An unauthorized caller, unordered broadcast, unsupported Android version or failed isolated service returns a nonzero result and a fixed error marker.

## Reinstall note


The CI debug APK uses the runner's debug signing key. If Android refuses to install it as an update over an earlier CI-built probe APK because the signatures differ, uninstall the previous **Termoose Isolated Bridge** probe app first, then install the new APK. The probe stores no user data.

## Security boundary

- No `INTERNET`, storage, package-install or privileged permissions are declared.
- The receiver accepts only the explicit ping action, an ordered broadcast and no caller-supplied extras.
- The sender UID is obtained from Android's broadcast metadata and checked against the exclusive `com.termux` UID/package mapping and same Android user.
- The isolated service exposes only a ping response; no task payload, file descriptor, provider credential or workspace path is accepted.
- No Goose binary, model client, task intake, workspace tools, shell or subprocess support exists.
- This probe does not establish that the current Goose CLI can run in the isolated process. PR #139 records why that path is NO-GO.
