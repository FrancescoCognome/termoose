from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from coordination.worker.source_acquire import MERCURY_157
from coordination.worker.source_inspect import (
    OPERATION_ID,
    SourceInspectError,
    inspect_acquired_source,
)
from coordination.worker.source_inspect_cli import main as inspect_cli_main
from coordination.worker.trusted_git import TrustedGit


class SourceInspectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.root = self.home
        for part in (".local", "share", "termoose", "tab", "sources"):
            self.root = self.root / part
            self.root.mkdir(mode=0o700)
        self.workspace = self.root / f"{MERCURY_157.target_id}-{MERCURY_157.commit_sha[:12]}"
        self.workspace.mkdir(mode=0o700)
        self.bare = self.workspace / "repository.git"
        self.bare.mkdir(mode=0o700)
        self.source = self.workspace / "source"
        self.source.mkdir(mode=0o700)
        self.content = b"Mercury source fixture\n"
        self.blob_sha = hashlib.sha1(
            b"blob " + str(len(self.content)).encode("ascii") + b"\0" + self.content
        ).hexdigest()
        self.tree = b"100644 blob " + self.blob_sha.encode("ascii") + b"\tREADME.md\0"
        self.file_path = self.source / "README.md"
        self.file_path.write_bytes(self.content)
        self.file_path.chmod(0o600)
        self.trusted_git = TrustedGit("/trusted/git", "0" * 64, "git version 2.56.1")
        self.write_manifest()

    def tearDown(self):
        self.temp.cleanup()

    def write_manifest(self, **overrides):
        manifest = {
            "schema": "TAB-source-acquire-v1",
            "status": "completed",
            "target_id": MERCURY_157.target_id,
            "repository": MERCURY_157.repository,
            "repository_id": MERCURY_157.repository_id,
            "tag": MERCURY_157.tag,
            "tag_object_sha": MERCURY_157.tag_object_sha,
            "tag_signature": MERCURY_157.tag_signature,
            "commit_sha": MERCURY_157.commit_sha,
            "tree_sha": MERCURY_157.tree_sha,
            "tree_entry_count": 1,
            "file_count": 1,
            "total_file_bytes": len(self.content),
            "execution": "none",
            "github_mutations": "none",
            "credentials": "none",
        }
        manifest.update(overrides)
        path = self.workspace / "manifest.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        path.chmod(0o600)

    def runner(self):
        def run(_git, _home, args, *, git_dir=None, **kwargs):
            self.assertEqual(git_dir, self.bare)
            if args[0] == "rev-parse":
                ref = args[1]
                if ref == f"refs/tags/{MERCURY_157.tag}":
                    return (MERCURY_157.tag_object_sha + "\n").encode()
                if ref == f"refs/tags/{MERCURY_157.tag}^{{commit}}":
                    return (MERCURY_157.commit_sha + "\n").encode()
                if ref == f"{MERCURY_157.commit_sha}^{{tree}}":
                    return (MERCURY_157.tree_sha + "\n").encode()
            if args[0] == "ls-tree":
                return self.tree
            if args[0:2] == ("cat-file", "--batch-check"):
                return (
                    self.blob_sha + " blob " + str(len(self.content)) + "\n"
                ).encode()
            raise AssertionError(f"unexpected Git operation: {args}")
        return run

    def inspect(self):
        return inspect_acquired_source(
            target_id=MERCURY_157.target_id,
            home=self.home,
            trusted_git_loader=lambda _home: self.trusted_git,
        )

    def test_verifies_pinned_source_manifest_tree_and_blob_without_writes(self):
        before = {
            str(path.relative_to(self.workspace)): (
                path.read_bytes() if path.is_file() else stat.S_IMODE(path.stat().st_mode)
            )
            for path in self.workspace.rglob("*")
        }
        with patch("coordination.worker.source_inspect._run_git", side_effect=self.runner()):
            result = self.inspect()
        self.assertEqual(result.status, "verified")
        self.assertEqual(result.operation_id, OPERATION_ID)
        self.assertEqual(result.file_count, 1)
        self.assertEqual(result.total_file_bytes, len(self.content))
        self.assertEqual(result.manifest, "verified")
        self.assertEqual(result.blob_integrity, "verified")
        self.assertEqual(result.network, "none")
        self.assertEqual(result.execution, "none")
        self.assertEqual(result.github_mutations, "none")
        self.assertEqual(result.credentials, "none")
        after = {
            str(path.relative_to(self.workspace)): (
                path.read_bytes() if path.is_file() else stat.S_IMODE(path.stat().st_mode)
            )
            for path in self.workspace.rglob("*")
        }
        self.assertEqual(after, before)

    def test_tampered_blob_is_rejected(self):
        self.file_path.write_bytes(b"X" + self.content[1:])
        self.file_path.chmod(0o600)
        with patch("coordination.worker.source_inspect._run_git", side_effect=self.runner()):
            with self.assertRaisesRegex(SourceInspectError, "blob differs"):
                self.inspect()

    def test_unexpected_file_is_rejected(self):
        extra = self.source / "unexpected.txt"
        extra.write_text("extra", encoding="utf-8")
        extra.chmod(0o600)
        with patch("coordination.worker.source_inspect._run_git", side_effect=self.runner()):
            with self.assertRaisesRegex(SourceInspectError, "paths differ"):
                self.inspect()

    def test_symlink_is_rejected(self):
        outside = Path(self.temp.name) / "outside"
        outside.write_text("not source", encoding="utf-8")
        (self.source / "link").symlink_to(outside)
        with patch("coordination.worker.source_inspect._run_git", side_effect=self.runner()):
            with self.assertRaisesRegex(SourceInspectError, "symlink"):
                self.inspect()

    def test_manifest_pin_mismatch_is_rejected_before_git(self):
        self.write_manifest(commit_sha="f" * 40)
        with patch("coordination.worker.source_inspect._run_git") as run:
            with self.assertRaisesRegex(SourceInspectError, "manifest does not match"):
                self.inspect()
            run.assert_not_called()

    def test_duplicate_manifest_keys_are_rejected(self):
        path = self.workspace / "manifest.json"
        path.write_text('{"schema":"TAB-source-acquire-v1","schema":"duplicate"}', encoding="utf-8")
        path.chmod(0o600)
        with patch("coordination.worker.source_inspect._run_git") as run:
            with self.assertRaisesRegex(SourceInspectError, "duplicate keys"):
                self.inspect()
            run.assert_not_called()

    def test_deeply_nested_manifest_is_rejected_before_git(self):
        path = self.workspace / "manifest.json"
        path.write_text("[" * 10000 + "0" + "]" * 10000, encoding="utf-8")
        path.chmod(0o600)
        with patch("coordination.worker.source_inspect._run_git") as run:
            with self.assertRaisesRegex(SourceInspectError, "manifest is invalid JSON"):
                self.inspect()
            run.assert_not_called()

    def test_incomplete_staging_claim_blocks_inspection_without_git(self):
        staging = self.root / f".staging-{MERCURY_157.target_id}"
        staging.mkdir(mode=0o700)
        with patch("coordination.worker.source_inspect._run_git") as run:
            with self.assertRaisesRegex(SourceInspectError, "staging claim exists"):
                self.inspect()
            run.assert_not_called()

    def test_executable_manifest_is_rejected_before_git(self):
        (self.workspace / "manifest.json").chmod(0o700)
        with patch("coordination.worker.source_inspect._run_git") as run:
            with self.assertRaisesRegex(SourceInspectError, "owner/type/mode/size"):
                self.inspect()
            run.assert_not_called()

    def test_executable_source_file_is_rejected(self):
        self.file_path.chmod(0o700)
        with patch("coordination.worker.source_inspect._run_git", side_effect=self.runner()):
            with self.assertRaisesRegex(SourceInspectError, "owner/type/mode/size"):
                self.inspect()

    def test_untrusted_workspace_permissions_are_rejected(self):
        self.source.chmod(0o755)
        with patch("coordination.worker.source_inspect._run_git") as run:
            with self.assertRaisesRegex(SourceInspectError, "owner/type/mode"):
                self.inspect()
            run.assert_not_called()


class SourceInspectCliTests(unittest.TestCase):
    def test_read_only_inspection_does_not_require_tty_and_uses_fixed_target(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            seen = []
            class Result:
                pass
            def inspector(*, target_id, home):
                seen.append((target_id, home))
                return Result()
            with patch.dict(os.environ, {"HOME": str(home)}):
                with patch("coordination.worker.source_inspect_cli.result_json", return_value='{"status":"verified"}'):
                    emitted = []
                    self.assertEqual(
                        inspect_cli_main(
                            ["--target", MERCURY_157.target_id],
                            inspect_fn=inspector,
                            emit=emitted.append,
                        ),
                        0,
                    )
            self.assertEqual(seen, [(MERCURY_157.target_id, home)])
            self.assertEqual(emitted, ['{"status":"verified"}'])

    def test_cli_rejects_non_catalog_target(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {"HOME": temp}):
                with self.assertRaises(SystemExit):
                    inspect_cli_main(["--target", "attacker/repository"])
