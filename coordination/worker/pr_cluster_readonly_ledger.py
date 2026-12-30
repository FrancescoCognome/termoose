"""Strictly read-only access to the TAB receipt-reconciliation ledger.

This module never creates directories, locks, migrates schemas or writes SQLite
state. It opens only an existing private ledger through SQLite URI mode=ro.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sqlite3
import stat
from urllib.parse import quote

from .pr_cluster_grant import GrantLedgerError

_RUN_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_REPOSITORY = "FrancescoCognome/termoose"
_REPOSITORY_ID = 1473002773


def _private_directory(path: Path, *, uid: int) -> None:
    try:
        info = path.lstat()
    except OSError:
        raise GrantLedgerError("read-only ledger directory is unavailable") from None
    if (
        not stat.S_ISDIR(info.st_mode)
        or stat.S_ISLNK(info.st_mode)
        or info.st_uid != uid
        or info.st_mode & 0o077
    ):
        raise GrantLedgerError("read-only ledger directory failed private owner/type/mode checks")


def _private_regular_file(path: Path, *, uid: int) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    except OSError:
        raise GrantLedgerError("read-only ledger file could not be inspected") from None
    if (
        not stat.S_ISREG(info.st_mode)
        or stat.S_ISLNK(info.st_mode)
        or info.st_uid != uid
        or info.st_nlink != 1
        or info.st_mode & 0o077
    ):
        raise GrantLedgerError("read-only ledger file failed private owner/type/mode/link checks")
    return True


def read_reconciliation_target_readonly(
    home: str | Path,
    run_id: str,
) -> dict[str, object]:
    """Read one eligible publisher run without creating locks, sidecars or migrations."""
    if not isinstance(run_id, str) or not _RUN_RE.fullmatch(run_id):
        raise GrantLedgerError("reconciliation run ID is invalid")

    home_path = Path(home).expanduser()
    if not home_path.is_absolute():
        raise GrantLedgerError("HOME path must be absolute")
    uid = os.getuid()
    _private_directory(home_path, uid=uid)
    current = home_path
    for part in (".local", "state", "termoose", "tab"):
        current = current / part
        _private_directory(current, uid=uid)

    path = current / "run-grants.sqlite3"
    if not _private_regular_file(path, uid=uid):
        raise GrantLedgerError("grant ledger does not exist")
    wal = Path(str(path) + "-wal")
    shm = Path(str(path) + "-shm")
    wal_exists = _private_regular_file(wal, uid=uid)
    shm_exists = _private_regular_file(shm, uid=uid)
    # SQLite cannot safely open a read-only WAL database if it would need to
    # create the shared-memory index. Never let the read-only path create it.
    if wal_exists and not shm_exists:
        raise GrantLedgerError("WAL ledger is unavailable for side-effect-free read-only access")

    uri = path.as_uri() + "?mode=ro"
    db: sqlite3.Connection | None = None
    try:
        db = sqlite3.connect(uri, uri=True, timeout=3.0, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA busy_timeout=3000")
        if db.execute("PRAGMA query_only").fetchone()[0] != 1:
            raise GrantLedgerError("SQLite query-only mode could not be enabled")
        db.execute("BEGIN")
        metadata = db.execute(
            "SELECT value FROM metadata WHERE key='schema_version'"
        ).fetchone()
        if metadata is None or metadata["value"] not in {"2", "3"}:
            raise GrantLedgerError("grant ledger schema version is unsupported")
        schema_version = metadata["value"]
        required = {
            "grants": {"grant_id", "identity_json", "session_id", "status"},
            "runs": {"run_id", "grant_id", "status"},
            "stages": {"run_id", "operation_id", "status", "result_digest"},
        }
        for table, expected_columns in required.items():
            columns = {
                row["name"] for row in db.execute(f"PRAGMA table_info({table})").fetchall()
            }
            if not expected_columns.issubset(columns):
                raise GrantLedgerError("grant ledger schema is incomplete")
        if schema_version == "3":
            tables = {
                row["name"]
                for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            if "receipt_reconciliations" not in tables:
                raise GrantLedgerError("grant ledger v3 reconciliation journal is missing")

        rows = db.execute(
            """SELECT runs.status AS run_status,grants.status AS grant_status,
                      grants.identity_json,stages.operation_id,
                      stages.status AS stage_status,stages.result_digest
               FROM runs JOIN grants USING(grant_id)
               JOIN stages USING(run_id) WHERE runs.run_id=?""",
            (run_id,),
        ).fetchall()
        if len(rows) != 1:
            raise GrantLedgerError("run is missing or does not have exactly one stage")
        row = rows[0]
        if (
            row["run_status"] != "in_doubt"
            or row["grant_status"] != "consumed"
            or row["stage_status"] != "in_doubt"
            or row["operation_id"] != "tab.pr.publish_receipt.v1"
            or not isinstance(row["result_digest"], str)
            or not _DIGEST_RE.fullmatch(row["result_digest"])
        ):
            raise GrantLedgerError("run is not eligible for receipt reconciliation")
        try:
            identity = json.loads(row["identity_json"])
        except (TypeError, ValueError):
            raise GrantLedgerError("stored run identity is invalid") from None
        if (
            not isinstance(identity, dict)
            or identity.get("operation_ids") != ["tab.pr.publish_receipt.v1"]
            or identity.get("repository") != _REPOSITORY
            or identity.get("repository_id") != _REPOSITORY_ID
            or type(identity.get("pull_request_number")) is not int
            or identity["pull_request_number"] < 1
            or not isinstance(identity.get("request_id"), str)
            or not _RUN_RE.fullmatch(identity["request_id"])
            or any(
                not isinstance(identity.get(key), str) or not _SHA_RE.fullmatch(identity[key])
                for key in ("base_sha", "head_sha")
            )
            or any(
                not isinstance(identity.get(key), str) or not identity[key] or len(identity[key]) > 255
                for key in ("base_ref", "head_ref")
            )
            or not isinstance(identity.get("request_digest"), str)
            or not _DIGEST_RE.fullmatch(identity["request_digest"])
        ):
            raise GrantLedgerError("stored run identity is invalid")
        return {
            "run_id": run_id,
            "run_status": row["run_status"],
            "grant_status": row["grant_status"],
            "stage_status": row["stage_status"],
            "operation_id": row["operation_id"],
            "schema_version": schema_version,
            "identity": {
                key: identity[key]
                for key in (
                    "request_id", "repository", "repository_id",
                    "pull_request_number", "base_ref", "base_sha",
                    "head_ref", "head_sha", "request_digest",
                )
            },
        }
    except GrantLedgerError:
        raise
    except (sqlite3.Error, OSError, ValueError):
        raise GrantLedgerError("grant ledger could not be read without mutation") from None
    finally:
        if db is not None:
            try:
                if db.in_transaction:
                    db.execute("ROLLBACK")
            finally:
                db.close()
