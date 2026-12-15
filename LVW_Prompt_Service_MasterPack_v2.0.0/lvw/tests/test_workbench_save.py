"""The user path obligations of the workbench save and reopen.

Every oracle drives the PUBLIC FastAPI routes in process against a REAL
SQLite database in a fresh owned scratch root.  The database and the
repositories are never faked: the rollback, the concurrency, the
immutability and the busy failures are real SQLite behaviours and the
negative database faults are real, through a closed private connection
seam and a SQLite authorizer.  The provider and the runtime are refused
by the mocks: they only prove that the manual path invokes neither of
them.

The data of every oracle is synthetic and owned by the oracle: no
existing user database, no old uploaded file and no external socket is
ever touched.
"""
from __future__ import annotations

import hashlib
import io
import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import Settings
from app.main import create_app
from app.models import Job, ModelRun, PromptSpec
from app.storage import Database

ROOT = Path(__file__).resolve().parents[2]
CANONICAL_OPENAPI = json.loads((ROOT / "contracts" / "openapi.json").read_text(encoding="utf-8"))
OVERLAY = json.loads((ROOT / "contracts" / "candidates" / "r1-workbench-save" /
                      "overlay.json").read_text(encoding="utf-8"))


class ForbiddenProvider:
    """A provider that refuses every call: the manual path needs none."""

    model = "gemma4:26b"

    def __init__(self):
        self.calls = 0

    async def readiness(self):
        self.calls += 1
        raise AssertionError("the workbench path must not call the provider")

    async def analyze(self, *args, **kwargs):
        self.calls += 1
        raise AssertionError("the workbench path must not call the provider")


class ForbiddenRuntime:
    """A runtime that refuses every call: the manual path needs none."""

    def __init__(self):
        self.calls = 0

    async def status(self):
        self.calls += 1
        raise AssertionError("the workbench path must not call the runtime")

    async def close(self):
        return None


class AuthorizerDatabase(Database):
    """A database whose connections carry a REAL SQLite authorizer.

    The authorizer denies one real statement of the real path, so the
    failure of the oracle is a real SQLite failure and never a faked
    one.
    """

    def __init__(self, path, *, deny: str | None = None):
        super().__init__(path)
        self.deny = deny

    def connect(self):
        connection = super().connect()
        deny = self.deny
        if deny is not None:
            def authorizer(action, arg1, arg2, db_name, trigger):
                if deny == "insert_snapshot" and action == sqlite3.SQLITE_INSERT \
                        and arg1 == "workbench_snapshot":
                    return sqlite3.SQLITE_DENY
                if deny == "update_head" and action == sqlite3.SQLITE_UPDATE \
                        and arg1 == "workbench_head":
                    return sqlite3.SQLITE_DENY
                if deny == "create_feature" and action == sqlite3.SQLITE_CREATE_TABLE \
                        and str(arg1).startswith("workbench_"):
                    return sqlite3.SQLITE_DENY
                if deny == "create_workbench_snapshot" and action == sqlite3.SQLITE_CREATE_TABLE \
                        and str(arg1) == "workbench_snapshot":
                    return sqlite3.SQLITE_DENY
                return sqlite3.SQLITE_OK
            connection.set_authorizer(authorizer)
        return connection


# -- the helpers -----------------------------------------------------------
def _client(data_root: Path, *, provider=None, runtime=None, database=None):
    """One app of the public routes over an owned scratch root."""
    app = create_app(Settings.local(data_root=data_root),
                     provider=provider or ForbiddenProvider(),
                     runtime=runtime or ForbiddenRuntime(),
                     database=database)
    return TestClient(app), app


def _spec(text: str = "画面中央的钴蓝色方块", *, locked=(), evidence=(), mode="realistic"):
    """A canonical specification of the public contract."""
    return {"schema_version": "lvw.prompt/1", "mode": mode,
            "domains": {"observation": [text], "inference": [], "user_evidence": list(evidence),
                        "creative_intent": [], "unknowns": []},
            "technical": {"duration_seconds": None, "aspect_ratio": "16:9", "fps_intent": None,
                          "camera_motion": "固定", "subject_action": "静止", "lighting": "柔光",
                          "composition": "居中", "style_notes": "", "beats": []},
            "locked_fields": list(locked), "text_zh": text, "text_en": "Cobalt square",
            "tags": ["钴蓝"], "negative": "模糊", "template_id": "lvw-r1a-image",
            "template_version": "1.0.0"}


def _editor():
    """Six independent markers, one per editor field."""
    return {"naturalZh": "中文标记", "naturalEn": "english marker", "imagePrompt": "image marker",
            "videoPrompt": "video marker", "negative": "negative marker",
            "tags": "tag marker, second"}


