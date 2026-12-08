from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ANDROID = ROOT / "integrations/android/isolated-agent"
JAVA = ANDROID / "app/src/main/java/io/termoose/isolatedbridge"


def test_android_manifest_declares_termux_run_command_entrypoint():
    manifest = (ANDROID / "app/src/main/AndroidManifest.xml").read_text()
    assert 'uses-permission android:name="com.termux.permission.RUN_COMMAND"' in manifest
    assert 'android:name=".TermuxRunCommandActivity"' in manifest
    assert 'android.intent.action.MAIN' in manifest
    assert 'android:name=".TermuxPingReceiver"' in manifest
    assert 'android:isolatedProcess="true"' in manifest


def test_launcher_uses_only_fixed_termux_run_command_and_stdin_script():
    activity = (JAVA / "TermuxRunCommandActivity.java").read_text()
    assert 'new Intent("com.termux.RUN_COMMAND")' in activity
    assert 'setClassName(TERMUX_PACKAGE, "com.termux.app.RunCommandService")' in activity
    assert '"$PREFIX/bin/bash"' in activity
    assert 'new String[]{"-s"}' in activity
    assert '"com.termux.RUN_COMMAND_STDIN"' in activity
    assert 'TermuxPingReceiver.EXTRA_REQUEST_TOKEN' in activity
    assert 'BridgeRequestRegistry.issue()' in activity
    assert 'requestPermissions(new String[]{RUN_COMMAND_PERMISSION}' in activity
    assert 'com.termux.RUN_COMMAND_ARGUMENTS' in activity


def test_receiver_requires_one_use_capability_and_checks_visible_sender_uid():
    receiver = (JAVA / "TermuxPingReceiver.java").read_text()
    assert 'extras.size() != 1' in receiver
    assert 'extras.containsKey(EXTRA_REQUEST_TOKEN)' in receiver
    assert 'BridgeRequestRegistry.consume(requestToken)' in receiver
    assert 'getSentFromUid()' in receiver
    assert 'termuxUidRejection(context, senderUid)' in receiver
    assert 'Process.SHELL_UID' in receiver
    assert 'Process.ROOT_UID' in receiver
    assert 'TERMUX_PACKAGE.equals(packageName)' in receiver
    assert 'isolated_ping_ok' in receiver


def test_request_capability_is_random_short_lived_and_single_use():
    registry = (JAVA / "BridgeRequestRegistry.java").read_text()
    assert 'new byte[32]' in registry
    assert 'TOKEN_TTL_MILLIS = 30_000L' in registry
    assert 'TOKENS.remove(token)' in registry
    assert 'RANDOM.nextBytes(bytes)' in registry


def test_termux_probe_does_not_open_goose_or_task_execution_gate():
    activity = (JAVA / "TermuxRunCommandActivity.java").read_text()
    receiver = (JAVA / "TermuxPingReceiver.java").read_text()
    assert "coordination.worker" not in activity
    assert "ProcessBuilder" not in receiver
    assert "Runtime.getRuntime().exec" not in receiver
    assert "GOOSE_EXECUTION_GATE_PASSED" not in receiver
    readme = (ANDROID / "README.md").read_text()
    assert "GOOSE_EXECUTION_GATE_PASSED = False" in readme
    assert "allow-external-apps=true" in readme
