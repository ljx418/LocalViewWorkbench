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
import sys
from pathlib import Path

import pytest

PRODUCT_ROOT = Path(__file__).resolve().parents[2]
if str(PRODUCT_ROOT) not in sys.path:
    sys.path.insert(0, str(PRODUCT_ROOT))

from tools import a13_campaign_coordinator as coordinator  # noqa: E402

CANDIDATE_SHA = 'a' * 64
ENDPOINT = 'http://127.0.0.1:8765'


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


def build_synthetic_root(tmp_path, *, gate='S3_GATE1_CANDIDATE_BOUND'):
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
                       'workpack_id': 'WP-A13-TEST', 'state': 'TEST'}},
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
    previews = PreviewService(media=media, shots=shots,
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
                    self.campaign_validate(action)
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


def build_campaign_inputs(root, samples, *, lane='TEST-Q',
                          candidate='a' * 40,
                          endpoint='http://127.0.0.1:8188'):
    """One explicit issuance input over the synthetic lane."""
    root = Path(root)
    model = root / 'models' / coordinator.MODEL_FILE_NAME
    model.parent.mkdir(parents=True, exist_ok=True)
    model.write_bytes(b'model-bytes')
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
    return {
        'schema': coordinator.ISSUANCE_SCHEMA,
        'lane': lane,
        'campaign_id': 'A13-CAMPAIGN-01',
        'run_id': 'A13-RUN-01',
        'stage_id': coordinator.STAGE_ID,
        'candidate_sha': candidate,
        'endpoint': endpoint,
        'model': {'path': str(model), 'sha256': model_sha256},
        'workflows': workflows,
        'samples': [{'sample_id': item['sample_id'], 'path': item['relative'],
                     'sha256': item['sha256'], 'kind': item['kind']}
                    for item in samples],
        'frozen_files': [{'path': frozen_relative,
                          'sha256': hashlib.sha256(
                              frozen_path.read_bytes()).hexdigest()}],
        'runtime_bindings': runtime,
        'cleanup_owner': 'lvw-preview-owner',
        'duration_seconds': 3600,
        'budget': {'model_calls': len(samples), 'full_checkpoints': 0},
        'bindings_path': bindings_relative,
    }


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
        self.COMFY_CAMPAIGN_SCHEMA = module.COMFY_CAMPAIGN_SCHEMA
        self.calls = []

    def approved(self, root):
        return self.module.approved(root)

    def program_paths(self, root):
        return self.module.program_paths(root)

    def digest(self, path):
        return self.module.digest(path)

    def reserve(self, run, stage, budget, seconds, full, *, ledger=None,
                root=None, cpu_fixture=False, download_scope=None,
                comfy_campaign_scope=None):
        self.calls.append(('reserve', {
            'run': run, 'stage': stage, 'budget': budget, 'seconds': seconds,
            'full': full, 'ledger': ledger, 'root': root,
            'cpu_fixture': cpu_fixture, 'download_scope': download_scope,
            'comfy_campaign_scope': comfy_campaign_scope}))
        return None

    def bind(self, run, child, *, ledger=None, root=None,
             require_comfy_campaign=False):
        self.calls.append(('bind', {
            'run': run, 'child': child, 'ledger': ledger, 'root': root,
            'require_comfy_campaign': require_comfy_campaign}))
        return None

    def bind_execution(self, run, bindings_path, *, ledger=None,
                       require_comfy_campaign=False,
                       campaign_scope_sha256=None):
        self.calls.append(('bind_execution', {
            'run': run, 'bindings_path': bindings_path, 'ledger': ledger,
            'require_comfy_campaign': require_comfy_campaign,
            'campaign_scope_sha256': campaign_scope_sha256}))
        return None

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
    assert transport.requests == []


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
                     expires=4600.0):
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
                   (run_id, 'V0-S3', 1, 3600, 0, 0, '[]', 1000.0, expires,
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


# --- 7. the campaign contract of the one existing authority ------------------
def test_the_current_authority_contract_is_detected():
    authority = coordinator.load_authority(PRODUCT_ROOT)
    contract = coordinator.campaign_authority_contract(authority,
                                                       root=PRODUCT_ROOT)
    assert contract['missing'] == []
    assert contract['usable'] is True
    assert contract['comfy_campaign_schema'] == 'lvw.comfy-campaign-scope/1'
    assert contract['authority_sha256'] == hashlib.sha256(
        (PRODUCT_ROOT / 'tools/local_program_authority.py').read_bytes()
    ).hexdigest()


def test_the_contract_is_detected_by_the_exact_symbols_and_signatures():
    assert coordinator.CAMPAIGN_SCOPE_SCHEMA == 'lvw.comfy-campaign-scope/1'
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
    contract = coordinator.campaign_production_contract(owner)
    assert contract['missing'] == []
    assert contract['usable'] is True
    assert contract['sources']['lvw/backend/app/main.py']['sha256'] == (
        hashlib.sha256((owner / 'lvw/backend/app/main.py').read_bytes())
        .hexdigest())


def test_the_production_path_contract_refuses_a_source_without_the_wiring():
    """The worktree owner source predates the campaign path: no false pass."""
    contract = coordinator.campaign_production_contract(PRODUCT_ROOT)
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
        engine_source = engine_source.replace('self.campaign_validate(action)',
                                              'self.campaign_validate')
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
    contract = coordinator.campaign_production_contract(owner)
    assert contract['usable'] is False
    assert code in contract['missing']


def test_the_campaign_stops_at_the_campaign_contract_before_any_upload(tmp_path):
    root = build_synthetic_root(tmp_path)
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
def test_a_valid_issuance_produces_the_exact_scope(tmp_path):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    plan = coordinator.plan_campaign_issuance(inputs, root=root,
                                              production_root=owner, lanes=lanes)
    scope = plan['scope']
    assert set(scope) == coordinator.CAMPAIGN_SCOPE_KEYS
    assert scope['schema_version'] == 'lvw.comfy-campaign-scope/1'
    assert scope['action_cap'] == len(samples)
    assert scope['profile_id'] == coordinator.PROFILE_ID
    assert scope['model_name'] == coordinator.MODEL_FILE_NAME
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


def test_the_offline_plan_never_opens_a_ledger(tmp_path, monkeypatch):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    module = coordinator.load_authority(root)
    fake = RecordingAuthority(module)

    def refuse(*_args, **_kwargs):
        raise AssertionError('the offline plan must not open SQLite')

    monkeypatch.setattr(coordinator.sqlite3, 'connect', refuse)
    plan = coordinator.plan_campaign_issuance(inputs, root=root,
                                              production_root=owner, lanes=lanes,
                                              authority=fake)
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
    ('duration', 'ISSUANCE_DURATION_INVALID'),
    ('duration_cap', 'ISSUANCE_DURATION_OVER_CAP'),
    ('budget_shape', 'ISSUANCE_BUDGET_INVALID'),
    ('budget_full', 'ISSUANCE_BUDGET_INVALID'),
    ('budget_mismatch', 'ISSUANCE_BUDGET_MISMATCH'),
    ('cleanup_owner', 'ISSUANCE_CLEANUP_OWNER_INVALID'),
    ('bindings_mismatch', 'ISSUANCE_BINDINGS_MISMATCH'),
])
def test_a_malformed_issuance_is_refused_before_any_authority_call(
        tmp_path, mutate, code):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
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