def _body(title="文稿", *, media_ref_id=None, spec=None, editor=None, source=None):
    return {"title": title, "media_ref_id": media_ref_id,
            "spec": spec if spec is not None else _spec(),
            "editor": editor if editor is not None else _editor(),
            "source": source or {"kind": "manual", "model_run_id": None,
                                 "origin_revision_id": None}}


def _save(client, body, *, key="save-1", shot_id=None, if_match=None):
    """One save: a creation is a POST with 201 and an update is a PUT with 200."""
    headers = {"Idempotency-Key": key, "X-LVW-Control": "local-ui"}
    if if_match:
        headers["If-Match"] = if_match
    if shot_id:
        return client.put("/api/v1/workbench/documents/%s" % shot_id, headers=headers, json=body)
    return client.post("/api/v1/workbench/documents", headers=headers, json=body)


def _jpeg_bytes(color=(42, 91, 212)) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (64, 40), color).save(output, format="JPEG")
    return output.getvalue()


def _rows(data_root: Path, sql: str, params=()):
    """The rows of the owned database of the oracle."""
    connection = sqlite3.connect(data_root / "lvw.sqlite3")
    try:
        return connection.execute(sql, params).fetchall()
    finally:
        connection.close()


def _tables(data_root: Path) -> set[str]:
    return {row[0] for row in _rows(data_root, "SELECT name FROM sqlite_master WHERE type='table'")}


def _state(data_root: Path) -> dict:
    """The structure, the journal mode and the row counts of the database."""
    connection = sqlite3.connect(data_root / "lvw.sqlite3")
    try:
        tables = sorted(row[0] for row in
                        connection.execute("SELECT name FROM sqlite_master WHERE type='table'"))
        journal = connection.execute("PRAGMA journal_mode").fetchone()[0]
        counts = {}
        for table in tables:
            if table.startswith("sqlite_"):
                continue
            counts[table] = connection.execute("SELECT count(*) FROM %s" % table).fetchone()[0]
        return {"tables": tables, "journal": journal, "counts": counts}
    finally:
        connection.close()


def _history_state(root: Path) -> dict:
    """The rows of the workbench and of the canonical history.

    The state is compared before and after a failed transaction, so the
    oracle never depends on a hardcoded number of rows.
    """
    return {
        "snapshots": _rows(root, "SELECT revision_id, shot_id, payload_sha256 FROM workbench_snapshot "
                                  "ORDER BY revision_id"),
        "revisions": _rows(root, "SELECT id, shot_id, parent_id, author FROM prompt_revision ORDER BY id"),
        "heads": _rows(root, "SELECT shot_id, revision_id, etag FROM workbench_head ORDER BY shot_id"),
        "shots": _rows(root, "SELECT id, title, head_revision_id, etag FROM shot ORDER BY id"),
        "idempotency": _rows(root, "SELECT scope, key, payload_sha256, response_ref "
                                   "FROM idempotency_record ORDER BY scope, key"),
    }


def _malformed_feature(path: Path) -> None:
    """A feature with the right names and the wrong semantics.

    The tables carry the right columns and the right constraints and the
    immutable triggers are NO OPS: the names are the frozen ones and the
    behaviour is not.
    """
    connection = sqlite3.connect(path)
    connection.executescript(
        "CREATE TABLE workbench_schema_version(version INTEGER PRIMARY KEY "
        "CHECK(version=1), applied_at TEXT NOT NULL);"
        "INSERT INTO workbench_schema_version VALUES(1, 'before');"
        "CREATE TABLE workbench_snapshot(revision_id TEXT PRIMARY KEY "
        "REFERENCES prompt_revision(id), shot_id TEXT NOT NULL REFERENCES shot(id), "
        "payload_json TEXT NOT NULL, payload_sha256 TEXT NOT NULL, created_at TEXT NOT NULL, "
        "UNIQUE(shot_id,revision_id));"
        "CREATE INDEX ix_workbench_snapshot_shot ON workbench_snapshot(shot_id,created_at,revision_id);"
        "CREATE TRIGGER workbench_snapshot_no_update BEFORE UPDATE ON workbench_snapshot "
        "BEGIN SELECT 1; END;"
        "CREATE TRIGGER workbench_snapshot_no_delete BEFORE DELETE ON workbench_snapshot "
        "BEGIN SELECT 1; END;"
        "CREATE TABLE workbench_head(shot_id TEXT PRIMARY KEY REFERENCES shot(id), "
        "revision_id TEXT NOT NULL, etag TEXT NOT NULL, created_at TEXT NOT NULL, "
        "updated_at TEXT NOT NULL, FOREIGN KEY(shot_id,revision_id) "
        "REFERENCES workbench_snapshot(shot_id,revision_id));")
    connection.commit()
    connection.close()


