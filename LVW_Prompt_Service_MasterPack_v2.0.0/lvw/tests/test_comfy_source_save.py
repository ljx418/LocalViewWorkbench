"""Comfy protocol double -> real preview owner -> real SQLite save/reopen.

These tests prove wiring and provenance protection, never actual model quality.
"""
import copy
import hashlib
import json
from pathlib import Path
from io import BytesIO
from PIL import Image
from jsonschema import Draft202012Validator
from test_workbench_save import CANONICAL_OPENAPI, _local_refs

from test_engine_preview import (FakeComfy, client_for, image_history, make_root,
                                 submit_preview, upload, wait_terminal)


def successful(client, png_bytes):
    media = upload(client, png_bytes).json()["data"]
    created = submit_preview(client, media["id"]).json()["data"]
    result = wait_terminal(client, created["id"])
    assert result["phase"] == "succeeded"
    response = client.get(f"/api/v1/engine-previews/{created['id']}/source-capture")
    assert response.status_code == 200, response.text
    return media, response.json()["data"]


def body(media, source):
    return {"title": "中文来源 · 六字段", "media_ref_id": media["id"],
            "spec": copy.deepcopy(source["model_run"]["parsed_spec"]),
            "editor": copy.deepcopy(source["engine_execution"]["editor"]),
            "source": {"kind": "model_adopted", "model_run_id": source["model_run"]["id"],
                       "origin_revision_id": None}}


def save(client, payload, key="save-1"):
    return client.post("/api/v1/workbench/documents", json=payload,
                       headers={"Idempotency-Key": key, "X-LVW-Control": "local-ui"})


def test_comfy_source_survives_a_restart_without_another_submission(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media, source = successful(client, png_bytes)
        response = save(client, body(media, source))
        assert response.status_code == 201, response.text
        original = response.json()["data"]
        # Validate the actual public response against the versioned overlay,
        # including every canonical nested DTO, without a network resolver.
        overlay = json.loads((Path(__file__).resolve().parents[2] /
            "contracts/candidates/r1-comfy-source/overlay.json").read_text())
        definitions = {name: _local_refs(value) for name, value in
                       CANONICAL_OPENAPI["components"]["schemas"].items()}
        definitions.update({name: _local_refs(value) for name, value in overlay["$defs"].items()})
        Draft202012Validator({"$ref": "#/$defs/Document", "$defs": definitions}).validate(original)
        assert original["revision"]["author"] == "model_adopted"
        assert original["source"]["model_run"]["raw_response"] == source["model_run"]["raw_response"]
        assert original["source"]["engine_execution"] == source["engine_execution"]
        assert len(comfy.submissions) == 1
    second_comfy = FakeComfy(history=None)
    with client_for(tmp_path, second_comfy, comfy_root=root) as client:
        reopened = client.get("/api/v1/workbench/documents/" + original["shot"]["id"])
        assert reopened.status_code == 200
        document = reopened.json()["data"]
        assert document == original
        payload = body(media, source)
        payload["source"]["origin_revision_id"] = original["source"]["origin_revision_id"]
        payload["editor"]["naturalZh"] += "\n人工补充"
        changed = client.put("/api/v1/workbench/documents/" + original["shot"]["id"],
            json=payload, headers={"Idempotency-Key": "after-restart", "If-Match": document["etag"],
                                   "X-LVW-Control": "local-ui"})
        assert changed.status_code == 200, changed.text
        assert changed.json()["data"]["revision"]["author"] == "human"
        assert changed.json()["data"]["source"] == original["source"]
        assert second_comfy.calls == []


def test_edited_adoption_keeps_the_actual_six_field_machine_base(tmp_path, png_bytes):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(history=image_history()), comfy_root=root) as client:
        media, source = successful(client, png_bytes)
        payload = body(media, source)
        payload["editor"]["videoPrompt"] = "人工视频提示词，与图像提示不同"
        result = save(client, payload)
        assert result.status_code == 201, result.text
        document = result.json()["data"]
        assert document["revision"]["author"] == "human"
        origin = document["source"]["origin_revision_id"]
        history = client.get(f"/api/v1/workbench/documents/{document['shot']['id']}/revisions").json()["data"]["items"]
        base = next(item for item in history if item["revision"]["id"] == origin)
        assert base["revision"]["author"] == "model_adopted"
        assert base["editor"] == source["engine_execution"]["editor"]
        assert base["source"] == document["source"]
        assert document["editor"]["videoPrompt"] == payload["editor"]["videoPrompt"]


