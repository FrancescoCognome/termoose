"""Offline checks for Termux ProcessSpec derivation."""
from pathlib import Path
import unittest

from apps.router.termux_specs import build_termux_process_specs


class TermuxProcessSpecTests(unittest.TestCase):
    def test_builds_only_single_process_routes(self):
        specs = build_termux_process_specs("/termux/home")
        self.assertEqual(set(specs), {"agenda", "coding"})

    def test_agenda_matches_captured_launcher(self):
        spec = build_termux_process_specs("/termux/home")["agenda"]
        self.assertEqual(spec.command[0], "/termux/home/llama.cpp/build/bin/llama-server")
        self.assertTrue(any("gemma-cal-e4b-Q4_K_M.gguf" in arg for arg in spec.command))
        self.assertEqual(spec.health_url, "http://127.0.0.1:8090/health")
        self.assertEqual(spec.env["LD_LIBRARY_PATH"], "")
        self.assertFalse(any("pkill" in arg for arg in spec.command))

    def test_coding_matches_captured_launcher(self):
        spec = build_termux_process_specs(Path("/termux/home"))["coding"]
        self.assertTrue(any("MiniCPM5-2B-Q8_0.gguf" in arg for arg in spec.command))
        self.assertIn("/vendor/lib64", spec.env["LD_LIBRARY_PATH"])
        self.assertEqual(spec.health_url, "http://127.0.0.1:8086/health")
        self.assertIn("--load-mode", spec.command)
        self.assertFalse(any("pkill" in arg for arg in spec.command))

    def test_does_not_claim_chat_or_classifier_lifecycle(self):
        specs = build_termux_process_specs("/termux/home")
        self.assertNotIn("chat", specs)
        self.assertNotIn("classifier", specs)


if __name__ == "__main__":
    unittest.main()