def _local_ref(reference: str) -> str:
    """One reference of the frozen contracts, rewritten to the local registry."""
    if reference.startswith("../../openapi.json#/components/schemas/"):
        return "#/$defs/" + reference.rsplit("/", 1)[1]
    if reference.startswith("#/components/schemas/"):
        return "#/$defs/" + reference.rsplit("/", 1)[1]
    return reference


def _local_refs(value):
    """Rewrite every reference of the frozen contracts to the local registry.

    The overlay names the canonical definitions with the external path
    ../../openapi.json#/components/schemas/X and the canonical
    definitions name each other with #/components/schemas/X.  Both
    become #/$defs/X of ONE local registry, so the validation is
    complete and fully offline: there is no network resolver and no
    definition of the implementation.
    """
    if isinstance(value, dict):
        return {key: (_local_ref(item) if key == "$ref" and isinstance(item, str)
                      else _local_refs(item))
                for key, item in value.items()}
    if isinstance(value, list):
        return [_local_refs(item) for item in value]
    return value


def _validate_document(payload: dict) -> None:
    """Validate one document against the frozen workbench overlay.

    The registry carries EVERY canonical definition of the frozen
    contract, so the nested references resolve offline and the nested
    constraints are really checked.
    """
    from jsonschema import Draft202012Validator
    canonical = {name: _local_refs(value)
                 for name, value in CANONICAL_OPENAPI["components"]["schemas"].items()}
    overlay = {name: _local_refs(value) for name, value in OVERLAY["$defs"].items()}
    document = {"$ref": "#/$defs/Document", "$defs": {**canonical, **overlay}}
    Draft202012Validator(document).validate(payload)


def _live_run(service, *, media_sha: str, spec: dict, media_ref_id: str | None = None,
              attempt: str = "att_1",
              result_ref: str = "run_1", run_id: str = "run_1"):
    """A succeeded and released run and its job, in the real analysis service."""
    run = ModelRun(
        id=run_id, job_id="job_1", attempt_id=attempt, model_tag="gemma4:26b", model_digest=None,
        status="succeeded", input_sha256=media_sha, template_sha256="template",
        config_sha256="config", raw_response='{"message": {"content": "{}"}}',
        parsed_spec=PromptSpec(**spec), error_code=None, frames=[])
    job = Job(
        id="job_1", kind="analyze", status="succeeded", resource_state="released",
        attempt_id=attempt, cancel_epoch=0, progress_done=1, progress_total=1,
        result_ref=result_ref, error_code=None)
    service.runs[run_id] = run
    service.jobs["job_1"] = job
    if media_ref_id is not None:
        # The analysis service registers the run AND the media reference it
        # consumed in the same step, so the workbench can bind an adoption to
        # the business asset of that run. A fixture that registers only the
        # run does not describe what the service really knows, and the
        # workbench then refuses an adoption that production accepts.
        service._run_media_ref_ids[run_id] = media_ref_id
    return run, job


# -- the oracles ------------------------------------------------------------
def test_uw01_six_editor_fields_survive_a_real_save(tmp_path):
    """UW01: the six fields, the metadata and the mode are stored, without a model."""
    root = tmp_path / "data"
    provider = ForbiddenProvider()
    client, _ = _client(root, provider=provider)
    editor = _editor()
    response = _save(client, _body("六字段文稿", editor=editor))
    assert response.status_code == 201, response.text
    document = response.json()["data"]
    assert document["editor"] == editor
    assert document["shot"]["title"] == "六字段文稿"
    assert document["shot"]["media_ref_id"] is None
    assert document["shot"]["spec"]["mode"] == "realistic"
    _validate_document(document)

    stored = _rows(root, "SELECT payload_json, payload_sha256 FROM workbench_snapshot")
    assert len(stored) == 1
    payload = json.loads(stored[0][0])
    assert payload["editor"] == editor
    assert payload["editor"]["imagePrompt"] == "image marker"
    assert payload["editor"]["videoPrompt"] == "video marker"
    assert payload["editor"]["tags"] == "tag marker, second"
    expected = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                         ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    assert stored[0][1] == expected
    assert provider.calls == 0


def test_uw02_a_restart_lists_and_reloads_the_same_document(tmp_path):
    """UW02: the document survives a restart of the service and of the browser."""
    root = tmp_path / "data"
    client, _ = _client(root)
    created_response = _save(client, _body("重开文稿", spec=_spec(locked=["text_zh"])))
    assert created_response.status_code == 201, created_response.text
    created = created_response.json()["data"]

    restarted, _ = _client(root)
    page = restarted.get("/api/v1/workbench/documents")
    assert page.status_code == 200
    items = page.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["shot"]["id"] == created["shot"]["id"]
    assert items[0]["shot"]["title"] == "重开文稿"

    reloaded = restarted.get("/api/v1/workbench/documents/%s" % created["shot"]["id"])
    assert reloaded.status_code == 200
    document = reloaded.json()["data"]
    assert document["editor"] == _editor()
    assert document["etag"] == created["etag"]
    assert document["shot"]["head_revision_id"] == created["revision"]["id"]
    assert document["shot"]["spec"]["locked_fields"] == ["text_zh"]
    assert document["shot"]["spec"]["technical"]["camera_motion"] == "固定"
    assert document["shot"]["spec"]["mode"] == "realistic"


