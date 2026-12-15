"""The focused obligations RW15 to RW20 of the correction batch 03.

The findings R1-WB-15 to R1-WB-20 of the independent review 03 are the
code path defects of the product candidate and the corrected source closes
them.  Every oracle drives the PUBLIC FastAPI routes in process against a
REAL SQLite database in a fresh owned scratch root: the database, the
repositories, the shots and the revisions are never faked and the negative
database faults are real SQLite behaviours.

The original PP16, UW8 and AR12 nodes stay intact and are not touched by
this module.

The module is SOURCE ONLY until the root binds the exact candidate and the
exact nodes: every oracle below is NOT_RUN.
"""
from __future__ import annotations

import io
import json
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.config import Settings
from app.main import create_app
from app.models import Job, ModelRun, PromptSpec
from app.storage import CORE_SCHEMA, PRIVATE_SCHEMA, REVISION_TRIGGERS

ROOT = Path(__file__).resolve().parents[2]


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


# -- the helpers -----------------------------------------------------------
def _client(data_root: Path, *, provider=None, runtime=None, database=None):
    """One app of the public routes over an owned scratch root."""
    app = create_app(Settings.local(data_root=data_root),
                     provider=provider or ForbiddenProvider(),
                     runtime=runtime or ForbiddenRuntime(),
                     database=database)
    return TestClient(app), app


def _spec(text: str = "画面中央的钴蓝色方块", *, tags=("钴蓝",), mode="realistic"):
    return {"schema_version": "lvw.prompt/1", "mode": mode,
            "domains": {"observation": [text], "inference": [], "user_evidence": [],
                        "creative_intent": [], "unknowns": []},
            "technical": {"duration_seconds": None, "aspect_ratio": "16:9", "fps_intent": None,
                          "camera_motion": "固定", "subject_action": "静止", "lighting": "柔光",
                          "composition": "居中", "style_notes": "", "beats": []},
            "locked_fields": [], "text_zh": text, "text_en": "Cobalt square",
            "tags": list(tags), "negative": "模糊", "template_id": "lvw-r1a-image",
            "template_version": "1.0.0"}


def _editor():
    return {"naturalZh": "中文标记", "naturalEn": "english marker", "imagePrompt": "image marker",
            "videoPrompt": "video marker", "negative": "negative marker",
            "tags": "tag marker, second"}


def _machine_editor(spec):
    return {"naturalZh": spec["text_zh"], "naturalEn": spec["text_en"],
            "imagePrompt": spec["text_en"],
            "videoPrompt": "\n".join([part for part in (spec["text_en"],
                                                       spec["technical"]["camera_motion"],
                                                       spec["technical"]["subject_action"])
                                      if part]),
            "negative": spec["negative"], "tags": ", ".join(spec["tags"])}


def _body(title="文稿", *, media_ref_id=None, spec=None, editor=None, source=None,
          restore_from_revision_id=None):
    body = {"title": title, "media_ref_id": media_ref_id,
            "spec": spec if spec is not None else _spec(),
            "editor": editor if editor is not None else _editor(),
            "source": source or {"kind": "manual", "model_run_id": None,
                                  "origin_revision_id": None}}
    if restore_from_revision_id is not None:
        body["restore_from_revision_id"] = restore_from_revision_id
    return body


def _save(client, body, *, key="save-1", shot_id=None, if_match=None):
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
    connection = sqlite3.connect(data_root / "lvw.sqlite3")
    try:
        return connection.execute(sql, params).fetchall()
    finally:
        connection.close()


def _state(data_root: Path) -> dict:
    connection = sqlite3.connect(data_root / "lvw.sqlite3")
    try:
        tables = sorted(row[0] for row in
                        connection.execute("SELECT name FROM sqlite_master WHERE type='table'"))
        objects = sorted((row[0], row[1]) for row in
                         connection.execute("SELECT name, type FROM sqlite_master"))
        journal = connection.execute("PRAGMA journal_mode").fetchone()[0]
        counts = {}
        for table in tables:
            if table.startswith("sqlite_"):
                continue
            counts[table] = connection.execute("SELECT count(*) FROM %s" % table).fetchone()[0]
        return {"tables": tables, "objects": objects, "journal": journal, "counts": counts}
    finally:
        connection.close()


