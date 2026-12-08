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

## Initial Binder-error hypothesis (superseded)

The first repository-side hypothesis was that redirecting stdin from `/dev/null` might avoid the Binder failure. This was incomplete: the second authorized attempt detached stdin but left stdout and stderr attached to Termux's PTY, and returned the same error. That attempt did not validate the proposed PTY workaround.

## Second authorized device attempt: stdin detached, same Binder failure

The user authorized exactly one retry with standard input redirected from `/dev/null`, leaving the broadcast action and explicit receiver unchanged. The command returned the same output:

```text
cmd: Failure calling service activity: Failed transaction (2147483646)
```

Detaching stdin did not resolve the failure. No ordered-broadcast result fields were returned, so dispatch, receiver startup and isolated-service binding remain unverified. The inherited-stdin hypothesis is not supported by this device result and should no longer be treated as the leading explanation.

Both one-shot device authorizations are consumed. Do not request another command immediately or perform any further device-side invocation without a new explicit authorization. Stop the Termux test loop and continue with repository/source-level investigation only. The failure appears to occur in the `am` client's Binder transaction with the Android `activity` service, before any receiver result is observable; the precise cause remains unknown. No Goose process, task, workspace operation, or execution gate was involved. `GOOSE_EXECUTION_GATE_PASSED` remains false.

## Updated diagnosis: Termux PTY versus anonymous pipes

