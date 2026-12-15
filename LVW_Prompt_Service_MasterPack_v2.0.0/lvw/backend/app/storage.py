"""The owned SQLite database of the service.

This module owns the connection, the transaction, the version 1 core
bootstrap and the translation of a SQLite failure into the stable
errors of the workpack.  The repositories are the only SQL owners of
the rows.

The rules that this module keeps:

* only a FRESH EMPTY database is bootstrapped, and the bootstrap is ONE
  transaction: a failure rolls the whole bootstrap back;
* a database that is not empty and carries no version, a database of
  another version and a database of a malformed shape are REFUSED before
  any persistent schema or data write: nothing is recreated, dropped or
  implicitly upgraded;
* the shape of the core includes its constraints and the BODIES of the
  canonical immutable triggers, and a database whose revisions are
  mutable is refused BEFORE the journal, the schema and the data of the
  database are touched;
* the admission of the feature counts EVERY reserved name of the
  feature, whatever its kind is: a view, an index or a trigger that
  carries a reserved name is a collision and it is refused before the
  core is initialised and before the journal changes;
* one connection per operation and every connection is closed, so a
  busy, closed or read only database never leaves an owned handle
  behind;
* a write transaction is BEGIN IMMEDIATE, so a compare and the update
  of a compare-and-set are ONE write transaction and never a precheck
  followed by an unconditional update;
* the busy timeout is bounded to two seconds and the failure of a busy
  database is a stable 503, never a silent success.
"""
from __future__ import annotations

import re
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .errors import AppError

SCHEMA_VERSION = 1
WORKBENCH_VERSION = 1
MAX_BUSY_TIMEOUT_SECONDS = 2.0

# The core statements are the ones of contracts/storage.sql, verbatim:
# the columns, the types and the foreign keys of the core tables are the
# canonical ones and they are not renamed here.
CORE_SCHEMA = (
    "CREATE TABLE schema_version(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);",
    "CREATE TABLE media_ref(id TEXT PRIMARY KEY, sha256 TEXT NOT NULL, kind TEXT NOT NULL "
    "CHECK(kind IN('image','video')), metadata_json TEXT NOT NULL, source_root_id TEXT, "
    "relative_path TEXT, created_at TEXT NOT NULL);",
    "CREATE INDEX ix_media_hash ON media_ref(sha256);",
    "CREATE TABLE shot(id TEXT PRIMARY KEY, title TEXT NOT NULL, media_ref_id TEXT "
    "REFERENCES media_ref(id), spec_json TEXT NOT NULL, etag TEXT NOT NULL, "
    "head_revision_id TEXT, updated_at TEXT NOT NULL);",
    "CREATE TABLE prompt_revision(id TEXT PRIMARY KEY, shot_id TEXT NOT NULL "
    "REFERENCES shot(id), parent_id TEXT REFERENCES prompt_revision(id), author TEXT NOT NULL, "
    "spec_json TEXT NOT NULL, content_sha256 TEXT NOT NULL, created_at TEXT NOT NULL, "
    "idempotency_key TEXT UNIQUE NOT NULL);",
)

# The private tables are not public DTO columns: they carry the owned
# copy of an upload and the durable record of an idempotent operation.
PRIVATE_SCHEMA = (
    "CREATE TABLE media_blob(media_ref_id TEXT PRIMARY KEY REFERENCES media_ref(id), "
    "stored_name TEXT NOT NULL, stored_sha256 TEXT NOT NULL, stored_bytes INTEGER NOT NULL "
    "CHECK(stored_bytes>=0))",
    "CREATE TABLE idempotency_record(scope TEXT NOT NULL, key TEXT NOT NULL, "
    "payload_sha256 TEXT NOT NULL, response_ref TEXT NOT NULL, PRIMARY KEY(scope,key))",
)

# A revision is immutable: the update and the delete are both refused.
# The no-update trigger is the canonical one of contracts/storage.sql and
# the no-delete trigger is the private supplement of this workpack.
REVISION_TRIGGERS = (
    "CREATE TRIGGER revision_no_update BEFORE UPDATE ON prompt_revision BEGIN "
    "SELECT RAISE(ABORT,'IMMUTABLE_REVISION'); END",
    "CREATE TRIGGER prompt_revision_no_delete BEFORE DELETE ON prompt_revision BEGIN "
    "SELECT RAISE(ABORT,'IMMUTABLE_REVISION'); END",
)

