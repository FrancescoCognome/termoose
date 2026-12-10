# TAB Android Activity component diagnostic — 2026-12-09

## Device observation

The user ran the launcher-activity query for package `io.termoose.isolatedbridge.debug`. Android returned:

```text
io.termoose.isolatedbridge.debug/io.termoose.isolatedbridge.TermuxRunCommandActivity
```

This confirms that Package Manager exposes the launcher Activity, and gives its fully qualified class name. The previous transport component used the shorthand `io.termoose.isolatedbridge.debug/.TermuxRunCommandActivity`, which expands the relative class against the debug application ID and therefore names a different class.

## Repository correction

- Set the fixed explicit component to `io.termoose.isolatedbridge.debug/io.termoose.isolatedbridge.TermuxRunCommandActivity`.
- Updated the transport test to assert the exact package/class component.
- Preserve up to 1,000 characters of bounded `am start` output in launch errors, so a future failure includes Android's diagnostic instead of discarding it.
- The transport remains fixed-purpose: no shell, arbitrary command, arbitrary path, task dispatch, or Goose invocation.

## Verification status

The repository changes and mock-based tests are committed on the PR #146 branch. The device observation only confirms Activity resolution; the corrected CLI-to-Activity-to-response-file flow has **not** yet been retried on the device. A new one-shot user authorization is required before running that probe. Goose invocation and execution gates remain closed.
