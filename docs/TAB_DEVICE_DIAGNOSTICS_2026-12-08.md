# TAB device diagnostics — Termux environment (2026-12-08)

This record captures the user-provided `termux-info` output and the accompanying filtered Android log excerpt during diagnosis of the Termux RunCommand bridge probe in PR #142. It is a dated device snapshot, not a repository-wide compatibility guarantee.

## Termux and Android snapshot

| Field | Observed value |
|---|---|
| Termux version | `0.118.3` |
| Termux release | F-Droid |
| Termux API version | `0.53.0` |
| Termux tools version | `1.45.0` |
| Termux package manager | `apt` |
| Android version | `16` |
| Device manufacturer / model | OnePlus / `CPH2663` |
| CPU architecture | `aarch64` (`arm64-v8a`) |
| Kernel | `6.1.157-android14-11-o-gc8e1ec6e08ae` |
| Termux main package format | Debian |
| Termux SELinux process context | `u:r:untrusted_app_27:s0:c219,c260,c512,c768` |
| Termux app target SDK context | `targetSdkVersion=28` |

### Configured repositories

- Termux main: `https://nl.mirror.flokinet.net/termux/termux-main`
- X11: `https://nl.mirror.flokinet.net/termux/termux-x11`
- Root: `https://nl.mirror.flokinet.net/termux/termux-root`
- TUR: `https://tur.kcubeterm.com`

### Installed Termux add-ons reported by `termux-info`

- `com.termux.tasker` — versionCode 1002
- `com.termux.x11` — versionCode 15
- `com.termux.gui` — versionCode 7
- `com.termux.api` — versionCode 1002
- `com.termux.styling` — versionCode 1000
- `com.termux.widget` — versionCode 1001
- `com.termux.boot` — versionCode 1000

The package-upgrade list from the captured output is intentionally omitted because it is transient and not needed to identify the bridge environment.

## Bridge prerequisites checked

The user confirmed on 2026-12-08:

- `allow-external-apps=true` is present in `~/.termux/termux.properties`.
- Android permission `com.termux.permission.RUN_COMMAND` is granted to Termoose Isolated Bridge.
- Termux `0.118.3` is newer than the bridge documentation minimum `0.109`.

These checks establish that the documented prerequisites are present; they do not prove that the RunCommand service actually executed the probe script.

## Filtered logcat observation

The user supplied output from:

```sh
logcat -d -t 500 | grep -iE 'RunCommand|RUN_COMMAND|termux|Termoose'
```

The excerpt contained Termux activity/window lifecycle messages, Termux API-related processes executing `git`, `grep` and `logcat`, and SELinux audit entries reporting granted execution permissions. It also contained:

```text
E com.termux: Failed to query component interface for required system resources: 6
```

No matching `RunCommand`, `RUN_COMMAND` or `Termoose` bridge-service diagnostic line was present in the supplied excerpt. The log therefore does not establish whether Termux received the explicit `RunCommandService` request, whether Bash started, or whether the return broadcast failed. The component-interface warning is recorded as an observation only; its relationship to the bridge failure is unknown.

## Current conclusion and next diagnostic target

All three documented setup prerequisites checked so far are satisfied. The bridge still timed out in the APK. The next investigation should distinguish these stages without running Goose or dispatching a task:

1. Android accepted the explicit start of Termux `RunCommandService`.
2. Termux accepted and launched the requested Bash command with stdin.
3. The fixed script executed `am broadcast`.
4. The APK receiver accepted the one-use token and returned the isolated-process result.

Do not infer success of any stage from the `startService()` call returning without an exception. No Goose invocation, task execution, workspace access, or execution-gate change is authorized by this diagnostic record.

## Provenance and privacy

Source: user-provided `termux-info` output and filtered `logcat` excerpt in the 2026-12-08 troubleshooting conversation. No credentials, environment secrets, personal files, or unfiltered logs are included. Recheck all values before relying on them in a later session.
