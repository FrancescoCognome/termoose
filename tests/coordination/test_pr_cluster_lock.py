from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

from coordination.worker.pr_cluster_lock import (
    PrClusterLockLease,
    pr_cluster_lock,
    pr_cluster_session_lock,
    use_pr_cluster_lock_lease,
)
from coordination.worker.pr_queue import PrQueueError


ROOT = Path(__file__).resolve().parents[2]


class PrClusterLockLeaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.home.chmod(0o700)

    def tearDown(self):
        self.temp.cleanup()

    def test_session_lock_yields_an_active_home_bound_lease(self):
        with pr_cluster_session_lock(self.home) as lease:
            self.assertIsInstance(lease, PrClusterLockLease)
            lease.assert_active(self.home)
            with use_pr_cluster_lock_lease(lease, self.home):
                lease.assert_active(self.home)

    def test_lease_is_rejected_for_a_different_home(self):
        other = Path(self.temp.name) / "other"
        other.mkdir(mode=0o700)
        with pr_cluster_session_lock(self.home) as lease:
            with self.assertRaises(PrQueueError):
                lease.assert_active(other)

    def test_lease_expires_when_session_context_exits(self):
        with pr_cluster_session_lock(self.home) as lease:
            lease.assert_active(self.home)
        with self.assertRaises(PrQueueError):
            lease.assert_active(self.home)

    def test_second_session_cannot_acquire_the_same_home_lock(self):
        with pr_cluster_session_lock(self.home):
            with self.assertRaises(PrQueueError):
                with pr_cluster_session_lock(self.home):
                    self.fail("a second session unexpectedly acquired the lock")

    def test_second_process_cannot_acquire_same_home_lock(self):
        script = """
from pathlib import Path
import sys
from coordination.worker.pr_cluster_lock import pr_cluster_session_lock
from coordination.worker.pr_queue import PrQueueError

try:
    with pr_cluster_session_lock(Path(sys.argv[1])):
        raise SystemExit(2)
except PrQueueError:
    raise SystemExit(0)
raise SystemExit(3)
"""
        with pr_cluster_session_lock(self.home):
            result = subprocess.run(
                [sys.executable, "-c", script, str(self.home)],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_legacy_single_stage_lock_remains_compatible(self):
        with pr_cluster_lock(self.home):
            with self.assertRaises(PrQueueError):
                with pr_cluster_session_lock(self.home):
                    self.fail("session lock unexpectedly bypassed the legacy lock")

    def test_lease_cannot_cross_thread_boundaries(self):
        errors = []
        with pr_cluster_session_lock(self.home) as lease:
            def check_from_other_thread():
                try:
                    lease.assert_active(self.home)
                except Exception as exc:
                    errors.append(exc)

            thread = threading.Thread(target=check_from_other_thread)
            thread.start()
            thread.join(timeout=5)
            self.assertFalse(thread.is_alive())
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], PrQueueError)

    def test_replaced_lock_path_invalidates_the_lease(self):
        with pr_cluster_session_lock(self.home) as lease:
            lock_path = self.home / ".config" / "termoose" / "pr-verifier.lock"
            old_path = lock_path.with_name("pr-verifier.lock.old")
            lock_path.rename(old_path)
            lock_path.touch(mode=0o600)
            lock_path.chmod(0o600)
            with self.assertRaises(PrQueueError):
                lease.assert_active(self.home)

    def test_lock_file_permission_change_invalidates_the_lease(self):
        with pr_cluster_session_lock(self.home) as lease:
            lock_path = self.home / ".config" / "termoose" / "pr-verifier.lock"
            lock_path.chmod(0o644)
            with self.assertRaises(PrQueueError):
                lease.assert_active(self.home)

    def test_each_lock_acquisition_has_a_fresh_session_identity(self):
        with pr_cluster_session_lock(self.home) as first:
            first_id = first.session_id
            self.assertTrue(first_id)
            with self.assertRaises(AttributeError):
                first.session_id = "caller-controlled"
        with pr_cluster_session_lock(self.home) as second:
            self.assertNotEqual(first_id, second.session_id)
            second.assert_active(self.home)

    def test_borrowed_lease_is_checked_before_stage_entry(self):
        with pr_cluster_session_lock(self.home) as lease:
            lease.assert_active(self.home)
            with self.assertRaises(PrQueueError):
                with use_pr_cluster_lock_lease(lease, Path(self.temp.name) / "wrong"):
                    self.fail("wrong-home lease was accepted")


if __name__ == "__main__":
    unittest.main()
