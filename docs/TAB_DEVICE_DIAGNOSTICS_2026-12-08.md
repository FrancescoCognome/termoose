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


## Source-level compatibility check (2026-12-08)

The exact Termux application tag `v0.118.3` was inspected in the upstream `termux/termux-app` repository:

- `RunCommandService.java` reads the documented `com.termux.RUN_COMMAND_STDIN` extra, validates the executable and working directory, checks the `allow-external-apps` policy, and forwards the request to `TermuxService`.
- `TermuxService.java` transfers stdin to a background `TermuxTask`; the current probe explicitly sets `RUN_COMMAND_BACKGROUND=true`. The installed Termux version therefore supports the probe's `bash -s` plus stdin mechanism.
- The upstream RUN_COMMAND documentation states that Termux `>=0.109` can return command results to a Java caller through `RUN_COMMAND_PENDING_INTENT`. The callback includes exit code, stdout/stderr and Termux-internal error fields. A mutable one-shot PendingIntent is required by the documented Java example on Android 12 and later.
- The documentation distinguishes a command that fails inside Termux from a command that exits but whose caller-side bridge response is missing. It also notes that battery/background restrictions can affect service execution on some devices.

Sources:
- https://github.com/termux/termux-app/blob/v0.118.3/app/src/main/java/com/termux/app/RunCommandService.java
- https://github.com/termux/termux-app/blob/v0.118.3/app/src/main/java/com/termux/app/TermuxService.java
- https://github.com/termux/termux-app/wiki/RUN_COMMAND-Intent

### Repository follow-up

PR #142 now adds a private result receiver and a one-shot mutable PendingIntent. The APK forwards bounded Termux diagnostics to its foreground activity, so the next device result can distinguish:
- no Termux result callback before timeout;
- a Termux-internal error;
- a non-zero Bash exit code with stderr/stdout;
- successful Termux command completion without the isolated bridge response;
- a successful isolated bridge response.

This source-level check confirms API compatibility, not successful runtime execution. The updated APK has not yet been device-tested. No retry was run as part of this source inspection; a new explicit user authorization is required before another device probe. Goose/task execution remains out of scope and `GOOSE_EXECUTION_GATE_PASSED = False`.


## APK and repository validation follow-up

The Termux result-callback implementation was compiled successfully by Android isolated bridge workflow #67:
- Source commit: `f6f91a6553162018433c0c9542ad6b5acf67abf0`
- Build result: `BUILD SUCCESSFUL`
- Artifact: `termoose-isolated-bridge-debug-apk`, ID `16184303655`, 818,037 bytes
- SHA-256: `9e8aa45bd5cdcaf54e8cae4f1c14a6c94f38c72948cc8403bf294bd4f4d4e277`
- Expires: 2026-12-11 16:02:30 UTC
- Artifact page: https://github.com/FrancescoCognome/termoose/actions/runs/48100570303

Repository validation push #1551 passed on PR #142 head `569c8b91dd4525c3be5512c9ed800c3e4a1683da`: repository manifest/schema/link/source validation; 9 Android bridge contract tests; 113 router tests; and 258 TAB worker tests. The only change after the APK build commit was the Android test assertion correction and documentation, not application code.

The artifact has not been installed or exercised on the device. Installation and a single new device probe remain user-supervised steps; no new device authorization is inferred from this CI result.


## Device probe result — Android broadcast user selection (2026-12-08)

The user installed the APK containing the Termux native result callback and authorized one device probe. Termux returned:

- Termux error code: `-1`
- Bash exit code: `255`
- stderr: `java.lang.SecurityException: Permission Denial: broadcast asks to run as user -2 ... requires android.permission.INTERACT_ACROSS_USERS_FULL or android.permission.INTERACT_ACROSS_USERS`

The failure is now localized to the script's `am broadcast` invocation, not the RunCommand service or stdin transport: Termux returned the native PendingIntent result and Bash produced an explicit Android framework exception. The command omitted `--user`, so ActivityManager resolved the target as user `-2` (current user); an app-UID caller cannot request that cross-user selection without the privileged cross-user permission. Termux itself runs as app UID `u0a1243`, i.e. Android user 0 on this device.

