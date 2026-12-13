"""Program02 atomic local budgets. Reservations fail closed across crashes/processes.

No model/server launch occurs here. Execution receipts remain separate from permission.
"""
from pathlib import Path, PureWindowsPath
from contextlib import contextmanager
import hashlib
import json
import math
import re
import sqlite3
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
REQUEST = 'reports/authorization-program-v1-local-02.request.json'
APPROVAL = 'reports/authorization-program-v1-local-02.approval.json'
LEDGER = ROOT.parent.parent / '.lvw-runtime/lvw-prompt-service/program02.sqlite'
AMENDMENT = 'reports/unified-media/authorization-residual-recheck-01'
COMPLETE_REQUEST = 'reports/authorization-program-v1-complete-03.request.json'
COMPLETE_APPROVAL = 'reports/authorization-program-v1-complete-03.approval.json'
COMPLETE_AMENDMENT = 'reports/authorization-program-v1-complete-03.amendment-01'
COMPLETE_AMENDMENT_ID = 'AUTH-PROGRAM-V1-COMPLETE-03-A01'
COMPLETE_AMENDMENT_KIND = 'GLOBAL_PRODUCTION_RUNTIME_SECONDS_ONLY'
COMFY_CAMPAIGN_SCHEMA = 'lvw.comfy-campaign-scope/1'
COMFY_CAMPAIGN_H3_SCHEMA = 'lvw.comfy-campaign-scope/2'
COMFY_CAMPAIGN_H3_PROFILE = 'comfy-minimax-h3-32b-v1'
COMFY_CAMPAIGN_H3_MODEL = 'qwen3vl_32b_heretic_minimax_h3_nvfp4.safetensors'
COMFY_CAMPAIGN_H3_MODEL_SHA256 = 'a166c7bbbe66a22065159e478335fee4a633c4a3e3bb34c8e8ac4cc91bf4996f'
LEGACY_BUILD_DOWNLOAD_IMPORTS = ({
    'receipt_path': 'reports/r0-route-reconciliation-01/ffmpeg-candidate-01/download-receipt.json',
    'receipt_sha256': '4fefc0ab83f15ec8f6bdd326a61dfddb31eae63289198ca9cd329fac6550496f',
    'receipt_id': 'R0-FFMPEG-CANDIDATE-01-DOWNLOAD-AND-STATIC-INSPECTION',
    'bytes': 82792908,
    'artifact_sha256': '5f152750d3d12fe64f80c370be7b20846f5fb1f623e5fd114f3529fd21b31361',
    'index_path': 'reports/r0-route-reconciliation-01/ffmpeg-candidate-01/evidence-index.json',
    'index_sha256': '3fd28f42eb49e39b87db9936866242b0a006a744c21cab3e5f3a7be143cd9914',
    'review_receipt_path': 'reports/r0-route-reconciliation-01/independent-review-16/receipt.json',
    'review_receipt_sha256': '9c38dff51a66fe8eb537fd6519fefa14ddd9ad2bc168167721a325ec7bb2b45e',
    'review_path': 'reports/r0-route-reconciliation-01/independent-review-16/review.md',
    'review_sha256': '620b95e32dfb7a5f1c8627f8dcc1b3cfdcafd8e2578ead9a79f435b2dd6139cc',
},)
LEGACY_BUILD_DOWNLOAD_RECONCILIATION = {
    'receipt_id': 'R0-FFMPEG-HISTORICAL-CONSERVATIVE-DOWNLOADS-01',
    'review_receipt_path': 'reports/r0-route-reconciliation-01/independent-review-16/receipt.json',
    'review_receipt_sha256': '9c38dff51a66fe8eb537fd6519fefa14ddd9ad2bc168167721a325ec7bb2b45e',
    'review_path': 'reports/r0-route-reconciliation-01/independent-review-16/review.md',
    'review_sha256': '620b95e32dfb7a5f1c8627f8dcc1b3cfdcafd8e2578ead9a79f435b2dd6139cc',
    'decision': 'ACCEPT_BOUNDED_EVIDENCE_ONLY_R0_OPEN_1_OF_2',
    'records': (
        {
            'receipt_path': 'reports/r0-route-reconciliation-01/ffmpeg-candidate-01/capability-probe-01/correction-01/execution-receipt.json',
            'receipt_sha256': '9fee03d468924d7d7ad1228b7fa06e21c2595e897f55780aab70f4c16dc04906',
            'index_path': 'reports/r0-route-reconciliation-01/ffmpeg-candidate-01/capability-probe-01/correction-01/evidence-index.json',
            'index_sha256': '869ce2f9d6144c0cfd210ab7c605d1b5b63021df7e12f19764b7b7dc6fd7627f',
            'kind': 'capability', 'bytes_each': 82792908, 'count': 1,
            'archive_sha256': '5f152750d3d12fe64f80c370be7b20846f5fb1f623e5fd114f3529fd21b31361',
        },
        {
            'receipt_path': 'reports/r0-route-reconciliation-01/ffmpeg-candidate-01/media-check-01/execution-receipt.json',
            'receipt_sha256': 'ffc65ae543ef6534c254b9cfec4631d5c48bf662a384e574636817ac10bb41e2',
            'index_path': 'reports/r0-route-reconciliation-01/ffmpeg-candidate-01/media-check-01/evidence-index.json',
            'index_sha256': 'cfd27eb0363f90e114318b73de0b4db4534773f8081d1e13dd0b6a97423c6e11',
            'kind': 'media', 'bytes_each': 82792908, 'count': 1,
            'archive_sha256': '5f152750d3d12fe64f80c370be7b20846f5fb1f623e5fd114f3529fd21b31361',
        },
        {
            'receipt_path': 'reports/r0-route-reconciliation-01/ffmpeg-candidate-01/build-recipe-source-01/execution-receipt.json',
            'receipt_sha256': '900c7cc60c90efcf7b9000a190ddb5eaa21bd0a5499f45b26cdab1a6b8bb5cfc',
            'index_path': 'reports/r0-route-reconciliation-01/ffmpeg-candidate-01/build-recipe-source-01/evidence-index.json',
            'index_sha256': '2ee73285ae96ae6d83840db0eb58e2d94cd906a62f04278d1a0f5f1f8028d51f',
            'kind': 'build_source', 'bytes_each': 251175, 'count': 3,
            'archive_sha256': '2c7209303fdde47fb8be9e2a18371576cd03155a8364bdaf18797350f19ef7c3',
        },
    ),
}


def complete_selected(root=ROOT):
    control=root/'plans/execution-control.json'
    return (root/COMPLETE_APPROVAL).exists() or (control.is_file() and
        json.loads(control.read_text()).get('authorization_record')==COMPLETE_APPROVAL)


def program_paths(root=ROOT):
    return (COMPLETE_REQUEST,COMPLETE_APPROVAL) if complete_selected(root) else (REQUEST,APPROVAL)


