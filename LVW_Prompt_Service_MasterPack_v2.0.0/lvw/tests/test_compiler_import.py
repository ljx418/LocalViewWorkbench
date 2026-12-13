"""Public CPU compile and V0 import over real isolated SQLite, no model calls."""
import copy
import hashlib
import io
import json
import sys

from app.cli import main as cli_main
from app.cli import module_main as cli_module_main
from app.storage import Database
from test_workbench_save import (_client, _spec, _body, _save, _state, AuthorizerDatabase)


def test_cli_module_entry_preserves_utf8_bytes_on_legacy_codepage(tmp_path, monkeypatch):
    spec = _spec()
    spec["text_zh"] = "空镜：雨后街道 🎬"
    request_path = tmp_path / "中文输入.json"
    request_path.write_text(json.dumps({"spec": spec, "target": "natural",
        "rendering": "natural"}, ensure_ascii=False), encoding="utf-8")

    for path, expected_code in ((request_path, 0),
                                (tmp_path / "不应泄漏的路径.json", 1)):
        stdout_bytes, stderr_bytes = io.BytesIO(), io.BytesIO()
        stdout = io.TextIOWrapper(stdout_bytes, encoding="cp1252")
        stderr = io.TextIOWrapper(stderr_bytes, encoding="cp1252")
        with monkeypatch.context() as patch:
            patch.setattr(sys, "stdout", stdout)
            patch.setattr(sys, "stderr", stderr)
            patch.setattr(sys, "argv", ["app.cli", "compile", str(path)])
            assert cli_module_main() == expected_code
            stdout.flush()
            stderr.flush()
            output, error = stdout_bytes.getvalue(), stderr_bytes.getvalue()
        if expected_code == 0:
            assert spec["text_zh"] in json.loads(output.decode("utf-8"))["text"]
            assert spec["text_zh"].encode("utf-8") in output
            assert error == b""
        else:
            diagnostic = json.loads(error.decode("utf-8"))
            assert diagnostic == {"code": "INVALID_REQUEST",
                                  "message": "本地输入无法读取或格式无效"}
            assert str(path).encode("utf-8") not in error
            assert output == b""


def old_json():
    return json.dumps({"schema_version": "lvw.v0.result/1", "source_type": "manual",
        "run_id": None, "analysis_status": "not_requested", "source": None,
        "model_tag": None, "model_digest": None, "raw_response": None, "suggestion": None,
        "draft": {"natural_zh": "空镜：雨后的街道", "natural_en": "", "image_prompt": "图片独立稿",
            "video_prompt": "视频独立稿", "tags": ["含,逗号", "雨后"], "negative": "", "edit_instruction": "保留雨滴，改变色调"},
        "draft_origin": "manual", "warnings": [], "created_at": "2026-11-01T00:00:00Z"},
        ensure_ascii=False, indent=2)


def import_request(client, raw=None, key="import-1"):
    return client.post("/api/v1/workbench/imports/v0", json={"title": "旧稿", "v0_json": raw or old_json()},
        headers={"Idempotency-Key": key, "X-LVW-Control": "local-ui"})


def test_compile_modes_targets_preserve_input_and_no_model(tmp_path):
    client, app = _client(tmp_path)
    with client:
        for mode in ("documentary", "realistic", "scifi", "science", "cinematic", "stylized"):
            spec = _spec(mode=mode, locked=["text_zh"])
            spec["template_id"] = "../../must-not-be-read"
            spec["text_en"] = ""
            spec["domains"]["unknowns"] = ["演出地点未知"]
            original = copy.deepcopy(spec)
            for target, rendering in (("natural", "natural"), ("image", "natural"),
                                      ("edit", "generic"), ("motion", "generic"), ("image", "sd_tags")):
                response = client.post("/api/v1/prompts/compile", json={"spec": spec, "target": target, "rendering": rendering})
                assert response.status_code == 200, response.text
                result = response.json()["data"]
                assert mode in result["template_version"]
                assert any("英文" in warning for warning in result["warnings"])
                if rendering != "sd_tags":
                    assert spec["text_zh"] in result["text"] and "演出地点未知" in result["text"]
                    assert "8K" not in result["text"] or mode == "cinematic"  # template explicitly warns about this token
                assert spec == original
        assert app.state.analysis.provider.calls == 0


def test_compile_incompatible_vendor_and_missing_revision_fail_closed(tmp_path):
    client, _ = _client(tmp_path)
    with client:
        for target, rendering in (("motion", "natural"), ("natural", "sd_tags"), ("edit", "qwen"), ("motion", "h3")):
            response = client.post("/api/v1/prompts/compile", json={"spec": _spec(), "target": target, "rendering": rendering})
            assert response.status_code == 422
        assert client.get("/api/v1/prompts/revisions/missing/export?format=txt").status_code == 404
        assert client.get("/api/v1/prompts/revisions/missing/export?format=zip").status_code == 422


