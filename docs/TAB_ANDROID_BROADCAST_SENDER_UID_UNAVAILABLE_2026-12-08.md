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

References:
- Android `BroadcastReceiver` API: https://developer.android.com/reference/android/content/BroadcastReceiver#getSentFromUid()
- Android `BroadcastReceiver` API: https://developer.android.com/reference/android/content/BroadcastReceiver#getSentFromPackage()
- AOSP Android 16 QPR2 implementation: https://android.googlesource.com/platform/frameworks/base/+/android16-qpr2-release/core/java/android/content/BroadcastReceiver.java

## Security and implementation status

- Keep the strict sender authentication unchanged.
- Do not trust a sender UID or package name supplied in Intent extras; caller extras are already rejected.
- Do not allow shell/root, shared UIDs, or unknown senders as a workaround.
- Do not retry the ContentProvider CLI route or grant privileged cross-user / external-provider permissions.
- No bind to `IsolatedProbeService` has been observed; no isolated UID/PID was returned.
- No Goose process, task, workspace operation, credential access, or execution-gate transition occurred.
- `GOOSE_EXECUTION_GATE_PASSED = False`.

## Next repository-side investigation

1. Inspect the Android 16 ActivityManager broadcast path and the `am broadcast` implementation to determine under which conditions `mSentFromUid` and `mSentFromPackage` are populated or withheld for this caller/receiver combination.
2. Check whether `getSentFromPackage()` can provide a framework-authenticated package identity in this exact flow. If it is null or otherwise inaccessible, record that as another finite privacy-safe diagnostic; never log raw UIDs or package lists.
3. Evaluate a supported IPC design where Termux is authenticated by an app-owned component or an OS-enforced permission/signature boundary, rather than weakening the exported receiver's sender check.
4. Only after source review, tests, CI and a newly built APK should another device test be considered. Any further device invocation requires a new explicit one-shot authorization.

This document records the observed device result only. It does not claim that the bridge works or that a viable authentication fallback has been established.