def extra_full_grant(run, stage, *, root=ROOT):
    """One explicit increment only. A continuation instruction/request is not approval."""
    request_path=root/(AMENDMENT+'.request.json')
    grant_path=root/(AMENDMENT+'.approval.json')
    if not request_path.is_file() or not grant_path.is_file():
        raise ValueError('WAIT_BUDGET: explicit one-run amendment absent')
    request=json.loads(request_path.read_text())
    grant=json.loads(grant_path.read_text())
    if not (run=='live-08' and stage=='R1'
            and grant.get('decision')=='APPROVED' and grant.get('status')=='ACTIVE'
            and grant.get('granted_by')=='project_owner'
            and grant.get('authorization_id')==request.get('authorization_id')=='AUTH-BUDGET-V1-R1-RESIDUAL-01'
            and grant.get('request_sha256')==digest(request_path)
            and request.get('parent_approval_sha256')==digest(root/APPROVAL)
            and request.get('run_id')==run and request.get('stage_id')==stage
            and request.get('old_stage_full_limit')==3 and request.get('new_stage_full_limit')==4
            and request.get('additional_full_runs')==1
            and not (root/(AMENDMENT+'.approval.terminal.json')).exists()):
        raise ValueError('WAIT_BUDGET: no exact active one-run amendment')
    return request,{'request':str(request_path.relative_to(root)),'request_sha256':digest(request_path),
                    'approval':str(grant_path.relative_to(root)),'approval_sha256':digest(grant_path)}


def digest(path):
    hasher = hashlib.sha256()
    with Path(path).open('rb') as source:
        while chunk := source.read(1024 * 1024):
            hasher.update(chunk)
    return hasher.hexdigest()


def _complete_amendment(root=ROOT):
    """One exact versioned global increment on top of the single approved program.

    Absent files mean no increment. Present files must validate exactly; any
    mismatch fails closed instead of silently keeping the old ceiling. The
    increment may only raise the global production runtime ceiling; it never
    touches model actions, full checkpoints, per-child ceilings, the ledger or
    any historical consumption.
    """
    request_path=root/(COMPLETE_AMENDMENT+'.request.json')
    approval_path=root/(COMPLETE_AMENDMENT+'.approval.json')
    if not request_path.exists() and not approval_path.exists():
        return None
    if not (request_path.is_file() and approval_path.is_file()):
        raise ValueError('WAIT_AUTH: budget increment pair is incomplete')
    request=json.loads(request_path.read_text())
    grant=json.loads(approval_path.read_text())
    parent_request=root/COMPLETE_REQUEST
    parent_approval=root/COMPLETE_APPROVAL
    parent_limits=json.loads(parent_request.read_text())['global_cumulative_limits']
    previous=parent_limits['production_runtime_seconds']
    additional=request.get('additional_production_runtime_seconds')
    unchanged=request.get('unchanged_limits')
    if not (grant.get('status')=='ACTIVE' and grant.get('decision')=='APPROVED'
            and grant.get('granted_by')=='project_owner'
            and grant.get('authorization_id')==request.get('authorization_id')==COMPLETE_AMENDMENT_ID
            and grant.get('request_sha256')==digest(request_path)
            and grant.get('parent_approval_sha256')==digest(parent_approval)
            and request.get('parent_authorization_id')=='AUTH-PROGRAM-V1-COMPLETE-03'
            and request.get('parent_request_sha256')==digest(parent_request)
            and request.get('parent_approval_sha256')==digest(parent_approval)
            and request.get('increment_kind')==COMPLETE_AMENDMENT_KIND
            and type(additional) is int and additional>0
            and request.get('previous_production_runtime_seconds')==previous
            and request.get('new_production_runtime_seconds')==previous+additional
            and unchanged=={
                'model_actions':parent_limits['model_actions'],
                'effective_full_checkpoints':parent_limits['effective_full_checkpoints'],
                'per_child_model_actions_ceiling':parent_limits['per_child_model_actions_ceiling'],
                'per_child_wall_seconds_ceiling':parent_limits['per_child_wall_seconds_ceiling']}):
        raise ValueError('WAIT_BUDGET: exact global increment absent or not proven')
    return {'authorization_id':COMPLETE_AMENDMENT_ID,
            'request_path':str(request_path.relative_to(root)),
            'request_sha256':digest(request_path),
            'approval_path':str(approval_path.relative_to(root)),
            'approval_sha256':digest(approval_path),
            'granted_at':grant.get('granted_at'),
            'additional_production_runtime_seconds':additional,
            'previous_production_runtime_seconds':previous,
            'new_production_runtime_seconds':previous+additional}


def approved(root=ROOT):
    if complete_selected(root):
        request=json.loads((root/COMPLETE_REQUEST).read_text())
        grant=json.loads((root/COMPLETE_APPROVAL).read_text())
        if not (grant.get('status')=='ACTIVE' and grant.get('decision')=='APPROVED'
                and grant.get('granted_by')=='project_owner'
                and grant.get('authorization_id')==request.get('authorization_id')=='AUTH-PROGRAM-V1-COMPLETE-03'
                and grant.get('request_sha256')==digest(root/COMPLETE_REQUEST)
                and request['existing_program_approval_sha256']==digest(root/request['existing_program_approval'])):
            raise ValueError('WAIT_AUTH: complete03 absent/revoked/hash changed; never fall back')
        value=dict(request)
        limits=dict(request['global_cumulative_limits'])
        amendment=_complete_amendment(root)
        if amendment is not None:
            limits['production_runtime_seconds']=amendment['new_production_runtime_seconds']
            value['global_cumulative_limits']=limits
            value['budget_amendment']=amendment
        value['global_only']=True
        value['budget_policy']={
            'program_total_model_actions':limits['model_actions'],
            'program_total_effective_full_checkpoints':limits['effective_full_checkpoints'],
            'program_total_production_runtime_seconds':limits['production_runtime_seconds'],
            'per_child_model_actions_ceiling':limits['per_child_model_actions_ceiling'],
            'per_child_wall_seconds_ceiling':limits['per_child_wall_seconds_ceiling']}
        return value
    request = json.loads((root / REQUEST).read_text())
    grant = json.loads((root / APPROVAL).read_text())
    if not (grant.get('status') == 'ACTIVE' and grant.get('decision') == 'APPROVED'
            and grant.get('authorization_id') == request['authorization_id'] == 'AUTH-PROGRAM-V1-LOCAL-02'
            and grant.get('granted_by') == 'project_owner'
            and grant.get('request_sha256') == digest(root / REQUEST)):
        raise ValueError('WAIT_AUTH: absent/revoked/mismatched program02 approval')
    return request


@contextmanager
def transaction(ledger):
    ledger = Path(ledger)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(ledger, timeout=30)
    db.row_factory = sqlite3.Row
    try:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS children (run TEXT PRIMARY KEY, stage TEXT, '
                   'cap INTEGER, seconds INTEGER, full INTEGER, cpu INTEGER, starts TEXT, '
                   'issued REAL, expires REAL, calls INTEGER DEFAULT 0, checkpoint INTEGER DEFAULT 0, '
                   'active INTEGER DEFAULT 1, elapsed INTEGER DEFAULT 0, child_path TEXT, child_hash TEXT, '
                   'bindings_path TEXT, bindings_hash TEXT, download_cap INTEGER NOT NULL DEFAULT 0, '
                   'download_actual INTEGER NOT NULL DEFAULT 0, download_scope_hash TEXT, '
                   'download_started INTEGER NOT NULL DEFAULT 0, download_sha256 TEXT, '
                   'download_expected_sha256 TEXT, comfy_scope_json TEXT, comfy_scope_hash TEXT)')
        columns = {row['name'] for row in db.execute('PRAGMA table_info(children)')}
        for name, declaration in (
            ('download_cap', 'INTEGER NOT NULL DEFAULT 0'),
            ('download_actual', 'INTEGER NOT NULL DEFAULT 0'),
            ('download_scope_hash', 'TEXT'),
            ('download_started', 'INTEGER NOT NULL DEFAULT 0'),
            ('download_sha256', 'TEXT'),
            ('download_expected_sha256', 'TEXT'),
            ('comfy_scope_json', 'TEXT'),
            ('comfy_scope_hash', 'TEXT'),
        ):
            if name not in columns:
                db.execute(f'ALTER TABLE children ADD COLUMN {name} {declaration}')
        db.execute('CREATE TABLE IF NOT EXISTS imported_build_downloads ('
                   'receipt_id TEXT PRIMARY KEY, receipt_path TEXT NOT NULL, receipt_hash TEXT NOT NULL, '
                   'authorization_id TEXT NOT NULL, bytes INTEGER NOT NULL CHECK(bytes >= 0))')
        db.execute('CREATE TABLE IF NOT EXISTS comfy_campaign_debits ('
                   'run TEXT NOT NULL, sample_id TEXT NOT NULL, context_hash TEXT NOT NULL, '
                   'debited REAL NOT NULL, PRIMARY KEY(run,sample_id))')
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