def test_uw03_the_history_is_immutable_and_a_restore_creates_a_new_revision(tmp_path):
    """UW03: an old version keeps its bytes and an explicit restore adds a revision."""
    root = tmp_path / "data"
    client, _ = _client(root)
    first_response = _save(client, _body("第一版", editor={**_editor(), "naturalZh": "第一版文字"}),
                           key="save-a")
    assert first_response.status_code == 201, first_response.text
    first = first_response.json()["data"]
    second_response = _save(client, _body("第二版", editor={**_editor(), "naturalZh": "第二版文字"}),
                            key="save-b", shot_id=first["shot"]["id"], if_match=first["etag"])
    assert second_response.status_code == 200, second_response.text
    second = second_response.json()["data"]

    history = client.get("/api/v1/workbench/documents/%s/revisions" % first["shot"]["id"])
    assert history.status_code == 200
    items = history.json()["data"]["items"]
    assert len(items) == 2
    assert {item["revision"]["id"] for item in items} == {first["revision"]["id"],
                                                         second["revision"]["id"]}

    stored = _rows(root, "SELECT revision_id, payload_json, payload_sha256 FROM workbench_snapshot "
                         "ORDER BY created_at, revision_id")
    assert len(stored) == 2
    old = [row for row in stored if row[0] == first["revision"]["id"]][0]
    assert json.loads(old[1])["editor"]["naturalZh"] == "第一版文字"

    restored_response = _save(client, _body("第一版", editor={**_editor(), "naturalZh": "第一版文字"}),
                              key="save-c", shot_id=first["shot"]["id"], if_match=second["etag"])
    assert restored_response.status_code == 200, restored_response.text
    restored = restored_response.json()["data"]
    assert restored["revision"]["id"] != first["revision"]["id"]
    assert restored["revision"]["parent_id"] == second["revision"]["id"]
    assert restored["shot"]["head_revision_id"] == restored["revision"]["id"]

    after = _rows(root, "SELECT revision_id, payload_json, payload_sha256 FROM workbench_snapshot "
                        "WHERE revision_id=?", (first["revision"]["id"],))
    assert after[0][1] == old[1]
    assert after[0][2] == old[2]

    connection = sqlite3.connect(root / "lvw.sqlite3")
    try:
        with pytest.raises(sqlite3.IntegrityError, match="IMMUTABLE_WORKBENCH_SNAPSHOT"):
            connection.execute("UPDATE workbench_snapshot SET payload_json='{}' WHERE revision_id=?",
                               (first["revision"]["id"],))
        with pytest.raises(sqlite3.IntegrityError, match="IMMUTABLE_WORKBENCH_SNAPSHOT"):
            connection.execute("DELETE FROM workbench_snapshot WHERE revision_id=?",
                               (first["revision"]["id"],))
    finally:
        connection.rollback()
        connection.close()


