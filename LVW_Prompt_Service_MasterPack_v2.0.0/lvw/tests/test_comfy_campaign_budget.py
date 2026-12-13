import hashlib
import time

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.engine_preview import EXPECTED_MODEL_SHA256, MODEL_FILE_NAME, PROFILE_ID
from app.main import create_app


class CampaignComfy:
    def __init__(self, events):
        self.events = events
        self.endpoint = "http://127.0.0.1:8188"
        self.info = {
            "LoadImage": {"input": {"required": {}}},
            "CLIPLoader": {"input": {"required": {"clip_name": [[MODEL_FILE_NAME]],
                                                       "type": [["minimax"]]}}},
            "TextGenerateV2": {"input": {"required": {}}},
            "ShowText|pysssss": {"input": {"required": {}}},
            "SaveImage": {"input": {"required": {}}},
        }

    async def object_info(self):
        self.events.append("object_info")
        return self.info

    async def queue(self):
        self.events.append("queue")
        return {"queue_running": [], "queue_pending": []}

    async def submit(self, graph):
        self.events.append("submit")
        return {"prompt_id": "campaign-prompt-01"}

    async def history(self, prompt_id, timeout_seconds=None):
        return {"status": {"status_str": "success"},
                "outputs": {"5": {"text": ['{"observations":{"scene":"test scene"},'
                                           '"camera":{"shot":"wide"},'
                                           '"positive_prompt":"plain image",'
                                           '"negative_prompt":"no blur","uncertainties":[]}']}}}


def _app(tmp_path, events, debit, validate=None, submit=None):
    root = tmp_path / "comfy"
    (root / "input").mkdir(parents=True)
    (root / "output").mkdir(parents=True)
    model_dir = root / "models" / "text_encoders"
    model_dir.mkdir(parents=True)
    payload = b"campaign-h3-model-fixture"
    (model_dir / MODEL_FILE_NAME).write_bytes(payload)
    expected_digests = {PROFILE_ID: hashlib.sha256(payload).hexdigest()}
    assert expected_digests[PROFILE_ID] != EXPECTED_MODEL_SHA256
    settings = Settings.local(data_root=tmp_path / "data", comfy_root=root)
    comfy = CampaignComfy(events)
    if submit is not None:
        comfy.submit = submit
    return create_app(settings, comfy=comfy, comfy_campaign_debit=debit,
                      comfy_campaign_validate=validate,
                      comfy_model_digest_expectations=expected_digests)


def _upload(client, png_bytes):
    return client.post("/api/v1/media", headers={"Idempotency-Key": "campaign-upload"},
                       files={"file": ("sample.png", png_bytes, "image/png")}).json()["data"]


def _campaign_headers(sample_id, key):
    """The two headers a campaign preview request must carry.

    A campaign run binds a stable request identity, so both the campaign
    sample id and the idempotency key are mandatory.  The production
    constraint is not relaxed for the tests: a request without the key is
    refused by the service itself.
    """
    return {"X-LVW-Campaign-Sample-ID": sample_id, "Idempotency-Key": key}


def _terminal(client, preview_id):
    deadline = time.time() + 5
    while time.time() < deadline:
        data = client.get(f"/api/v1/engine-previews/{preview_id}").json()["data"]
        if data["phase"] in {"succeeded", "failed", "cancelled"}:
            return data
        time.sleep(0.01)
    raise AssertionError("preview did not reach a terminal state")


def test_campaign_header_is_required_and_actual_send_is_debited_first(tmp_path, png_bytes):
    events = []
    actions = []

    def debit(action):
        actions.append(action)
        events.append("debit")

    def validate(action):
        events.append("validate")
        assert action["endpoint"] == "http://127.0.0.1:8188"
        assert action["model_sha256"]

    with TestClient(_app(tmp_path, events, debit, validate)) as client:
        media = _upload(client, png_bytes)
        body = {"media_id": media["id"], "profile_id": PROFILE_ID}
        # The campaign sample id is mandatory: the request is refused
        # before anything leaves this process.
        missing_header = client.post("/api/v1/engine-previews",
            headers={"Idempotency-Key": "campaign-no-sample"}, json=body)
        assert missing_header.status_code == 422
        assert missing_header.json()["error"]["code"] == "CAMPAIGN_SAMPLE_REQUIRED"
        assert events == []
        accepted = client.post("/api/v1/engine-previews",
            headers=_campaign_headers("image-01", "campaign-01"), json=body)
        assert accepted.status_code == 202
        result = _terminal(client, accepted.json()["data"]["id"])
        assert result["phase"] == "succeeded"
    assert events[:1] == ["validate"]
    assert events.index("validate") < events.index("object_info")
    assert events.index("debit") < events.index("submit")
    assert actions[0]["sample_id"] == "image-01"
    assert actions[0]["media_sha256"] == media["sha256"]
    assert actions[0]["workflow_sha256"]
    assert actions[0]["model_sha256"]


def test_a_campaign_request_without_a_request_identity_is_refused(tmp_path, png_bytes):
    """The campaign path binds a stable request identity.

    A campaign preview without an idempotency key is refused by the service
    itself, before the model digest is read and before Comfy is contacted.
    The production constraint is not relaxed for the callers.
    """
    events = []

    def debit(_action):
        events.append("debit")

    def validate(_action):
        events.append("validate")

    with TestClient(_app(tmp_path, events, debit, validate)) as client:
        media = _upload(client, png_bytes)
        body = {"media_id": media["id"], "profile_id": PROFILE_ID}
        response = client.post("/api/v1/engine-previews",
            headers={"X-LVW-Campaign-Sample-ID": "image-01"}, json=body)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "CAMPAIGN_IDEMPOTENCY_REQUIRED"
        assert events == []
        # The refusal gave the admission back.
        assert client.app.state.engine_previews.busy() is False