def totals(rows):
    value = dict(model=0, seconds=0, full=0, zero=0, cpu=0, download_bytes=0)
    for row in rows:
        active = row['active']
        value['model'] += row['cap'] if active else row['calls']
        value['seconds'] += row['seconds'] if active else row['elapsed']
        value['full'] += row['full'] if active else row['checkpoint']
        value['zero'] += int(not row['cpu'] and (active or row['calls'] == 0))
        value['cpu'] += row['cpu']
        value['download_bytes'] += (row['download_cap'] if active else row['download_actual'])
    return value


def _dump_json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


def _download_scope(scope, byte_cap):
    if not isinstance(scope, dict) or set(scope) != {
            'url', 'artifact_sha256', 'max_bytes', 'purpose'}:
        raise ValueError('WAIT_AUTH: exact build download scope required')
    url = scope.get('url')
    parsed = urlsplit(url) if isinstance(url, str) else None
    if (parsed is None or parsed.scheme != 'https' or parsed.username or parsed.password
            or parsed.hostname not in {'github.com', 'objects.githubusercontent.com'}
            or not parsed.path or parsed.query or parsed.fragment
            or not isinstance(scope.get('artifact_sha256'), str)
            or not re.fullmatch(r'[0-9a-f]{64}', scope['artifact_sha256'])
            or type(scope.get('max_bytes')) is not int or scope['max_bytes'] != byte_cap
            or not isinstance(scope.get('purpose'), str) or not scope['purpose'].strip()):
        raise ValueError('WAIT_AUTH: build download binding is invalid')
    return scope


def _comfy_campaign_scope(scope, stage, budget):
    """Validate the optional, versioned scope without creating new allowance."""
    keys = {'schema_version', 'campaign_id', 'stage_id', 'candidate_sha',
            'frozen_file_manifest_sha256', 'sample_manifest_sha256', 'samples',
            'profile_id', 'model_name', 'model_sha256', 'workflow_sha256',
            'endpoint', 'runtime_bindings', 'cleanup_owner', 'action_cap'}
    if not isinstance(scope, dict) or set(scope) != keys:
        raise ValueError('WAIT_AUTH: exact Comfy campaign scope required')
    schema_version = scope.get('schema_version')
    if (schema_version not in (COMFY_CAMPAIGN_SCHEMA, COMFY_CAMPAIGN_H3_SCHEMA)
            or not isinstance(scope.get('campaign_id'), str)
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}', scope['campaign_id'])
            or scope.get('stage_id') != stage
            or not isinstance(scope.get('candidate_sha'), str)
            or not re.fullmatch(r'[0-9a-f]{40}', scope['candidate_sha'])
            or any(not isinstance(scope.get(field), str)
                   or not re.fullmatch(r'[0-9a-f]{64}', scope[field])
                   for field in ('frozen_file_manifest_sha256', 'sample_manifest_sha256', 'model_sha256'))
            or not isinstance(scope.get('cleanup_owner'), str) or not scope['cleanup_owner'].strip()
            or type(scope.get('action_cap')) is not int):
        raise ValueError('WAIT_AUTH: Comfy campaign identity is invalid')
    if schema_version == COMFY_CAMPAIGN_SCHEMA:
        if (scope.get('profile_id') != 'comfy-qwen35-9b-v1'
                or scope.get('model_name') != 'Qwen3.5-9B-abliterated_int8_convrot.safetensors'):
            raise ValueError('WAIT_AUTH: Comfy campaign identity is invalid')
    elif (scope.get('profile_id') != COMFY_CAMPAIGN_H3_PROFILE
            or scope.get('model_name') != COMFY_CAMPAIGN_H3_MODEL
            or scope.get('model_sha256') != COMFY_CAMPAIGN_H3_MODEL_SHA256):
        raise ValueError('WAIT_AUTH: H3 campaign model identity is invalid')
    samples = scope.get('samples')
    if not isinstance(samples, list) or not 1 <= len(samples) <= 128:
        raise ValueError('WAIT_AUTH: Comfy sample scope is empty or exceeds child ceiling')
    sample_ids = set()
    for item in samples:
        if (not isinstance(item, dict) or set(item) != {'sample_id', 'sha256', 'kind'}
                or not isinstance(item.get('sample_id'), str)
                or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}', item['sample_id'])
                or item['sample_id'] in sample_ids
                or not isinstance(item.get('sha256'), str)
                or not re.fullmatch(r'[0-9a-f]{64}', item['sha256'])
                or item.get('kind') not in ('image', 'video')):
            raise ValueError('WAIT_AUTH: Comfy sample binding is invalid or duplicated')
        sample_ids.add(item['sample_id'])
    if hashlib.sha256(_dump_json(samples).encode()).hexdigest() != scope['sample_manifest_sha256']:
        raise ValueError('WAIT_AUTH: sample manifest digest does not bind the exact sample list')
    workflows = scope.get('workflow_sha256')
    if (not isinstance(workflows, dict) or set(workflows) != {'image', 'video'}
            or any(not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value)
                   for value in workflows.values())):
        raise ValueError('WAIT_AUTH: exact image/video workflow digests required')
    runtime = scope.get('runtime_bindings')
    if (not isinstance(runtime, dict) or set(runtime) != {'model', 'workflow_image', 'workflow_video'}
            or any(not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value)
                   for value in runtime.values())
            or runtime['model'] != scope['model_sha256']
            or runtime['workflow_image'] != workflows['image']
            or runtime['workflow_video'] != workflows['video']):
        raise ValueError('WAIT_AUTH: runtime/model/workflow bindings disagree')
    try:
        endpoint = urlsplit(scope['endpoint'])
        port = endpoint.port
    except (TypeError, ValueError):
        endpoint, port = None, None
    if (endpoint is None or endpoint.scheme != 'http'
            or endpoint.hostname not in ('127.0.0.1', 'localhost', '::1')
            or endpoint.username is not None or endpoint.password is not None
            or port is None or endpoint.path not in ('', '/') or endpoint.query or endpoint.fragment):
        raise ValueError('WAIT_AUTH: Comfy campaign endpoint must be exact loopback HTTP')
    cap = len(sample_ids)
    if (scope['action_cap'] != cap or budget.get('model_calls') != cap
            or budget.get('provider_calls', 0) or budget.get('comfy_starts', 0)
            or budget.get('ollama_starts', 0)):
        raise ValueError('WAIT_BUDGET: Comfy campaign action cap must equal samples and reserve no Comfy start')
    return scope


