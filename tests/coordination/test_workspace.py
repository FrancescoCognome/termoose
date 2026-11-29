from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from coordination.worker.workspace import WorkspaceError, create_workspace, _safe_member_path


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

    def test_rejects_symlink_tree_and_removes_partial_workspace(self):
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
        self.assertEqual(list(root.iterdir()), [])

    def test_rejects_symlink_and_traversal_archive_names(self):
        for name in ("/absolute", "../escape", "docs/../escape", ".git/config", "docs//bad", "docs\\bad"):
            with self.subTest(name=name), self.assertRaises(WorkspaceError):
                _safe_member_path(name, is_directory=False)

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
