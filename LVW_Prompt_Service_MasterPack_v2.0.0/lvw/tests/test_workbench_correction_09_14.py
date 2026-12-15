"""The focused obligations of the R1 correction batch of the independent review.

The findings R1-WB-09 to R1-WB-14 are the code path defects of the product
candidate `2ccb7f94` and the corrected source closes them.  Every oracle of
this module drives the PUBLIC FastAPI routes in process against a REAL
SQLite database in a fresh owned scratch root: the database, the
repositories, the shots and the revisions are never faked, and the
negative database faults are real SQLite behaviours.

The obligations AR11, AR13, AR14 and AR15 of
`plans/packets/r1-workbench-save-02/acceptance-increment.json` are the
backend part of the batch.  The AR09, AR10 and AR12 frontend part is
covered by the production wired domain and state tests of the frontend
and by the zero model acceptance case.

The module is SOURCE ONLY until the root binds the exact candidate and
the exact nodes: every oracle below is NOT_RUN.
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
from app.workbench import operation_identity
from app.workbench_models import SaveRequest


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


def _spec(text: str = "画面中央的钴蓝色方块", *, locked=(), evidence=(), mode="realistic",
          tags=("钴蓝",)):
    """A canonical specification of the public contract."""
    return {"schema_version": "lvw.prompt/1", "mode": mode,
            "domains": {"observation": [text], "inference": [], "user_evidence": list(evidence),
                        "creative_intent": [], "unknowns": []},
            "technical": {"duration_seconds": None, "aspect_ratio": "16:9", "fps_intent": None,
                          "camera_motion": "固定", "subject_action": "静止", "lighting": "柔光",
                          "composition": "居中", "style_notes": "", "beats": []},
            "locked_fields": list(locked), "text_zh": text, "text_en": "Cobalt square",
            "tags": list(tags), "negative": "模糊", "template_id": "lvw-r1a-image",
            "template_version": "1.0.0"}


def _editor():
    """Six independent markers, one per editor field."""
    return {"naturalZh": "中文标记", "naturalEn": "english marker", "imagePrompt": "image marker",
            "videoPrompt": "video marker", "negative": "negative marker",
            "tags": "tag marker, second"}


def _machine_editor(spec):
    """The editor that the machine suggestion derives, exactly."""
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


def _state(data_root: Path) -> dict:
    """The structure, the journal mode and the row counts of the database."""
    connection = sqlite3.connect(data_root / "lvw.sqlite3")
    try:
        tables = sorted(row[0] for row in
                        connection.execute("SELECT name FROM sqlite_master WHERE type='table'"))
        journal = connection.execute("PRAGMA journal_mode").fetchone()[0]
        objects = sorted((row[0], row[1]) for row in
                         connection.execute("SELECT name, type FROM sqlite_master"))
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


def _core_database(root: Path, *, statements=None, extra="") -> None:
    """A complete and supported version 1 core, in the DELETE journal mode.

    The core is written by the oracle itself, so the journal of the
    database is the one of a fresh file and the refusal of the product
    can be observed without any persistent change.
    """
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


# -- AR11: the explicit historical selection --------------------------------
def test_ar11_an_explicit_selection_is_resolved_by_the_server(tmp_path):
    """AR11: a selected history item is restored with its own real source."""
    root = tmp_path / "data"
    client, app = _client(root)
    uploaded = client.post("/api/v1/media", headers={"Idempotency-Key": "media-1"},
                           files={"file": ("shot.jpg", _jpeg_bytes(), "image/jpeg")})
    assert uploaded.status_code == 201, uploaded.text
    media = uploaded.json()["data"]

    # A MANUAL first version, without any media.
    manual_response = _save(client, _body("第一版"), key="save-a")
    assert manual_response.status_code == 201, manual_response.text
    manual = manual_response.json()["data"]

    # An ADOPTED second version, with the media of the run.
    base = _spec("模型看到的蓝色方块")
    _live_run(app.state.analysis, media_sha=media["sha256"], media_ref_id=media["id"], spec=base)
    editor = _machine_editor(base)
    adopted_response = _save(client, _body("第二版", media_ref_id=media["id"], spec=base,
                                           editor=editor,
                                           source={"kind": "model_adopted",
                                                   "model_run_id": "run_1",
                                                   "origin_revision_id": None}),
                             key="save-b", shot_id=manual["shot"]["id"], if_match=manual["etag"])
    assert adopted_response.status_code == 200, adopted_response.text
    adopted = adopted_response.json()["data"]
    assert adopted["revision"]["author"] == "model_adopted"
    assert adopted["source"]["origin_revision_id"] == adopted["revision"]["id"]

    # The explicit restore of the MANUAL revision: a source-less manual
    # selection, a different media and NO model origin.
    restored_response = _save(client, _body("第一版", editor=_editor(),
                                             restore_from_revision_id=manual["revision"]["id"]),
                              key="save-c", shot_id=adopted["shot"]["id"],
                              if_match=adopted["etag"])
    assert restored_response.status_code == 200, restored_response.text
    restored = restored_response.json()["data"]
    assert restored["revision"]["id"] != manual["revision"]["id"]
    assert restored["revision"]["parent_id"] == adopted["revision"]["id"]
    assert restored["source"]["model_run"] is None, restored["source"]
    assert restored["source"]["origin_revision_id"] is None, restored["source"]
    assert restored["shot"]["media_ref_id"] is None, restored["shot"]
    # The old snapshots are immutable and they stay as they were.
    old = _rows(root, "SELECT payload_json FROM workbench_snapshot WHERE revision_id=?",
                (manual["revision"]["id"],))
    assert json.loads(old[0][0])["source"]["model_run"] is None

    # The explicit restore of the ADOPTED revision: the capture of the
    # selection is the authority and the machine author is truthful.
    model_response = _save(client, _body("第二版", media_ref_id=media["id"], spec=base,
                                         editor=editor,
                                         source={"kind": "model_adopted",
                                                 "model_run_id": "run_1",
                                                 "origin_revision_id": adopted["revision"]["id"]},
                                         restore_from_revision_id=adopted["revision"]["id"]),
                           key="save-d", shot_id=restored["shot"]["id"],
                           if_match=restored["etag"])
    assert model_response.status_code == 200, model_response.text
    model_document = model_response.json()["data"]
    assert model_document["revision"]["author"] == "model_adopted", model_document["revision"]
    assert model_document["source"]["model_run"]["id"] == "run_1", model_document["source"]
    assert model_document["source"]["origin_revision_id"] == adopted["revision"]["id"]
    assert model_document["revision"]["parent_id"] == restored["revision"]["id"]


def test_ar11_a_selection_is_verified_against_its_snapshot(tmp_path):
    """AR11: a selection of another document, a wrong media and a wrong source."""
    root = tmp_path / "data"
    client, app = _client(root)
    uploaded = client.post("/api/v1/media", headers={"Idempotency-Key": "media-1"},
                           files={"file": ("shot.jpg", _jpeg_bytes(), "image/jpeg")})
    media = uploaded.json()["data"]
    base = _spec("模型看到的蓝色方块")
    _live_run(app.state.analysis, media_sha=media["sha256"], media_ref_id=media["id"], spec=base)
    editor = _machine_editor(base)

    manual_response = _save(client, _body("第一版"), key="save-a")
    manual = manual_response.json()["data"]
    adopted_response = _save(client, _body("第二版", media_ref_id=media["id"], spec=base,
                                           editor=editor,
                                           source={"kind": "model_adopted",
                                                   "model_run_id": "run_1",
                                                   "origin_revision_id": None}),
                             key="save-b", shot_id=manual["shot"]["id"], if_match=manual["etag"])
    adopted = adopted_response.json()["data"]
    other_response = _save(client, _body("另一份文稿"), key="save-c")
    other = other_response.json()["data"]

    # The rows of the revisions BEFORE the four negative calls: the
    # refusals must not write anything at all, and the oracle compares
    # the WHOLE rows and not a hardcoded number of them.
    before = _rows(root, "SELECT id, shot_id, parent_id, author FROM prompt_revision ORDER BY id")

    # A selection of ANOTHER document is refused without any write.
    cross = _save(client, _body("第一版", editor=_editor(),
                                restore_from_revision_id=manual["revision"]["id"]),
                  key="save-d", shot_id=other["shot"]["id"], if_match=other["etag"])
    assert cross.status_code == 422, cross.text
    assert cross.json()["error"]["code"] == "SOURCE_BINDING_INVALID"

    # A media that is not the media of the selection is refused.
    wrong_media = _save(client, _body("第一版", editor=_editor(), media_ref_id=media["id"],
                                      restore_from_revision_id=manual["revision"]["id"]),
                        key="save-e", shot_id=adopted["shot"]["id"], if_match=adopted["etag"])
    assert wrong_media.status_code == 422, wrong_media.text
    assert wrong_media.json()["error"]["code"] == "SOURCE_BINDING_INVALID"

    # A source that is not the source of the selection is refused.
    wrong_source = _save(client, _body("第二版", media_ref_id=media["id"], spec=base,
                                        editor=editor,
                                        source={"kind": "model_adopted", "model_run_id": "run_1",
                                                "origin_revision_id": None},
                                        restore_from_revision_id=adopted["revision"]["id"]),
                         key="save-f", shot_id=adopted["shot"]["id"], if_match=adopted["etag"])
    assert wrong_source.status_code == 422, wrong_source.text
    assert wrong_source.json()["error"]["code"] == "SOURCE_BINDING_INVALID"

    # A selection of an unknown revision is absent.
    unknown = _save(client, _body("第一版", editor=_editor(),
                                  restore_from_revision_id="rev_unknown"),
                    key="save-g", shot_id=adopted["shot"]["id"], if_match=adopted["etag"])
    assert unknown.status_code == 404, unknown.text
    assert unknown.json()["error"]["code"] == "WORKBENCH_NOT_FOUND"

    # Nothing of the refusals was written: the rows are exactly the rows
    # of the moment before them.
    after = _rows(root, "SELECT id, shot_id, parent_id, author FROM prompt_revision ORDER BY id")
    assert after == before, (before, after)
    # The two documents of the oracle kept their own history.
    assert len([row for row in after if row[1] == adopted["shot"]["id"]]) == 2, after
    assert len([row for row in after if row[1] == other["shot"]["id"]]) == 1, after


def test_ar11_a_request_without_a_selection_keeps_the_first_identity(tmp_path):
    """AR11: the omitted selection keeps the identity and the replay of v1."""
    body = _body("第一版", editor=_editor())
    plain = SaveRequest(**body)
    assert operation_identity("create", None, plain) == operation_identity(
        "create", None, plain.model_copy(update={"restore_from_revision_id": None}))
    selected = plain.model_copy(update={"restore_from_revision_id": "rev_other"})
    assert operation_identity("create", None, selected) != operation_identity(
        "create", None, plain)

    root = tmp_path / "data"
    client, _ = _client(root)
    first = _save(client, body, key="save-a")
    assert first.status_code == 201, first.text
    # The same key replays the same operation and it adds no row.
    replay = _save(client, body, key="save-a")
    assert replay.status_code == 201, replay.text
    assert replay.json()["data"]["revision"]["id"] == first.json()["data"]["revision"]["id"]
    assert len(_rows(root, "SELECT id FROM prompt_revision")) == 1


def test_ar11_a_history_copy_rebases_the_adoption_into_the_new_document(tmp_path):
    """AR11: a copy is a new document with its own local adopted lineage."""
    root = tmp_path / "data"
    client, app = _client(root)
    uploaded = client.post("/api/v1/media", headers={"Idempotency-Key": "media-1"},
                           files={"file": ("shot.jpg", _jpeg_bytes(), "image/jpeg")})
    media = uploaded.json()["data"]
    base = _spec("模型看到的蓝色方块")
    _live_run(app.state.analysis, media_sha=media["sha256"], media_ref_id=media["id"], spec=base)
    editor = _machine_editor(base)

    adopted_response = _save(client, _body("采纳文稿", media_ref_id=media["id"], spec=base,
                                           editor=editor,
                                           source={"kind": "model_adopted",
                                                   "model_run_id": "run_1",
                                                   "origin_revision_id": None}),
                             key="save-a")
    assert adopted_response.status_code == 201, adopted_response.text
    adopted = adopted_response.json()["data"]

    # The copy of the adopted base is a NEW document: its origin is the
    # base of the NEW document and never the origin of the old one.
    copy_response = _save(client, _body("复制的文稿", media_ref_id=media["id"], spec=base,
                                         editor=editor,
                                         source={"kind": "model_adopted",
                                                 "model_run_id": "run_1",
                                                 "origin_revision_id": adopted["revision"]["id"]},
                                         restore_from_revision_id=adopted["revision"]["id"]),
                           key="save-b")
    assert copy_response.status_code == 201, copy_response.text
    copied = copy_response.json()["data"]
    assert copied["shot"]["id"] != adopted["shot"]["id"]
    assert copied["source"]["origin_revision_id"] == copied["revision"]["id"]
    assert copied["source"]["origin_revision_id"] != adopted["revision"]["id"]
    assert copied["source"]["model_run"]["id"] == "run_1"
    assert copied["revision"]["author"] == "model_adopted"
    # The old document is untouched.
    old = client.get("/api/v1/workbench/documents/%s" % adopted["shot"]["id"]).json()["data"]
    assert old["revision"]["id"] == adopted["revision"]["id"]
    assert old["source"]["origin_revision_id"] == adopted["revision"]["id"]


# -- AR14: the unchanged save and the tags ----------------------------------
def test_ar14_an_unchanged_save_keeps_the_head_and_its_author(tmp_path):
    """AR14: an untouched save after a clean reopen adds no human revision."""
    root = tmp_path / "data"
    client, app = _client(root)
    uploaded = client.post("/api/v1/media", headers={"Idempotency-Key": "media-1"},
                           files={"file": ("shot.jpg", _jpeg_bytes(), "image/jpeg")})
    media = uploaded.json()["data"]
    base = _spec("模型看到的蓝色方块")
    _live_run(app.state.analysis, media_sha=media["sha256"], media_ref_id=media["id"], spec=base)
    editor = _machine_editor(base)

    adopted_response = _save(client, _body("采纳文稿", media_ref_id=media["id"], spec=base,
                                           editor=editor,
                                           source={"kind": "model_adopted",
                                                   "model_run_id": "run_1",
                                                   "origin_revision_id": None}),
                             key="save-a")
    adopted = adopted_response.json()["data"]
    assert adopted["revision"]["author"] == "model_adopted"
    before = _rows(root, "SELECT id, author FROM prompt_revision ORDER BY id")
    assert len(before) == 1

    # A CLEAN reopen: a new app over the same database, with no model in
    # memory any more.
    reopened, _ = _client(root)
    document = reopened.get("/api/v1/workbench/documents/%s" % adopted["shot"]["id"])
    assert document.status_code == 200, document.text
    current = document.json()["data"]
    assert current["revision"]["author"] == "model_adopted"
    assert current["editor"] == editor

    # The untouched save of the reopened document changes nothing.
    unchanged = _save(reopened, _body("采纳文稿", media_ref_id=media["id"], spec=base,
                                       editor=editor),
                      key="save-b", shot_id=current["shot"]["id"], if_match=current["etag"])
    assert unchanged.status_code == 200, unchanged.text
    result = unchanged.json()["data"]
    assert result["revision"]["id"] == current["revision"]["id"], result["revision"]
    assert result["revision"]["author"] == "model_adopted", result["revision"]
    assert result["etag"] == current["etag"]
    assert _rows(root, "SELECT id, author FROM prompt_revision ORDER BY id") == before

    # A GENUINE edit appends exactly one human revision.
    edited = _save(reopened, _body("人工改写", media_ref_id=media["id"],
                                   spec={**base, "text_zh": "人工改写的文字"},
                                   editor={**editor, "naturalZh": "人工改写的文字"}),
                   key="save-c", shot_id=current["shot"]["id"], if_match=current["etag"])
    assert edited.status_code == 200, edited.text
    human = edited.json()["data"]
    assert human["revision"]["author"] == "human", human["revision"]
    assert human["revision"]["parent_id"] == current["revision"]["id"]
    assert human["source"]["model_run"]["id"] == "run_1"
    assert human["source"]["origin_revision_id"] == current["revision"]["id"]
    assert len(_rows(root, "SELECT id FROM prompt_revision")) == 2


def test_ar14_a_machine_tag_with_a_comma_stays_intact(tmp_path):
    """AR14: a comma inside a machine tag is not a separation of tags."""
    root = tmp_path / "data"
    client, app = _client(root)
    uploaded = client.post("/api/v1/media", headers={"Idempotency-Key": "media-1"},
                           files={"file": ("shot.jpg", _jpeg_bytes(), "image/jpeg")})
    media = uploaded.json()["data"]
    base = _spec("带逗号的标签", tags=("minimalism, graphic", "flat color"))
    _live_run(app.state.analysis, media_sha=media["sha256"], media_ref_id=media["id"], spec=base)
    editor = _machine_editor(base)

    adopted_response = _save(client, _body("标签文稿", media_ref_id=media["id"], spec=base,
                                           editor=editor,
                                           source={"kind": "model_adopted",
                                                   "model_run_id": "run_1",
                                                   "origin_revision_id": None}),
                             key="save-a")
    assert adopted_response.status_code == 201, adopted_response.text
    adopted = adopted_response.json()["data"]
    assert adopted["shot"]["spec"]["tags"] == ["minimalism, graphic", "flat color"]
    assert adopted["editor"]["tags"] == "minimalism, graphic, flat color"
    # The machine suggestion is the document: there is no human child.
    assert adopted["revision"]["author"] == "model_adopted"
    assert len(_rows(root, "SELECT id FROM prompt_revision")) == 1

    # The untouched save of the same document keeps the tag array and
    # the machine author.
    unchanged = _save(client, _body("标签文稿", media_ref_id=media["id"], spec=base,
                                     editor=editor),
                      key="save-b", shot_id=adopted["shot"]["id"], if_match=adopted["etag"])
    assert unchanged.status_code == 200, unchanged.text
    assert unchanged.json()["data"]["shot"]["spec"]["tags"] == ["minimalism, graphic", "flat color"]
    assert unchanged.json()["data"]["revision"]["author"] == "model_adopted"
    assert len(_rows(root, "SELECT id FROM prompt_revision")) == 1

    # A GENUINE edit of the tag text keeps the existing separation.
    edited = _save(client, _body("标签文稿", media_ref_id=media["id"],
                                 spec={**base, "tags": ["人工", "标签"]},
                                 editor={**editor, "tags": "人工, 标签"}),
                   key="save-c", shot_id=adopted["shot"]["id"], if_match=adopted["etag"])
    assert edited.status_code == 200, edited.text
    assert edited.json()["data"]["shot"]["spec"]["tags"] == ["人工", "标签"]
    assert edited.json()["data"]["editor"]["tags"] == "人工, 标签"
    assert edited.json()["data"]["revision"]["author"] == "human"


# -- AR13: the fail closed admission ----------------------------------------
def test_ar13_a_reserved_object_of_another_kind_is_refused_before_any_change(tmp_path):
    """AR13: a view that carries a reserved name is refused and nothing moves."""
    root = tmp_path / "data"
    _core_database(root, extra="CREATE VIEW workbench_snapshot AS SELECT 1 AS marker;")
    before = _state(root)
    assert before["journal"] == "delete", before
    client, _ = _client(root)
    listed = client.get("/api/v1/workbench/documents")
    assert listed.status_code == 503, listed.text
    assert listed.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    saved = _save(client, _body("会被拒绝的文稿"))
    assert saved.status_code == 503, saved.text
    assert saved.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    # The journal, the schema and the data of the database are exactly
    # what they were.
    assert _state(root) == before


def test_ar13_an_index_of_a_reserved_name_is_refused_before_any_change(tmp_path):
    """AR13: an isolated index that carries a reserved name is refused."""
    root = tmp_path / "data"
    _core_database(root, extra="CREATE INDEX ix_workbench_snapshot_shot ON shot(id);")
    before = _state(root)
    client, _ = _client(root)
    listed = client.get("/api/v1/workbench/documents")
    assert listed.status_code == 503, listed.text
    assert listed.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    assert _state(root) == before


def test_ar13_a_core_without_the_immutable_triggers_is_refused(tmp_path):
    """AR13: a core whose revisions are mutable never gains the feature."""
    root = tmp_path / "data"
    _core_database(root, statements=CORE_SCHEMA + PRIVATE_SCHEMA)
    before = _state(root)
    assert before["journal"] == "delete", before
    client, _ = _client(root)
    listed = client.get("/api/v1/workbench/documents")
    assert listed.status_code == 503, listed.text
    assert listed.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    saved = _save(client, _body("会被拒绝的文稿"))
    assert saved.status_code == 503, saved.text
    # The journal, the schema and the data of the database are exactly
    # what they were: the refusal happens before every change.
    assert _state(root) == before


def test_ar13_a_core_with_a_no_op_trigger_is_refused(tmp_path):
    """AR13: a trigger with the right name and a no-op body is malformed."""
    root = tmp_path / "data"
    _core_database(root, statements=CORE_SCHEMA + PRIVATE_SCHEMA + (
        "CREATE TRIGGER revision_no_update BEFORE UPDATE ON prompt_revision BEGIN "
        "SELECT 1; END",
        "CREATE TRIGGER prompt_revision_no_delete BEFORE DELETE ON prompt_revision BEGIN "
        "SELECT 1; END",
    ))
    before = _state(root)
    client, _ = _client(root)
    listed = client.get("/api/v1/workbench/documents")
    assert listed.status_code == 503, listed.text
    assert listed.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    assert _state(root) == before


def test_ar13_a_core_without_the_unique_idempotency_is_refused(tmp_path):
    """AR13: the UNIQUE constraint of the revisions is part of the core."""
    root = tmp_path / "data"
    statements = tuple(statement.replace("idempotency_key TEXT UNIQUE NOT NULL",
                                         "idempotency_key TEXT NOT NULL")
                       for statement in CORE_SCHEMA)
    _core_database(root, statements=statements + PRIVATE_SCHEMA + REVISION_TRIGGERS)
    before = _state(root)
    client, _ = _client(root)
    listed = client.get("/api/v1/workbench/documents")
    assert listed.status_code == 503, listed.text
    assert listed.json()["error"]["code"] == "DATABASE_SCHEMA_INVALID"
    assert _state(root) == before


# -- AR15: the uncovered public routes --------------------------------------
def test_ar15_the_cursor_the_detail_and_the_local_control_are_exercised(tmp_path):
    """AR15: a valid traversal, a wrong document and the local control."""
    root = tmp_path / "data"
    client, _ = _client(root)
    created = []
    for index in range(3):
        response = _save(client, _body("文稿%s" % index), key="save-%d" % index)
        assert response.status_code == 201, response.text
        created.append(response.json()["data"])

    # A VALID cursor traverses the whole list.
    seen, cursor = [], None
    while True:
        page = client.get("/api/v1/workbench/documents?limit=1"
                          + ("&cursor=%s" % cursor if cursor else ""))
        assert page.status_code == 200, page.text
        payload = page.json()["data"]
        seen.extend(item["shot"]["id"] for item in payload["items"])
        cursor = payload["next_cursor"]
        if not cursor:
            break
    assert len(seen) == len(set(seen)) == 3, seen

    # A VALID cursor of the history traverses the revisions of one
    # document and it is refused for another one.
    second = _save(client, _body("文稿0 的第二版", editor={**_editor(), "naturalZh": "第二版文字"}),
                   key="save-second", shot_id=created[0]["shot"]["id"],
                   if_match=created[0]["etag"])
    assert second.status_code == 200, second.text
    history = client.get("/api/v1/workbench/documents/%s/revisions?limit=1"
                         % created[0]["shot"]["id"])
    assert history.status_code == 200, history.text
    cursor = history.json()["data"]["next_cursor"]
    assert cursor, history.text
    crossed = client.get("/api/v1/workbench/documents/%s/revisions?limit=1&cursor=%s"
                         % (created[1]["shot"]["id"], cursor))
    assert crossed.status_code == 422, crossed.text

    # The detail of a revision of ANOTHER document is absent.
    other = _save(client, _body("另一份文稿"), key="save-other").json()["data"]
    detail = client.get("/api/v1/workbench/documents/%s/revisions/%s"
                        % (other["shot"]["id"], created[0]["revision"]["id"]))
    assert detail.status_code == 404, detail.text
    assert detail.json()["error"]["code"] == "WORKBENCH_NOT_FOUND"

    # The local control is required for a write.
    refused = client.post("/api/v1/workbench/documents",
                           headers={"Idempotency-Key": "save-nocontrol"},
                           json=_body("没有控制头"))
    assert refused.status_code == 403, refused.text
    assert refused.json()["error"]["code"] == "RUNTIME_CONTROL_FORBIDDEN"

    # A write without an idempotency key is refused.
    missing = client.post("/api/v1/workbench/documents",
                           headers={"X-LVW-Control": "local-ui"}, json=_body("没有幂等键"))
    assert missing.status_code == 422, missing.text
