from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from coordination.worker.workspace import (WorkspaceError, create_workspace, inspect_workspace_changes,\n                                           _git_bytes_bounded, _safe_member_path)


def run(*args, cwd):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        run("git", "init", "--initial-branch=main", str(self.repo), cwd=self.root)
        run("git", "config", "user.name", "TAB workspace tests", cwd=self.repo)
        run("git", "config", "user.email", "tab-workspace-tests@localhost", cwd=self.repo)
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "guide.md").write_text("trusted snapshot\n", encoding="utf-8")
        (self.repo / ".gitattributes").write_text("docs/guide.md export-ignore\n", encoding="utf-8")
        run("git", "add", ".", cwd=self.repo)
        run("git", "commit", "-m", "base", cwd=self.repo)
        self.base = run("git", "rev-parse", "HEAD", cwd=self.repo)

    def tearDown(self):
        self.tmp.cleanup()

    def test_git_tree_listing_is_bounded_and_kills_descendants_on_overflow(self):
        fake_bin = self.root / "fake-bin"
        fake_bin.mkdir()
        marker = self.root / "git-descendant-survived"
        child_code = (
            "import pathlib,sys,time; time.sleep(0.5); "
            "pathlib.Path(sys.argv[1]).write_text('survived')"
        )
        fake_git = fake_bin / "git"
        fake_git.write_text(
            f"#!{sys.executable}\\n"
            "import subprocess,sys\\n"
            f"subprocess.Popen([sys.executable, '-c', {child_code!r}, {str(marker)!r}])\\n"
            "sys.stdout.buffer.write(b'x' * 2048)\\n"
            "sys.stdout.flush()\\n",
            encoding="utf-8",
        )
        fake_git.chmod(0o700)
        with patch.dict(os.environ, {"PATH": str(fake_bin), "HOME": str(self.root)}):
            with self.assertRaisesRegex(WorkspaceError, "metadata bound"):
                _git_bytes_bounded(
                    self.repo, "ls-tree", timeout=5, max_output_bytes=1024,
                )
        time.sleep(0.8)
        self.assertFalse(marker.exists(), "Git descendant survived bounded listing termination")

    def test_creates_private_plain_snapshot_without_git_metadata(self):
        (self.repo / "docs" / "guide.md").write_text("uncommitted data\n", encoding="utf-8")
        receipt = create_workspace(
            self.repo, task_id="TAB-20261129-001",
            source_commit=self.base, expected_base=self.base,
        )
        path = Path(receipt.path)
        self.assertTrue(path.is_dir())
        self.assertEqual(path.parent, self.repo / ".git" / "tab-workspaces")
        self.assertEqual(path.stat().st_mode & 0o777, 0o700)
        self.assertEqual((path / "docs" / "guide.md").read_text(encoding="utf-8"), "trusted snapshot\n")
        self.assertFalse((path / ".git").exists())
        self.assertEqual(receipt.file_count, 2)
        self.assertEqual(receipt.total_bytes, len(b"trusted snapshot\n") + len(b"docs/guide.md export-ignore\n"))
        self.assertTrue((path / ".gitattributes").is_file())
        self.assertEqual(receipt.execution, "not-performed")
        self.assertEqual(receipt.goose, "not-invoked")
        self.assertEqual((path / "docs" / "guide.md").stat().st_mode & 0o777, 0o600)
        manifest = Path(receipt.manifest_path)
        self.assertTrue(manifest.is_file())
        self.assertEqual(manifest.stat().st_mode & 0o777, 0o600)
        self.assertEqual(len(receipt.manifest_sha256), 64)
        diff = inspect_workspace_changes(
            receipt.path, receipt.manifest_path,
            expected_manifest_sha256=receipt.manifest_sha256,
        )
        self.assertEqual(diff.changed_paths, ())

    def test_detects_added_modified_and_deleted_paths(self):
        receipt = create_workspace(
            self.repo, task_id="TAB-20261129-001",
            source_commit=self.base, expected_base=self.base,
        )
        root = Path(receipt.path)
        (root / "docs" / "guide.md").write_text("modified snapshot\n", encoding="utf-8")
        os.chmod(root / "docs" / "guide.md", 0o600)
        (root / "docs" / "new.md").write_text("added snapshot\n", encoding="utf-8")
        os.chmod(root / "docs" / "new.md", 0o600)
        (root / ".gitattributes").unlink()
        diff = inspect_workspace_changes(
            receipt.path, receipt.manifest_path,
            expected_manifest_sha256=receipt.manifest_sha256,
        )
        self.assertEqual(diff.added, ("docs/new.md",))
        self.assertEqual(diff.modified, ("docs/guide.md",))
        self.assertEqual(diff.deleted, (".gitattributes",))
        self.assertEqual(diff.changed_paths, (".gitattributes", "docs/guide.md", "docs/new.md"))

    def test_rejects_symlinks_inside_workspace(self):
        receipt = create_workspace(
            self.repo, task_id="TAB-20261129-001",
            source_commit=self.base, expected_base=self.base,
        )
        root = Path(receipt.path)
        (root / "escape").symlink_to("/etc/passwd")
        with self.assertRaises(WorkspaceError):
            inspect_workspace_changes(
                receipt.path, receipt.manifest_path,
                expected_manifest_sha256=receipt.manifest_sha256,
            )

    @unittest.skipUnless(hasattr(os, "link"), "hard-link creation is unavailable on this platform")
    def test_rejects_hardlinks_inside_workspace(self):
        receipt = create_workspace(
            self.repo, task_id="TAB-20261129-001",
            source_commit=self.base, expected_base=self.base,
        )
        root = Path(receipt.path)
        os.link(root / "docs" / "guide.md", root / "hardlink.md")
        with self.assertRaises(WorkspaceError):
            inspect_workspace_changes(
                receipt.path, receipt.manifest_path,
                expected_manifest_sha256=receipt.manifest_sha256,
            )

    def test_manifest_digest_detects_tampering(self):
        receipt = create_workspace(
            self.repo, task_id="TAB-20261129-001",
            source_commit=self.base, expected_base=self.base,
        )
        manifest = Path(receipt.manifest_path)
        manifest.write_text(manifest.read_text(encoding="utf-8") + " ", encoding="utf-8")
        os.chmod(manifest, 0o600)
        with self.assertRaises(WorkspaceError):
            inspect_workspace_changes(
                receipt.path, receipt.manifest_path,
                expected_manifest_sha256=receipt.manifest_sha256,
            )

    def test_rejects_symlink_tree_before_materialization(self):
        (self.repo / "escape").symlink_to("/etc/passwd")
        run("git", "add", "escape", cwd=self.repo)
        run("git", "commit", "-m", "symlink", cwd=self.repo)
        source = run("git", "rev-parse", "HEAD", cwd=self.repo)
        with self.assertRaises(WorkspaceError):
            create_workspace(
                self.repo, task_id="TAB-20261129-001",
                source_commit=source, expected_base=self.base,
            )
        root = self.repo / ".git" / "tab-workspaces"
        self.assertEqual(list(root.iterdir()) if root.exists() else [], [])

    def test_rejects_non_ancestor_base(self):
        run("git", "checkout", "--orphan", "unrelated", cwd=self.repo)
        run("git", "rm", "-rf", ".", cwd=self.repo)
        (self.repo / "other.txt").write_text("unrelated\n", encoding="utf-8")
        run("git", "add", ".", cwd=self.repo)
        run("git", "commit", "-m", "unrelated root", cwd=self.repo)
        source = run("git", "rev-parse", "HEAD", cwd=self.repo)
        with self.assertRaises(WorkspaceError):
            create_workspace(
                self.repo, task_id="TAB-20261129-001",
                source_commit=source, expected_base=self.base,
            )

    def test_enforces_file_and_byte_limits(self):
        (self.repo / "docs" / "second.md").write_text("second\n", encoding="utf-8")
        run("git", "add", ".", cwd=self.repo)
        run("git", "commit", "-m", "second file", cwd=self.repo)
        source = run("git", "rev-parse", "HEAD", cwd=self.repo)
        with self.assertRaises(WorkspaceError):
            create_workspace(
                self.repo, task_id="TAB-20261129-001",
                source_commit=source, expected_base=self.base, max_files=1,
            )
        with self.assertRaises(WorkspaceError):
            create_workspace(
                self.repo, task_id="TAB-20261129-001",
                source_commit=source, expected_base=self.base, max_bytes=4,
            )
        root = self.repo / ".git" / "tab-workspaces"
        self.assertEqual(list(root.iterdir()) if root.exists() else [], [])

    def test_rejects_symlink_and_traversal_git_paths(self):
        for name in ("/absolute", "../escape", "docs/../escape", ".git/config", "docs//bad", "docs\\bad"):
            with self.subTest(name=name), self.assertRaises(WorkspaceError):
                _safe_member_path(name)

    def test_rejects_invalid_ids_and_non_commit_objects(self):
        with self.assertRaises(WorkspaceError):
            create_workspace(
                self.repo, task_id="../bad",
                source_commit=self.base, expected_base=self.base,
            )
        with self.assertRaises(WorkspaceError):
            create_workspace(
                self.repo, task_id="TAB-20261129-001",
                source_commit="a" * 40, expected_base=self.base,
            )


if __name__ == "__main__":
    unittest.main()