The probe script is corrected to pass the explicit same-user target `--user 0`. This avoids requesting the special current-user selector and does not add Android permissions. The one-use token remains unchanged. This is a source-level fix only until a newly built APK is tested on-device. The device-probe authorization for this run is consumed; obtain a new one-shot authorization before testing the rebuilt APK. No Goose invocation, task execution, workspace access, or gate change occurred; `GOOSE_EXECUTION_GATE_PASSED = False`.


## Corrected APK build — same-user broadcast fix (2026-12-08)

The corrected source at commit `4bba24f1bc31d940fd8ba6d7edc6ae559d308d9c` passed both repository validation and Android bridge builds:

- Repository validation push run #1562: success (`48108324044`).
- Repository validation PR run #1563: success (`48108337378`).
- Android bridge push build #76: success (`48108324058`), artifact `16190360563`.
- Android bridge PR build #77: success (`48108337308`), artifact `16189146954`.
- PR build artifact: `termoose-isolated-bridge-debug-apk`, 818,065 bytes, expires 2026-12-11T16:40:04Z.
- Extracted APK SHA-256: `1cdaf137453f83d70b090abeb471f6d8876d9b8685bae16275efca5172924470`.
- PR build page: https://github.com/FrancescoCognome/termoose/actions/runs/48108337308

The artifact is a build product of the corrected source; CI does not prove device-level broadcast or isolated-process success. The user explicitly authorized a new one-shot device probe on 2026-12-08. The probe must still be initiated by the user after installing this APK; do not infer that installation or execution has occurred. Goose/task execution remains out of scope and `GOOSE_EXECUTION_GATE_PASSED = False`.


## Device probe result — isolated ping failure (2026-12-08)

The user installed the APK containing the explicit same-user broadcast target and ran the authorized probe. The activity displayed:

```text
Probe non riuscito: isolated_ping_failed
```

This confirms the APK received a probe-result callback from its own receiver, but the previous implementation collapsed several distinct service-binding, IPC, timeout and isolated-identity failures into the same generic status. It does not identify which of those conditions occurred. In particular, it does not establish whether Android rejected the bind, whether the isolated service connected, whether the Messenger request/reply completed, or whether the returned UID/PID validation failed.

### Diagnostic refinement committed

The receiver now reports bounded, stage-specific status codes rather than the generic `isolated_ping_failed`:

- `isolated_service_bind_rejected` / `isolated_service_bind_timeout`
- `isolated_service_disconnected_before_ping` / `isolated_service_null_binder`
- `isolated_service_send_ping_security_exception` / `isolated_service_send_ping_ipc_error` (and equivalent stage-specific runtime statuses)
- `isolated_service_ping_timeout` / `isolated_service_empty_reply`
- `isolated_identity_check_failed`

The exception text and stack trace are not exposed in the UI. This makes the next failure actionable without disclosing internal data. Contract tests assert the distinct outcomes. This is a source change only; a new APK build and a separately authorized device probe are required to learn the exact failure stage. The previous one-shot device authorization is consumed. Goose/task execution remains disabled and `GOOSE_EXECUTION_GATE_PASSED = False`.


## Stage-specific diagnostic APK build (2026-12-08)

The diagnostic refinement at commit `96a6d47156debfd77ba50195276b0da95f5dbbd4` passed all four workflows:

- Repository validation push #1572: success (`48117662664`).
- Repository validation PR #1573: success (`48117678418`).
- Android isolated bridge push #83: success (`48117662831`).
- Android isolated bridge PR #84: success (`48117678279`).

PR build artifact: `termoose-isolated-bridge-debug-apk`, ID `16193402263`, 818,773 bytes (ZIP artifact), expires `2026-12-11T17:25:45Z`. Extracted APK: 2,558,146 bytes; SHA-256 `fd7cee3b342101d2c348ba8e8e35d06d11e352d996631407c7f2ce03f554e126`. Build run: https://github.com/FrancescoCognome/termoose/actions/runs/48117678279

The user gave advance authorization for one probe using this newly built APK. The probe still requires user-side installation and a single button press; it has not yet been executed. Goose/task execution remains disabled and `GOOSE_EXECUTION_GATE_PASSED = False`.


## Device probe result — isolated service bind runtime exception (2026-12-08)

The user tested the stage-specific diagnostic APK and reported:

```text
isolated_service_bind_runtime_exception
```

