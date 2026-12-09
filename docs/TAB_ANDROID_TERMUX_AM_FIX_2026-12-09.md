# TAB Android bridge — Termux Activity manager correction — 2026-12-09

## Root cause

The device probe returned:

```text
java.lang.SecurityException: Permission Denial: package=com.android.shell does not belong to uid=11243
```

The previous transport called `/system/bin/am`. This system binary attributes the request to `com.android.shell`, which is not the package identity of the Termux app UID. The device therefore rejects Activity launch before the companion receives the intent.

## Corrected approach

Termux ships its own Activity manager implementation at `$PREFIX/bin/am`. It performs Activity Manager Binder calls in the Termux app process identity rather than invoking the privileged system shell wrapper. The transport now calls the fixed path:

```text
/data/data/com.termux/files/usr/bin/am
```

and sets `PREFIX` plus a bounded PATH containing the Termux bin directory and `/system/bin`. The intent remains explicit and fixed-purpose; the component, action, extras, allowlist, nonce/TTL, response file checks, and lock behavior are unchanged.

The official Termux execution-environment documentation notes that system `am` is among commands restricted to privileged shell/root on Android 14+, while Termux's app-context command implementation is separate. TermuxAm source implements `am start` via Activity Manager Binder calls and includes the `--user` and `-W` options:
- https://github.com/termux/termux-packages/wiki/Termux-execution-environment
- https://github.com/termux/TermuxAm/blob/master/app/src/main/java/com/termux/termuxam/Am.java

## Verification status

- Transport now targets Termux's app-context `am`, not `/system/bin/am`.
- Mock transport test asserts the fixed Termux command path and PATH.
- Repository CI must validate the updated branch.
- No new device probe has been run yet. The prior failure occurred before the Activity received the request; this correction is a reasoned fix, not yet device-verified.
- A fresh explicit one-shot authorization is required before the next device probe.

No task payload has been sent, no task dispatched, and no Goose invocation or execution occurred. Both Goose gates remain false.


## Device prerequisite check

On 9 December 2026 the user confirmed that the fixed Termux executable exists and is executable:

```text
test -x "$PREFIX/bin/am" && echo TERMUX_AM_OK || echo TERMUX_AM_MISSING
TERMUX_AM_OK
```

This verifies the executable prerequisite only. It does not test Activity launch or bridge protocol; a fresh explicitly authorized one-shot device probe is still required.


## Second device probe — 9 December 2026

After the transport was updated to use the fixed Termux executable `/data/data/com.termux/files/usr/bin/am`, the user authorized one fresh read-only `isolated_probe`. The checkout was updated from `fe9d862` to PR #146 head `d7a294e` before execution.

Observed CLI output:

```text
TAB BRIDGE ERROR: Android Activity launch failed
```

The transport raises this message only when the Activity-manager subprocess exits with a non-zero status. No usable stdout/stderr detail was present in the captured output, so this result does **not** establish whether the remaining cause is TermuxAm argument handling, Android launch policy, package/component resolution at invocation time, or another launcher failure. The prior `/system/bin/am` SecurityException cannot be assumed to be the cause of this new result.

The fixed Termux `am` executable exists and is executable (`TERMUX_AM_OK`), but its Activity launch has now failed once on-device. Treat the TermuxAm transport path as device-unverified and blocked. Do not repeat this launch path. Next work must inspect supported app-to-app IPC and the TermuxAm invocation contract, then implement a different or corrected trigger with mock coverage before requesting another one-shot device probe.

No response file was received, no request reached a confirmed bridge response, no task payload was sent, and Goose was not invoked. `GOOSE_INVOCATION_GATE_PASSED = False` and `GOOSE_EXECUTION_GATE_PASSED = False` remain unchanged.


## Exit-code diagnostics — 9 December 2026

The first failed TermuxAm probe exposed no usable launcher output. The transport now includes the subprocess exit code in every non-zero Activity-launch error, even when stdout/stderr is empty. The mock tests cover both diagnostic text and an empty-output non-zero exit. This improves the next diagnosis without retrying the device launch.

- Transport change: `91faeec`.
- Test change: `6104755`.
- Repository validation run #1695: success; the run's associated PR head was `61047554d8d71ab0f38c8eba19f618e77d873c27`.

No device retry was performed. The TermuxAm Activity launch remains blocked and unverified; any further device probe requires a fresh explicit one-shot authorization.


## TermuxAm wrapper comparison and environment correction — 9 December 2026

The user inspected the installed `$PREFIX/bin/am` wrapper. Its contents match the upstream TermuxAm 0.8.1 launch contract relevant here:

- `CLASSPATH` is set to `$PREFIX/libexec/termux-am/am.apk`;
- `LD_LIBRARY_PATH` and `LD_PRELOAD` are explicitly unset;
- `app_process` is launched as `com.termux.termuxam.Am`.