def test_uw04_a_failed_write_a_stale_token_and_a_replay(tmp_path):
    """UW04: the identity of a save, its rollback and its replay are exact."""
    root = tmp_path / "data"
    faulty = AuthorizerDatabase(root / "lvw.sqlite3")
    client, _ = _client(root, database=faulty)
    first_response = _save(client, _body("原始文稿"), key="save-a")
    assert first_response.status_code == 201, first_response.text
    first = first_response.json()["data"]

    # A second document, for the identity of the operations.
    other_response = _save(client, _body("另一份文稿"), key="save-b")
    assert other_response.status_code == 201
    other = other_response.json()["data"]

    # The state of the database before the denied write is the state
    # that the failed transaction must leave behind.
    before_failure = _history_state(root)
    faulty.deny = "insert_snapshot"
    failed = _save(client, _body("会失败的文稿", editor={**_editor(), "naturalZh": "失败文字"}),
                   key="save-c", shot_id=first["shot"]["id"], if_match=first["etag"])
    assert failed.status_code == 503
    faulty.deny = None

    # The rollback covers the head, the history AND the idempotency: the
    # rows of the database are exactly the rows before the failure.
    assert _history_state(root) == before_failure
    current = client.get("/api/v1/workbench/documents/%s" % first["shot"]["id"]).json()["data"]
    assert current["etag"] == first["etag"]
    assert current["editor"] == _editor()
    assert current["shot"]["head_revision_id"] == first["revision"]["id"]
    assert current["shot"]["title"] == "原始文稿"

    stale = _save(client, _body("过期令牌"), key="save-d", shot_id=first["shot"]["id"],
                  if_match='"workbench:%s"' % ("0" * 64))
    assert stale.status_code == 412
    assert stale.json()["error"]["code"] == "ETAG_MISMATCH"

    # The same key on another document is a conflict and never the
    # answer of the first operation.
    crossed = _save(client, _body("原始文稿"), key="save-a", shot_id=other["shot"]["id"],
                    if_match=other["etag"])
    assert crossed.status_code == 409
    assert crossed.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    # The same key with another method is a conflict as well: a PUT to
    # the first document with the key of the creation is another
    # operation, even with the original body and a valid token.
    crossed_method = _save(client, _body("原始文稿"), key="save-a",
                           shot_id=first["shot"]["id"], if_match=first["etag"])
    assert crossed_method.status_code == 409
    assert crossed_method.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert _history_state(root) == before_failure

    # The replay of the ORIGINAL operation answers with its own
    # snapshot, even when the head has moved since.
    advanced = _save(client, _body("推进后的文稿"), key="save-e",
                     shot_id=first["shot"]["id"], if_match=first["etag"])
    assert advanced.status_code == 200
    after_advance = _history_state(root)
    assert len(after_advance["snapshots"]) == len(before_failure["snapshots"]) + 1
    assert len(after_advance["revisions"]) == len(before_failure["revisions"]) + 1
    replay = _save(client, _body("原始文稿"), key="save-a")
    assert replay.status_code == 201
    assert replay.json()["data"]["etag"] == first["etag"]
    assert replay.json()["data"]["revision"]["id"] == first["revision"]["id"]
    # The replay adds no row at all.
    assert _history_state(root) == after_advance

    # A replay without its own precondition is not a replay.
    missing = client.put("/api/v1/workbench/documents/%s" % first["shot"]["id"],
                         headers={"Idempotency-Key": "save-a", "X-LVW-Control": "local-ui"},
                         json=_body("原始文稿"))
    assert missing.status_code == 428
    assert missing.json()["error"]["code"] == "PRECONDITION_REQUIRED"

    conflict = _save(client, _body("另一个文稿"), key="save-a")
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    # The conflict adds no row at all.
    assert _history_state(root) == after_advance

    # A row of an earlier candidate carries no operation identity: the
    # replay of it fails closed, the row is never rewritten and its
    # document stays readable.
    legacy = hashlib.sha256(json.dumps(_body("原始文稿"), sort_keys=True, separators=(",", ":"),
                                         ensure_ascii=False).encode("utf-8")).hexdigest()
    connection = sqlite3.connect(root / "lvw.sqlite3")
    connection.execute("INSERT INTO idempotency_record(scope, key, payload_sha256, response_ref) "
                       "VALUES('workbench.save','legacy-key',?,?)",
                       (legacy, first["revision"]["id"]))
    connection.commit()
    connection.close()
    legacy_replay = _save(client, _body("原始文稿"), key="legacy-key")
    assert legacy_replay.status_code == 409
    assert legacy_replay.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert _rows(root, "SELECT payload_sha256 FROM idempotency_record WHERE key='legacy-key'") == [(legacy,)]
    assert client.get("/api/v1/workbench/documents/%s" % first["shot"]["id"]).status_code == 200

    # The submitted metadata is persisted with the revision and it
    # survives the reload.
    renamed = _save(client, _body("改名后的文稿"), key="save-f",
                    shot_id=first["shot"]["id"], if_match=advanced.json()["data"]["etag"])
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["data"]["shot"]["title"] == "改名后的文稿"
    reloaded = client.get("/api/v1/workbench/documents/%s" % first["shot"]["id"]).json()["data"]
    assert reloaded["shot"]["title"] == "改名后的文稿"
    assert reloaded["editor"] == _editor()


