"""Persistent local one-use grant ledger for TAB PR-cluster runs.

A trusted local caller may issue a grant only after explicit operator
confirmation. One SQLite transaction consumes the grant and creates one
ordered run claim before workspace materialization. Stage outcomes are
monotonic. A new session must call recover_abandoned_runs() under the
exclusive HOME lease; unfinished prior runs become IN_DOUBT and are never
resumed or replayed. This module is not a dispatcher.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import time
import uuid
from typing import Any, Callable, Iterator

from .pr_cluster_operations import validate_grantable_operations
from .pr_cluster_lock import PrClusterLockLease
from .pr_cluster_receipt_readback import ReceiptReadbackResult

_BOOT_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_TERMINAL = {"succeeded", "failed", "blocked", "in_doubt"}
_MAX_TTL = 604800


class GrantLedgerError(RuntimeError):
    """A grant or durable run-ledger operation failed closed."""


@dataclass(frozen=True, slots=True)
class GrantPolicy:
    version: str
    digest: str
    default_ttl_seconds: int = 1200
    max_ttl_seconds: int = 7200

    def validate(self) -> None:
        if not isinstance(self.version, str) or not self.version or len(self.version) > 128:
            raise GrantLedgerError("grant policy version is invalid")
        if not isinstance(self.digest, str) or not _SHA256_RE.fullmatch(self.digest):
            raise GrantLedgerError("grant policy digest is invalid")
        if type(self.default_ttl_seconds) is not int or not 1 <= self.default_ttl_seconds <= _MAX_TTL:
            raise GrantLedgerError("grant policy default TTL is invalid")
        if type(self.max_ttl_seconds) is not int or not 1 <= self.max_ttl_seconds <= _MAX_TTL:
            raise GrantLedgerError("grant policy maximum TTL is invalid")
        if self.default_ttl_seconds != 1200:
            raise GrantLedgerError("grant policy default TTL must remain the approved 1200 seconds")
        if self.default_ttl_seconds > self.max_ttl_seconds:
            raise GrantLedgerError("grant policy default TTL exceeds its maximum")


@dataclass(frozen=True, slots=True)
class RunIdentity:
    request_id: str
    repository: str
    repository_id: int
    pull_request_number: int
    base_ref: str
    base_sha: str
    head_ref: str
    head_sha: str
    operation_ids: tuple[str, ...]
    request_digest: str
    component_digest: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id, "repository": self.repository,
            "repository_id": self.repository_id, "pull_request_number": self.pull_request_number,
            "base_ref": self.base_ref, "base_sha": self.base_sha,
            "head_ref": self.head_ref, "head_sha": self.head_sha,
            "operation_ids": list(self.operation_ids),
            "request_digest": self.request_digest, "component_digest": self.component_digest,
        }

    def validate(self) -> None:
        if not isinstance(self.request_id, str) or not self.request_id or len(self.request_id) > 128:
            raise GrantLedgerError("request identity is invalid")
        if not isinstance(self.repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}", self.repository):
            raise GrantLedgerError("repository identity is invalid")
        if type(self.repository_id) is not int or self.repository_id < 1:
            raise GrantLedgerError("repository ID is invalid")
        if type(self.pull_request_number) is not int or self.pull_request_number < 1:
            raise GrantLedgerError("pull request number is invalid")
        if any(not isinstance(x, str) or not x or len(x) > 255 for x in (self.base_ref, self.head_ref)):
            raise GrantLedgerError("pinned ref is invalid")
        if any(not isinstance(x, str) or not re.fullmatch(r"[0-9a-f]{40}", x) for x in (self.base_sha, self.head_sha)):
            raise GrantLedgerError("pinned SHA is invalid")
        if not self.operation_ids or any(not isinstance(x, str) or not x for x in self.operation_ids):
            raise GrantLedgerError("operation list is invalid")
        if len(set(self.operation_ids)) != len(self.operation_ids):
            raise GrantLedgerError("operation list contains duplicates")
        try:
            validate_grantable_operations(self.operation_ids)
        except Exception:
            raise GrantLedgerError("operation list is not registered locally") from None
        if (not isinstance(self.request_digest, str) or not _SHA256_RE.fullmatch(self.request_digest)
                or not isinstance(self.component_digest, str) or not _SHA256_RE.fullmatch(self.component_digest)):
            raise GrantLedgerError("request or component digest is invalid")


def identity_from_request(request: dict[str, Any], *, component_digest: str) -> RunIdentity:
    """Bind the grant to the complete canonical request and pinned PR identity."""
    if not isinstance(request, dict) or not isinstance(request.get("operation_ids"), list):
        raise GrantLedgerError("request and operation list must be objects and an array")
    try:
        raw = json.dumps(request, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
        pull = request["pull_request"]
        base, head = pull["base"], pull["head"]
        identity = RunIdentity(
            request_id=request["request_id"], repository=request["repository"],
            repository_id=request["repository_id"], pull_request_number=pull["number"],
            base_ref=base["ref"], base_sha=base["sha"], head_ref=head["ref"], head_sha=head["sha"],
            operation_ids=tuple(request["operation_ids"]),
            request_digest=hashlib.sha256(raw).hexdigest(), component_digest=component_digest,
        )
    except (KeyError, TypeError, ValueError, UnicodeError):
        raise GrantLedgerError("request identity is incomplete or invalid") from None
    identity.validate()
    return identity


def preview_grant(
    request: dict[str, Any],
    *,
    policy: GrantPolicy,
    component_digest: str,
    requested_ttl_seconds: int | None = None,
    artifact_digest: str | None = None,
    fetch_auth_mode: str = "token",
    report_persistence: str = "private",
) -> dict[str, Any]:
    """Build the exact non-secret summary a local operator must review."""
    policy.validate()
    if artifact_digest is not None and (
        not isinstance(artifact_digest, str) or not _SHA256_RE.fullmatch(artifact_digest)
    ):
        raise GrantLedgerError("authorization artifact digest is invalid")
    if fetch_auth_mode not in {"token", "anonymous"}:
        raise GrantLedgerError("fetch authentication mode is invalid")
    if (not isinstance(report_persistence, str)
            or report_persistence not in {"private", "disabled"}):
        raise GrantLedgerError("report persistence selection is invalid")
    identity = identity_from_request(request, component_digest=component_digest)
    if fetch_auth_mode == "anonymous" and "tab.pr.prepare_audit.v1" not in identity.operation_ids:
        raise GrantLedgerError("anonymous fetch mode is available only for the prepare/audit cluster")
    if identity.operation_ids == ("tab.pr.publish_receipt.v1",) and artifact_digest is None:
        raise GrantLedgerError("receipt publisher grant requires an exact artifact digest")
    ttl = policy.default_ttl_seconds if requested_ttl_seconds is None else requested_ttl_seconds
    if type(ttl) is not int or not 1 <= ttl <= policy.max_ttl_seconds:
        raise GrantLedgerError("requested TTL is outside the trusted local policy")

    def selected_effects(spec: Any) -> list[str]:
        effects = list(spec.effects)
        if report_persistence == "disabled":
            effects = [
                item.replace(
                    "full synthetic self-test including private report-store round-trip",
                    "audit-only synthetic self-test without report-store access",
                ).replace(
                    "full private report-store self-test",
                    "audit-only self-test without report-store access",
                )
                for item in effects
            ]
            if spec.operation_id == "tab.pr.audit_trusted.v1":
                effects = [
                    item for item in effects
                    if not item.startswith("Persist the redacted full audit report")
                ]
                effects.append(
                    "Keep the redacted audit report in memory only for validation; do not persist it. "
                    "Expose no report ID and declare report_persistence=disabled."
                )
        if fetch_auth_mode == "anonymous" and spec.operation_id == "tab.pr.prepare_audit.v1":
            effects = [
                "Already completed before confirmation: anonymous GitHub GET of the pinned PR/commit and bounded recursive tree snapshot.",
                "Already completed before confirmation: trusted auditor doctor and selected synthetic self-test; temporary fixtures are removed.",
                "After local confirmation and durable claim: anonymous HTTPS Git fetch of the public, locally allowlisted repository; no credential is read or supplied and no authenticated fallback is attempted.",
                "After local confirmation and durable claim: create bounded private local workspace data.",
            ]
        return effects

    def selected_preconditions(spec: Any) -> list[str]:
        preconditions = list(spec.preconditions)
        if report_persistence == "disabled":
            preconditions = [
                item.replace(
                    "full private report-store self-test",
                    "audit-only self-test without report-store access",
                ).replace(
                    "full synthetic report-store self-test",
                    "audit-only synthetic self-test",
                )
                for item in preconditions
            ]
            if spec.operation_id == "tab.pr.audit_trusted.v1":
                preconditions = [
                    item for item in preconditions
                    if not item.startswith("The result and private report-store file")
                ]
                preconditions.append(
                    "No report-store read or write is permitted; the local result must state report_persistence=disabled."
                )
        if fetch_auth_mode == "anonymous" and spec.operation_id == "tab.pr.prepare_audit.v1":
            preconditions.append(
                "The allowlisted repository must remain publicly fetchable; anonymous mode never falls back to credentials."
            )
        return preconditions

    displayed_report_persistence = (
        "not_applicable"
        if identity.operation_ids == ("tab.pr.publish_receipt.v1",)
        else report_persistence
    )
    summary = {
        "request_id": identity.request_id,
        "repository": identity.repository,
        "repository_id": identity.repository_id,
        "pull_request_number": identity.pull_request_number,
        "base_ref": identity.base_ref,
        "base_sha": identity.base_sha,
        "head_ref": identity.head_ref,
        "head_sha": identity.head_sha,
        "operation_ids": list(identity.operation_ids),
        "operations": [
            {
                "operation_id": spec.operation_id,
                "description": (
                    "Run the trusted read-only auditor on an already prepared workspace without persisting its full report."
                    if report_persistence == "disabled"
                    and spec.operation_id == "tab.pr.audit_trusted.v1"
                    else spec.description
                ),
                "risk_class": (
                    "local_read_with_home_lock"
                    if report_persistence == "disabled"
                    and spec.operation_id == "tab.pr.audit_trusted.v1"
                    else spec.risk_class
                ),
                "effect_class": (
                    "local_read_with_home_lock_no_report_write"
                    if report_persistence == "disabled"
                    and spec.operation_id == "tab.pr.audit_trusted.v1"
                    else spec.effect_class
                ),
                "effects": selected_effects(spec),
                "preconditions": selected_preconditions(spec),
                "credentials_involved": (
                    [] if fetch_auth_mode == "anonymous" and spec.operation_id == "tab.pr.prepare_audit.v1"
                    else list(spec.credentials_involved)
                ),
                "grant_eligible": spec.grant_eligible,
                "dispatch_enabled": spec.dispatch_enabled,
            }
            for spec in validate_grantable_operations(identity.operation_ids)
        ],
        "request_digest": identity.request_digest,
        "component_digest": identity.component_digest,
        "report_persistence": displayed_report_persistence,
        "artifact_digest": artifact_digest,
        **({"fetch_auth_mode": "anonymous"} if fetch_auth_mode == "anonymous" else {}),
        "policy_version": policy.version,
        "policy_digest": policy.digest,
        "requested_ttl_seconds": requested_ttl_seconds,
        "effective_ttl_seconds": ttl,
        "max_ttl_seconds": policy.max_ttl_seconds,
    }
    canonical = json.dumps(summary, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return {**summary, "summary_digest": hashlib.sha256(canonical).hexdigest()}


def _boottime_ns() -> int:
    clock_id = getattr(time, "CLOCK_BOOTTIME", None)
    if clock_id is None:
        raise GrantLedgerError("CLOCK_BOOTTIME is unavailable")
    try:
        value = time.clock_gettime_ns(clock_id)
    except (OSError, ValueError, AttributeError):
        raise GrantLedgerError("CLOCK_BOOTTIME could not be read") from None
    if type(value) is not int or value < 0:
        raise GrantLedgerError("CLOCK_BOOTTIME returned an invalid value")
    return value


def _boot_id() -> str:
    try:
        value = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        raise GrantLedgerError("kernel boot identity is unavailable") from None
    if not _BOOT_RE.fullmatch(value):
        raise GrantLedgerError("kernel boot identity is invalid")
    return value


def _private_dir(path: Path, *, uid: int, create: bool) -> None:
    if create:
        try:
            path.mkdir(mode=0o700)
        except FileExistsError:
            pass
        except OSError:
            raise GrantLedgerError("private grant-ledger directory could not be created") from None
    try:
        info = path.lstat()
    except OSError:
        raise GrantLedgerError("private grant-ledger directory is unavailable") from None
    if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_uid != uid or info.st_mode & 0o077:
        raise GrantLedgerError("private grant-ledger directory failed owner/type/mode checks")


class RunGrantLedger:
    """SQLite WAL ledger; every mutation is bound to the active HOME lease/session."""

    def __init__(
        self, home: str | Path, *,
        clock_ns: Callable[[], int] = _boottime_ns,
        boot_id_reader: Callable[[], str] = _boot_id,
        busy_timeout_ms: int = 3000,
    ) -> None:
        self.home = Path(home).expanduser()
        if not self.home.is_absolute() or type(busy_timeout_ms) is not int or not 1 <= busy_timeout_ms <= 30000:
            raise GrantLedgerError("ledger HOME or busy timeout is invalid")
        self.clock_ns, self.boot_id_reader = clock_ns, boot_id_reader
        self.busy_timeout_ms = busy_timeout_ms
        self.directory = self.home / ".local" / "state" / "termoose" / "tab"
        self.path = self.directory / "run-grants.sqlite3"
        self._active_session_id: str | None = None
        self._recovered_session_id: str | None = None

    def initialize(self, *, lock_lease: PrClusterLockLease) -> None:
        """Create or migrate the ledger only inside the current HOME session."""
        self._assert_lease(lock_lease)
        self._prepare_directory()
        self._initialize(lock_lease=lock_lease)
        self._active_session_id = lock_lease.session_id
        self._recovered_session_id = None

    def _assert_lease(self, lock_lease: PrClusterLockLease) -> None:
        if not isinstance(lock_lease, PrClusterLockLease):
            raise GrantLedgerError("active HOME session lease is required")
        try:
            lock_lease.assert_active(self.home)
        except Exception:
            raise GrantLedgerError("active HOME session lease is invalid") from None

    def _assert_initialized_session(self, lock_lease: PrClusterLockLease) -> None:
        self._assert_lease(lock_lease)
        if self._active_session_id is None or self._active_session_id != lock_lease.session_id:
            raise GrantLedgerError("ledger is not initialized for this HOME session")

    def _assert_session(self, lock_lease: PrClusterLockLease) -> None:
        self._assert_initialized_session(lock_lease)
        if self._recovered_session_id != lock_lease.session_id:
            raise GrantLedgerError("ledger recovery is required before grant operations")

    def _prepare_directory(self) -> None:
        try:
            info = self.home.lstat()
        except OSError:
            raise GrantLedgerError("HOME is unavailable") from None
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise GrantLedgerError("HOME failed private owner/type/mode checks")
        current = self.home
        for part in (".local", "state", "termoose", "tab"):
            current = current / part
            _private_dir(current, uid=os.getuid(), create=True)
        nofollow = getattr(os, "O_NOFOLLOW", None)
        if nofollow is None:
            raise GrantLedgerError("O_NOFOLLOW is unavailable for ledger creation")
        try:
            fd = os.open(
                self.path,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY | nofollow,
                0o600,
            )
        except FileExistsError:
            pass
        except OSError:
            raise GrantLedgerError("private grant ledger file could not be created") from None
        else:
            os.close(fd)
        try:
            info = self.path.lstat()
        except FileNotFoundError:
            return
        except OSError:
            raise GrantLedgerError("grant ledger file could not be inspected") from None
        if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1 or info.st_mode & 0o077:
            raise GrantLedgerError("grant ledger file failed owner/type/mode/link checks")

    def _secure_files(self) -> None:
        for path in (self.path, Path(str(self.path) + "-wal"), Path(str(self.path) + "-shm")):
            try:
                info = path.lstat()
            except FileNotFoundError:
                continue
            except OSError:
                raise GrantLedgerError("SQLite ledger sidecar could not be inspected") from None
            if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
                raise GrantLedgerError("SQLite ledger file failed owner/type/link checks")
            try:
                os.chmod(path, 0o600)
            except OSError:
                raise GrantLedgerError("SQLite ledger file permissions could not be secured") from None
            if path.lstat().st_mode & 0o077:
                raise GrantLedgerError("SQLite ledger file is not private")

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        db: sqlite3.Connection | None = None
        try:
            db = sqlite3.connect(self.path, timeout=self.busy_timeout_ms / 1000, isolation_level=None)
            db.row_factory = sqlite3.Row
            db.execute(f"PRAGMA busy_timeout={self.busy_timeout_ms}")
            db.execute("PRAGMA foreign_keys=ON")
            if str(db.execute("PRAGMA journal_mode=WAL").fetchone()[0]).lower() != "wal":
                raise GrantLedgerError("SQLite WAL mode is unavailable")
            db.execute("PRAGMA synchronous=FULL")
            if db.execute("PRAGMA synchronous").fetchone()[0] != 2:
                raise GrantLedgerError("SQLite FULL synchronous mode is unavailable")
            self._secure_files()
        except Exception as exc:
            if db is not None:
                db.close()
            if isinstance(exc, GrantLedgerError):
                raise
            if isinstance(exc, (sqlite3.Error, OSError)):
                raise GrantLedgerError("SQLite grant ledger could not be opened safely") from None
            raise
        try:
            yield db
            self._secure_files()
        finally:
            db.close()

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        with self._db() as db:
            try:
                db.execute("BEGIN IMMEDIATE")
                yield db
                db.execute("COMMIT")
            except Exception:
                try:
                    db.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise

    def _initialize(self, *, lock_lease: PrClusterLockLease) -> None:
        self._assert_lease(lock_lease)
        with self._tx() as db:
            db.execute("CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
            db.execute("""
                CREATE TABLE IF NOT EXISTS grants(
                    grant_id TEXT PRIMARY KEY, identity_json TEXT NOT NULL,
                    policy_version TEXT NOT NULL, policy_digest TEXT NOT NULL,
                    ttl_seconds INTEGER NOT NULL CHECK(ttl_seconds>0),
                    boot_id TEXT NOT NULL, issued_ns INTEGER NOT NULL CHECK(issued_ns>=0),
                    confirmation_digest TEXT NOT NULL, session_id TEXT,
                    status TEXT NOT NULL CHECK(status IN ('available','claimed','expired','consumed','revoked'))
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS runs(
                    run_id TEXT PRIMARY KEY, grant_id TEXT NOT NULL UNIQUE REFERENCES grants(grant_id),
                    status TEXT NOT NULL CHECK(status IN ('claimed','completed','failed','blocked','in_doubt')),
                    boot_id TEXT NOT NULL, created_ns INTEGER NOT NULL, updated_ns INTEGER NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS stages(
                    run_id TEXT NOT NULL REFERENCES runs(run_id), operation_id TEXT NOT NULL,
                    ordinal INTEGER NOT NULL, status TEXT NOT NULL
                    CHECK(status IN ('pending','succeeded','failed','blocked','in_doubt')),
                    result_digest TEXT, updated_ns INTEGER NOT NULL,
                    PRIMARY KEY(run_id,operation_id), UNIQUE(run_id,ordinal)
                )
            """)
            row = db.execute("SELECT value FROM metadata WHERE key='schema_version'").fetchone()
            columns = {x["name"] for x in db.execute("PRAGMA table_info(grants)").fetchall()}
            if row is None:
                if "session_id" not in columns:
                    raise GrantLedgerError("unversioned grant ledger schema is ambiguous")
                db.execute("INSERT INTO metadata(key,value) VALUES('schema_version','2')")
            elif row["value"] == "1":
                if "session_id" not in columns:
                    db.execute("ALTER TABLE grants ADD COLUMN session_id TEXT")
                now = self.clock_ns()
                if type(now) is not int or now < 0:
                    raise GrantLedgerError("CLOCK_BOOTTIME is invalid during ledger migration")
                db.execute("UPDATE grants SET status='expired' WHERE status='available'")
                db.execute("UPDATE stages SET status='in_doubt',updated_ns=? WHERE status='pending' AND run_id IN (SELECT run_id FROM runs WHERE status='claimed')", (now,))
                db.execute("UPDATE runs SET status='in_doubt',updated_ns=? WHERE status='claimed'", (now,))
                db.execute("UPDATE grants SET status='consumed' WHERE status='claimed'")
                db.execute("UPDATE metadata SET value='2' WHERE key='schema_version'")
            elif row["value"] not in {"2", "3"} or "session_id" not in columns:
                raise GrantLedgerError("grant ledger schema version is unsupported or incomplete")

            # Schema v3 adds an append-only journal; terminal run/stage states stay untouched.
            db.execute("""
                CREATE TABLE IF NOT EXISTS receipt_reconciliations(
                    reconciliation_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(run_id),
                    receipt_id TEXT NOT NULL,
                    receipt_digest TEXT NOT NULL,
                    request_id TEXT NOT NULL,
                    repository TEXT NOT NULL,
                    repository_id INTEGER NOT NULL CHECK(repository_id>0),
                    pull_request_number INTEGER NOT NULL CHECK(pull_request_number>0),
                    base_sha TEXT NOT NULL,
                    head_sha TEXT NOT NULL,
                    original_stage_result_digest TEXT NOT NULL,
                    ledger_request_digest TEXT NOT NULL,
                    request_digest_verified INTEGER NOT NULL CHECK(request_digest_verified IN (0,1)),
                    provenance TEXT NOT NULL CHECK(provenance='self-reported'),
                    readback_status TEXT NOT NULL CHECK(readback_status='found'),
                    pages_scanned INTEGER NOT NULL CHECK(pages_scanned BETWEEN 1 AND 5),
                    comments_scanned INTEGER NOT NULL CHECK(comments_scanned BETWEEN 0 AND 500),
                    response_bytes INTEGER NOT NULL CHECK(response_bytes BETWEEN 0 AND 5242880),
                    boot_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    observed_ns INTEGER NOT NULL CHECK(observed_ns>=0),
                    UNIQUE(run_id,receipt_id)
                )
            """)
            db.execute("""
                CREATE TRIGGER IF NOT EXISTS receipt_reconciliations_no_update
                BEFORE UPDATE ON receipt_reconciliations
                BEGIN SELECT RAISE(ABORT,'receipt reconciliation journal is append-only'); END
            """)
            db.execute("""
                CREATE TRIGGER IF NOT EXISTS receipt_reconciliations_no_delete
                BEFORE DELETE ON receipt_reconciliations
                BEGIN SELECT RAISE(ABORT,'receipt reconciliation journal is append-only'); END
            """)
            expected_triggers = {
                "receipt_reconciliations_no_update": """
                    CREATE TRIGGER receipt_reconciliations_no_update
                    BEFORE UPDATE ON receipt_reconciliations
                    BEGIN SELECT RAISE(ABORT,'receipt reconciliation journal is append-only'); END
                """,
                "receipt_reconciliations_no_delete": """
                    CREATE TRIGGER receipt_reconciliations_no_delete
                    BEFORE DELETE ON receipt_reconciliations
                    BEGIN SELECT RAISE(ABORT,'receipt reconciliation journal is append-only'); END
                """,
            }
            for trigger_name, expected_sql in expected_triggers.items():
                row = db.execute(
                    "SELECT sql FROM sqlite_master WHERE type='trigger' AND name=?",
                    (trigger_name,),
                ).fetchone()
                expected = " ".join(expected_sql.split()).casefold()
                actual = " ".join(str(row["sql"]).split()).casefold() if row is not None else ""
                if actual != expected:
                    raise GrantLedgerError("receipt reconciliation append-only trigger is missing or altered")
            reconciliation_columns = {
                x["name"] for x in db.execute("PRAGMA table_info(receipt_reconciliations)").fetchall()
            }
            required_reconciliation_columns = {
                "reconciliation_id", "run_id", "receipt_id", "receipt_digest",
                "request_id", "repository", "repository_id", "pull_request_number",
                "base_sha", "head_sha", "original_stage_result_digest",
                "ledger_request_digest", "request_digest_verified", "provenance",
                "readback_status", "pages_scanned", "comments_scanned",
                "response_bytes", "boot_id", "session_id", "observed_ns",
            }
            if reconciliation_columns != required_reconciliation_columns:
                raise GrantLedgerError("receipt reconciliation journal schema is unsupported or incomplete")
            db.execute("UPDATE metadata SET value='3' WHERE key='schema_version'")

    def recover_abandoned_runs(self, *, lock_lease: PrClusterLockLease) -> None:
        """Recover only while holding the exclusive HOME lease for a new session.

        Every unfinished claim from a previous session is made IN_DOUBT,
        including same-boot process restarts. The caller must not create a
        second ledger session while another run owns the HOME lease.
        """
        if not isinstance(lock_lease, PrClusterLockLease):
            raise GrantLedgerError("exclusive HOME lock lease is required for recovery")
        self._assert_initialized_session(lock_lease)
        boot, now = self.boot_id_reader(), self.clock_ns()
        if not isinstance(boot, str) or not _BOOT_RE.fullmatch(boot) or type(now) is not int or now < 0:
            raise GrantLedgerError("boot identity or CLOCK_BOOTTIME is invalid")
        with self._tx() as db:
            db.execute("UPDATE grants SET status='expired' WHERE status='available' AND (session_id IS NULL OR session_id<>? OR boot_id<>?)", (lock_lease.session_id, boot))
            active = db.execute("SELECT runs.run_id,runs.grant_id FROM runs JOIN grants USING(grant_id) WHERE runs.status='claimed' AND (grants.session_id IS NULL OR grants.session_id<>? OR runs.boot_id<>?)", (lock_lease.session_id, boot)).fetchall()
            for run in active:
                db.execute("UPDATE stages SET status='in_doubt',updated_ns=? WHERE run_id=? AND status='pending'", (now, run["run_id"]))
                db.execute("UPDATE runs SET status='in_doubt',updated_ns=? WHERE run_id=?", (now, run["run_id"]))
                db.execute("UPDATE grants SET status='consumed' WHERE grant_id=?", (run["grant_id"],))
        self._recovered_session_id = lock_lease.session_id

    def issue_grant(
        self, request: dict[str, Any], *, policy: GrantPolicy, component_digest: str,
        requested_ttl_seconds: int | None = None,
        artifact_digest: str | None = None,
        fetch_auth_mode: str = "token",
        report_persistence: str = "private",
        confirmed: bool = False,
        confirmation_digest: str | None = None,
        lock_lease: PrClusterLockLease,
    ) -> str:
        """Persist a grant only when confirmation binds the exact preview summary."""
        self._assert_session(lock_lease)
        preview = preview_grant(
            request, policy=policy, component_digest=component_digest,
            requested_ttl_seconds=requested_ttl_seconds,
            artifact_digest=artifact_digest,
            fetch_auth_mode=fetch_auth_mode,
            report_persistence=report_persistence,
        )
        if confirmed is not True or confirmation_digest != preview["summary_digest"]:
            raise GrantLedgerError("explicit confirmation of the current grant summary is required")
        identity = identity_from_request(request, component_digest=component_digest)
        ttl = preview["effective_ttl_seconds"]
        boot, now = self.boot_id_reader(), self.clock_ns()
        if not isinstance(boot, str) or not _BOOT_RE.fullmatch(boot) or type(now) is not int or now < 0:
            raise GrantLedgerError("boot identity or CLOCK_BOOTTIME is invalid")
        grant_id = str(uuid.uuid4())
        with self._tx() as db:
            db.execute(
                "INSERT INTO grants(grant_id,identity_json,policy_version,policy_digest,ttl_seconds,boot_id,issued_ns,confirmation_digest,session_id,status) VALUES(?,?,?,?,?,?,?,?,?,'available')",
                (grant_id, json.dumps(identity.as_dict(), sort_keys=True, separators=(",", ":")),
                 policy.version, policy.digest, ttl, boot, now, preview["summary_digest"], lock_lease.session_id),
            )
        return grant_id

    def claim_run(
        self, grant_id: str, request: dict[str, Any], *,
        policy: GrantPolicy, component_digest: str,
        lock_lease: PrClusterLockLease,
    ) -> str:
        """Consume one grant and atomically create its ordered run/stage records."""
        self._assert_session(lock_lease)
        policy.validate()
        identity = identity_from_request(request, component_digest=component_digest)
        boot, now = self.boot_id_reader(), self.clock_ns()
        if not isinstance(boot, str) or not _BOOT_RE.fullmatch(boot) or type(now) is not int or now < 0:
            raise GrantLedgerError("boot identity or CLOCK_BOOTTIME is invalid")
        expired: str | None = None
        run_id: str | None = None
        with self._tx() as db:
            grant = db.execute("SELECT * FROM grants WHERE grant_id=?", (grant_id,)).fetchone()
            if grant is None or grant["status"] != "available":
                raise GrantLedgerError("grant is missing, expired, revoked or already consumed")
            if grant["session_id"] != lock_lease.session_id:
                db.execute("UPDATE grants SET status='expired' WHERE grant_id=?", (grant_id,))
                expired = "grant belongs to a different local session"
            elif grant["boot_id"] != boot:
                db.execute("UPDATE grants SET status='expired' WHERE grant_id=?", (grant_id,))
                expired = "grant belongs to a different device boot"
            elif now < grant["issued_ns"]:
                raise GrantLedgerError("CLOCK_BOOTTIME moved backwards")
            elif now - grant["issued_ns"] >= grant["ttl_seconds"] * 1_000_000_000:
                db.execute("UPDATE grants SET status='expired' WHERE grant_id=?", (grant_id,))
                expired = "grant TTL has expired"
            elif (json.loads(grant["identity_json"]) != identity.as_dict()
                  or grant["policy_version"] != policy.version or grant["policy_digest"] != policy.digest):
                raise GrantLedgerError("grant identity, policy or trusted components changed")
            else:
                run_id = str(uuid.uuid4())
                db.execute(
                    "INSERT INTO runs VALUES(?,?,'claimed',?,?,?)",
                    (run_id, grant_id, boot, now, now),
                )
                for ordinal, operation_id in enumerate(identity.operation_ids):
                    db.execute(
                        "INSERT INTO stages VALUES(?,?,?,'pending',NULL,?)",
                        (run_id, operation_id, ordinal, now),
                    )
                db.execute("UPDATE grants SET status='claimed' WHERE grant_id=?", (grant_id,))
        if expired:
            raise GrantLedgerError(expired)
        if run_id is None:
            raise GrantLedgerError("grant claim failed")
        return run_id

    def record_stage_outcome(
        self, run_id: str, operation_id: str, status: str, *,
        result_digest: str | None = None, lock_lease: PrClusterLockLease,
    ) -> str:
        """Record one stage once; return aggregate run status."""
        self._assert_session(lock_lease)
        if not isinstance(status, str) or status not in _TERMINAL or not isinstance(operation_id, str):
            raise GrantLedgerError("stage outcome is invalid")
        if result_digest is not None and (not isinstance(result_digest, str) or not _SHA256_RE.fullmatch(result_digest)):
            raise GrantLedgerError("stage result digest is invalid")
        now = self.clock_ns()
        if type(now) is not int or now < 0:
            raise GrantLedgerError("CLOCK_BOOTTIME is invalid")
        with self._tx() as db:
            run = db.execute(
                "SELECT runs.*,grants.session_id AS grant_session_id FROM runs JOIN grants USING(grant_id) WHERE run_id=?",
                (run_id,),
            ).fetchone()
            if run is None or run["status"] != "claimed":
                raise GrantLedgerError("run is missing or no longer accepts stage outcomes")
            if run["grant_session_id"] != lock_lease.session_id:
                raise GrantLedgerError("run belongs to a different local session")
            ordered_stages = db.execute(
                "SELECT operation_id,status FROM stages WHERE run_id=? ORDER BY ordinal",
                (run_id,),
            ).fetchall()
            stage_index = next(
                (index for index, item in enumerate(ordered_stages)
                 if item["operation_id"] == operation_id),
                None,
            )
            if stage_index is None or ordered_stages[stage_index]["status"] != "pending":
                raise GrantLedgerError("stage is unknown or already has an outcome")
            prior_statuses = [item["status"] for item in ordered_stages[:stage_index]]
            if any(previous == "pending" for previous in prior_statuses):
                raise GrantLedgerError("stage prerequisites have not completed in order")
            if any(previous != "succeeded" for previous in prior_statuses) and status != "blocked":
                raise GrantLedgerError("a later stage cannot proceed after a blocked or failed prerequisite")
            db.execute(
                "UPDATE stages SET status=?,result_digest=?,updated_ns=? WHERE run_id=? AND operation_id=?",
                (status, result_digest, now, run_id, operation_id),
            )
            if status == "in_doubt":
                db.execute("UPDATE stages SET status='in_doubt',updated_ns=? WHERE run_id=? AND status='pending'", (now, run_id))
            states = [x["status"] for x in db.execute("SELECT status FROM stages WHERE run_id=? ORDER BY ordinal", (run_id,))]
            if all(x in _TERMINAL for x in states):
                aggregate = ("in_doubt" if "in_doubt" in states else "blocked" if "blocked" in states
                             else "failed" if "failed" in states else "completed")
                db.execute("UPDATE runs SET status=?,updated_ns=? WHERE run_id=?", (aggregate, now, run_id))
                db.execute("UPDATE grants SET status='consumed' WHERE grant_id=?", (run["grant_id"],))
            else:
                aggregate = "claimed"
        return aggregate

    def get_reconciliation_target(self, run_id: str) -> dict[str, Any]:
        """Return the pinned identity and terminal state needed for local GET-only reconciliation."""
        if not isinstance(run_id, str) or not _BOOT_RE.fullmatch(run_id):
            raise GrantLedgerError("reconciliation run ID is invalid")
        with self._db() as db:
            rows = db.execute(
                """SELECT runs.status AS run_status,grants.status AS grant_status,
                          grants.identity_json,stages.operation_id,stages.status AS stage_status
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
            ):
                raise GrantLedgerError("run is not eligible for receipt reconciliation")
            try:
                identity = json.loads(row["identity_json"])
            except (TypeError, ValueError):
                raise GrantLedgerError("stored run identity is invalid") from None
            if identity.get("operation_ids") != ["tab.pr.publish_receipt.v1"]:
                raise GrantLedgerError("stored run operation identity is invalid")
            return {
                "run_id": run_id,
                "run_status": row["run_status"],
                "grant_status": row["grant_status"],
                "stage_status": row["stage_status"],
                "operation_id": row["operation_id"],
                "identity": {
                    key: identity[key] for key in (
                        "request_id", "repository", "repository_id",
                        "pull_request_number", "base_ref", "base_sha",
                        "head_ref", "head_sha", "request_digest",
                    )
                },
            }

    def record_receipt_reconciliation(
        self,
        run_id: str,
        *,
        receipt: dict[str, Any],
        readback: Any,
        receipt_validator: Any,
        lock_lease: PrClusterLockLease,
    ) -> dict[str, Any]:
        """Append validated GET-only evidence without changing the original IN_DOUBT run."""
        # Reconciliation only appends evidence for an already terminal run.
        # It must not require global session recovery, which could expire unrelated grants.
        self._assert_initialized_session(lock_lease)
        if not isinstance(run_id, str) or not _BOOT_RE.fullmatch(run_id):
            raise GrantLedgerError("reconciliation run ID is invalid")
        if not isinstance(receipt, dict):
            raise GrantLedgerError("reconciled receipt is invalid")
        validate_receipt = getattr(receipt_validator, "validate", None)
        if not callable(validate_receipt):
            raise GrantLedgerError("receipt JSON Schema validator is required")
        try:
            validate_receipt(receipt)
        except Exception:
            raise GrantLedgerError("reconciled receipt does not match its JSON Schema") from None
        if (
            not isinstance(readback, ReceiptReadbackResult)
            or readback.schema != "TAB-pr-receipt-readback-v1"
            or readback.status != "found"
            or readback.operation_id != "tab.pr.reconcile_receipt.v1"
            or readback.provenance != "self-reported"
            or readback.receipt != receipt
        ):
            raise GrantLedgerError("only the exact found self-reported readback result can be recorded")
        pages = getattr(readback, "pages_scanned", None)
        comments = getattr(readback, "comments_scanned", None)
        response_bytes = getattr(readback, "response_bytes", None)
        if (
            type(pages) is not int or not 1 <= pages <= 5
            or type(comments) is not int or not 0 <= comments <= 500
            or type(response_bytes) is not int or not 0 <= response_bytes <= 5 * 1024 * 1024
        ):
            raise GrantLedgerError("readback observation bounds are invalid")
        try:
            canonical = json.dumps(
                receipt, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False, allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError, UnicodeError):
            raise GrantLedgerError("reconciled receipt cannot be canonicalized") from None
        receipt_digest = hashlib.sha256(canonical).hexdigest()
        receipt_id = receipt.get("receipt_id")
        request_id = receipt.get("request_id")
        if (
            receipt.get("contract") != "tab.pr-cluster-receipt"
            or receipt.get("contract_version") != "1.0"
            or receipt.get("status") != "completed"
            or not isinstance(receipt.get("reported_at"), str)
            or not isinstance(receipt_id, str) or not _BOOT_RE.fullmatch(receipt_id)
            or not isinstance(request_id, str) or not _BOOT_RE.fullmatch(request_id)
            or receipt.get("provenance") != "self-reported"
        ):
            raise GrantLedgerError("reconciled receipt identifiers or provenance are invalid")
        pull = receipt.get("pull_request")
        outcomes = receipt.get("outcomes")
        if not isinstance(pull, dict) or not isinstance(outcomes, dict):
            raise GrantLedgerError("reconciled receipt identity or outcomes are invalid")
        if set(outcomes) != {"tab.pr.prepare_audit.v1", "tab.pr.audit_trusted.v1"}:
            raise GrantLedgerError("reconciled receipt outcomes do not match the V1-A audit")
        if any(not isinstance(item, dict) or item.get("status") != "succeeded" for item in outcomes.values()):
            raise GrantLedgerError("reconciled receipt contains an unsuccessful V1-A stage")
        audit_status = outcomes["tab.pr.audit_trusted.v1"].get("audit_status")
        if audit_status not in {"passed", "findings"}:
            raise GrantLedgerError("completed reconciliation receipt cannot contain a blocked audit outcome")

        now = self.clock_ns()
        boot = self.boot_id_reader()
        if type(now) is not int or now < 0 or not isinstance(boot, str) or not _BOOT_RE.fullmatch(boot):
            raise GrantLedgerError("boot identity or CLOCK_BOOTTIME is invalid")
        with self._tx() as db:
            run = db.execute(
                """SELECT runs.status AS run_status,grants.status AS grant_status,
                          grants.identity_json,stages.status AS stage_status,
                          stages.operation_id,stages.result_digest
                   FROM runs JOIN grants USING(grant_id)
                   JOIN stages USING(run_id) WHERE runs.run_id=?""",
                (run_id,),
            ).fetchall()
            if len(run) != 1:
                raise GrantLedgerError("run is missing or does not have exactly one stage")
            selected = run[0]
            if (
                selected["run_status"] != "in_doubt"
                or selected["grant_status"] != "consumed"
                or selected["stage_status"] != "in_doubt"
                or selected["operation_id"] != "tab.pr.publish_receipt.v1"
                or not isinstance(selected["result_digest"], str)
                or not _SHA256_RE.fullmatch(selected["result_digest"])
            ):
                raise GrantLedgerError("only a consumed IN_DOUBT receipt-publish run can be reconciled")
            try:
                identity = json.loads(selected["identity_json"])
            except (TypeError, ValueError):
                raise GrantLedgerError("stored run identity is invalid") from None
            if identity.get("operation_ids") != ["tab.pr.publish_receipt.v1"]:
                raise GrantLedgerError("stored run operation identity is invalid")
            expected = {
                "request_id": identity.get("request_id"),
                "repository": identity.get("repository"),
                "repository_id": identity.get("repository_id"),
                "pull_request_number": identity.get("pull_request_number"),
                "base_sha": identity.get("base_sha"),
                "head_sha": identity.get("head_sha"),
            }
            observed = {
                "request_id": request_id,
                "repository": receipt.get("repository"),
                "repository_id": receipt.get("repository_id"),
                "pull_request_number": pull.get("number"),
                "base_sha": pull.get("base_sha"),
                "head_sha": pull.get("head_sha"),
            }
            if expected != observed:
                raise GrantLedgerError("receipt identity does not match the original pinned run")
            if (
                getattr(readback, "request_id", None) != request_id
                or getattr(readback, "repository", None) != identity.get("repository")
                or getattr(readback, "pull_request_number", None) != identity.get("pull_request_number")
            ):
                raise GrantLedgerError("readback selection does not match the original pinned run")
            existing = db.execute(
                "SELECT * FROM receipt_reconciliations WHERE run_id=? AND receipt_id=?",
                (run_id, receipt_id),
            ).fetchone()
            if existing is not None:
                if existing["receipt_digest"] != receipt_digest:
                    raise GrantLedgerError("a different receipt is already recorded for this run")
                return {**dict(existing), "already_recorded": True}
            reconciliation_id = str(uuid.uuid4())
            db.execute(
                """INSERT INTO receipt_reconciliations(
                    reconciliation_id,run_id,receipt_id,receipt_digest,request_id,
                    repository,repository_id,pull_request_number,base_sha,head_sha,
                    original_stage_result_digest,ledger_request_digest,
                    request_digest_verified,provenance,readback_status,pages_scanned,
                    comments_scanned,response_bytes,boot_id,session_id,observed_ns
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    reconciliation_id, run_id, receipt_id, receipt_digest, request_id,
                    identity["repository"], identity["repository_id"],
                    identity["pull_request_number"], identity["base_sha"], identity["head_sha"],
                    selected["result_digest"], identity["request_digest"], 0,
                    "self-reported", "found", pages, comments, response_bytes,
                    boot, lock_lease.session_id, now,
                ),
            )
            row = db.execute(
                "SELECT * FROM receipt_reconciliations WHERE reconciliation_id=?",
                (reconciliation_id,),
            ).fetchone()
            return {**dict(row), "already_recorded": False}

    def get_run(self, run_id: str) -> dict[str, Any]:
        """Return a sanitized run, ordered stage outcomes and append-only reconciliation evidence."""
        with self._db() as db:
            run = db.execute(
                "SELECT run_id,grant_id,status,boot_id,created_ns,updated_ns FROM runs WHERE run_id=?",
                (run_id,),
            ).fetchone()
            if run is None:
                raise GrantLedgerError("run does not exist")
            stages = db.execute(
                "SELECT operation_id,ordinal,status,result_digest,updated_ns FROM stages WHERE run_id=? ORDER BY ordinal",
                (run_id,),
            ).fetchall()
            reconciliations = db.execute(
                """SELECT reconciliation_id,receipt_id,receipt_digest,request_id,
                          repository,repository_id,pull_request_number,base_sha,head_sha,
                          original_stage_result_digest,ledger_request_digest,
                          request_digest_verified,provenance,readback_status,
                          pages_scanned,comments_scanned,response_bytes,boot_id,
                          session_id,observed_ns
                   FROM receipt_reconciliations WHERE run_id=? ORDER BY observed_ns,reconciliation_id""",
                (run_id,),
            ).fetchall()
            return {"run_id": run["run_id"], "grant_id": run["grant_id"], "status": run["status"],
                    "boot_id": run["boot_id"], "created_ns": run["created_ns"], "updated_ns": run["updated_ns"],
                    "stages": [dict(x) for x in stages],
                    "receipt_reconciliations": [dict(x) for x in reconciliations]}