def test_a_campaign_request_with_the_same_identity_and_the_same_input_is_one_preview(
        tmp_path, png_bytes):
    """The same request identity and the same input is the same preview.

    A repeated POST with the same identity does not submit a second run; it
    returns the preview of the first one.
    """
    events = []

    def debit(_action):
        events.append("debit")

    def validate(_action):
        events.append("validate")

    with TestClient(_app(tmp_path, events, debit, validate)) as client:
        media = _upload(client, png_bytes)
        body = {"media_id": media["id"], "profile_id": PROFILE_ID}
        headers = _campaign_headers("image-01", "campaign-same-key")
        first = client.post("/api/v1/engine-previews", headers=headers, json=body)
        assert first.status_code == 202
        second = client.post("/api/v1/engine-previews", headers=headers, json=body)
        assert second.status_code == 202
        assert second.json()["data"]["id"] == first.json()["data"]["id"]
        result = _terminal(client, first.json()["data"]["id"])
        assert result["phase"] == "succeeded"
        assert events.count("submit") == 1


def test_a_campaign_request_with_the_same_identity_and_another_input_is_refused(
        tmp_path, png_bytes):
    """The same request identity may never carry another input."""
    events = []

    def debit(_action):
        events.append("debit")

    def validate(_action):
        events.append("validate")

    with TestClient(_app(tmp_path, events, debit, validate)) as client:
        media = _upload(client, png_bytes)
        body = {"media_id": media["id"], "profile_id": PROFILE_ID}
        headers = _campaign_headers("image-01", "campaign-reused-key")
        first = client.post("/api/v1/engine-previews", headers=headers, json=body)
        assert first.status_code == 202
        conflict = client.post("/api/v1/engine-previews",
            headers=_campaign_headers("image-02", "campaign-reused-key"), json=body)
        assert conflict.status_code == 409
        assert conflict.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
        result = _terminal(client, first.json()["data"]["id"])
        assert result["phase"] == "succeeded"
        assert events.count("submit") == 1


def test_an_ordinary_request_without_a_request_identity_stays_compatible(tmp_path, png_bytes):
    """The ordinary product path keeps its own contract.

    Without a campaign child receipt the service is not a campaign service,
    so a request without an idempotency key is accepted as before and no
    campaign identity is required.
    """
    events = []
    with TestClient(_app(tmp_path, events, None, None)) as client:
        media = _upload(client, png_bytes)
        response = client.post("/api/v1/engine-previews",
            json={"media_id": media["id"], "profile_id": PROFILE_ID})
        assert response.status_code == 202
        result = _terminal(client, response.json()["data"]["id"])
        assert result["phase"] == "succeeded"
        # No campaign identity was required and no campaign action was taken.
        assert "debit" not in events and "validate" not in events


def test_campaign_debit_rejection_never_submits_to_comfy(tmp_path, png_bytes):
    events = []

    def reject(_action):
        events.append("debit-rejected")
        raise ValueError("scope mismatch")

    def validate(_action):
        events.append("validate")

    with TestClient(_app(tmp_path, events, reject, validate)) as client:
        media = _upload(client, png_bytes)
        accepted = client.post("/api/v1/engine-previews",
            headers=_campaign_headers("wrong-sample", "campaign-debit"),
            json={"media_id": media["id"], "profile_id": PROFILE_ID})
        assert accepted.status_code == 202
        result = _terminal(client, accepted.json()["data"]["id"])
        assert result["phase"] == "failed"
        assert result["submission_state"] == "not_sent"
        assert result["error"]["code"] == "CAMPAIGN_BUDGET_REJECTED"
    assert events.index("validate") < events.index("object_info")
    assert "submit" not in events


def test_campaign_scope_rejection_happens_before_any_comfy_request(tmp_path, png_bytes):
    events = []

    def reject(_action):
        events.append("validate-rejected")
        raise ValueError("wrong sample or endpoint")

    with TestClient(_app(tmp_path, events, lambda _action: events.append("debit"), reject)) as client:
        media = _upload(client, png_bytes)
        response = client.post("/api/v1/engine-previews",
            headers=_campaign_headers("image-01", "campaign-scope"),
            json={"media_id": media["id"], "profile_id": PROFILE_ID})
        assert response.status_code == 202
        result = _terminal(client, response.json()["data"]["id"])
        assert result["phase"] == "failed"
        assert result["error"]["code"] == "CAMPAIGN_SCOPE_REJECTED"
    assert events == ["validate-rejected"]


def test_campaign_transport_failure_stays_charged(tmp_path, png_bytes):
    events = []

    def validate(_action):
        events.append("validate")

    def debit(_action):
        events.append("debit")

    async def failed_submit(_graph):
        events.append("submit")
        raise RuntimeError("transport outcome unknown")

    with TestClient(_app(tmp_path, events, debit, validate, failed_submit)) as client:
        media = _upload(client, png_bytes)
        response = client.post("/api/v1/engine-previews",
            headers=_campaign_headers("image-01", "campaign-transport"),
            json={"media_id": media["id"], "profile_id": PROFILE_ID})
        result = _terminal(client, response.json()["data"]["id"])
        assert result["phase"] == "failed"
        assert result["execution_state"] == "unknown"
    assert events.index("debit") < events.index("submit")
