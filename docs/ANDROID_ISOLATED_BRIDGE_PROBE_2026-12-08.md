# Android isolated bridge probe — 8 December 2026

## Result

**[BLOCKED — launcher]** The one-shot Termux invocation

```sh
/system/bin/content call --uri content://io.termoose.isolatedbridge.bridge --method ping
```

returned:

```text
/system/bin/content[3]: app_process: inaccessible or not found
```

This is not evidence of a ContentProvider rejection or an isolated-service failure. The Android `content` command did not successfully launch its `app_process` runtime helper, so the provider's `ping` method and the isolated service were not reached or tested.

## Next diagnostic

Check whether `/system/bin/app_process` is present and executable from the Termux shell, and whether `/system/bin` is included in the shell's `PATH`. The unqualified `app_process` lookup performed by the `content` wrapper may fail when Android system binaries are not on Termux's `PATH`; this remains a hypothesis until checked.

Do not infer that the bridge works or fails from this result. Do not retry the ping until the launcher issue is diagnosed and a new one-shot test is explicitly authorized.

## Safety boundary

No Goose process, task, workspace operation, network request, or execution gate was involved. The debug APK remains a minimal IPC probe. This result does not open `GOOSE_EXECUTION_GATE_PASSED`.
