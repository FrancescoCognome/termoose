import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ANDROID = ROOT / "integrations/android/isolated-agent"
MANIFEST = ANDROID / "app/src/main/AndroidManifest.xml"
PROVIDER = ANDROID / "app/src/main/java/io/termoose/isolatedbridge/TermuxBridgeProvider.java"
SERVICE = ANDROID / "app/src/main/java/io/termoose/isolatedbridge/IsolatedProbeService.java"
GRADLE = ANDROID / "app/build.gradle.kts"
ANDROID_NS = "{http://schemas.android.com/apk/res/android}"


class IsolatedBridgeContractTests(unittest.TestCase):
    def test_manifest_declares_only_exported_provider_and_isolated_service(self):
        root = ET.parse(MANIFEST).getroot()
        self.assertEqual([], root.findall("uses-permission"))
        app = root.find("application")
        self.assertIsNotNone(app)
        provider = app.find("provider")
        service = app.find("service")
        self.assertIsNotNone(provider)
        self.assertIsNotNone(service)
        self.assertEqual("true", provider.get(ANDROID_NS + "exported"))
        self.assertEqual("false", provider.get(ANDROID_NS + "grantUriPermissions"))
        self.assertEqual("true", service.get(ANDROID_NS + "isolatedProcess"))
        self.assertEqual("false", service.get(ANDROID_NS + "exported"))
        self.assertEqual(":isolated", service.get(ANDROID_NS + "process"))
        self.assertEqual("false", app.get(ANDROID_NS + "usesCleartextTraffic"))

    def test_provider_authenticates_the_binder_uid_and_allows_only_termux(self):
        source = PROVIDER.read_text(encoding="utf-8")
        self.assertIn("Binder.getCallingUid()", source)
        self.assertIn('TERMUX_PACKAGE = "com.termux"', source)
        self.assertIn("getPackagesForUid(callerUid)", source)
        self.assertIn("packages.length != 1", source)
        self.assertIn('if (!"ping".equals(method))', source)
        self.assertIn("UserHandle.getUserHandleForUid(callerUid)", source)
        self.assertIn("Process.myUserHandle()", source)

    def test_isolated_service_returns_metadata_only(self):
        source = SERVICE.read_text(encoding="utf-8")
        self.assertIn("Process.myUid()", source)
        self.assertIn("Process.myPid()", source)
        self.assertIn("Messenger", source)
        self.assertNotIn("ProcessBuilder", source)
        self.assertNotIn("Runtime.getRuntime", source)
        self.assertNotIn("java.net.", source)
        self.assertNotIn("android.system.Os.", source)

    def test_probe_targets_published_sdk_without_runtime_permissions(self):
        gradle = GRADLE.read_text(encoding="utf-8")
        self.assertIn("compileSdk = 36", gradle)
        self.assertIn("targetSdk = 35", gradle)


if __name__ == "__main__":
    unittest.main()
