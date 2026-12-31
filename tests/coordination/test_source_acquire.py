from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from coordination.worker.source_acquire import (
    MERCURY_157,
    SOURCE_TARGETS,
    SourceAcquireError,
    SourceAcquireResult,
    SourceTarget,
    _blob_sizes,
    _materialize_blobs,
    _git_env,
    _validate_tree,
    _verify_repository_identity,
    acquire_pinned_source,
)
from coordination.worker.trusted_git import TrustedGit, TrustedGitError
from coordination.worker.source_acquire_cli import main as source_cli_main


class SourceAcquireValidationTests(unittest.TestCase):
    def test_only_the_fixed_mercury_target_is_registered(self):
        self.assertEqual(tuple(SOURCE_TARGETS), ("mercury-agent-v1.5.7",))
        self.assertEqual(SOURCE_TARGETS["mercury-agent-v1.5.7"], MERCURY_157)
        self.assertNotIn("other/repository", SOURCE_TARGETS)

    def test_target_pin_is_validated_against_the_local_catalog(self):
        MERCURY_157.validate()
        invalid = SourceTarget(
            target_id="mercury-agent-v1.5.7",
            repository="attacker.example/repository",
            repository_id=1,
            tag="v1.5.7",
            tag_object_sha="a" * 40,
            commit_sha="b" * 40,
            tree_sha="c" * 40,
        )
        with self.assertRaisesRegex(SourceAcquireError, "not in the local target catalog"):
            invalid.validate()

    def test_target_rejects_modified_commit_even_for_same_repository_and_tag(self):
        changed_pin = SourceTarget(
            target_id=MERCURY_157.target_id,
            repository=MERCURY_157.repository,
            repository_id=MERCURY_157.repository_id,
            tag=MERCURY_157.tag,
            tag_object_sha=MERCURY_157.tag_object_sha,
            commit_sha="f" * 40,
            tree_sha=MERCURY_157.tree_sha,
        )
        with self.assertRaisesRegex(SourceAcquireError, "immutable local catalog"):
            changed_pin.validate()

    def test_git_environment_matches_trusted_bridge_whitelist(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            with patch.dict(os.environ, {
                "PATH": "/termux/bin",
                "TMPDIR": "/termux/tmp",
                "LANG": "C.UTF-8",
                "LC_ALL": "C",
                "HTTPS_PROXY": "https://untrusted.invalid",
                "GIT_CONFIG_COUNT": "1",
            }, clear=True):
                env = _git_env(home)
        self.assertEqual(env["PATH"], "/termux/bin")
        self.assertEqual(env["TMPDIR"], "/termux/tmp")
        self.assertEqual(env["LANG"], "C.UTF-8")
        self.assertEqual(env["LC_ALL"], "C")
        self.assertEqual(env["GIT_ALLOW_PROTOCOL"], "https")
        self.assertEqual(env["GIT_NO_LAZY_FETCH"], "1")
        self.assertNotIn("HTTPS_PROXY", env)
        self.assertNotIn("GIT_CONFIG_COUNT", env)

    def test_repository_identity_requires_the_exact_public_repository_id(self):
        class Response:
            status = 200
            def __init__(self, body):
                self.body = body
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, limit):
                return self.body[:limit]

        metadata = {
            "id": MERCURY_157.repository_id,
            "full_name": MERCURY_157.repository,
            "private": False,
            "visibility": "public",
            "archived": False,
            "disabled": False,
        }
        opener = type("Opener", (), {"open": lambda self, request, timeout: Response(json.dumps(metadata).encode())})()
        with patch("coordination.worker.source_acquire.build_opener", return_value=opener):
            _verify_repository_identity(MERCURY_157)

        metadata["id"] += 1
        opener = type("Opener", (), {"open": lambda self, request, timeout: Response(json.dumps(metadata).encode())})()
        with patch("coordination.worker.source_acquire.build_opener", return_value=opener):
            with self.assertRaisesRegex(SourceAcquireError, "identity or public state"):
                _verify_repository_identity(MERCURY_157)

    def test_tree_accepts_only_regular_git_blobs(self):
        raw = b"100644 blob " + b"a" * 40 + b"\tREADME.md\0"
        self.assertEqual(_validate_tree(raw, MERCURY_157), [("README.md", "a" * 40, 0o100644)])

    def test_tree_rejects_symlink_and_submodule_entries(self):
        for mode, kind in ((b"120000", b"blob"), (b"160000", b"commit")):
            raw = mode + b" " + kind + b" " + b"a" * 40 + b"\tunsafe\0"
            with self.subTest(mode=mode), self.assertRaisesRegex(SourceAcquireError, "symlink, submodule"):
                _validate_tree(raw, MERCURY_157)

    def test_tree_rejects_traversal_and_git_metadata_paths(self):
        for path in (b"../outside", b"folder/../../outside", b".git/config", b"/absolute", b"folder\\bad"):
            raw = b"100644 blob " + b"a" * 40 + b"\t" + path + b"\0"
            with self.subTest(path=path), self.assertRaisesRegex(SourceAcquireError, "unsafe path"):
                _validate_tree(raw, MERCURY_157)

    def test_tree_rejects_invalid_utf8_and_oversized_listing(self):
        raw = b"100644 blob " + b"a" * 40 + b"\t" + b"\xff" + b"\0"
        with self.assertRaisesRegex(SourceAcquireError, "non-UTF-8"):
            _validate_tree(raw, MERCURY_157)
        with self.assertRaisesRegex(SourceAcquireError, "oversized"):
            _validate_tree(b"x" * (2 * 1024 * 1024 + 1), MERCURY_157)

    def test_blob_size_check_is_pinned_and_bounded(self):
        files = [("README.md", "a" * 40, 0o100644)]
        sizes, total = _blob_sizes((b"a" * 40) + b" blob 12\n", files, MERCURY_157)
        self.assertEqual(sizes, [12])
        self.assertEqual(total, 12)
        with self.assertRaisesRegex(SourceAcquireError, "does not match"):
            _blob_sizes((b"b" * 40) + b" blob 12\n", files, MERCURY_157)
        with self.assertRaisesRegex(SourceAcquireError, "per-file"):
            _blob_sizes((b"a" * 40) + b" blob 6000000\n", files, MERCURY_157)

    def test_materialization_writes_private_regular_files_without_executable_mode(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "source"
            root.mkdir(mode=0o700)
            blob = b"hello\n"
            sha = hashlib.sha1(b"blob 6\0" + blob).hexdigest()
            raw = sha.encode() + b" blob 6\n" + blob + b"\n"
            _materialize_blobs(raw, [("src/main.py", sha, 0o100755)], [6], root)
            path = root / "src" / "main.py"
            self.assertEqual(path.read_bytes(), blob)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE((root / "src").stat().st_mode), 0o700)

    def test_materialization_rejects_tampered_blob_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "source"
            root.mkdir(mode=0o700)
            original = b"x"
            sha = hashlib.sha1(b"blob 1\0" + original).hexdigest()
            raw = sha.encode() + b" blob 1\ny\n"
            with self.assertRaisesRegex(SourceAcquireError, "object SHA-1"):
                _materialize_blobs(raw, [("x", sha, 0o100644)], [1], root)

    def test_materialization_rejects_blob_header_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "source"
            root.mkdir(mode=0o700)
            raw = b"b" * 40 + b" blob 1\nx\n"
            with self.assertRaisesRegex(SourceAcquireError, "does not match"):
                _materialize_blobs(raw, [("x", "a" * 40, 0o100644)], [1], root)


class SourceAcquireStageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.identity_patcher = patch("coordination.worker.source_acquire._verify_repository_identity")
        self.identity_patcher.start()
        self.addCleanup(self.identity_patcher.stop)
        self.trusted_git = TrustedGit("/trusted/git", "0" * 64, "git version 2.56.1")
        self.content = b"Mercury source fixture\n"
        self.sha = hashlib.sha1(
            b"blob " + str(len(self.content)).encode("ascii") + b"\0" + self.content
        ).hexdigest()
        self.tree = b"100644 blob " + self.sha.encode() + b"\tREADME.md\0"

    def tearDown(self):
        self.temp.cleanup()

    def runner(self, *, mismatch=False, fail_fetch=False):
        def run(_git, _home, args, *, git_dir=None, **kwargs):
            if args[0] == "init":
                return b""
            if args[0] == "fetch":
                if fail_fetch:
                    raise SourceAcquireError("synthetic fetch failure")
                return b""
            if args[0] == "rev-parse":
                ref = args[1]
                if ref == "refs/tags/v1.5.7":
                    return (("f" * 40 if mismatch else MERCURY_157.tag_object_sha) + "\n").encode()
                if ref == "refs/tags/v1.5.7^{commit}":
                    return (("e" * 40 if mismatch else MERCURY_157.commit_sha) + "\n").encode()
                if ref == f"{MERCURY_157.commit_sha}^{{tree}}":
                    return (("c" * 40 if mismatch else MERCURY_157.tree_sha) + "\n").encode()
            if args[0] == "ls-tree":
                return self.tree
            if args[0:2] == ("cat-file", "--batch-check"):
                return self.sha.encode() + b" blob " + str(len(self.content)).encode() + b"\n"
            if args[0:2] == ("cat-file", "--batch"):
                return self.sha.encode() + b" blob " + str(len(self.content)).encode() + b"\n" + self.content + b"\n"
            raise AssertionError(f"unexpected Git operation: {args}")
        return run

    def test_acquires_only_pinned_source_and_returns_sanitized_result(self):
        with patch("coordination.worker.source_acquire._run_git", side_effect=self.runner()):
            result = acquire_pinned_source(
                target_id=MERCURY_157.target_id,
                home=self.home,
                trusted_git_loader=lambda _home: self.trusted_git,
            )
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.operation_id, "tab.source.acquire.v1")
        self.assertEqual(result.commit_sha, MERCURY_157.commit_sha)
        self.assertEqual(result.execution, "none")
        self.assertEqual(result.github_mutations, "none")
        self.assertEqual(result.credentials, "none")
        self.assertFalse(hasattr(result, "workspace_path"))
        root = self.home / ".local/share/termoose/tab/sources"
        workspace = root / result.workspace_name
        self.assertEqual((workspace / "source/README.md").read_bytes(), self.content)
        manifest = json.loads((workspace / "manifest.json").read_text())
        self.assertEqual(manifest["commit_sha"], MERCURY_157.commit_sha)
        self.assertFalse((workspace / "claim.json").exists())
        self.assertEqual(stat.S_IMODE(workspace.stat().st_mode), 0o700)

    def test_pin_mismatch_leaves_claim_and_never_retries(self):
        with patch("coordination.worker.source_acquire._run_git", side_effect=self.runner(mismatch=True)):
            with self.assertRaisesRegex(SourceAcquireError, "does not match"):
                acquire_pinned_source(
                    target_id=MERCURY_157.target_id,
                    home=self.home,
                    trusted_git_loader=lambda _home: self.trusted_git,
                )
        staging = self.home / ".local/share/termoose/tab/sources/.staging-mercury-agent-v1.5.7"
        self.assertTrue((staging / "claim.json").exists())
        with patch("coordination.worker.source_acquire._run_git") as run:
            with self.assertRaisesRegex(SourceAcquireError, "earlier acquisition claim"):
                acquire_pinned_source(
                    target_id=MERCURY_157.target_id,
                    home=self.home,
                    trusted_git_loader=lambda _home: self.trusted_git,
                )
            run.assert_not_called()

    def test_interrupted_fetch_leaves_claim_and_blocks_replay(self):
        with patch("coordination.worker.source_acquire._run_git", side_effect=self.runner(fail_fetch=True)):
            with self.assertRaisesRegex(SourceAcquireError, "synthetic fetch failure"):
                acquire_pinned_source(
                    target_id=MERCURY_157.target_id,
                    home=self.home,
                    trusted_git_loader=lambda _home: self.trusted_git,
                )
        staging = self.home / ".local/share/termoose/tab/sources/.staging-mercury-agent-v1.5.7"
        self.assertTrue((staging / "claim.json").exists())
        with self.assertRaisesRegex(SourceAcquireError, "earlier acquisition claim"):
            acquire_pinned_source(
                target_id=MERCURY_157.target_id,
                home=self.home,
                trusted_git_loader=lambda _home: self.trusted_git,
            )

    def test_existing_final_workspace_is_never_overwritten(self):
        root = self.home
        for part in (".local", "share", "termoose", "tab", "sources"):
            root = root / part
            root.mkdir(mode=0o700)
        final = root / f"{MERCURY_157.target_id}-{MERCURY_157.commit_sha[:12]}"
        final.mkdir(mode=0o700)
        with patch("coordination.worker.source_acquire._run_git") as run:
            with self.assertRaisesRegex(SourceAcquireError, "already exists"):
                acquire_pinned_source(
                    target_id=MERCURY_157.target_id,
                    home=self.home,
                    trusted_git_loader=lambda _home: self.trusted_git,
                )
            run.assert_not_called()

    def test_insufficient_free_space_blocks_before_claim_or_network(self):
        with patch("coordination.worker.source_acquire.shutil.disk_usage") as disk_usage:
            disk_usage.return_value = type("Usage", (), {"free": 1})()
            with patch("coordination.worker.source_acquire._run_git") as run:
                with self.assertRaisesRegex(SourceAcquireError, "insufficient free disk"):
                    acquire_pinned_source(
                        target_id=MERCURY_157.target_id,
                        home=self.home,
                        trusted_git_loader=lambda _home: self.trusted_git,
                    )
                run.assert_not_called()
        root = self.home / ".local/share/termoose/tab/sources"
        self.assertFalse((root / ".staging-mercury-agent-v1.5.7").exists())

    def test_trusted_git_preflight_failure_creates_no_local_claim(self):
        with self.assertRaisesRegex(SourceAcquireError, "trusted Git preflight failed"):
            acquire_pinned_source(
                target_id=MERCURY_157.target_id,
                home=self.home,
                trusted_git_loader=lambda _home: (_ for _ in ()).throw(TrustedGitError()),
            )
        self.assertFalse((self.home / ".local").exists())

    def test_unknown_target_is_rejected_before_home_mutation(self):
        with self.assertRaisesRegex(SourceAcquireError, "not in the local allowlist"):
            acquire_pinned_source(target_id="arbitrary/repo", home=self.home)
        self.assertFalse((self.home / ".local").exists())


class SourceAcquireCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)

    def tearDown(self):
        self.temp.cleanup()

    def test_non_tty_refuses_without_invoking_acquisition(self):
        with patch.dict(os.environ, {"HOME": str(self.home)}):
            with patch("coordination.worker.source_acquire_cli.acquire_pinned_source") as acquire:
                self.assertEqual(source_cli_main(["--target", MERCURY_157.target_id], is_tty=False), 2)
                acquire.assert_not_called()

    def test_wrong_confirmation_refuses_without_invoking_acquisition(self):
        with patch.dict(os.environ, {"HOME": str(self.home)}):
            with patch("coordination.worker.source_acquire_cli.acquire_pinned_source") as acquire:
                self.assertEqual(
                    source_cli_main(
                        ["--target", MERCURY_157.target_id],
                        is_tty=True,
                        input_fn=lambda _prompt: "yes",
                    ),
                    2,
                )
                acquire.assert_not_called()

    def test_exact_confirmation_invokes_only_the_fixed_target(self):
        expected = SourceAcquireResult(
            schema="TAB-source-acquire-v1", operation_id="tab.source.acquire.v1",
            status="completed", target_id=MERCURY_157.target_id,
            repository=MERCURY_157.repository, repository_id=MERCURY_157.repository_id,
            tag=MERCURY_157.tag, tag_object_sha=MERCURY_157.tag_object_sha,
            tag_signature="unsigned", commit_sha=MERCURY_157.commit_sha,
            tree_sha=MERCURY_157.tree_sha, tree_entry_count=1, file_count=1,
            total_file_bytes=1, workspace_name="mercury-agent-v1.5.7-1c583868048e",
            execution="none", github_mutations="none", credentials="none",
        )
        with patch.dict(os.environ, {"HOME": str(self.home)}):
            with patch("coordination.worker.source_acquire_cli.acquire_pinned_source", return_value=expected) as acquire:
                self.assertEqual(
                    source_cli_main(
                        ["--target", MERCURY_157.target_id],
                        is_tty=True,
                        input_fn=lambda _prompt: f"ACQUIRE {MERCURY_157.target_id}",
                    ),
                    0,
                )
                acquire.assert_called_once_with(target_id=MERCURY_157.target_id, home=self.home)


if __name__ == "__main__":
    unittest.main()