The device also reports `am.apk` mode `0400` and `$PREFIX/bin/am --version` reports `0.8.1`. Therefore the known writable-DEX failure is not supported by the observed device state.

A source comparison found a concrete mismatch in the Python transport: its environment whitelist forwarded the Termux process's `LD_LIBRARY_PATH` to `$PREFIX/bin/am`, contrary to the installed wrapper's explicit `unset LD_LIBRARY_PATH LD_PRELOAD`. The transport now omits `LD_LIBRARY_PATH` from the child environment; `LD_PRELOAD` was already omitted. The mock transport test asserts that neither variable reaches the launcher.

This is a justified compatibility correction, **not a confirmed root cause** of the observed SIGABRT. No device launch/probe was performed as part of this change. Repository CI and a separately authorized read-only device probe are still required to validate it. No task payload, Goose invocation, execution, or deployment occurred; both Goose gates remain false.


## Third device probe after environment correction — 9 December 2026

After repository validation run #1701 completed successfully for commit 71ad87b14fd73a008052243c81012936583d8135, the user explicitly authorized one fresh read-only isolated_probe. The checkout was updated to that exact PR head before execution.

Observed CLI output:

    TAB BRIDGE ERROR: Android Activity launch failed (exit code -6)

On POSIX, Python subprocess reports a negative return code when the child is terminated by a signal; -6 identifies SIGABRT. This is materially different from an ordinary non-zero exit returned by TermuxAm after an Activity Manager result. It indicates that the launcher process aborted, but the CLI captured no diagnostic output and this observation alone does not identify whether ART, app_process, TermuxAm reflection/runtime compatibility, or another native/runtime path triggered the abort. The previously confirmed am.apk mode 0400, TermuxAm version 0.8.1, and wrapper contract remain unchanged; the LD_LIBRARY_PATH correction did not resolve the failure.

The upstream TermuxAm source shows that am start proceeds beyond --help into ActivityManager Binder/reflection code; its current -W branch does not call startActivityAndWait(). This is useful to scope further source-level investigation, not proof of the crash cause.

Do not repeat the same TermuxAm launch path. Next work should inspect the Android 16/TermuxAm runtime compatibility and design a separately testable app-to-app trigger/diagnostic path before requesting another one-shot device probe. No response file was received, no bridge response was confirmed, no task payload was sent, and Goose was not invoked. Both Goose gates remain false. No deployment or runtime mutation occurred.


## ART SIGABRT root cause identified from device crash log — 10 December 2026

The user supplied the Android crash buffer for the launcher failure observed on 9 December. The decisive native abort message is:

```text
signal 6 (SIGABRT)
Abort message: 'Check failed: !location.empty() BOOTCLASSPATH and DEX2OATBOOTCLASSPATH must not be empty'
#04 art::GetDefaultBootImageLocation(...)
#09 JNI_CreateJavaVM
#13 /system/bin/app_process64
```

This identifies the failure as ART initialization inside `app_process64`, before TermuxAm can reach its ActivityManager launch path. The earlier exit code `-6` is therefore explained by SIGABRT from ART; it was not an ActivityManager permission denial.

### Repository cause

The Python transport constructs a restricted child environment for `$PREFIX/bin/am`. Its whitelist previously omitted both `BOOTCLASSPATH` and `DEX2OATBOOTCLASSPATH`. As a result, even if those Android-provided variables exist in the Termux parent process, they were not forwarded to the TermuxAm `app_process` child. ART explicitly requires them when determining the default boot image.

Termux's own `AndroidShellEnvironment` implementation explicitly copies both variables from the system environment into command environments:
- https://github.com/termux/termux-app/blob/master/termux-shared/src/main/java/com/termux/shared/shell/command/environment/AndroidShellEnvironment.java

AOSP ART's `GetFirstMainlineFrameworkLibraryFilename` reads both variables and returns the exact diagnostic above when either is absent:
- https://android.googlesource.com/platform/art/+/master/libartbase/base/file_utils.cc

### Correction committed to PR #146

The transport now:
1. forwards `BOOTCLASSPATH` and `DEX2OATBOOTCLASSPATH` unchanged from the Termux parent environment to the fixed TermuxAm subprocess;
2. refuses to launch `app_process` if either variable is absent or empty, returning a bounded actionable transport error instead of triggering another ART abort;
3. continues to exclude `LD_LIBRARY_PATH` and `LD_PRELOAD`, matching the installed TermuxAm wrapper.

Mock tests now assert both classpaths are forwarded unchanged and that either missing/empty variable prevents subprocess launch. The test fixture supplies synthetic non-empty values; no Android runtime or device state is modified by tests.

**Verification still pending:** this is a source-level root-cause correction supported by the exact device crash message and the Termux/AOSP source contracts. It has not yet been validated on the user's device. First confirm that the Termux Python parent process actually has both variables; if either is absent there, the new guard will stop safely and the environment source must be addressed before another probe. After repository CI and that read-only environment check, a fresh explicit one-shot authorization is required for a single bridge probe.