def _live_run(service, *, media_sha: str, spec: dict, media_ref_id: str | None = None,
              attempt: str = "att_1",
              result_ref: str = "run_1", run_id: str = "run_1"):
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


def _core_database(root: Path, *, statements=None, extra="") -> None:
    """A complete and supported version 1 core, in the DELETE journal mode."""
    root.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(root / "lvw.sqlite3")
    try:
        if statements is None:
            statements = CORE_SCHEMA + PRIVATE_SCHEMA + REVISION_TRIGGERS
        for statement in statements:
            connection.execute(statement)
        connection.execute("INSERT INTO schema_version(version, applied_at) VALUES(1, 'before')")
        if extra:
            connection.executescript(extra)
        connection.commit()
    finally:
        connection.close()


def _adopted_document(client, app, root: Path, *, tags=("钴蓝",), edit=True):
    """A document with an adopted base and, optionally, a later human edit."""
    payload = _jpeg_bytes()
    uploaded = client.post("/api/v1/media", headers={"Idempotency-Key": "media-1"},
                           files={"file": ("shot.jpg", payload, "image/jpeg")})
    media = uploaded.json()["data"]
    base = _spec("模型看到的蓝色方块", tags=tags)
    _live_run(app.state.analysis, media_sha=media["sha256"], media_ref_id=media["id"], spec=base)
    editor = _machine_editor(base)
    adopted = _save(client, _body("采纳文稿", media_ref_id=media["id"], spec=base, editor=editor,
                                  source={"kind": "model_adopted", "model_run_id": "run_1",
                                          "origin_revision_id": None}),
                    key="save-a").json()["data"]
    edited = adopted
    if edit:
        edited = _save(client, _body("人工改写", media_ref_id=media["id"],
                                     spec={**base, "text_zh": "人工改写的文字"},
                                     editor={**editor, "naturalZh": "人工改写的文字"}),
                       key="save-b", shot_id=adopted["shot"]["id"],
                       if_match=adopted["etag"]).json()["data"]
    return {"media": media, "base": base, "editor": editor, "adopted": adopted, "edited": edited}


# -- RW15: the destination identity decides the source intent ----------------
def test_rw15_a_copied_document_rebases_the_adoption_and_leaves_the_original(tmp_path):
    """RW15: the copy of a model derived document keeps its own local origin."""
    root = tmp_path / "data"
    client, app = _client(root)
    state = _adopted_document(client, app, root)
    adopted, edited = state["adopted"], state["edited"]

    # The COPY of the current draft: an EXPLICIT model source with the run
    # and the origin of the verified capture of the document.
    copy = _save(client, _body("复制的文稿", media_ref_id=state["media"]["id"], spec=state["base"],
                                editor=state["editor"],
                                source={"kind": "model_adopted", "model_run_id": "run_1",
                                        "origin_revision_id": adopted["revision"]["id"]}),
                  key="save-copy")
    assert copy.status_code == 201, copy.text
    copied = copy.json()["data"]
    assert copied["shot"]["id"] != adopted["shot"]["id"]
    # The copy has its OWN local adopted base and it never inherits the
    # origin of the other document.
    assert copied["revision"]["author"] == "model_adopted", copied["revision"]
    assert copied["source"]["origin_revision_id"] == copied["revision"]["id"]
    assert copied["source"]["origin_revision_id"] != adopted["revision"]["id"]
    assert copied["source"]["model_run"]["id"] == "run_1"
    assert copied["source"]["model_run"]["raw_response"]
    # The ORIGINAL document is untouched by the copy.
    original = client.get("/api/v1/workbench/documents/%s" % adopted["shot"]["id"]).json()["data"]
    assert original["revision"]["id"] == edited["revision"]["id"]
    assert original["source"]["origin_revision_id"] == adopted["revision"]["id"]
    assert len(_rows(root, "SELECT id FROM prompt_revision")) == 3