A more exact match was found in [termux/termux-app issue #5397](https://github.com/termux/termux-app/issues/5397), opened 24 October 2026. It reports the same `Failed transaction (2147483646)` failure when Android system commands are launched from Termux. A Termux maintainer explains that `pm`, `am` and similar commands cannot read/write the PTY owned by Termux, but work when their standard streams use anonymous pipes. The issue's working form captures both stdout and stderr in command substitution while redirecting stdin from `/dev/null`:

```sh
out="$(/system/bin/pm list packages --user 0 2>&1 </dev/null)"
echo "$out"
```

This is materially different from the prior retry: redirecting stdin alone leaves stdout and stderr connected to the terminal PTY. It provides a strong, source-backed explanation for the repeated error, but does not yet prove the broadcast is dispatched on this device.

Corrected one-shot probe, **not run; requires a new explicit user authorization**:

```sh
out="$(PATH=/system/bin:$PATH /system/bin/am broadcast --receiver-foreground -a io.termoose.isolatedbridge.PING -n io.termoose.isolatedbridge.debug/io.termoose.isolatedbridge.TermuxPingReceiver 2>&1 </dev/null)"; printf '%s\\n' "$out"
```

The command captures `am` stdout and stderr into a pipe-backed shell variable and prints the captured result only after `am` exits. This keeps the Android command's standard streams off Termux's PTY while preserving the ordered-broadcast result for inspection. Do not execute it until the user separately authorizes one more attempt. No additional device-side test is currently authorized.

## New device result: broadcast denied for implicit current-user selector

The user subsequently ran the explicitly authorized pipe-backed command. The Binder transaction failure did not recur; `am` reached its broadcast command handler and printed the intent, followed by:

```text
java.lang.SecurityException: Permission Denial: broadcast asks to run as user -2 but is calling from uid u0a1243; this requires android.permission.INTERACT_ACROSS_USERS_FULL or android.permission.INTERACT_ACROSS_USERS
```

This is a distinct failure from the PTY/Binder transaction issue. The command's default user selector resolves to Android user `-2` (current user), while the Termux app UID is `u0a1243` in user 0. ActivityManager rejects the cross-user request because Termux does not hold either privileged cross-user permission. The output shows that the CLI reached `runSendBroadcast`; it does not show that the receiver was dispatched or started.

The next candidate command must target the same Android user explicitly, using `--user 0`, rather than asking ActivityManager to resolve user `-2`. This is a proposed correction only; **the previous one-shot authorization is consumed, and the command has not been run**:

```sh
out="$(PATH=/system/bin:$PATH /system/bin/am broadcast --user 0 --receiver-foreground -a io.termoose.isolatedbridge.PING -n io.termoose.isolatedbridge.debug/io.termoose.isolatedbridge.TermuxPingReceiver 2>&1 </dev/null)"; printf '%s\\n' "$out"
```

Do not retry without a new explicit one-shot authorization. Do not request or grant `INTERACT_ACROSS_USERS` or `INTERACT_ACROSS_USERS_FULL`; the intended fix is to address the broadcast to user 0, not to broaden Termux privileges. No receiver result, isolated UID/PID, Goose process, task, workspace operation, or execution-gate transition has been observed. `GOOSE_EXECUTION_GATE_PASSED` remains false.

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


## Device result: ordered broadcast reaches receiver but sender authentication rejects it

After the previous cross-user error, the user authorized exactly one invocation with `--user 0`, anonymous-pipe stdout/stderr capture, and stdin redirected from `/dev/null`. The command completed and returned:

```text
Broadcasting: Intent { act=io.termoose.isolatedbridge.PING flg=0x10400000 cmp=io.termoose.isolatedbridge.debug/io.termoose.isolatedbridge.TermuxPingReceiver }
Broadcast completed: result=1, data="unauthorized_sender"
```

This is materially different from the earlier command-side failures: ActivityManager dispatched the ordered broadcast and the receiver returned its explicit `unauthorized_sender` result. In the inspected receiver implementation, that result is set when `isTermuxUid(context, getSentFromUid())` returns false. Therefore the request passed the earlier CLI/PTTY and user-selection barriers, but the receiver rejected the sender before binding to `IsolatedProbeService`. No isolated UID/PID or protocol result was produced.

The current authentication predicate rejects non-positive, shell and root UIDs; requires the sender UID's Android user to equal the companion app's user; and requires `PackageManager.getPackagesForUid(uid)` to return exactly one package, `com.termux`. The device output does not reveal the sender UID or which predicate failed. It is not yet justified to conclude whether `getSentFromUid()` returned an unexpected UID, the UID-to-package mapping contains additional packages, or the user comparison failed.

**No retry is authorized.** The one-shot authorization for the `--user 0` broadcast is consumed. Continue repository-side investigation first. The next safe step is to improve privacy-safe rejection diagnostics in the receiver (finite reason codes for invalid UID, shell/root, user mismatch, package lookup empty/multiple/mismatch), and add unit/static tests for those branches. Do not weaken sender authentication or accept shell/root merely to make the probe pass. A further device test, after a reviewed APK build, requires a new explicit one-shot authorization.

No isolated service binding, Goose process, task, workspace operation, credential access, or execution-gate transition has been observed. `GOOSE_EXECUTION_GATE_PASSED` remains false.


## Repository-only follow-up: finite sender rejection diagnostics

To identify the failed authentication predicate without exposing the raw sender UID or package list, the receiver was changed to return one of a closed set of static result strings:

- `sender_uid_unavailable`
- `sender_privileged_uid`
- `sender_user_mismatch`
- `sender_package_lookup_failed`
- `sender_uid_unmapped`
- `sender_uid_shared`
- `sender_package_mismatch`

A null result from the helper means the sender passed the existing strict Termux check. The receiver still rejects shell/root, still requires the same Android user and an exclusive one-package mapping to `com.termux`, and still does not expose UID values or package names. No authentication condition was relaxed.

Implementation commit: `16e6eb62df4ab0163038362c04e70ef997b1b981`. Static contract tests were extended for every finite rejection reason and the no-raw-UID diagnostic contract; test commit: `03c34373e1cdbd2da034c74687fe598f6f73f03f`. GitHub Actions validation/build for this new head must pass before producing or installing another APK. The previous APK cannot return the new reason codes.

This is repository-only work. The previous device authorization is consumed; do not invoke the broadcast again until CI has been reviewed, a new APK is available, and the user explicitly authorizes one new attempt. No Goose/task/workspace or execution-gate activity.


## CI passed for sender diagnostics; rebuilt debug APK available

The finite-reason receiver implementation was compiled successfully by Android isolated bridge workflow [run #48088384693](https://github.com/FrancescoCognome/termoose/actions/runs/48088384693), on source commit `16e6eb62df4ab0163038362c04e70ef997b1b981`. All Android SDK/Gradle setup, debug APK build and artifact upload steps completed successfully.

Artifact:
- Name: `termoose-isolated-bridge-debug-apk`
- Artifact ID: `16180473341`
- Size: 809,796 bytes
- SHA-256: `3da56b809b56ed32f0f42d6e3d6ce9e6c1696e16ac5db9034ff9d31261a1c37f`
- Expires: 11 December 2026 15:03:38 UTC
- Download through the workflow run's Artifacts section: https://github.com/FrancescoCognome/termoose/actions/runs/48088384693

The repository validation workflow [run #48088432562](https://github.com/FrancescoCognome/termoose/actions/runs/48088432562) also completed successfully on documentation head `459ee53ba24f695812df0d1bb6c10a80a2555acf`. Manifest/schema/link/source validation, Android isolated bridge capability contract tests (including all finite rejection codes), router regressions and all TAB worker tests passed.

The Android APK was built from the source commit containing the receiver change. Subsequent commits before the validation head changed only tests and documentation; no Android source or manifest changed after the APK build. Therefore the artifact contains the new sender rejection codes and is covered by the passing static contract suite.

**Device-side next step:** install this APK over the previous debug build (if Android refuses an update because of signing mismatch, uninstall the previous probe APK and install this one; it stores no user data). Then stop and obtain a fresh explicit one-shot authorization before running the exact same `--user 0` pipe-backed broadcast command. The new response should distinguish the failed predicate using one of the finite codes. No further device command is authorized by this CI result.