This confirms that a Java `RuntimeException` occurred somewhere in the receiver's pre-ping path. The earlier implementation initialized the stage label to the generic value `bind` before setting up the callback thread, latches, Messenger and ServiceConnection. Therefore this status does **not** prove that Android threw from `bindService()`; setup code immediately before the call was also covered by that generic label. The exception class was not included, so the precise cause remains unknown.

### Diagnostic refinement

The receiver now places the entire callback/setup/bind sequence inside the guarded `try/finally` lifecycle and reports separate stages:
- `prepare_callbacks`: create/start the callback thread and synchronization state;
- `create_callback_handler` and `create_reply_messenger`;
- `create_service_connection`;
- `create_service_intent`;
- `bind_service`: invoke the explicit in-app `bindService()`;
- `await_bind`: wait for the service connection callback.

For runtime failures it appends only `exception.getClass().getSimpleName()` to the status. Exception messages and stack traces remain private. Cleanup now tolerates setup failures before the callback thread or service connection exists, and still finishes the ordered broadcast's pending result.

This source change requires a new APK build and a new one-shot device authorization before another device probe. No Goose invocation, task execution, workspace access, or execution-gate change occurred; `GOOSE_EXECUTION_GATE_PASSED = False`.


## Refined diagnostic APK and validation — 2026-12-08

The refined Android application source at commit `8efb8ce0cf810900c33bafdedfbde6a7e1a79887` built successfully in Android isolated bridge push run #95 (`48120951988`).

- Artifact: `termoose-isolated-bridge-debug-apk`, ID `16195930813`
- Artifact ZIP: 819,318 bytes
- Artifact ZIP SHA-256: `af2fbbe6918cb6c0594d295c77bca1e01011ad945ee7132180a5e7e5fd549c47`
- Extracted APK: 2,558,962 bytes
- Extracted APK SHA-256: `b53a4793ef738310c4ce316a99eb916d8f239102d7664d9244b505cb3bc83604`
- Artifact expires: 2026-12-11T17:41:55Z
- Build page: https://github.com/FrancescoCognome/termoose/actions/runs/48120951988

The three commits after the application-code commit changed only `README.md`, this diagnostic document and `tests/android/test_isolated_bridge_contract.py`; a GitHub compare confirmed no later Android application source changes. The extracted APK therefore contains the current application code, including guarded setup/cleanup and granular exception stages.

Repository validation passed on the updated branch:
- Push run #1594 (`48121214358`): success.
- Pull-request run #1595 (`48121229566`): success.

Both runs completed repository manifest/schema/link/source validation, Android bridge contract tests, router regression tests and TAB worker tests. The PR-triggered Android build #99 (`48121229727`) for the current PR head was still in progress when this note was written.

The APK has not been installed or tested on-device. The prior one-shot device authorization is consumed; obtain a new explicit authorization before another probe. No Goose invocation, task execution, runtime change, merge, or gate change occurred; `GOOSE_EXECUTION_GATE_PASSED = False`.


### Current PR-head APK artifact

The PR-triggered Android bridge build #99 (`48121229727`) also completed successfully for source head `33123d4f7cb61a1532cb09e451a2325b375159b8`:

- Artifact ID: `16195941913`
- Artifact ZIP: 819,316 bytes
- Artifact ZIP SHA-256: `2b6378d25bc5da4a86182f7a664115bf1af558408ac1e0fbdcca0527221b485b`
- Extracted APK: 2,558,962 bytes
- Extracted APK SHA-256: `0575361ba6277a3f6ef980b9e5c661890dc380353dee4f894697ed1fa98ec97a`
- Artifact expires: 2026-12-11T17:43:23Z
- Build page: https://github.com/FrancescoCognome/termoose/actions/runs/48121229727

The current PR head subsequently advanced only for this diagnostic-document update; no Android application source changed after the build. Repository validation push #1594 and PR #1595 both passed on the preceding code/test/documentation head. The PR remains open and draft. The APK has not been installed or tested on-device; a new explicit one-shot authorization is required before another probe.


## Device probe result — BroadcastReceiver service-binding restriction (2026-12-09)

The user tested the current diagnostic APK and reported the exact status:

`isolated_service_bind_service_runtime_exception_ReceiverCallNotAllowedException`

This localizes the failure to the call made while binding the isolated service. Android throws `ReceiverCallNotAllowedException` when a `BroadcastReceiver`-scoped Context attempts to bind a service. Moving the work to a background thread after `goAsync()` does not change the Context's receiver restrictions.

