from __future__ import annotations

import base64
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from coordination.worker.pr_queue import PrTreeSnapshot
from coordination.worker.pr_worktree import PrWorktreeError, PrWorktreeManager, _safe_ref


class PrWorktreeManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.home.chmod(0o700)
        self.seed = self.root / "seed"
        self.seed.mkdir()
        self.remote = self.root / "remote.git"
        self.git(self.seed, "init", "-q", "-b", "main")
        self.git(self.seed, "config", "user.name", "TAB test")
        self.git(self.seed, "config", "user.email", "tab-test@example.invalid")
        (self.seed / "sample.txt").write_text("base\n", encoding="utf-8")
        self.git(self.seed, "add", "sample.txt")
        self.git(self.seed, "commit", "-qm", "base")
        self.base_sha = self.git(self.seed, "rev-parse", "HEAD").stdout.decode().strip()
        self.git(self.seed, "switch", "-qc", "feat/chatgpt/sample")
        (self.seed / "sample.txt").write_text("head\n", encoding="utf-8")
        self.git(self.seed, "commit", "-qam", "head")
        self.head_sha = self.git(self.seed, "rev-parse", "HEAD").stdout.decode().strip()
        self.head_tree_sha = self.git(self.seed, "rev-parse", "HEAD^{tree}").stdout.decode().strip()
        self.tree_snapshot = PrTreeSnapshot(
            commit_sha=self.head_sha, tree_sha=self.head_tree_sha,
            entry_count=1, file_count=1, total_file_bytes=5,
            max_file_bytes=5, max_path_depth=1,
        )
        self.git(self.root, "init", "--bare", "-q", str(self.remote))
        self.git(self.seed, "remote", "add", "origin", str(self.remote))
        self.git(self.seed, "push", "-q", "origin", "main")
        self.git(self.seed, "push", "-q", "origin", "feat/chatgpt/sample")
        self.git(self.seed, "push", "-q", "origin", "HEAD:refs/pull/12/head")

        self.manager = PrWorktreeManager(
            home=self.home, owner="FrancescoCognome", repo="termoose",
        )
        self.manager._ensure_layout()
        self.manager.mirror.mkdir(mode=0o700)
        self.manager.mirror.chmod(0o700)
        self.git(self.manager.mirror, "init", "--bare", "-q")
        self.git(self.manager.mirror, "remote", "add", "origin", str(self.remote))
        self.real_ensure_mirror = self.manager._ensure_mirror
        self.manager._ensure_layout = lambda: None
        self.manager._ensure_mirror = lambda: None
        self.manager._env = lambda: {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.home),
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_ALLOW_PROTOCOL": "file",
        }

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def git(cwd: Path, *args: str):
        return subprocess.run(
            ["git", "-C", str(cwd), *args],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, check=True,
        )

    def prepare(self, *, head_sha=None, expected_tree_sha=None):
        snapshot = self.tree_snapshot
        if expected_tree_sha is not None:
            snapshot = PrTreeSnapshot(
                commit_sha=self.head_sha, tree_sha=expected_tree_sha,
                entry_count=1, file_count=1, total_file_bytes=5,
                max_file_bytes=5, max_path_depth=1,
            )
        return self.manager.prepare(
            number=12,
            head_ref="feat/chatgpt/sample",
            head_sha=head_sha or self.head_sha,
            base_ref="main",
            base_sha=self.base_sha,
            tree_snapshot=snapshot,
        )

    def test_prepares_detached_private_worktree_at_exact_pr_head(self):
        result = self.prepare()
        self.assertEqual(result.head_sha, self.head_sha)
        self.assertEqual(result.base_sha, self.base_sha)
        self.assertEqual(self.git(result.path, "rev-parse", "HEAD").stdout.decode().strip(),
                         self.head_sha)
        self.assertEqual(self.git(result.path, "status", "--porcelain").stdout, b"")
        self.assertEqual(result.path.stat().st_mode & 0o777, 0o700)
        self.assertEqual((result.path / "sample.txt").read_text(encoding="utf-8"), "head\n")

    def test_accepts_pinned_base_when_base_branch_advances_after_pr_snapshot(self):
        self.git(self.seed, "switch", "main")
        (self.seed / "base-update.txt").write_text("base update\n", encoding="utf-8")
        self.git(self.seed, "add", "base-update.txt")
        self.git(self.seed, "commit", "-qm", "advance base after PR snapshot")
        current_base_sha = self.git(
            self.seed, "rev-parse", "HEAD",
        ).stdout.decode().strip()
        self.git(self.seed, "push", "-q", "origin", "main")
        self.git(self.seed, "switch", "feat/chatgpt/sample")

        result = self.manager.prepare(
            number=12,
            head_ref="feat/chatgpt/sample",
            head_sha=self.head_sha,
            base_ref="main",
            base_sha=self.base_sha,
            tree_snapshot=self.tree_snapshot,
        )
        self.assertEqual(result.base_sha, self.base_sha)
        self.assertEqual(result.head_sha, self.head_sha)
        self.assertNotEqual(current_base_sha, self.base_sha)
        self.git(result.path, "merge-base", "--is-ancestor", self.base_sha, "HEAD")

    def test_rejects_rewritten_base_branch_that_is_not_descended_from_pinned_base(self):
        self.git(self.seed, "switch", "--orphan", "rewritten-main")
        (self.seed / "sample.txt").write_text("rewritten base\n", encoding="utf-8")
        self.git(self.seed, "add", "-A")
        self.git(self.seed, "commit", "-qm", "rewrite base history")
        self.git(self.seed, "push", "-q", "--force", "origin", "HEAD:refs/heads/main")
        self.git(self.seed, "switch", "feat/chatgpt/sample")

        with self.assertRaisesRegex(
            PrWorktreeError,
            "pinned PR base is not an ancestor of the fetched base branch",
        ):
            self.prepare()
        self.assertFalse(
            (self.manager.worktrees / f"pr-12-{self.head_sha[:12]}").exists()
        )

    def test_bounded_fetch_preserves_base_ancestry_within_depth_limit(self):
        result = self.prepare()
        self.git(result.path, "merge-base", "--is-ancestor", self.base_sha, "HEAD")
        shallow = self.git(self.manager.mirror, "rev-parse", "--is-shallow-repository")
        self.assertEqual(shallow.stdout.strip(), b"false")

    def test_accepts_diverged_base_with_a_verified_common_ancestor(self):
        self.git(self.seed, "switch", "main")
        (self.seed / "base-update.txt").write_text("base update\\n", encoding="utf-8")
        self.git(self.seed, "add", "base-update.txt")
        self.git(self.seed, "commit", "-qm", "advance base branch")
        new_base_sha = self.git(self.seed, "rev-parse", "HEAD").stdout.decode().strip()
        self.git(self.seed, "push", "-q", "origin", "main")
        self.git(self.seed, "switch", "feat/chatgpt/sample")

        result = self.manager.prepare(
            number=12,
            head_ref="feat/chatgpt/sample",
            head_sha=self.head_sha,
            base_ref="main",
            base_sha=new_base_sha,
            tree_snapshot=self.tree_snapshot,
        )
        merge_base = self.git(
            result.path, "merge-base", new_base_sha, "HEAD",
        ).stdout.decode().strip()
        self.assertEqual(merge_base, self.base_sha)
        self.assertNotEqual(new_base_sha, self.head_sha)

    def test_existing_shallow_mirror_without_common_ancestor_blocks_before_worktree(self):
        self.git(
            self.manager.mirror, "fetch", "--quiet", "--no-tags", "--depth=1",
            "origin", "+refs/pull/12/head:refs/tab/pulls/12",
        )
        shallow_before = self.git(
            self.manager.mirror, "rev-parse", "--is-shallow-repository",
        )
        self.assertEqual(shallow_before.stdout.strip(), b"true")

        with self.assertRaisesRegex(
            PrWorktreeError, "no common ancestor within the bounded fetch",
        ):
            self.prepare()

        self.assertFalse(
            (self.manager.worktrees / f"pr-12-{self.head_sha[:12]}").exists()
        )

    def test_bounded_fetch_failure_fails_closed_and_can_retry(self):
        self.git(
            self.manager.mirror, "fetch", "--quiet", "--no-tags", "--depth=1",
            "origin", "+refs/pull/12/head:refs/tab/pulls/12",
        )
        shallow_before = self.git(
            self.manager.mirror, "rev-parse", "--is-shallow-repository",
        )
        self.assertEqual(shallow_before.stdout.strip(), b"true")

        original_monitored_run = self.manager._run_monitored_git
        failed = False

        def fail_first_fetch(command, **kwargs):
            nonlocal failed
            if isinstance(command, (list, tuple)) and "fetch" in command and not failed:
                failed = True
                raise PrWorktreeError("synthetic bounded fetch failure")
            return original_monitored_run(command, **kwargs)

        with patch.object(
            self.manager, "_run_monitored_git", side_effect=fail_first_fetch,
        ):
            with self.assertRaises(PrWorktreeError):
                self.prepare()

        self.assertTrue(failed)
        self.assertFalse(
            (self.manager.worktrees / f"pr-12-{self.head_sha[:12]}").exists()
        )
        shallow_after_failure = self.git(
            self.manager.mirror, "rev-parse", "--is-shallow-repository",
        )
        self.assertEqual(shallow_after_failure.stdout.strip(), b"true")

        with self.assertRaisesRegex(
            PrWorktreeError, "no common ancestor within the bounded fetch",
        ):
            self.prepare()
        self.assertFalse(
            (self.manager.worktrees / f"pr-12-{self.head_sha[:12]}").exists()
        )

    def test_git_child_resource_limits_are_applied(self):
        import json
        import subprocess
        import sys
        from coordination.worker.pr_worktree import _apply_child_resource_limits
        script = (
            "import json,resource\n"
            "print(json.dumps({"
            "'cpu':resource.getrlimit(resource.RLIMIT_CPU),"
            "'as':resource.getrlimit(resource.RLIMIT_AS),"
            "'android':hasattr(__import__(\'sys\'), \'getandroidapilevel\'),"
            "'fsize':resource.getrlimit(resource.RLIMIT_FSIZE),"
            "'nofile':resource.getrlimit(resource.RLIMIT_NOFILE),"
            "'core':resource.getrlimit(resource.RLIMIT_CORE)}))"
        )
        result = subprocess.run(
            [sys.executable, "-c", script],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, check=True,
            preexec_fn=lambda: _apply_child_resource_limits(5 * 1024 * 1024),
        )
        limits = json.loads(result.stdout.decode("utf-8"))
        self.assertLessEqual(limits["cpu"][0], 60)
        if not limits["android"]:
            self.assertLessEqual(limits["as"][0], 1024 * 1024 * 1024)
        self.assertLessEqual(limits["fsize"][0], 5 * 1024 * 1024)
        self.assertLessEqual(limits["nofile"][0], 64)
        self.assertEqual(limits["core"][0], 0)

    def test_android_skips_address_space_limit_before_bionic_exec(self):
        import resource
        import sys
        from coordination.worker import pr_worktree

        with patch.object(sys, "getandroidapilevel", return_value=35, create=True):
            with patch.object(pr_worktree.resource, "getrlimit", return_value=(
                resource.RLIM_INFINITY, resource.RLIM_INFINITY,
            )):
                with patch.object(pr_worktree.resource, "setrlimit") as setrlimit:
                    pr_worktree._apply_child_resource_limits(5 * 1024 * 1024)

        applied_limits = [call.args[0] for call in setrlimit.call_args_list]
        self.assertIn(resource.RLIMIT_FSIZE, applied_limits)
        self.assertIn(resource.RLIMIT_CPU, applied_limits)
        self.assertNotIn(resource.RLIMIT_AS, applied_limits)

    def test_fetch_is_depth_bounded_and_never_uses_unshallow(self):
        original_git = self.manager._git
        fetch_commands = []

        def record_fetch(*args, **kwargs):
            if args and args[0] == "fetch":
                fetch_commands.append(args)
            return original_git(*args, **kwargs)

        with patch.object(self.manager, "_git", side_effect=record_fetch):
            self.prepare()

        self.assertEqual(len(fetch_commands), 1)
        self.assertNotIn("--unshallow", fetch_commands[0])
        self.assertIn("--depth=128", fetch_commands[0])

    def test_monitored_directory_usage_tolerates_only_transient_enoent(self):
        import errno

        def transient_walk(path, *, topdown, followlinks, onerror):
            onerror(FileNotFoundError(errno.ENOENT, "entry disappeared", str(path / "racing")))
            yield str(path), [], []

        with patch("coordination.worker.pr_worktree.os.walk", side_effect=transient_walk):
            self.assertEqual(
                self.manager._directory_usage(
                    self.seed, max_bytes=1024, max_files=10,
                    allow_transient_missing=True,
                ),
                (0, 0),
            )
            with self.assertRaisesRegex(PrWorktreeError, "could not be enumerated"):
                self.manager._directory_usage(
                    self.seed, max_bytes=1024, max_files=10,
                )

        def permission_walk(path, *, topdown, followlinks, onerror):
            onerror(PermissionError(errno.EACCES, "permission denied", str(path)))
            yield str(path), [], []

        with patch("coordination.worker.pr_worktree.os.walk", side_effect=permission_walk):
            with self.assertRaisesRegex(PrWorktreeError, "could not be enumerated"):
                self.manager._directory_usage(
                    self.seed, max_bytes=1024, max_files=10,
                    allow_transient_missing=True,
                )

    def test_directory_usage_only_tolerates_missing_entries_during_monitor(self):
        missing_directory = self.seed / "vanished-directory"
        missing_file = self.seed / "vanished-file"

        def directory_walk(path, *, topdown, followlinks, onerror):
            yield str(path), ["vanished-directory"], []

        with patch("coordination.worker.pr_worktree.os.walk", side_effect=directory_walk):
            self.assertEqual(
                self.manager._directory_usage(
                    self.seed, max_bytes=1024, max_files=10,
                    allow_transient_missing=True,
                ),
                (0, 0),
            )
            with self.assertRaisesRegex(PrWorktreeError, "directory entry could not be inspected"):
                self.manager._directory_usage(
                    self.seed, max_bytes=1024, max_files=10,
                )

        def file_walk(path, *, topdown, followlinks, onerror):
            yield str(path), [], ["vanished-file"]

        with patch("coordination.worker.pr_worktree.os.walk", side_effect=file_walk):
            self.assertEqual(
                self.manager._directory_usage(
                    self.seed, max_bytes=1024, max_files=10,
                    allow_transient_missing=True,
                ),
                (0, 0),
            )
            with self.assertRaisesRegex(PrWorktreeError, "file entry could not be inspected"):
                self.manager._directory_usage(
                    self.seed, max_bytes=1024, max_files=10,
                )

        missing_root = self.seed / "vanished-root"
        self.assertEqual(
            self.manager._directory_usage(
                missing_root, max_bytes=1024, max_files=10,
                allow_transient_missing=True,
            ),
            (0, 0),
        )
        with self.assertRaisesRegex(PrWorktreeError, "directory could not be inspected"):
            self.manager._directory_usage(
                missing_root, max_bytes=1024, max_files=10,
            )

    def test_post_fetch_disk_reserve_is_rechecked_before_worktree(self):
        calls = []
        original_git = self.manager._git

        def record_git(*args, **kwargs):
            calls.append(args)
            return original_git(*args, **kwargs)

        self.manager._git = record_git
        with patch.object(
            self.manager, "_check_disk_reserve",
            side_effect=[None, PrWorktreeError("post-fetch disk reserve is below minimum")],
        ) as reserve_check:
            with self.assertRaisesRegex(PrWorktreeError, "post-fetch disk reserve"):
                self.prepare()
        self.assertEqual(reserve_check.call_count, 2)
        self.assertFalse(any(args[:2] == ("worktree", "add") for args in calls))

    def test_post_worktree_disk_reserve_is_rechecked(self):
        with patch.object(
            self.manager, "_check_disk_reserve",
            side_effect=[None, None, PrWorktreeError("post-worktree disk reserve is below minimum")],
        ) as reserve_check:
            with self.assertRaisesRegex(PrWorktreeError, "post-worktree disk reserve"):
                self.prepare()
        self.assertEqual(reserve_check.call_count, 3)

    def test_rejects_tree_sha_mismatch_before_creating_worktree(self):
        with self.assertRaisesRegex(PrWorktreeError, "tree snapshot"):
            self.prepare(expected_tree_sha="f" * 40)
        self.assertFalse((self.manager.worktrees / f"pr-12-{self.head_sha[:12]}").exists())

    def test_rejects_head_sha_mismatch_before_creating_worktree(self):
        with self.assertRaises(PrWorktreeError):
            self.prepare(head_sha="f" * 40)
        self.assertFalse((self.manager.worktrees / f"pr-12-{'f' * 12}").exists())

    def test_reuses_only_the_same_clean_verified_worktree(self):
        first = self.prepare()
        second = self.prepare()
        self.assertEqual(first.path, second.path)
        self.assertEqual(second.head_sha, self.head_sha)

    def test_existing_worktree_git_dir_outside_trusted_mirror_is_rejected(self):
        prepared = self.prepare()
        outside_git_dir = self.root / "outside.git"
        outside_git_dir.mkdir(mode=0o700)

        def fake_run(command, **kwargs):
            git_args = command[3:]
            if git_args == ["rev-parse", "--show-toplevel"]:
                return SimpleNamespace(returncode=0, stdout=(str(prepared.path) + "\n").encode())
            if git_args == ["rev-parse", "--git-dir"]:
                return SimpleNamespace(returncode=0, stdout=(str(outside_git_dir) + "\n").encode())
            if git_args == ["rev-parse", "--verify", "HEAD"]:
                return SimpleNamespace(returncode=0, stdout=(self.head_sha + "\n").encode())
            if git_args == ["symbolic-ref", "--quiet", "HEAD"]:
                return SimpleNamespace(returncode=1, stdout=b"")
            if git_args == ["status", "--porcelain", "--untracked-files=all", "--ignored=matching"]:
                return SimpleNamespace(returncode=0, stdout=b"")
            raise AssertionError(f"unexpected Git verification command: {git_args}")

        with patch("coordination.worker.pr_worktree.subprocess.run", side_effect=fake_run):
            with self.assertRaisesRegex(PrWorktreeError, "identity could not be verified"):
                self.manager._verify_existing_worktree(prepared.path, self.head_sha)

    def test_reuse_rejects_head_attached_to_a_movable_branch(self):
        prepared = self.prepare()
        self.git(self.manager.mirror, "branch", "feat/chatgpt/sample-copy", self.head_sha)
        self.git(prepared.path, "checkout", "-q", "feat/chatgpt/sample-copy")
        attached = self.git(prepared.path, "symbolic-ref", "--quiet", "HEAD")
        self.assertEqual(attached.returncode, 0)
        with self.assertRaisesRegex(PrWorktreeError, "movable branch"):
            self.prepare()

    def test_freshly_created_worktree_is_verified_detached(self):
        result = self.prepare()
        self.assertEqual(
            self.git(result.path, "rev-parse", "--abbrev-ref", "HEAD").stdout.decode().strip(),
            "HEAD",
        )

    def test_existing_oversized_worktree_is_rejected_before_git_status(self):
        prepared = self.prepare()
        (prepared.path / "extra.bin").write_bytes(b"x" * (6 * 1024 * 1024))
        with patch.object(self.manager, "_verify_existing_worktree") as verify, \
             patch.object(self.manager, "_run_monitored_git") as monitored:
            with self.assertRaises(PrWorktreeError):
                self.prepare()
            verify.assert_not_called()
            monitored.assert_not_called()

    def test_existing_worktree_with_untracked_empty_directories_is_rejected(self):
        prepared = self.prepare()
        (prepared.path / "empty" / "nested").mkdir(parents=True)
        with self.assertRaisesRegex(PrWorktreeError, "preflight.*budget"):
            self.prepare()

    def test_existing_worktree_with_ignored_file_is_rejected(self):
        prepared = self.prepare()
        exclude = self.manager.mirror / "info" / "exclude"
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_text("ignored-local.tmp\n", encoding="utf-8")
        (prepared.path / "ignored-local.tmp").write_text("local-only", encoding="utf-8")
        with self.assertRaisesRegex(PrWorktreeError, "not clean"):
            self.manager._verify_existing_worktree(prepared.path, self.head_sha)

    def test_existing_worktree_with_untracked_file_is_rejected(self):
        first = self.prepare()
        (first.path / "unexpected.txt").write_text("unexpected\\n", encoding="utf-8")
        with self.assertRaises(PrWorktreeError):
            self.prepare()

    def test_rejects_symlinked_object_directory_before_git_inspection(self):
        objects = self.manager.mirror / "objects"
        real_objects = self.manager.mirror / "objects-real"
        objects.rename(real_objects)
        objects.symlink_to(real_objects, target_is_directory=True)
        with self.assertRaisesRegex(PrWorktreeError, "Git object directory"):
            self.real_ensure_mirror()

    def test_rejects_mirror_object_alternates_before_fetch(self):
        alternate = self.manager.mirror / "objects" / "info" / "alternates"
        alternate.parent.mkdir(parents=True, exist_ok=True)
        alternate.write_text("/outside/object-store\\n", encoding="utf-8")
        with self.assertRaisesRegex(PrWorktreeError, "alternates"):
            self.real_ensure_mirror()

    def test_rejects_existing_worktree_destination(self):
        destination = self.manager.worktrees / f"pr-12-{self.head_sha[:12]}"
        destination.mkdir(mode=0o700)
        with self.assertRaises(PrWorktreeError):
            self.prepare()

    def test_rejects_unsafe_refs(self):
        for value in ("feat/../../main", "feat//bad", "feat/.hidden", "feat/a.lock", "feat/a@{b}"):
            with self.subTest(value=value):
                self.assertFalse(_safe_ref(value))
        self.assertTrue(_safe_ref("feat/chatgpt/add-feature"))

    def test_pat_is_attached_only_to_git_fetch_environment(self):
        token = "github_pat_" + "Z" * 40
        manager = PrWorktreeManager(
            home=self.home, owner="FrancescoCognome", repo="termoose", fetch_token=token,
        )
        with patch("coordination.worker.pr_worktree.subprocess.run",
                   return_value=SimpleNamespace(returncode=0, stdout=b"")) as run:
            manager._git("fetch", include_fetch_token=True)
            fetch_args, fetch_kwargs = run.call_args
            self.assertNotIn(token, " ".join(fetch_args[0]))
            self.assertEqual(fetch_kwargs["env"]["GIT_CONFIG_COUNT"], "1")
            header = fetch_kwargs["env"]["GIT_CONFIG_VALUE_0"]
            self.assertTrue(header.startswith("AUTHORIZATION: "))
            scheme, encoded = header.partition(": ")[2].split(" ", 1)
            self.assertEqual(scheme.lower(), "basic")
            self.assertNotIn(token, header)
            decoded = base64.b64decode(encoded, validate=True).decode("ascii")
            self.assertEqual(decoded, f"x-access-token:{token}")
            manager._git("rev-parse", "HEAD")
            _, other_kwargs = run.call_args
            self.assertNotIn("GIT_CONFIG_VALUE_0", other_kwargs["env"])
            self.assertNotIn("GIT_CONFIG_COUNT", other_kwargs["env"])

    def test_anonymous_fetch_does_not_add_authentication_headers(self):
        manager = PrWorktreeManager(
            home=self.home, owner="FrancescoCognome", repo="termoose",
            fetch_token=None,
        )
        with patch("coordination.worker.pr_worktree.subprocess.run",
                   return_value=SimpleNamespace(returncode=0, stdout=b"")) as run:
            manager._git("fetch", include_fetch_token=True)
            _, kwargs = run.call_args
            self.assertNotIn("GIT_CONFIG_COUNT", kwargs["env"])
            self.assertNotIn("GIT_CONFIG_VALUE_0", kwargs["env"])
            self.assertNotIn("GIT_CONFIG_KEY_0", kwargs["env"])

    def test_rejects_protected_head_branch(self):
        with self.assertRaises(PrWorktreeError):
            self.manager.prepare(
                number=12, head_ref="main", head_sha=self.head_sha,
                base_ref="main", base_sha=self.base_sha,
            )


if __name__ == "__main__":
    unittest.main()
