# TAB Android bridge launch blocker — 2026-12-09

## Device result

After updating the Termux worktree to PR #146 head `fe9d862`, the user explicitly authorized and ran one read-only `isolated_probe`.

The Activity component is now correct and Android resolves it. The launch attempt fails with:

```text
Starting: Intent { act=io.termoose.isolatedbridge.BRIDGE_REQUEST cmp=io.termoose.isolatedbridge.debug/io.termoose.isolatedbridge.TermuxRunCommandActivity (has extras) }

Exception occurred while executing 'start':
java.lang.SecurityException: Permission Denial: package=com.android.shell does not belong to uid=11243
```

## Interpretation

This is no longer an Activity class/package mismatch. The Termux process has UID 11243, while the `am start` shell command is attributed to package `com.android.shell`. Android rejects that package attribution because it does not belong to the calling UID.

The explicit component fix from the previous diagnostic is correct, but it does not make `am start` a permitted app-to-app launch mechanism from the Termux app UID on this device.

## Impact and next engineering step

- The CLI-to-Activity transport is blocked before the companion Activity handles the request.
- No bridge request reached the Activity; no task payload was sent.
- No Goose invocation or task execution occurred.
- Do not retry the same `am start` path or ask the user to repeat the probe.
- Rework the trigger/transport using an Android-supported app-to-app IPC path that does not impersonate `com.android.shell`. Reassess the existing exported ContentProvider/receiver design and Android background-activity-launch constraints before choosing an implementation.
- Add a regression test for the exact observed launch denial and ensure the transport reports it distinctly.
- Any new device probe requires a fresh, explicit one-shot authorization after the implementation is revised.

## Gates

`GOOSE_INVOCATION_GATE_PASSED = False` and `GOOSE_EXECUTION_GATE_PASSED = False`. Both remain closed. No task was dispatched or executed.