### Repository fix

The bridge now obtains `context.getApplicationContext()` and uses that application-scoped Context for both `bindService()` and the matching `unbindService()`. The receiver still validates the ordered broadcast and one-use token, then performs the asynchronous probe; no new permission or broader component export is introduced.

The Android contract test now asserts application-context binding and cleanup. This is a repository change only until CI builds a new APK. The one-shot device authorization used for the reported probe is consumed; a new explicit authorization is required before testing the rebuilt APK.

No Goose invocation, task dispatch/execution, workspace access, runtime change, merge, or execution-gate change occurred. `GOOSE_EXECUTION_GATE_PASSED = False`.


## Device probe success — application-context binding (2026-12-09)

The user installed the APK built by Android isolated bridge PR workflow #105 (run `48196386839`, artifact ID `16232698359`) and ran the probe after explicitly authorizing this one-shot device test. The activity displayed:

```text
Bridge operativo
UID: 99120
PID: 31153
```

This is a successful device-level verification that the Termux RunCommand path reached the companion APK receiver and that the receiver bound to the app-private `android:isolatedProcess="true"` service, received its reply, and reported the isolated process identity. It validates the application-Context fix for the previously observed `ReceiverCallNotAllowedException` on this device and this build.

Build evidence:
- Source head: `e8af1886a64cf34fa6f0a3e1770859fa5375e5ed`
- Android PR build run: `48196386839` (success)
- Artifact: `termoose-isolated-bridge-debug-apk`, ID `16232698359`, ZIP size 819,504 bytes
- Artifact ZIP SHA-256: `9f10f652e1d7be43cf42eb38e98e77403b6d3e0f26cdfc5f0a315ed8938a8af4`
- Extracted APK size: 2,559,410 bytes
- Extracted APK SHA-256: `3c952a3780b6e62ba72bf072d0f087e81dd1cfe7b1991d531a9eb7549c2a9838`
- Artifact expires: `2026-12-12T00:30:37Z`

### What this result does and does not prove

Confirmed: Termux RunCommand invocation, stdin script transport, same-user ordered broadcast, receiver/token path, application-Context service binding, Messenger ping/reply, and reporting of the isolated UID/PID all completed successfully in this probe.

Not yet implemented or verified: TAB worker integration, task intake, workspace/tool access, Goose invocation, real task execution, cancellation, or end-to-end task result delivery. The isolated service remains metadata-only. `GOOSE_EXECUTION_GATE_PASSED = False` and no task was dispatched or executed. This probe does not authorize changing that gate or running a future task. The next development milestone is the repository-side TAB bridge/worker integration, beginning with a narrow protocol and mock/contract tests; device deployment and any Goose/task invocation remain separately gated.


## Current PR-head CI refresh — 2026-12-09

After recording the successful device probe, the current PR head `db7ee49b2ee046cfaa0d2f50e39bd50feba45b6c` was validated again:

- Repository validation workflow run ID `48267981213`: completed successfully. The manifest/schema/link/source checks, Android isolated bridge contract tests, router regression tests and offline TAB worker tests all passed.
- Android debug APK workflow run ID `48267981159`: completed successfully, including APK build and artifact upload.
- Artifact: `termoose-isolated-bridge-debug-apk`, ID `16266530671`, ZIP size 819,507 bytes.
- Artifact ZIP SHA-256: `7159927baa73c7aa672dd771294ac4d69fded292f18628f68d5281a90ae714ec`.
- Artifact expires: `2026-12-12T09:11:57Z`.

The application source was not changed after the device-tested build #105; the subsequent changes on this PR head are documentation and validation metadata. Build #107 therefore confirms that the current PR head still compiles, but it is not a new device test. The successful device evidence remains specifically tied to build #105 and the reported UID/PID above. PR #142 remains open and draft, with its original base unchanged. No merge, deployment, Goose invocation, task dispatch or execution-gate change occurred.


## PR #142 follow-up CI — 2026-12-09

The documentation-updated head `fe8294045798776a6ab1f22a02329146f3c637ca` completed another validation/build cycle:

- Repository validation push run #1622, ID `48269728457`: success.
- Repository validation pull_request run #1623, ID `48269740492`: success.
- Android isolated bridge build #109, run ID `48269740372`: success; Gradle build and artifact upload completed.
- Artifact ID `16267335853`, size 819,499 bytes, SHA-256 `15a18102bf918eac9f6df35692638590f332cc48ee0548b26a21c0a079fb6701`, expires `2026-12-12T09:22:24Z`.