def _canonical_campaign_ledger(ledger):
    """Campaign rows must share the already-authoritative program ledger."""
    if Path(ledger).resolve() != Path(LEDGER).resolve():
        raise ValueError('WAIT_AUTH: Comfy campaign must use the canonical program ledger')


def _frozen_manifest(files):
    """Validate a nonempty, path-safe list of frozen project source identities."""
    if not isinstance(files, list) or not files:
        raise ValueError('WAIT_AUTH: Comfy campaign frozen source manifest is empty')
    seen = set()
    for item in files:
        if not isinstance(item, dict) or not {'path', 'sha256'} <= set(item):
            raise ValueError('WAIT_AUTH: Comfy campaign frozen source entry is malformed')
        path = item.get('path')
        digest_value = item.get('sha256')
        if (not isinstance(path, str) or not path.strip()
                or Path(path).is_absolute() or PureWindowsPath(path).is_absolute()
                or '..' in Path(path.replace('\\', '/')).parts
                or not isinstance(digest_value, str)
                or not re.fullmatch(r'[0-9a-f]{64}', digest_value)
                or path in seen):
            raise ValueError('WAIT_AUTH: Comfy campaign frozen source entry is unsafe or duplicated')
        seen.add(path)
    return files


def _validate_campaign_runtime(child, row, scope, action):
    """Recheck all campaign identities while holding the canonical ledger lock."""
    receipt_scope = child.get('comfy_campaign_scope')
    if (not isinstance(receipt_scope, dict)
            or row['comfy_scope_hash'] != hashlib.sha256(_dump_json(receipt_scope).encode()).hexdigest()
            or receipt_scope != scope):
        raise ValueError('WAIT_AUTH: Comfy campaign child scope changed after binding')
    _validate_comfy_action(scope, action)
    files = _frozen_manifest(child.get('frozen_files'))
    if hashlib.sha256(_dump_json(files).encode()).hexdigest() != scope['frozen_file_manifest_sha256']:
        raise ValueError('WAIT_AUTH: Comfy campaign frozen manifest does not match scope')
    samples = child.get('campaign_samples')
    if samples != scope['samples']:
        raise ValueError('WAIT_AUTH: Comfy campaign sample manifest does not match scope')
    sample_files = child.get('samples')
    if not isinstance(sample_files, list) or len(sample_files) != len(scope['samples']):
        raise ValueError('WAIT_AUTH: Comfy campaign source sample files are incomplete')
    by_id = {item['sample_id']: item for item in scope['samples']}
    sample_paths = set()
    for item in sample_files:
        if (not isinstance(item, dict) or set(item) != {'sample_id', 'path', 'sha256'}
                or item.get('sample_id') not in by_id
                or item['sample_id'] in sample_paths
                or item.get('sha256') != by_id[item['sample_id']]['sha256']):
            raise ValueError('WAIT_AUTH: Comfy campaign sample file binding is malformed')
        sample_paths.add(item['sample_id'])
    bindings_path = row['bindings_path']
    if (child.get('execution_bindings_required') is not True or not bindings_path
            or digest(bindings_path) != row['bindings_hash']):
        raise ValueError('WAIT_AUTH: Comfy campaign runtime bindings absent or changed')
    bindings = json.loads(Path(bindings_path).read_text(encoding='utf-8'))
    if not isinstance(bindings, dict):
        raise ValueError('WAIT_AUTH: Comfy campaign runtime bindings are malformed')
    for key, expected in scope['runtime_bindings'].items():
        item = bindings.get(key)
        if (not isinstance(item, dict) or not isinstance(item.get('path'), str)
                or item.get('sha256') != expected or digest(item['path']) != expected):
            raise ValueError('WAIT_AUTH: Comfy campaign runtime identity changed')
    for item in files:
        if digest(ROOT / item['path']) != item['sha256']:
            raise ValueError('WAIT_AUTH: Comfy campaign frozen source changed')
    for item in sample_files:
        if digest(ROOT / item['path']) != item['sha256']:
            raise ValueError('WAIT_AUTH: Comfy campaign sample source changed')