def test_uw05_the_model_source_is_verified_and_kept(tmp_path):
    """UW05: the source is verified by the server and its lineage is honest."""
    root = tmp_path / "data"
    client, app = _client(root)
    payload = _jpeg_bytes()
    uploaded = client.post("/api/v1/media", headers={"Idempotency-Key": "media-1"},
                           files={"file": ("shot.jpg", payload, "image/jpeg")})
    assert uploaded.status_code == 201, uploaded.text
    media = uploaded.json()["data"]
    other_media = client.post("/api/v1/media", headers={"Idempotency-Key": "media-2"},
                              files={"file": ("other.jpg", _jpeg_bytes((200, 30, 90)),
                                              "image/jpeg")}).json()["data"]

    base = _spec("模型看到的蓝色方块")
    service = app.state.analysis
    run, job = _live_run(service, media_sha=media["sha256"], media_ref_id=media["id"], spec=base)
    editor = {"naturalZh": base["text_zh"], "naturalEn": base["text_en"],
              "imagePrompt": base["text_en"],
              "videoPrompt": "\n".join([part for part in (base["text_en"],
                                                         base["technical"]["camera_motion"],
                                                         base["technical"]["subject_action"])
                                        if part]),
              "negative": base["negative"], "tags": ", ".join(base["tags"])}

    adopted = _save(client, _body("采纳文稿", media_ref_id=media["id"], spec=base, editor=editor,
                                  source={"kind": "model_adopted", "model_run_id": "run_1",
                                          "origin_revision_id": None}),
                    key="save-a")
    assert adopted.status_code == 201, adopted.text
    document = adopted.json()["data"]
    assert document["revision"]["author"] == "model_adopted"
    assert document["revision"]["source_run_id"] == "run_1"
    assert document["source"]["model_run"]["id"] == "run_1"
    assert document["source"]["model_run"]["raw_response"] == run.raw_response
    assert document["source"]["job"]["resource_state"] == "released"
    assert document["source"]["origin_revision_id"] == document["revision"]["id"]
    assert len(_rows(root, "SELECT id FROM prompt_revision")) == 1

    canonical = client.get("/api/v1/prompts/revisions/%s" % document["revision"]["id"])
    assert canonical.status_code == 200
    assert canonical.json()["data"]["source_run_id"] == "run_1"

    # The adopted base is accessible in the history with its own author.
    history = client.get("/api/v1/workbench/documents/%s/revisions" % document["shot"]["id"])
    assert history.status_code == 200
    items = history.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["revision"]["author"] == "model_adopted"
    assert items[0]["revision"]["source_run_id"] == "run_1"

    edited = _save(client, _body("人工改写", media_ref_id=media["id"],
                                 spec={**base, "text_zh": "人工改写的文字"},
                                 editor={**editor, "naturalZh": "人工改写的文字"}),
                   key="save-b", shot_id=document["shot"]["id"], if_match=document["etag"])
    assert edited.status_code == 200, edited.text
    manual = edited.json()["data"]
    assert manual["revision"]["author"] == "human"
    assert manual["revision"]["parent_id"] == document["revision"]["id"]
    assert manual["source"]["model_run"]["id"] == "run_1"
    assert manual["source"]["origin_revision_id"] == document["revision"]["id"]
    assert len(_rows(root, "SELECT id FROM prompt_revision")) == 2

    refused = _save(client, _body("无来源", spec=base, editor=editor,
                                  source={"kind": "model_adopted", "model_run_id": "run_missing",
                                          "origin_revision_id": None}),
                    key="save-c")
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "SOURCE_BINDING_INVALID"
    assert len(_rows(root, "SELECT id FROM prompt_revision")) == 2

    # An adoption without a media is refused: the saved media reference
    # is required and the checks are never skipped for a null media.
    without_media = _save(client, _body("无媒体", spec=base, editor=editor,
                                        source={"kind": "model_adopted", "model_run_id": "run_1",
                                                "origin_revision_id": None}),
                          key="save-d0")
    assert without_media.status_code == 422
    assert without_media.json()["error"]["code"] == "SOURCE_BINDING_INVALID"
    assert len(_rows(root, "SELECT id FROM prompt_revision")) == 2

    # A media that is not the media of the run is refused without a write.
    wrong_media = _save(client, _body("错媒体", media_ref_id=other_media["id"], spec=base,
                                      editor=editor,
                                      source={"kind": "model_adopted", "model_run_id": "run_1",
                                              "origin_revision_id": None}),
                        key="save-d")
    assert wrong_media.status_code == 422
    assert wrong_media.json()["error"]["code"] == "SOURCE_BINDING_INVALID"
    assert len(_rows(root, "SELECT id FROM prompt_revision")) == 2

    # A job whose result is not the run is refused without a write.
    service.jobs["job_1"] = job.model_copy(update={"result_ref": "run_other"})
    wrong_result = _save(client, _body("错结果", media_ref_id=media["id"], spec=base, editor=editor,
                                       source={"kind": "model_adopted", "model_run_id": "run_1",
                                               "origin_revision_id": None}),
                         key="save-e")
    assert wrong_result.status_code == 422
    assert wrong_result.json()["error"]["code"] == "SOURCE_BINDING_INVALID"
    assert len(_rows(root, "SELECT id FROM prompt_revision")) == 2

    # An attempt that does not match is refused without a write.
    service.jobs["job_1"] = job.model_copy(update={"attempt_id": "att_other"})
    wrong_attempt = _save(client, _body("错尝试", media_ref_id=media["id"], spec=base, editor=editor,
                                        source={"kind": "model_adopted", "model_run_id": "run_1",
                                                "origin_revision_id": None}),
                          key="save-f")
    assert wrong_attempt.status_code == 422
    assert wrong_attempt.json()["error"]["code"] == "SOURCE_BINDING_INVALID"
    assert len(_rows(root, "SELECT id FROM prompt_revision")) == 2

    # The job of the run is restored before the next adoption.
    service.jobs["job_1"] = job

    # A second document adopts the same run: it binds the media of the
    # run, because an adoption without a saved media is refused.
    foreign = _save(client, _body("另一文档", media_ref_id=media["id"], spec=base, editor=editor,
                                  source={"kind": "model_adopted", "model_run_id": "run_1",
                                          "origin_revision_id": None}),
                    key="save-g")
    assert foreign.status_code == 201, foreign.text
    foreign_id = foreign.json()["data"]["revision"]["id"]

    # An origin of another document is refused without a write.
    cross = _save(client, _body("跨文档", media_ref_id=media["id"], spec=base, editor=editor,
                                source={"kind": "model_adopted", "model_run_id": "run_1",
                                        "origin_revision_id": foreign_id}),
                  key="save-h", shot_id=document["shot"]["id"], if_match=manual["etag"])
    assert cross.status_code == 422
    assert cross.json()["error"]["code"] == "SOURCE_BINDING_INVALID"
    assert len(_rows(root, "SELECT id FROM prompt_revision")) == 3

    # The explicit offline reuse of a validated capture after a restart.
    restarted, _ = _client(root)
    offline = _save(restarted, _body("离线再存", media_ref_id=media["id"],
                                     spec={**base, "text_zh": "离线修改"},
                                     editor={**editor, "naturalZh": "离线修改"},
                                     source={"kind": "model_adopted", "model_run_id": "run_1",
                                             "origin_revision_id": document["revision"]["id"]}),
                     key="save-i", shot_id=document["shot"]["id"], if_match=manual["etag"])
    assert offline.status_code == 200, offline.text
    assert offline.json()["data"]["source"]["model_run"]["id"] == "run_1"
    assert offline.json()["data"]["source"]["origin_revision_id"] == document["revision"]["id"]
    assert offline.json()["data"]["revision"]["parent_id"] == manual["revision"]["id"]