This confirms the Android project still builds on the PR head after the documentation updates. No Android application source changed after the already device-tested build #105; build #109 is not a new device test. The successful device result remains the user's report from build #105. No merge, deployment, Goose invocation, task dispatch or execution-gate change occurred.


## TAB worker read-only Activity endpoint — build #127 (9 dicembre 2026)

La PR #142 ora espone un endpoint Activity esplicito per le sole richieste TAB read-only. L'Activity accetta esattamente quattro extra: request ID (32 hex), nonce (64 hex), operazione (`status` o `isolated_probe`) e scadenza Unix entro 30 secondi. Il registry rifiuta il riuso della coppia request ID/nonce e limita le richieste esterne a una al secondo. L'Activity esegue il probe fisso tramite RunCommand e pubblica una risposta JSON in modo atomico, attraverso un secondo comando RunCommand, nel percorso privato `$HOME/.cache/termoose/android-bridge/responses/<request-id>.json`.

La risposta contiene solo protocol version, request ID, nonce, status e risultato metadata-only. Il processo isolato continua a restituire soltanto UID/PID/versione; nessun task, Goose, workspace, shell o subprocess è introdotto.

### Build e CI

- Repository validation PR run ID `48273547282`: success; inclusi contract test Android, router regression e TAB worker tests.
- Android build #127, run ID `48273547246`: success; Gradle build e artifact upload completati.
- Artifact ID `16268418340`, nome `termoose-isolated-bridge-debug-apk`, dimensione 822,506 bytes.
- ZIP SHA-256 `d777e1e0b296a09b552fb12c3bf846d31bbc8212e29f2f1c8aea0bbff717d298`.
- Scadenza artifact: `2026-12-12T09:44:35Z`.

**Stato device:** il nuovo percorso Termux `am start` → Activity → RunCommand → risposta file non è ancora stato testato sul dispositivo. Il risultato positivo UID 99120 / PID 31153 resta riferito esclusivamente al pulsante foreground del build #105. Il build #127 compila il nuovo endpoint ma non costituisce prova runtime. Una nuova prova richiede installazione del nuovo APK e autorizzazione one-shot esplicita dell'utente.

Nessun task è stato dispatchato o eseguito. `GOOSE_INVOCATION_GATE_PASSED = False` e `GOOSE_EXECUTION_GATE_PASSED = False` restano chiusi.


## Response-writer entry marker — 10 December 2026

The user-installed companion APK build #146 produced an isolated-service success message (UID 99162, PID 18462), while the Python TAB client still reported `Android bridge response timed out` after its 25-second deadline. This confirms the metadata-only isolated ping but does not confirm response-file publication or client receipt.

The Activity response-writer script now creates a request-specific private `.writer-started` marker after validating all response directories and before attempting the atomic JSON publication. The paired TAB transport checks for this marker on timeout, allowing the next authorized read-only probe to distinguish whether the writer script was entered from whether it successfully published the response. Contract tests assert the marker is emitted only after directory validation.

This is diagnostic instrumentation only. It has not been built or tested on-device. The prior one-shot authorization is consumed; no new device probe is authorized. No task payload, Goose invocation, task execution, deployment, or runtime mutation occurred. Both Goose gates remain false.


## Response-writer marker build #152 — 10 December 2026

The companion APK containing the request-correlated response-writer entry marker has now passed Android CI:

- Source head: `b91d66348c3419e9f540783ba50d33d3ca3c7a2a`.
- Android build run #152, ID `48432223976`: success; Gradle debug APK build and artifact upload completed.
- Artifact ID `16346848707`, name `termoose-isolated-bridge-debug-apk`, ZIP size 823,940 bytes.
- Artifact ZIP SHA-256: `2e5cb4d003b9c26c611a569d1125c4ad9f84286fd8f0cf41272f51861593ee83`.
- Extracted APK size: 2,569,182 bytes.
- Extracted APK SHA-256: `6d86359c7f7e15b0a9139d5ce8d06af0434743addbb30aa71be5adae38b9f5c4`.
- Artifact expires: `2026-12-12T23:39:48Z`.

