import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ANDROID = ROOT / "integrations/android/isolated-agent"
MANIFEST = ANDROID / "app/src/main/AndroidManifest.xml"
PROVIDER = ANDROID / "app/src/main/java/io/termoose/isolatedbridge/TermuxBridgeProvider.java"
RECEIVER = ANDROID / "app/src/main/java/io/termoose/isolatedbridge/TermuxPingReceiver.java"
SERVICE = ANDROID / "app/src/main/java/io/termoose/isolatedbridge/IsolatedProbeService.java"
ACTIVITY = ANDROID / "app/src/main/java/io/termoose/isolatedbridge/TermuxRunCommandActivity.java"
RESULT_RECEIVER = ANDROID / "app/src/main/java/io/termoose/isolatedbridge/TermuxCommandResultReceiver.java"
REGISTRY = ANDROID / "app/src/main/java/io/termoose/isolatedbridge/BridgeRequestRegistry.java"
GRADLE = ANDROID / "app/build.gradle.kts"
ANDROID_NS = "{http://schemas.android.com/apk/res/android}"


class IsolatedBridgeContractTests(unittest.TestCase):
    def test_manifest_declares_run_command_permission_and_launcher(self):
        root = ET.parse(MANIFEST).getroot()
        permissions = [node.get(ANDROID_NS + "name") for node in root.findall("uses-permission")]
        self.assertIn("com.termux.permission.RUN_COMMAND", permissions)
        app = root.find("application")
        self.assertIsNotNone(app)
        activity = app.find("activity")
        provider = app.find("provider")
        receiver = app.find("receiver")
        service = app.find("service")
        self.assertIsNotNone(activity)
        self.assertIsNotNone(provider)
        self.assertIsNotNone(receiver)
        self.assertIsNotNone(service)
        result_receiver = app.findall("receiver")[1]
        self.assertEqual(".TermuxCommandResultReceiver", result_receiver.get(ANDROID_NS + "name"))
        self.assertEqual("false", result_receiver.get(ANDROID_NS + "exported"))
        self.assertEqual(".TermuxRunCommandActivity", activity.get(ANDROID_NS + "name"))
        self.assertEqual("singleTop", activity.get(ANDROID_NS + "launchMode"))
        self.assertEqual("true", activity.get(ANDROID_NS + "exported"))
        self.assertEqual(["android.intent.action.MAIN"], [
            node.get(ANDROID_NS + "name") for node in activity.findall("./intent-filter/action")
        ])
        self.assertEqual("true", provider.get(ANDROID_NS + "exported"))
        self.assertEqual("false", provider.get(ANDROID_NS + "grantUriPermissions"))
        self.assertEqual("true", receiver.get(ANDROID_NS + "exported"))
        actions = [node.get(ANDROID_NS + "name") for node in receiver.findall("./intent-filter/action")]
        self.assertEqual(["io.termoose.isolatedbridge.PING"], actions)
        self.assertEqual("true", service.get(ANDROID_NS + "isolatedProcess"))
        self.assertEqual("false", service.get(ANDROID_NS + "exported"))
        self.assertEqual(":isolated", service.get(ANDROID_NS + "process"))
        self.assertEqual("false", app.get(ANDROID_NS + "usesCleartextTraffic"))

    def test_provider_keeps_its_binder_uid_check(self):
        source = PROVIDER.read_text(encoding="utf-8")
        self.assertIn("Binder.getCallingUid()", source)
        self.assertIn('TERMUX_PACKAGE = "com.termux"', source)
        self.assertIn("getPackagesForUid(callerUid)", source)
        self.assertIn("packages.length != 1", source)
        self.assertIn('if (!"ping".equals(method))', source)
        self.assertIn("UserHandle.getUserHandleForUid(callerUid)", source)
        self.assertIn("Process.myUserHandle()", source)

    def test_activity_exposes_only_fixed_read_only_bridge_requests(self):
        source = ACTIVITY.read_text(encoding="utf-8")
        self.assertIn("ACTION_BRIDGE_REQUEST", source)
        self.assertIn("EXTRA_REQUEST_ID", source)
        self.assertIn("EXTRA_NONCE", source)
        self.assertIn("EXTRA_OPERATION", source)
        self.assertIn("EXTRA_EXPIRES_AT", source)
        self.assertIn("extras.size() != 4", source)
        self.assertIn("requestIdValue instanceof String", source)
        self.assertIn("nonceValue instanceof String", source)
        self.assertIn("expiresAtValue instanceof Integer", source)
        self.assertIn("catch (RuntimeException exception)", source)
        self.assertIn("BridgeRequestRegistry.consumeExternalRequest", source)
        self.assertIn('"status".equals(operation) || "isolated_probe".equals(operation)', source)
        self.assertIn("publishBridgeResponse", source)
        self.assertIn("RESULT_TIMEOUT_MILLIS = 8_000L", source)
        self.assertIn("else if (termuxResultReceived)", source)
        self.assertIn("else if (bridgeResultReceived)", source)
        self.assertIn("responseWriterScript", source)
        self.assertIn("writer-started", source)
        self.assertIn("writer_started", source)
        self.assertIn("temporary_created", source)
        self.assertIn("payload_fsynced", source)
        self.assertIn("response_published", source)
        self.assertIn('mark(\\\"error:\\\" + stage +', source)
        self.assertIn('"response_writer".equals(intent.getStringExtra("phase"))', source)
        self.assertIn("pendingResponseWriterRequestId", source)
        self.assertIn('writeResponse.putExtra("com.termux.RUN_COMMAND_PENDING_INTENT"', source)
        self.assertIn("handleResponseWriterResult(intent)", source)
        self.assertIn("Base64.NO_WRAP", source)
        self.assertIn("O_EXCL", source)
        self.assertIn("O_NOFOLLOW", source)
        self.assertIn("os.path.lexists(target)", source)
        self.assertIn("os.rename(temporary, target)", source)
        self.assertNotIn("os.link(temporary, target", source)
        self.assertNotIn("temporary.unlink()", source)
        self.assertIn("RUN_COMMAND_STDIN", source)
        self.assertNotIn("ProcessBuilder", source)
        self.assertNotIn("Runtime.getRuntime", source)

    def test_external_request_registry_enforces_one_use_nonce_and_expiry(self):
        source = REGISTRY.read_text(encoding="utf-8")
        self.assertIn("consumeExternalRequest", source)
        self.assertIn("EXTERNAL_REQUESTS.putIfAbsent", source)
        self.assertIn("EXTERNAL_REQUESTS.entrySet().removeIf", source)
        self.assertIn("expiresAtEpochSeconds > nowEpochSeconds + 30L", source)
        self.assertIn("MIN_EXTERNAL_INTERVAL_MILLIS = 1_000L", source)
        self.assertIn("LAST_EXTERNAL_ACCEPTED.compareAndSet", source)

    def test_launcher_uses_permission_protected_termux_run_command(self):
        source = ACTIVITY.read_text(encoding="utf-8")
        self.assertIn('new Intent("com.termux.RUN_COMMAND")', source)
        self.assertIn('setClassName(TERMUX_PACKAGE, "com.termux.app.RunCommandService")', source)
        self.assertIn('"$PREFIX/bin/bash"', source)
        self.assertIn('new String[]{"-s"}', source)
        self.assertIn('"com.termux.RUN_COMMAND_STDIN"', source)
        self.assertIn("am broadcast --user 0 --receiver-foreground", source)
        self.assertIn('"com.termux.RUN_COMMAND_PENDING_INTENT"', source)
        self.assertIn("PendingIntent.FLAG_ONE_SHOT", source)
        self.assertIn("PendingIntent.FLAG_MUTABLE", source)
        self.assertIn("TermuxCommandResultReceiver.class", source)
        self.assertIn("BridgeRequestRegistry.issue()", source)
        self.assertIn("requestPermissions(new String[]{RUN_COMMAND_PERMISSION}", source)
        self.assertIn("allow-external-apps=true", source)
        self.assertNotIn("Runtime.getRuntime().exec", source)
        self.assertNotIn("ProcessBuilder", source)

    def test_receiver_requires_one_use_capability_and_checks_visible_sender_uid(self):
        source = RECEIVER.read_text(encoding="utf-8")
        self.assertIn("getSentFromUid()", source)
        self.assertIn('TERMUX_PACKAGE = "com.termux"', source)
        self.assertIn("getPackagesForUid(uid)", source)
        self.assertIn("TERMUX_PACKAGE.equals(packageName)", source)
        self.assertIn("BridgeRequestRegistry.consume(requestToken)", source)
        self.assertIn("extras.size() != 1", source)
        self.assertIn("extras.containsKey(EXTRA_REQUEST_TOKEN)", source)
        self.assertIn("Process.SHELL_UID", source)
        self.assertIn("Process.ROOT_UID", source)
        self.assertIn("UserHandle.getUserHandleForUid(uid)", source)
        self.assertIn("Build.VERSION.SDK_INT >= 34", source)
        self.assertIn("isOrderedBroadcast()", source)
        self.assertIn("goAsync()", source)
        self.assertIn("TIMEOUT_SECONDS = 3", source)
        self.assertIn("pending.setResultExtras(result)", source)
        self.assertIn("isolated_service_bind_rejected", source)
        self.assertIn("isolated_service_bind_timeout", source)
        self.assertIn("isolated_service_ping_timeout", source)
        self.assertIn('String stage = "prepare_callbacks"', source)
        self.assertIn('stage = "create_callback_handler"', source)
        self.assertIn('stage = "create_reply_messenger"', source)
        self.assertIn('stage = "create_service_connection"', source)
        self.assertIn('stage = "create_service_intent"', source)
        self.assertIn('stage = "bind_service"', source)
        self.assertIn('context.getApplicationContext()', source)
        self.assertIn('appContext.bindService(serviceIntent, connection, Context.BIND_AUTO_CREATE)', source)
        self.assertIn('appContext.unbindService(connection)', source)
        self.assertIn('stage = "await_bind"', source)
        self.assertIn('if (callbackThread != null)', source)
        self.assertIn('if (bound && connection != null)', source)
        self.assertIn('"isolated_service_" + stage + "_security_exception"', source)
        self.assertIn('"isolated_service_" + stage + "_ipc_error"', source)
        self.assertIn('exception.getClass().getSimpleName()', source)
        self.assertIn('"unknown" : exceptionType', source)
        self.assertNotIn('"isolated_ping_failed"', source)
        self.assertNotIn("packages.length != 1", source)
        self.assertNotIn("ProcessBuilder", source)
        self.assertNotIn("Runtime.getRuntime", source)
        self.assertNotIn("java.net.", source)

    def test_termux_result_receiver_forwards_bounded_native_diagnostics(self):
        source = RESULT_RECEIVER.read_text(encoding="utf-8")
        self.assertIn('RESULT_BUNDLE = "result"', source)
        self.assertIn("getBundleExtra(RESULT_BUNDLE)", source)
        self.assertIn('getInt("exitCode"', source)
        self.assertIn('getInt("err"', source)
        self.assertIn('getString("errmsg"', source)
        self.assertIn("MAX_DIAGNOSTIC_CHARS = 2_000", source)
        self.assertIn("setPackage(context.getPackageName())", source)
        self.assertIn('response.putExtra("phase", intent.getStringExtra("phase"))', source)
        self.assertIn('response.putExtra("request_id", intent.getStringExtra("request_id"))', source)

    def test_request_capability_is_random_short_lived_and_single_use(self):
        source = REGISTRY.read_text(encoding="utf-8")
        self.assertIn("new byte[32]", source)
        self.assertIn("TOKEN_TTL_MILLIS = 30_000L", source)
        self.assertIn("RANDOM.nextBytes(bytes)", source)
        self.assertIn("TOKENS.remove(token)", source)

    def test_isolated_service_returns_metadata_only(self):
        source = SERVICE.read_text(encoding="utf-8")
        self.assertIn("Process.myUid()", source)
        self.assertIn("Process.myPid()", source)
        self.assertIn("Messenger", source)
        self.assertNotIn("ProcessBuilder", source)
        self.assertNotIn("Runtime.getRuntime", source)
        self.assertNotIn("java.net.", source)
        self.assertNotIn("android.system.Os.", source)

    def test_documentation_explains_run_command_setup_and_scope(self):
        readme = (ANDROID / "README.md").read_text(encoding="utf-8")
        self.assertIn("com.termux.app.RunCommandService", readme)
        self.assertIn("RUN_COMMAND", readme)
        self.assertIn("allow-external-apps=true", readme)
        self.assertIn("one-use capability", readme)
        self.assertIn("GOOSE_EXECUTION_GATE_PASSED = False", readme)

    def test_probe_targets_published_sdk(self):
        gradle = GRADLE.read_text(encoding="utf-8")
        self.assertIn("compileSdk = 36", gradle)
        self.assertIn("targetSdk = 35", gradle)


if __name__ == "__main__":
    unittest.main()