# The shape that a supported version 1 database must have.  A database
# that does not have it is malformed and it is refused.
REQUIRED_COLUMNS = {
    "schema_version": ("version", "applied_at"),
    "media_ref": ("id", "sha256", "kind", "metadata_json", "source_root_id",
                   "relative_path", "created_at"),
    "shot": ("id", "title", "media_ref_id", "spec_json", "etag",
             "head_revision_id", "updated_at"),
    "prompt_revision": ("id", "shot_id", "parent_id", "author", "spec_json",
                         "content_sha256", "created_at", "idempotency_key"),
    "media_blob": ("media_ref_id", "stored_name", "stored_sha256", "stored_bytes"),
    "idempotency_record": ("scope", "key", "payload_sha256", "response_ref"),
}

# The private workbench feature v1 of the candidate contract
# contracts/candidates/r1-workbench-save/storage.sql: three private
# tables, their index and their immutable triggers, and nothing else.
# It is ADDITIVE: no column of the core is changed, no data is rewritten
# and the design migration of the scenes is never executed here.
WORKBENCH_OBJECTS = (
    ("workbench_schema_version", "table",
     "CREATE TABLE workbench_schema_version(version INTEGER PRIMARY KEY "
     "CHECK(version=1), applied_at TEXT NOT NULL);"),
    ("workbench_snapshot", "table",
     "CREATE TABLE workbench_snapshot(revision_id TEXT PRIMARY KEY "
     "REFERENCES prompt_revision(id), shot_id TEXT NOT NULL REFERENCES shot(id), "
     "payload_json TEXT NOT NULL, payload_sha256 TEXT NOT NULL, created_at TEXT NOT NULL, "
     "UNIQUE(shot_id,revision_id));"),
    ("ix_workbench_snapshot_shot", "index",
     "CREATE INDEX ix_workbench_snapshot_shot ON workbench_snapshot(shot_id,created_at,revision_id);"),
    ("workbench_snapshot_no_update", "trigger",
     "CREATE TRIGGER workbench_snapshot_no_update BEFORE UPDATE ON workbench_snapshot "
     "BEGIN SELECT RAISE(ABORT,'IMMUTABLE_WORKBENCH_SNAPSHOT'); END;"),
    ("workbench_snapshot_no_delete", "trigger",
     "CREATE TRIGGER workbench_snapshot_no_delete BEFORE DELETE ON workbench_snapshot "
     "BEGIN SELECT RAISE(ABORT,'IMMUTABLE_WORKBENCH_SNAPSHOT'); END;"),
    ("workbench_head", "table",
     "CREATE TABLE workbench_head(shot_id TEXT PRIMARY KEY REFERENCES shot(id), "
     "revision_id TEXT NOT NULL, etag TEXT NOT NULL, created_at TEXT NOT NULL, "
     "updated_at TEXT NOT NULL, FOREIGN KEY(shot_id,revision_id) "
     "REFERENCES workbench_snapshot(shot_id,revision_id));"),
)
WORKBENCH_SCHEMA = tuple(statement for _, _, statement in WORKBENCH_OBJECTS)
WORKBENCH_TABLES = tuple(name for name, kind, _ in WORKBENCH_OBJECTS if kind == "table")
# EVERY reserved name of the feature, whatever its kind is.  A view, an
# index or a trigger that carries one of them is a collision of the
# feature and it is refused before anything persistent happens.
WORKBENCH_NAMES = tuple(name for name, _, _ in WORKBENCH_OBJECTS)