The ZIP and extracted APK hashes were independently verified after download. This build includes the marker instrumentation; it has not yet been installed or tested on-device. The previous one-shot device authorization is consumed, so another device probe requires a new explicit authorization. The companion remains metadata-only; no task payload, Goose invocation, task execution, deployment, or runtime mutation occurred. Both Goose gates remain false.


## Response-writer publication stage diagnostics — 10 December 2026

A read-only device probe using the companion APK with callback instrumentation returned:

```text
TAB BRIDGE ERROR: Android bridge response timed out: response writer started but response file was not published
```

The Python transport successfully observed the private `.writer-started` marker. This proves that the response-writer script reached its marker creation after validating the response directory; it does **not** prove that the temporary payload was created, fsynced, atomically linked, or that Termux delivered its completion callback. No response JSON was visible to the client before its deadline.

Repository-side follow-up now advances the private marker through bounded stages (`writer_started`, `temporary_created`, `payload_fsynced`, `response_published`) and records only the failing stage, exception class, and numeric errno on a caught writer error. The transport validates and reports these finite marker values rather than collapsing every post-start failure into one generic timeout. This is diagnostic instrumentation, not a root-cause fix. CI and a new APK build/device test remain pending.

The one-shot read-only probe authorization is consumed. No task payload, Goose invocation, task execution, deployment, or runtime mutation occurred. Both Goose gates remain false.


## Staged response-writer diagnostics — companion build #159 (10 December 2026)

The follow-up read-only device probe returned:

```text
TAB BRIDGE ERROR: Android bridge response timed out: response writer started but response file was not published
```

This confirms that the writer script created its marker after response-directory validation, but it does not identify the failing operation. The companion now advances the marker through `writer_started`, `temporary_created`, `payload_fsynced`, and `response_published`; caught errors record a bounded stage, exception class, and numeric errno. The TAB client validates and decodes these marker values to report the last completed stage. This instrumentation is diagnostic, not a proven fix.

CI/build evidence:

- Android build #159, run ID `48435054461`: completed successfully; Gradle debug APK build and artifact upload succeeded.
- Source commit: `6a6b43237d352bc63389799034ff4c348fcc03ca`.
- Repository validation PR run #1752, ID `48435054482`: success.
- Artifact ID `16349626528`, ZIP size 824,115 bytes, ZIP SHA-256 `bf4d3c8f2366b1d622f9f11bd9ea0220c33331064a268b97b033f1908523f8e4`.
- Extracted APK size 2,569,686 bytes; SHA-256 `3db022c13ef9761537a3be4fcb4b5da5287c22ae9e86343ebfa483b3e2edea63`.
- Artifact expires `2026-12-12T23:58:00Z`.

The ZIP and APK hashes were verified after download. Build success does not prove device behavior. The user has not yet authorized installation/device testing of this new build. The prior one-shot authorization is consumed. No task payload, Goose invocation, task execution, deployment, or runtime mutation occurred; both Goose gates remain false.


## Response-writer publication fix — Termux Python compatibility (10 December 2026)

The latest authorized read-only device probe returned:

```text
TAB BRIDGE ERROR: Android bridge response timed out: response writer failed at publish_link (AttributeError, errno 0)
```

The staged marker proves that the writer reached `publish_link` after creating and fsyncing the temporary response payload. The reported `AttributeError` is consistent with the Termux Python runtime lacking the `os.link` attribute used by the previous publication implementation; the device result does not expose a Python traceback, so this is a strong code-level diagnosis rather than a traceback-confirmed cause.

The companion response writer now checks that the destination does not already exist in its private response directory and publishes the completed temporary file with `os.rename`, which provides atomic same-filesystem rename without depending on `os.link`. The Android contract test asserts this implementation and prevents reintroduction of the unavailable hard-link call. The private directory, random request ID, one-shot request, and transport serialization remain in place. The destination existence check and rename are separate operations; the guarantee assumes the private Termux directory is not concurrently modified by another process running under the same Android UID.

This is a repository-side fix only. It has not yet been built into an APK or verified on the device. The previous one-shot probe authorization is consumed; a new device probe requires fresh explicit authorization. No Goose invocation or task execution occurred, and both Goose gates remain false.


## Android build #163 — atomic response publication fallback (10 December 2026)