def test_import_restart_edit_restore_and_copy_keep_exact_source(tmp_path):
    client, _ = _client(tmp_path)
    raw = old_json()
    with client:
        response = import_request(client)
        assert response.status_code == 201, response.text
        imported = response.json()["data"]
        source = imported["source"]
        assert imported["revision"]["author"] == "imported"
        assert source["model_run"] is None and source["job"] is None
        assert imported["shot"]["media_ref_id"] is None
        assert source["imported_source"]["v0_json"] == raw
        assert source["imported_source"]["sha256"] == hashlib.sha256(raw.encode()).hexdigest()
        assert imported["editor"]["imagePrompt"] == "图片独立稿"
        assert imported["shot"]["spec"]["tags"] == ["含,逗号", "雨后"]
        assert "保留雨滴，改变色调" in imported["shot"]["spec"]["domains"]["creative_intent"]
    client2, _ = _client(tmp_path)
    with client2:
        reopened = client2.get("/api/v1/workbench/documents/" + imported["shot"]["id"]).json()["data"]
        assert reopened == imported
        body = _body(title="旧稿", spec=copy.deepcopy(imported["shot"]["spec"]), editor=copy.deepcopy(imported["editor"]))
        body["editor"]["naturalZh"] += "\n人工编辑"
        edited_response = _save(client2, body, key="edited", shot_id=imported["shot"]["id"], if_match=imported["etag"])
        assert edited_response.status_code == 200, edited_response.text
        edited = edited_response.json()["data"]
        assert edited["source"] == source
        body["restore_from_revision_id"] = imported["revision"]["id"]
        copied = _save(client2, body, key="copy").json()["data"]
        assert copied["shot"]["id"] != imported["shot"]["id"]
        assert copied["source"] == source
        body["editor"] = imported["editor"]
        body["spec"] = imported["shot"]["spec"]
        restored = _save(client2, body, key="restore", shot_id=imported["shot"]["id"], if_match=edited["etag"]).json()["data"]
        assert restored["source"] == source and restored["revision"]["author"] == "imported"
        original = client2.get(f"/api/v1/workbench/documents/{imported['shot']['id']}/revisions/{imported['revision']['id']}").json()["data"]
        assert original == imported


def test_import_negative_idempotency_and_no_partial_writes(tmp_path):
    client, _ = _client(tmp_path)
    with client:
        first = import_request(client).json()["data"]
        before = _state(tmp_path)
        assert import_request(client).json()["data"] == first
        changed = old_json().replace("旧版不存在", "不同") + " "
        assert import_request(client, changed).status_code == 409
        for raw in ("PK\\x03\\x04../../escaped", "{}", '{"schema_version":1,"schema_version":2}', "{", old_json().replace("lvw.v0.result/1", "unsupported")):
            assert import_request(client, raw, key="invalid").status_code == 422
        assert _state(tmp_path) == before


def test_import_disk_failure_rolls_back_and_source_paths_are_inert(tmp_path):
    database = AuthorizerDatabase(tmp_path / "lvw.sqlite3")
    client, _ = _client(tmp_path, database=database)
    with client:
        assert _save(client, _body()).status_code == 201
        before = _state(tmp_path)
        database.deny = "insert_snapshot"
        assert import_request(client).status_code >= 400
        assert _state(tmp_path) == before
        database.deny = None
        value = json.loads(old_json())
        value["source_type"] = "video"
        value["source"] = {"id": "old", "sha256": "a" * 64, "kind": "video", "display_name": "old.mov",
            "bytes": 100, "width": 10, "height": 10, "duration_seconds": 2,
            "source_root_id": "unregistered", "relative_path": "../../never-open.mov", "availability": "missing",
            "frames": []}
        response = import_request(client, json.dumps(value), key="path")
        assert response.status_code == 201, response.text
        assert response.json()["data"]["shot"]["media_ref_id"] is None


def test_http_cli_compile_export_import_share_services(tmp_path, capsys):
    request = {"spec": _spec(), "target": "natural", "rendering": "natural"}
    request_path = tmp_path / "request.json"
    request_path.write_text(json.dumps(request), encoding="utf-8")
    client, _ = _client(tmp_path)
    with client:
        compiled = client.post("/api/v1/prompts/compile", json=request).json()["data"]
        assert cli_main(["compile", str(request_path)]) == 0
        assert json.loads(capsys.readouterr().out) == compiled
        old_path = tmp_path / "old.json"
        old_path.write_text(old_json(), encoding="utf-8")
        assert cli_main(["import-v0", str(old_path), "--title", "CLI旧稿", "--data-root", str(tmp_path), "--idempotency-key", "cli-import"]) == 0
        imported = json.loads(capsys.readouterr().out)
        revision = imported["revision"]["id"]
        http_json = client.get(f"/api/v1/prompts/revisions/{revision}/export").json()["data"]
        assert cli_main(["export", revision, "--data-root", str(tmp_path)]) == 0
        assert json.loads(capsys.readouterr().out) == http_json
        http_text = client.get(f"/api/v1/prompts/revisions/{revision}/export?format=txt").text
        assert cli_main(["export", revision, "--data-root", str(tmp_path), "--format", "txt"]) == 0
        assert capsys.readouterr().out == http_text
        assert old_path.read_text(encoding="utf-8") == old_json()


