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
