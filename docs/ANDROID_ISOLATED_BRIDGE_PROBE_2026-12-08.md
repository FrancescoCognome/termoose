# Android isolated bridge probe — 8 December 2026

## Result: ContentProvider CLI path blocked

The first Termux invocation failed because the shell could not locate `app_process`. A non-invasive diagnostic confirmed that `/system/bin/app_process` exists as a symlink to executable `app_process64`, while Termux's `PATH` does not include `/system/bin`.

The explicitly authorized retry with the corrected PATH launched `/system/bin/content`, but ActivityManager denied `getContentProviderExternal()` for Termux UID 11243 because it lacks `android.permission.ACCESS_CONTENT_PROVIDERS_EXTERNALLY`. The denial occurs before the provider's `call("ping")` handler; the isolated service was not reached. The `content call` route is therefore blocked under the current app-UID permission model. Do not retry it or attempt to grant Termux the privileged platform permission.

## Alternative implemented: explicit ordered broadcast

The companion app now also exposes an explicit ordered-broadcast entry point:

- Action: `io.termoose.isolatedbridge.PING`
- Receiver: `io.termoose.isolatedbridge.TermuxPingReceiver`
- Android requirement: API 34+ (Android 14+) for `BroadcastReceiver.getSentFromUid()`
- The receiver rejects unordered broadcasts, other actions, caller extras and unsupported API levels.
- It captures the originating UID inside `onReceive`, verifies that the UID maps exclusively to package `com.termux` in the same Android user, and rejects shell/root UIDs.
- Only after that check does it bind to the app-private `android:isolatedProcess=true` service.
- It validates that the returned isolated UID is in Android's isolated UID range and distinct from both Termux and the companion host UID.
- It returns only fixed result markers and UID/PID/protocol metadata through the ordered-broadcast result. No task or arbitrary payload is accepted.

Proposed one-command device probe, **not yet run**:

```sh
PATH=/system/bin:$PATH /system/bin/am broadcast --receiver-foreground -a io.termoose.isolatedbridge.PING -n io.termoose.isolatedbridge.debug/io.termoose.isolatedbridge.TermuxPingReceiver
```

The expected result is `result=0`, `data="isolated_ping_ok"` and extras including sender, host and isolated UID/PID fields. This is a hypothesis pending an explicitly authorized device test; static code and Android build validation cannot establish actual broadcast sender identity or service startup on the device.

## Device test result: broadcast Binder transaction failure

After installing the updated debug APK, the user ran the one explicitly authorized ordered-broadcast command exactly once:

```text
cmd: Failure calling service activity: Failed transaction (2147483646)
```

The `am` client reported a failed Binder transaction while calling Android's `activity` service. No ordered-broadcast result fields (`result`, `data`, or receiver extras) were returned. This output alone does **not** establish whether ActivityManager dispatched the broadcast, whether the receiver started, or whether the isolated service was bound; it is not evidence of success or of a receiver-side rejection.

The one-shot device authorization is consumed. Do not retry the broadcast, the ContentProvider route, or another device-side probe without a new explicit authorization. No Goose process, task, workspace operation, or execution gate was involved; `GOOSE_EXECUTION_GATE_PASSED` remains false.

The next investigation should stay repository-side first: inspect the receiver/service implementation and Android API/CLI contract, and identify a non-invasive way to distinguish a command-to-system-service Binder failure from a receiver/service failure. Any additional device invocation requires a new one-shot authorization.

## Repository-side diagnosis of the Binder error

A targeted review of the exact error string found an established Termux/Android command-line workaround: detach the Android command from the caller's stdin by redirecting stdin from `/dev/null`. Termux maintainers use this pattern when invoking Android package-manager commands, and an Android command-line integration reference documents redirecting standard streams to avoid the same `Failed transaction (2147483646)` symptom. See [Termux issue #31](https://github.com/termux/termux-exec-package/issues/31) and [SimpleSSHD command-line notes](https://www.galexander.org/software/simplesshd/).

This makes an inherited-stdin interaction a plausible explanation for the `am` failure, but it is not confirmed on this device and does not prove that the broadcast was or was not dispatched. The next controlled device check, if separately authorized, should change only stdin handling (`</dev/null`) while preserving stdout/stderr so the ordered-broadcast result remains visible. Do not combine this with changes to the action, receiver, user, permissions or app installation. The previous one-shot authorization is consumed.

## Second authorized device attempt: stdin detached, same Binder failure

The user authorized exactly one retry with standard input redirected from `/dev/null`, leaving the broadcast action and explicit receiver unchanged. The command returned the same output:

```text
cmd: Failure calling service activity: Failed transaction (2147483646)
```

Detaching stdin did not resolve the failure. No ordered-broadcast result fields were returned, so dispatch, receiver startup and isolated-service binding remain unverified. The inherited-stdin hypothesis is not supported by this device result and should no longer be treated as the leading explanation.

Both one-shot device authorizations are consumed. Do not request another command immediately or perform any further device-side invocation without a new explicit authorization. Stop the Termux test loop and continue with repository/source-level investigation only. The failure appears to occur in the `am` client's Binder transaction with the Android `activity` service, before any receiver result is observable; the precise cause remains unknown. No Goose process, task, workspace operation, or execution gate was involved. `GOOSE_EXECUTION_GATE_PASSED` remains false.

## Validation and remaining work

- Add/maintain static tests for manifest exposure, no permissions, API-gated sender UID authentication, same-user/package checks, ordered result handling and the metadata-only isolated service.
- Run repository validation and the Android Gradle build in GitHub Actions.
- Review CI output and code before requesting any device-side test.
- The ContentProvider path remains present for app-native callers but is not the selected Termux CLI route.

## Safety boundary

No Goose process, task, workspace operation, network request, or execution gate was involved. The debug APK remains a minimal IPC probe. This result does not open `GOOSE_EXECUTION_GATE_PASSED`. A new device invocation requires a separate explicit authorization.

## CI evidence

- Android Gradle build: [run #48076501904](https://github.com/FrancescoCognome/termoose/actions/runs/48076501904), completed/success on source head `47832351e72b04d9cae5e8fe4d8c8bd6e08429ee`. The build compiled the debug APK and uploaded artifact `termoose-isolated-bridge-debug-apk` (artifact ID `16175063001`, 809,648 bytes, ZIP SHA-256 `b65b4fe621d5e0c559204a1b4540a1f5ae4b4dbacd9191d343c6fdb6ca07c003`, expires 11 December 2026 14:02:56 UTC).
- Repository validation: [run #48076592604](https://github.com/FrancescoCognome/termoose/actions/runs/48076592604), completed/success on final documentation head `2be11e1b2765400a4a014e679610cf45747bcddf`. Manifest/link/source validation, Android bridge contract tests, router regression tests and TAB worker tests all passed.
- The Android build head differs from the final PR head only by later documentation/index commits; the Android source and manifest were unchanged after the build.

## APK reinstall note

The CI debug APK is signed with the build runner's debug key. If Android refuses an in-place update over a previously installed CI artifact due to a signing-certificate mismatch, uninstall the previous Termoose Isolated Bridge probe app and install the new APK. The probe stores no user data.
