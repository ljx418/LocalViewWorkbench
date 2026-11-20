"""Gate-owner CPU fault injection through public readiness/status routes.

This supplemental oracle is outside the implementation candidate. It starts
no OS/model process and makes no real network request.
"""
import json
import pytest
from io import BytesIO
from types import SimpleNamespace

from fastapi.testclient import TestClient
from PIL import Image
from app.config import Settings
from app.errors import AppError
from app.main import create_app
from app.native_runtime import ProtocolState, encode_frame
from app.runtime import OllamaRuntime


@pytest.mark.parametrize('fault', [
    'foreign_nonce', 'root_ready_only', 'job_started_only', 'unreconciled_terminal',
    'live_terminal',
])
def test_bad_managed_protocol_never_reports_model_ready(tmp_path, fault):
    class Provider:
        model = 'gemma4:26b'
        _lease = None
        async def readiness(self):
            return dict(ready=True, model=self.model, reason=None, loaded=True)

    provider = Provider()
    runtime = OllamaRuntime(provider, None, tmp_path)
    state = ProtocolState('a' * 32)
    state.feed_line(encode_frame('ROOT_READY', state.nonce))
    stages = [] if fault == 'root_ready_only' else ['JOB_STARTED']
    if fault in ('foreign_nonce', 'unreconciled_terminal', 'live_terminal'):
        stages.append('LISTENING')
    for stage in stages:
        state.feed_line(encode_frame(stage, state.nonce, pid=12345, birth_ticks=999))
    assert not state.errors, 'fault fixture must first establish valid protocol frames'
    owner = tmp_path/'owner.json'
    owner.write_text(json.dumps(dict(nonce=state.nonce, state='listening', pid=12345,
        birth_ticks=999, listener_owned=True, job_owned=True, job_empty=False)))
    runtime._native = dict(nonce=state.nonce, owner=owner, pipe_state=state,
                           pipe=True, job_required=True)
    runtime.process = SimpleNamespace(pid=45678, returncode=None)
    if fault == 'foreign_nonce':
        state.feed_line(encode_frame('LISTENING', 'b' * 32, pid=12345, birth_ticks=999))
        assert state.errors, 'production protocol parser must observe the injected bad nonce'
    elif fault in ('unreconciled_terminal', 'live_terminal'):
        state.feed_line(encode_frame('JOB_EXITED', state.nonce,
            pid=12345, birth_ticks=999, job_empty=True))
        runtime.process.returncode = 0 if fault == 'unreconciled_terminal' else None
        owner.write_text(json.dumps(dict(nonce=state.nonce, state='exited', pid=12345,
            birth_ticks=888 if fault == 'unreconciled_terminal' else 999,
            listener_owned=False, job_owned=True, job_empty=True)))
        assert state.terminal() is not None, 'terminal cannot admit a new job before owner reconciliation'
    app = create_app(Settings(data_root=tmp_path), provider=provider, runtime=runtime)
    sentinel = object()
    app.state.analysis.runs['manual-sentinel'] = sentinel
    client = TestClient(app, base_url='http://127.0.0.1:18899')
    try:
        readiness = client.get('/api/v1/readiness')
        status = client.get('/api/v1/runtime/status')
        assert readiness.status_code == status.status_code == 200
        assert readiness.json()['data']['ready'] is False, (
            'PROTOCOL_ADMISSION_GAP: public readiness admits ' + fault)
        assert status.json()['data']['ollama']['model_ready'] is False, (
            'PROTOCOL_ADMISSION_GAP: runtime advertises ready after native protocol failure')
        try:
            generation = runtime.current_generation()
        except AppError as error:
            assert error.code == 'RESOURCE_RELEASE_PENDING'
        else:
            assert generation is None
        image = BytesIO()
        Image.new('RGB', (2, 2), (120, 40, 0)).save(image, format='PNG')
        uploaded = client.post('/api/v1/media',
            headers={'Idempotency-Key':'root-protocol-media'},
            files={'file':('synthetic.png', image.getvalue(), 'image/png')})
        assert uploaded.status_code == 201
        denied = client.post('/api/v1/jobs/analyze',
            headers={'Idempotency-Key':'root-protocol-analysis'},
            json={'media_ref_id':uploaded.json()['data']['id'], 'mode':'documentary',
                  'config_profile':'local-default'})
        assert denied.status_code in (409, 503)
        assert denied.json()['error']['code'] in ('RESOURCE_RELEASE_PENDING','MODEL_UNAVAILABLE')
        assert not app.state.analysis.jobs
        assert app.state.analysis.runs['manual-sentinel'] is sentinel
        assert client.get('/health').status_code == 200
    finally:
        client.close()
