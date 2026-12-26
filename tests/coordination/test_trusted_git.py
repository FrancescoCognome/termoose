from __future__ import annotations

import hashlib
import json
import resource
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from coordination.worker.trusted_git import (
    TrustedGitError, _apply_probe_limits, _read_version, _validate_binary_file,
    _validate_binary_parent_directory, load_trusted_git_config,
)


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

    def test_android_probe_limits_omit_address_space_cap(self):
        expected = [resource.RLIMIT_CPU, resource.RLIMIT_FSIZE]
        if hasattr(resource, "RLIMIT_CORE"):
            expected.append(resource.RLIMIT_CORE)
        with patch("coordination.worker.trusted_git.sys.platform", "android"):
            with patch("coordination.worker.trusted_git._lower_limit") as lower:
                _apply_probe_limits()
        self.assertEqual([call.args[0] for call in lower.call_args_list], expected)

    def test_non_android_probe_limits_keep_address_space_cap(self):
        expected = [resource.RLIMIT_CPU, resource.RLIMIT_FSIZE]
        if hasattr(resource, "RLIMIT_CORE"):
            expected.append(resource.RLIMIT_CORE)
        if not hasattr(resource, "RLIMIT_AS"):
            self.skipTest("RLIMIT_AS is unavailable")
        expected.append(resource.RLIMIT_AS)
        with patch("coordination.worker.trusted_git.sys.platform", "linux"):
            with patch("coordination.worker.trusted_git._lower_limit") as lower:
                _apply_probe_limits()
        self.assertEqual([call.args[0] for call in lower.call_args_list], expected)

    def test_android_version_probe_runs_without_address_space_cap(self):
        with patch("coordination.worker.trusted_git.sys.platform", "android"):
            self.assertEqual(_read_version(self.git, self.home), self.version)

    def test_loads_trusted_config_on_android(self):
        self.write_config()
        with patch("coordination.worker.trusted_git.sys.platform", "android"):
            result = load_trusted_git_config(self.home)
        self.assertEqual(result.executable, str(self.git))
        self.assertEqual(result.sha256, self.sha256)
        self.assertEqual(result.version, self.version)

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
            with self.assertRaisesRegex(TrustedGitError, "parent directory"):
                _validate_binary_parent_directory(parent, self.home.stat().st_uid)

    def test_allows_group_writable_binary_parent_owned_by_current_user_group(self):
        with tempfile.TemporaryDirectory() as temp:
            parent = Path(temp)
            parent.chmod(0o770)
            _validate_binary_parent_directory(parent, self.home.stat().st_uid)

    def test_allows_android_system_owned_group_writable_parent(self):
        info = SimpleNamespace(
            st_mode=stat.S_IFDIR | 0o771,
            st_uid=1000,
            st_gid=1000,
        )
        with patch.object(Path, "lstat", return_value=info):
            _validate_binary_parent_directory(Path("/data"), 11243)

    def test_rejects_group_writable_binary_parent_with_untrusted_group(self):
        info = SimpleNamespace(
            st_mode=stat.S_IFDIR | 0o770,
            st_uid=11243,
            st_gid=12345,
        )
        with patch.object(Path, "lstat", return_value=info):
            with self.assertRaisesRegex(TrustedGitError, "parent directory"):
                _validate_binary_parent_directory(Path("/tmp"), 11243)

    def test_rejects_trusted_group_when_directory_owner_is_not_its_trusted_pair(self):
        info = SimpleNamespace(
            st_mode=stat.S_IFDIR | 0o770,
            st_uid=11243,
            st_gid=1000,
        )
        with patch.object(Path, "lstat", return_value=info):
            with self.assertRaisesRegex(TrustedGitError, "parent directory"):
                _validate_binary_parent_directory(Path("/tmp"), 11243)

    def test_rejects_setuid_or_setgid_git_executable(self):
        with tempfile.TemporaryDirectory() as temp:
            executable = Path(temp) / "git"
            executable.write_bytes(self.git.read_bytes())
            executable.chmod(0o4700)
            with self.assertRaisesRegex(TrustedGitError, "executable failed owner/mode"):
                _validate_binary_file(executable, self.home.stat().st_uid)

    def test_rejects_symlink_executable(self):
        link = self.home / "git-link"
        link.symlink_to(self.git)
        self.write_config(executable=str(link))
        with self.assertRaisesRegex(TrustedGitError, "absolute, canonical and named git|non-symlink"):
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