def _legacy_build_download_bytes(root, request, db):
    """Import only source-pinned receipts accepted by a pinned independent review."""
    acquisition = request.get('build_only_dependency_acquisition', {})
    if not acquisition.get('allowed'):
        return 0
    approval_path = root / COMPLETE_APPROVAL
    request_path = root / COMPLETE_REQUEST
    approval_hash, request_hash = digest(approval_path), digest(request_path)
    for anchor in LEGACY_BUILD_DOWNLOAD_IMPORTS:
        path = root / anchor['receipt_path']
        index_path = root / anchor['index_path']
        review_receipt_path = root / anchor['review_receipt_path']
        review_path = root / anchor['review_path']
        for required_path in (path, index_path, review_receipt_path, review_path):
            if required_path.is_symlink() or not required_path.is_file():
                raise ValueError('WAIT_BUDGET: anchored historical build evidence is missing or linked')
        if (digest(path) != anchor['receipt_sha256']
                or digest(index_path) != anchor['index_sha256']
                or digest(review_receipt_path) != anchor['review_receipt_sha256']
                or digest(review_path) != anchor['review_sha256']):
            raise ValueError('WAIT_BUDGET: historical build evidence differs from pinned SHA-256 anchors')
        try:
            receipt = json.loads(path.read_text(encoding='utf-8'))
            index = json.loads(index_path.read_text(encoding='utf-8'))
            review_receipt = json.loads(review_receipt_path.read_text(encoding='utf-8'))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise ValueError('WAIT_BUDGET: anchored historical build evidence is unreadable') from error
        index_entry = next((item for item in index.get('files', [])
                            if item.get('path') == anchor['receipt_path']), None)
        review_input = next((item for item in review_receipt.get('inputs', [])
                             if item.get('path') == anchor['index_path']), None)
        authorization = receipt.get('authorization', {})
        observed = receipt.get('observed', {})
        artifact = receipt.get('artifact', {})
        if (index_entry != {'path': anchor['receipt_path'], 'bytes': path.stat().st_size,
                            'sha256': anchor['receipt_sha256']}
                or review_receipt.get('decision') != 'ACCEPT_BOUNDED_EVIDENCE_ONLY_R0_OPEN_1_OF_2'
                or review_receipt.get('review_sha256') != anchor['review_sha256']
                or review_input is None
                or review_input.get('sha256') != anchor['index_sha256']
                or authorization.get('approval') != COMPLETE_APPROVAL
                or authorization.get('request') != COMPLETE_REQUEST
                or authorization.get('request_sha256') != request_hash
                or receipt.get('receipt_id') != anchor['receipt_id']
                or receipt.get('status') != 'DOWNLOADED_AND_HASH_VERIFIED_STATIC_INVENTORY_ONLY'
                or observed.get('downloaded_bytes') != anchor['bytes']
                or artifact.get('observed_size_bytes') != anchor['bytes']
                or observed.get('archive_sha256') != anchor['artifact_sha256']
                or artifact.get('expected_sha256') != anchor['artifact_sha256']
                or not receipt.get('temporary_cleanup', {}).get('download_cache_removed')
                or not receipt.get('temporary_cleanup', {}).get('extracted_binary_directory_removed')):
            raise ValueError('WAIT_BUDGET: historical build receipt disagrees with its independent pin')
        receipt_id = anchor['receipt_id']
        existing = db.execute('SELECT * FROM imported_build_downloads WHERE receipt_id=?',
                              (receipt_id,)).fetchone()
        if existing:
            if (existing['receipt_path'] != str(path.resolve())
                    or existing['receipt_hash'] != anchor['receipt_sha256']
                    or existing['authorization_id'] != request['authorization_id']
                    or existing['bytes'] != anchor['bytes']):
                raise ValueError('WAIT_BUDGET: imported build receipt changed after reconciliation')
        else:
            db.execute('INSERT INTO imported_build_downloads '
                       '(receipt_id,receipt_path,receipt_hash,authorization_id,bytes) VALUES(?,?,?,?,?)',
                       (receipt_id, str(path.resolve()), anchor['receipt_sha256'],
                        request['authorization_id'], anchor['bytes']))
    prior = sum(row['bytes'] for row in db.execute(
        'SELECT bytes FROM imported_build_downloads WHERE authorization_id=?',
        (request['authorization_id'],)))
    reconciliation = LEGACY_BUILD_DOWNLOAD_RECONCILIATION
    if reconciliation:
        review_path = root / reconciliation['review_path']
        review_receipt_path = root / reconciliation['review_receipt_path']
        required = (review_path, review_receipt_path)
        if any(path.is_symlink() or not path.is_file() for path in required):
            raise ValueError('WAIT_BUDGET: historical aggregate review evidence is missing or linked')
        if (digest(review_path) != reconciliation['review_sha256']
                or digest(review_receipt_path) != reconciliation['review_receipt_sha256']):
            raise ValueError('WAIT_BUDGET: historical aggregate review evidence hash mismatch')
        review_receipt = json.loads(review_receipt_path.read_text(encoding='utf-8'))
        if (review_receipt.get('decision') != reconciliation['decision']
                or review_receipt.get('review_sha256') != reconciliation['review_sha256']):
            raise ValueError('WAIT_BUDGET: historical aggregate review decision mismatch')
        extra_bytes = 0
        for item in reconciliation['records']:
            receipt_path, index_path = root / item['receipt_path'], root / item['index_path']
            if any(path.is_symlink() or not path.is_file() for path in (receipt_path, index_path)):
                raise ValueError('WAIT_BUDGET: historical aggregate source receipt/index missing or linked')
            if digest(receipt_path) != item['receipt_sha256'] or digest(index_path) != item['index_sha256']:
                raise ValueError('WAIT_BUDGET: historical aggregate source receipt/index hash mismatch')
            bound_index = next((row for row in review_receipt.get('inputs', [])
                                if row.get('path') == item['index_path']), None)
            if not bound_index or bound_index.get('sha256') != item['index_sha256']:
                raise ValueError('WAIT_BUDGET: independent review does not bind historical source index')
            index = json.loads(index_path.read_text(encoding='utf-8'))
            indexed = next((row for row in index.get('files', [])
                            if row.get('path') == item['receipt_path']), None)
            if indexed != {'path': item['receipt_path'], 'bytes': receipt_path.stat().st_size,
                           'sha256': item['receipt_sha256']}:
                raise ValueError('WAIT_BUDGET: historical source receipt differs from indexed evidence')
            receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
            if item['kind'] == 'capability':
                valid = (receipt.get('archive_bytes') == item['bytes_each']
                         and receipt.get('archive_sha256') == item['archive_sha256']
                         and receipt.get('cleanup', {}).get('downloaded_archive_removed') is True)
            elif item['kind'] == 'media':
                valid = (receipt.get('candidate_archive_bytes') == item['bytes_each']
                         and receipt.get('candidate_archive_sha256') == item['archive_sha256']
                         and receipt.get('temporary_archive_and_extraction_removed') is True)
            elif item['kind'] == 'build_source':
                valid = (receipt.get('archive_bytes') == item['bytes_each']
                         and receipt.get('archive_sha256') == item['archive_sha256']
                         and receipt.get('repeated_pinned_snapshot_downloads') == item['count']
                         and receipt.get('cleanup', {}).get('receipt_owned_temp_root_removed') is True)
            else:
                valid = False
            if not valid:
                raise ValueError('WAIT_BUDGET: historical source receipt disagrees with conservative byte anchor')
            extra_bytes += item['bytes_each'] * item['count']

        aggregate_id = reconciliation['receipt_id']
        existing = db.execute('SELECT * FROM imported_build_downloads WHERE receipt_id=?',
                              (aggregate_id,)).fetchone()
        if existing:
            if (existing['receipt_path'] != str(review_receipt_path.resolve())
                    or existing['receipt_hash'] != reconciliation['review_receipt_sha256']
                    or existing['authorization_id'] != request['authorization_id']
                    or existing['bytes'] != extra_bytes):
                raise ValueError('WAIT_BUDGET: historical aggregate changed after reconciliation')
        else:
            db.execute('INSERT INTO imported_build_downloads '
                       '(receipt_id,receipt_path,receipt_hash,authorization_id,bytes) VALUES(?,?,?,?,?)',
                       (aggregate_id, str(review_receipt_path.resolve()),
                        reconciliation['review_receipt_sha256'], request['authorization_id'], extra_bytes))
        prior = sum(row['bytes'] for row in db.execute(
            'SELECT bytes FROM imported_build_downloads WHERE authorization_id=?',
            (request['authorization_id'],)))
    return prior