def test_rw15_a_source_less_manual_copy_stays_manual(tmp_path):
    """RW15: a source-less manual history copies into a manual document."""
    root = tmp_path / "data"
    client, _ = _client(root)
    manual = _save(client, _body("人工文稿"), key="save-a").json()["data"]
    copy = _save(client, _body("复制的文稿",
                               source={"kind": "manual", "model_run_id": None,
                                       "origin_revision_id": None}),
                  key="save-copy")
    assert copy.status_code == 201, copy.text
    copied = copy.json()["data"]
    assert copied["source"]["model_run"] is None, copied["source"]
    assert copied["source"]["origin_revision_id"] is None, copied["source"]
    assert copied["revision"]["author"] == "human"
    assert copied["shot"]["id"] != manual["shot"]["id"]


# -- RW16: the exact immutable revision is the canonical read authority ------
def test_rw16_the_canonical_and_the_workbench_reads_agree_on_a_restored_adoption(tmp_path):
    """RW16: the restored adopted revision names its run in BOTH route families."""
    root = tmp_path / "data"
    client, app = _client(root)
    state = _adopted_document(client, app, root)
    adopted, edited = state["adopted"], state["edited"]

    # The exact restore of the adopted base.
    restored = _save(client, _body("采纳文稿", media_ref_id=state["media"]["id"], spec=state["base"],
                                   editor=state["editor"],
                                   source={"kind": "model_adopted", "model_run_id": "run_1",
                                           "origin_revision_id": adopted["revision"]["id"]},
                                   restore_from_revision_id=adopted["revision"]["id"]),
                     key="save-restore", shot_id=edited["shot"]["id"], if_match=edited["etag"])
    assert restored.status_code == 200, restored.text
    revision = restored.json()["data"]["revision"]
    assert revision["author"] == "model_adopted", revision
    assert revision["id"] != adopted["revision"]["id"]
    assert revision["parent_id"] == edited["revision"]["id"]

    # The CANONICAL read of that revision names the run of the capture.
    canonical = client.get("/api/v1/prompts/revisions/%s" % revision["id"])
    assert canonical.status_code == 200, canonical.text
    assert canonical.json()["data"]["source_run_id"] == "run_1", canonical.json()["data"]

    # The WORKBENCH reads agree with it.
    detail = client.get("/api/v1/workbench/documents/%s" % edited["shot"]["id"]).json()["data"]
    assert detail["revision"]["id"] == revision["id"]
    assert detail["revision"]["source_run_id"] == "run_1"
    assert detail["source"]["origin_revision_id"] == adopted["revision"]["id"]
    history = client.get("/api/v1/workbench/documents/%s/revisions" % edited["shot"]["id"])
    assert history.status_code == 200, history.text
    items = history.json()["data"]["items"]
    restored_item = next(item for item in items if item["revision"]["id"] == revision["id"])
    assert restored_item["revision"]["source_run_id"] == "run_1"
    assert restored_item["source"]["origin_revision_id"] == adopted["revision"]["id"]

    # The old snapshots are immutable and they still carry their own bytes.
    stored = _rows(root, "SELECT revision_id, payload_json FROM workbench_snapshot ORDER BY revision_id")
    payloads = {row[0]: json.loads(row[1]) for row in stored}
    assert payloads[adopted["revision"]["id"]]["revision"]["author"] == "model_adopted"
    assert payloads[adopted["revision"]["id"]]["source"]["origin_revision_id"] == \
        adopted["revision"]["id"]


def test_rw16_a_canonical_read_never_installs_the_feature(tmp_path):
    """RW16: a canonical only read never writes and it never installs."""
    root = tmp_path / "data"
    client, _ = _client(root)
    created = _save(client, _body("核心文稿"), key="save-a")
    assert created.status_code == 201, created.text
    document = created.json()["data"]
    # A database WITHOUT the optional feature: the canonical read of a
    # revision must answer without installing anything.
    canonical_root = tmp_path / "canonical"
    canonical_root.mkdir()
    _core_database(canonical_root)
    canonical_client, _ = _client(canonical_root)
    shot = canonical_client.post("/api/v1/shots", headers={"Idempotency-Key": "core-1"},
                                 json={"title": "核心文稿", "media_ref_id": None, "spec": _spec()})
    assert shot.status_code == 201, shot.text
    before = _state(canonical_root)
    read = canonical_client.get("/api/v1/prompts/revisions/%s" % document["revision"]["id"])
    assert read.status_code == 404, read.text
    assert _state(canonical_root) == before
    assert "workbench_snapshot" not in _state(canonical_root)["tables"]


