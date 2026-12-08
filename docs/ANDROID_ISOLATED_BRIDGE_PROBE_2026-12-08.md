# Android isolated bridge probe — 8 December 2026

## Result

**[BLOCKED — Android external-provider permission]** The first Termux invocation

```sh
/system/bin/content call --uri content://io.termoose.isolatedbridge.bridge --method ping
```

failed because the shell could not locate `app_process`. A non-invasive diagnostic confirmed that `/system/bin/app_process` exists as a symlink to executable `app_process64`, while Termux's `PATH` does not include `/system/bin`.

The explicitly authorized single retry with the corrected PATH was:

```sh
PATH=/system/bin:$PATH /system/bin/content call --uri content://io.termoose.isolatedbridge.bridge --method ping
```

It launched the Android `content` command, but failed with:

```text
Error while accessing provider:io.termoose.isolatedbridge.bridge
java.lang.SecurityException: Permission Denial: Do not have permission in call getContentProviderExternal() from pid=21634, uid=11243 requires android.permission.ACCESS_CONTENT_PROVIDERS_EXTERNALLY
...
at com.android.commands.content.Content$Command.execute(Content.java:516)
```

This is a distinct blocker from the PATH issue. The wrapper now starts, but ActivityManager denies the shell caller access to `getContentProviderExternal()` because UID 11243 does not hold `android.permission.ACCESS_CONTENT_PROVIDERS_EXTERNALLY`. The failure occurs while acquiring the external provider; it does **not** show that the provider's `call("ping")` implementation ran, and it does not test whether the isolated service starts or replies.

## Assessment and next step

The `content call` CLI path is not usable from this Termux app UID under the current permission model. Do not retry the same command or attempt to grant a privileged platform permission to Termux. Investigate a supported IPC entry point that does not require `ACCESS_CONTENT_PROVIDERS_EXTERNALLY` (for example, an explicit app-to-provider interaction from an installed companion app), then review its caller-authentication and same-user assumptions before any device test.

No further device invocation is authorized by the consumed one-shot permission. Any new ping or alternative IPC probe requires a separate explicit authorization.

## Safety boundary

No Goose process, task, workspace operation, network request, or execution gate was involved. The debug APK remains a minimal IPC probe. This result does not open `GOOSE_EXECUTION_GATE_PASSED`.