def test_an_over_cap_sample_set_is_refused(tmp_path):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    inputs['samples'] = [dict(inputs['samples'][0]) for _ in range(129)]
    with pytest.raises(coordinator.A13Stop) as error:
        coordinator.plan_campaign_issuance(inputs, root=root,
                                          production_root=owner, lanes=lanes)
    assert error.value.code == 'ISSUANCE_SAMPLE_OVER_CAP'


def test_the_issuer_composes_only_the_three_authority_calls(tmp_path):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples)
    module = coordinator.load_authority(root)
    fake = RecordingAuthority(module)
    plan = coordinator.plan_campaign_issuance(inputs, root=root,
                                              production_root=owner, lanes=lanes,
                                              authority=fake)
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
    assert result['child_sha256'] == hashlib.sha256(
        child_path.read_bytes()).hexdigest()
    assert not list(root.rglob('*.sqlite'))
    assert not list(tmp_path.rglob('*.sqlite'))


def test_the_two_lanes_stay_separate_in_an_issuance(tmp_path):
    root = build_synthetic_root(tmp_path)
    owner = write_production_fixture(root)
    samples = campaign_samples(root)
    lanes = synthetic_lanes(root, samples)
    inputs = build_campaign_inputs(root, samples[:1], lane='TEST-R')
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
