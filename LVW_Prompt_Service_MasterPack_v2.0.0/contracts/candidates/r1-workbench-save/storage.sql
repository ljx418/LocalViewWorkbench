-- Private additive workbench feature v1. Apply ONLY by the existing storage owner
-- after supported core v1 validation, atomically; never execute whole baseline DDL.
CREATE TABLE workbench_schema_version(version INTEGER PRIMARY KEY CHECK(version=1), applied_at TEXT NOT NULL);
CREATE TABLE workbench_snapshot(revision_id TEXT PRIMARY KEY REFERENCES prompt_revision(id), shot_id TEXT NOT NULL REFERENCES shot(id), payload_json TEXT NOT NULL, payload_sha256 TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(shot_id,revision_id));
CREATE INDEX ix_workbench_snapshot_shot ON workbench_snapshot(shot_id,created_at,revision_id);
CREATE TRIGGER workbench_snapshot_no_update BEFORE UPDATE ON workbench_snapshot BEGIN SELECT RAISE(ABORT,'IMMUTABLE_WORKBENCH_SNAPSHOT'); END;
CREATE TRIGGER workbench_snapshot_no_delete BEFORE DELETE ON workbench_snapshot BEGIN SELECT RAISE(ABORT,'IMMUTABLE_WORKBENCH_SNAPSHOT'); END;
CREATE TABLE workbench_head(shot_id TEXT PRIMARY KEY REFERENCES shot(id), revision_id TEXT NOT NULL, etag TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, FOREIGN KEY(shot_id,revision_id) REFERENCES workbench_snapshot(shot_id,revision_id));
