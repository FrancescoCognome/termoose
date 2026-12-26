from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from coordination.worker.policy_store import PolicyLoadError, load_local_policy


class LocalPolicyStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.policy_path = self.root / "tab-policy.json"
        self.write_policy()

    def tearDown(self):
        self.tmp.cleanup()

    def payload(self):
        return {
            "policy_id": "termux-local-v1",
            "allowed_checks": ["repository-validation", "coordination-tests"],
            "allowed_include": ["docs/**", "coordination/**"],
            "required_checks": ["repository-validation"],
            "denied_paths": ["docs/private/**"],
            "max_changed_files": 12,
            "max_runtime_seconds": 120,
            "max_output_bytes": 8192,
            "allowed_base_refs": ["main", "release/2026"],
        }

    def write_policy(self, raw=None, mode=0o600):
        if raw is None:
            raw = json.dumps(self.payload()).encode("utf-8")
        self.policy_path.write_bytes(raw)
        os.chmod(self.policy_path, mode)

    def load(self, path=None):
        return load_local_policy(path or self.policy_path, repository_root=self.repo)

    def test_loads_owner_controlled_policy_outside_repository(self):
        value = self.load()
        self.assertEqual(value.policy_id, "termux-local-v1")
        self.assertEqual(value.allowed_checks, ("repository-validation", "coordination-tests"))
        self.assertEqual(value.allowed_include, ("docs/**", "coordination/**"))
        self.assertEqual(value.required_checks, ("repository-validation",))
        self.assertEqual(value.max_runtime_seconds, 120)
        self.assertEqual(value.allowed_base_refs, ("main", "release/2026"))

    def test_receipt_publication_policy_defaults_closed(self):
        value = self.load()
        self.assertFalse(value.allow_receipt_post)
        self.assertFalse(value.owner_accepted_repo_wide_issues_write)

    def test_receipt_publication_policy_requires_explicit_local_flags(self):
        payload = self.payload()
        payload["allow_receipt_post"] = True
        payload["owner_accepted_repo_wide_issues_write"] = True
        self.write_policy(json.dumps(payload).encode())
        value = self.load()
        self.assertTrue(value.allow_receipt_post)
        self.assertTrue(value.owner_accepted_repo_wide_issues_write)

    def test_receipt_publication_policy_rejects_non_boolean_values(self):
        for key in ("allow_receipt_post", "owner_accepted_repo_wide_issues_write"):
            with self.subTest(key=key):
                payload = self.payload()
                payload[key] = "true"
                self.write_policy(json.dumps(payload).encode())
                with self.assertRaises(PolicyLoadError):
                    self.load()

    def test_max_grant_ttl_defaults_to_two_hours_and_can_be_bounded_locally(self):
        value = self.load()
        self.assertEqual(value.max_grant_ttl_seconds, 7200)
        payload = self.payload()
        payload["max_grant_ttl_seconds"] = 3600
        self.write_policy(json.dumps(payload).encode())
        self.assertEqual(self.load().max_grant_ttl_seconds, 3600)

    def test_max_grant_ttl_rejects_boolean_and_out_of_range_values(self):
        for invalid in (True, 1199, 604801):
            with self.subTest(invalid=invalid):
                payload = self.payload()
                payload["max_grant_ttl_seconds"] = invalid
                self.write_policy(json.dumps(payload).encode())
                with self.assertRaises(PolicyLoadError):
                    self.load()

    def test_unsafe_base_ref_rejected(self):
        value = self.payload()
        value["allowed_base_refs"] = ["../outside"]
        self.write_policy(json.dumps(value).encode())
        with self.assertRaises(PolicyLoadError):
            self.load()

    def test_relative_path_rejected(self):
        with self.assertRaises(PolicyLoadError):
            load_local_policy("tab-policy.json", repository_root=self.repo)

    def test_policy_inside_repository_rejected(self):
        inside = self.repo / "policy.json"
        inside.write_bytes(self.policy_path.read_bytes())
        os.chmod(inside, 0o600)
        with self.assertRaises(PolicyLoadError):
            self.load(inside)

    def test_symlink_rejected(self):
        link = self.root / "policy-link.json"
        try:
            link.symlink_to(self.policy_path)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaises(PolicyLoadError):
            self.load(link)

    def test_group_or_world_writable_file_rejected(self):
        os.chmod(self.policy_path, 0o620)
        with self.assertRaises(PolicyLoadError):
            self.load()

    def test_oversized_file_rejected(self):
        self.write_policy(b" " * (16 * 1024 + 1))
        with self.assertRaises(PolicyLoadError):
            self.load()

    def test_duplicate_json_keys_rejected(self):
        self.write_policy(b'{"policy_id":"one","policy_id":"two","allowed_checks":[],"allowed_include":["docs/**"],"required_checks":["repository-validation"]}')
        with self.assertRaises(PolicyLoadError):
            self.load()

    def test_unknown_property_rejected(self):
        value = self.payload()
        value["shell"] = ["sh", "-c"]
        self.write_policy(json.dumps(value).encode())
        with self.assertRaises(PolicyLoadError):
            self.load()

    def test_invalid_boolean_limit_rejected(self):
        value = self.payload()
        value["max_runtime_seconds"] = True
        self.write_policy(json.dumps(value).encode())
        with self.assertRaises(PolicyLoadError):
            self.load()

    def test_invalid_utf8_rejected(self):
        self.write_policy(b'{"policy_id":"\xff"}')
        with self.assertRaises(PolicyLoadError):
            self.load()


if __name__ == "__main__":
    unittest.main()