def test_compile_rejects_missing_canonical_fields_evidence_and_coercion(tmp_path, capsys):
    client, _ = _client(tmp_path)
    variants = []
    missing = _spec(); missing.pop("schema_version"); variants.append(missing)
    evidence = _spec(); evidence["domains"]["user_evidence"] = [{}]; variants.append(evidence)
    for value in ("", "x" * 129):
        template = _spec(); template["template_id"] = value; variants.append(template)
    version = _spec(); version["template_version"] = ""; variants.append(version)
    coercion = _spec(); coercion["technical"]["fps_intent"] = "24"; variants.append(coercion)
    with client:
        for spec in variants:
            request = {"spec": spec, "target": "natural", "rendering": "natural"}
            response = client.post("/api/v1/prompts/compile", json=request)
            assert response.status_code == 422, response.text
            path = tmp_path / "invalid-compile.json"
            path.write_text(json.dumps(request), encoding="utf-8")
            assert cli_main(["compile", str(path)]) == 1
            captured = capsys.readouterr()
            assert captured.out == ""
            assert json.loads(captured.err)["code"] == "INVALID_REQUEST"


def test_import_rejects_bom_invalid_utf8_and_exponent_overflow_without_writes(tmp_path, capsys):
    client, _ = _client(tmp_path)
    value = json.loads(old_json())
    value["source_type"] = "video"
    value["source"] = {"id": "legacy", "sha256": "a" * 64, "kind": "video", "display_name": "old.mov",
        "bytes": 10, "width": 10, "height": 10, "duration_seconds": 2, "source_root_id": None,
        "relative_path": None, "availability": "missing", "frames": [{"index": 0,
        "target_seconds": "OVERFLOW", "source_pts": None, "time_base_num": None, "time_base_den": None,
        "sha256": "b" * 64, "time_basis": "sample_target"}]}
    overflow = json.dumps(value).replace('"OVERFLOW"', "1e400")
    with client:
        assert _save(client, _body()).status_code == 201
        before = _state(tmp_path)
        for index, raw in enumerate(("\ufeff" + old_json(), overflow)):
            response = import_request(client, raw, key=f"reject-{index}")
            assert response.status_code == 422 and response.json()["error"]["code"] == "PACKAGE_INVALID"
        for index, data in enumerate((("\ufeff" + old_json()).encode(), old_json().encode().replace("雨".encode(), b"\xff"), overflow.encode())):
            path = tmp_path / "invalid-v0.json"; path.write_bytes(data)
            assert cli_main(["import-v0", str(path), "--data-root", str(tmp_path), "--title", "坏文件", "--idempotency-key", f"bad-{index}"]) == 1
            captured = capsys.readouterr(); assert captured.out == ""
            assert json.loads(captured.err)["code"] in {"PACKAGE_INVALID", "INVALID_REQUEST"}
            assert path.read_bytes() == data
        assert _state(tmp_path) == before


def test_stored_legacy_metadata_exports_without_weakening_external_compile(tmp_path, capsys):
    client, app = _client(tmp_path)
    variants = []
    empty = _spec(); empty["template_id"] = ""; variants.append(empty)
    long_id = _spec(); long_id["template_id"] = "x" * 129; variants.append(long_id)
    empty_version = _spec(); empty_version["template_version"] = ""; variants.append(empty_version)
    evidence = _spec(evidence=[{"id": "", "source_type": "user", "source_ref": "",
        "excerpt": "", "verification": "user_supplied", "permission_scope": ""}]); variants.append(evidence)
    with client:
        for index, spec in enumerate(variants):
            saved_response = _save(client, _body(spec=spec), key=f"legacy-save-{index}")
            assert saved_response.status_code == 201, saved_response.text
            saved = saved_response.json()["data"]
            revision = saved["revision"]["id"]
            before = client.get(f"/api/v1/prompts/revisions/{revision}/export").json()["data"]
            state = _state(tmp_path)
            response = client.get(f"/api/v1/prompts/revisions/{revision}/export?format=txt")
            assert response.status_code == 200, response.text
            assert saved["editor"]["naturalZh"] in response.text
            assert cli_main(["export", revision, "--data-root", str(tmp_path), "--format", "txt"]) == 0
            assert capsys.readouterr().out == response.text
            request = {"spec": before["spec_snapshot"], "target": "natural", "rendering": "natural"}
            rejected = client.post("/api/v1/prompts/compile", json=request)
            assert rejected.status_code == 422
            path = tmp_path / "legacy-external-compile.json"
            path.write_text(json.dumps(request), encoding="utf-8")
            assert cli_main(["compile", str(path)]) == 1
            captured = capsys.readouterr(); assert captured.out == ""
            assert json.loads(captured.err)["code"] == "INVALID_REQUEST"
            assert client.get(f"/api/v1/prompts/revisions/{revision}/export").json()["data"] == before
            assert client.get("/api/v1/workbench/documents/" + saved["shot"]["id"]).json()["data"] == saved
            assert _state(tmp_path) == state
        assert app.state.analysis.provider.calls == 0
