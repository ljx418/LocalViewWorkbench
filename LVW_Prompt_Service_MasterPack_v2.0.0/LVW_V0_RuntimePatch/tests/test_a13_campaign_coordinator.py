"""The one bounded CPU check for ``tools/a13_campaign_coordinator.py``.

Scope of this check:

* no network, no service, no model, no Comfy run, no GPU;
* no write into the product tree: every fixture lives in a temporary
  directory, and the only ledger that is created is a fixture ledger inside
  that temporary directory, never a ledger of the product;
* the LVW service is replaced by an in-process fake transport, so the three
  production paths and their refusals are exercised without a running
  service;
* the budget authority ledger of the product is only ever opened read-only,
  and this check never reserves, debits, settles or issues a receipt.

The check proves the offline-verifiable three-way flow (media -> preview ->
result) with its negative cases, the manifest and frozen-lane binding and the
child-receipt refusal matrix.  Correction 04 adds the detection of the live
Comfy campaign contract of the one existing authority, the detection of the
campaign path in the production owner source, and the fail-closed offline
issuer that composes exactly the three existing authority calls.  The issuer
is exercised against a recording fake only: this check never reserves, binds,
debits or settles against a real ledger, and it proves that no SQLite file is
opened or created on the way.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import time
import sys
from pathlib import Path

import pytest

PRODUCT_ROOT = Path(__file__).resolve().parents[2]
if str(PRODUCT_ROOT) not in sys.path:
    sys.path.insert(0, str(PRODUCT_ROOT))

from tools import a13_campaign_coordinator as coordinator  # noqa: E402

CANDIDATE_SHA = 'a' * 64
ENDPOINT = 'http://127.0.0.1:8765'


def test_file_digest_reads_in_bounded_chunks(tmp_path, monkeypatch):
    target = tmp_path / 'large-model-fixture.safetensors'
    payload = b'weight-fixture' * 200_000
    target.write_bytes(payload)
    original_open = Path.open
    read_sizes = []

    class BoundedReader:
        def __init__(self, stream):
            self.stream = stream

        def __enter__(self):
            self.stream.__enter__()
            return self

        def __exit__(self, *args):
            return self.stream.__exit__(*args)

        def read(self, size=-1):
            read_sizes.append(size)
            assert 0 < size <= 1024 * 1024
            return self.stream.read(size)

    def tracked_open(path, *args, **kwargs):
        stream = original_open(path, *args, **kwargs)
        return BoundedReader(stream) if path == target else stream

    monkeypatch.setattr(Path, 'open', tracked_open)
    assert coordinator.sha256_file(target) == hashlib.sha256(payload).hexdigest()
    assert len(read_sizes) > 1


# --- helpers ----------------------------------------------------------------
def envelope(data, request_id='req-a13'):
    return {'data': data, 'request_id': request_id, 'schema_version': 'lvw/1'}


def failure(code, message='refused', retryable=False, details=None):
    return {'error': {'code': code, 'message': message, 'retryable': retryable,
                      'details': details or {}}, 'request_id': 'req-a13'}


class FakeTransport:
    """The LVW service, replaced by an in-process handler."""

    def __init__(self, handler):
        self.handler = handler
        self.requests = []

    def request(self, method, path, *, body=None, headers=None):
        self.requests.append({'method': method, 'path': path, 'body': body,
                              'headers': dict(headers or {})})
        status, payload = self.handler(method, path, body, headers or {})
        raw = json.dumps(payload).encode('utf-8') if payload is not None else b''
        return status, {'content-type': 'application/json'}, raw


class Clock:
    """A monotonic clock that advances by a fixed step on every reading."""

    def __init__(self, step=1.0):
        self.now = 0.0
        self.step = step

    def __call__(self):
        value = self.now
        self.now += self.step
        return value


def preview_record(**overrides):
    record = {
        'id': 'prv_a13', 'media_id': 'med_a13', 'media_sha256': '0' * 64,
        'input_copy_sha256': '1' * 64,
        'profile_id': coordinator.PROFILE_ID,
        'model': coordinator.MODEL_FILE_NAME,
        'workflow': 'comfy-workflow/' + coordinator.PROFILE_ID + '/TextGenerateV2',
        'workflow_sha256': '2' * 64,
        'phase': 'succeeded', 'execution_state': 'terminal',
        'submission_state': 'identified', 'prompt_id': 'prompt-abc',
        'shots': [{'id': 'shot-1'}], 'raw': {'text': 'answer'},
        'warnings': [], 'error': None, 'cleanup_state': 'released',
        'output_state': 'verified', 'keyframes': [],
    }
    record.update(overrides)
    return record


def three_way_handler(record=None, *, media_sha256='0' * 64, media_status=201,
                      submit_status=202, get_status=200):
    """The happy path of the three production paths, with overrides."""
    state = {'gets': 0}

    def handler(method, path, body, headers):
        if method == 'POST' and path == coordinator.LvwClient.MEDIA_PATH:
            if media_status != 201:
                return media_status, failure('MEDIA_INVALID', 'refused')
            return media_status, envelope({'id': 'med_a13',
                                           'sha256': media_sha256,
                                           'kind': 'image', 'bytes': 11})
        if method == 'POST' and path == coordinator.LvwClient.PREVIEW_PATH:
            if submit_status != 202:
                return submit_status, failure('RESOURCE_BUSY', 'busy')
            return submit_status, envelope({
                'id': 'prv_a13', 'media_id': 'med_a13',
                'profile_id': coordinator.PROFILE_ID,
                'model': coordinator.MODEL_FILE_NAME,
                'workflow': 'comfy-workflow/' + coordinator.PROFILE_ID,
                'workflow_sha256': '2' * 64})
        if method == 'GET' and path.startswith(
                coordinator.LvwClient.PREVIEW_PATH + '/'):
            state['gets'] += 1
            if get_status == 404:
                return 404, failure('PREVIEW_NOT_FOUND', 'absent')
            return get_status, envelope(record if record is not None
                                        else preview_record())
        raise AssertionError(f'unexpected request {method} {path}')

    handler.state = state
    return handler


def make_item(tmp_path, *, name='sample.bin', payload=b'0123456789',
              sample_id='T01', lane='TEST', kind='image', oversize=False):
    path = tmp_path / name
    path.write_bytes(payload)
    return {'sample_id': sample_id, 'lane': lane, 'kind': kind,
            'path': str(path), 'bytes': len(payload),
            'sha256': hashlib.sha256(payload).hexdigest(),
            'oversize': oversize, 'ceiling_bytes': 20 * 1024 * 1024}


def build_synthetic_root(tmp_path, *, gate='S3_GATE1_CANDIDATE_BOUND',
                         r0_completed=1, v0s1_completed=5):
    """A product root that carries only the sources the coordinator reads."""
    root = tmp_path / 'workspace' / 'repo' / 'product'
    for relative in ('tools', 'plans', 'reports',
                     'LVW_V0_RuntimePatch/custom_nodes/lvw_v0_bridge',
                     'lvw/backend/app', 'lvw/backend/app/workflows', 'samples'):
        (root / relative).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(PRODUCT_ROOT / 'tools/local_program_authority.py',
                    root / 'tools/local_program_authority.py')
    for name in ('authorization-program-v1-complete-03.request.json',
                 'authorization-program-v1-complete-03.approval.json',
                 'authorization-program-v1-local-02.approval.json'):
        shutil.copyfile(PRODUCT_ROOT / 'reports' / name, root / 'reports' / name)
    shutil.copyfile(PRODUCT_ROOT / 'lvw/backend/app/engine_preview.py',
                    root / 'lvw/backend/app/engine_preview.py')
    shutil.copyfile(PRODUCT_ROOT / 'lvw/backend/app/main.py',
                    root / 'lvw/backend/app/main.py')
    for name in ('image.json', 'video.json'):
        shutil.copyfile(PRODUCT_ROOT / 'lvw/backend/app/workflows' / name,
                        root / 'lvw/backend/app/workflows' / name)
    (root / 'plans/execution-control.json').write_text(json.dumps({
        'coordinate': {'stage_id': 'V0-S3', 'gate': gate,
                       'workpack_id': 'WP-A13-TEST', 'state': 'TEST'},
        'development_outline': [
            {'stage_id': 'R0', 'completed_substeps': r0_completed,
             'total_substeps': 2},
            {'stage_id': 'V0-S1', 'completed_substeps': v0s1_completed,
             'total_substeps': 5,
             'human_signoff': 'APPROVED' if v0s1_completed == 5 else 'NOT_SIGNED'},
        ]},
        ensure_ascii=False), encoding='utf-8')
    return root


def synthetic_lanes(root, samples):
    """A two-lane table whose frozen sets live in the synthetic root."""
    frozen = {'schema_version': 'test', 'images': [
        {'sample_id': item['sample_id'], 'sha256': item['sha256'],
         'bytes': item['bytes']} for item in samples], 'videos': []}
    path = root / 'reports/frozen/test-set.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(frozen, ensure_ascii=False), encoding='utf-8')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    other = {'schema_version': 'test', 'images': [
        {'sample_id': 'R01', 'sha256': 'b' * 64, 'bytes': 11}], 'videos': []}
    other_path = root / 'reports/frozen/test-set-r.json'
    other_path.write_text(json.dumps(other, ensure_ascii=False),
                          encoding='utf-8')
    other_digest = hashlib.sha256(other_path.read_bytes()).hexdigest()
    lanes = {
        'TEST-Q': {'name': 'TEST-Q', 'shape': 'q01', 'rows': len(samples),
                   'images': len(samples), 'videos': 0,
                   'sample_ids': tuple(item['sample_id'] for item in samples),
                   'frozen_set_path': 'reports/frozen/test-set.json',
                   'frozen_set_sha256': digest,
                   'minimum_usable_images': 1, 'minimum_usable_videos': 0,
                   'critical_hallucinations_max': 0},
        'TEST-R': {'name': 'TEST-R', 'shape': 'q01', 'rows': 1, 'images': 1,
                   'videos': 0, 'sample_ids': ('R01',),
                   'frozen_set_path': 'reports/frozen/test-set-r.json',
                   'frozen_set_sha256': other_digest,
                   'minimum_usable_images': 1, 'minimum_usable_videos': 0,
                   'critical_hallucinations_max': 0},
    }
    return lanes


def synthetic_manifest(root, lanes, samples, lane='TEST-Q'):
    lane_spec = lanes[lane]
    rows = []
    for item in samples:
        relative = Path(item['path']).relative_to(root)
        rows.append({'sample_id': item['sample_id'],
                     'sha256': item['sha256'],
                     'path': str(relative).replace('\\', '/')})
    document = {'schema': coordinator.MANIFEST_SCHEMA, 'lane': lane,
                'profile_id': coordinator.PROFILE_ID,
                'frozen_set': {'path': lane_spec['frozen_set_path'],
                               'sha256': lane_spec['frozen_set_sha256']},
                'no_replay_rows': [],
                'rows': rows}
    path = root / 'reports/manifest.json'
    path.write_text(json.dumps(document, ensure_ascii=False), encoding='utf-8')
    return path


# --- the production owner source that carries the campaign path --------------
# The two blocks below are the verbatim campaign wiring of the bound
# canonical production owner sources.  They are the fixture of the production
# path detection: the wiring is the canonical one, not an invented one.
CANONICAL_MAIN_EXCERPT = '''    campaign_debit = comfy_campaign_debit
    campaign_validate = comfy_campaign_validate
    if campaign_debit is None and settings.comfy_campaign_child_receipt is not None:
        # Imported only for explicitly receipt-bound local acceptance
        # processes. Ordinary user launches keep the campaign path disabled.
        campaign_path = settings.comfy_campaign_child_receipt
        if (not campaign_path.is_absolute() or campaign_path.is_symlink()
                or not campaign_path.is_file()):
            raise ValueError("LVW_COMFY_CAMPAIGN_CHILD_RECEIPT must be an absolute, non-linked receipt file")
        from tools.local_program_authority import comfy_campaign_action, validate_comfy_campaign
        campaign_debit = lambda action: comfy_campaign_action(campaign_path, action)
        campaign_validate = lambda action: validate_comfy_campaign(campaign_path, action)
    previews = EnginePreviewService(media, settings, client=comfy,
                                     conflict_probe=preview_conflict,
                                     campaign_debit=campaign_debit,
                                     campaign_validate=campaign_validate)
'''

CANONICAL_ENGINE_VALIDATE_EXCERPT = '''            if self.campaign_debit is not None:
                if self.campaign_validate is None:
                    raise AppError("CAMPAIGN_VALIDATOR_MISSING",
                                   "验收预算没有绑定本地预检校验器", status_code=503)
                campaign_template, campaign_workflow_hash = self._read_workflow_asset(workflow)
                action = {
                    "sample_id": campaign_sample_id,
                    "media_sha256": media.sha256,
                    "media_kind": media.kind,
                    "profile_id": profile_id,
                    "model_name": MODEL_FILE_NAME,
                    "workflow_sha256": campaign_workflow_hash,
                    "endpoint": campaign_endpoint,
                }
                try:
                    await asyncio.to_thread(self.campaign_validate, action)
                except Exception as error:
                    raise AppError("CAMPAIGN_SCOPE_REJECTED",
                                   "验收请求未通过本地候选、样本、服务和运行时绑定校验；未访问 Comfy",
                                   status_code=409) from error
'''

CANONICAL_ENGINE_DEBIT_EXCERPT = '''        if self.campaign_debit is not None:
            try:
                self.campaign_debit({
                    "sample_id": record.campaign_sample_id,
                    "media_sha256": record.media_sha256,
                    "media_kind": record.media_kind,
                    "profile_id": record.profile_id,
                    "model_name": record.model,
                    "workflow_sha256": record.workflow_sha256,
                    "endpoint": record.campaign_endpoint or getattr(
                        client, "endpoint", self._connection.endpoint),
                })
            except Exception as error:
                record.submission_state = "not_sent"
                record.execution_state = "not_started"
                raise AppError("CAMPAIGN_BUDGET_REJECTED",
                               "验收预算未允许本次提交；Comfy 未收到工作流",
                               status_code=409) from error
        try:
            response = await client.submit(graph)
'''


def write_production_fixture(base, *, name='production', main_source=None,
                             engine_source=None):
    """A production owner source tree that carries the campaign path."""
    root = Path(base) / name
    (root / 'lvw/backend/app').mkdir(parents=True, exist_ok=True)
    (root / 'lvw/backend/app/main.py').write_text(
        CANONICAL_MAIN_EXCERPT if main_source is None else main_source,
        encoding='utf-8')
    (root / 'lvw/backend/app/engine_preview.py').write_text(
        CANONICAL_ENGINE_VALIDATE_EXCERPT + CANONICAL_ENGINE_DEBIT_EXCERPT
        if engine_source is None else engine_source, encoding='utf-8')
    return root


def production_source_hashes(owner):
    """Pin the exact production-source fixture used by one offline test."""
    return {relative: hashlib.sha256(
                (Path(owner) / relative).read_bytes()).hexdigest()
            for relative in coordinator.PRODUCTION_OWNER_SOURCES}


def campaign_samples(root):
    """Two frozen samples of the synthetic lane, relative to the root."""
    items = []
    for sample_id in ('T01', 'T02'):
        relative = f'samples/{sample_id}.bin'
        path = Path(root) / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(f'sample-{sample_id}'.encode())
        items.append({'sample_id': sample_id, 'relative': relative,
                      'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                      'bytes': path.stat().st_size, 'kind': 'image'})
    return items


def write_model_fixture(path, *, capable=True):
    """Write a minimal but valid safetensors file for the model fixture.

    The issuance path refuses a model that cannot generate text, so the
    fixture has to be a real (tiny) safetensors file.  ``capable=False``
    writes the same file without the output projection, which is the shape of
    a MiniMax H3 conditioning checkpoint.
    """
    header = {
        'model.layers.0.self_attn.q_proj.weight': {
            'dtype': 'F16', 'shape': [4, 4], 'data_offsets': [0, 16]},
    }
    offset = 16
    if capable:
        header['lm_head.weight'] = {
            'dtype': 'F16', 'shape': [8, 4], 'data_offsets': [offset, offset + 32]}
        offset += 32
    raw = json.dumps(header).encode('utf-8')
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'wb') as handle:
        handle.write(len(raw).to_bytes(8, 'little'))
        handle.write(raw)
        handle.write(b'\x00' * offset)
    return path


def build_campaign_inputs(root, samples, *, lane='TEST-Q',
                          candidate='a' * 40,
                          endpoint='http://127.0.0.1:8188',
                          model_capable=True):
    """One explicit issuance input over the synthetic lane."""
    root = Path(root)
    model = root / 'models' / coordinator.MODEL_FILE_NAME
    write_model_fixture(model, capable=model_capable)
    model_sha256 = hashlib.sha256(model.read_bytes()).hexdigest()
    workflows = {}
    runtime = {'model': {'path': str(model), 'sha256': model_sha256}}
    for kind in ('image', 'video'):
        relative = coordinator.CAMPAIGN_WORKFLOW_ASSETS[kind]
        asset = root / relative
        digest = hashlib.sha256(asset.read_bytes()).hexdigest()
        workflows[kind] = {'path': relative, 'sha256': digest}
        runtime['workflow_' + kind] = {'path': str(asset), 'sha256': digest}
    bindings_relative = 'reports/bindings.json'
    bindings_path = root / bindings_relative
    bindings_path.parent.mkdir(parents=True, exist_ok=True)
    bindings_path.write_text(json.dumps(runtime, ensure_ascii=False),
                             encoding='utf-8')
    frozen_relative = 'reports/frozen/source.json'
    frozen_path = root / frozen_relative
    frozen_path.parent.mkdir(parents=True, exist_ok=True)
    frozen_path.write_text('{"frozen":true}', encoding='utf-8')
    frozen_files = [{'path': frozen_relative,
                     'sha256': hashlib.sha256(
                         frozen_path.read_bytes()).hexdigest()}]
    for relative in coordinator.PRODUCTION_OWNER_SOURCES:
        source = root / relative
        frozen_files.append({'path': relative,
                             'sha256': hashlib.sha256(
                                 source.read_bytes()).hexdigest()})
    return {
        'schema': coordinator.ISSUANCE_SCHEMA,
        'lane': lane,
        'campaign_id': 'A13-CAMPAIGN-01',
        'run_id': 'A13-RUN-01',
        'stage_id': coordinator.stage_for_lane(lane),
        'candidate_sha': candidate,
        'endpoint': endpoint,
        'model': {'path': str(model), 'sha256': model_sha256},
        'workflows': workflows,
        'samples': [{'sample_id': item['sample_id'], 'path': item['relative'],
                     'sha256': item['sha256'], 'kind': item['kind']}
                    for item in samples],
        'frozen_files': frozen_files,
        'runtime_bindings': runtime,
        'cleanup_owner': 'lvw-preview-owner',
        'duration_seconds': 3600,
        'budget': {'model_calls': len(samples), 'full_checkpoints': 0},
        'bindings_path': bindings_relative,
    }


def bind_synthetic_campaign_identity(monkeypatch, root):
    """Bind expected immutable identities to deterministic synthetic fixtures."""
    monkeypatch.setattr(coordinator, 'BOUND_PRODUCTION_SOURCE_SHA256',
                        production_source_hashes(root))
    model = root / 'models' / coordinator.MODEL_FILE_NAME
    monkeypatch.setattr(coordinator, 'EXPECTED_MODEL_SHA256',
                        hashlib.sha256(model.read_bytes()).hexdigest())
    monkeypatch.setattr(coordinator, 'EXPECTED_WORKFLOW_SHA256', {
        kind: hashlib.sha256((root / relative).read_bytes()).hexdigest()
        for kind, relative in coordinator.CAMPAIGN_WORKFLOW_ASSETS.items()
    })


class RecordingAuthority:
    """The one existing authority with its three campaign calls recorded.

    The read-only helpers are delegated to the real module; the three
    campaign calls keep the real signatures, are recorded and never reach
    SQLite.  The campaign debit and validator refuse to run at all.
    """

    def __init__(self, module):
        self.module = module
        self.ROOT = module.ROOT
        self.LEDGER = module.LEDGER
        self.COMFY_CAMPAIGN_H3_SCHEMA = module.COMFY_CAMPAIGN_H3_SCHEMA
        self.calls = []
        self.fail_on = None

    def record(self, operation, payload):
        self.calls.append((operation, payload))
        if self.fail_on == operation:
            raise RuntimeError('injected ' + operation + ' failure')

    def approved(self, root):
        return self.module.approved(root)

    def program_paths(self, root):
        return self.module.program_paths(root)

    def digest(self, path):
        return self.module.digest(path)

    def reserve(self, run, stage, budget, seconds, full, *, ledger=None,
                root=None, cpu_fixture=False, download_scope=None,
                comfy_campaign_scope=None):
        self.record('reserve', {
            'run': run, 'stage': stage, 'budget': budget, 'seconds': seconds,
            'full': full, 'ledger': ledger, 'root': root,
            'called_at': time.time(), 'cpu_fixture': cpu_fixture,
            'download_scope': download_scope,
            'comfy_campaign_scope': comfy_campaign_scope})
        return None

    def bind(self, run, child, *, ledger=None, root=None,
             require_comfy_campaign=False):
        self.record('bind', {
            'run': run, 'child': child, 'ledger': ledger, 'root': root,
            'require_comfy_campaign': require_comfy_campaign})
        return None

    def bind_execution(self, run, bindings_path, *, ledger=None,
                       require_comfy_campaign=False,
                       campaign_scope_sha256=None):
        self.record('bind_execution', {
            'run': run, 'bindings_path': bindings_path, 'ledger': ledger,
            'require_comfy_campaign': require_comfy_campaign,
            'campaign_scope_sha256': campaign_scope_sha256})
        return None

    def settle(self, run, observed_calls, *, ledger=None):
        self.record('settle', {'run': run, 'observed_calls': observed_calls,
                               'ledger': ledger})
        return {'run_id': run, 'actual_model_actions': observed_calls}

    def comfy_campaign_action(self, child_path, action):
        raise AssertionError('the offline check must never debit a campaign')

    def validate_comfy_campaign(self, child_path, action):
        raise AssertionError('the offline check must never validate a campaign')


# --- 1. the endpoint admission matrix ---------------------------------------
@pytest.mark.parametrize('endpoint', [
    'http://127.0.0.1:8765',
    'http://127.0.0.1:8765/',
    'http://[::1]:8765',
])
def test_loopback_endpoints_are_admitted(endpoint):
    assert coordinator.require_loopback_endpoint(endpoint)


@pytest.mark.parametrize('endpoint,code', [
    ('http://localhost:8765', 'ENDPOINT_NOT_LOOPBACK'),
    ('http://example.com:8765', 'ENDPOINT_NOT_LOOPBACK'),
    ('http://10.0.0.5:8765', 'ENDPOINT_NOT_LOOPBACK'),
    ('http://0.0.0.0:8765', 'ENDPOINT_NOT_LOOPBACK'),
    ('https://127.0.0.1:8765', 'ENDPOINT_SCHEME_REFUSED'),
    ('http://user:pw@127.0.0.1:8765', 'ENDPOINT_USERINFO_REFUSED'),
    ('http://127.0.0.1:8765/api', 'ENDPOINT_PATH_REFUSED'),
    ('http://127.0.0.1:8765/?x=1', 'ENDPOINT_PATH_REFUSED'),
    ('http://127.0.0.1', 'ENDPOINT_PORT_ABSENT'),
    ('', 'ENDPOINT_ABSENT'),
    (None, 'ENDPOINT_ABSENT'),
])
def test_non_loopback_and_malformed_endpoints_are_refused(endpoint, code):
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.require_loopback_endpoint(endpoint)
    assert error.value.code == code


def test_no_comfy_path_is_reachable_from_the_client():
    client = coordinator.LvwClient(ENDPOINT)
    with pytest.raises(coordinator.A13Stop) as error:
        client._http('GET', '/prompt', allowed=(client.PREVIEW_PATH,))
    assert error.value.code == 'PATH_NOT_ADMITTED'


# --- 2. the two lanes stay separate -----------------------------------------
def test_the_two_production_lanes_never_share_a_sample():
    separation = coordinator.assert_lanes_separate()
    assert separation['sample_intersection'] == 0
    assert separation['q01_rows'] == 18
    assert separation['s3_q16_rows'] == 16
    assert separation['pairwise']['Q01|S3-Q16'] == 0


def test_the_frozen_lane_contracts_are_byte_pinned():
    for lane in ('Q01', 'S3-Q16'):
        document = coordinator.read_frozen_set(lane, PRODUCT_ROOT)
        assert isinstance(document, dict)
        rows = coordinator.frozen_set_rows(lane, document)
        assert len(rows) == coordinator.lane_spec(lane)['rows']


def test_a_frozen_set_with_drifted_bytes_is_refused(tmp_path):
    lane = dict(coordinator.LANES['Q01'])
    lane['frozen_set_path'] = 'reports/frozen/drift.json'
    lane['frozen_set_sha256'] = 'b' * 64
    target = tmp_path / 'reports/frozen/drift.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('{}', encoding='utf-8')
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.read_frozen_set('Q01', tmp_path, {'Q01': lane})
    assert error.value.code == 'FROZEN_SET_DRIFT'


# --- 3. the size ceiling of the production media owner -----------------------
def test_the_media_owner_ceilings_are_read_from_the_owner_source():
    ceilings = coordinator.owner_byte_ceilings(PRODUCT_ROOT)
    assert ceilings['images'] == 20 * 1024 * 1024
    assert ceilings['videos'] == 256 * 1024 * 1024
    assert ceilings['media_owner_sha256'] == hashlib.sha256(
        (PRODUCT_ROOT / 'lvw/backend/app/media.py').read_bytes()).hexdigest()


def test_i07_is_refused_and_no_video_row_is_refused():
    refused = coordinator.oversize_rows('Q01', PRODUCT_ROOT)
    assert [item['sample_id'] for item in refused] == ['I07']
    assert refused[0]['bytes'] == 26545853
    assert refused[0]['ceiling_bytes'] == 20 * 1024 * 1024
    assert refused[0]['refusal'] == coordinator.VERDICT_MEDIA_LIMIT
    assert coordinator.oversize_rows('S3-Q16', PRODUCT_ROOT) == []


def test_an_oversize_row_is_refused_before_any_upload(tmp_path):
    item = make_item(tmp_path, payload=b'0' * 32, oversize=True)
    transport = FakeTransport(three_way_handler())
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == coordinator.VERDICT_MEDIA_LIMIT
    assert row['campaign_disposition'] == \
        'EXPECTED_FIXED_DENOMINATOR_REFUSAL'
    assert coordinator.continue_after_row(row) is True
    assert transport.requests == []


def test_only_manifest_proven_preflight_size_refusal_allows_campaign_continue():
    row = {'verdict': {'code': coordinator.VERDICT_MEDIA_LIMIT},
           'campaign_disposition': 'EXPECTED_FIXED_DENOMINATOR_REFUSAL'}
    assert coordinator.continue_after_row(row) is True
    assert coordinator.continue_after_row({
        'verdict': {'code': coordinator.VERDICT_MEDIA_LIMIT}}) is False
    assert coordinator.continue_after_row({
        'verdict': {'code': coordinator.VERDICT_BUSY},
        'campaign_disposition': 'EXPECTED_FIXED_DENOMINATOR_REFUSAL'}) is False
    assert coordinator.continue_after_row({
        'verdict': {'code': coordinator.VERDICT_MEDIA_LIMIT},
        'campaign_disposition': 'EXPECTED_FIXED_DENOMINATOR_REFUSAL',
        'media_id': 'unexpected'}) is False


def test_only_identity_bound_terminal_failure_with_released_cleanup_continues():
    row = {
        'preview_id': 'prv-a13', 'media_id': 'med-a13',
        'submission_state': 'identified', 'cleanup_state': 'released',
        'verdict': {'code': coordinator.VERDICT_FAILED, 'terminal': True,
                    'phase': 'failed', 'execution_state': 'terminal',
                    'submission_state': 'identified',
                    'cleanup_state': 'released'},
    }
    assert coordinator.continue_after_row(row) is True
    for patch in (
            {'cleanup_state': 'pending'},
            {'submission_state': 'identity_unconfirmed'},
            {'preview_id': None},
            {'verdict': {'code': coordinator.VERDICT_FAILED,
                         'terminal': False, 'phase': 'failed',
                         'execution_state': 'terminal',
                         'submission_state': 'identified',
                         'cleanup_state': 'released'}}):
        candidate = {**row, **patch}
        assert coordinator.continue_after_row(candidate) is False


def test_campaign_records_terminal_failure_and_continues_but_stops_on_busy(
        tmp_path, monkeypatch):
    items = [{'sample_id': 'I06'}, {'sample_id': 'I07'},
             {'sample_id': 'I08'}, {'sample_id': 'I09'}]
    monkeypatch.setattr(coordinator, 'campaign_preflight', lambda **kwargs: {
        'plan': {'lane': 'Q01', 'rows': items},
        'budget_contract': {'usable': True},
        'child': {'child_sha256': 'child-hash'}, 'endpoint': ENDPOINT})
    visited = []
    def fake_coordinate(client, item, **kwargs):
        visited.append(item['sample_id'])
        if item['sample_id'] == 'I07':
            return {'sample_id': 'I07',
                    'verdict': {'code': coordinator.VERDICT_MEDIA_LIMIT,
                                'terminal': False},
                    'campaign_disposition':
                        'EXPECTED_FIXED_DENOMINATOR_REFUSAL'}
        if item['sample_id'] == 'I08':
            return {'sample_id': 'I08',
                    'preview_id': 'prv-a13', 'media_id': 'med-a13',
                    'submission_state': 'identified',
                    'cleanup_state': 'released',
                    'verdict': {'code': coordinator.VERDICT_FAILED,
                                'terminal': True, 'phase': 'failed',
                                'execution_state': 'terminal',
                                'submission_state': 'identified',
                                'cleanup_state': 'released'}}
        if item['sample_id'] == 'I09':
            return {'sample_id': 'I09',
                    'verdict': {'code': coordinator.VERDICT_BUSY,
                                'terminal': False}}
        return {'sample_id': item['sample_id'],
                'verdict': {'code': coordinator.VERDICT_SUCCEEDED,
                            'terminal': True}}
    monkeypatch.setattr(coordinator, 'coordinate_row', fake_coordinate)
    class BoundClient:
        endpoint = ENDPOINT
    receipt = coordinator.run_campaign(
        manifest_path='unused', child_path='unused',
        candidate_sha256='a' * 64, endpoint=ENDPOINT,
        receipt_path=tmp_path / 'receipt.json', client=BoundClient(),
        authority=object())
    assert visited == ['I06', 'I07', 'I08', 'I09']
    assert [row['verdict']['code'] for row in receipt['rows']] == [
        coordinator.VERDICT_SUCCEEDED, coordinator.VERDICT_MEDIA_LIMIT,
        coordinator.VERDICT_FAILED, coordinator.VERDICT_BUSY]
    assert receipt['row_count'] == 4
    assert receipt['completed'] == 1


# --- 4. the manifest binding -------------------------------------------------
def test_a_bound_manifest_is_accepted(tmp_path):
    root = build_synthetic_root(tmp_path)
    sample = make_item(root, name='sample.bin', sample_id='T01')
    lanes = synthetic_lanes(root, [sample])
    manifest = synthetic_manifest(root, lanes, [sample])
    plan = coordinator.verify_manifest(manifest, root=root, lanes=lanes,
                                       ceilings={'images': 20 * 1024 * 1024,
                                                 'videos': 256 * 1024 * 1024})
    assert plan['lane'] == 'TEST-Q'
    assert plan['row_count'] == 1
    assert plan['rows'][0]['sha256'] == sample['sha256']
    assert plan['lanes']['sample_intersection'] == 0


@pytest.mark.parametrize('mutate,code', [
    ('unknown_row', 'MANIFEST_ROW_NOT_IN_FROZEN_SET'),
    ('row_digest', 'MANIFEST_ROW_DIGEST_MISMATCH'),
    ('sample_drift', 'MANIFEST_SAMPLE_DRIFT'),
    ('path_escape', 'MANIFEST_ROW_PATH_INVALID'),
    ('frozen_digest', 'MANIFEST_FROZEN_SET_DIGEST_MISMATCH'),
    ('frozen_path', 'MANIFEST_FROZEN_SET_PATH_MISMATCH'),
    ('profile', 'MANIFEST_PROFILE_MISMATCH'),
    ('schema', 'MANIFEST_SCHEMA_MISMATCH'),
    ('row_set', 'MANIFEST_ROW_SET_MISMATCH'),
])
def test_a_manifest_that_leaves_the_frozen_contract_is_refused(tmp_path, mutate,
                                                               code):
    root = build_synthetic_root(tmp_path)
    first = make_item(root, name='sample.bin', sample_id='T01')
    second = make_item(root, name='other.bin', payload=b'9876543210',
                       sample_id='T02')
    samples = [first, second]
    lanes = synthetic_lanes(root, samples)
    manifest = synthetic_manifest(root, lanes, samples)
    document = json.loads(manifest.read_text(encoding='utf-8'))
    if mutate == 'unknown_row':
        document['rows'][0]['sample_id'] = 'ZZ9'
    elif mutate == 'row_digest':
        document['rows'][0]['sha256'] = 'c' * 64
    elif mutate == 'sample_drift':
        (root / document['rows'][0]['path']).write_bytes(b'drifted')
    elif mutate == 'path_escape':
        document['rows'][0]['path'] = '../outside.bin'
    elif mutate == 'frozen_digest':
        document['frozen_set']['sha256'] = 'd' * 64
    elif mutate == 'frozen_path':
        document['frozen_set']['path'] = 'reports/frozen/other.json'
    elif mutate == 'profile':
        document['profile_id'] = 'other-profile'
    elif mutate == 'schema':
        document['schema'] = 'other/1'
    elif mutate == 'row_set':
        document['rows'] = document['rows'][:1]
    manifest.write_text(json.dumps(document, ensure_ascii=False),
                        encoding='utf-8')
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.verify_manifest(manifest, root=root, lanes=lanes)
    assert error.value.code == code


# --- 5. the three-way flow and its negative cases ----------------------------
def test_the_three_way_flow_records_the_full_identity(tmp_path):
    item = make_item(tmp_path)
    record = preview_record(media_sha256=item['sha256'])
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item, timeout=900.0)
    assert row['verdict']['code'] == coordinator.VERDICT_SUCCEEDED
    assert row['media_id'] == 'med_a13'
    assert row['media_sha256'] == item['sha256']
    assert row['preview_media_sha256'] == item['sha256']
    assert row['preview_id'] == 'prv_a13'
    assert row['profile_id'] == coordinator.PROFILE_ID
    assert row['model'] == coordinator.MODEL_FILE_NAME
    assert row['workflow_sha256'] == '2' * 64
    assert row['prompt_id'] == 'prompt-abc'
    assert row['phase'] == 'succeeded'
    assert row['execution_state'] == 'terminal'
    assert row['submission_state'] == 'identified'
    assert row['output_state'] == 'verified'
    assert row['cleanup_state'] == 'released'
    assert row['shots'] == [{'id': 'shot-1'}]
    assert row['raw'] == {'text': 'answer'}
    paths = [request['path'] for request in transport.requests]
    assert paths == ['/api/v1/media', '/api/v1/engine-previews',
                     '/api/v1/engine-previews/prv_a13']


def test_a_result_of_another_media_hash_is_not_a_success(tmp_path):
    item = make_item(tmp_path)
    record = preview_record(media_sha256='9' * 64)
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item, timeout=900.0)
    assert row['verdict']['code'] == coordinator.VERDICT_SOURCE_MISMATCH
    assert row['verdict']['terminal'] is False


def test_a_preview_id_mismatch_is_not_a_success(tmp_path):
    item = make_item(tmp_path)
    record = preview_record(id='prv_other')
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == coordinator.VERDICT_ID_MISMATCH
    assert row['verdict']['terminal'] is False


def test_a_result_of_another_media_is_not_a_success(tmp_path):
    item = make_item(tmp_path)
    record = preview_record(media_id='med_other')
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == coordinator.VERDICT_SOURCE_MISMATCH


def test_a_missing_state_field_is_unknown(tmp_path):
    item = make_item(tmp_path)
    record = preview_record()
    del record['cleanup_state']
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == coordinator.VERDICT_STATE_UNKNOWN


def test_an_unknown_execution_state_is_not_a_success(tmp_path):
    item = make_item(tmp_path)
    record = preview_record(execution_state='unknown')
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == coordinator.VERDICT_STATE_UNKNOWN


def test_an_unidentified_submission_is_not_a_success(tmp_path):
    item = make_item(tmp_path)
    record = preview_record(submission_state='identity_unconfirmed')
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == coordinator.VERDICT_STATE_UNKNOWN


def test_pre_response_identity_state_is_pending_for_existing_preview_id():
    record = preview_record(
        phase='running', execution_state='unknown',
        submission_state='identity_unconfirmed', prompt_id=None,
        cleanup_state='pending', output_state='not_applicable')
    verdict = coordinator.classify_preview(
        record, preview_id='prv_a13', media_id='med_a13')
    assert verdict['code'] == coordinator.VERDICT_PENDING
    assert verdict['terminal'] is False


def test_pre_response_identity_state_polls_to_the_same_preview_terminal():
    pending = preview_record(
        phase='running', execution_state='unknown',
        submission_state='identity_unconfirmed', prompt_id=None,
        cleanup_state='pending', output_state='not_applicable')
    terminal = preview_record()

    class TwoPhasePreviewClient:
        def __init__(self):
            self.reads = 0

        def get_preview(self, _preview_id):
            self.reads += 1
            return pending if self.reads == 1 else terminal

    client = TwoPhasePreviewClient()
    verdict = coordinator.poll_preview(
        client, preview_id='prv_a13', media_id='med_a13', timeout=30,
        interval=0.01, clock=Clock(step=0.01), sleep=lambda _seconds: None)
    assert verdict['code'] == coordinator.VERDICT_SUCCEEDED
    assert verdict['terminal'] is True
    assert client.reads == 2


def test_ambiguous_submission_state_is_still_unknown_while_running():
    record = preview_record(
        phase='running', execution_state='unknown', submission_state='unknown',
        prompt_id=None, cleanup_state='pending',
        output_state='not_applicable')
    verdict = coordinator.classify_preview(
        record, preview_id='prv_a13', media_id='med_a13')
    assert verdict['code'] == coordinator.VERDICT_STATE_UNKNOWN
    assert verdict['terminal'] is False


def test_a_succeeded_row_without_a_prompt_id_is_inconsistent(tmp_path):
    item = make_item(tmp_path)
    record = preview_record(prompt_id=None)
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == coordinator.VERDICT_STATE_INCONSISTENT


def test_an_absent_result_is_not_a_success(tmp_path):
    item = make_item(tmp_path)
    transport = FakeTransport(three_way_handler(media_sha256=item['sha256'],
                                                get_status=404))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == coordinator.VERDICT_RESULT_ABSENT
    assert row['verdict']['terminal'] is True


def test_a_busy_before_the_submit_is_never_resubmitted(tmp_path):
    item = make_item(tmp_path)
    transport = FakeTransport(three_way_handler(media_sha256=item['sha256'],
                                                submit_status=409))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == coordinator.VERDICT_BUSY
    assert row['verdict']['service_error_code'] == 'RESOURCE_BUSY'
    methods = [(request['method'], request['path'])
               for request in transport.requests]
    assert methods == [('POST', '/api/v1/media'),
                       ('POST', '/api/v1/engine-previews')]
    preview_request = transport.requests[1]
    assert preview_request['headers']['X-LVW-Campaign-Sample-ID'] == item['sample_id']


def test_a_missing_campaign_sample_id_fails_before_request(tmp_path):
    transport = FakeTransport(three_way_handler())
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    with pytest.raises(coordinator.A13Stop, match='CAMPAIGN_SAMPLE_ID_ABSENT'):
        client.submit_preview('med_a13', campaign_sample_id=None)
    assert transport.requests == []


def test_preview_submit_timeout_recovers_same_id_without_resubmission():
    preview = preview_record()
    reads = {"count": 0}

    def handler(method, path, body, headers):
        if method == "POST" and path == "/api/v1/engine-previews":
            raise coordinator.A13Stop("LVW_REQUEST_TIMEOUT", "simulated slow model hash")
        if method == "GET" and path.endswith("/requests/a13-Q01-I02-hash"):
            reads["count"] += 1
            if reads["count"] == 1:
                return 200, envelope({"request_id": "a13-Q01-I02-hash",
                                      "state": "preparing"})
            return 200, envelope({"request_id": "a13-Q01-I02-hash",
                                  "state": "accepted", "preview_id": preview["id"],
                                  "preview": preview})
        raise AssertionError((method, path))

    transport = FakeTransport(handler)
    clock = Clock(step=0.1)
    client = coordinator.LvwClient(
        ENDPOINT, transport=transport, submit_recovery_timeout=5,
        submit_recovery_interval=0.01, clock=clock, sleep=lambda _seconds: None)
    result = client.submit_preview("med_a13", campaign_sample_id="I02",
                                   idempotency_key="a13-Q01-I02-hash")
    assert result["id"] == preview["id"]
    posts = [item for item in transport.requests
             if item["method"] == "POST" and item["path"] == "/api/v1/engine-previews"]
    assert len(posts) == 1
    assert posts[0]["headers"]["Idempotency-Key"] == "a13-Q01-I02-hash"
    assert reads["count"] == 2


def test_the_row_keeps_its_own_timings_and_merges_the_preview_breakdown(tmp_path):
    """The timings of one row have two layers and neither replaces the other.

    The coordinator measures the upload and the submit itself; the service
    reports the phases of the run.  The row keeps both, and the measured
    values are never overwritten by the reported ones.
    """
    item = make_item(tmp_path)
    preview_timings = {'comfy_model_load': None, 'comfy_queue_wait': None,
                       'comfy_inference': None, 'preprocessing': 11,
                       'comfy_submit': 22,
                       'comfy_queue_inference_result_polling': 33,
                       'result_parse': 44, 'cleanup': 55}
    record = preview_record(media_sha256=item['sha256'],
                            timings_ms=preview_timings)
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == coordinator.VERDICT_SUCCEEDED
    timings = row['timings_ms']
    # The first layer: what this coordinator measured itself.
    assert isinstance(timings['media_upload'], int)
    assert isinstance(timings['submit_and_hash_validation'], int)
    # The second layer: what the service reported about the run.
    assert timings['preview_terminal_polling'] == 33
    assert timings['preview'] == preview_timings
    assert row['preview_timings_ms'] == preview_timings
    # The reported layer never replaces the measured one, and every phase of
    # the reported layer is still readable.
    assert 'media_upload' in timings and 'submit_and_hash_validation' in timings
    assert timings['preview']['comfy_model_load'] is None
    assert timings['preview']['preprocessing'] == 11
    # The row itself keeps the identity fields of the run.
    assert row['media_id'] == 'med_a13'
    assert row['preview_id'] == 'prv_a13'
    assert row['prompt_id'] == 'prompt-abc'


def test_a_submit_timeout_whose_recovery_fails_still_seals_the_submit_time(tmp_path):
    """A failed recovery still leaves the measured submit time behind.

    The submit is not repeated; the recovery reads the same request identity
    and reports the failure it found, and the row keeps the time that was
    really spent before the refusal.
    """
    item = make_item(tmp_path)
    reads = {'count': 0}

    def handler(method, path, body, headers):
        if method == 'POST' and path == coordinator.LvwClient.MEDIA_PATH:
            return 201, envelope({'id': 'med_a13', 'sha256': item['sha256'],
                                   'kind': 'image', 'bytes': 11})
        if method == 'POST' and path == coordinator.LvwClient.PREVIEW_PATH:
            raise coordinator.A13Stop('LVW_REQUEST_TIMEOUT', 'simulated timeout')
        if method == 'GET' and '/requests/' in path:
            reads['count'] += 1
            return 200, envelope({'request_id': 'a13-TEST-T01-' + item['sha256'][:16],
                                   'state': 'failed',
                                   'error': {'code': 'MODEL_DIGEST_MISMATCH',
                                             'message': 'refused'}})
        raise AssertionError((method, path))

    transport = FakeTransport(handler)
    client = coordinator.LvwClient(
        ENDPOINT, transport=transport, submit_recovery_timeout=5,
        submit_recovery_interval=0.01, clock=Clock(step=0.1),
        sleep=lambda _seconds: None)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == 'SUBMISSION_FAILED_RECOVERED'
    assert row['failed_stage'] == 'submit'
    assert reads['count'] == 1
    posts = [entry for entry in transport.requests
             if entry['method'] == 'POST' and entry['path'] == coordinator.LvwClient.PREVIEW_PATH]
    assert len(posts) == 1
    # The measured time of the submit is sealed even though the submit never
    # reached an accepted state.
    assert isinstance(row['timings_ms']['submit_and_hash_validation'], int)
    assert row['timings_ms']['submit_and_hash_validation'] >= 0
    assert isinstance(row['timings_ms']['media_upload'], int)


def test_a_missing_request_identity_after_a_restart_is_never_replayed(tmp_path):
    """The identity of an earlier process is unknown, so nothing is re-sent.

    After a restart of the service the request identity of the timed-out
    submit cannot be found.  The coordinator keeps reading, never posts a
    second time, and fails closed with an unknown state.
    """
    item = make_item(tmp_path)
    reads = {'count': 0}

    def handler(method, path, body, headers):
        if method == 'POST' and path == coordinator.LvwClient.MEDIA_PATH:
            return 201, envelope({'id': 'med_a13', 'sha256': item['sha256'],
                                   'kind': 'image', 'bytes': 11})
        if method == 'POST' and path == coordinator.LvwClient.PREVIEW_PATH:
            raise coordinator.A13Stop('LVW_REQUEST_TIMEOUT', 'simulated timeout')
        if method == 'GET' and '/requests/' in path:
            reads['count'] += 1
            return 404, failure('NOT_FOUND', 'unknown request identity')
        raise AssertionError((method, path))

    transport = FakeTransport(handler)
    client = coordinator.LvwClient(
        ENDPOINT, transport=transport, submit_recovery_timeout=3,
        submit_recovery_interval=0.01, clock=Clock(step=1.0),
        sleep=lambda _seconds: None)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == 'SUBMISSION_STATE_UNKNOWN'
    assert row['failed_stage'] == 'submit'
    posts = [entry for entry in transport.requests
             if entry['method'] == 'POST' and entry['path'] == coordinator.LvwClient.PREVIEW_PATH]
    assert len(posts) == 1
    # Only read-only lookups followed the one submit.
    assert reads['count'] >= 1
    assert all(entry['method'] == 'GET' for entry in transport.requests[2:])
    assert isinstance(row['timings_ms']['submit_and_hash_validation'], int)


def test_a_busy_after_the_accepted_submit_is_not_a_success(tmp_path):
    item = make_item(tmp_path)
    record = preview_record(phase='failed', execution_state='unknown',
                             error={'code': 'RESOURCE_BUSY', 'message': 'busy',
                                    'retryable': False, 'details': {}})
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == coordinator.VERDICT_BUSY
    assert row['verdict']['terminal'] is False


def test_a_timeout_is_not_a_success(tmp_path):
    item = make_item(tmp_path)
    record = preview_record(phase='running', execution_state='running')
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item, timeout=0.0, clock=Clock(),
                                     sleep=lambda _seconds: None)
    assert row['verdict']['code'] == coordinator.VERDICT_TIMEOUT


def test_transient_preview_get_timeout_retries_only_the_read():
    record = preview_record()

    class FlakyClient:
        def __init__(self):
            self.reads = 0

        def get_preview(self, _preview_id):
            self.reads += 1
            if self.reads == 1:
                raise TimeoutError('one delayed status response')
            return record

    client = FlakyClient()
    verdict = coordinator.poll_preview(
        client, preview_id='prv_a13', media_id='med_a13', timeout=60,
        interval=0.01, clock=Clock(step=0.01), sleep=lambda _seconds: None)
    assert verdict['code'] == coordinator.VERDICT_SUCCEEDED
    assert client.reads == 2


def test_repeated_preview_get_timeouts_stop_without_replaying_submission():
    class UnavailableClient:
        def __init__(self):
            self.reads = 0

        def get_preview(self, _preview_id):
            self.reads += 1
            raise TimeoutError('status read unavailable')

    client = UnavailableClient()
    verdict = coordinator.poll_preview(
        client, preview_id='prv_a13', media_id='med_a13', timeout=60,
        interval=0.01, clock=Clock(step=0.01), sleep=lambda _seconds: None)
    assert verdict['code'] == coordinator.VERDICT_STATE_UNKNOWN
    assert verdict['terminal'] is False
    assert client.reads == coordinator.MAX_CONSECUTIVE_PREVIEW_READ_ERRORS


def test_preview_get_retry_does_not_start_after_original_deadline():
    class OneTimeoutThenSuccess:
        def __init__(self):
            self.reads = 0

        def get_preview(self, _preview_id):
            self.reads += 1
            if self.reads == 1:
                raise TimeoutError('delayed status response')
            return preview_record()

    clock = Clock(step=0.0)
    client = OneTimeoutThenSuccess()

    def sleep_past_deadline(_seconds):
        clock.now += 2.0

    verdict = coordinator.poll_preview(
        client, preview_id='prv_a13', media_id='med_a13', timeout=1.0,
        interval=2.0, clock=clock, sleep=sleep_past_deadline)
    assert verdict['code'] == coordinator.VERDICT_TIMEOUT
    assert verdict['terminal'] is False
    assert client.reads == 1


def test_a_late_result_after_the_deadline_is_not_a_success(tmp_path):
    item = make_item(tmp_path)
    transport = FakeTransport(three_way_handler(media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item, timeout=0.0, clock=Clock(),
                                     sleep=lambda _seconds: None)
    assert row['verdict']['code'] == coordinator.VERDICT_LATE_RESULT
    assert row['verdict']['late_of'] == coordinator.VERDICT_SUCCEEDED


def test_a_cancelled_run_is_never_a_success(tmp_path):
    item = make_item(tmp_path)
    record = preview_record(phase='cancelled', execution_state='terminal',
                             output_state='not_applicable')
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item, timeout=900.0, clock=Clock(),
                                     sleep=lambda _seconds: None)
    assert row['verdict']['code'] == coordinator.VERDICT_CANCELLED


def test_a_cancelled_late_result_is_not_a_success(tmp_path):
    item = make_item(tmp_path)
    record = preview_record(phase='cancelled', execution_state='terminal',
                             output_state='not_applicable')
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item, timeout=0.0, clock=Clock(),
                                     sleep=lambda _seconds: None)
    assert row['verdict']['code'] == coordinator.VERDICT_LATE_RESULT
    assert row['verdict']['late_of'] == coordinator.VERDICT_CANCELLED


def test_a_media_hash_that_is_not_the_frozen_sample_is_refused(tmp_path):
    item = make_item(tmp_path)
    transport = FakeTransport(three_way_handler(media_sha256='e' * 64))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, item)
    assert row['verdict']['code'] == coordinator.VERDICT_MEDIA_HASH_MISMATCH
    methods = [request['method'] for request in transport.requests]
    assert methods == ['POST']


# --- 6. the child receipt refusal matrix ------------------------------------
def build_child_fixture(tmp_path):
    """A child receipt, a fixture ledger and the files it binds."""
    root = build_synthetic_root(tmp_path)
    frozen = root / 'reports/frozen/source.json'
    frozen.parent.mkdir(parents=True, exist_ok=True)
    frozen.write_text('{"frozen":true}', encoding='utf-8')
    sample = root / 'reports/frozen/sample.bin'
    sample.write_bytes(b'0123456789')
    authority = coordinator.load_authority(root)
    ledger = coordinator.authority_ledger_path(authority)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    receipt = {
        'schema': coordinator.CHILD_SCHEMA, 'scope': coordinator.CHILD_SCOPE,
        'lane': 'TEST-Q', 'stage_id': coordinator.STAGE_ID,
        'run_id': 'A13-TEST-01', 'candidate_sha256': CANDIDATE_SHA,
        'program': 'reports/authorization-program-v1-complete-03.approval.json',
        'program_sha256': authority.digest(
            root / 'reports/authorization-program-v1-complete-03.approval.json'),
        'issued_at': 1000.0, 'expires_at': 4600.0,
        'budget_ledger': str(ledger),
        'frozen_files': [{'path': 'reports/frozen/source.json',
                          'sha256': hashlib.sha256(
                              frozen.read_bytes()).hexdigest()}],
        'samples': [{'path': 'reports/frozen/sample.bin',
                     'sha256': hashlib.sha256(sample.read_bytes()).hexdigest()}],
    }
    path = root / 'reports/child-receipt.json'
    path.write_text(json.dumps(receipt, ensure_ascii=False), encoding='utf-8')
    return root, authority, ledger, receipt, path


def bind_reservation(ledger, run_id, child_path, child_hash, *, active=1,
                     expires=4600.0, stage='V0-S3'):
    """Bind one reservation row in the fixture ledger of the temporary root."""
    with sqlite3.connect(ledger) as db:
        db.execute('CREATE TABLE IF NOT EXISTS children (run TEXT PRIMARY KEY, '
                   'stage TEXT, cap INTEGER, seconds INTEGER, full INTEGER, '
                   'cpu INTEGER, starts TEXT, issued REAL, expires REAL, '
                   'calls INTEGER DEFAULT 0, checkpoint INTEGER DEFAULT 0, '
                   'active INTEGER DEFAULT 1, elapsed INTEGER DEFAULT 0, '
                   'child_path TEXT, child_hash TEXT, bindings_path TEXT, '
                   'bindings_hash TEXT)')
        db.execute('INSERT OR REPLACE INTO children(run,stage,cap,seconds,full,'
                   'cpu,starts,issued,expires,active,child_path,child_hash) '
                   'VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                   (run_id, stage, 1, 3600, 0, 0, '[]', 1000.0, expires,
                    active, str(child_path), child_hash))
        db.commit()


def test_a_bound_and_fresh_child_receipt_is_accepted(tmp_path):
    root, authority, ledger, receipt, path = build_child_fixture(tmp_path)
    bind_reservation(ledger, receipt['run_id'], path.resolve(),
                     hashlib.sha256(path.read_bytes()).hexdigest())
    verified = coordinator.verify_child_receipt(
        path, lane_name='TEST-Q', candidate_sha256=CANDIDATE_SHA,
        authority=authority, now=2000.0, root=root)
    assert verified['run_id'] == 'A13-TEST-01'
    assert verified['scope'] == coordinator.CHILD_SCOPE
    assert verified['child_sha256'] == hashlib.sha256(
        path.read_bytes()).hexdigest()


@pytest.mark.parametrize('mutate,code', [
    ('expired', 'CHILD_RECEIPT_EXPIRED'),
    ('scope', 'CHILD_RECEIPT_SCOPE_MISMATCH'),
    ('lane', 'CHILD_RECEIPT_LANE_MISMATCH'),
    ('candidate', 'CHILD_RECEIPT_CANDIDATE_MISMATCH'),
    ('program', 'CHILD_RECEIPT_PROGRAM_MISMATCH'),
    ('program_digest', 'CHILD_RECEIPT_PROGRAM_DIGEST_MISMATCH'),
    ('lifetime', 'CHILD_RECEIPT_LIFETIME_ABSENT'),
    ('ledger', 'CHILD_RECEIPT_LEDGER_MISMATCH'),
    ('frozen_drift', 'CHILD_RECEIPT_FROZEN_FILE_DRIFT'),
    ('sample_drift', 'CHILD_RECEIPT_SAMPLE_DRIFT'),
    ('schema', 'CHILD_RECEIPT_SCHEMA_MISMATCH'),
    ('stage', 'CHILD_RECEIPT_STAGE_MISMATCH'),
])
def test_a_child_receipt_that_leaves_the_contract_is_refused(tmp_path, mutate,
                                                             code):
    root, authority, ledger, receipt, path = build_child_fixture(tmp_path)
    bind_reservation(ledger, receipt['run_id'], path.resolve(),
                     hashlib.sha256(path.read_bytes()).hexdigest())
    now = 2000.0
    if mutate == 'expired':
        now = 5000.0
    elif mutate == 'scope':
        receipt['scope'] = 'OTHER_SCOPE'
    elif mutate == 'lane':
        receipt['lane'] = 'TEST-R'
    elif mutate == 'candidate':
        receipt['candidate_sha256'] = 'f' * 64
    elif mutate == 'program':
        receipt['program'] = 'reports/other.approval.json'
    elif mutate == 'program_digest':
        receipt['program_sha256'] = 'f' * 64
    elif mutate == 'lifetime':
        del receipt['expires_at']
    elif mutate == 'ledger':
        receipt['budget_ledger'] = '/tmp/other-ledger.sqlite'
    elif mutate == 'frozen_drift':
        (root / 'reports/frozen/source.json').write_text('{"frozen":false}',
                                                         encoding='utf-8')
    elif mutate == 'sample_drift':
        (root / 'reports/frozen/sample.bin').write_bytes(b'drift')
    elif mutate == 'schema':
        receipt['schema'] = 'other/1'
    elif mutate == 'stage':
        receipt['stage_id'] = 'R1'
    path.write_text(json.dumps(receipt, ensure_ascii=False), encoding='utf-8')
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.verify_child_receipt(
            path, lane_name='TEST-Q', candidate_sha256=CANDIDATE_SHA,
            authority=authority, now=now, root=root)
    assert error.value.code == code


def test_a_child_receipt_that_no_reservation_binds_is_refused(tmp_path):
    root, authority, ledger, receipt, path = build_child_fixture(tmp_path)
    bind_reservation(ledger, receipt['run_id'], str(root / 'other.json'),
                     '0' * 64)
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.verify_child_receipt(
            path, lane_name='TEST-Q', candidate_sha256=CANDIDATE_SHA,
            authority=authority, now=2000.0, root=root)
    assert error.value.code == 'CHILD_RECEIPT_BINDING_ABSENT'


def test_a_child_receipt_with_a_drifted_binding_is_refused(tmp_path):
    root, authority, ledger, receipt, path = build_child_fixture(tmp_path)
    bind_reservation(ledger, receipt['run_id'], path.resolve(), '0' * 64)
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.verify_child_receipt(
            path, lane_name='TEST-Q', candidate_sha256=CANDIDATE_SHA,
            authority=authority, now=2000.0, root=root)
    assert error.value.code == 'CHILD_RECEIPT_BINDING_DRIFT'


def test_an_expired_reservation_is_refused(tmp_path):
    root, authority, ledger, receipt, path = build_child_fixture(tmp_path)
    bind_reservation(ledger, receipt['run_id'], path.resolve(),
                     hashlib.sha256(path.read_bytes()).hexdigest(),
                     expires=1500.0)
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.verify_child_receipt(
            path, lane_name='TEST-Q', candidate_sha256=CANDIDATE_SHA,
            authority=authority, now=2000.0, root=root)
    assert error.value.code == 'CHILD_RECEIPT_EXPIRED'


def test_an_inactive_reservation_is_refused(tmp_path):
    root, authority, ledger, receipt, path = build_child_fixture(tmp_path)
    bind_reservation(ledger, receipt['run_id'], path.resolve(),
                     hashlib.sha256(path.read_bytes()).hexdigest(), active=0)
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.verify_child_receipt(
            path, lane_name='TEST-Q', candidate_sha256=CANDIDATE_SHA,
            authority=authority, now=2000.0, root=root)
    assert error.value.code == 'CHILD_RECEIPT_RESERVATION_INACTIVE'


def test_q01_child_must_match_the_r0_reservation_stage(tmp_path):
    root, authority, ledger, receipt, path = build_child_fixture(tmp_path)
    receipt['lane'] = 'Q01'
    receipt['stage_id'] = 'R0'
    path.write_text(json.dumps(receipt, ensure_ascii=False), encoding='utf-8')
    bind_reservation(ledger, receipt['run_id'], path.resolve(),
                     hashlib.sha256(path.read_bytes()).hexdigest(),
                     stage='V0-S3')
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.verify_child_receipt(
            path, lane_name='Q01', candidate_sha256=CANDIDATE_SHA,
            authority=authority, now=2000.0, root=root)
    assert error.value.code == 'CHILD_RECEIPT_RESERVATION_STAGE_MISMATCH'


# --- 7. the campaign contract of the one existing authority ------------------
def test_the_current_authority_contract_is_detected():
    authority = coordinator.load_authority(PRODUCT_ROOT)
    contract = coordinator.campaign_authority_contract(authority,
                                                       root=PRODUCT_ROOT)
    assert contract['missing'] == []
    assert contract['usable'] is True
    assert contract['comfy_campaign_schema'] == 'lvw.comfy-campaign-scope/2'
    assert contract['authority_sha256'] == hashlib.sha256(
        (PRODUCT_ROOT / 'tools/local_program_authority.py').read_bytes()
    ).hexdigest()


def test_the_contract_is_detected_by_the_exact_symbols_and_signatures():
    assert coordinator.CAMPAIGN_SCOPE_SCHEMA == 'lvw.comfy-campaign-scope/2'
    assert coordinator.AUTHORITY_KEYWORD_REQUIREMENTS == {
        'reserve': ('comfy_campaign_scope',),
        'bind': ('require_comfy_campaign',),
        'bind_execution': ('require_comfy_campaign', 'campaign_scope_sha256')}
    authority = coordinator.load_authority(PRODUCT_ROOT)
    assert callable(authority.comfy_campaign_action)
    assert callable(authority.validate_comfy_campaign)


def test_the_stale_program_budget_detector_is_gone():
    """The former detector searched the Ollama-only program_budget SCOPES."""
    assert not hasattr(coordinator, 'budget_authority_contract')
    assert not hasattr(coordinator, 'require_budget_authority_contract')
    assert not hasattr(coordinator, '_s3_binding_scopes')
    authority = coordinator.load_authority(PRODUCT_ROOT)
    contract = coordinator.campaign_authority_contract(authority,
                                                       root=PRODUCT_ROOT)
    assert contract['missing'] == []
    assert 'usable_for_a13_comfy_campaign' not in contract


def test_the_production_path_contract_needs_the_canonical_wiring(tmp_path):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    contract = coordinator.campaign_production_contract(
        owner, expected_sha256=production_source_hashes(owner))
    assert contract['missing'] == []
    assert contract['usable'] is True
    assert contract['sources']['lvw/backend/app/main.py']['sha256'] == (
        hashlib.sha256((owner / 'lvw/backend/app/main.py').read_bytes())
        .hexdigest())


def test_the_current_production_path_accepts_delegated_validation():
    contract = coordinator.campaign_production_contract(PRODUCT_ROOT)
    assert contract['missing'] == []
    assert contract['usable'] is True
    assert contract['sources']['lvw/backend/app/engine_preview.py']['sha256'] == \
        coordinator.BOUND_PRODUCTION_SOURCE_SHA256[
            'lvw/backend/app/engine_preview.py']


def test_coordinator_workflow_pins_match_both_registered_assets():
    """The issuance pins cannot drift from the fixed runtime workflow files."""
    assert set(coordinator.EXPECTED_WORKFLOW_SHA256) == {'image', 'video'}
    assert set(coordinator.CAMPAIGN_WORKFLOW_ASSETS) == {'image', 'video'}
    for kind, relative in coordinator.CAMPAIGN_WORKFLOW_ASSETS.items():
        assert coordinator.EXPECTED_WORKFLOW_SHA256[kind] == coordinator.sha256_file(
            PRODUCT_ROOT / relative)


def test_the_production_path_contract_refuses_a_source_without_the_wiring(tmp_path):
    owner = write_production_fixture(
        tmp_path, main_source='def create_app():\n    pass\n',
        engine_source='class EnginePreviewService:\n    pass\n')
    contract = coordinator.campaign_production_contract(
        owner, expected_sha256=production_source_hashes(owner))
    assert contract['usable'] is False
    assert 'PRODUCTION_CAMPAIGN_IMPORT_ABSENT:comfy_campaign_action' in \
        contract['missing']
    assert 'PRODUCTION_CAMPAIGN_IMPORT_ABSENT:validate_comfy_campaign' in \
        contract['missing']
    assert 'PRODUCTION_CAMPAIGN_VALIDATION_ABSENT' in contract['missing']
    assert 'PRODUCTION_CAMPAIGN_DEBIT_ABSENT' in contract['missing']


@pytest.mark.parametrize('mutate,code', [
    ('no_import', 'PRODUCTION_CAMPAIGN_IMPORT_ABSENT:comfy_campaign_action'),
    ('no_wiring', 'PRODUCTION_CAMPAIGN_WIRING_ABSENT:campaign_debit'),
    ('no_validation', 'PRODUCTION_CAMPAIGN_VALIDATION_ABSENT'),
    ('no_debit', 'PRODUCTION_CAMPAIGN_DEBIT_ABSENT'),
    ('validation_after_send', 'PRODUCTION_CAMPAIGN_VALIDATION_AFTER_SEND'),
    ('debit_after_send', 'PRODUCTION_CAMPAIGN_DEBIT_NOT_BEFORE_SEND'),
    ('debit_not_immediate', 'PRODUCTION_CAMPAIGN_DEBIT_NOT_IMMEDIATELY_BEFORE_SEND'),
])
def test_a_production_path_that_leaves_the_contract_is_refused(tmp_path, mutate,
                                                               code):
    root = build_synthetic_root(tmp_path)
    main_source = CANONICAL_MAIN_EXCERPT
    engine_source = (CANONICAL_ENGINE_VALIDATE_EXCERPT
                     + CANONICAL_ENGINE_DEBIT_EXCERPT)
    if mutate == 'no_import':
        main_source = main_source.replace(
            'from tools.local_program_authority import comfy_campaign_action,'
            ' validate_comfy_campaign', 'from tools.local_program_authority '
            'import approved')
    elif mutate == 'no_wiring':
        main_source = main_source.replace('campaign_debit=campaign_debit,', '')
    elif mutate == 'no_validation':
        engine_source = engine_source.replace('await asyncio.to_thread(self.campaign_validate, action)',
                                              'await asyncio.sleep(0)')
    elif mutate == 'no_debit':
        engine_source = engine_source.replace('self.campaign_debit({',
                                              'self.campaign_debit')
    elif mutate == 'validation_after_send':
        engine_source = (CANONICAL_ENGINE_DEBIT_EXCERPT
                         + CANONICAL_ENGINE_VALIDATE_EXCERPT)
    elif mutate == 'debit_after_send':
        engine_source = (CANONICAL_ENGINE_VALIDATE_EXCERPT
                         + '        response = await client.submit(graph)\n'
                         + CANONICAL_ENGINE_DEBIT_EXCERPT.replace(
                             'response = await client.submit(graph)', ''))
    elif mutate == 'debit_not_immediate':
        engine_source = engine_source.replace(
            '        try:\n            response = await client.submit(graph)',
            '        await client.post(self.endpoint)\n'
            '        try:\n            response = await client.submit(graph)')
    owner = write_production_fixture(root, main_source=main_source,
                                     engine_source=engine_source)
    contract = coordinator.campaign_production_contract(
        owner, expected_sha256=production_source_hashes(owner))
    assert contract['usable'] is False
    assert code in contract['missing']


def test_the_campaign_stops_at_the_campaign_contract_before_any_upload(tmp_path):
    root = build_synthetic_root(tmp_path)
    # The negative fixture must be explicitly unwired. The canonical project
    # root now has the valid campaign path, so relying on whichever worktree
    # ran this test would turn it into a false negative.
    (root / 'lvw/backend/app/main.py').write_text(
        'def create_app():\n    pass\n', encoding='utf-8')
    (root / 'lvw/backend/app/engine_preview.py').write_text(
        'class EnginePreviewService:\n    pass\n', encoding='utf-8')
    sample = make_item(root, name='sample.bin', sample_id='T01')
    lanes = synthetic_lanes(root, [sample])
    manifest = synthetic_manifest(root, lanes, [sample])
    transport = FakeTransport(three_way_handler())
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    receipt_path = root / 'reports/campaign-receipt.json'
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.run_campaign(
            manifest_path=manifest, child_path=root / 'reports/child.json',
            candidate_sha256=CANDIDATE_SHA, endpoint=ENDPOINT,
            receipt_path=receipt_path, root=root, lanes=lanes, client=client)
    assert error.value.code == 'CAMPAIGN_CONTRACT_ABSENT'
    assert transport.requests == []
    assert not receipt_path.exists()


# --- 8. the offline campaign issuer -----------------------------------------
def test_a_valid_issuance_produces_the_exact_scope(tmp_path, monkeypatch):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    bind_synthetic_campaign_identity(monkeypatch, root)
    plan = coordinator.plan_campaign_issuance(inputs, root=root,
                                              production_root=owner, lanes=lanes,
                                              expected_sha256=production_source_hashes(owner))
    scope = plan['scope']
    assert set(scope) == coordinator.CAMPAIGN_SCOPE_KEYS
    assert scope['schema_version'] == 'lvw.comfy-campaign-scope/2'
    assert scope['action_cap'] == len(samples)
    assert scope['profile_id'] == coordinator.PROFILE_ID
    assert scope['model_name'] == coordinator.MODEL_FILE_NAME
    frozen_scope = {item['path']: item['sha256']
                    for item in plan['child_receipt']['frozen_files']}
    for source in coordinator.PRODUCTION_OWNER_SOURCES:
        assert frozen_scope[source] == \
            coordinator.BOUND_PRODUCTION_SOURCE_SHA256[source]
    assert coordinator.sha256_json(plan['child_receipt']['frozen_files']) == \
        scope['frozen_file_manifest_sha256']
    assert scope['samples'] == [{'sample_id': item['sample_id'],
                                 'sha256': item['sha256'], 'kind': 'image'}
                                for item in samples]
    canonical = json.dumps(scope, sort_keys=True, separators=(',', ':'),
                            ensure_ascii=False).encode('utf-8')
    assert plan['scope_sha256'] == hashlib.sha256(canonical).hexdigest()
    assert plan['child_receipt']['comfy_campaign_scope'] == scope
    assert plan['child_receipt']['candidate_sha'] == inputs['candidate_sha']
    assert plan['child_receipt']['execution_bindings_required'] is True
    assert plan['child_receipt']['campaign_samples'] == scope['samples']
    assert [call['operation'] for call in plan['authority_calls']] == [
        'reserve', 'bind', 'bind_execution']
    assert plan['authority_calls'][1]['kwargs']['require_comfy_campaign'] is True
    assert plan['authority_calls'][2]['kwargs']['require_comfy_campaign'] is True
    assert plan['authority_calls'][2]['kwargs']['campaign_scope_sha256'] == \
        plan['scope_sha256']


def test_a_model_that_cannot_generate_text_is_refused_before_any_reservation(
        tmp_path, monkeypatch):
    """A MiniMax H3 conditioning weight can never pass a text row.

    The refusal happens in the offline planner, before any reserve, bind or
    debit call can happen, so no child budget can be spent on a model that
    cannot produce a text answer.
    """
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples, model_capable=False)
    bind_synthetic_campaign_identity(monkeypatch, root)
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.plan_campaign_issuance(
            inputs, root=root, production_root=owner, lanes=lanes,
            expected_sha256=production_source_hashes(owner))
    assert error.value.code == 'ISSUANCE_MODEL_NOT_TEXT_GENERATION_CAPABLE'
    assert 'WEIGHT_NOT_TEXT_GENERATION_CAPABLE' in error.value.detail


def test_the_issuance_records_the_model_capability_attestation(tmp_path,
                                                              monkeypatch):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    bind_synthetic_campaign_identity(monkeypatch, root)
    plan = coordinator.plan_campaign_issuance(
        inputs, root=root, production_root=owner, lanes=lanes,
        expected_sha256=production_source_hashes(owner))
    capability = plan['model_capability']
    assert capability['text_generation_capable'] is True
    assert capability['reason'] == 'LM_HEAD_PRESENT'
    assert capability['probe_scope'] == \
        'SAFETENSORS_HEADER_ONLY_NO_TENSOR_LOAD'
    assert plan['model_path'].endswith(coordinator.MODEL_FILE_NAME)


def test_the_offline_plan_never_opens_a_ledger(tmp_path, monkeypatch):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    bind_synthetic_campaign_identity(monkeypatch, root)
    module = coordinator.load_authority(root)
    fake = RecordingAuthority(module)

    def refuse(*_args, **_kwargs):
        raise AssertionError('the offline plan must not open SQLite')

    monkeypatch.setattr(coordinator.sqlite3, 'connect', refuse)
    plan = coordinator.plan_campaign_issuance(inputs, root=root,
                                              production_root=owner, lanes=lanes,
                                              authority=fake,
                                              expected_sha256=production_source_hashes(owner))
    assert plan['contract']['usable'] is True
    assert fake.calls == []
    assert not list(root.rglob('*.sqlite'))


@pytest.mark.parametrize('mutate,code', [
    ('missing_field', 'ISSUANCE_INPUT_INVALID'),
    ('unknown_field', 'ISSUANCE_INPUT_INVALID'),
    ('schema', 'ISSUANCE_SCHEMA_MISMATCH'),
    ('lane', 'ISSUANCE_LANE_UNKNOWN'),
    ('stage', 'ISSUANCE_STAGE_MISMATCH'),
    ('candidate', 'ISSUANCE_CANDIDATE_INVALID'),
    ('run_id', 'RUN_ID_INVALID'),
    ('endpoint', 'ENDPOINT_NOT_LOOPBACK'),
    ('model_name', 'ISSUANCE_MODEL_NAME_MISMATCH'),
    ('model_digest', 'ISSUANCE_MODEL_DIGEST_MISMATCH'),
    ('workflow_asset', 'ISSUANCE_WORKFLOW_ASSET_MISMATCH'),
    ('workflow_digest', 'ISSUANCE_WORKFLOW_IMAGE_DIGEST_MISMATCH'),
    ('runtime_binding', 'ISSUANCE_RUNTIME_BINDING_MISMATCH'),
    ('cross_lane', 'ISSUANCE_SAMPLE_CROSS_LANE'),
    ('sample_digest', 'ISSUANCE_SAMPLE_DIGEST_MISMATCH'),
    ('sample_kind', 'ISSUANCE_SAMPLE_KIND_MISMATCH'),
    ('duplicate_sample', 'ISSUANCE_SAMPLE_DUPLICATE'),
    ('frozen_digest', 'ISSUANCE_FROZEN_FILE_DIGEST_MISMATCH'),
    ('production_source_absent', 'ISSUANCE_PRODUCTION_SOURCE_ABSENT'),
    ('duration', 'ISSUANCE_DURATION_INVALID'),
    ('duration_cap', 'ISSUANCE_DURATION_OVER_CAP'),
    ('budget_shape', 'ISSUANCE_BUDGET_INVALID'),
    ('budget_full', 'ISSUANCE_BUDGET_INVALID'),
    ('budget_mismatch', 'ISSUANCE_BUDGET_MISMATCH'),
    ('cleanup_owner', 'ISSUANCE_CLEANUP_OWNER_INVALID'),
    ('bindings_mismatch', 'ISSUANCE_BINDINGS_MISMATCH'),
])
def test_a_malformed_issuance_is_refused_before_any_authority_call(
        tmp_path, monkeypatch, mutate, code):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    bind_synthetic_campaign_identity(monkeypatch, root)
    if mutate == 'missing_field':
        del inputs['cleanup_owner']
    elif mutate == 'unknown_field':
        inputs['extra'] = 1
    elif mutate == 'schema':
        inputs['schema'] = 'other/1'
    elif mutate == 'lane':
        inputs['lane'] = 'TEST-Z'
    elif mutate == 'stage':
        inputs['stage_id'] = 'R1'
    elif mutate == 'candidate':
        inputs['candidate_sha'] = 'not-a-sha'
    elif mutate == 'run_id':
        inputs['run_id'] = 'bad run id'
    elif mutate == 'endpoint':
        inputs['endpoint'] = 'http://10.0.0.1:8188'
    elif mutate == 'model_name':
        (root / 'models' / coordinator.MODEL_FILE_NAME).rename(
            root / 'models' / 'other-model.safetensors')
        inputs['model']['path'] = str(root / 'models' / 'other-model.safetensors')
    elif mutate == 'model_digest':
        inputs['model']['sha256'] = 'c' * 64
    elif mutate == 'workflow_asset':
        inputs['workflows']['image']['path'] = 'reports/other-workflow.json'
    elif mutate == 'workflow_digest':
        inputs['workflows']['image']['sha256'] = 'd' * 64
    elif mutate == 'runtime_binding':
        inputs['runtime_bindings']['model'] = dict(
            inputs['runtime_bindings']['workflow_image'])
    elif mutate == 'cross_lane':
        inputs['samples'][0]['sample_id'] = 'R01'
    elif mutate == 'sample_digest':
        inputs['samples'][0]['sha256'] = 'e' * 64
    elif mutate == 'sample_kind':
        inputs['samples'][0]['kind'] = 'video'
    elif mutate == 'duplicate_sample':
        inputs['samples'][1] = dict(inputs['samples'][0])
    elif mutate == 'frozen_digest':
        inputs['frozen_files'][0]['sha256'] = 'f' * 64
    elif mutate == 'production_source_absent':
        inputs['frozen_files'] = [item for item in inputs['frozen_files']
                                  if item['path'] !=
                                  coordinator.PRODUCTION_OWNER_SOURCES[0]]
    elif mutate == 'duration':
        inputs['duration_seconds'] = 0
    elif mutate == 'duration_cap':
        inputs['duration_seconds'] = 21601
    elif mutate == 'budget_shape':
        inputs['budget'] = {'model_calls': len(samples)}
    elif mutate == 'budget_full':
        inputs['budget'] = {'model_calls': len(samples), 'full_checkpoints': 1}
    elif mutate == 'budget_mismatch':
        inputs['budget'] = {'model_calls': len(samples) + 1, 'full_checkpoints': 0}
    elif mutate == 'cleanup_owner':
        inputs['cleanup_owner'] = '   '
    elif mutate == 'bindings_mismatch':
        bindings_path = root / inputs['bindings_path']
        bindings = json.loads(bindings_path.read_text(encoding='utf-8'))
        bindings['model']['sha256'] = 'a' * 64
        bindings_path.write_text(json.dumps(bindings, ensure_ascii=False),
                                 encoding='utf-8')
    module = coordinator.load_authority(root)
    fake = RecordingAuthority(module)
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.plan_campaign_issuance(inputs, root=root,
                                          production_root=owner, lanes=lanes,
                                          authority=fake)
    assert error.value.code == code
    assert fake.calls == []
    assert not list(root.rglob('*.sqlite'))


def test_an_over_cap_sample_set_is_refused(tmp_path, monkeypatch):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    bind_synthetic_campaign_identity(monkeypatch, root)
    inputs['samples'] = [dict(inputs['samples'][0]) for _ in range(129)]
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.plan_campaign_issuance(inputs, root=root,
                                          production_root=owner, lanes=lanes)
    assert error.value.code == 'ISSUANCE_SAMPLE_OVER_CAP'


def test_the_issuer_composes_only_the_three_authority_calls(tmp_path, monkeypatch):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    bind_synthetic_campaign_identity(monkeypatch, root)
    module = coordinator.load_authority(root)
    fake = RecordingAuthority(module)
    plan = coordinator.plan_campaign_issuance(inputs, root=root,
                                              production_root=owner, lanes=lanes,
                                              authority=fake,
                                              expected_sha256=production_source_hashes(owner))
    assert fake.calls == []
    child_path = root / 'reports/child-receipt.json'
    result = coordinator.issue_campaign_child(plan, authority=fake,
                                              child_path=child_path)
    assert [call[0] for call in fake.calls] == ['reserve', 'bind',
                                                'bind_execution']
    reserve = fake.calls[0][1]
    assert reserve['comfy_campaign_scope'] == plan['scope']
    assert reserve['full'] is False
    assert reserve['budget'] == plan['budget']
    assert reserve['seconds'] == plan['duration_seconds']
    assert reserve['cpu_fixture'] is False
    assert reserve['download_scope'] is None
    bind = fake.calls[1][1]
    assert bind['require_comfy_campaign'] is True
    execution = fake.calls[2][1]
    assert execution['require_comfy_campaign'] is True
    assert execution['campaign_scope_sha256'] == plan['scope_sha256']
    assert child_path.is_file()
    receipt = json.loads(child_path.read_text(encoding='utf-8'))
    reserve_call = fake.calls[0][1]
    assert receipt['issued_at'] <= reserve_call['called_at']
    assert receipt['expires_at'] <= reserve_call['called_at'] + reserve['seconds']
    assert result['child_sha256'] == hashlib.sha256(
        child_path.read_bytes()).hexdigest()
    assert not list(root.rglob('*.sqlite'))
    assert not list(tmp_path.rglob('*.sqlite'))


@pytest.mark.parametrize('mutation', [
    'child_candidate_sha',
    'child_candidate_sha256',
    'scope_candidate_sha',
])
def test_issuer_rejects_candidate_alias_conflicts_before_reserve_or_write(
        tmp_path, monkeypatch, mutation):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    bind_synthetic_campaign_identity(monkeypatch, root)
    module = coordinator.load_authority(root)
    fake = RecordingAuthority(module)
    plan = coordinator.plan_campaign_issuance(
        inputs, root=root, production_root=owner, lanes=lanes, authority=fake,
        expected_sha256=production_source_hashes(owner))
    alternate = 'b' * 40
    child = plan['child_receipt']
    if mutation == 'child_candidate_sha':
        child['candidate_sha'] = alternate
    elif mutation == 'child_candidate_sha256':
        child['candidate_sha256'] = alternate
    else:
        plan['scope']['candidate_sha'] = alternate
        child['comfy_campaign_scope']['candidate_sha'] = alternate
        plan['scope_sha256'] = coordinator.sha256_json(plan['scope'])
    # Reseal the receipt hash here so this test exercises candidate identity,
    # not the independent stale-receipt-digest guard.
    plan['child_receipt_sha256'] = coordinator.sha256_bytes(
        (coordinator.canonical_json(child) + '\n').encode('utf-8'))
    child_path = root / 'reports/rejected-child.json'
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.issue_campaign_child(plan, authority=fake,
                                          child_path=child_path)
    assert error.value.code == 'ISSUANCE_CANDIDATE_BINDING_MISMATCH'
    assert fake.calls == []
    assert not child_path.exists()


def test_issuer_rejects_changed_child_receipt_bytes_before_reserve_or_write(
        tmp_path, monkeypatch):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    bind_synthetic_campaign_identity(monkeypatch, root)
    module = coordinator.load_authority(root)
    fake = RecordingAuthority(module)
    plan = coordinator.plan_campaign_issuance(
        inputs, root=root, production_root=owner, lanes=lanes, authority=fake,
        expected_sha256=production_source_hashes(owner))
    plan['child_receipt']['program_sha256'] = 'f' * 64
    child_path = root / 'reports/rejected-child.json'
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.issue_campaign_child(plan, authority=fake,
                                          child_path=child_path)
    assert error.value.code == 'ISSUANCE_CHILD_RECEIPT_DIGEST_MISMATCH'
    assert fake.calls == []
    assert not child_path.exists()


def test_the_issuer_refuses_a_child_path_outside_product_root(tmp_path, monkeypatch):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    bind_synthetic_campaign_identity(monkeypatch, root)
    module = coordinator.load_authority(root)
    fake = RecordingAuthority(module)
    plan = coordinator.plan_campaign_issuance(
        inputs, root=root, production_root=owner, lanes=lanes, authority=fake,
        expected_sha256=production_source_hashes(owner))
    outside = root.parent / 'escaped-child.json'
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.issue_campaign_child(plan, authority=fake, child_path=outside)
    assert error.value.code == 'ISSUANCE_CHILD_PATH_OUTSIDE_ROOT'
    assert fake.calls == []
    assert not outside.exists()


@pytest.mark.parametrize('fail_on,expected_calls,expected_code', [
    ('reserve', ['reserve'], None),
    ('bind_execution', ['reserve', 'bind', 'bind_execution', 'settle'],
     'ISSUANCE_FAILED_SETTLED'),
])
def test_issuer_failure_does_not_leave_a_receipt_or_active_fake_budget(
        tmp_path, monkeypatch, fail_on, expected_calls, expected_code):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    bind_synthetic_campaign_identity(monkeypatch, root)
    module = coordinator.load_authority(root)
    fake = RecordingAuthority(module)
    plan = coordinator.plan_campaign_issuance(
        inputs, root=root, production_root=owner, lanes=lanes, authority=fake,
        expected_sha256=production_source_hashes(owner))
    fake.fail_on = fail_on
    child_path = root / 'reports/failed-child.json'
    if expected_code is None:
        with pytest.raises(RuntimeError, match='injected reserve failure'):
            coordinator.issue_campaign_child(plan, authority=fake,
                                              child_path=child_path)
    else:
        with pytest.raises(coordinator.A13Stop) as error:
            coordinator.issue_campaign_child(plan, authority=fake,
                                               child_path=child_path)
        assert error.value.code == expected_code
    assert [name for name, _ in fake.calls] == expected_calls
    assert not child_path.exists()
    if fail_on == 'bind_execution':
        assert fake.calls[-1][1]['observed_calls'] == 0


def test_issuer_cleans_a_partially_written_new_receipt(tmp_path, monkeypatch):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    bind_synthetic_campaign_identity(monkeypatch, root)
    module = coordinator.load_authority(root)
    fake = RecordingAuthority(module)
    plan = coordinator.plan_campaign_issuance(
        inputs, root=root, production_root=owner, lanes=lanes, authority=fake,
        expected_sha256=production_source_hashes(owner))
    child_path = root / 'reports/partial-child.json'

    def partial_write(path, _payload):
        Path(path).write_text('{partial', encoding='utf-8')
        raise OSError('injected short write')

    monkeypatch.setattr(coordinator, 'write_json_once', partial_write)
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.issue_campaign_child(plan, authority=fake,
                                           child_path=child_path)
    assert error.value.code == 'ISSUANCE_FAILED_SETTLED'
    assert [name for name, _ in fake.calls] == ['reserve', 'settle']
    assert fake.calls[-1][1]['observed_calls'] == 0
    assert not child_path.exists()


def test_the_two_lanes_stay_separate_in_an_issuance(tmp_path, monkeypatch):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples[:1], lane='TEST-R')
    bind_synthetic_campaign_identity(monkeypatch, root)
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.plan_campaign_issuance(inputs, root=root,
                                          production_root=owner, lanes=lanes)
    assert error.value.code == 'ISSUANCE_SAMPLE_CROSS_LANE'


def test_the_formal_coordinate_refuses_the_campaign():
    coordinate = coordinator.coordinate_gate(PRODUCT_ROOT)
    assert coordinate['stage_id']
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.require_gate_open(PRODUCT_ROOT)
    assert error.value.code in {'COORDINATE_STAGE_MISMATCH',
                                 'GATE0_STILL_PREPARATION_ONLY'}


def test_formal_q01_uses_open_r0_without_opening_s3_gate0():
    authority = coordinator.load_authority(PRODUCT_ROOT)
    q01 = coordinator.require_lane_gate('Q01', root=PRODUCT_ROOT,
                                        authority=authority)
    assert q01['stage_id'] == 'R0'
    assert q01['r0_remaining'] == 1
    assert q01['s3_gate0_opened'] is False
    assert q01['coordinate']['gate'] == 'S3_GATE0_PREPARATION_ONLY'


def test_formal_s3_q16_remains_blocked_by_preparation_only_gate0():
    authority = coordinator.load_authority(PRODUCT_ROOT)
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.require_lane_gate('S3-Q16', root=PRODUCT_ROOT,
                                      authority=authority)
    assert error.value.code == 'GATE0_STILL_PREPARATION_ONLY'


def test_s3_q16_issuance_plan_is_refused_before_material_validation():
    inputs = {key: None for key in coordinator.ISSUANCE_INPUT_KEYS}
    inputs.update({'schema': coordinator.ISSUANCE_SCHEMA,
                   'lane': 'S3-Q16', 'stage_id': coordinator.STAGE_ID})
    authority = coordinator.load_authority(PRODUCT_ROOT)
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.plan_campaign_issuance(inputs, root=PRODUCT_ROOT,
                                           authority=authority)
    assert error.value.code == 'GATE0_STILL_PREPARATION_ONLY'


def test_q01_issuance_plan_checks_r0_before_later_input_validation():
    inputs = {key: None for key in coordinator.ISSUANCE_INPUT_KEYS}
    inputs.update({'schema': coordinator.ISSUANCE_SCHEMA,
                   'lane': 'Q01', 'stage_id': 'R0'})
    authority = coordinator.load_authority(PRODUCT_ROOT)
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.plan_campaign_issuance(inputs, root=PRODUCT_ROOT,
                                           authority=authority)
    assert error.value.code == 'ISSUANCE_CANDIDATE_INVALID'


def test_q01_plan_refuses_if_r0_was_closed_since_preparation(tmp_path):
    root = build_synthetic_root(tmp_path, gate='S3_GATE0_PREPARATION_ONLY',
                                r0_completed=2)
    inputs = {key: None for key in coordinator.ISSUANCE_INPUT_KEYS}
    inputs.update({'schema': coordinator.ISSUANCE_SCHEMA,
                   'lane': 'Q01', 'stage_id': 'R0'})
    authority = coordinator.load_authority(root)
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.plan_campaign_issuance(inputs, root=root,
                                           authority=authority)
    assert error.value.code == 'R0_Q01_NOT_OPEN'


def test_child_issuance_rechecks_gate_before_reservation_or_write(tmp_path):
    root = build_synthetic_root(tmp_path, gate='S3_GATE0_PREPARATION_ONLY')
    module = coordinator.load_authority(root)
    fake = RecordingAuthority(module)
    target = root / 'reports/child-forbidden.json'
    plan = {'schema': coordinator.ISSUANCE_PLAN_SCHEMA,
            'contract': {'usable': True}, 'lane': 'S3-Q16',
            'stage_id': coordinator.STAGE_ID,
            'ledger': str(Path(fake.LEDGER).resolve())}
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.issue_campaign_child(plan, authority=fake,
                                          child_path=target)
    assert error.value.code == 'GATE0_STILL_PREPARATION_ONLY'
    assert fake.calls == []
    assert not target.exists()


def test_child_issuance_refuses_stale_q01_r0_before_reservation_or_write(tmp_path):
    root = build_synthetic_root(tmp_path, gate='S3_GATE0_PREPARATION_ONLY',
                                r0_completed=2)
    module = coordinator.load_authority(root)
    fake = RecordingAuthority(module)
    target = root / 'reports/child-forbidden.json'
    plan = {'schema': coordinator.ISSUANCE_PLAN_SCHEMA,
            'contract': {'usable': True}, 'lane': 'Q01',
            'stage_id': 'R0', 'ledger': str(Path(fake.LEDGER).resolve())}
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.issue_campaign_child(plan, authority=fake,
                                          child_path=target)
    assert error.value.code == 'R0_Q01_NOT_OPEN'
    assert fake.calls == []
    assert not target.exists()


# --- 8. the primitives fail closed -------------------------------------------
def test_a_second_writer_of_one_artifact_fails_closed(tmp_path):
    target = tmp_path / 'artifact.json'
    first = coordinator.write_json_once(target, {'a': 1})
    expected = hashlib.sha256(b'{"a":1}\n').hexdigest()
    assert first['sha256'] == expected
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.write_json_once(target, {'a': 2})
    assert error.value.code == 'ARTIFACT_ALREADY_EXISTS'


def test_a_json_document_with_a_duplicate_key_is_refused(tmp_path):
    target = tmp_path / 'duplicate.json'
    target.write_text('{"a":1,"a":2}', encoding='utf-8')
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.read_json(target)
    assert error.value.code == 'JSON_INVALID'


def test_a_json_document_with_a_non_finite_number_is_refused(tmp_path):
    target = tmp_path / 'nonfinite.json'
    target.write_text('{"a":NaN}', encoding='utf-8')
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.read_json(target)
    assert error.value.code == 'JSON_INVALID'


def test_the_product_root_is_resolved_by_its_markers():
    root = coordinator.resolve_product_root()
    assert (root / 'tools/local_program_authority.py').is_file()
    assert (root / 'plans/execution-control.json').is_file()


# --- the rows that must not be replayed --------------------------------------
def _no_replay_evidence(root, sample_id):
    """A terminal-state evidence file that names the row it is about."""
    path = root / 'reports/evidence' / f'{sample_id}-terminal.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'sample_id': sample_id,
                                'state': 'terminal_ambiguous'},
                               ensure_ascii=False), encoding='utf-8')
    return path


def test_a_no_replay_row_is_never_uploaded_and_stays_a_not_pass_row(tmp_path):
    root = build_synthetic_root(tmp_path)
    first = make_item(root, name='sample.bin', sample_id='T01')
    second = make_item(root, name='other.bin', payload=b'9876543210',
                       sample_id='T02')
    samples = [first, second]
    lanes = synthetic_lanes(root, samples)
    manifest = synthetic_manifest(root, lanes, samples)
    document = json.loads(manifest.read_text(encoding='utf-8'))
    evidence = _no_replay_evidence(root, 'T01')
    document['no_replay_rows'] = [{
        'sample_id': 'T01',
        'reason_code': 'PRIOR_TERMINAL_AMBIGUOUS',
        'evidence_path': str(evidence.relative_to(root)).replace('\\', '/'),
        'evidence_sha256': hashlib.sha256(evidence.read_bytes()).hexdigest()}]
    manifest.write_text(json.dumps(document, ensure_ascii=False),
                        encoding='utf-8')
    plan = coordinator.verify_manifest(manifest, root=root, lanes=lanes,
                                       ceilings={'images': 20 * 1024 * 1024,
                                                 'videos': 256 * 1024 * 1024})
    assert plan['no_replay_rows'] == ['T01']
    assert plan['rows'][0]['no_replay'] is True
    assert plan['rows'][0]['no_replay_reason'] == 'PRIOR_TERMINAL_AMBIGUOUS'
    assert plan['rows'][1]['no_replay'] is False

    def refuse(method, path, body, headers):
        raise AssertionError(('the no-replay row must not be submitted',
                              method, path))

    transport = FakeTransport(refuse)
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    row = coordinator.coordinate_row(client, plan['rows'][0])
    assert row['verdict']['code'] == coordinator.VERDICT_NOT_REPLAYED
    assert row['campaign_disposition'] == 'FIXED_DENOMINATOR_ROW_NOT_REPLAYED'
    assert row.get('media_id') is None
    assert row.get('preview_id') is None
    assert row['executed'] is False
    assert transport.requests == []
    assert coordinator.continue_after_row(row) is True
    assert row['no_replay_evidence_sha256'] == \
        hashlib.sha256(evidence.read_bytes()).hexdigest()


@pytest.mark.parametrize('mutate,code', [
    ('missing_key', 'MANIFEST_NO_REPLAY_ROWS_ABSENT'),
    ('unknown_row', 'MANIFEST_NO_REPLAY_ROW_NOT_IN_FROZEN_SET'),
    ('bad_reason', 'MANIFEST_NO_REPLAY_REASON_INVALID'),
    ('evidence_drift', 'MANIFEST_NO_REPLAY_EVIDENCE_DRIFT'),
    ('evidence_row_absent', 'MANIFEST_NO_REPLAY_EVIDENCE_ROW_ABSENT'),
    ('extra_key', 'MANIFEST_NO_REPLAY_ROW_INVALID'),
    ('oversize_row', 'MANIFEST_NO_REPLAY_ROW_IS_OVERSIZE'),
])
def test_a_no_replay_declaration_that_leaves_the_contract_is_refused(
        tmp_path, mutate, code):
    root = build_synthetic_root(tmp_path)
    first = make_item(root, name='sample.bin', sample_id='T01')
    second = make_item(root, name='other.bin', payload=b'9876543210',
                       sample_id='T02')
    samples = [first, second]
    lanes = synthetic_lanes(root, samples)
    manifest = synthetic_manifest(root, lanes, samples)
    document = json.loads(manifest.read_text(encoding='utf-8'))
    evidence = _no_replay_evidence(root, 'T01')
    entry = {'sample_id': 'T01',
             'reason_code': 'PRIOR_TERMINAL_AMBIGUOUS',
             'evidence_path': str(evidence.relative_to(root)).replace('\\', '/'),
             'evidence_sha256': hashlib.sha256(evidence.read_bytes()).hexdigest()}
    if mutate == 'missing_key':
        document.pop('no_replay_rows')
        manifest.write_text(json.dumps(document, ensure_ascii=False),
                            encoding='utf-8')
        with pytest.raises(coordinator.A13Stop) as error:
            coordinator.verify_manifest(manifest, root=root, lanes=lanes)
        assert error.value.code == code
        return
    if mutate == 'unknown_row':
        entry['sample_id'] = 'ZZ9'
    elif mutate == 'bad_reason':
        entry['reason_code'] = 'OTHER_REASON'
    elif mutate == 'evidence_drift':
        entry['evidence_sha256'] = 'e' * 64
    elif mutate == 'evidence_row_absent':
        other = root / 'reports/evidence/other-terminal.json'
        other.parent.mkdir(parents=True, exist_ok=True)
        other.write_text(json.dumps({'sample_id': 'T02'}, ensure_ascii=False),
                         encoding='utf-8')
        entry['evidence_path'] = 'reports/evidence/other-terminal.json'
        entry['evidence_sha256'] = hashlib.sha256(
            other.read_bytes()).hexdigest()
    elif mutate == 'extra_key':
        entry['extra'] = 1
    elif mutate == 'oversize_row':
        big = make_item(root, name='big.bin',
                        payload=b'x' * (21 * 1024 * 1024),
                        sample_id='T03', oversize=True)
        lanes = synthetic_lanes(root, [first, second, big])
        manifest = synthetic_manifest(root, lanes, [first, second, big])
        document = json.loads(manifest.read_text(encoding='utf-8'))
        big_evidence = _no_replay_evidence(root, 'T03')
        entry['sample_id'] = 'T03'
        entry['evidence_path'] = str(
            big_evidence.relative_to(root)).replace('\\', '/')
        entry['evidence_sha256'] = hashlib.sha256(
            big_evidence.read_bytes()).hexdigest()
    document['no_replay_rows'] = [entry]
    manifest.write_text(json.dumps(document, ensure_ascii=False),
                        encoding='utf-8')
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.verify_manifest(
            manifest, root=root, lanes=lanes,
            ceilings={'images': 20 * 1024 * 1024,
                      'videos': 256 * 1024 * 1024})
    assert error.value.code == code


def test_the_campaign_continues_after_a_no_replay_row_without_submitting_it(
        tmp_path):
    item = make_item(tmp_path)
    record = preview_record(media_sha256=item['sha256'])
    transport = FakeTransport(three_way_handler(record,
                                                 media_sha256=item['sha256']))
    client = coordinator.LvwClient(ENDPOINT, transport=transport)
    skipped = dict(item, no_replay=True,
                   no_replay_reason='PRIOR_TERMINAL_AMBIGUOUS',
                   no_replay_evidence='reports/evidence/T01-terminal.json',
                   no_replay_evidence_sha256='f' * 64)
    first = coordinator.coordinate_row(client, skipped)
    assert first['verdict']['code'] == coordinator.VERDICT_NOT_REPLAYED
    assert transport.requests == []
    second = coordinator.coordinate_row(client, item)
    assert second['verdict']['code'] == coordinator.VERDICT_SUCCEEDED
    posted = [entry for entry in transport.requests
              if entry['method'] == 'POST'
              and entry['path'] == coordinator.LvwClient.PREVIEW_PATH]
    assert len(posted) == 1
