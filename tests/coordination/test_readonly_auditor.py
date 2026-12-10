from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from coordination.worker.readonly_auditor import AuditError, audit_repository, main


class ReadOnlyAuditorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        self.env = dict(os.environ)
        self.env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                         "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0"})
        self.git("init", "-q")
        self.git("config", "user.name", "TAB test")
        self.git("config", "user.email", "tab-test@example.invalid")
        (self.root / "valid.py").write_text("value = 1\n", encoding="utf-8")
        (self.root / "valid.json").write_text('{"value": 1}\n', encoding="utf-8")
        self.git("add", "valid.py", "valid.json")
        self.git("commit", "-qm", "fixture")

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], env=self.env,
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, check=True)

    def test_clean_audit_is_json_compatible_and_does_not_mutate_checkout(self):
        head_before = self.git("rev-parse", "HEAD").stdout
        index = self.root / ".git" / "index"
        index_before = hashlib.sha256(index.read_bytes()).hexdigest()
        source_before = hashlib.sha256((self.root / "valid.py").read_bytes()).hexdigest()
        report = audit_repository(self.root)
        self.assertEqual(report["schema"], "TAB-repository-audit-v1")
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["execution"], "not-performed")
        self.assertEqual(report["goose"], "not-invoked")
        json.dumps(report)
        self.assertEqual(self.git("rev-parse", "HEAD").stdout, head_before)
        self.assertEqual(hashlib.sha256(index.read_bytes()).hexdigest(), index_before)
        self.assertEqual(hashlib.sha256((self.root / "valid.py").read_bytes()).hexdigest(), source_before)
        self.assertEqual(self.git("status", "--porcelain").stdout, b"")

    def test_secret_finding_redacts_value(self):
        secret = "ghp_" + "A" * 30
        (self.root / "credential.txt").write_text(secret + "\n", encoding="ascii")
        report = audit_repository(self.root)
        self.assertEqual(report["status"], "findings")
        rendered = json.dumps(report)
        self.assertNotIn(secret, rendered)
        self.assertTrue(any(item.get("rule_id") == "github-token" for item in report["findings"]))

    def test_invalid_python_is_reported_without_execution(self):
        (self.root / "broken.py").write_text("if True print('no')\n", encoding="utf-8")
        report = audit_repository(self.root)
        self.assertEqual(report["status"], "findings")
        self.assertTrue(any(item.get("rule_id") == "invalid-source" for item in report["findings"]))

    def test_symlink_is_reported_and_target_is_not_read(self):
        target = Path(self.temp.name) / "outside.txt"
        target.write_text("outside\n", encoding="utf-8")
        (self.root / "linked.txt").symlink_to(target)
        report = audit_repository(self.root)
        self.assertEqual(report["status"], "findings")
        self.assertTrue(any(item.get("rule_id") == "symlink" for item in report["findings"]))
        self.assertEqual(target.read_text(encoding="utf-8"), "outside\n")

    def test_relative_root_is_blocked(self):
        with self.assertRaises(AuditError):
            audit_repository("relative/path")

    def test_cli_returns_stable_blocked_exit_code(self):
        self.assertEqual(main(["--repo", str(self.root / "missing")]), 2)


if __name__ == "__main__":
    unittest.main()
