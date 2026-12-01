"""Focused CPU regressions for the R1 independent-review correction package."""
import asyncio
import hashlib
import threading
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.errors import AppError
from app.media import MediaStore
from app.models import AnalyzeRequest, Job, PromptSpec
from app.repositories import Repository
from app.service import AnalysisService
from app.storage import Database
from test_workbench_save import _body, _client, _spec, _save
from test_compiler_import import old_json, import_request
from test_comfy_source_save import body as comfy_body, save as comfy_save, successful
from test_engine_preview import FakeComfy, client_for, image_history, make_root


def test_prompt_duration_and_analyze_shot_id_enforce_frozen_scalar_rules():
    for value in (0, 7201, "12", True, float("inf"), float("-inf"), float("nan")):
        spec = _spec()
        spec["technical"]["duration_seconds"] = value
        with pytest.raises(ValidationError):
            PromptSpec.model_validate(spec)
    spec = _spec()
    spec["technical"]["duration_seconds"] = 7200
    assert PromptSpec.model_validate(spec).technical.duration_seconds == 7200
    spec["technical"]["duration_seconds"] = 1
    assert PromptSpec.model_validate(spec).technical.duration_seconds == 1.0

    base = {"media_ref_id": "med_test", "mode": "realistic",
            "config_profile": "local", "shot_id": "shot_test"}
    assert AnalyzeRequest.model_validate(base).shot_id == "shot_test"
    assert AnalyzeRequest.model_validate({**base, "shot_id": "s" * 128}).shot_id == "s" * 128
    for body in ({k: v for k, v in base.items() if k != "shot_id"},
                 {**base, "shot_id": ""}, {**base, "shot_id": "s" * 129},
                 {**base, "shot_id": 123}):
        with pytest.raises(ValidationError):
            AnalyzeRequest.model_validate(body)

    # Preserve the frozen nullable behavior of the legacy public endpoint.
    # The versioned multi-shot batch contract owns mandatory shot binding.
    assert AnalyzeRequest.model_validate({**base, "shot_id": None}).shot_id is None

    for value in ("24", True, float("inf"), float("-inf"), float("nan")):
        spec = _spec()
        spec["technical"]["fps_intent"] = value
        with pytest.raises(ValidationError):
            PromptSpec.model_validate(spec)
    for value in (None, 24, 23.976):
        spec = _spec()
        spec["technical"]["fps_intent"] = value
        assert PromptSpec.model_validate(spec).technical.fps_intent == value


def test_analysis_worker_publishes_terminal_when_queued_media_disappears():
    class Media:
        def get(self, media_id):
            raise AppError("MEDIA_INVALID", "owned copy disappeared", status_code=422)

    class Provider:
        model = "unused"
        _lease = None

    service = AnalysisService(Media(), Provider())
    request = AnalyzeRequest(media_ref_id="med_gone", shot_id="shot_test", mode="realistic",
                             config_profile="local")
    service.jobs["job_test"] = Job(id="job_test", status="queued", resource_state="unknown",
        attempt_id=None, cancel_epoch=0, progress_done=0, progress_total=1,
        result_ref=None, error_code=None)
    service._cancels["job_test"] = threading.Event()
    asyncio.run(service.run("job_test", request))
    assert service.jobs["job_test"].status == "failed"
    assert service.jobs["job_test"].error_code == "MEDIA_INVALID"
    assert service.jobs["job_test"].resource_state == "released"
    assert service._active is None