def test_source_projection_refuses_nonterminal_cancelled_and_unbound_records(tmp_path, png_bytes):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(history=image_history()), comfy_root=root) as client:
        media, source = successful(client, png_bytes)
        record = client.app.state.engine_previews.previews[source["model_run"]["id"]]
        url = f"/api/v1/engine-previews/{record.id}/source-capture"
        for field, value in [("phase", "running"), ("cancel_requested", True),
                             ("execution_state", "unknown"), ("cleanup_state", "unknown"),
                             ("submission_state", "unknown"), ("prompt_id", None),
                             ("input_copy_sha256", None), ("submitted_graph_sha256", ""),
                             ("media_sha256", "0" * 64), ("generation_config", {})]:
            original = getattr(record, field)
            setattr(record, field, value)
            response = client.get(url)
            assert response.status_code == 422, (field, response.text)
            refused = save(client, body(media, source), key="refused-" + field)
            assert refused.status_code == 422
            setattr(record, field, original)
        assert client.get("/api/v1/workbench/documents").json()["data"]["items"] == []
        assert client.get("/api/v1/engine-previews/missing/source-capture").status_code == 404


def test_browser_cannot_supply_a_capture_or_change_its_media(tmp_path, png_bytes):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(history=image_history()), comfy_root=root) as client:
        media, source = successful(client, png_bytes)
        payload = body(media, source)
        payload["source"]["raw_response"] = "browser forged response"
        assert save(client, payload).status_code == 422
        payload = body(media, source)
        payload["media_ref_id"] = None
        refused = save(client, payload, "wrong-media")
        assert refused.status_code == 422
        assert refused.json()["error"]["code"] == "SOURCE_BINDING_INVALID"
        assert client.get("/api/v1/workbench/documents").json()["data"]["items"] == []


