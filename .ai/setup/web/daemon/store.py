# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""SQLite persistence for the local web envelope and its staged artifacts."""

from contextlib import contextmanager, closing
import hashlib
import hmac
import os
from pathlib import Path
import sqlite3
import stat
from tempfile import NamedTemporaryFile

_SCHEMA = (
    """CREATE TABLE engagement (
        id TEXT PRIMARY KEY, tenant TEXT NOT NULL, subject TEXT NOT NULL,
        revision INTEGER NOT NULL CHECK (revision > 0),
        intent TEXT NOT NULL, workflow_id TEXT NOT NULL, source_digest TEXT NOT NULL
    ) STRICT""",
    """CREATE TABLE job (
        id TEXT PRIMARY KEY, engagement TEXT NOT NULL REFERENCES engagement(id),
        state TEXT NOT NULL, draft TEXT NOT NULL, digest TEXT NOT NULL
    ) STRICT""",
    """CREATE INDEX job_engagement ON job(engagement, id)""",
    """CREATE TABLE artifact (
        id TEXT PRIMARY KEY, engagement TEXT NOT NULL REFERENCES engagement(id),
        media_type TEXT NOT NULL, classification TEXT NOT NULL, digest TEXT NOT NULL,
        imported_at INTEGER NOT NULL, body BLOB NOT NULL
    ) STRICT""",
    """CREATE TABLE replay (
        tenant TEXT NOT NULL, subject TEXT NOT NULL, key TEXT NOT NULL,
        input_digest TEXT NOT NULL, response TEXT NOT NULL, response_digest TEXT NOT NULL,
        PRIMARY KEY (tenant, subject, key)
    ) STRICT""",
    """CREATE TABLE audit (
        correlation_id TEXT PRIMARY KEY, operation TEXT NOT NULL,
        engagement TEXT NOT NULL REFERENCES engagement(id), revision INTEGER NOT NULL,
        occurred_at INTEGER NOT NULL
    ) STRICT""",
)
_APPLICATION = 0x4A414957
_VERSION = 1
_GOVERNED_VERSION = 2
_GOVERNED_SCHEMA = _SCHEMA + (
    """CREATE TABLE governed_capacity (
        singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
        max_concurrent INTEGER NOT NULL CHECK (max_concurrent > 0)
    ) STRICT""",
    """CREATE TABLE governed_job (
        id TEXT PRIMARY KEY, invocation_sha256 TEXT NOT NULL UNIQUE,
        binding TEXT NOT NULL, envelope TEXT NOT NULL,
        lease_token TEXT NOT NULL, lease_expires INTEGER NOT NULL,
        launch TEXT, settlement TEXT
    ) STRICT""",
    """CREATE INDEX governed_job_pending ON governed_job(id) WHERE settlement IS NULL""",
)
_MAX_BACKUP = 64 * 1024 * 1024


def _private_directory(root):
    root = Path(root).absolute()
    if root.resolve() != root:
        raise ValueError("state directory must have a canonical, non-symlink path")
    root.mkdir(mode=0o700, exist_ok=True)
    metadata = root.lstat()
    if not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.getuid() or metadata.st_mode & 0o077:
        raise ValueError("state directory must be private and owned by the service user")
    return root


def _objects(connection):
    return connection.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY type, name"
    ).fetchall()


def _verify(connection, *, governed_jobs):
    version = _GOVERNED_VERSION if governed_jobs else _VERSION
    for pragma, expected in (("application_id", _APPLICATION), ("user_version", version)):
        if connection.execute(f"PRAGMA {pragma}").fetchone()[0] != expected:
            raise ValueError("incompatible state format")
    with closing(sqlite3.connect(":memory:")) as reference:
        for statement in _GOVERNED_SCHEMA if governed_jobs else _SCHEMA:
            reference.execute(statement)
        expected = [tuple(row) for row in _objects(reference)]
    if [tuple(row) for row in _objects(connection)] != expected:
        raise ValueError("unexpected state schema")
    if (connection.execute("PRAGMA quick_check").fetchone()[0] != "ok"
            or connection.execute("PRAGMA foreign_key_check").fetchone() is not None):
        raise ValueError("state database integrity check failed")