def reserve(run, stage, budget, seconds, full, *, ledger=LEDGER, root=ROOT,
            cpu_fixture=False, download_scope=None, comfy_campaign_scope=None):
    request = approved(root)
    policy = request['budget_policy']
    allowed_keys = {'api_starts', 'ollama_starts', 'comfy_starts', 'headless_browser_starts',
                    'provider_calls', 'full_checkpoints', 'model_calls', 'downloads',
                    'download_bytes', 'cloud_calls', 'paid_calls', 'holdout_model_calls'}
    download_cap = budget.get('download_bytes', 0) if isinstance(budget, dict) else 0
    download_count = budget.get('downloads', 0) if isinstance(budget, dict) else 0
    build_scope = request.get('build_only_dependency_acquisition', {})
    if download_cap or download_count or download_scope is not None:
        if (not build_scope.get('allowed') or not request.get('global_only')
                or stage != 'R0' or download_count != 1 or type(download_cap) is not int
                or download_cap <= 0 or download_scope is None):
            raise ValueError('WAIT_AUTH: build-only download scope is not authorized')
        download_scope = _download_scope(download_scope, download_cap)
        if (full or any(budget.get(key, 0) for key in
                ('api_starts', 'ollama_starts', 'comfy_starts', 'headless_browser_starts',
                 'model_calls', 'provider_calls', 'full_checkpoints', 'cloud_calls', 'paid_calls'))):
            raise ValueError('WAIT_AUTH: build downloads must use a no-model, no-service child')
    elif download_scope is not None:
        raise ValueError('WAIT_AUTH: unexpected download scope')
    elif not isinstance(budget, dict) or budget.get('download_bytes', 0):
        raise ValueError('WAIT_AUTH: download byte scope required')
    if (stage not in request['stages'] or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}', run)
            or not isinstance(budget, dict) or set(budget) - allowed_keys
            or any(type(v) is not int or v < 0 for v in budget.values())
            or any(budget.get(k, 0) for k in ('cloud_calls', 'paid_calls', 'holdout_model_calls'))
            or bool(download_count) != bool(download_cap)
            or type(seconds) is not int or not 0 < seconds <= policy['per_child_wall_seconds_ceiling']
            or type(full) is not bool):
        raise ValueError('WAIT_AUTH: child scope/budget invalid')
    cap = max(budget.get('model_calls', 0), budget.get('provider_calls', 0))
    if cap > policy['per_child_model_actions_ceiling'] or budget.get('full_checkpoints', 0) != int(full):
        raise ValueError('WAIT_BUDGET: child ceiling')
    if comfy_campaign_scope is not None:
        if download_scope is not None or download_cap or cpu_fixture:
            raise ValueError('WAIT_AUTH: Comfy campaign scope cannot be combined with download/CPU children')
        comfy_campaign_scope = _comfy_campaign_scope(comfy_campaign_scope, stage, budget)
        _canonical_campaign_ledger(ledger)
    if cpu_fixture and (full or cap or any(budget.get(k,0) for k in ('api_starts','ollama_starts','comfy_starts'))):
        raise ValueError("CPU fixture cannot claim model actions/full acceptance")
    cpu = int(cpu_fixture)
    starts = {k: budget.get(k, 0) for k in ('api_starts', 'ollama_starts', 'comfy_starts', 'headless_browser_starts')}
    now = time.time()
    comfy_scope_json = _dump_json(comfy_campaign_scope) if comfy_campaign_scope is not None else None
    comfy_scope_hash = hashlib.sha256(comfy_scope_json.encode()).hexdigest() if comfy_scope_json else None
    proposed = dict(cap=cap, seconds=seconds, full=int(full), cpu=cpu, calls=0,
                    checkpoint=0, active=1, elapsed=0,
                    download_cap=download_cap, download_actual=0,
                    comfy_scope_json=comfy_scope_json, comfy_scope_hash=comfy_scope_hash)
    with transaction(ledger) as db:
        if db.execute('SELECT 1 FROM children WHERE run=?', (run,)).fetchone():
            raise ValueError('child identity already used; terminal grants cannot replay')
        rows = list(db.execute('SELECT * FROM children'))
        prior_downloads = (_legacy_build_download_bytes(root, request, db)
                           if download_cap else 0)
        if download_cap:
            bound = build_scope.get('aggregate_download_bytes_limit')
            if type(bound) is not int or bound <= 0:
                raise ValueError('WAIT_AUTH: parent aggregate download byte limit absent')
            reserved_downloads = sum(
                r['download_cap'] if r['active'] else r['download_actual'] for r in rows)
            if prior_downloads + reserved_downloads + download_cap > bound:
                raise ValueError('WAIT_BUDGET: aggregate build download byte allowance exhausted')
            parent_scope = build_scope.get('scope', '').lower()
            purpose = download_scope['purpose'].lower()
            if (download_scope['max_bytes'] > bound
                    or not all(term in parent_scope for term in ('ffmpeg', 'build/test', 'required'))
                    or not all(term in purpose for term in ('ffmpeg', 'required'))):
                raise ValueError('WAIT_AUTH: download purpose outside parent scope')
        stage_rows = [r for r in rows if r['stage'] == stage]
        if request.get('global_only'):
            charged=totals([*rows,proposed])
            production_seconds=sum((r['seconds'] if r['active'] else r['elapsed'])
                                   for r in [*rows,proposed] if not r['cpu'])
            if (charged['model']>policy['program_total_model_actions']
                    or charged['full']>policy['program_total_effective_full_checkpoints']
                    or production_seconds>policy['program_total_production_runtime_seconds']):
                raise ValueError('WAIT_BUDGET: complete03 global allowance exhausted')
            db.execute('INSERT INTO children(run,stage,cap,seconds,full,cpu,starts,issued,expires,'
                       'download_cap,download_scope_hash,download_expected_sha256,comfy_scope_json,comfy_scope_hash) '
                       'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                       (run, stage, cap, seconds, int(full), cpu, json.dumps(starts), now,
                        now + seconds, download_cap,
                        hashlib.sha256(_dump_json(download_scope).encode()).hexdigest() if download_scope else None,
                        download_scope['artifact_sha256'] if download_scope else None,
                        comfy_scope_json, comfy_scope_hash))
            return
        for group, limits in ((rows, {'model': policy['program_total_model_actions'],
                     'seconds': policy['program_total_production_runtime_seconds'],
                     'full': policy['program_total_effective_full_checkpoints'],
                     'zero': policy['program_total_zero_model_startup_attempts']}),
                (stage_rows, {'full': policy['per_stage_effective_full_checkpoints'],
                     'zero': policy['per_stage_zero_model_startup_attempts'],
                     'cpu': policy['per_stage_cpu_fixture_or_offline_browser_children']})):
            charged = totals([*group, proposed])
            for key,limit in limits.items():
                # CPU checks never add a full checkpoint, including after an approved extra run.
                if group is stage_rows and key=='full' and not full:
                    continue
                if charged[key] > limit:
                    if group is stage_rows and key=='full' and charged[key]==4:
                        amendment,_=extra_full_grant(run,stage,root=root)
                        if budget!=amendment['budget'] or seconds>amendment['max_seconds']:
                            raise ValueError('amendment child budget mismatch')
                    else:
                        raise ValueError('WAIT_BUDGET: cumulative or reserved allowance exhausted')
        for key, count in starts.items():
            if count + sum(json.loads(r['starts'])[key] for r in stage_rows) > policy['per_stage_production_starts_per_engine']:
                raise ValueError('WAIT_BUDGET: process starts exhausted')
        db.execute('INSERT INTO children(run,stage,cap,seconds,full,cpu,starts,issued,expires,'
                   'download_cap,download_scope_hash,download_expected_sha256,comfy_scope_json,comfy_scope_hash) '
                   'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                   (run, stage, cap, seconds, int(full), cpu, json.dumps(starts), now,
                    now + seconds, download_cap,
                    hashlib.sha256(_dump_json(download_scope).encode()).hexdigest() if download_scope else None,
                    download_scope['artifact_sha256'] if download_scope else None,
                    comfy_scope_json, comfy_scope_hash))


