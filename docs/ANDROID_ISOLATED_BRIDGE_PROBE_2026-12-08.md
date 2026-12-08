# Android isolated bridge probe — 8 December 2026

## Result

**[BLOCKED — launcher PATH]** The one-shot Termux invocation

```sh
/system/bin/content call --uri content://io.termoose.isolatedbridge.bridge --method ping
```

returned:

```text
/system/bin/content[3]: app_process: inaccessible or not found
```

The follow-up non-invasive diagnostic confirmed:

- `/system/bin/app_process` exists as a symlink to `app_process64`.
- `/system/bin/app_process64` exists and is executable.
- Termux's reported `PATH` does **not** include `/system/bin`.

This confirms the likely launcher cause: the `content` wrapper invokes `app_process` by its unqualified name, but the Termux shell PATH does not include the directory containing it. The provider's `ping` method and the isolated service were therefore not reached or tested.

## Next step

A single retry with `/system/bin` prepended to `PATH` is the narrow next test:

```sh
PATH=/system/bin:$PATH /system/bin/content call --uri content://io.termoose.isolatedbridge.bridge --method ping
```

The earlier one-shot ping attempt failed before reaching Android IPC. Do not retry until that retry is explicitly authorized.

## Safety boundary

No Goose process, task, workspace operation, network request, or execution gate was involved. The debug APK remains a minimal IPC probe. This result does not open `GOOSE_EXECUTION_GATE_PASSED`.