def test_rw16_an_unchanged_save_after_a_fresh_reopen_keeps_the_head(tmp_path):
    """RW16: the no-op save of a reopened document keeps the head and the author."""
    root = tmp_path / "data"
    client, app = _client(root)
    # The head of the document IS the adopted base: the unchanged save of
    # it must record nothing.
    state = _adopted_document(client, app, root, edit=False)
    adopted = state["adopted"]
    before = _rows(root, "SELECT id, author FROM prompt_revision ORDER BY id")
    reopened, _ = _client(root)
    current = reopened.get("/api/v1/workbench/documents/%s" % adopted["shot"]["id"]).json()["data"]
    unchanged = _save(reopened, _body("采纳文稿", media_ref_id=state["media"]["id"],
                                       spec=state["base"], editor=state["editor"]),
                      key="save-noop", shot_id=current["shot"]["id"], if_match=current["etag"])
    assert unchanged.status_code == 200, unchanged.text
    assert unchanged.json()["data"]["revision"]["id"] == current["revision"]["id"]
    assert unchanged.json()["data"]["revision"]["author"] == "model_adopted"
    assert _rows(root, "SELECT id, author FROM prompt_revision ORDER BY id") == before


# -- RW18: the identifier namespace of SQLite is ASCII case insensitive ------
def test_rw18_a_mixed_case_reserved_name_is_refused_before_any_change(tmp_path):
    """RW18: a mixed case spelling of a reserved name collides with it."""
    for index, spelling in enumerate(("WORKBENCH_SNAPSHOT", "Workbench_Snapshot",
                                      "IX_WORKBENCH_SNAPSHOT_SHOT")):
        root = tmp_path / ("data-%d" % index)
        _core_database(root, extra="CREATE VIEW %s AS SELECT 1 AS marker;" % spelling
                       if spelling.startswith(("WORKBENCH", "Workbench"))
                       else "CREATE INDEX %s ON shot(id);" % spelling)
        before = _state(root)
        assert before["journal"] == "delete", before
        client, _ = _client(root)
        listed = client.get("/api/v1/workbench/documents")
        assert listed.status_code == 503, listed.text
        assert listed.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
        saved = _save(client, _body("会被拒绝的文稿"))
        assert saved.status_code == 503, saved.text
        # The journal, the schema and the data are exactly what they were.
        assert _state(root) == before
        assert "workbench_snapshot" not in _state(root)["tables"]


# -- RW19: the core invariants that the repositories rely on ----------------
def test_rw19_a_core_without_the_idempotency_primary_key_is_refused(tmp_path):
    """RW19: the primary key of the idempotency records is an invariant."""
    root = tmp_path / "data"
    statements = tuple(
        statement.replace(", PRIMARY KEY(scope,key)", "")
        for statement in PRIVATE_SCHEMA)
    _core_database(root, statements=CORE_SCHEMA + statements + REVISION_TRIGGERS)
    before = _state(root)
    client, _ = _client(root)
    listed = client.get("/api/v1/workbench/documents")
    assert listed.status_code == 503, listed.text
    assert listed.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    assert _state(root) == before


def test_rw19_a_core_with_duplicate_idempotency_keys_is_refused(tmp_path):
    """RW19: two records with the same scope and key are a malformed core."""
    root = tmp_path / "data"
    statements = tuple(
        statement.replace(", PRIMARY KEY(scope,key)", "")
        for statement in PRIVATE_SCHEMA)
    _core_database(root, statements=CORE_SCHEMA + statements + REVISION_TRIGGERS,
                   extra="INSERT INTO idempotency_record(scope, key, payload_sha256, response_ref) "
                         "VALUES('workbench.save','dup','" + "0" * 64 + "','rev_1');"
                         "INSERT INTO idempotency_record(scope, key, payload_sha256, response_ref) "
                         "VALUES('workbench.save','dup','" + "1" * 64 + "','rev_2');")
    before = _state(root)
    client, _ = _client(root)
    listed = client.get("/api/v1/workbench/documents")
    assert listed.status_code == 503, listed.text
    assert listed.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    assert _state(root) == before