def test_uw06_the_independent_fields_survive_the_round_trip(tmp_path):
    """UW06: the image prompt, the video prompt and the tags text are lossless."""
    root = tmp_path / "data"
    client, _ = _client(root)
    editor = {"naturalZh": "中文，逗号与\"引号\"", "naturalEn": "english, with comma",
              "imagePrompt": "图像专用，保留逗号", "videoPrompt": "视频专用\n第二行",
              "negative": "负向，保留", "tags": "tag one, tag two ,tag three"}
    saved_response = _save(client, _body("往返文稿", editor=editor))
    assert saved_response.status_code == 201, saved_response.text
    document = saved_response.json()["data"]

    reloaded = client.get("/api/v1/workbench/documents/%s" % document["shot"]["id"]).json()["data"]
    assert reloaded["editor"] == editor
    stored = _rows(root, "SELECT payload_json FROM workbench_snapshot")
    assert json.loads(stored[0][0])["editor"] == editor
    assert reloaded["shot"]["spec"]["tags"] == ["tag one", "tag two", "tag three"]
    assert reloaded["shot"]["spec"]["text_zh"] == editor["naturalZh"]
    assert reloaded["shot"]["spec"]["negative"] == editor["negative"]
    assert reloaded["shot"]["spec"]["locked_fields"] == []


def test_uw07_the_canonical_surface_is_unchanged(tmp_path):
    """UW07: the canonical DTOs and the canonical rules stay as they are."""
    root = tmp_path / "data"
    client, _ = _client(root)
    compatible_response = _save(client, _body("兼容文稿"))
    assert compatible_response.status_code == 201, compatible_response.text
    document = compatible_response.json()["data"]

    shot = client.get("/api/v1/shots/%s" % document["shot"]["id"])
    assert shot.status_code == 200
    assert set(shot.json()["data"]) == {"id", "title", "media_ref_id", "spec", "etag",
                                        "head_revision_id"}
    assert shot.headers["ETag"] == document["shot"]["etag"]

    refused = client.post("/api/v1/prompts/revisions",
                          headers={"Idempotency-Key": "canonical-1", "If-Match": shot.headers["ETag"]},
                          json={"shot_id": document["shot"]["id"], "parent_id": None,
                                "author": "model_adopted", "spec_snapshot": _spec()})
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "MODEL_ADOPTION_REQUIRES_BOUND_RUN"

    paths = set(client.app.openapi()["paths"])
    assert "/api/v1/workbench/documents" in paths
    assert "/api/v1/scenes/{id}" not in paths
    assert "/api/v1/jobs/shot-batches" not in paths