No device command, bridge retry, APK deployment, task payload, Goose invocation, or task execution was performed as part of this correction. Both Goose gates remain false.


## Device probe after ART boot-classpath correction — 10 December 2026

After the user confirmed that both `BOOTCLASSPATH` and `DEX2OATBOOTCLASSPATH` are present in the Termux Python parent environment, repository validation #1705 passed for commit `3c98c6e8fc2b55bd8933d378f1ede3c1c228b2b1`. The user then authorized one read-only `isolated_probe` on that PR head.

Observed Termux CLI output, in order:

```text
TAB BRIDGE ERROR: Android bridge response timed out

Bridge operativo. Processo Android isolato verificato. UID: 99155
PID: 29022
```

The first line is the Python worker's actual result: it did not receive the expected response file before its transport deadline. The subsequent Italian success text matches the companion Activity's foreground status message, which is set when the isolated-service ping reply arrives. It confirms that the Activity received a successful isolated-process reply (UID 99155, PID 29022), but it does not prove that the Activity also received Termux's RunCommand completion callback or that the response-writer command successfully created the correlated JSON file before the worker deadline.

The current source has a timing boundary worth investigating: the Activity's internal result timeout is 8 seconds, while the Python transport deadline is at most 10 seconds and includes launcher startup plus polling for the response file. The Activity starts the response-writer RunCommand asynchronously and does not await its completion. This makes a response-file timing/hand-off problem plausible, but the observed output does not yet prove which stage is late or failing. Do not label the isolated service or ART fix as failed: the isolated ping succeeded. Do not label the TAB protocol round-trip as successful: the Python client timed out.

Next repository work: inspect and test the end-to-end timeout budget and response-writer hand-off, including delayed Termux callbacks and response-file creation, using mock/contract tests before any new device probe. Preserve the fixed operation allowlist, nonce/request correlation, private atomic response-file publication, and separate Goose gates. No task payload was sent, no task was dispatched or executed, Goose was not invoked, and no deployment or runtime mutation occurred. Both Goose gates remain false. The one-shot device authorization is consumed.


## Response hand-off timeout budget correction — 10 December 2026

The first device probe after the ART correction showed a successful isolated-service ping but a Python-side response-file timeout. Source inspection found that the client/transport deadline was capped at 10 seconds, while the companion Activity can wait up to 8 seconds for the Termux command callback and then starts a separate asynchronous RunCommand to publish the JSON response file. The 10-second client budget also includes TermuxAm launch time, leaving little or no time for the response-writer command.

PR #146 now raises the bounded client/transport timeout from 10 to 25 seconds. The request capability lifetime remains 30 seconds, so the client deadline remains strictly inside the request expiry window. The transport still uses a single monotonic deadline for launcher execution and response-file polling; the operation allowlist, request/nonce correlation, response size limit, private-file checks and atomic peer-side publication are unchanged. Tests now assert the 25-second default and that the transport accepts the extended bounded deadline while rejecting values above the cap.

This is a timing-budget correction motivated by source inspection and the observed timeout; it is not yet a proven root-cause fix. The Activity's internal 8-second timeout and asynchronous response-writer completion remain separate potential contributors. Repository CI and a later separately authorized device probe are required. No device retry or APK deployment was performed. Both Goose gates remain false.


## Second device probe after 25-second response budget — 10 December 2026

After the response/transport timeout was raised from 10 to 25 seconds, the user explicitly authorized one additional read-only `isolated_probe` on PR #146 head `561b326febed0bb4bb1abc9e2c3f094428a651c1`. The checkout was updated to that head before the command ran.

Observed CLI output:

```text
TAB BRIDGE ERROR: Android bridge response timed out
```

The longer 25-second client deadline did not resolve the missing response-file round-trip. This output confirms only that the Python worker did not receive the correlated JSON response before its deadline. Unlike the previous probe, no companion Activity success message or UID/PID was included in the reported output, so this attempt does not independently confirm whether the isolated-service ping ran or succeeded.

The timeout-budget hypothesis is therefore insufficient on its own. The remaining fault domain includes (without yet identifying a root cause): Activity launch/intent delivery, the Termux RunCommand completion callback, response-writer invocation/publication, and response-file visibility/polling. Do not repeat the same device probe or infer which stage failed from this single timeout. Next work must inspect the Activity/RunCommand response hand-off and add deterministic mock/contract diagnostics for each stage before requesting any further device authorization.

The one-shot authorization for this probe is consumed. No task payload, dispatch, Goose invocation, task execution, deployment, or runtime mutation occurred. `GOOSE_INVOCATION_GATE_PASSED = False` and `GOOSE_EXECUTION_GATE_PASSED = False` remain unchanged.