def test_rw19_a_core_without_the_revision_parent_key_is_refused(tmp_path):
    """RW19: the parent lineage of a revision is a foreign key."""
    root = tmp_path / "data"
    statements = tuple(
        statement.replace("parent_id TEXT REFERENCES prompt_revision(id)", "parent_id TEXT")
        for statement in CORE_SCHEMA)
    _core_database(root, statements=statements + PRIVATE_SCHEMA + REVISION_TRIGGERS)
    before = _state(root)
    client, _ = _client(root)
    listed = client.get("/api/v1/workbench/documents")
    assert listed.status_code == 503, listed.text
    assert listed.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    assert _state(root) == before


def test_rw19_an_ordinary_core_is_still_admitted(tmp_path):
    """RW19: the ordinary core keeps working and it is not refused."""
    root = tmp_path / "data"
    client, _ = _client(root)
    assert _save(client, _body("普通文稿")).status_code == 201
    assert client.get("/api/v1/workbench/documents").status_code == 200


# -- RW20: one effective canonical tag conversion ---------------------------
def test_rw20_a_machine_tag_with_a_comma_stays_one_tag(tmp_path):
    """RW20: the canonical specification keeps the comma inside a tag."""
    root = tmp_path / "data"
    client, app = _client(root)
    payload = _jpeg_bytes()
    uploaded = client.post("/api/v1/media", headers={"Idempotency-Key": "media-1"},
                           files={"file": ("shot.jpg", payload, "image/jpeg")})
    media = uploaded.json()["data"]
    base = _spec("带逗号的标签", tags=("minimalism, graphic", "flat color"))
    _live_run(app.state.analysis, media_sha=media["sha256"], media_ref_id=media["id"], spec=base)
    editor = _machine_editor(base)
    adopted = _save(client, _body("标签文稿", media_ref_id=media["id"], spec=base, editor=editor,
                                  source={"kind": "model_adopted", "model_run_id": "run_1",
                                          "origin_revision_id": None}),
                    key="save-a")
    assert adopted.status_code == 201, adopted.text
    document = adopted.json()["data"]
    assert document["shot"]["spec"]["tags"] == ["minimalism, graphic", "flat color"]
    assert document["editor"]["tags"] == "minimalism, graphic, flat color"
    assert document["revision"]["author"] == "model_adopted"
    # The raw text of the tags stays verbatim and the array stays intact
    # after the reopen.
    reopened = client.get("/api/v1/workbench/documents/%s" % document["shot"]["id"]).json()["data"]
    assert reopened["shot"]["spec"]["tags"] == ["minimalism, graphic", "flat color"]
    assert reopened["editor"]["tags"] == "minimalism, graphic, flat color"


def test_rw18_two_objects_with_the_same_reserved_name_are_refused(tmp_path):
    """RW18: a TABLE and a TRIGGER may carry the same name and both collide."""
    root = tmp_path / "data"
    _core_database(root, extra="CREATE TABLE workbench_snapshot(marker TEXT);"
                                "CREATE TRIGGER workbench_snapshot AFTER INSERT ON shot "
                                "BEGIN SELECT 1; END;")
    before = _state(root)
    client, _ = _client(root)
    listed = client.get("/api/v1/workbench/documents")
    assert listed.status_code == 503, listed.text
    assert listed.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    assert _state(root) == before


def test_rw19_a_composite_parent_key_is_not_the_required_one(tmp_path):
    """RW19: a composite foreign key cannot replace the single column one."""
    root = tmp_path / "data"
    statements = tuple(
        statement.replace(
            "idempotency_key TEXT UNIQUE NOT NULL);",
            "idempotency_key TEXT UNIQUE NOT NULL, FOREIGN KEY(parent_id, other) "
            "REFERENCES prompt_revision(id, id));")
        .replace("parent_id TEXT REFERENCES prompt_revision(id)", "parent_id TEXT, other TEXT")
        for statement in CORE_SCHEMA)
    _core_database(root, statements=statements + PRIVATE_SCHEMA + REVISION_TRIGGERS)
    before = _state(root)
    client, _ = _client(root)
    listed = client.get("/api/v1/workbench/documents")
    assert listed.status_code == 503, listed.text
    assert listed.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    assert _state(root) == before
