-- Private feature m1-scene-topology/1; installed atomically after v2 admission and backup.
CREATE TABLE scene_set_edit(id TEXT PRIMARY KEY, parent_set_id TEXT NOT NULL REFERENCES scene_detection_set(id), set_id TEXT NOT NULL UNIQUE REFERENCES scene_detection_set(id), operation TEXT NOT NULL CHECK(operation IN('move','split','merge')), request_sha256 TEXT NOT NULL CHECK(length(request_sha256)=64), response_json TEXT NOT NULL CHECK(json_valid(response_json)), created_at TEXT NOT NULL);
CREATE TRIGGER scene_set_edit_no_update BEFORE UPDATE ON scene_set_edit BEGIN SELECT RAISE(ABORT,'IMMUTABLE_SCENE_SET_EDIT'); END;
CREATE TRIGGER scene_set_edit_no_delete BEFORE DELETE ON scene_set_edit BEGIN SELECT RAISE(ABORT,'IMMUTABLE_SCENE_SET_EDIT'); END;
