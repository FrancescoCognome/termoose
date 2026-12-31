from __future__ import annotations

import contextlib
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from coordination.worker.pr_cluster_readonly_ledger import (
    read_reconciliation_target_readonly,
)
from coordination.worker.pr_cluster_grant import GrantLedgerError


RUN_ID = "11111111-1111-4111-8111-111111111111"
IDENTITY = {
    "request_id": "22222222-2222-4222-8222-222222222222",
    "repository": "FrancescoCognome/termoose",
    "repository_id": 1473002773,
    "pull_request_number": 370,
    "base_ref": "main",
    "base_sha": "a" * 40,
    "head_ref": "feat/test",
    "head_sha": "b" * 40,
    "request_digest": "c" * 64,
    "operation_ids": ["tab.pr.publish_receipt.v1"],
}


def make_ledger(home: Path, *, schema_version: str = "2", run_status: str = "in_doubt") -> Path:
    lock_dir = home / ".config" / "termoose"
    lock_dir.mkdir(parents=True, mode=0o700)
    (home / ".config").chmod(0o700)
    lock_dir.chmod(0o700)
    lock_path = lock_dir / "pr-verifier.lock"
    lock_path.write_bytes(b"")
    lock_path.chmod(0o600)
    directory = home / ".local" / "state" / "termoose" / "tab"
    directory.mkdir(parents=True, mode=0o700)
    for parent in (home, home / ".local", home / ".local" / "state",
                   home / ".local" / "state" / "termoose", directory):
        parent.chmod(0o700)
    path = directory / "run-grants.sqlite3"
    db = sqlite3.connect(path)
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
        CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE grants(
            grant_id TEXT PRIMARY KEY, identity_json TEXT NOT NULL,
            session_id TEXT, status TEXT NOT NULL
        );
        CREATE TABLE runs(
            run_id TEXT PRIMARY KEY, grant_id TEXT NOT NULL,
            status TEXT NOT NULL
        );
        CREATE TABLE stages(
            run_id TEXT NOT NULL, operation_id TEXT NOT NULL,
            status TEXT NOT NULL, result_digest TEXT,
            PRIMARY KEY(run_id, operation_id)
        );
    """)
    db.execute("INSERT INTO metadata VALUES('schema_version', ?)", (schema_version,))
    db.execute(
        "INSERT INTO grants VALUES(?,?,?,?)",
        ("33333333-3333-4333-8333-333333333333",
         json.dumps(IDENTITY, sort_keys=True), "44444444-4444-4444-8444-444444444444", "consumed"),
    )
    db.execute(
        "INSERT INTO runs VALUES(?,?,?)",
        (RUN_ID, "33333333-3333-4333-8333-333333333333", run_status),
    )
    db.execute(
        "INSERT INTO stages VALUES(?,?,?,?)",
        (RUN_ID, "tab.pr.publish_receipt.v1", run_status, "d" * 64),
    )
    if schema_version == "3":
        db.execute("""
            CREATE TABLE receipt_reconciliations(
                reconciliation_id TEXT PRIMARY KEY, run_id TEXT NOT NULL,
                receipt_id TEXT NOT NULL
            )
        """)
    db.commit()
    db.close()
    path.chmod(0o600)
    return path


class ReadOnlyLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.home.chmod(0o700)

    def tearDown(self):
        self.temp.cleanup()

    def test_schema_v2_and_v3_are_read_without_changing_database_or_directory(self):
        for version in ("2", "3"):
            with self.subTest(version=version):
                home = Path(self.temp.name) / f"home-{version}"
                home.mkdir(mode=0o700)
                home.chmod(0o700)
                path = make_ledger(home, schema_version=version)
                before_hash = hashlib.sha256(path.read_bytes()).hexdigest()
                before_mtime = path.stat().st_mtime_ns
                before_entries = sorted(p.name for p in path.parent.iterdir())
                lock_path = home / ".config" / "termoose" / "pr-verifier.lock"
                lock_before = (hashlib.sha256(lock_path.read_bytes()).hexdigest(), lock_path.stat().st_mtime_ns)
                target = read_reconciliation_target_readonly(home, RUN_ID)
                self.assertEqual(target["schema_version"], version)
                self.assertEqual(target["run_status"], "in_doubt")
                self.assertEqual(target["grant_status"], "consumed")
                self.assertEqual(target["identity"]["head_sha"], "b" * 40)
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before_hash)
                self.assertEqual(path.stat().st_mtime_ns, before_mtime)
                self.assertEqual(sorted(p.name for p in path.parent.iterdir()), before_entries)
                self.assertEqual(
                    (hashlib.sha256(lock_path.read_bytes()).hexdigest(), lock_path.stat().st_mtime_ns),
                    lock_before,
                )

    def test_missing_coordination_lock_is_not_created(self):
        path = make_ledger(self.home)
        lock_path = self.home / ".config" / "termoose" / "pr-verifier.lock"
        lock_path.unlink()
        with self.assertRaises(GrantLedgerError):
            read_reconciliation_target_readonly(self.home, RUN_ID)
        self.assertFalse(lock_path.exists())
        self.assertTrue(path.exists())

    def test_active_writer_lock_blocks_read_without_waiting(self):
        make_ledger(self.home)
        lock_path = self.home / ".config" / "termoose" / "pr-verifier.lock"
        fd = os.open(lock_path, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(GrantLedgerError):
                read_reconciliation_target_readonly(self.home, RUN_ID)
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    def test_ineligible_run_is_rejected_without_writing(self):
        path = make_ledger(self.home, run_status="claimed")
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        with self.assertRaises(GrantLedgerError):
            read_reconciliation_target_readonly(self.home, RUN_ID)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_live_wal_with_existing_shm_is_blocked_without_sidecar_mutation(self):
        path = make_ledger(self.home)
        writer = sqlite3.connect(path)
        self.addCleanup(writer.close)
        self.assertEqual(writer.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
        identity = dict(IDENTITY)
        identity["base_ref"] = "main-checkpoint-test"
        writer.execute(
            "UPDATE grants SET identity_json=? WHERE grant_id=?",
            (json.dumps(identity, sort_keys=True), "33333333-3333-4333-8333-333333333333"),
        )
        writer.commit()
        wal = Path(str(path) + "-wal")
        shm = Path(str(path) + "-shm")
        self.assertGreater(wal.stat().st_size, 0)
        self.assertTrue(shm.is_file())
        before = {
            item: (hashlib.sha256(item.read_bytes()).hexdigest(), item.stat().st_mtime_ns)
            for item in (path, wal, shm)
        }
        entries = sorted(item.name for item in path.parent.iterdir())

        with self.assertRaisesRegex(GrantLedgerError, "live WAL"):
            read_reconciliation_target_readonly(self.home, RUN_ID)

        self.assertEqual(sorted(item.name for item in path.parent.iterdir()), entries)
        for item, expected in before.items():
            self.assertEqual(
                (hashlib.sha256(item.read_bytes()).hexdigest(), item.stat().st_mtime_ns),
                expected,
            )

    def test_empty_wal_with_existing_shm_is_read_without_mutating_sidecars(self):
        path = make_ledger(self.home)
        wal = Path(str(path) + "-wal")
        shm = Path(str(path) + "-shm")
        wal.write_bytes(b"")
        shm.write_bytes(b"stale-shm-content")
        wal.chmod(0o600)
        shm.chmod(0o600)
        before = {
            item: (hashlib.sha256(item.read_bytes()).hexdigest(), item.stat().st_size,
                   item.stat().st_mtime_ns, item.stat().st_ctime_ns)
            for item in (path, wal, shm)
        }
        target = read_reconciliation_target_readonly(self.home, RUN_ID)
        self.assertEqual(target["run_status"], "in_doubt")
        self.assertEqual(target["grant_status"], "consumed")
        for item, expected in before.items():
            self.assertEqual(
                (hashlib.sha256(item.read_bytes()).hexdigest(), item.stat().st_size,
                 item.stat().st_mtime_ns, item.stat().st_ctime_ns),
                expected,
            )

    def test_check_only_cli_does_not_initialize_ledger_or_acquire_session_lock(self):
        from coordination.worker import pr_cluster_reconcile_cli as cli

        target = {
            "schema_version": "2",
            "run_status": "in_doubt",
            "stage_status": "in_doubt",
            "grant_status": "consumed",
            "identity": {key: value for key, value in IDENTITY.items() if key != "operation_ids"},
        }
        readback = SimpleNamespace(
            status="found", receipt={"receipt_id": "55555555-5555-4555-8555-555555555555"},
            provenance="self-reported", pages_scanned=2, comments_scanned=8,
            response_bytes=2048,
        )
        output = io.StringIO()
        with (
            patch.object(cli, "read_reconciliation_target_readonly", return_value=target),
            patch.object(cli, "_readback", return_value=({}, readback)),
            patch.object(cli, "RunGrantLedger") as ledger,
            patch.object(cli, "pr_cluster_session_lock") as lock,
            contextlib.redirect_stdout(output),
        ):
            self.assertEqual(cli.main(["--run-id", RUN_ID, "--check-only"]), 0)
        ledger.assert_not_called()
        lock.assert_not_called()
        result = json.loads(output.getvalue())
        self.assertEqual(result["readback_status"], "found")
        self.assertEqual(result["local_ledger_mutations"], "none")
        self.assertEqual(result["sqlite_open_mode"], "ro+immutable=1")
        self.assertEqual(result["coordination_lock_mode"], "shared-read-only")
        self.assertEqual(result["github_mutations"], "none")

    def test_check_only_reports_sanitized_precondition_without_ledger_init(self):
        from coordination.worker import pr_cluster_reconcile_cli as cli

        error = GrantLedgerError("existing TAB coordination lock is unavailable")
        stderr = io.StringIO()
        with (
            patch.object(cli, "read_reconciliation_target_readonly", side_effect=error),
            patch.object(cli, "RunGrantLedger") as ledger,
            patch.object(cli, "pr_cluster_session_lock") as lock,
            contextlib.redirect_stderr(stderr),
        ):
            self.assertEqual(cli.main(["--run-id", RUN_ID, "--check-only"]), 1)
        ledger.assert_not_called()
        lock.assert_not_called()
        self.assertEqual(
            stderr.getvalue().strip(),
            "receipt reconciliation blocked: existing TAB coordination lock is unavailable",
        )


if __name__ == "__main__":
    unittest.main()