class LocalState:
    """Open or initialize a local database in an explicitly private directory.

    The state directory and its parents must stay under trusted operator control.
    Request identities are SQLite keys and never become filesystem paths.
    """

    def __init__(self, root: Path, *, governed_jobs: bool = False):
        """Bind an owned directory, creating the database or verifying its schema.

        Args:
            root: Explicit directory on a local filesystem with SQLite locking.
            governed_jobs: Select the v2 schema for a separate, explicitly
                configured governed service. Existing draft stores use v1.
        Raises:
            ValueError, OSError, sqlite3.Error: The root or database failed admission.
        """
        if type(governed_jobs) is not bool:
            raise ValueError("governed job mode must be explicit")
        self._governed_jobs = governed_jobs
        self._file = _private_directory(root) / "daemon.sqlite3"
        descriptor = os.open(self._file, os.O_RDONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            actual = os.fstat(descriptor)
            if (not stat.S_ISREG(actual.st_mode) or actual.st_nlink != 1
                    or actual.st_uid != os.getuid() or actual.st_mode & 0o077):
                raise ValueError("state file must be private, regular and owned by the service user")
        finally:
            os.close(descriptor)
        with self.transaction(write=True) as db:
            if db.execute("PRAGMA user_version").fetchone()[0] == 0 and not _objects(db):
                if db.execute("PRAGMA application_id").fetchone()[0] != 0:
                    raise ValueError("foreign state database")
                for statement in _GOVERNED_SCHEMA if governed_jobs else _SCHEMA:
                    db.execute(statement)
                db.execute(f"PRAGMA application_id = {_APPLICATION}")
                version = _GOVERNED_VERSION if governed_jobs else _VERSION
                db.execute(f"PRAGMA user_version = {version}")
            _verify(db, governed_jobs=governed_jobs)

    def supports_governed_jobs(self) -> bool:
        """Return whether the operator selected the governed job schema."""
        return self._governed_jobs

    @contextmanager
    def transaction(self, *, write: bool):
        """Yield one SQLite transaction and roll back if the caller raises.

        Args:
            write: Acquire the single local writer lock before reading CAS state.
        Yields:
            A connection with row access by column name. Read transactions reject SQL writes.
        Raises:
            sqlite3.Error: Busy or invalid database, transaction or operation.
        """
        with closing(sqlite3.connect(self._file.as_uri() + "?mode=rw", uri=True, timeout=2,
                                      isolation_level=None)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA trusted_schema = OFF")
            db.execute("PRAGMA synchronous = FULL")
            if not write:
                db.execute("PRAGMA query_only = ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            with db:
                yield db

    def snapshot(self) -> bytes:
        """Return coherent operator-only backup bytes including sensitive draft material.

        Returns:
            A bounded SQLite copy of one committed snapshot.
        Raises:
            ValueError, sqlite3.Error: Backup is oversized or the database cannot be read.
        """
        with self.transaction(write=False) as db:
            pages = db.execute("PRAGMA page_count").fetchone()[0]
            page_size = db.execute("PRAGMA page_size").fetchone()[0]
            if pages * page_size > _MAX_BACKUP:
                raise ValueError("backup exceeds local restore limit")
            return db.serialize()

    @classmethod
    def restore(cls, root: Path, raw: bytes, expected_sha256: str, *, governed_jobs: bool = False):
        """Restore an operator-pinned backup into a fresh state location.

        Args:
            root: Owned private directory with no existing daemon database.
            raw: Exact SQLite bytes from a retained local snapshot.
            expected_sha256: Digest from a separately trusted backup manifest.
            governed_jobs: Select the governed schema for an exact v2 backup.
        Returns:
            Open LocalState for the restored copy.
        Raises:
            ValueError, OSError, sqlite3.Error: Invalid digest, version, database or destination.
        """
        if (type(governed_jobs) is not bool or type(raw) is not bytes or not 0 < len(raw) <= _MAX_BACKUP
                or type(expected_sha256) is not str or not expected_sha256.isascii()
                or not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), expected_sha256)):
            raise ValueError("backup digest or size mismatch")
        with closing(sqlite3.connect(":memory:")) as candidate:
            candidate.execute("PRAGMA trusted_schema = OFF")
            candidate.execute("PRAGMA query_only = ON")
            candidate.deserialize(raw)
            _verify(candidate, governed_jobs=governed_jobs)
        directory = _private_directory(root)
        with NamedTemporaryFile(dir=directory, prefix=".restore-") as staged:
            staged.write(raw)
            staged.flush()
            os.fsync(staged.fileno())
            target = directory / "daemon.sqlite3"
            os.link(staged.name, target)
            fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        return cls(directory, governed_jobs=governed_jobs)
