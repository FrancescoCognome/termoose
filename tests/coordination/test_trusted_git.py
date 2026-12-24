from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
import unittest

from coordination.worker.trusted_git import TrustedGitError, load_trusted_git_config


class TrustedGitConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.config_dir = self.home / ".config" / "termoose"
        self.config_dir.mkdir(parents=True, mode=0o700)
        self.home.chmod(0o700)
        (self.home / ".config").chmod(0o700)
        self.config_dir.chmod(0o700)
        candidate = shutil.which("git")
        if candidate is None:
            self.skipTest("Git is unavailable in the test environment")
        self.git = Path(candidate).resolve(strict=True)
        self.sha256 = hashlib.sha256(self.git.read_bytes()).hexdigest()
        self.version = subprocess.run(
            [str(self.git), "--version"], check=True, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True,
        ).stdout.strip()
        self.config_path = self.config_dir / "trusted-git.json"

    def tearDown(self):
        self.temp.cleanup()

    def write_config(self, *, executable=None, sha256=None, version=None, raw=None):
        if raw is None:
            raw = json.dumps({
                "schema": "TAB-trusted-git-v1",
                "executable": str(executable or self.git),
                "sha256": sha256 or self.sha256,
                "version": version or self.version,
            })
        self.config_path.write_text(raw, encoding="utf-8")
        self.config_path.chmod(0o600)

    def test_loads_absolute_binary_with_matching_hash_and_version(self):
        self.write_config()
        result = load_trusted_git_config(self.home)
        self.assertEqual(result.executable, str(self.git))
        self.assertEqual(result.sha256, self.sha256)
        self.assertEqual(result.version, self.version)

    def test_rejects_hash_mismatch_before_version_probe(self):
        self.write_config(sha256="0" * 64)
        with self.assertRaisesRegex(TrustedGitError, "SHA-256"):
            load_trusted_git_config(self.home)

    def test_rejects_version_mismatch(self):
        self.write_config(version="git version 0.0.0")
        with self.assertRaisesRegex(TrustedGitError, "version"):
            load_trusted_git_config(self.home)

    def test_rejects_duplicate_json_keys(self):
        self.write_config(raw=(
            '{"schema":"TAB-trusted-git-v1","schema":"TAB-trusted-git-v1",'
            f'"executable":{json.dumps(str(self.git))},'
            f'"sha256":{json.dumps(self.sha256)},'
            f'"version":{json.dumps(self.version)}}}'
        ))
        with self.assertRaisesRegex(TrustedGitError, "duplicate"):
            load_trusted_git_config(self.home)

    def test_rejects_group_or_world_readable_config_file(self):
        self.write_config()
        self.config_path.chmod(0o644)
        with self.assertRaisesRegex(TrustedGitError, "mode"):
            load_trusted_git_config(self.home)

    def test_rejects_insecure_config_directory(self):
        self.write_config()
        self.config_dir.chmod(0o755)
        with self.assertRaisesRegex(TrustedGitError, "directory"):
            load_trusted_git_config(self.home)

    def test_rejects_world_writable_binary_parent(self):
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp)
            parent.chmod(0o777)
            executable = parent / "git"
            executable.write_bytes(self.git.read_bytes())
            executable.chmod(0o700)
            digest = hashlib.sha256(executable.read_bytes()).hexdigest()
            version = subprocess.run(
                [str(executable), "--version"], check=True, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, text=True,
            ).stdout.strip()
            self.write_config(executable=str(executable), sha256=digest, version=version)
            with self.assertRaisesRegex(TrustedGitError, "parent directory"):
                load_trusted_git_config(self.home)

    def test_rejects_group_writable_binary_parent_even_when_owned_by_current_user(self):
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp)
            parent.chmod(0o770)
            executable = parent / "git"
            executable.write_bytes(self.git.read_bytes())
            executable.chmod(0o700)
            digest = hashlib.sha256(executable.read_bytes()).hexdigest()
            version = subprocess.run(
                [str(executable), "--version"], check=True, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, text=True,
            ).stdout.strip()
            self.write_config(executable=str(executable), sha256=digest, version=version)
            with self.assertRaisesRegex(TrustedGitError, "parent directory"):
                load_trusted_git_config(self.home)

    def test_rejects_setuid_or_setgid_git_executable(self):
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp)
            parent.chmod(0o700)
            executable = parent / "git"
            executable.write_bytes(self.git.read_bytes())
            executable.chmod(0o4700)
            digest = hashlib.sha256(executable.read_bytes()).hexdigest()
            version = subprocess.run(
                [str(executable), "--version"], check=True, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, text=True,
            ).stdout.strip()
            self.write_config(executable=str(executable), sha256=digest, version=version)
            with self.assertRaisesRegex(TrustedGitError, "executable failed owner/mode"):
                load_trusted_git_config(self.home)

    def test_rejects_symlink_executable(self):
        link = self.home / "git-link"
        link.symlink_to(self.git)
        self.write_config(executable=str(link))
        with self.assertRaisesRegex(TrustedGitError, "absolute and canonical|non-symlink"):
            load_trusted_git_config(self.home)

    def test_read_only_probe_returns_candidate_without_writing_config(self):
        from unittest.mock import patch
        from coordination.worker.trusted_git import probe_git_candidate
        with patch("coordination.worker.trusted_git.shutil.which", return_value=str(self.git)):
            result = probe_git_candidate()
        self.assertEqual(result.executable, str(self.git))
        self.assertEqual(result.sha256, self.sha256)
        self.assertEqual(result.version, self.version)
        self.assertFalse(self.config_path.exists())

    def test_rejects_missing_config(self):
        with self.assertRaises(TrustedGitError):
            load_trusted_git_config(self.home)


if __name__ == "__main__":
    unittest.main()