def test_uw08_the_feature_installs_and_fails_closed(tmp_path):
    """UW08: the feature is additive, atomic and a malformed one is refused."""
    root = tmp_path / "data"
    client, _ = _client(root)
    assert _save(client, _body("结构文稿")).status_code == 201
    tables = _tables(root)
    assert {"workbench_schema_version", "workbench_snapshot", "workbench_head"} <= tables
    assert not any("fts" in name.lower() for name in tables)
    assert _rows(root, "SELECT version FROM workbench_schema_version")[0][0] == 1

    # The installation of the feature on an existing core is additive.
    existing = tmp_path / "existing"
    existing.mkdir()
    core_client, _ = _client(existing)
    core = core_client.post("/api/v1/shots", headers={"Idempotency-Key": "core-1"},
                             json={"title": "核心文稿", "media_ref_id": None, "spec": _spec()})
    assert core.status_code == 201
    before = _state(existing)
    assert "workbench_snapshot" not in before["tables"]
    client, _ = _client(existing)
    assert client.get("/api/v1/workbench/documents").status_code == 200
    after = _state(existing)
    assert after["counts"]["shot"] == before["counts"]["shot"]
    assert "workbench_snapshot" in after["tables"]

    # A malformed feature with the right names is refused BEFORE any
    # persistent change of the database.
    malformed = tmp_path / "malformed"
    malformed.mkdir()
    core_client, _ = _client(malformed)
    core_client.post("/api/v1/shots", headers={"Idempotency-Key": "core-1"},
                     json={"title": "核心文稿", "media_ref_id": None, "spec": _spec()})
    _malformed_feature(malformed / "lvw.sqlite3")
    frozen = _state(malformed)
    client, _ = _client(malformed)
    refused = client.get("/api/v1/workbench/documents")
    assert refused.status_code == 503
    assert refused.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    assert _state(malformed) == frozen

    # A FIRST WRITE against a malformed feature is refused and the
    # database keeps its data, its schema and its journal.
    write_root = tmp_path / "malformed-write"
    write_root.mkdir()
    core_client, _ = _client(write_root)
    core_client.post("/api/v1/shots", headers={"Idempotency-Key": "core-1"},
                     json={"title": "核心文稿", "media_ref_id": None, "spec": _spec()})
    _malformed_feature(write_root / "lvw.sqlite3")
    frozen_write = _state(write_root)
    client, _ = _client(write_root)
    refused_write = _save(client, _body("会被拒绝的文稿"))
    assert refused_write.status_code == 503
    assert refused_write.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    assert _state(write_root) == frozen_write

    # The installation of the feature rolls back an injected DDL failure.
    # The marker table is created FIRST and the failure comes after it,
    # so the rollback of the prior DDL is proven and not a failure
    # before any feature write.
    fault = tmp_path / "fault"
    faulty = AuthorizerDatabase(fault / "lvw.sqlite3", deny="create_workbench_snapshot")
    core_client, _ = _client(fault, database=faulty)
    core = core_client.post("/api/v1/shots", headers={"Idempotency-Key": "core-1"},
                            json={"title": "核心文稿", "media_ref_id": None, "spec": _spec()})
    assert core.status_code == 201, core.text
    before_fault = _state(fault)
    client, _ = _client(fault, database=faulty)
    response = _save(client, _body("安装失败"))
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    # No residual feature object survives the rollback.
    assert "workbench_schema_version" not in _tables(fault)
    assert "workbench_snapshot" not in _tables(fault)
    assert "workbench_head" not in _tables(fault)
    assert _state(fault) == before_fault

    # A partial feature is refused and it is never completed silently.
    partial = tmp_path / "partial"
    partial.mkdir()
    core_client, _ = _client(partial)
    core_client.post("/api/v1/shots", headers={"Idempotency-Key": "core-1"},
                     json={"title": "核心文稿", "media_ref_id": None, "spec": _spec()})
    connection = sqlite3.connect(partial / "lvw.sqlite3")
    connection.execute("CREATE TABLE workbench_schema_version(version INTEGER PRIMARY KEY, "
                       "applied_at TEXT NOT NULL)")
    connection.execute("INSERT INTO workbench_schema_version VALUES(1, 'before')")
    connection.commit()
    connection.close()
    client, _ = _client(partial)
    refused = client.get("/api/v1/workbench/documents")
    assert refused.status_code == 503
    assert refused.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    assert "workbench_snapshot" not in _tables(partial)

    fresh = tmp_path / "fresh"
    client, _ = _client(fresh)
    assert client.get("/api/v1/workbench/documents?limit=0").status_code == 422
    assert client.get("/api/v1/workbench/documents?limit=101").status_code == 422
    assert client.get("/api/v1/workbench/documents?cursor=not-a-cursor").status_code == 422