def test_image_run_rechecks_the_bytes_actually_read_from_owned_copy(tmp_path, png_bytes):
    class Provider:
        model = "fixture"
        _lease = None
        calls = 0
        async def analyze(self, path, **kwargs):
            self.calls += 1
            self._last_input_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
            return "raw", PromptSpec.model_validate(_spec())

    from test_workbench_save import _client
    provider = Provider()
    client, app = _client(tmp_path, provider=provider)
    with client:
        uploaded = client.post("/api/v1/media", headers={"Idempotency-Key": "binding-upload"},
            files={"file": ("sample.png", png_bytes, "image/png")})
        assert uploaded.status_code == 201, uploaded.text
        media_id = uploaded.json()["data"]["id"]
        original_get = app.state.media.get

        def replace_after_first_validation(value):
            ref, path = original_get(value)
            path.write_bytes(b"changed after initial verification")
            return ref, path

        app.state.media.get = replace_after_first_validation
        service = app.state.analysis
        request = AnalyzeRequest(media_ref_id=media_id, shot_id="shot_test", mode="realistic",
                                 config_profile="local")
        service.jobs["job_identity"] = Job(id="job_identity", status="queued",
            resource_state="unknown", attempt_id=None, cancel_epoch=0,
            progress_done=0, progress_total=1, result_ref=None, error_code=None)
        service._cancels["job_identity"] = threading.Event()
        asyncio.run(service.run("job_identity", request))
        assert service.jobs["job_identity"].status == "failed"
        assert service.jobs["job_identity"].error_code == "MEDIA_INVALID"
        assert service.jobs["job_identity"].result_ref is None
        assert provider.calls == 0
        assert not list(app.state.media.root.glob(".analysis-*"))


def test_same_content_different_media_id_cannot_adopt_live_ollama_run(tmp_path, png_bytes):
    from test_workbench_save import _client
    client, app = _client(tmp_path)
    with client:
        ids = []
        for key in ("same-a", "same-b"):
            uploaded = client.post("/api/v1/media", headers={"Idempotency-Key": key},
                files={"file": ("same.png", png_bytes, "image/png")})
            assert uploaded.status_code == 201, uploaded.text
            ids.append(uploaded.json()["data"])
        assert ids[0]["id"] != ids[1]["id"]
        assert ids[0]["sha256"] == ids[1]["sha256"]
        app.state.analysis._run_media_ref_ids["run_bound"] = ids[0]["id"]
        run = SimpleNamespace(id="run_bound", input_sha256=ids[0]["sha256"])
        with app.state.database.read() as connection:
            app.state.workbench._verify_live_media(connection, run, ids[0]["id"])
            with pytest.raises(AppError) as caught:
                app.state.workbench._verify_live_media(connection, run, ids[1]["id"])
        assert caught.value.code == "SOURCE_BINDING_INVALID"


def test_save_exact_replay_does_not_consult_ephemeral_source_resolver(tmp_path, png_bytes):
    with client_for(tmp_path, FakeComfy(history=image_history()),
                    comfy_root=make_root(tmp_path)) as client:
        media, capture = successful(client, png_bytes)
        payload = comfy_body(media, capture)
        first = comfy_save(client, payload, key="exact-source-replay")
        assert first.status_code == 201, first.text
        expected = first.json()["data"]
        client.app.state.workbench.run_resolver = lambda _: (_ for _ in ()).throw(
            OSError("ephemeral preview unavailable"))
        replay = comfy_save(client, payload, key="exact-source-replay")
        assert replay.status_code == 201, replay.text
        assert replay.json()["data"] == expected
        conflict = comfy_save(client, {**payload, "title": "different"},
                              key="exact-source-replay")
        assert conflict.status_code == 409
        assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_nonfinite_save_fingerprint_is_stable_422_before_write(tmp_path):
    """A non-finite public scalar is rejected before a fingerprint or write."""
    client, _ = _client(tmp_path)
    body = _body()
    body["spec"]["technical"]["fps_intent"] = float("inf")
    with client:
        # Use raw JSON with the non-standard Infinity token. HTTPX's json=
        # encoder rejects it client-side, before the public handler is reached.
        response = client.post("/api/v1/workbench/documents",
            headers={"Idempotency-Key": "nonfinite-save", "X-LVW-Control": "local-ui",
                     "Content-Type": "application/json"},
            content=__import__("json").dumps(body, ensure_ascii=False, allow_nan=True,
                                     separators=(",", ":")))
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "INVALID_REQUEST"
        assert client.get("/api/v1/workbench/documents").json()["data"]["items"] == []