def bind(run, child, *, ledger=LEDGER, root=ROOT, require_comfy_campaign=False):
    child = Path(child)
    value = json.loads(child.read_text(encoding='utf-8'))
    scope = value.get('comfy_campaign_scope')
    if require_comfy_campaign:
        _canonical_campaign_ledger(ledger)
        if not isinstance(scope, dict):
            raise ValueError('WAIT_AUTH: Comfy campaign scope required before ledger bind')
    # Reject a scoped receipt or requested campaign ledger before transaction()
    # can open SQLite. A ledger mismatch must not create/touch an alternate DB.
    if scope is not None:
        _canonical_campaign_ledger(ledger)
        _canonical_campaign_ledger(value.get('budget_ledger', ''))
    with transaction(ledger) as db:
        row = db.execute('SELECT * FROM children WHERE run=?', (run,)).fetchone()
        if row is None or row['active'] != 1 or row['child_hash']:
            raise ValueError('unreserved/already bound child')
        if row['comfy_scope_hash']:
            _canonical_campaign_ledger(ledger)
            _canonical_campaign_ledger(value.get('budget_ledger', ''))
            frozen_files = _frozen_manifest(value.get('frozen_files'))
            if (child.is_symlink() or not child.is_file()
                    or not isinstance(scope, dict)
                    or hashlib.sha256(_dump_json(scope).encode()).hexdigest() != row['comfy_scope_hash']
                    or scope.get('stage_id') != value.get('stage_id')
                    or scope.get('candidate_sha') != value.get('candidate_sha')
                    or scope.get('frozen_file_manifest_sha256') != value.get('frozen_file_manifest_sha256')
                    or scope.get('sample_manifest_sha256') != value.get('sample_manifest_sha256')
                    or scope.get('samples') != value.get('campaign_samples')
                    or value.get('execution_bindings_required') is not True
                    or hashlib.sha256(_dump_json(frozen_files).encode()).hexdigest()
                       != scope['frozen_file_manifest_sha256']):
                raise ValueError('WAIT_AUTH: Comfy campaign child scope is absent or does not match ledger')
        elif scope is not None:
            raise ValueError('WAIT_AUTH: child receipt cannot add an unreserved Comfy campaign scope')
        db.execute('UPDATE children SET child_path=?,child_hash=? WHERE run=?',
                   (str(Path(child).resolve()), digest(child), run))


def _validate_comfy_action(scope, action):
    expected_keys = {'sample_id', 'media_sha256', 'media_kind', 'profile_id',
                     'model_name', 'workflow_sha256', 'endpoint'}
    if scope.get('schema_version') == COMFY_CAMPAIGN_H3_SCHEMA:
        expected_keys.add('model_sha256')
    if not isinstance(action, dict) or set(action) != expected_keys:
        raise ValueError('WAIT_AUTH: exact Comfy send context required')
    sample = next((item for item in scope['samples'] if item['sample_id'] == action['sample_id']), None)
    workflow = scope['workflow_sha256'].get(action['media_kind'])
    if (sample is None or sample['sha256'] != action['media_sha256']
            or sample['kind'] != action['media_kind']
            or action['profile_id'] != scope['profile_id']
            or action['model_name'] != scope['model_name']
            or (scope.get('schema_version') == COMFY_CAMPAIGN_H3_SCHEMA
                and action.get('model_sha256') != scope['model_sha256'])
            or action['workflow_sha256'] != workflow
            or action['endpoint'] != scope['endpoint']):
        raise ValueError('WAIT_AUTH: Comfy send does not match its reserved scope')
    return action


def model_action(child_path, *, comfy_action=None):
    """Debit before every inference/preload send, including failures and cancellation."""
    child_path = Path(child_path)
    child = json.loads(child_path.read_text())
    if (child.get('comfy_campaign_scope') is not None or comfy_action is not None) and (
            child_path.is_symlink() or not child_path.is_file()):
        raise ValueError('WAIT_AUTH: child receipt must be a non-linked regular file')
    is_campaign = child.get('comfy_campaign_scope') is not None or comfy_action is not None
    if is_campaign:
        if child.get('budget_ledger') is None:
            raise ValueError('WAIT_AUTH: Comfy campaign receipt does not name its ledger')
        _canonical_campaign_ledger(child['budget_ledger'])
    request=approved(ROOT)
    _,grant_path=program_paths(ROOT)
    if child.get('program') not in (None,grant_path) or child['program_sha256'] != digest(ROOT / grant_path):
        raise ValueError('program changed after child issue')
    if child.get('run_id')=='live-08' and not request.get('global_only'):
        _,binding=extra_full_grant(child['run_id'],child['stage_id'],root=ROOT)
        if binding!=child.get('budget_amendment'):
            raise ValueError('amendment changed after child issue')
    with transaction(child['budget_ledger']) as db:
        row = db.execute('SELECT * FROM children WHERE run=?', (child['run_id'],)).fetchone()
        if (row is None or row['active'] != 1 or row['expires'] <= time.time()
                or row['child_path'] != str(child_path.resolve()) or row['child_hash'] != digest(child_path)
                or row['calls'] >= row['cap']):
            raise ValueError('WAIT_BUDGET: expired, altered or exhausted child')
        scope = json.loads(row['comfy_scope_json']) if row['comfy_scope_json'] else None
        receipt_scope = child.get('comfy_campaign_scope')
        if row['comfy_scope_hash'] != (hashlib.sha256(_dump_json(receipt_scope).encode()).hexdigest()
                                        if isinstance(receipt_scope, dict) else None):
            raise ValueError('WAIT_AUTH: Comfy campaign child scope changed after binding')
        if scope is None and comfy_action is not None:
            raise ValueError('WAIT_AUTH: unscoped child cannot debit Comfy campaign work')
        if scope is not None:
            _validate_campaign_runtime(child, row, scope, comfy_action)
        for item in child['frozen_files']:
            if digest(ROOT / item['path']) != item['sha256']:
                raise ValueError('production source drift before model send')
        for item in child.get('samples', []):
            if digest(ROOT / item['path']) != item['sha256']:
                raise ValueError('sample drift before model send')
        if child.get('execution_bindings_required') and scope is None:
            if not row['bindings_path'] or digest(row['bindings_path']) != row['bindings_hash']:
                raise ValueError('execution bindings absent or changed')
            for item in json.loads(Path(row['bindings_path']).read_text()).values():
                if digest(item['path']) != item['sha256']:
                    raise ValueError('runtime tool identity drift')
        if scope is not None:
            try:
                db.execute('INSERT INTO comfy_campaign_debits(run,sample_id,context_hash,debited) VALUES(?,?,?,?)',
                           (child['run_id'], comfy_action['sample_id'],
                            hashlib.sha256(_dump_json(comfy_action).encode()).hexdigest(), time.time()))
            except sqlite3.IntegrityError as exc:
                raise ValueError('WAIT_BUDGET: Comfy campaign sample was already submitted') from exc
        db.execute('UPDATE children SET calls=calls+1,checkpoint=full WHERE run=?', (child['run_id'],))


