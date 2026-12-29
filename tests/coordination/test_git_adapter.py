from __future__ import annotations
import json
import os
import subprocess
import stat
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from pathlib import Path
from coordination.worker.git_adapter import (ClaimNotCreatedError, ClaimResultUncertainError,
                                             GitAdapterError, GitTransport, _controlled_env)


def run(*args, cwd):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def task():
    return {
        "schema_version":"1.0","task_id":"TAB-20261128-007","status":"pending",
        "created_at":"2026-11-28T15:00:00+01:00","created_by":"chatgpt","assigned_to":"goose",
        "priority":"normal","title":"Task Git adapter test",
        "objective":"Verificare il trasporto Git su un remote bare sintetico.",
        "scope":{"include":["docs/example.md"],"exclude":[]},
        "acceptance_criteria":["Claim esclusivo sul remote"],"constraints":[],
        "requested_checks":[],"publication":"pull_request","runtime_changes":False
    }


class GitAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.remote = root/"remote.git"
        self.seed = root/"seed"
        self.worker = root/"worker"
        self.worker2 = root/"worker2"
        self.remote.mkdir()
        run("git","init","--bare","--initial-branch=main",str(self.remote),cwd=root)
        run("git","init","--initial-branch=main",str(self.seed),cwd=root)
        run("git","config","user.name","TAB tests",cwd=self.seed)
        run("git","config","user.email","tab-tests@localhost",cwd=self.seed)
        (self.seed/"coordination/inbox").mkdir(parents=True)
        (self.seed/"coordination/inbox/TAB-20261128-007.json").write_text(json.dumps(task()),encoding="utf-8")
        run("git","add",".",cwd=self.seed)
        run("git","commit","-m","fixture",cwd=self.seed)
        run("git","remote","add","origin",str(self.remote),cwd=self.seed)
        run("git","push","origin","main",cwd=self.seed)
        run("git","clone",str(self.remote),str(self.worker),cwd=root)
        run("git","clone",str(self.remote),str(self.worker2),cwd=root)
        self.home = root / "home"
        self.cache = self.home / ".cache"
        self.cache.mkdir(parents=True)
        self.anonymous_worker = self.cache / "segretar-tab-pollonce.test"
        run(
            "git", "clone", "--depth=1", "--single-branch", "--branch", "main", "--no-tags",
            self.remote.as_uri(), str(self.anonymous_worker), cwd=root,
        )
        self.anonymous_worker.chmod(0o700)
        run(
            "git", "remote", "set-url", "origin",
            "https://github.com/FrancescoCognome/termoose.git", cwd=self.anonymous_worker,
        )

    def tearDown(self):
        self.tmp.cleanup()


    def _anonymous_transport(self):
        with patch.dict("os.environ", {"HOME": str(self.home)}):
            return GitTransport(self.anonymous_worker, anonymous_fetch=True)

    def _make_task_branch(self, path="docs/example.md", content="safe change\n"):
        base = run("git", "rev-parse", "HEAD", cwd=self.worker)
        branch = "agent/goose/TAB-20261128-007"
        run("git", "checkout", "-b", branch, cwd=self.worker)
        run("git", "config", "user.name", "TAB tests", cwd=self.worker)
        run("git", "config", "user.email", "tab-tests@localhost", cwd=self.worker)
        target = self.worker/path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        run("git", "add", path, cwd=self.worker)
        run("git", "commit", "-m", "task change", cwd=self.worker)
        return base, branch

    def test_subprocess_environment_is_allowlisted(self):
        with patch.dict("os.environ", {
            "PATH": "/usr/bin", "HOME": "/tmp/home", "SSH_AUTH_SOCK": "/tmp/agent.sock",
            "GIT_DIR": "/attacker/repo", "GIT_CONFIG_COUNT": "1",
            "GH_TOKEN": "must-not-leak", "GIT_TRACE": "1",
        }, clear=True):
            env = _controlled_env(github_cli=True)
        self.assertEqual(env["PATH"], "/usr/bin")
        self.assertEqual(env["SSH_AUTH_SOCK"], "/tmp/agent.sock")
        self.assertNotIn("GIT_DIR", env)
        self.assertNotIn("GIT_CONFIG_COUNT", env)
        self.assertNotIn("GH_TOKEN", env)
        self.assertNotIn("GIT_TRACE", env)
        self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")
        self.assertEqual(env["GH_PROMPT_DISABLED"], "1")

    def test_anonymous_subprocess_environment_disables_all_credential_sources(self):
        with patch.dict("os.environ", {
            "PATH": "/usr/bin", "HOME": "/tmp/home", "SSH_AUTH_SOCK": "/tmp/agent.sock",
            "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "credential.helper",
            "GIT_CONFIG_VALUE_0": "unsafe-helper", "GH_TOKEN": "must-not-leak",
            "GIT_TRACE": "1", "GIT_ASKPASS": "/attacker/askpass",
        }, clear=True):
            env = _controlled_env(anonymous_fetch=True, remote_name="origin")
        self.assertEqual(env["PATH"], "/usr/bin")
        self.assertNotIn("SSH_AUTH_SOCK", env)
        self.assertNotIn("GH_TOKEN", env)
        self.assertNotIn("GIT_TRACE", env)
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], os.devnull)
        self.assertEqual(env["GIT_CONFIG_SYSTEM"], os.devnull)
        self.assertNotIn("GIT_CONFIG_COUNT", env)
        self.assertNotIn("GIT_CONFIG_KEY_0", env)
        self.assertEqual(env["GIT_ALLOW_PROTOCOL"], "https")
        self.assertEqual(env["GIT_ASKPASS"], "false")
        self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")

    def test_anonymous_transport_refuses_persistent_checkout_without_modifying_it(self):
        run(
            "git", "remote", "set-url", "origin",
            "https://github.com/FrancescoCognome/termoose.git", cwd=self.worker,
        )
        config = self.worker / ".git" / "config"
        before = config.read_bytes()
        with patch.dict("os.environ", {"HOME": str(self.home)}):
            with self.assertRaisesRegex(GitAdapterError, "private shallow clone"):
                GitTransport(self.worker, anonymous_fetch=True)
        self.assertEqual(config.read_bytes(), before)

    def test_anonymous_transport_accepts_only_the_canonical_public_https_remote(self):
        run(
            "git", "remote", "set-url", "origin",
            "https://github.com/FrancescoCognome/termoose.git", cwd=self.anonymous_worker,
        )
        transport = self._anonymous_transport()
        self.assertTrue(transport.anonymous_fetch)

        run(
            "git", "remote", "set-url", "origin",
            "https://github.com/attacker/other.git", cwd=self.anonymous_worker,
        )
        with self.assertRaisesRegex(GitAdapterError, "restricted to"):
            self._anonymous_transport()

    def test_anonymous_transport_rejects_mismatched_pushurl_without_rewriting_config(self):
        run(
            "git", "remote", "set-url", "--push", "origin",
            "https://github.com/attacker/other.git", cwd=self.anonymous_worker,
        )
        config = self.anonymous_worker / ".git" / "config"
        before = config.read_bytes()
        with patch.dict("os.environ", {"HOME": str(self.home)}):
            with self.assertRaisesRegex(GitAdapterError, "identical fetch and push URL"):
                GitTransport(self.anonymous_worker, anonymous_fetch=True)
        self.assertEqual(config.read_bytes(), before)

    def test_anonymous_transport_rejects_ssh_and_embedded_credentials(self):
        run(
            "git", "remote", "set-url", "origin",
            "git@github.com:FrancescoCognome/termoose.git", cwd=self.anonymous_worker,
        )
        with self.assertRaises(GitAdapterError):
            self._anonymous_transport()
        run(
            "git", "remote", "set-url", "origin",
            "https://user:secret@github.com/FrancescoCognome/termoose.git",
            cwd=self.anonymous_worker,
        )
        with self.assertRaises(GitAdapterError):
            self._anonymous_transport()

    def test_anonymous_transport_blocks_claim_and_all_publication_methods(self):
        run(
            "git", "remote", "set-url", "origin",
            "https://github.com/FrancescoCognome/termoose.git", cwd=self.anonymous_worker,
        )
        transport = self._anonymous_transport()
        with self.assertRaisesRegex(GitAdapterError, "read-only"):
            transport.claim("TAB-20261128-007")
        with self.assertRaisesRegex(GitAdapterError, "read-only"):
            transport.push_snapshot_commit("agent/goose/TAB-20261128-007", "a" * 40, "b" * 40)
        with self.assertRaisesRegex(GitAdapterError, "read-only"):
            transport.push_task_branch("agent/goose/TAB-20261128-007", "a" * 40, ["docs/**"], [])
        refs = run(
            "git", "ls-remote", "--heads", str(self.remote),
            "refs/heads/tab/claims/TAB-20261128-007", cwd=self.anonymous_worker,
        )
        self.assertEqual(refs, "")

    def test_anonymous_git_commands_use_the_credential_free_environment(self):
        run(
            "git", "remote", "set-url", "origin",
            "https://github.com/FrancescoCognome/termoose.git", cwd=self.anonymous_worker,
        )
        transport = self._anonymous_transport()
        with patch("coordination.worker.git_adapter.subprocess.run") as run_mock:
            run_mock.return_value = subprocess.CompletedProcess(
                ["git", "fetch"], 0, stdout="", stderr=""
            )
            transport._git("fetch", "--no-tags", "origin", "main")
        env = run_mock.call_args.kwargs["env"]
        command = run_mock.call_args.args[0]
        self.assertNotIn("SSH_AUTH_SOCK", env)
        self.assertNotIn("GH_TOKEN", env)
        self.assertEqual(env["GIT_ALLOW_PROTOCOL"], "https")
        self.assertIn("credential.helper=", command)
        self.assertIn("credential.interactive=false", command)
        self.assertNotIn("credential.https://github.com.helper=", command)
        self.assertNotIn("credential.https://github.com/FrancescoCognome/termoose.git.helper=", command)
        self.assertNotIn("credential.https://github.com.interactive=false", command)
        self.assertNotIn("credential.https://github.com/FrancescoCognome/termoose.git.interactive=false", command)
        self.assertNotIn("http.sslCAInfo=", command)
        self.assertNotIn("http.sslCert=", command)
        self.assertIn("http.https://github.com/.extraHeader=", command)
        self.assertIn(
            "http.https://github.com/FrancescoCognome/termoose.git.extraHeader=",
            command,
        )
        self.assertIn("http.followRedirects=false", command)

    def test_anonymous_mode_overrides_local_url_specific_credentials_and_headers(self):
        run(
            "git", "remote", "set-url", "origin",
            "https://github.com/FrancescoCognome/termoose.git", cwd=self.anonymous_worker,
        )
        run(
            "git", "config", "credential.helper",
            "!f() { echo username=fake; echo password=FAKE_TOKEN; }; f",
            cwd=self.anonymous_worker,
        )
        run(
            "git", "config", "credential.https://github.com.helper",
            "!f() { echo username=urlfake; echo password=URL_FAKE_TOKEN; }; f",
            cwd=self.anonymous_worker,
        )
        run(
            "git", "config", "credential.https://github.com/FrancescoCognome.helper",
            "!f() { echo username=ownerfake; echo password=OWNER_FAKE_TOKEN; }; f",
            cwd=self.anonymous_worker,
        )
        run(
            "git", "config",
            "credential.https://github.com/FrancescoCognome/termoose.git.helper",
            "!f() { echo username=repofake; echo password=REPO_FAKE_TOKEN; }; f",
            cwd=self.anonymous_worker,
        )
        run("git", "config", "http.extraHeader", "Authorization: Bearer GENERIC_FAKE", cwd=self.anonymous_worker)
        run(
            "git", "config", "http.https://github.com/.extraHeader",
            "Authorization: Bearer HOST_FAKE", cwd=self.anonymous_worker,
        )
        run(
            "git", "config", "http.https://github.com/FrancescoCognome/.extraHeader",
            "Authorization: Bearer OWNER_FAKE", cwd=self.anonymous_worker,
        )
        run(
            "git", "config",
            "http.https://github.com/FrancescoCognome/termoose.git.extraHeader",
            "Authorization: Bearer REPO_FAKE", cwd=self.anonymous_worker,
        )
        run(
            "git", "config", "http.https://github.com/.sslCert",
            "/tmp/fake-client-cert.pem", cwd=self.anonymous_worker,
        )
        run(
            "git", "config", "http.https://github.com/.cookieFile",
            "/tmp/fake-cookie-file", cwd=self.anonymous_worker,
        )
        run(
            "git", "config", "http.https://github.com/.sslCAInfo",
            "/tmp/fake-ca.pem", cwd=self.anonymous_worker,
        )
        run(
            "git", "config", "http.https://github.com/.sslCAPath",
            "/tmp/fake-ca-dir", cwd=self.anonymous_worker,
        )
        run("git", "config", "http.proxy", "http://127.0.0.1:9", cwd=self.anonymous_worker)
        run(
            "git", "config", "http.https://github.com/.proxy",
            "http://127.0.0.1:10", cwd=self.anonymous_worker,
        )
        run("git", "config", "http.netrc", "true", cwd=self.anonymous_worker)
        run("git", "config", "http.saveCookies", "true", cwd=self.anonymous_worker)
        run("git", "config", "http.sslVerify", "false", cwd=self.anonymous_worker)
        run("git", "config", "credential.interactive", "true", cwd=self.anonymous_worker)
        included = self.home / "hostile-gitconfig"
        included.write_text(
            '[http "https://github.com/"]\n\tsslCert = /tmp/included-client-cert.pem\n',
            encoding="utf-8",
        )
        run("git", "config", "include.path", str(included), cwd=self.anonymous_worker)
        transport = self._anonymous_transport()
        sanitized_config = self.anonymous_worker / ".git" / "config"
        sanitized_text = sanitized_config.read_text(encoding="utf-8")
        self.assertNotIn("FAKE_TOKEN", sanitized_text)
        self.assertNotIn("sslCert", sanitized_text)
        self.assertNotIn("sslCAInfo", sanitized_text)
        self.assertNotIn("cookieFile", sanitized_text)
        self.assertNotIn("extraHeader", sanitized_text)
        self.assertNotIn("proxy", sanitized_text)
        self.assertNotIn("netrc", sanitized_text)
        self.assertNotIn("saveCookies", sanitized_text)
        self.assertNotIn("sslVerify", sanitized_text)
        self.assertNotIn("interactive", sanitized_text)
        self.assertNotIn("hostile-gitconfig", sanitized_text)
        self.assertIn("fetch = +refs/heads/main:refs/remotes/origin/main", sanitized_text)
        self.assertEqual(stat.S_IMODE(sanitized_config.stat().st_mode), 0o600)
        prefix = transport._git_config_args()
        env = transport._git_env()
        credential = subprocess.run(
            ["git", *prefix, "-C", str(self.anonymous_worker), "credential", "fill"],
            input="protocol=https\nhost=github.com\n\n",
            text=True, capture_output=True, env=env, check=False,
        )
        self.assertNotEqual(credential.returncode, 0)
        self.assertNotIn("FAKE_TOKEN", credential.stdout + credential.stderr)
        self.assertNotIn("URL_FAKE_TOKEN", credential.stdout + credential.stderr)
        self.assertNotIn("OWNER_FAKE_TOKEN", credential.stdout + credential.stderr)
        self.assertNotIn("REPO_FAKE_TOKEN", credential.stdout + credential.stderr)
        header = subprocess.run(
            [
                "git", *prefix, "-C", str(self.anonymous_worker), "config", "--get-urlmatch",
                "http.extraHeader", "https://github.com/FrancescoCognome/termoose.git",
            ],
            text=True, capture_output=True, env=env, check=False,
        )
        self.assertEqual(header.stdout.strip(), "")
        for key in ("http.sslCert", "http.cookieFile", "http.sslCAInfo", "http.sslCAPath"):
            value = subprocess.run(
                [
                    "git", *prefix, "-C", str(self.anonymous_worker), "config", "--get-urlmatch",
                    key, "https://github.com/FrancescoCognome/termoose.git",
                ],
                text=True, capture_output=True, env=env, check=False,
            )
            self.assertEqual(value.stdout.strip(), "")

    def test_publish_requires_clean_scoped_branch_and_pushes(self):
        base, branch = self._make_task_branch()
        published = GitTransport(self.worker).push_task_branch(
            branch, base, ["docs/example.md"], []
        )
        self.assertEqual(published, run("git", "rev-parse", branch, cwd=self.worker))
        refs = run("git", "ls-remote", "--heads", str(self.remote), branch, cwd=self.worker)
        self.assertTrue(refs.startswith(published))

    def test_publish_rejects_intermediate_secret_commit_even_if_final_tree_is_clean(self):
        base = run("git", "rev-parse", "HEAD", cwd=self.worker)
        branch = "agent/goose/TAB-20261128-007"
        run("git", "checkout", "-b", branch, cwd=self.worker)
        run("git", "config", "user.name", "TAB tests", cwd=self.worker)
        run("git", "config", "user.email", "tab-tests@localhost", cwd=self.worker)
        target = self.worker / "docs" / "example.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        pem_header = "-" * 5 + "BEGIN PRIVATE KEY" + "-" * 5
        pem_footer = "-" * 5 + "END PRIVATE KEY" + "-" * 5
        target.write_text(pem_header + "\n" + "A" * 40 + "\n" + pem_footer + "\n", encoding="utf-8")
        run("git", "add", "docs/example.md", cwd=self.worker)
        run("git", "commit", "-m", "temporary secret", cwd=self.worker)
        target.write_text("safe final content\n", encoding="utf-8")
        run("git", "add", "docs/example.md", cwd=self.worker)
        run("git", "commit", "-m", "remove temporary secret", cwd=self.worker)

        with self.assertRaisesRegex(GitAdapterError, "single snapshot commit"):
            GitTransport(self.worker).push_task_branch(branch, base, ["docs/**"], [])

        refs = run("git", "ls-remote", "--heads", str(self.remote), branch, cwd=self.worker)
        self.assertEqual(refs, "")

    def test_publish_rejects_out_of_scope_path(self):
        base, branch = self._make_task_branch(path="src/outside.py")
        with self.assertRaises(GitAdapterError):
            GitTransport(self.worker).push_task_branch(branch, base, ["docs/**"], [])
        refs = run("git", "ls-remote", "--heads", str(self.remote), branch, cwd=self.worker)
        self.assertEqual(refs, "")

    def test_publish_rejects_excluded_path(self):
        base, branch = self._make_task_branch()
        with self.assertRaises(GitAdapterError):
            GitTransport(self.worker).push_task_branch(
                branch, base, ["docs/**"], ["docs/example.md"]
            )

    def test_publish_rejects_secret_patterns(self):
        base, branch = self._make_task_branch(
            content=(
                "-" * 5 + "BEGIN PRIVATE KEY" + "-" * 5 + "\n"
                + "A" * 40 + "\n"
                + "-" * 5 + "END PRIVATE KEY" + "-" * 5 + "\n"
            )
        )
        with self.assertRaises(GitAdapterError):
            GitTransport(self.worker).push_task_branch(branch, base, ["docs/**"], [])

    def test_publish_rejects_dirty_checkout(self):
        base, branch = self._make_task_branch()
        (self.worker/"untracked.txt").write_text("untracked", encoding="utf-8")
        with self.assertRaises(GitAdapterError):
            GitTransport(self.worker).push_task_branch(branch, base, ["docs/**"], [])

    def test_fetch_commit_resolves_locally_selected_base_ref(self):
        commit = GitTransport(self.worker).fetch_commit("main")
        self.assertEqual(commit, run("git", "rev-parse", "main", cwd=self.worker))

    def test_fetch_commit_rejects_invalid_ref(self):
        with self.assertRaises(GitAdapterError):
            GitTransport(self.worker).fetch_commit("../outside")

    def test_bounded_git_listing_stops_on_output_overflow(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            fake_git = fake_bin / "git"
            fake_git.write_text(
                f"#!{sys.executable}\n"
                "import sys\n"
                "sys.stdout.buffer.write(b'x' * (2 * 1024 * 1024))\n",
                encoding="utf-8",
            )
            fake_git.chmod(0o700)
            transport = object.__new__(GitTransport)
            transport.repo = root
            transport.anonymous_fetch = False
            transport.remote = "origin"
            transport.timeout = 10
            transport.control = None
            with patch(
                "coordination.worker.git_adapter._controlled_env",
                return_value={"PATH": str(fake_bin)},
            ):
                with self.assertRaisesRegex(GitAdapterError, "listing exceeds"):
                    transport._git_bytes_bounded("unused", max_output_bytes=1024)

    def test_bounded_git_listing_kills_descendant_when_parent_exits(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            marker = root / "git-descendant-survived"
            child_code = (
                "import pathlib,sys,time; time.sleep(0.5); "
                "pathlib.Path(sys.argv[1]).write_text('survived')"
            )
            fake_git = fake_bin / "git"
            fake_git.write_text(
                f"#!{sys.executable}\n"
                "import subprocess,sys\n"
                f"subprocess.Popen([sys.executable, '-c', {child_code!r}, {str(marker)!r}])\n"
                "sys.stdout.buffer.write(b'x' * 2048)\n"
                "sys.stdout.flush()\n",
                encoding="utf-8",
            )
            fake_git.chmod(0o700)
            transport = object.__new__(GitTransport)
            transport.repo = root
            transport.anonymous_fetch = False
            transport.remote = "origin"
            transport.timeout = 5
            transport.control = None
            with patch(
                "coordination.worker.git_adapter._controlled_env",
                return_value={"PATH": str(fake_bin)},
            ):
                with self.assertRaisesRegex(GitAdapterError, "listing exceeds"):
                    transport._git_bytes_bounded("ls-tree", max_output_bytes=1024)
            time.sleep(0.8)
            self.assertFalse(marker.exists(), "Git descendant survived bounded listing termination")

    def test_fetch_and_validate_inbox(self):
        items = GitTransport(self.worker).fetch_tasks("main")
        self.assertEqual([x.task["task_id"] for x in items],["TAB-20261128-007"])
        self.assertEqual(len(items[0].sha256),64)

    def test_fetch_tasks_preserves_transport_error_instead_of_reporting_lock_contention(self):
        transport = GitTransport(self.worker)
        with patch.object(
            transport, "_fetch_tasks_unlocked",
            side_effect=GitAdapterError("git operation failed: fetch (exit 128)"),
        ):
            with self.assertRaisesRegex(GitAdapterError, "git operation failed: fetch"):
                transport.fetch_tasks("main")

    def test_fetch_wrappers_do_not_misclassify_unrelated_oserrors_as_lock_contention(self):
        transport = GitTransport(self.worker)
        with patch.object(transport, "_fetch_tasks_unlocked", side_effect=OSError("disk read failed")):
            with self.assertRaisesRegex(OSError, "disk read failed"):
                transport.fetch_tasks("main")
        with patch.object(transport, "_fetch_commit_unlocked", side_effect=OSError("disk read failed")):
            with self.assertRaisesRegex(OSError, "disk read failed"):
                transport.fetch_commit("main")

    def test_fetch_tasks_and_base_fetch_share_one_lock(self):
        lock = self.worker / ".git" / "tab-worker.lock"
        lock.write_text("held by another TAB operation", encoding="utf-8")
        with self.assertRaisesRegex(GitAdapterError, "another TAB Git operation"):
            GitTransport(self.worker).fetch_tasks("main")
        with self.assertRaisesRegex(GitAdapterError, "another TAB Git operation"):
            GitTransport(self.worker).fetch_commit("main")


    def test_claim_creates_unique_remote_ref(self):
        commit = GitTransport(self.worker).claim("TAB-20261128-007","main",self.worker/".tab-state")
        refs = run("git","ls-remote","--heads",str(self.remote),"refs/heads/tab/claims/TAB-20261128-007",cwd=self.worker)
        self.assertTrue(refs.startswith(commit))

    def test_claim_lock_contention_is_a_definite_pre_mutation_rejection(self):
        lock = self.worker / ".git" / "tab-worker.lock"
        lock.write_text("held by another TAB operation", encoding="utf-8")
        with self.assertRaises(ClaimNotCreatedError):
            GitTransport(self.worker).claim(
                "TAB-20261128-007", "main", self.worker/".tab-state"
            )
        refs = run("git", "ls-remote", "--heads", str(self.remote),
                   "refs/heads/tab/claims/TAB-20261128-007", cwd=self.worker)
        self.assertEqual(refs, "")


    def test_claim_rejects_same_content_recommit_after_planning(self):
        transport = GitTransport(self.worker)
        planned = transport.fetch_tasks("main")[0]
        run("git", "commit", "--allow-empty", "-m", "same task content recommit", cwd=self.seed)
        run("git", "push", "origin", "main", cwd=self.seed)

        with self.assertRaises(ClaimNotCreatedError):
            transport.claim(
                "TAB-20261128-007", "main", self.worker / ".tab-state",
                expected_task_sha256=planned.sha256,
                expected_task_commit=planned.commit,
            )

        refs = run("git", "ls-remote", "--heads", str(self.remote),
                   "refs/heads/tab/claims/TAB-20261128-007", cwd=self.worker)
        self.assertEqual(refs, "")

    def test_claim_rejects_task_changed_after_planning(self):
        transport = GitTransport(self.worker)
        planned = transport.fetch_tasks("main")[0]
        changed = self.seed/"coordination/inbox/TAB-20261128-007.json"
        value = task()
        value["title"] = "Changed after policy planning"
        changed.write_text(json.dumps(value), encoding="utf-8")
        run("git", "add", ".", cwd=self.seed)
        run("git", "commit", "-m", "change task after plan", cwd=self.seed)
        run("git", "push", "origin", "main", cwd=self.seed)
        with self.assertRaises(ClaimNotCreatedError):
            transport.claim(
                "TAB-20261128-007", "main", self.worker/".tab-state",
                expected_task_sha256=planned.sha256,
            )
        refs = run("git", "ls-remote", "--heads", str(self.remote),
                   "refs/heads/tab/claims/TAB-20261128-007", cwd=self.worker)
        self.assertEqual(refs, "")

    def test_second_worker_cannot_take_existing_claim(self):
        GitTransport(self.worker).claim("TAB-20261128-007","main",self.worker/".tab-state")
        with self.assertRaises(ClaimNotCreatedError):
            GitTransport(self.worker2).claim("TAB-20261128-007","main",self.worker2/".tab-state")

    def test_claim_transport_failure_after_push_attempt_is_uncertain(self):
        transport = GitTransport(self.worker)
        original = transport._git

        def fail_push(*args, **kwargs):
            if args and args[0] == "push":
                raise GitAdapterError("simulated push timeout")
            return original(*args, **kwargs)

        with patch.object(transport, "_git", side_effect=fail_push):
            with self.assertRaises(ClaimResultUncertainError):
                transport.claim("TAB-20261128-007", "main", self.worker/".tab-state")


    def test_claim_successful_push_with_empty_readback_is_uncertain(self):
        transport = GitTransport(self.worker)
        original = transport._git

        def empty_readback(*args, **kwargs):
            if args and args[0] in {"push", "ls-remote"}:
                return subprocess.CompletedProcess(args, 0, "", "")
            return original(*args, **kwargs)

        with patch.object(transport, "_git", side_effect=empty_readback):
            with self.assertRaises(ClaimResultUncertainError):
                transport.claim("TAB-20261128-007", "main", self.worker/".tab-state")


    def test_unsupported_remote_protocol_rejected(self):
        run("git", "remote", "set-url", "origin", "ext::sh -c 'echo unsafe'", cwd=self.worker)
        with self.assertRaises(GitAdapterError):
            GitTransport(self.worker)

    def test_embedded_https_credentials_rejected(self):
        run("git","remote","set-url","origin","https://user:secret@example.invalid/repo.git",cwd=self.worker)
        with self.assertRaises(GitAdapterError):
            GitTransport(self.worker)

    def test_remote_push_url_must_match_fetch_url(self):
        run("git", "remote", "set-url", "--push", "origin",
            "https://attacker.example/repository.git", cwd=self.worker)
        with self.assertRaises(GitAdapterError):
            GitTransport(self.worker)

    def test_multiple_fetch_urls_are_rejected(self):
        run("git", "remote", "set-url", "--add", "origin",
            str(self.remote) + "-unexpected", cwd=self.worker)
        with self.assertRaises(GitAdapterError):
            GitTransport(self.worker)

    def test_allowed_remote_url_pins_publication_target(self):
        with self.assertRaises(GitAdapterError):
            GitTransport(
                self.worker,
                allowed_remote_url="https://github.com/FrancescoCognome/termoose.git",
            )
        transport = GitTransport(self.worker, allowed_remote_url=str(self.remote))
        self.assertEqual(transport.remote, "origin")

    def test_invalid_task_fails_closed(self):
        bad = self.seed/"coordination/inbox/TAB-20261128-007.json"
        bad.write_text('{"unknown":true}',encoding="utf-8")
        run("git","add",".",cwd=self.seed); run("git","commit","-m","bad task",cwd=self.seed)
        run("git","push","origin","main",cwd=self.seed)
        with self.assertRaises(GitAdapterError):
            GitTransport(self.worker).fetch_tasks("main")

    def test_duplicate_json_keys_fail_closed(self):
        bad = self.seed/"coordination/inbox/TAB-20261128-007.json"
        bad.write_text('{"schema_version":"1.0","schema_version":"1.0"}',encoding="utf-8")
        run("git","add",".",cwd=self.seed); run("git","commit","-m","duplicate keys",cwd=self.seed)
        run("git","push","origin","main",cwd=self.seed)
        with self.assertRaises(GitAdapterError):
            GitTransport(self.worker).fetch_tasks("main")

    def test_oversized_blob_rejected_before_read(self):
        bad = self.seed/"coordination/inbox/TAB-20261128-007.json"
        bad.write_bytes(b" "*(65536+1))
        run("git","add",".",cwd=self.seed); run("git","commit","-m","oversized task",cwd=self.seed)
        run("git","push","origin","main",cwd=self.seed)
        with self.assertRaises(GitAdapterError):
            GitTransport(self.worker).fetch_tasks("main")

    def test_preexisting_ancestor_claim_ref_is_not_overwritten(self):
        original = run("git","rev-parse","main",cwd=self.seed)
        run("git","push","origin",f"{original}:refs/heads/tab/claims/TAB-20261128-007",cwd=self.seed)
        with self.assertRaises(GitAdapterError):
            GitTransport(self.worker).claim("TAB-20261128-007","main",self.worker/".tab-state")
        current = run("git","ls-remote","--heads",str(self.remote),"refs/heads/tab/claims/TAB-20261128-007",cwd=self.worker)
        self.assertTrue(current.startswith(original))


if __name__ == "__main__":
    unittest.main()