def test_source_identity_is_the_actual_submitted_graph_without_path_exposure(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media, source = successful(client, png_bytes)
        run, job, execution = source["model_run"], source["job"], source["engine_execution"]
        graph_hash = hashlib.sha256(json.dumps(comfy.submissions[0], ensure_ascii=False,
            sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        assert execution["submitted_graph_sha256"] == graph_hash
        assert execution["generation_config"]["owned_source"]["sha256"] == execution["input_copy_sha256"]
        assert run["id"] == job["id"] == execution["preview_id"] == job["result_ref"]
        assert run["attempt_id"] == job["attempt_id"] == execution["prompt_id"]
        assert run["model_digest"] is None and run["frames"] == []
        assert run["parsed_spec"]["domains"]["user_evidence"] == []
        assert str(root) not in json.dumps(source)
        assert execution["resource_scope"] == "request_execution_and_artifacts_not_model_residency"
        assert execution["observation_status"] == "model_claims_unverified"


def changed_png_with_same_length(path):
    original = path.read_bytes()
    with Image.open(BytesIO(original)) as image:
        size = image.size
        base = image.convert("RGB").getpixel((0, 0))
    for value in range(256):
        output = BytesIO()
        Image.new("RGB", size, (value, base[1], base[2])).save(output, format="PNG", optimize=False)
        candidate = output.getvalue()
        if len(candidate) == len(original) and candidate != original:
            return candidate
    raise AssertionError("fixture must change actual pixels without changing registered length")


def test_replaced_registered_bytes_are_refused_with_cached_and_reopened_media(tmp_path, png_bytes):
    for restart in (False, True):
        case = tmp_path / str(restart)
        root = make_root(case)
        comfy = FakeComfy(history=image_history())
        with client_for(case, comfy, comfy_root=root) as client:
            media = upload(client, png_bytes).json()["data"]
            _, path = client.app.state.media.get(media["id"])
            path.write_bytes(changed_png_with_same_length(path))
            if not restart:
                refused = submit_preview(client, media["id"])
                assert refused.status_code == 422
                assert refused.json()["error"]["code"] == "MEDIA_INVALID"
                assert comfy.calls == []
        if restart:
            fresh = FakeComfy(history=image_history())
            with client_for(case, fresh, comfy_root=root) as client:
                refused = submit_preview(client, media["id"])
                assert refused.status_code == 422
                assert refused.json()["error"]["code"] == "MEDIA_INVALID"
                assert fresh.calls == []


def test_source_changed_after_admission_is_not_submitted_and_request_files_are_cleaned(tmp_path, png_bytes):
    root = make_root(tmp_path)
    comfy = FakeComfy(history=image_history())
    with client_for(tmp_path, comfy, comfy_root=root) as client:
        media = upload(client, png_bytes).json()["data"]
        _, path = client.app.state.media.get(media["id"])
        replacement = changed_png_with_same_length(path)
        original_info, calls, replaced = comfy.object_info, 0, False
        async def change_after_admission():
            nonlocal calls, replaced
            calls += 1
            if calls == 1 and not replaced:
                # The admission of a preview no longer contacts Comfy: the
                # request is accepted first and the worker's preflight is the
                # first object_info call. The owned source is therefore
                # replaced on that FIRST call, which is after the admission and
                # before the verified copy. The second call this test waited
                # for was removed with the admission-time preflight, and since
                # then the hook never fired and the test verified nothing.
                path.write_bytes(replacement)
                replaced = True
            return await original_info()
        comfy.object_info = change_after_admission
        created = submit_preview(client, media["id"])
        assert created.status_code == 202
        result = wait_terminal(client, created.json()["data"]["id"])
        # The oracle is never vacuous: the replacement really happened.
        assert replaced, "the replacement hook never fired; this test would verify nothing"
        assert result["phase"] == "failed"
        assert result["error"]["code"] == "MEDIA_INVALID"
        assert result["cleanup_state"] == "released"
        assert comfy.submissions == []
        assert list((root / "input").iterdir()) == []
        assert client.get("/api/v1/workbench/documents").json()["data"]["items"] == []


def test_comfy_source_cannot_adopt_another_upload_with_identical_content(tmp_path, png_bytes):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(history=image_history()), comfy_root=root) as client:
        media, source = successful(client, png_bytes)
        other = upload(client, png_bytes, key="another-upload").json()["data"]
        assert other["id"] != media["id"] and other["sha256"] == media["sha256"]
        assert save(client, body(other, source), "live-alias").status_code == 422
        original = save(client, body(media, source), "original").json()["data"]
    with client_for(tmp_path, FakeComfy(history=None), comfy_root=root) as client:
        payload = body(other, source)
        payload["source"]["origin_revision_id"] = original["source"]["origin_revision_id"]
        assert save(client, payload, "stored-alias").status_code == 422
        assert len(client.get("/api/v1/workbench/documents").json()["data"]["items"]) == 1


def test_replaced_media_cannot_be_projected_or_saved_after_a_success(tmp_path, png_bytes):
    root = make_root(tmp_path)
    with client_for(tmp_path, FakeComfy(history=image_history()), comfy_root=root) as client:
        media, source = successful(client, png_bytes)
        _, path = client.app.state.media.get(media["id"])
        path.write_bytes(changed_png_with_same_length(path))
        response = client.get(f"/api/v1/engine-previews/{source['model_run']['id']}/source-capture")
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "MEDIA_INVALID"
        assert save(client, body(media, source)).status_code == 422
        assert client.get("/api/v1/workbench/documents").json()["data"]["items"] == []


def test_v2_restore_and_copy_requests_remain_valid_in_the_new_source_overlay(tmp_path, png_bytes):
    root = make_root(tmp_path)
    package = Path(__file__).resolve().parents[2]
    with client_for(tmp_path, FakeComfy(history=image_history()), comfy_root=root) as client:
        media, source = successful(client, png_bytes)
        original = save(client, body(media, source)).json()["data"]
        payload = body(media, source)
        payload["source"]["origin_revision_id"] = original["source"]["origin_revision_id"]
        payload["restore_from_revision_id"] = original["revision"]["id"]
        for name in ("r1-workbench-save-v2", "r1-comfy-source"):
            overlay = json.loads((package / f"contracts/candidates/{name}/overlay.json").read_text())
            definitions = {key: _local_refs(value) for key, value in CANONICAL_OPENAPI["components"]["schemas"].items()}
            definitions.update({key: _local_refs(value) for key, value in overlay["$defs"].items()})
            Draft202012Validator({"$ref": "#/$defs/SaveRequest", "$defs": definitions}).validate(payload)
        restored = client.put("/api/v1/workbench/documents/" + original["shot"]["id"], json=payload,
            headers={"X-LVW-Control": "local-ui", "Idempotency-Key": "restore", "If-Match": original["etag"]})
        assert restored.status_code == 200, restored.text
        copied = save(client, payload, "copy")
        assert copied.status_code == 201, copied.text
        assert copied.json()["data"]["shot"]["id"] != original["shot"]["id"]
        assert copied.json()["data"]["source"]["model_run"]["raw_response"] == source["model_run"]["raw_response"]