def test_raw_admission_translates_query_errors_from_corrupt_sqlite(tmp_path):
    path = tmp_path / "corrupt.sqlite3"
    path.write_bytes(b"not a sqlite database")
    database = Database(path)
    with pytest.raises(AppError) as caught:
        database.admit_workbench()
    assert caught.value.status_code == 503
    assert caught.value.code in {"DATABASE_UNAVAILABLE", "DATABASE_UNSUPPORTED_VERSION",
                                 "DATABASE_SCHEMA_INVALID"}
    assert path.read_bytes() == b"not a sqlite database"


def test_media_recovery_only_removes_unregistered_final_generated_file(tmp_path):
    database = Database(tmp_path / "lvw.sqlite3")
    database.ensure_ready()
    repository = Repository(database)
    media_id = "med_" + "1" * 32
    registered_name = media_id + ".png"
    with database.write() as connection:
        repository.insert_media(connection, media_id, "a" * 64, "image", "{}", "now")
        repository.insert_media_blob(connection, media_id, registered_name, "b" * 64, 1)

    media_root = tmp_path / "media"
    media_root.mkdir()
    registered = media_root / registered_name
    registered.write_bytes(b"x")
    orphan = media_root / ("med_" + "2" * 32 + ".png")
    orphan.write_bytes(b"orphan")
    staging = media_root / (".staging-med_" + "3" * 32 + ".mov")
    staging.write_bytes(b"possibly active")
    unknown = media_root / "user-notes.txt"
    unknown.write_text("keep", encoding="utf-8")
    linked = media_root / ("med_" + "4" * 32 + ".png")
    linked.write_bytes(b"linked")
    alias = media_root / "alias.bin"
    try:
        alias.hardlink_to(linked)
    except OSError:
        alias = None

    media = MediaStore(tmp_path, repository)
    assert not orphan.exists()
    assert registered.exists()
    assert staging.exists()
    assert unknown.exists()
    if alias is not None:
        assert linked.exists()
    else:
        assert not linked.exists()
    assert media.recovery["removed"] == [orphan.name]
    assert staging.name in media.recovery["retained"]
    if alias is not None:
        assert linked.name in media.recovery["retained"]
    else:
        assert linked.name in media.recovery["removed"]


def test_startup_orphan_recovery_refuses_a_linked_media_root(tmp_path):
    data_root = tmp_path / "data"
    data_root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    orphan = outside / ("med_" + "a" * 32 + ".png")
    orphan.write_bytes(b"must not be deleted through the media-root link")
    (data_root / "media").symlink_to(outside, target_is_directory=True)

    database = Database(data_root / "lvw.sqlite3")
    database.ensure_ready()
    store = MediaStore(data_root, Repository(database))

    assert store.recovery == {"status": "attention_required", "removed": [],
                              "retained": [], "reason": "media_directory_untrusted"}
    assert orphan.read_bytes() == b"must not be deleted through the media-root link"
    with pytest.raises(AppError) as caught:
        store._owned_copy(orphan.name)
    assert caught.value.code == "MEDIA_INVALID"


def test_import_request_body_limit_allows_exact_file_limit_and_rejects_one_over(tmp_path):
    client, _ = _client(tmp_path)
    valid = old_json()
    raw = valid + (" " * (1024 * 1024 - len(valid.encode("utf-8"))))
    assert len(raw.encode("utf-8")) == 1024 * 1024
    with client:
        exact = import_request(client, raw=raw, key="v0-exact-limit")
        assert exact.status_code == 201, exact.text
        one_over = import_request(client, raw=raw + " ", key="v0-one-over")
        assert one_over.status_code == 422
        assert one_over.json()["error"]["code"] == "PACKAGE_INVALID"
