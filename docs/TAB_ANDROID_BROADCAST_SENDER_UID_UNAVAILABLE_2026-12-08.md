# TAB Android broadcast: sender UID unavailable — 8 December 2026

## Device result

After installing the debug APK containing the finite sender-rejection diagnostics, the user authorized a single explicit ordered broadcast addressed to Android user 0. The command returned:

```text
Broadcasting: Intent { act=io.termoose.isolatedbridge.PING flg=0x10400000 cmp=io.termoose.isolatedbridge.debug/io.termoose.isolatedbridge.TermuxPingReceiver }
Broadcast completed: result=1, data="sender_uid_unavailable"
```

This confirms that ActivityManager dispatched the ordered broadcast and that `TermuxPingReceiver.onReceive()` ran far enough to set its finite rejection result. It does **not** show that the isolated service was bound.

## Meaning of the result

In the receiver, `sender_uid_unavailable` is returned when `getSentFromUid()` yields a value less than or equal to zero. The Android API reference documents that `BroadcastReceiver.getSentFromUid()` returns the broadcasting app UID, or `Process.INVALID_UID` when the current receiver cannot access the broadcasting app identity.

Therefore this result means the receiver did not receive an accessible sender UID. It does not identify the actual sender as Termux, shell, root, or any other package. It also does not establish why Android withheld the identity.

The corresponding API `getSentFromPackage()` is documented to return the originating package name, or null when the receiver cannot access the broadcasting app identity. Its usefulness for this Termux-launched broadcast remains unverified; do not assume it will provide an identity when the UID is unavailable.

## Android 16 QPR2 AOSP source review

The Android 16 QPR2 source confirms several relevant details:

1. `ActivityManagerShellCommand.runSendBroadcast()` constructs the command-line broadcast with `Intent.FLAG_RECEIVER_FROM_SHELL` and calls `broadcastIntentWithFeature(null, null, ...)`. The first null is the caller `IApplicationThread`; the second is the calling package/feature argument. The shell command therefore does not identify Termux as the calling package. This is a material difference from a broadcast sent by an app-owned Android component.
2. `ActivityThread.ReceiverData` receives explicit `sendingUid` and `sendingPackage` parameters from the framework and passes both to the extended `BroadcastReceiver.PendingResult` constructor. Thus the public getters expose framework-provided metadata; they do not derive identity from the Intent or its extras.
3. `BroadcastReceiver.PendingResult` retains those values. Its legacy constructor explicitly defaults them to `Process.INVALID_UID` and null, while the extended constructor stores the supplied values. The public getters return the stored values (or the documented unavailable fallback).

These sources establish the shell-specific invocation shape and the framework propagation path. They do **not** by themselves establish which exact ActivityManager branch caused the observed receiver values on this device. In particular, they do not prove whether the shell flag, null caller package, shell caller identity, OEM framework behavior, or another policy branch caused identity to be unavailable. Do not record any one of these as the confirmed root cause.

Because UID and package identity are both delivered through the same PendingResult metadata channel, `getSentFromPackage()` is not an independent authentication mechanism. It is still useful as a bounded diagnostic: record only whether it is null or non-null, and never accept package-only identity as authorization unless the exact framework path and package attribution are verified. The API contract explicitly allows null when the receiver cannot access sender identity.

References:
- Android `BroadcastReceiver` API: https://developer.android.com/reference/android/content/BroadcastReceiver#getSentFromUid()
- Android `BroadcastReceiver` API: https://developer.android.com/reference/android/content/BroadcastReceiver#getSentFromPackage()
- AOSP Android 16 QPR2 `ActivityManagerShellCommand`: https://android.googlesource.com/platform/frameworks/base/+/android16-qpr2-release/services/core/java/com/android/server/am/ActivityManagerShellCommand.java
- AOSP Android 16 QPR2 `ActivityThread`: https://android.googlesource.com/platform/frameworks/base/+/android16-qpr2-release/core/java/android/app/ActivityThread.java
- AOSP Android 16 QPR2 `BroadcastReceiver`: https://android.googlesource.com/platform/frameworks/base/+/android16-qpr2-release/core/java/android/content/BroadcastReceiver.java

## Security and implementation status

- Keep the strict sender authentication unchanged.
- Do not trust a sender UID or package name supplied in Intent extras; caller extras are already rejected.
- Do not allow shell/root, shared UIDs, or unknown senders as a workaround.
- Do not retry the ContentProvider CLI route or grant privileged cross-user / external-provider permissions.
- No bind to `IsolatedProbeService` has been observed; no isolated UID/PID was returned.
- No Goose process, task, workspace operation, credential access, or execution-gate transition occurred.
- `GOOSE_EXECUTION_GATE_PASSED = False`.

## Next repository-side investigation

1. Trace the Android 16 QPR2 ActivityManager broadcast-record construction and delivery path to identify the exact conditions under which sender UID/package metadata is cleared or withheld for shell-originated broadcasts. The current source review narrows the caller shape but does not yet prove the specific clearing branch.
2. Treat `getSentFromPackage()` only as a privacy-safe diagnostic (null/non-null) unless its framework provenance is proven for this exact path; it is not a fallback authentication factor by itself.
3. Prioritize a supported app-owned IPC entry point with OS-enforced caller authentication. Candidate directions include an explicit bound service/Binder interface protected by a permission boundary that Termux can legitimately satisfy, or a Termux-side app component/intent integration if one exists and can be verified. Do not assume Termux exposes such a component; inspect supported interfaces first. Avoid exported unprotected components, caller-supplied identity, shell/root exceptions, and custom shared secrets embedded in broadcast extras.
4. Only after source review, tests, CI and a newly built APK should another device test be considered. Any further device invocation requires a new explicit one-shot authorization.

This document records the observed device result and the source-backed limits of the current explanation. It does not claim that the bridge works or that a viable authentication fallback has been established.