# The constraints of the core that the workpack relies on and that it
# verifies before it uses a database: the idempotency of a revision is
# a UNIQUE constraint of the canonical table and a revision is immutable
# through its two canonical triggers.
#
# The whitelist below is derived from the current CORE_SCHEMA and
# PRIVATE_SCHEMA and it is FIXED: the primary keys, the exact non partial
# uniqueness of the idempotency key and the foreign keys of the lineage.
CORE_REQUIRED_UNIQUE = (("prompt_revision", ("idempotency_key",)),)
CORE_REQUIRED_PK = {
    "schema_version": ("version",),
    "media_ref": ("id",),
    "shot": ("id",),
    "prompt_revision": ("id",),
    "media_blob": ("media_ref_id",),
    "idempotency_record": ("scope", "key"),
}
CORE_REQUIRED_FK = {
    "shot": (("media_ref_id", "media_ref", "id"),),
    "prompt_revision": (("shot_id", "shot", "id"),
                        ("parent_id", "prompt_revision", "id")),
    "media_blob": (("media_ref_id", "media_ref", "id"),),
}


def normalise_sql(text: str) -> str:
    """The comparison form of a DDL text.

    Two DDL texts are the same statement when they differ only in
    their white space and in their case.  The comparison is an equality
    of the whole text: a same named object with a missing or a no-op
    body is NOT the frozen statement.
    """
    return re.sub(r"\s+", " ", text or "").strip().rstrip(";").lower()


def _trigger_name(statement: str) -> str:
    """The name of the trigger of a frozen statement."""
    match = re.search(r"CREATE\s+TRIGGER\s+(\w+)", statement or "", re.IGNORECASE)
    return match.group(1) if match else ""


def translate(error: sqlite3.Error) -> AppError:
    """Translate a SQLite failure into the stable error of the workpack."""
    detail = str(error)
    lowered = detail.lower()
    if "locked" in lowered or "busy" in lowered:
        return AppError("DATABASE_BUSY", "数据库忙，请稍后重试", status_code=503,
                        retryable=True, details={"detail": detail})
    if "readonly" in lowered:
        return AppError("DATABASE_UNAVAILABLE", "数据库不可用", status_code=503,
                        retryable=True, details={"detail": detail})
    if "no such table" in lowered or "malformed" in lowered:
        return AppError("DATABASE_SCHEMA_INVALID", "数据库结构无效", status_code=503,
                        details={"detail": detail})
    if "not a database" in lowered or "encrypted" in lowered:
        return AppError("DATABASE_UNSUPPORTED_VERSION", "数据库版本不受支持", status_code=503,
                        details={"detail": detail})
    return AppError("DATABASE_UNAVAILABLE", "数据库不可用", status_code=503,
                    retryable=True, details={"detail": detail})