def validate_comfy_campaign(child_path, action):
    """Validate a scoped request locally before its first Comfy network call."""
    path = Path(child_path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1024 * 1024:
        raise ValueError('WAIT_AUTH: child receipt must be a bounded regular file')
    child = json.loads(path.read_text(encoding='utf-8'))
    if child.get('comfy_campaign_scope') is None:
        raise ValueError('WAIT_AUTH: child has no Comfy campaign scope')
    if child.get('budget_ledger') is None:
        raise ValueError('WAIT_AUTH: Comfy campaign receipt does not name its ledger')
    _canonical_campaign_ledger(child['budget_ledger'])
    request = approved(ROOT)
    _, grant_path = program_paths(ROOT)
    if (child.get('program') not in (None, grant_path)
            or child.get('program_sha256') != digest(ROOT / grant_path)):
        raise ValueError('WAIT_AUTH: parent program authority changed')
    with transaction(child['budget_ledger']) as db:
        row = db.execute('SELECT * FROM children WHERE run=?', (child.get('run_id'),)).fetchone()
        if (row is None or row['active'] != 1 or row['expires'] <= time.time()
                or row['child_path'] != str(path.resolve()) or row['child_hash'] != digest(path)
                or row['calls'] >= row['cap']):
            raise ValueError('WAIT_BUDGET: expired, altered or exhausted child')
        scope = json.loads(row['comfy_scope_json']) if row['comfy_scope_json'] else None
        if scope is None:
            raise ValueError('WAIT_AUTH: ledger row has no reserved Comfy scope')
        _validate_campaign_runtime(child, row, scope, action)


def comfy_campaign_validate(child_path, action):
    """Public local-only campaign validator; performs no debit or network action."""
    return validate_comfy_campaign(child_path, action)


def comfy_campaign_action(child_path, action):
    """Charge one allowlisted sample immediately before LVW submits it to Comfy."""
    return model_action(child_path, comfy_action=action)


def bind_execution(run, bindings_path, *, ledger=LEDGER, require_comfy_campaign=False,
                   campaign_scope_sha256=None):
    """Seal read-only installed tool discovery before starting any production process."""
    # Legacy callers may use isolated ledgers. Comfy campaign callers must opt in
    # with the digest already sealed into their child receipt, so a wrong ledger or
    # missing scope is rejected before SQLite is opened.
    if require_comfy_campaign:
        _canonical_campaign_ledger(ledger)
        if (not isinstance(campaign_scope_sha256, str)
                or not re.fullmatch(r'[0-9a-f]{64}', campaign_scope_sha256)):
            raise ValueError('WAIT_AUTH: Comfy campaign scope digest required before execution bind')
    bindings = json.loads(Path(bindings_path).read_text())
    for item in bindings.values():
        if digest(item['path']) != item['sha256']:
            raise ValueError('runtime tool identity mismatch before start')
    with transaction(ledger) as db:
        row=db.execute('SELECT * FROM children WHERE run=?',(run,)).fetchone()
        if row is None or row['active'] != 1 or row['calls'] or row['bindings_path']:
            raise ValueError('execution bindings already sealed or child inactive')
        if row['comfy_scope_json']:
            _canonical_campaign_ledger(ledger)
            if (not require_comfy_campaign
                    or row['comfy_scope_hash'] != campaign_scope_sha256):
                raise ValueError('WAIT_AUTH: Comfy campaign execution scope digest mismatch')
            required = json.loads(row['comfy_scope_json'])['runtime_bindings']
            if (not isinstance(bindings, dict)
                    or any(key not in bindings or not isinstance(bindings[key], dict)
                           or bindings[key].get('sha256') != value
                           or not isinstance(bindings[key].get('path'), str)
                           or digest(bindings[key]['path']) != value
                           for key, value in required.items())):
                raise ValueError('WAIT_AUTH: Comfy campaign runtime/model/workflow bindings mismatch')
        elif require_comfy_campaign:
            raise ValueError('WAIT_AUTH: ledger row has no reserved Comfy campaign scope')
        db.execute('UPDATE children SET bindings_path=?,bindings_hash=? WHERE run=?',
                   (str(Path(bindings_path).resolve()),digest(bindings_path),run))


def settle(run, observed_calls, *, ledger=LEDGER):
    """Call only after original owned processes exit and raw evidence is archived.

    Unsettled/crashed children retain their entire reservation; never refund uncertainty.
    """
    with transaction(ledger) as db:
        row = db.execute('SELECT * FROM children WHERE run=?', (run,)).fetchone()
        if row is None or row['active'] != 1 or type(observed_calls) is not int or observed_calls != row['calls']:
            raise ValueError('unproved terminal or model action count mismatch')
        if row['download_cap'] and row['download_started']:
            raise ValueError('WAIT_BUDGET: downloaded bytes must be reconciled before settling')
        elapsed = math.ceil(time.time() - row['issued'])
        if elapsed > row['seconds']:
            raise ValueError('WAIT_BUDGET: wall allowance exceeded; retain reservation')
        db.execute('UPDATE children SET active=0,elapsed=? WHERE run=?', (elapsed, run))
        return {'run_id': run, 'actual_model_actions': row['calls'],
                'effective_full_checkpoint': bool(row['checkpoint']),
                'zero_model_startup': not row['cpu'] and row['calls'] == 0,
                'elapsed_seconds': elapsed, 'program_still_active': True}


def begin_build_download(child_path, *, ledger=LEDGER):
    """Atomically consume a child-bound build-download start before network I/O."""
    path = Path(child_path)
    info = path.lstat()
    if path.is_symlink() or not path.is_file() or info.st_size > 1024 * 1024:
        raise ValueError('WAIT_AUTH: child receipt must be a bounded regular file')
    child = json.loads(path.read_text())
    request = approved(ROOT)
    if (child.get('program') != COMPLETE_APPROVAL
            or child.get('program_sha256') != digest(ROOT / COMPLETE_APPROVAL)
            or child.get('authorization_id') != 'AUTH-PROGRAM-V1-COMPLETE-03'
            or child.get('budget_ledger') != str(Path(ledger).resolve())
            or not request.get('global_only')):
        raise ValueError('WAIT_AUTH: build-only child binding absent')
    scope = child.get('download_scope')
    budget = child.get('budget', {})
    if (not isinstance(scope, dict) or budget.get('downloads') != 1
            or type(budget.get('download_bytes')) is not int):
        raise ValueError('WAIT_AUTH: child lacks an exact download scope')
    _download_scope(scope, budget['download_bytes'])
    with transaction(ledger) as db:
        row = db.execute('SELECT * FROM children WHERE run=?', (child.get('run_id'),)).fetchone()
        if (row is None or row['active'] != 1 or row['expires'] <= time.time()
                or row['child_path'] != str(path.resolve()) or row['child_hash'] != digest(path)
                or row['download_cap'] != budget['download_bytes'] or row['download_started']
                or row['download_scope_hash'] != hashlib.sha256(_dump_json(scope).encode()).hexdigest()):
            raise ValueError('WAIT_BUDGET: expired, altered or mismatched download child')
        db.execute('UPDATE children SET download_started=1 WHERE run=?', (child['run_id'],))
    return dict(run_id=child['run_id'], url=scope['url'], artifact_sha256=scope['artifact_sha256'],
                max_bytes=scope['max_bytes'], purpose=scope['purpose'])


def settle_build_download(run, observed_bytes, observed_sha256, *, ledger=LEDGER):
    """Settle one completed download; unknown transfer state must retain its reservation."""
    if (type(observed_bytes) is not int or observed_bytes < 0
            or not isinstance(observed_sha256, str)
            or not re.fullmatch(r'[0-9a-f]{64}', observed_sha256)):
        raise ValueError('WAIT_BUDGET: exact transfer byte count and artifact digest required')
    with transaction(ledger) as db:
        row = db.execute('SELECT * FROM children WHERE run=?', (run,)).fetchone()
        if (row is None or row['active'] != 1 or not row['download_cap']
                or not row['download_started'] or observed_bytes > row['download_cap']):
            raise ValueError('WAIT_BUDGET: download is unreserved, inactive, unstarted or over budget')
        db.execute('UPDATE children SET download_actual=?,download_sha256=?,download_started=0 WHERE run=?',
                   (observed_bytes, observed_sha256, run))
        return dict(run_id=run, observed_download_bytes=observed_bytes,
                    observed_sha256=observed_sha256,
                    expected_sha256=row['download_expected_sha256'],
                    matches_expected_sha256=(observed_sha256 == row['download_expected_sha256']),
                    reserved_download_bytes=row['download_cap'], settled=True)


def close_retaining_reservation(run, *, ledger=LEDGER):
    """Terminal always disables sends; unknown cleanup keeps reserved capacity charged."""
    with transaction(ledger) as db:
        db.execute('UPDATE children SET active=2 WHERE run=? AND active=1', (run,))
