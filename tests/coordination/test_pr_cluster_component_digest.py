from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

from coordination.worker.pr_cluster_component_digest import (
    COMPONENT_FILES,
    ComponentDigestError,
    compute_component_digest,
)


class ComponentDigestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        for relative in COMPONENT_FILES:
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"trusted fixture: {relative}\n", encoding="utf-8")
            os.chmod(path, 0o600)

    def tearDown(self):
        self.temp.cleanup()

    def test_digest_is_deterministic_and_changes_when_a_component_changes(self):
        first = compute_component_digest(self.root, auditor_version="2026.12.14-r3.5.4")
        second = compute_component_digest(self.root, auditor_version="2026.12.14-r3.5.4")
        self.assertEqual(first, second)
        changed = self.root / COMPONENT_FILES[0]
        changed.write_text("changed trusted fixture\n", encoding="utf-8")
        self.assertNotEqual(
            first,
            compute_component_digest(self.root, auditor_version="2026.12.14-r3.5.4"),
        )

    def test_auditor_version_is_bound_to_digest(self):
        first = compute_component_digest(self.root, auditor_version="2026.12.14-r3.5.4")
        second = compute_component_digest(self.root, auditor_version="2026.12.13-r3.5.3")
        self.assertNotEqual(first, second)

    def test_missing_component_fails_closed(self):
        (self.root / COMPONENT_FILES[0]).unlink()
        with self.assertRaises(ComponentDigestError):
            compute_component_digest(self.root, auditor_version="2026.12.14-r3.5.4")

    def test_symlink_component_fails_closed(self):
        path = self.root / COMPONENT_FILES[0]
        target = self.root / "replacement.txt"
        target.write_text("replacement", encoding="utf-8")
        path.unlink()
        try:
            path.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ComponentDigestError):
            compute_component_digest(self.root, auditor_version="2026.12.14-r3.5.4")

    def test_group_or_world_writable_component_directory_fails_closed(self):
        directory = self.root / "coordination"
        os.chmod(directory, 0o777)
        with self.assertRaises(ComponentDigestError):
            compute_component_digest(self.root, auditor_version="2026.12.14-r3.5.4")

    def test_invalid_auditor_version_fails_closed(self):
        with self.assertRaises(ComponentDigestError):
            compute_component_digest(self.root, auditor_version="../untrusted")

    def test_component_file_size_is_bounded(self):
        path = self.root / COMPONENT_FILES[0]
        path.write_bytes(b"x" * (2 * 1024 * 1024 + 1))
        with self.assertRaises(ComponentDigestError):
            compute_component_digest(self.root, auditor_version="2026.12.14-r3.5.4")


if __name__ == "__main__":
    unittest.main()