class Database:
    """The owned SQLite database of one service instance."""

    def __init__(self, path: Path | str, *, busy_timeout_seconds: float = MAX_BUSY_TIMEOUT_SECONDS):
        self.path = Path(path)
        self.busy_timeout_seconds = min(max(float(busy_timeout_seconds), 0.0),
                                        MAX_BUSY_TIMEOUT_SECONDS)
        self._bootstrap_lock = threading.Lock()
        self._ready = False

    # -- the connection ---------------------------------------------------
    def connect(self) -> sqlite3.Connection:
        """One owned connection with the pragmas of the workpack."""
        connection = sqlite3.connect(self.path, timeout=self.busy_timeout_seconds,
                                    isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = %d" % int(self.busy_timeout_seconds * 1000))
        return connection

    def _tables(self, connection: sqlite3.Connection) -> set[str]:
        rows = connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        return {str(row[0]) for row in rows}

    def _objects(self, connection: sqlite3.Connection) -> dict[str, str]:
        """Every object of the schema, with its name and its kind.

        The name and the kind are the truth of the admission: a reserved
        name of the feature that exists with another kind is a collision
        and it is refused like a malformed object.
        """
        rows = connection.execute("SELECT name, type FROM sqlite_master").fetchall()
        return {str(row[0]): str(row[1]) for row in rows}

    @staticmethod
    def _objects_of(connection: sqlite3.Connection, name: str):
        """EVERY object of the schema that carries this name.

        SQLite compares the identifiers of the schema ASCII case
        insensitively, so the lookup of a RESERVED name uses the very same
        comparison: a mixed case spelling of a reserved name is the same
        name and it collides with it.  A TABLE and a TRIGGER may carry
        the same name, so EVERY match is returned and none of them may
        hide another one.
        """
        return connection.execute(
            "SELECT name, type FROM sqlite_master WHERE lower(name) = lower(?)",
            (name,)).fetchall()

    # -- the bootstrap ----------------------------------------------------
    def ensure_ready(self) -> None:
        """Make the database usable, or refuse it."""
        if self._ready:
            return
        with self._bootstrap_lock:
            if self._ready:
                return
            self._initialize()
            self._ready = True

    def _initialize(self) -> None:
        nonempty = self.path.exists() and self.path.stat().st_size > 0
        try:
            connection = self.connect()
        except sqlite3.Error as error:
            raise translate(error) from error
        try:
            # The database is READ first and it is refused BEFORE any
            # persistent write: an unknown, a foreign, a malformed or a
            # non-empty unversioned database is never recreated, never
            # dropped and never upgraded.
            tables = self._tables(connection)
            if "schema_version" not in tables:
                if tables or nonempty:
                    raise AppError("DATABASE_UNSUPPORTED_VERSION", "数据库版本不受支持",
                                   status_code=503, details={"tables": sorted(tables)})
            else:
                self._check_version(connection)
                self._validate_shape(connection)
            # The database is supported: the pragmas of the workpack apply
            # from here on and never before this point.  A database that is
            # already in the WAL mode is left alone: the switch needs the
            # write lock and it must never contend with another owner.
            # A database whose workbench feature is present but malformed is
            # refused by the admission, and that refusal must change nothing:
            # the journal switch is a persistent write, so the read only
            # admission runs first and the switch is skipped when it refuses.
            # The file then stays exactly as it was, and the request path
            # raises the stable refusal.
            workbench_refused = False
            try:
                self.admit_workbench_in(connection)
            except AppError:
                workbench_refused = True
            if not workbench_refused:
                mode = connection.execute("PRAGMA journal_mode").fetchone()
                if mode is None or str(mode[0]).lower() != "wal":
                    connection.execute("PRAGMA journal_mode = WAL")
            try:
                connection.execute("BEGIN IMMEDIATE")
            except sqlite3.Error as error:
                raise translate(error) from error
            try:
                if "schema_version" in self._tables(connection):
                    self._check_version(connection)
                    self._validate_shape(connection)
                else:
                    self._bootstrap(connection)
                connection.execute("COMMIT")
            except BaseException:
                self._rollback(connection)
                raise
        except sqlite3.Error as error:
            raise translate(error) from error
        finally:
            connection.close()

    def _check_version(self, connection: sqlite3.Connection) -> None:
        """Refuse a database whose version is not the supported one."""
        row = connection.execute("SELECT version FROM schema_version").fetchone()
        version = int(row[0]) if row is not None else None
        if version != SCHEMA_VERSION:
            raise AppError("DATABASE_UNSUPPORTED_VERSION", "数据库版本不受支持",
                           status_code=503, details={"version": version})

    def _bootstrap(self, connection: sqlite3.Connection) -> None:
        """Create the version 1 core and the private tables atomically."""
        for statement in CORE_SCHEMA + PRIVATE_SCHEMA + REVISION_TRIGGERS:
            connection.execute(statement)
        connection.execute("INSERT INTO schema_version(version, applied_at) VALUES(?,?)",
                           (SCHEMA_VERSION, datetime.now(timezone.utc).isoformat(timespec="seconds")))

    def _validate_shape(self, connection: sqlite3.Connection) -> None:
        """Refuse a version 1 database whose required shape is missing.

        The shape of the core is more than its columns: the constraints
        that the workpack relies on and the BODIES of the canonical
        immutable triggers are part of it.  A database whose revisions
        are mutable is malformed and it is refused before the feature is
        installed and before any journal, schema or data change.
        """
        tables = self._tables(connection)
        missing = []
        for table, columns in REQUIRED_COLUMNS.items():
            if table not in tables:
                missing.append(table)
                continue
            present = {str(row[1]) for row in connection.execute("PRAGMA table_info(%s)" % table)}
            for column in columns:
                if column not in present:
                    missing.append("%s.%s" % (table, column))
        if missing:
            raise AppError("DATABASE_SCHEMA_INVALID", "数据库结构无效", status_code=503,
                           details={"missing": sorted(missing)})
        self._validate_core_constraints(connection)
        self._validate_core_keys(connection)
        self._validate_core_triggers(connection)

    @staticmethod
    def _validate_core_constraints(connection: sqlite3.Connection) -> None:
        """The core constraints that the workpack relies on.

        The idempotency of a revision is a UNIQUE constraint of the
        canonical table and the workpack writes it on every save.  Only
        an index of EXACTLY those columns proves their global
        uniqueness: an index with more columns and a PARTIAL index do
        not.

        The metadata is read with the bound table valued PRAGMA functions:
        the names of the schema are never concatenated into a statement.
        """
        missing = []
        for table, columns in CORE_REQUIRED_UNIQUE:
            satisfied = False
            for row in connection.execute("SELECT * FROM pragma_index_list(?)", (table,)):
                if not int(row[2]):
                    continue
                if int(row[4]):
                    # a partial index does not prove a global uniqueness
                    continue
                names = {str(item[2]) for item in connection.execute(
                    "SELECT * FROM pragma_index_info(?)", (str(row[1]),))}
                if names == set(columns):
                    satisfied = True
                    break
            if not satisfied:
                missing.append("%s(%s)" % (table, ",".join(columns)))
        if missing:
            raise AppError("DATABASE_SCHEMA_INVALID", "数据库结构无效", status_code=503,
                           details={"missing_constraints": sorted(missing)})

    @staticmethod
    def _validate_core_keys(connection: sqlite3.Connection) -> None:
        """The primary keys and the foreign keys that the repositories rely on.

        The whitelist is fixed and it is derived from the current core
        schema.  The metadata is read with the read only PRAGMAs and the
        identifiers that come from it are bound safely.
        """
        missing = []
        for table, columns in CORE_REQUIRED_PK.items():
            present = []
            for row in connection.execute("SELECT * FROM pragma_table_info(?)", (table,)):
                if int(row[5]) > 0:
                    present.append((int(row[5]), str(row[1])))
            ordered = tuple(name for _, name in sorted(present))
            if ordered != tuple(columns):
                missing.append("pk:%s(%s)" % (table, ",".join(ordered)))
        for table, expected in CORE_REQUIRED_FK.items():
            # The foreign keys are GROUPED by their identity: a composite
            # foreign key that contains the expected column is NOT the
            # required single column foreign key, and it cannot replace
            # it.  Only a group of ONE column with the sequence zero and
            # the expected identity satisfies the invariant.
            groups = {}
            for row in connection.execute("SELECT * FROM pragma_foreign_key_list(?)", (table,)):
                groups.setdefault(int(row[0]), []).append(
                    (int(row[1]), str(row[2]), str(row[3]), str(row[4])))
            for identity in expected:
                satisfied = False
                for group in groups.values():
                    if len(group) != 1:
                        continue
                    sequence, target, source, target_column = group[0]
                    if sequence == 0 and (source, target, target_column) == identity:
                        satisfied = True
                        break
                if not satisfied:
                    missing.append("fk:%s(%s->%s.%s)" % (table, identity[0], identity[1],
                                                          identity[2]))
        if missing:
            raise AppError("DATABASE_SCHEMA_INVALID", "数据库结构无效", status_code=503,
                           details={"missing_keys": sorted(missing)})

    @staticmethod
    def _validate_core_triggers(connection: sqlite3.Connection) -> None:
        """The canonical immutable triggers of a revision, with their bodies.

        A trigger with the right name and a missing or a no-op body is
        NOT the canonical trigger and the database is malformed.
        """
        for statement in REVISION_TRIGGERS:
            name = _trigger_name(statement)
            row = connection.execute(
                "SELECT type, sql FROM sqlite_master "
                "WHERE lower(name) = lower(?) LIMIT 1", (name,)).fetchone()
            if row is None or str(row[0]) != "trigger":
                raise AppError("DATABASE_SCHEMA_INVALID", "数据库结构无效", status_code=503,
                               details={"missing_trigger": name})
            if normalise_sql(row[1]) != normalise_sql(statement):
                raise AppError("DATABASE_SCHEMA_INVALID", "数据库结构无效", status_code=503,
                               details={"invalid_trigger": name})

    # -- the workbench feature -------------------------------------------
    def ensure_workbench(self, connection: sqlite3.Connection) -> None:
        """Install or validate the workbench feature in the caller's transaction.

        The feature is installed only when NONE of its objects exists: a
        partial shape, a wrong version or a wrong body is REFUSED
        before any write, so nothing is rebuilt, dropped or migrated.
        The core of the database is validated before this point and the
        design migration of the scenes is never executed here.
        """
        self._refuse_collisions(connection)
        present = [name for name in WORKBENCH_NAMES
                   if self._objects_of(connection, name)]
        if present and len(present) != len(WORKBENCH_NAMES):
            raise AppError("DATABASE_SCHEMA_INVALID", "工作台数据结构不完整", status_code=503,
                           details={"missing": sorted(set(WORKBENCH_NAMES) - set(present))})
        if not present:
            for statement in WORKBENCH_SCHEMA:
                connection.execute(statement)
            connection.execute(
                "INSERT INTO workbench_schema_version(version, applied_at) VALUES(?,?)",
                (WORKBENCH_VERSION, datetime.now(timezone.utc).isoformat(timespec="seconds")))
            return
        self._admit_workbench(connection)

    @staticmethod
    def _refuse_collisions(connection: sqlite3.Connection) -> None:
        """A reserved name of the feature with ANOTHER kind is a collision.

        A view, an index or a trigger that carries one of the reserved
        names is refused like a malformed object: the feature is never
        completed silently and the collision is never repaired.  The
        comparison is the ASCII one of SQLite, so a mixed case spelling
        collides as well.
        """
        for name, kind, _ in WORKBENCH_OBJECTS:
            rows = Database._objects_of(connection, name)
            for row in rows:
                actual = str(row[1])
                if actual != kind:
                    raise AppError("DATABASE_SCHEMA_INVALID", "工作台数据结构与冻结定义不一致",
                                   status_code=503,
                                   details={"object": str(row[0]), "expected": kind,
                                            "actual": actual})
            if len(rows) > 1:
                # Two objects carry the same reserved name: an alias of the
                # namespace and it is refused like a malformed object.
                raise AppError("DATABASE_SCHEMA_INVALID", "工作台数据结构与冻结定义不一致",
                               status_code=503,
                               details={"object": name,
                                        "aliases": sorted(str(row[0]) for row in rows)})

    def _admit_workbench(self, connection: sqlite3.Connection) -> None:
        """The complete frozen shape of the feature, or a refusal.

        Every object of the feature is compared with its frozen
        statement: the tables with their columns, their types and their
        constraints, the index and the BODIES of the immutable triggers.
        A same named object with a missing or a no-op body is
        incompatible, and the marker of the supported version is read
        from the table that carries it.
        """
        for name, kind, statement in WORKBENCH_OBJECTS:
            rows = connection.execute(
                "SELECT name, type, sql FROM sqlite_master "
                "WHERE lower(name) = lower(?)", (name,)).fetchall()
            if not rows:
                raise AppError("DATABASE_SCHEMA_INVALID", "工作台数据结构不完整", status_code=503,
                               details={"missing": name})
            if len(rows) > 1:
                raise AppError("DATABASE_SCHEMA_INVALID", "工作台数据结构与冻结定义不一致",
                               status_code=503,
                               details={"object": name,
                                        "aliases": sorted(str(row[0]) for row in rows)})
            row = rows[0]
            if str(row[1]) != kind:
                raise AppError("DATABASE_SCHEMA_INVALID", "工作台数据结构与冻结定义不一致",
                               status_code=503, details={"object": str(row[0]),
                                                        "expected": kind,
                                                        "actual": str(row[1])})
            if normalise_sql(row[2]) != normalise_sql(statement):
                raise AppError("DATABASE_SCHEMA_INVALID", "工作台数据结构与冻结定义不一致",
                               status_code=503, details={"object": str(row[0])})
        row = connection.execute("SELECT version FROM workbench_schema_version").fetchone()
        version = int(row[0]) if row is not None else None
        if version != WORKBENCH_VERSION:
            raise AppError("DATABASE_UNSUPPORTED_VERSION", "工作台数据结构版本不受支持",
                           status_code=503, details={"version": version})

    def admit_workbench(self) -> None:
        """The admission of the feature before any persistent change.

        The admission reads the shape of the database with a connection
        that changes nothing persistent: no core bootstrap, no journal
        change, no schema change and no data change.  A malformed, a
        partial or a COLLIDING feature is refused HERE, so that a first
        read or a first write against such a database leaves it exactly
        as it was.
        """
        with self._raw() as connection:
            self.admit_workbench_in(connection)

    def admit_workbench_in(self, connection: sqlite3.Connection) -> None:
        """The admission of the feature on the SUPPLIED connection.

        The admission never writes: a wrong kind, a partial shape and a
        wrong body are REFUSED and the caller decides what to do with the
        stable error.
        """
        self._refuse_collisions(connection)
        present = [name for name in WORKBENCH_NAMES
                   if self._objects_of(connection, name)]
        if not present:
            return
        if len(present) != len(WORKBENCH_NAMES):
            raise AppError("DATABASE_SCHEMA_INVALID", "工作台数据结构不完整",
                           status_code=503,
                           details={"missing": sorted(set(WORKBENCH_NAMES) - set(present))})
        self._admit_workbench(connection)

    @staticmethod
    def workbench_feature_present(connection: sqlite3.Connection) -> bool:
        """Is the optional feature PRESENT in this database?

        The check is a read only namespace lookup with the comparison of
        SQLite and it never writes.  It is the only thing that separates an
        ABSENT feature from a FAILING read.
        """
        row = connection.execute(
            "SELECT name FROM sqlite_master WHERE lower(name) = lower(?)",
            ("workbench_snapshot",)).fetchone()
        return row is not None

    def ensure_workbench_ready(self) -> None:
        """Admit, install or validate the workbench feature.

        The admission of an EXISTING feature happens BEFORE any
        persistent change of the database: a malformed or a partial
        feature is refused and the data, the schema and the journal of
        the database stay exactly as they were.  The installation of a
        supported feature is one short write transaction and it rolls
        back completely when it fails.
        """
        self.admit_workbench()
        self.ensure_ready()
        with self.write() as connection:
            self.ensure_workbench(connection)

    @contextmanager
    def _raw(self):
        """One owned connection that changes nothing persistent.

        The admission of the feature reads the shape of the database
        before anything persistent happens: no core bootstrap, no
        journal change, no schema change and no data change.
        """
        try:
            connection = self.connect()
        except sqlite3.Error as error:
            raise translate(error) from error
        try:
            yield connection
        except sqlite3.Error as error:
            raise translate(error) from error
        finally:
            connection.close()

    @staticmethod
    def _rollback(connection: sqlite3.Connection) -> None:
        try:
            connection.execute("ROLLBACK")
        except sqlite3.Error:
            pass

    # -- the operations ---------------------------------------------------
    @contextmanager
    def read(self):
        """One owned read connection."""
        self.ensure_ready()
        try:
            connection = self.connect()
        except sqlite3.Error as error:
            raise translate(error) from error
        try:
            yield connection
        except sqlite3.Error as error:
            raise translate(error) from error
        finally:
            connection.close()

    @contextmanager
    def write(self):
        """One owned write transaction."""
        self.ensure_ready()
        try:
            connection = self.connect()
        except sqlite3.Error as error:
            raise translate(error) from error
        try:
            try:
                connection.execute("BEGIN IMMEDIATE")
            except sqlite3.Error as error:
                raise translate(error) from error
            try:
                yield connection
            except sqlite3.Error as error:
                self._rollback(connection)
                raise translate(error) from error
            except BaseException:
                self._rollback(connection)
                raise
            try:
                connection.execute("COMMIT")
            except sqlite3.Error as error:
                self._rollback(connection)
                raise translate(error) from error
        finally:
            connection.close()