- Android isolated bridge workflow run: #163, ID `48437044038`, completed successfully.
- Repository validation: run #1760 (push, ID `48437033726`) and run #1761 (pull request, ID `48437044049`), completed successfully.
- Artifact ID: `16349428075`, name `termoose-isolated-bridge-debug-apk`, ZIP size 824,153 bytes.
- Artifact ZIP SHA-256: `585e4822b41c4daa3a1e14d3468f5e1224e22f2cef45a07d97d2ec93de6193c3`.
- Extracted APK size: 2,569,758 bytes.
- Extracted APK SHA-256: `65fd8d171fa9afda75b6adb89a62c06a1f91c3149378fcd509fb8eaec19e5237`.
- The APK contains the response-writer publication fallback documented above. Build success does not establish device-side end-to-end success.
- User pre-authorized one read-only `isolated_probe` after installing this updated APK. That authorization does not cover Goose invocation, task execution, or runtime mutation.


## Device result — response-writer cleanup failure (10 December 2026)

The latest read-only `isolated_probe` returned a successful protocol response from the isolated service (protocol version 1; host UID 11243; isolated UID 99171, PID 2791). Goose was not invoked, network access was not used, and execution was not performed. The companion Activity also displayed the isolated-process success message (UID 99173, PID 4150).

The response writer then failed with Termux exit code 1. Its traceback identifies an unconditional `Path.unlink()` on the temporary response path immediately after `os.rename(temporary, target)`. A successful rename moves the file to the target name, so the temporary path no longer exists; the subsequent unlink raises `FileNotFoundError`. This is a confirmed ordering bug in the writer, not a failure of the isolated service or response publication itself.

The writer now stops after the successful same-filesystem `os.rename`; it no longer tries to unlink the old temporary path. The Android contract test explicitly rejects that invalid cleanup. The successful rename remains the atomic publication step. CI and a rebuilt companion APK are required before another device test. The just-completed read-only probe authorization is consumed; a new device probe requires fresh explicit authorization. Both Goose gates remain false.


## Android build #167 — response-writer cleanup correction (10 December 2026)

- Android isolated bridge workflow run #167, ID `48439384047`, completed successfully on source commit `927da3b5a4329784398b773500c077ca76e4dda6`.
- Repository validation runs #1769 (ID `48439376914`) and #1770 (ID `48439384064`) / #1771 (ID `48439440816`) completed successfully on the related PR heads.
- Artifact ID `16351960423`; ZIP size 824,111 bytes; ZIP SHA-256 `580a3ade6d006bc512d5179889d172b728704ca239c3564fe31547fac2e2c813`.
- Extracted APK size 2,569,706 bytes; APK SHA-256 `0e85b85b7338a9c52a7d1856578d122a3a3674939f9dd1ec9992ead0757d549b`.
- The build includes the fix that stops response-writer cleanup after successful `os.rename`, avoiding the prior `FileNotFoundError` on the moved temporary path.

The user pre-authorized one read-only `isolated_probe` after installing this APK. That single authorization is reserved for the next post-install probe and does not authorize Goose invocation, task execution, deployment, or runtime mutation. The preceding device result proved the isolated service response (`status: ok`) but the writer callback failed during redundant cleanup; end-to-end response delivery is not yet verified. Both Goose gates remain false.



## Successful device round trip — Android build #167 (10 December 2026)

After installing companion APK build #167, the user ran the one pre-authorized read-only CLI probe on PR #146 head. The client received the correlated JSON response and printed:

```json
{
  "execution": "not-performed",
  "goose": "not-invoked",
  "network": "not-used",
  "operation": "isolated_probe",
  "result": {
    "bridge_state": null,
    "host_uid": 11243,
    "isolated_pid": 16504,
    "isolated_uid": 99174,
    "operation": "isolated_probe",
    "service_protocol_version": 1
  },
  "status": "ok"
}
```

The companion also displayed `Bridge operativo`. This verifies the complete read-only request/response round trip: Python CLI → Android Activity → Termux RunCommand → isolated service → response writer/file → Python CLI. It supersedes the prior statement that end-to-end response delivery was still unverified.

No task payload was dispatched or executed; Goose was not invoked and network access was not used. The one-shot device probe authorization is consumed. This result validates the metadata-only bridge path, not task execution, Goose isolation, or permission to open either Goose gate. `GOOSE_INVOCATION_GATE_PASSED = False` and `GOOSE_EXECUTION_GATE_PASSED = False` remain unchanged.
