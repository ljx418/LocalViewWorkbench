"""A13 Scheme A: one thin, offline-verifiable campaign coordinator.

ADR-31 (``docs/adr/ADR-31-A13-THIN-CAMPAIGN-COORDINATOR.md``, route decided
2026-12-08) routes A13 to the *existing* LVW public production chain and
forbids a second Comfy connector, a second budget authority or ledger, a
generic harness and a new product state machine.

This module is the only new A13 source file.  It:

* admits only a literal loopback LVW endpoint and refuses every other host;
* consumes only the fixed sample manifest of exactly one frozen lane (Q01
  12 images + 6 videos, or S3-Q16 10 images + 6 videos) and verifies the exact
  bytes of every sample before it is used;
* drives the production chain ``POST /api/v1/media`` ->
  ``POST /api/v1/engine-previews`` -> ``GET /api/v1/engine-previews/{id}`` and
  reads nothing else from the service;
* never speaks to ComfyUI: no ``/prompt``, ``/history``, ``/queue``,
  ``/interrupt``, ``/free``, and no shared service lifecycle control
  (start/stop/restart/unload/free) belongs here;
* deletes nothing.  The uploaded media is kept by the existing ``MediaStore``
  owner; only the preview owner may clean its own preview-owned temporaries
  and this coordinator only records the reported cleanup state;
* refuses BUSY (before the submit and after the accepted submit), an unknown
  or missing state, a preview id that does not match the id LVW returned, a
  result that does not belong to that id, a late result after a timeout or a
  cancellation, and a child receipt that is expired, hash inconsistent or of
  the wrong scope;
* refuses a sample that the production media owner would refuse anyway, using
  the ceiling that owner declares (Q01 ``I07`` is 26,545,853 bytes and the
  image ceiling is 20 MiB), and never submits such a row again.

The budget authority is the **existing** one.  ``tools/local_program_authority.py``
already carries the versioned ``lvw.comfy-campaign-scope/1`` contract:
``reserve(..., comfy_campaign_scope=...)``,
``bind(..., require_comfy_campaign=...)``,
``bind_execution(..., require_comfy_campaign=...,
campaign_scope_sha256=...)`` and the ``comfy_campaign_action``/
``validate_comfy_campaign`` pair.  ``campaign_authority_contract()`` detects
exactly those symbols and signatures, and
``campaign_production_contract()`` verifies that the production owner really
imports the campaign validator/debit, validates before the send path and
debits immediately before ``ComfyClient.submit``.  The former detector
searched the Ollama-only ``program_budget.py SCOPES``/``model_action``
wiring, which this candidate does not own; it reported false missing-contract
failures and is gone.

The offline issuer composes that one authority and nothing else: no second
authority, no second ledger, no budget shim, no execution system.  It issues
nothing in this candidate.  It refuses a missing, malformed, cross-lane,
mismatched or over-cap input before any ``reserve``/``bind`` call, and then
composes ``reserve`` -> ``bind(require_comfy_campaign=True)`` ->
``bind_execution(require_comfy_campaign=True, campaign_scope_sha256=...)``.

Nothing here starts a service, a model or a Comfy run.  Under the current
coordinate the campaign path refuses at the coordinate gate, before any
transport is built and before any budget is reserved or debited.
"""
from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

# --- fixed product identity -------------------------------------------------
# The production owner of the preview chain keeps these; the coordinator only
# compares them and never defines a new model, workflow or profile.
PROFILE_ID = 'comfy-minimax-h3-32b-v1'
MODEL_FILE_NAME = 'qwen3vl_32b_heretic_minimax_h3_nvfp4.safetensors'
EXPECTED_MODEL_SHA256 = 'a166c7bbbe66a22065159e478335fee4a633c4a3e3bb34c8e8ac4cc91bf4996f'
EXPECTED_WORKFLOW_SHA256 = {
    'image': '9e0c435194d0a049a19912b0a81ccc5a140fc6e2e597693fce31f2a1493fb5d6',
    'video': 'a1b97c1f59e6ab48e267273d8dcb3f371479b2a5716bafe65d7c5d26019a44e0',
}

STAGE_ID = 'V0-S3'
# Q01 is the unfinished R0 predecessor campaign.  S3-Q16 remains gated by
# the V0-S3 product Gate0.  This mapping binds the existing fixed lanes to
# their already-approved stage scopes; it does not add a sample or alter a
# denominator.
LANE_STAGE_IDS = {'Q01': 'R0', 'S3-Q16': STAGE_ID}
MANIFEST_SCHEMA = 'lvw.a13-campaign-manifest/3'
RECEIPT_SCHEMA = 'lvw.a13-campaign-receipt/2'
# Provisional shape of the campaign child receipt.  No issuer for it exists in
# this candidate: the existing authority cannot issue one without changing its
# own contract.  The shape exists so that a receipt of another scope, another
# lane, another candidate, another ledger or an expired one can be refused.
CHILD_SCHEMA = 'lvw.a13-campaign-child-receipt/2'
CHILD_SCOPE = 'A13_COMFY_CAMPAIGN_V0_S3'
PRODUCT_ROOT_MARKERS = ('tools/local_program_authority.py',
                        'plans/execution-control.json')
MAX_JSON_BYTES = 1 << 20
_SHA256_RE = re.compile(r'[0-9a-f]{64}')
_RUN_ID_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,79}')
_LOOPBACK_HOSTS = ('127.0.0.1', '::1')
_CHILD_MAX_SECONDS = 21600
MAX_CONSECUTIVE_PREVIEW_READ_ERRORS = 3

# --- the two separately authorized quality lanes ----------------------------
# Q01 and S3-Q16 stay separate campaigns with separate denominators, separate
# scores and separate conclusions.  A receipt carries exactly one lane.
LANES = {
    'Q01': {
        'name': 'Q01',
        'shape': 'q01',
        'rows': 18,
        'images': 12,
        'videos': 6,
        'sample_ids': ('I01', 'I02', 'I03', 'I04', 'I05R', 'I06', 'I07', 'I08',
                       'I10', 'I10C', 'I11', 'I12',
                       'V01', 'V02', 'V03', 'V04', 'V05', 'V06'),
        'frozen_set_path': ('reports/r0-route-reconciliation-01/'
                            'q01-execution-12-correction-06/reference-snapshots/'
                            'q01-frozen-sample-set-04.json'),
        'frozen_set_sha256': ('f5206fee51124e4646296ff908d71da46f97458bf7972ca8b9'
                              '7603e878ad6c3f'),
        'minimum_usable_images': 10,
        'minimum_usable_videos': 5,
        'critical_hallucinations_max': 0,
    },
    'S3-Q16': {
        'name': 'S3-Q16',
        'shape': 'q16',
        'rows': 16,
        'images': 10,
        'videos': 6,
        'sample_ids': ('C01', 'C03', 'C04', 'C07', 'C10', 'C12', 'C13', 'C14',
                       'C15', 'C18', 'C23', 'C31', 'C22', 'C24', 'C30', 'C32'),
        'frozen_set_path': 'reports/v0-s3/preparation-05/quality-set.frozen.json',
        'frozen_set_sha256': ('c2c49ef68249348975723de2492455c2c071c6c9535d0a2900'
                              'a3e71eede01884'),
        'minimum_usable_images': 8,
        'minimum_usable_videos': 5,
        'critical_hallucinations_max': 0,
    },
}

# --- the Comfy campaign contract of the one existing authority --------------
# The A13 campaign finances itself with the scope contract that
# ``tools/local_program_authority.py`` already owns.  This candidate creates no
# second authority and no second ledger; it only detects the existing contract
# exactly and composes it.
CAMPAIGN_SCOPE_SCHEMA = 'lvw.comfy-campaign-scope/2'
CAMPAIGN_CONTRACT_SCHEMA = 'lvw.a13-comfy-campaign-contract/2'
ISSUANCE_SCHEMA = 'lvw.a13-comfy-campaign-issuance/2'
ISSUANCE_PLAN_SCHEMA = 'lvw.a13-comfy-campaign-issuance-plan/2'
# The exact key set the authority's own ``_comfy_campaign_scope`` requires.
CAMPAIGN_SCOPE_KEYS = frozenset({
    'schema_version', 'campaign_id', 'stage_id', 'candidate_sha',
    'frozen_file_manifest_sha256', 'sample_manifest_sha256', 'samples',
    'profile_id', 'model_name', 'model_sha256', 'workflow_sha256',
    'endpoint', 'runtime_bindings', 'cleanup_owner', 'action_cap'})
# The keyword arguments the three authority entry points must accept.
AUTHORITY_KEYWORD_REQUIREMENTS = {
    'reserve': ('comfy_campaign_scope',),
    'bind': ('require_comfy_campaign',),
    'bind_execution': ('require_comfy_campaign', 'campaign_scope_sha256')}
# The production owner files that must carry the campaign path.
PRODUCTION_OWNER_SOURCES = ('lvw/backend/app/main.py',
                            'lvw/backend/app/engine_preview.py')
# The two fixed workflow assets the production owner itself digests.
CAMPAIGN_WORKFLOW_ASSETS = {'image': 'lvw/backend/app/workflows/image.json',
                            'video': 'lvw/backend/app/workflows/video.json'}
# The runtime binding keys the authority's ``bind_execution`` compares.
CAMPAIGN_RUNTIME_BINDING_KEYS = ('model', 'workflow_image', 'workflow_video')
# The child ceiling of the authority's own sample scope.
CAMPAIGN_SAMPLE_CEILING = 128
# The exact key set one explicit issuance input must carry.  Nothing else is
# accepted and nothing is defaulted.
ISSUANCE_INPUT_KEYS = frozenset({
    'schema', 'lane', 'campaign_id', 'run_id', 'stage_id', 'candidate_sha',
    'endpoint', 'model', 'workflows', 'samples', 'frozen_files',
    'runtime_bindings', 'cleanup_owner', 'duration_seconds', 'budget',
    'bindings_path'})
# The bound canonical identity of the two production owner sources of the
# correction-04 candidate.  A drift is reported, never silently accepted.
BOUND_PRODUCTION_SOURCE_SHA256 = {
    'lvw/backend/app/main.py':
        '9ef7d09059e7aea1eecb86237ebc6124167f5b22f3a55d6fec9567b9c621a40f',
    'lvw/backend/app/engine_preview.py':
        '616156bbf639524aeed4cbc71a5c08d45e5a951b6e56d1a026ec2a0d1c5761f3'}

# The verdict codes of one campaign row.  Only SUCCEEDED may ever be counted
# as a completed row; every other code keeps the row out of the numerator as a
# failure and never turns into a pass.
VERDICT_SUCCEEDED = 'SUCCEEDED'
VERDICT_PENDING = 'PENDING'
VERDICT_BUSY = 'BUSY'
VERDICT_FAILED = 'FAILED'
VERDICT_CANCELLED = 'CANCELLED'
VERDICT_TIMEOUT = 'TIMEOUT'
VERDICT_LATE_RESULT = 'LATE_RESULT'
VERDICT_RESULT_ABSENT = 'RESULT_ABSENT'
VERDICT_ID_MISMATCH = 'PREVIEW_ID_MISMATCH'
VERDICT_SOURCE_MISMATCH = 'RESULT_SOURCE_MISMATCH'
VERDICT_STATE_UNKNOWN = 'STATE_UNKNOWN'
VERDICT_STATE_INCONSISTENT = 'STATE_INCONSISTENT'
VERDICT_MEDIA_LIMIT = 'MEDIA_LIMIT_EXCEEDED'
VERDICT_MEDIA_HASH_MISMATCH = 'MEDIA_HASH_MISMATCH'
# A row that a *previous* child left terminally ambiguous.  The manifest must
# name it explicitly, with the reason and the evidence of that terminal state.
# It is never uploaded, never submitted and never produces a model action; it
# stays a fixed-denominator row that is not a pass.
VERDICT_NOT_REPLAYED = 'NOT_REPLAYED'
NO_REPLAY_REASON_CODES = frozenset({'PRIOR_TERMINAL_AMBIGUOUS'})
NO_REPLAY_ROW_KEYS = frozenset({'sample_id', 'reason_code', 'evidence_path',
                                'evidence_sha256'})
TERMINAL_VERDICTS = (VERDICT_SUCCEEDED, VERDICT_FAILED, VERDICT_CANCELLED)

# The fields that make up the identity of one preview row.
RECORD_IDENTITY_FIELDS = ('id', 'media_id', 'media_sha256', 'input_copy_sha256',
                           'profile_id', 'model', 'model_sha256', 'workflow', 'workflow_sha256',
                           'prompt_id')
RECORD_STATE_FIELDS = ('phase', 'execution_state', 'submission_state',
                       'output_state', 'cleanup_state')
RECORD_RESULT_FIELDS = ('raw', 'shots', 'keyframes', 'error', 'warnings')
RECORD_RESULT_FIELDS += ('timings_ms',)

# The service error codes that mean "busy" and must never be resubmitted.
BUSY_SERVICE_CODES = ('RESOURCE_BUSY',)
# The service error codes that mean "this upload is larger than the owner
# accepts"; the row stays in the fixed denominator as a failure.
LIMIT_SERVICE_CODES = ('MEDIA_LIMIT_EXCEEDED',)


class A13Stop(Exception):
    """Fail-closed stop.  A refused step is never retried inside one candidate."""

    def __init__(self, code, detail=''):
        super().__init__(f'{code}: {detail}' if detail else code)
        self.code = code
        self.detail = detail


class LvwError(A13Stop):
    """A refusal that the LVW service itself reported."""

    def __init__(self, code, detail='', status=None, service_code=None):
        super().__init__(code, detail)
        self.status = status
        self.service_code = service_code


# --- primitives -------------------------------------------------------------
def canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False)


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path) -> str:
    path = Path(path)
    if not path.is_file():
        raise A13Stop('FILE_ABSENT', str(path))
    # Comfy model weights are multi-gigabyte files.  Keep fingerprinting
    # bounded-memory so runtime binding cannot OOM by reading a weight into
    # one Python bytes object.
    digest = hashlib.sha256()
    with path.open('rb') as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_json(value) -> str:
    return sha256_bytes(canonical_json(value).encode('utf-8'))


def _strict_pairs(items):
    value = {}
    for key, item in items:
        if key in value:
            raise ValueError('duplicate JSON key')
        value[key] = item
    return value


def _refuse_constant(value):
    raise ValueError(f'nonfinite JSON constant {value}')


def read_json(path):
    """Read one JSON document; duplicate keys and non-finite numbers are refused."""
    path = Path(path)
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise A13Stop('JSON_ABSENT', str(path)) from error
    if len(raw) > MAX_JSON_BYTES:
        raise A13Stop('JSON_TOO_LARGE', str(path))
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=_strict_pairs,
                          parse_constant=_refuse_constant)
    except (UnicodeError, ValueError) as error:
        raise A13Stop('JSON_INVALID', str(path)) from error


def write_json_once(path, payload) -> dict:
    """Durably create one artifact; a second writer fails closed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (canonical_json(payload) + '\n').encode('utf-8')
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, 'O_NOFOLLOW'):
        flags |= os.O_NOFOLLOW
    try:
        handle = os.open(path, flags, 0o600)
    except FileExistsError:
        raise A13Stop('ARTIFACT_ALREADY_EXISTS', str(path)) from None
    with os.fdopen(handle, 'wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    return {'path': str(path), 'sha256': sha256_bytes(data)}


def resolve_product_root(start=None) -> Path:
    """Resolve the product root by marker files, never by depth."""
    current = Path(start) if start is not None else Path(__file__)
    current = current.resolve()
    if current.is_file():
        current = current.parent
    for candidate in (current, *current.parents):
        if all((candidate / marker).is_file() for marker in PRODUCT_ROOT_MARKERS):
            if candidate.name == 'reports':
                raise A13Stop('PRODUCT_ROOT_IS_REPORTS', str(candidate))
            return candidate
    raise A13Stop('PRODUCT_ROOT_NOT_FOUND', str(current))


def validate_sha256(value, label) -> str:
    if not isinstance(value, str) or not _SHA256_RE.fullmatch(value):
        raise A13Stop('SHA256_INVALID', f'{label}={value!r}')
    return value


def validate_run_id(run_id) -> str:
    if not isinstance(run_id, str) or not _RUN_ID_RE.fullmatch(run_id):
        raise A13Stop('RUN_ID_INVALID', repr(run_id))
    return run_id


# --- endpoint admission -----------------------------------------------------
def require_loopback_endpoint(endpoint) -> str:
    """Only a literal loopback LVW endpoint is usable.

    ``localhost`` is refused on purpose: the LVW origin guard accepts only a
    literal ``127.0.0.1``/``::1`` Host, so a name would be refused by the
    product itself.
    """
    if not isinstance(endpoint, str) or not endpoint.strip():
        raise A13Stop('ENDPOINT_ABSENT', repr(endpoint))
    try:
        parsed = urllib.parse.urlsplit(endpoint.strip())
    except ValueError as error:
        raise A13Stop('ENDPOINT_INVALID', repr(endpoint)) from error
    if parsed.scheme != 'http':
        raise A13Stop('ENDPOINT_SCHEME_REFUSED', str(parsed.scheme))
    if parsed.username or parsed.password or '@' in parsed.netloc:
        raise A13Stop('ENDPOINT_USERINFO_REFUSED')
    if parsed.path not in ('', '/') or parsed.query or parsed.fragment:
        raise A13Stop('ENDPOINT_PATH_REFUSED', str(parsed.path))
    try:
        host = parsed.hostname
        port = parsed.port
    except ValueError as error:
        raise A13Stop('ENDPOINT_INVALID', repr(endpoint)) from error
    if host is None:
        raise A13Stop('ENDPOINT_HOST_ABSENT', repr(endpoint))
    host = host.lower()
    if host not in _LOOPBACK_HOSTS:
        raise A13Stop('ENDPOINT_NOT_LOOPBACK', host)
    if port is None:
        raise A13Stop('ENDPOINT_PORT_ABSENT', host)
    return f'http://{host}:{port}'


# --- the byte ceilings the production media owner declares --------------------
def owner_byte_ceilings(root=None) -> dict:
    """The upload ceilings of the production media owner, read from its source.

    The coordinator never invents a size limit: it reads the constants of
    ``lvw/backend/app/media.py`` so that a row the owner would refuse is
    refused here too, before any byte is uploaded.  A ceiling that cannot be
    read is a refusal, not a guess.
    """
    base = Path(root).resolve() if root is not None else resolve_product_root()
    path = base / 'lvw/backend/app/media.py'
    if not path.is_file():
        return None
    source = path.read_text(encoding='utf-8')
    image = re.search(r'^MAX_BYTES\s*=\s*(\d+)\s*\*\s*(\d+)\s*\*\s*(\d+)\s*$',
                      source, re.MULTILINE)
    video = re.search(r'total\s*>\s*(\d+)\s*\*\s*(\d+)\s*\*\s*(\d+)', source)
    if not image or not video:
        raise A13Stop('MEDIA_CEILING_UNDECLARED', str(path))
    return {'images': int(image.group(1)) * int(image.group(2))
            * int(image.group(3)),
            'videos': int(video.group(1)) * int(video.group(2))
            * int(video.group(3)),
            'media_owner_path': str(path),
            'media_owner_sha256': sha256_file(path)}


_CEILING_BY_KIND = {'image': 'images', 'video': 'videos'}


def ceiling_for_kind(kind, ceilings):
    """The upload ceiling the media owner declares for one media kind."""
    if not ceilings:
        return None
    key = _CEILING_BY_KIND.get(kind)
    if key is None:
        return None
    return ceilings.get(key)


def exceeds_ceiling(kind, size, ceilings) -> bool:
    """True when the production media owner would refuse this upload."""
    if not isinstance(size, int):
        return False
    ceiling = ceiling_for_kind(kind, ceilings)
    if ceiling is None:
        return False
    return size > ceiling


# --- the fixed lanes --------------------------------------------------------
def lane_spec(lane_name, lanes=None) -> dict:
    table = LANES if lanes is None else lanes
    lane = table.get(lane_name)
    if lane is None:
        raise A13Stop('LANE_UNKNOWN', str(lane_name))
    return lane


def stage_for_lane(lane_name: str) -> str:
    """The pre-existing formal stage owner of a fixed campaign lane."""
    return LANE_STAGE_IDS.get(lane_name, STAGE_ID)


def assert_lanes_separate(lanes=None) -> dict:
    """The two denominators stay separate and are never merged."""
    table = LANES if lanes is None else lanes
    for name, lane in table.items():
        if len(set(lane['sample_ids'])) != lane['rows']:
            raise A13Stop('LANE_DENOMINATOR_ALTERED',
                          f'{name}: {len(set(lane["sample_ids"]))} ids for '
                          f'{lane["rows"]} rows')
    names = sorted(table)
    pairwise = {}
    for index, left in enumerate(names):
        for right in names[index + 1:]:
            shared = (set(table[left]['sample_ids'])
                      & set(table[right]['sample_ids']))
            if shared:
                raise A13Stop('LANES_OVERLAP',
                              f'{left}/{right}:' + ','.join(sorted(shared)))
            pairwise[f'{left}|{right}'] = 0
    return {'lanes': names, 'sample_intersection': 0, 'pairwise': pairwise,
            'q01_rows': table['Q01']['rows'] if 'Q01' in table else None,
            's3_q16_rows': table['S3-Q16']['rows'] if 'S3-Q16' in table else None,
            'shared': 'service lifecycle only; never the denominator, the '
                      'score or the conclusion'}


def read_frozen_set(lane_name, root=None, lanes=None) -> dict:
    """Read the frozen lane contract and refuse any drift of its bytes."""
    lane = lane_spec(lane_name, lanes)
    base = Path(root) if root is not None else resolve_product_root()
    path = base / lane['frozen_set_path']
    if not path.is_file():
        raise A13Stop('FROZEN_SET_ABSENT', lane['frozen_set_path'])
    actual = sha256_file(path)
    if actual != lane['frozen_set_sha256']:
        raise A13Stop('FROZEN_SET_DRIFT', actual)
    return read_json(path)


def frozen_set_rows(lane_name, document, lanes=None) -> dict:
    """The frozen sample identities of one lane, keyed by sample id."""
    lane = lane_spec(lane_name, lanes)
    shape = lane.get('shape', 'q01')
    rows = {}
    if shape == 'q01':
        for kind, group in (('image', document.get('images') or []),
                            ('video', document.get('videos') or [])):
            for row in group:
                rows[row.get('sample_id')] = {'sha256': row.get('sha256'),
                                             'bytes': row.get('bytes'),
                                             'kind': kind}
    else:
        for row in document.get('samples') or []:
            facts = row.get('probe_facts_from_container') or {}
            rows[row.get('asset_id')] = {'sha256': row.get('source_sha256'),
                                         'bytes': facts.get('bytes'),
                                         'kind': row.get('media_kind')}
    if set(rows) != set(lane['sample_ids']):
        raise A13Stop('FROZEN_SET_ROW_SET_MISMATCH', lane['name'])
    if len(rows) != lane['rows']:
        raise A13Stop('FROZEN_SET_ROW_COUNT_MISMATCH', lane['name'])
    return rows


def oversize_rows(lane_name, root=None, lanes=None) -> list:
    """The frozen rows the production media owner would refuse.

    This is the Q01 ``I07`` case: 26,545,853 bytes against the 20 MiB image
    ceiling.  The row stays in the fixed denominator as a failure; it is
    never uploaded and never submitted again.
    """
    lane = lane_spec(lane_name, lanes)
    document = read_frozen_set(lane_name, root, lanes)
    rows = frozen_set_rows(lane_name, document, lanes)
    ceilings = owner_byte_ceilings(root)
    refused = []
    for sample_id, item in rows.items():
        if exceeds_ceiling(item['kind'], item['bytes'], ceilings):
            refused.append({'sample_id': sample_id, 'kind': item['kind'],
                            'bytes': item['bytes'],
                            'ceiling_bytes': ceiling_for_kind(item['kind'],
                                                             ceilings),
                            'refusal': VERDICT_MEDIA_LIMIT})
    return refused


# --- the fixed campaign manifest --------------------------------------------
def verify_manifest(manifest_path, *, root=None, lanes=None, ceilings=None) -> dict:
    """Verify the campaign manifest and every sample byte it names.

    Only the frozen manifest of exactly one lane is accepted.  A row that is
    not in the frozen set, a row whose digest differs from the frozen set and a
    file whose bytes differ from that digest are all refused.
    """
    base = Path(root).resolve() if root is not None else resolve_product_root()
    document = read_json(manifest_path)
    if not isinstance(document, dict):
        raise A13Stop('MANIFEST_INVALID', str(manifest_path))
    if document.get('schema') != MANIFEST_SCHEMA:
        raise A13Stop('MANIFEST_SCHEMA_MISMATCH', str(document.get('schema')))
    lane_name = document.get('lane')
    lane = lane_spec(lane_name, lanes)
    separation = assert_lanes_separate(lanes)
    if document.get('profile_id') != PROFILE_ID:
        raise A13Stop('MANIFEST_PROFILE_MISMATCH', str(document.get('profile_id')))
    frozen = document.get('frozen_set')
    if not isinstance(frozen, dict):
        raise A13Stop('MANIFEST_FROZEN_SET_ABSENT')
    if frozen.get('path') != lane['frozen_set_path']:
        raise A13Stop('MANIFEST_FROZEN_SET_PATH_MISMATCH', str(frozen.get('path')))
    validate_sha256(frozen.get('sha256'), 'frozen_set_sha256')
    if frozen['sha256'] != lane['frozen_set_sha256']:
        raise A13Stop('MANIFEST_FROZEN_SET_DIGEST_MISMATCH', frozen['sha256'])
    frozen_rows = frozen_set_rows(lane_name, read_frozen_set(lane_name, base,
                                                             lanes), lanes)
    # -- the rows that must not be replayed ---------------------------------
    # A previous child may have left a row terminally ambiguous: the service
    # accepted the preview but the campaign never learned its identity.  The
    # manifest names such a row explicitly, with the reason and the evidence
    # of that terminal state.  The row keeps its place in the fixed
    # denominator and stays not a pass; it is never uploaded and never
    # submitted again.
    no_replay_entries = document.get('no_replay_rows')
    if not isinstance(no_replay_entries, list):
        raise A13Stop('MANIFEST_NO_REPLAY_ROWS_ABSENT', repr(no_replay_entries))
    no_replay = {}
    for entry in no_replay_entries:
        if not isinstance(entry, dict) or set(entry) != set(NO_REPLAY_ROW_KEYS):
            raise A13Stop('MANIFEST_NO_REPLAY_ROW_INVALID', repr(entry))
        sample_id = entry.get('sample_id')
        if not isinstance(sample_id, str) or sample_id not in frozen_rows:
            raise A13Stop('MANIFEST_NO_REPLAY_ROW_NOT_IN_FROZEN_SET',
                          repr(sample_id))
        if sample_id in no_replay:
            raise A13Stop('MANIFEST_NO_REPLAY_ROW_DUPLICATE', sample_id)
        if entry.get('reason_code') not in NO_REPLAY_REASON_CODES:
            raise A13Stop('MANIFEST_NO_REPLAY_REASON_INVALID',
                          repr(entry.get('reason_code')))
        digest = validate_sha256(entry.get('evidence_sha256'),
                                 f'no_replay_evidence:{sample_id}')
        relative, target = _relative_target(
            base, entry.get('evidence_path'), 'MANIFEST_NO_REPLAY_EVIDENCE')
        actual = sha256_file(target)
        if actual != digest:
            raise A13Stop('MANIFEST_NO_REPLAY_EVIDENCE_DRIFT',
                          f'{sample_id}: actual={actual} declared={digest}')
        try:
            evidence_text = target.read_text(encoding='utf-8')
        except (UnicodeError, OSError):
            raise A13Stop('MANIFEST_NO_REPLAY_EVIDENCE_UNREADABLE', sample_id)
        if sample_id not in evidence_text:
            raise A13Stop('MANIFEST_NO_REPLAY_EVIDENCE_ROW_ABSENT', sample_id)
        no_replay[sample_id] = {
            'reason_code': entry['reason_code'],
            'evidence_path': str(relative).replace('\\', '/'),
            'evidence_sha256': digest}
    rows = document.get('rows')
    if not isinstance(rows, list) or not rows:
        raise A13Stop('MANIFEST_ROWS_ABSENT')
    if ceilings is None:
        ceilings = owner_byte_ceilings(base)
    seen = set()
    verified = []
    for row in rows:
        if not isinstance(row, dict):
            raise A13Stop('MANIFEST_ROW_INVALID')
        sample_id = row.get('sample_id')
        if not isinstance(sample_id, str) or sample_id not in frozen_rows:
            raise A13Stop('MANIFEST_ROW_NOT_IN_FROZEN_SET', str(sample_id))
        if sample_id in seen:
            raise A13Stop('MANIFEST_ROW_DUPLICATE', sample_id)
        seen.add(sample_id)
        digest = validate_sha256(row.get('sha256'), f'sample:{sample_id}')
        if digest != frozen_rows[sample_id]['sha256']:
            raise A13Stop('MANIFEST_ROW_DIGEST_MISMATCH', sample_id)
        relative = row.get('path')
        if not isinstance(relative, str) or not relative:
            raise A13Stop('MANIFEST_ROW_PATH_MISSING', sample_id)
        rel = Path(relative)
        if rel.is_absolute() or '..' in rel.parts:
            raise A13Stop('MANIFEST_ROW_PATH_INVALID', sample_id)
        cursor = base
        for part in rel.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                raise A13Stop('MANIFEST_ROW_PATH_LINKED', sample_id)
        target = (base / rel).resolve()
        if base not in target.parents:
            raise A13Stop('MANIFEST_ROW_PATH_ESCAPED', sample_id)
        if not target.is_file():
            raise A13Stop('MANIFEST_SAMPLE_ABSENT', sample_id)
        actual = sha256_file(target)
        if actual != digest:
            raise A13Stop('MANIFEST_SAMPLE_DRIFT', sample_id)
        size = target.stat().st_size
        frozen_bytes = frozen_rows[sample_id]['bytes']
        if isinstance(frozen_bytes, int) and size != frozen_bytes:
            raise A13Stop('MANIFEST_SAMPLE_SIZE_MISMATCH', sample_id)
        kind = frozen_rows[sample_id]['kind']
        verified.append({'sample_id': sample_id, 'path': str(target),
                         'sha256': actual, 'bytes': size, 'kind': kind,
                         'oversize': exceeds_ceiling(kind, size, ceilings),
                         'ceiling_bytes': ceiling_for_kind(kind, ceilings)})
    if seen != set(lane['sample_ids']):
        raise A13Stop('MANIFEST_ROW_SET_MISMATCH', lane['name'])
    for item in verified:
        exclusion = no_replay.get(item['sample_id'])
        if exclusion is None:
            item['no_replay'] = False
            continue
        if item['oversize']:
            # A row the media owner refuses anyway needs no replay protection.
            raise A13Stop('MANIFEST_NO_REPLAY_ROW_IS_OVERSIZE',
                          item['sample_id'])
        item['no_replay'] = True
        item['no_replay_reason'] = exclusion['reason_code']
        item['no_replay_evidence'] = exclusion['evidence_path']
        item['no_replay_evidence_sha256'] = exclusion['evidence_sha256']
    order = {sample_id: index for index, sample_id in
             enumerate(lane['sample_ids'])}
    verified.sort(key=lambda item: order[item['sample_id']])
    return {'lane': lane['name'], 'profile_id': PROFILE_ID,
            'rows': verified, 'row_count': len(verified),
            'sample_set_sha256': sha256_json(
                [(item['sample_id'], item['sha256']) for item in verified]),
            'frozen_set_sha256': lane['frozen_set_sha256'],
            'frozen_set_path': lane['frozen_set_path'],
            'minimum_usable_images': lane['minimum_usable_images'],
            'minimum_usable_videos': lane['minimum_usable_videos'],
            'critical_hallucinations_max': lane['critical_hallucinations_max'],
            'media_ceilings': ceilings,
            'oversize_rows': [item['sample_id'] for item in verified
                              if item['oversize']],
            'no_replay_rows': [item['sample_id'] for item in verified
                               if item['no_replay']],
            'lanes': separation}


# --- the LVW client ---------------------------------------------------------
class UrllibTransport:
    """One bounded HTTP exchange with the local LVW service."""

    def __init__(self, base_url, timeout=30.0):
        self.base_url = base_url
        self.timeout = timeout

    def request(self, method, path, *, body=None, headers=None):
        request = urllib.request.Request(self.base_url + path, data=body,
                                         method=method)
        for name, value in (headers or {}).items():
            request.add_header(name, value)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.status, dict(response.headers), response.read()
        except urllib.error.HTTPError as error:
            return error.code, dict(error.headers or {}), error.read()
        except urllib.error.URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise A13Stop('LVW_REQUEST_TIMEOUT',
                              '本机请求超时；使用原请求身份查询，不重新提交') from error
            raise A13Stop('LVW_UNREACHABLE', str(error.reason)) from error
        except TimeoutError as error:
            raise A13Stop('LVW_REQUEST_TIMEOUT',
                          '本机请求超时；使用原请求身份查询，不重新提交') from error


class LvwClient:
    """The public LVW production chain, and nothing else.

    Only the production paths of the chain and the read-only readiness path of
    the same owner are reachable.  No ComfyUI path is reachable from here.
    """

    MEDIA_PATH = '/api/v1/media'
    PREVIEW_PATH = '/api/v1/engine-previews'
    STATUS_PATH = '/api/v1/engine-previews/status'

    def __init__(self, endpoint, *, transport=None, timeout=30.0,
                 submit_recovery_timeout=1800.0, submit_recovery_interval=2.0,
                 clock=time.monotonic, sleep=time.sleep):
        self.endpoint = require_loopback_endpoint(endpoint)
        self._transport = transport
        self._timeout = timeout
        self._submit_recovery_timeout = submit_recovery_timeout
        self._submit_recovery_interval = submit_recovery_interval
        self._clock = clock
        self._sleep = sleep
        self.calls = []

    def _http(self, method, path, *, body=None, headers=None, allowed=()):
        if not any(path == item or path.startswith(item + '/') for item in allowed):
            raise A13Stop('PATH_NOT_ADMITTED', path)
        self.calls.append({'method': method, 'path': path})
        if self._transport is None:
            self._transport = UrllibTransport(self.endpoint, self._timeout)
        status, _response_headers, raw = self._transport.request(
            method, path, body=body, headers=headers)
        try:
            payload = json.loads(raw.decode('utf-8')) if raw else {}
        except (UnicodeError, ValueError):
            payload = {}
        return status, payload

    # -- the production chain ----------------------------------------------
    def upload_media(self, path, *, idempotency_key, filename=None,
                     content_type=None) -> dict:
        """``POST /api/v1/media`` with a stable idempotency key.

        The uploaded media is kept by the ``MediaStore`` owner; this client
        never deletes it.
        """
        payload = Path(path).read_bytes()
        boundary = '----lvwA13' + uuid.uuid4().hex
        name = filename or Path(path).name
        type_value = content_type or 'application/octet-stream'
        body = b''.join([
            ('--' + boundary + '\r\n').encode(),
            (f'Content-Disposition: form-data; name="file"; filename="{name}"\r\n'
             ).encode(),
            (f'Content-Type: {type_value}\r\n\r\n').encode(),
            payload, b'\r\n',
            ('--' + boundary + '--\r\n').encode()])
        headers = {'Content-Type': f'multipart/form-data; boundary={boundary}',
                   'Idempotency-Key': idempotency_key}
        status, document = self._http(
            'POST', self.MEDIA_PATH, body=body, headers=headers,
            allowed=(self.MEDIA_PATH,))
        if status != 201:
            raise _service_refusal(document, status)
        return _require_data(document, self.MEDIA_PATH)

    def submit_preview(self, media_id, *, campaign_sample_id, idempotency_key=None,
                       profile_id=PROFILE_ID) -> dict:
        """Submit once and recover the same request identity after a timeout."""
        if not isinstance(campaign_sample_id, str) or not campaign_sample_id:
            raise A13Stop('CAMPAIGN_SAMPLE_ID_ABSENT', repr(campaign_sample_id))
        if idempotency_key is None:
            idempotency_key = campaign_sample_id
        if not isinstance(idempotency_key, str) or not idempotency_key:
            raise A13Stop('IDEMPOTENCY_KEY_ABSENT', repr(idempotency_key))
        body = canonical_json({'media_id': media_id,
                               'profile_id': profile_id}).encode('utf-8')
        try:
            status, document = self._http(
                'POST', self.PREVIEW_PATH, body=body,
                headers={'Content-Type': 'application/json',
                         'X-LVW-Campaign-Sample-ID': campaign_sample_id,
                         'Idempotency-Key': idempotency_key},
                allowed=(self.PREVIEW_PATH,))
        except A13Stop as error:
            if error.code != 'LVW_REQUEST_TIMEOUT':
                raise
            return self._recover_preview_submission(idempotency_key)
        if status != 202:
            raise _service_refusal(document, status)
        return _require_data(document, self.PREVIEW_PATH)

    def _recover_preview_submission(self, idempotency_key):
        deadline = self._clock() + self._submit_recovery_timeout
        consecutive_read_errors = 0
        while self._clock() < deadline:
            try:
                status, document = self._http(
                    'GET', self.PREVIEW_PATH + '/requests/' +
                    urllib.parse.quote(idempotency_key, safe=''),
                    allowed=(self.PREVIEW_PATH,))
            except A13Stop as error:
                if error.code in {'LVW_REQUEST_TIMEOUT', 'LVW_UNREACHABLE'}:
                    consecutive_read_errors += 1
                    if consecutive_read_errors >= MAX_CONSECUTIVE_PREVIEW_READ_ERRORS:
                        raise A13Stop('SUBMISSION_STATE_UNKNOWN',
                                      f'同一请求状态连续读取失败 {consecutive_read_errors} 次') from error
                    self._sleep(self._submit_recovery_interval)
                    continue
                raise A13Stop('SUBMISSION_STATE_UNKNOWN',
                              f'原请求状态无法读取：{error.code}') from error
            if status == 404:
                # A request can be in transit when the original socket times
                # out. Continue read-only lookup; never POST it a second time.
                self._sleep(self._submit_recovery_interval)
                continue
            if status != 200:
                raise A13Stop('SUBMISSION_STATE_UNKNOWN',
                              f'原请求状态查询返回 HTTP {status}')
            state = _require_data(document,
                                  self.PREVIEW_PATH + '/requests/' +
                                  urllib.parse.quote(idempotency_key, safe=''))
            consecutive_read_errors = 0
            if state.get('request_id') != idempotency_key:
                raise A13Stop('SUBMISSION_IDENTITY_MISMATCH',
                              '状态查询返回了不同请求身份')
            if state.get('state') == 'preparing':
                self._sleep(self._submit_recovery_interval)
                continue
            if state.get('state') == 'accepted':
                preview = state.get('preview')
                if (not isinstance(preview, dict)
                        or preview.get('id') != state.get('preview_id')):
                    raise A13Stop('SUBMISSION_IDENTITY_MISMATCH',
                                  '接受状态中的预览身份不一致')
                return preview
            if state.get('state') == 'failed':
                error = state.get('error') or {}
                raise A13Stop('SUBMISSION_FAILED_RECOVERED',
                              str(error.get('code') or 'unknown'))
            raise A13Stop('SUBMISSION_STATE_UNKNOWN',
                          f'未知请求状态：{state.get("state")!r}')
        raise A13Stop('SUBMISSION_STATE_UNKNOWN',
                      '同一请求身份在恢复期限内未到达可判定状态；不得重发')

    def get_submission_request(self, idempotency_key):
        path = self.PREVIEW_PATH + '/requests/' + urllib.parse.quote(
            idempotency_key, safe='')
        status, document = self._http('GET', path, allowed=(self.PREVIEW_PATH,))
        if status != 200:
            raise A13Stop('SUBMISSION_STATE_UNKNOWN',
                          f'请求身份查询返回 HTTP {status}')
        return _require_data(document, path)

    def get_preview(self, preview_id) -> dict:
        """``GET /api/v1/engine-previews/{id}`` for one id of this campaign."""
        if not isinstance(preview_id, str) or not preview_id:
            raise A13Stop('PREVIEW_ID_INVALID', repr(preview_id))
        path = self.PREVIEW_PATH + '/' + urllib.parse.quote(preview_id, safe='')
        status, document = self._http(
            'GET', path, allowed=(self.PREVIEW_PATH,))
        if status == 404:
            raise A13Stop(VERDICT_RESULT_ABSENT, preview_id)
        if status != 200:
            raise _service_refusal(document, status)
        return _require_data(document, path)

    def status(self) -> dict:
        """The read-only readiness path of the same owner."""
        status, document = self._http(
            'GET', self.STATUS_PATH, allowed=(self.STATUS_PATH,))
        if status != 200:
            raise _service_refusal(document, status)
        return _require_data(document, self.STATUS_PATH)


def _service_refusal(document, status):
    """A refusal the service reported; BUSY keeps its own code."""
    code = _error_code(document)
    text = _error_text(document)
    if code in BUSY_SERVICE_CODES:
        return LvwError(VERDICT_BUSY, text, status, code)
    if code in LIMIT_SERVICE_CODES:
        return LvwError(VERDICT_MEDIA_LIMIT, text, status, code)
    return LvwError('LVW_REFUSED', text, status, code)


def _error_code(document):
    error = document.get('error') if isinstance(document, dict) else None
    return error.get('code') if isinstance(error, dict) else None


def _error_text(document):
    error = document.get('error') if isinstance(document, dict) else None
    if not isinstance(error, dict):
        return ''
    return str(error.get('message') or error.get('code') or '')


def _require_data(document, path):
    if not isinstance(document, dict) or 'data' not in document:
        raise A13Stop('LVW_ENVELOPE_INVALID', path)
    data = document['data']
    if not isinstance(data, dict):
        raise A13Stop('LVW_ENVELOPE_INVALID', path)
    return data


# --- the state of one preview ------------------------------------------------
def classify_preview(record, *, preview_id, media_id) -> dict:
    """Classify one LVW preview record against the id and media of this run.

    Only a terminal state of the service that belongs to this exact id and
    this exact media is ever a success.  A missing field, an unknown state, a
    foreign id or a foreign result is not.  A BUSY is a BUSY, whether it was
    reported before the submit or by the accepted run itself.
    """
    if not isinstance(record, dict):
        raise A13Stop('PREVIEW_RECORD_INVALID', repr(record))
    common = {field: record.get(field) for field in
              RECORD_IDENTITY_FIELDS + RECORD_STATE_FIELDS + RECORD_RESULT_FIELDS}
    error = record.get('error')
    service_code = error.get('code') if isinstance(error, dict) else None
    common['service_error_code'] = service_code
    returned_id = record.get('id')
    if returned_id != preview_id:
        return dict(common, code=VERDICT_ID_MISMATCH, terminal=False,
                    returned_id=returned_id, expected_id=preview_id)
    returned_media = record.get('media_id')
    if returned_media != media_id:
        return dict(common, code=VERDICT_SOURCE_MISMATCH, terminal=False,
                    returned_media_id=returned_media, expected_media_id=media_id)
    phase = record.get('phase')
    execution_state = record.get('execution_state')
    submission_state = record.get('submission_state')
    output_state = record.get('output_state')
    cleanup_state = record.get('cleanup_state')
    prompt_id = record.get('prompt_id')
    if phase is None or execution_state is None or submission_state is None \
            or output_state is None or cleanup_state is None:
        return dict(common, code=VERDICT_STATE_UNKNOWN, terminal=False)
    if service_code in BUSY_SERVICE_CODES:
        # The accepted run itself reports a busy queue.  It is not a success
        # and it is never submitted again.
        return dict(common, code=VERDICT_BUSY, terminal=False)
    if service_code in LIMIT_SERVICE_CODES:
        return dict(common, code=VERDICT_MEDIA_LIMIT, terminal=False)
    # engine_preview records this exact tuple immediately before making its
    # single Comfy POST.  Until the POST response returns, the preview is
    # running but its prompt identity is necessarily unconfirmed.  This is a
    # transient state for the existing preview id, not evidence that the
    # submission is lost; poll the idempotent GET until it becomes terminal or
    # the original row deadline expires.  A transport-ambiguous submission is
    # later recorded as submission_state="unknown" and remains fail-closed.
    pre_response_pending = (
        phase == 'running'
        and execution_state == 'unknown'
        and submission_state == 'identity_unconfirmed'
        and prompt_id is None
        and cleanup_state == 'pending'
        and output_state == 'not_applicable'
    )
    if execution_state == 'unknown' and not pre_response_pending:
        return dict(common, code=VERDICT_STATE_UNKNOWN, terminal=False)
    if submission_state == 'unknown' or (
            submission_state == 'identity_unconfirmed'
            and not pre_response_pending):
        return dict(common, code=VERDICT_STATE_UNKNOWN, terminal=False)
    if phase == 'succeeded':
        if (execution_state == 'terminal' and submission_state == 'identified'
                and cleanup_state == 'released'
                and output_state in {'verified', 'not_applicable', 'absent'}
                and isinstance(prompt_id, str) and prompt_id):
            return dict(common, code=VERDICT_SUCCEEDED, terminal=True)
        return dict(common, code=VERDICT_STATE_INCONSISTENT, terminal=False)
    if phase == 'failed':
        return dict(common, code=VERDICT_FAILED, terminal=True)
    if phase == 'cancelled':
        return dict(common, code=VERDICT_CANCELLED, terminal=True)
    if phase in {'queued', 'running'}:
        return dict(common, code=VERDICT_PENDING, terminal=False)
    return dict(common, code=VERDICT_STATE_UNKNOWN, terminal=False)


def poll_preview(client, *, preview_id, media_id, timeout, interval=2.0,
                 clock=time.monotonic, sleep=time.sleep) -> dict:
    """Read one preview id until the service states a terminal outcome.

    A terminal state that is only observed at or after the deadline is a late
    result and is never a success.  A cancelled run is never a success, not
    even when its late result arrives.
    """
    deadline = clock() + timeout
    consecutive_read_errors = 0
    last_read_error = None
    while True:
        try:
            record = client.get_preview(preview_id)
        except TimeoutError as error:
            # This is an idempotent GET after the single preview submission.
            # A socket read timeout must never escape and discard the row or
            # cause the coordinator to submit the media again. Retry only this
            # read, with a small fixed bound; the original row deadline remains
            # authoritative.
            consecutive_read_errors += 1
            last_read_error = f'{type(error).__name__}: {error}'
            if consecutive_read_errors >= MAX_CONSECUTIVE_PREVIEW_READ_ERRORS:
                return {'code': VERDICT_STATE_UNKNOWN, 'terminal': False,
                        'detail': f'preview GET failed {consecutive_read_errors} '
                                  f'consecutive times; last={last_read_error}'}
            if clock() >= deadline:
                return {'code': VERDICT_TIMEOUT, 'terminal': False,
                        'detail': f'preview GET timed out; last={last_read_error}'}
            sleep(interval)
            if clock() >= deadline:
                return {'code': VERDICT_TIMEOUT, 'terminal': False,
                        'detail': f'preview GET timed out; last={last_read_error}'}
            continue
        except A13Stop as error:
            if error.code == VERDICT_RESULT_ABSENT:
                return {'code': VERDICT_RESULT_ABSENT, 'terminal': True,
                        'detail': error.detail}
            if error.code in {'LVW_UNREACHABLE', 'LVW_REQUEST_TIMEOUT'}:
                consecutive_read_errors += 1
                last_read_error = f'{error.code}: {error.detail}'
                if consecutive_read_errors >= MAX_CONSECUTIVE_PREVIEW_READ_ERRORS:
                    return {'code': VERDICT_STATE_UNKNOWN, 'terminal': False,
                            'detail': f'preview GET failed {consecutive_read_errors} '
                                      f'consecutive times; last={last_read_error}'}
                if clock() >= deadline:
                    return {'code': VERDICT_TIMEOUT, 'terminal': False,
                            'detail': f'preview GET unreachable; last={last_read_error}'}
                sleep(interval)
                if clock() >= deadline:
                    return {'code': VERDICT_TIMEOUT, 'terminal': False,
                            'detail': f'preview GET unreachable; last={last_read_error}'}
                continue
            raise
        consecutive_read_errors = 0
        last_read_error = None
        verdict = classify_preview(record, preview_id=preview_id,
                                   media_id=media_id)
        if verdict['code'] in TERMINAL_VERDICTS:
            if clock() >= deadline:
                verdict['late_of'] = verdict['code']
                verdict['code'] = VERDICT_LATE_RESULT
                verdict['terminal'] = False
            return verdict
        if verdict['code'] != VERDICT_PENDING:
            # A foreign id, a foreign media, an unknown or inconsistent state
            # and a busy queue are definitive refusals: waiting cannot change
            # them, so the row stops here and is never submitted again.
            verdict['terminal'] = False
            return verdict
        if clock() >= deadline:
            verdict['code'] = VERDICT_TIMEOUT
            verdict['terminal'] = False
            return verdict
        sleep(interval)


# --- one campaign row -------------------------------------------------------
def coordinate_row(client, item, *, timeout=900.0, interval=2.0,
                   clock=time.monotonic, sleep=time.sleep) -> dict:
    """Carry one fixed sample through the three production paths.

    The row keeps the identity of every step: the media id and the hash LVW
    reported, the profile, the workflow and its hash, the model, the prompt
    id, the terminal state, the result and the reported cleanup state.  A
    refusal is recorded as a refusal; nothing is submitted twice.
    """
    sample_id = item['sample_id']
    key = f"a13-{item.get('lane', '')}-{sample_id}-{item['sha256'][:16]}"
    row = {'sample_id': sample_id, 'source_sha256': item['sha256'],
           'source_bytes': item.get('bytes'), 'kind': item.get('kind'),
           'idempotency_key': key}
    if item.get('no_replay'):
        # A previous child left this row terminally ambiguous.  The manifest
        # names it, the reason and the evidence of that terminal state.  It is
        # not uploaded, not submitted and produces no model action; it keeps
        # its place in the fixed denominator and stays not a pass.
        row['verdict'] = {'code': VERDICT_NOT_REPLAYED, 'terminal': False,
                          'detail': f"reason={item.get('no_replay_reason')} "
                                    f"evidence={item.get('no_replay_evidence')}"}
        row['campaign_disposition'] = 'FIXED_DENOMINATOR_ROW_NOT_REPLAYED'
        row['no_replay_reason'] = item.get('no_replay_reason')
        row['no_replay_evidence'] = item.get('no_replay_evidence')
        row['no_replay_evidence_sha256'] = item.get('no_replay_evidence_sha256')
        row['executed'] = False
        return row
    if item.get('oversize'):
        # The production media owner would refuse this upload.  The row is
        # refused here, before any byte is sent, and it is never resubmitted.
        row['verdict'] = {'code': VERDICT_MEDIA_LIMIT, 'terminal': False,
                          'detail': f"bytes={item.get('bytes')} "
                                    f"ceiling={item.get('ceiling_bytes')}"}
        # This exact failure is knowable from the frozen manifest before any
        # request is made. Preserve it as a failed denominator row but allow
        # independent later fixed samples to run. Service-side limits and all
        # ambiguous/runtime failures remain campaign-stopping.
        row['campaign_disposition'] = 'EXPECTED_FIXED_DENOMINATOR_REFUSAL'
        return row
    stage = 'upload'
    try:
        upload_started = time.monotonic()
        try:
            media = client.upload_media(item['path'], idempotency_key=key,
                                        filename=f"{sample_id}{Path(item['path']).suffix}")
        finally:
            # The elapsed time of the upload is sealed even when the upload
            # itself failed; a failed row keeps what is actually known.
            row.setdefault('timings_ms', {})['media_upload'] = max(
                0, round((time.monotonic() - upload_started) * 1000))
        row['media_id'] = media.get('id')
        row['media_sha256'] = media.get('sha256')
        row['media_kind'] = media.get('kind')
        row['media_bytes'] = media.get('bytes')
        if not row['media_id']:
            raise A13Stop('MEDIA_ID_ABSENT', sample_id)
        if row['media_sha256'] != item['sha256']:
            # The hash LVW reports for the uploaded media must be the hash of
            # the frozen sample; anything else is a foreign media.
            raise A13Stop(VERDICT_MEDIA_HASH_MISMATCH,
                          f"reported={row['media_sha256']} "
                          f"expected={item['sha256']}")
        stage = 'submit'
        submit_started = time.monotonic()
        try:
            preview = client.submit_preview(row['media_id'],
                                            campaign_sample_id=sample_id,
                                            idempotency_key=key)
        finally:
            # The elapsed time of the submit (including the read-only
            # recovery of the same request identity after a timeout) is
            # sealed even when the submit did not reach an accepted state.
            row.setdefault('timings_ms', {})['submit_and_hash_validation'] = max(
                0, round((time.monotonic() - submit_started) * 1000))
        row['preview_id'] = preview.get('id')
        if not row['preview_id']:
            raise A13Stop('PREVIEW_ID_ABSENT', sample_id)
        row['profile_id'] = preview.get('profile_id')
        row['workflow'] = preview.get('workflow')
        row['workflow_sha256'] = preview.get('workflow_sha256')
        row['model'] = preview.get('model')
        stage = 'poll'
        verdict = poll_preview(client, preview_id=row['preview_id'],
                               media_id=row['media_id'], timeout=timeout,
                               interval=interval, clock=clock, sleep=sleep)
        if (verdict['code'] == VERDICT_SUCCEEDED
                and verdict.get('media_sha256') is not None
                and verdict.get('media_sha256') != row['media_sha256']):
            # The result claims another media hash than the media this row
            # uploaded.  It is not a result of this row.
            verdict = dict(verdict, code=VERDICT_SOURCE_MISMATCH, terminal=False,
                           detail=f"preview_media_sha256="
                                  f"{verdict.get('media_sha256')} "
                                  f"media_sha256={row['media_sha256']}")
        row['verdict'] = verdict
        preview_timings = verdict.get('timings_ms')
        preview_timings = (dict(preview_timings)
                           if isinstance(preview_timings, dict) else {})
        # The timings of the preview itself are a *second* layer of this row.
        # They are merged into the row and never replace the timings this
        # coordinator measured itself.
        row_timings = row.setdefault('timings_ms', {})
        row_timings['preview_terminal_polling'] = preview_timings.get(
            'comfy_queue_inference_result_polling')
        row_timings['preview'] = preview_timings
        row['preview_timings_ms'] = preview_timings
        for field in (RECORD_IDENTITY_FIELDS + RECORD_STATE_FIELDS
                      + RECORD_RESULT_FIELDS + ('prompt_id',)):
            if field in verdict and field not in ('media_sha256', 'timings_ms'):
                row[field] = verdict[field]
        row['preview_media_sha256'] = verdict.get('media_sha256')
    except A13Stop as error:
        row['verdict'] = {'code': error.code, 'terminal': False,
                          'detail': error.detail,
                          'service_error_code': getattr(error, 'service_code', None)}
        row['failed_stage'] = stage
    return row


# --- the budget authority boundary ------------------------------------------
def load_authority(root=None):
    """Load the one existing budget authority from this product root.

    The authority root is never taken from the caller: it is the root of this
    source file, so a caller cannot point the campaign at another approval,
    another ledger or another implementation.
    """
    base = Path(root).resolve() if root is not None else resolve_product_root()
    path = base / 'tools/local_program_authority.py'
    if not path.is_file():
        raise A13Stop('AUTHORITY_TOOL_ABSENT', str(path))
    spec = importlib.util.spec_from_file_location('lvw_a13_local_program_authority',
                                                  path)
    if spec is None or spec.loader is None:
        raise A13Stop('AUTHORITY_TOOL_UNLOADABLE', str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    for operation in ('reserve', 'bind', 'bind_execution', 'model_action',
                      'settle', 'close_retaining_reservation', 'approved',
                      'program_paths', 'digest'):
        if not callable(getattr(module, operation, None)):
            raise A13Stop('AUTHORITY_OPERATION_MISSING', operation)
    if Path(module.ROOT).resolve() != base:
        raise A13Stop('AUTHORITY_ROOT_MISMATCH', str(module.ROOT))
    return module


def load_weight_capability(root=None):
    """Load the read-only weight capability probe that ships with this file.

    The probe is a pure reader: it parses a safetensors header and decides
    whether the weight can produce text under the installed ComfyUI build.
    It never loads a tensor, never touches a service and never writes.  It is
    resolved next to this source file so that a caller cannot point the
    campaign at another probe.
    """
    path = Path(__file__).resolve().parent / 'comfy_weight_capability.py'
    if not path.is_file():
        raise A13Stop('WEIGHT_CAPABILITY_TOOL_ABSENT', str(path))
    spec = importlib.util.spec_from_file_location('lvw_comfy_weight_capability',
                                                  path)
    if spec is None or spec.loader is None:
        raise A13Stop('WEIGHT_CAPABILITY_TOOL_UNLOADABLE', str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    for operation in ('probe_text_generation_capability',
                      'assert_text_generation_capable'):
        if not callable(getattr(module, operation, None)):
            raise A13Stop('WEIGHT_CAPABILITY_OPERATION_MISSING', operation)
    return module


def assert_model_text_generation_capable(model_path):
    """Refuse a model that cannot generate the text this campaign measures.

    ComfyUI routes a MiniMax H3 weight to ``Qwen3VL_32BConfig``, a
    conditioning config whose ``lm_head`` is False; the decoder then falls
    back to the embedding matrix and produces meaningless logits.  A campaign
    bound to such a weight can only produce rows that can never pass, so the
    refusal happens before any budget is reserved.
    """
    module = load_weight_capability()
    try:
        report = module.assert_text_generation_capable(model_path)
    except module.WeightCapabilityError as error:
        raise A13Stop('ISSUANCE_MODEL_NOT_TEXT_GENERATION_CAPABLE',
                      str(error))
    return report


def authority_ledger_path(authority) -> Path:
    """The one ledger of the one authority."""
    return Path(authority.LEDGER).resolve()


def read_authority_row(authority, run_id):
    """Read one reservation row of the authority's ledger, read only.

    The ledger is opened with the read-only URI of SQLite so that a missing
    ledger is never created by a verification.
    """
    ledger = authority_ledger_path(authority)
    if not ledger.is_file():
        raise A13Stop('LEDGER_ABSENT', str(ledger))
    try:
        with sqlite3.connect(ledger.as_uri() + '?mode=ro', uri=True) as db:
            db.row_factory = sqlite3.Row
            row = db.execute('SELECT * FROM children WHERE run=?',
                             (run_id,)).fetchone()
    except sqlite3.Error as error:
        raise A13Stop('LEDGER_UNREADABLE', type(error).__name__) from error
    if row is None:
        raise A13Stop('RESERVATION_ABSENT', run_id)
    return dict(row)


def _keyword_parameters(function):
    """The keyword names one authority function accepts."""
    try:
        signature = inspect.signature(function)
    except (TypeError, ValueError):
        return set()
    return {name for name, parameter in signature.parameters.items()
            if parameter.kind in (parameter.POSITIONAL_OR_KEYWORD,
                                  parameter.KEYWORD_ONLY)}


def campaign_authority_contract(authority, *, root=None) -> dict:
    """Detect the live Comfy campaign contract of the one existing authority.

    The contract is detected by the exact current symbols and signatures of
    ``tools/local_program_authority.py``: ``COMFY_CAMPAIGN_SCHEMA``,
    ``reserve(..., comfy_campaign_scope=...)``,
    ``bind(..., require_comfy_campaign=...)``,
    ``bind_execution(..., require_comfy_campaign=...,
    campaign_scope_sha256=...)`` and the ``comfy_campaign_action``/
    ``validate_comfy_campaign`` pair.  Every missing piece is named so that a
    gap is explicit instead of guessed.
    """
    base = Path(root).resolve() if root is not None else resolve_product_root()
    path = base / 'tools/local_program_authority.py'
    missing = []
    schema = getattr(authority, 'COMFY_CAMPAIGN_H3_SCHEMA', None)
    if schema != CAMPAIGN_SCOPE_SCHEMA:
        missing.append('AUTHORITY_COMFY_CAMPAIGN_H3_SCHEMA(actual='
                       f'{schema!r},expected={CAMPAIGN_SCOPE_SCHEMA!r})')
    for name, keywords in sorted(AUTHORITY_KEYWORD_REQUIREMENTS.items()):
        function = getattr(authority, name, None)
        if not callable(function):
            missing.append(f'AUTHORITY_{name.upper()}_ABSENT')
            continue
        accepted = _keyword_parameters(function)
        for keyword in keywords:
            if keyword not in accepted:
                missing.append(f'AUTHORITY_{name.upper()}_LACKS_'
                               f'{keyword.upper()}')
    for name in ('comfy_campaign_action', 'validate_comfy_campaign'):
        if not callable(getattr(authority, name, None)):
            missing.append(f'AUTHORITY_{name.upper()}_ABSENT')
    return {'schema': CAMPAIGN_CONTRACT_SCHEMA, 'part': 'authority',
            'authority_path': str(path),
            'authority_sha256': sha256_file(path) if path.is_file() else None,
            'comfy_campaign_schema': schema, 'missing': missing,
            'usable': not missing}


def _call_end(source, start):
    """The index just after the call whose opening parenthesis is at ``start``."""
    depth = 0
    index = source.index('(', start)
    while index < len(source):
        character = source[index]
        if character == '(':
            depth += 1
        elif character == ')':
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return len(source)


def _imported_authority_names(source):
    """The names one ``from tools.local_program_authority import`` binds."""
    names = set()
    for match in re.finditer(r'from\s+tools\.local_program_authority\s+import\s+'
                             r'([^\n]+)', source):
        for part in match.group(1).split(','):
            name = part.strip().split(' as ')[0].strip()
            if name:
                names.add(name)
    return names


def campaign_production_contract(production_root, *, expected_sha256=None) -> dict:
    """Detect that the production owner really carries the campaign path.

    Three facts are read from the production owner source: the owner imports
    the campaign validator and debit from the one authority, the validation
    runs before the send path, and the debit is the last campaign action
    immediately before ``ComfyClient.submit``.  A source that cannot be read
    is a missing piece, never an assumption.
    """
    base = Path(production_root)
    # A real campaign is admitted only against the production owner bytes
    # frozen with this candidate. Tests and explicit fixture callers may pass
    # their own expected hashes; production callers cannot accidentally omit
    # the identity pin and receive a wiring-only false green.
    if expected_sha256 is None:
        expected_sha256 = BOUND_PRODUCTION_SOURCE_SHA256
    missing = []
    sources = {}
    texts = {}
    for relative in PRODUCTION_OWNER_SOURCES:
        path = base / relative
        if not path.is_file():
            missing.append(f'PRODUCTION_SOURCE_ABSENT:{relative}')
            sources[relative] = {'path': str(path), 'present': False}
            continue
        digest = sha256_file(path)
        sources[relative] = {'path': str(path), 'present': True,
                             'sha256': digest}
        texts[relative] = path.read_text(encoding='utf-8')
        expected = (expected_sha256 or {}).get(relative)
        if expected and expected != digest:
            missing.append(f'PRODUCTION_SOURCE_DRIFT:{relative}'
                           f'(actual={digest},expected={expected})')
    main_source = texts.get('lvw/backend/app/main.py', '')
    engine_source = texts.get('lvw/backend/app/engine_preview.py', '')
    imported = _imported_authority_names(main_source)
    for name in ('comfy_campaign_action', 'validate_comfy_campaign'):
        if name not in imported:
            missing.append(f'PRODUCTION_CAMPAIGN_IMPORT_ABSENT:{name}')
    for name in ('campaign_debit', 'campaign_validate'):
        # The public owner first aliases the callbacks supplied to create_app,
        # then passes those exact aliases into EnginePreviewService. Requiring
        # a self-assignment (``campaign_validate = campaign_validate``) was a
        # false negative for this real wiring and did not prove the service
        # received the callback.
        callback_source = f'comfy_{name}'
        assigned = re.search(rf'\b{name}\s*=\s*{callback_source}\b',
                             main_source)
        passed = re.search(rf'\b{name}\s*=\s*{name}\b', main_source)
        if not assigned or not passed:
            missing.append(f'PRODUCTION_CAMPAIGN_WIRING_ABSENT:{name}')
    # The production owner may call validation directly or hand the callback
    # to asyncio.to_thread so hashing a receipt does not block the ASGI loop.
    # Both forms execute the same bound validator before any remote submit.
    validate_pattern = (r'(?:self\.campaign_validate\s*\(\s*action\s*\)'
                        r'|asyncio\.to_thread\(\s*'
                        r'self\.campaign_validate\s*,\s*action\s*\))')
    validate_calls = [match.start() for match in
                      re.finditer(validate_pattern, engine_source)]
    debit_calls = [match.start() for match in
                   re.finditer(r'self\.campaign_debit\s*\(', engine_source)]
    send_calls = [match.start() for match in
                  re.finditer(r'\bclient\.submit\s*\(', engine_source)]
    if not validate_calls:
        missing.append('PRODUCTION_CAMPAIGN_VALIDATION_ABSENT')
    if not debit_calls:
        missing.append('PRODUCTION_CAMPAIGN_DEBIT_ABSENT')
    if not send_calls:
        missing.append('PRODUCTION_COMFY_SEND_PATH_ABSENT')
    elif validate_calls and min(validate_calls) > min(send_calls):
        missing.append('PRODUCTION_CAMPAIGN_VALIDATION_AFTER_SEND')
    if send_calls and debit_calls:
        send = min(send_calls)
        before = [index for index in debit_calls if index < send]
        if not before:
            missing.append('PRODUCTION_CAMPAIGN_DEBIT_NOT_BEFORE_SEND')
        else:
            debit = max(before)
            segment = engine_source[_call_end(engine_source, debit):send]
            for marker in ('.submit(', 'client.post', '/prompt', 'queue_prompt',
                           'self.campaign_debit'):
                if marker in segment:
                    missing.append('PRODUCTION_CAMPAIGN_DEBIT_NOT_IMMEDIATELY_'
                                   'BEFORE_SEND')
                    break
    return {'schema': CAMPAIGN_CONTRACT_SCHEMA, 'part': 'production',
            'production_root': str(base), 'sources': sources, 'missing': missing,
            'usable': not missing}


def campaign_contract(*, authority=None, root=None, production_root=None,
                      expected_sha256=None) -> dict:
    """The whole Comfy campaign contract: the authority and the production path.

    The contract is read from the real sources, never asserted.  It is usable
    only when the authority carries the exact campaign scope contract *and*
    the production owner runs the campaign path it belongs to.
    """
    base = Path(root).resolve() if root is not None else resolve_product_root()
    authority = authority if authority is not None else load_authority(base)
    authority_part = campaign_authority_contract(authority, root=base)
    owner_root = Path(production_root).resolve() if production_root is not None \
        else base
    production_part = campaign_production_contract(owner_root,
                                                   expected_sha256=expected_sha256)
    missing = list(authority_part['missing']) + list(production_part['missing'])
    return {'schema': CAMPAIGN_CONTRACT_SCHEMA, 'authority': authority_part,
            'production': production_part, 'missing': missing,
            'usable': not missing}


def require_campaign_contract(*, authority=None, root=None, production_root=None,
                              expected_sha256=None) -> dict:
    """Stop when the campaign contract is not the one this candidate expects.

    The refusal names every missing piece.  No budget is reserved, no debit is
    taken and no receipt is issued while the contract is missing.
    """
    contract = campaign_contract(authority=authority, root=root,
                                  production_root=production_root,
                                  expected_sha256=expected_sha256)
    if contract['missing']:
        raise A13Stop('CAMPAIGN_CONTRACT_ABSENT', ','.join(contract['missing']))
    return contract


def _authority_policy(authority, base):
    """The live budget policy of the one authority, read from its approval."""
    try:
        approved = authority.approved(base)
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise A13Stop('AUTHORITY_POLICY_UNREADABLE', str(error)) from error
    policy = approved.get('budget_policy')
    if not isinstance(policy, dict):
        raise A13Stop('AUTHORITY_POLICY_ABSENT', 'budget_policy')
    for key in ('per_child_model_actions_ceiling',
                'per_child_wall_seconds_ceiling'):
        if type(policy.get(key)) is not int:
            raise A13Stop('AUTHORITY_POLICY_ABSENT', key)
    return policy


def require_authorized_stage(authority, base, stage_id):
    """Verify that the active parent approval explicitly includes the stage."""
    try:
        approved = authority.approved(base)
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise A13Stop('AUTHORITY_POLICY_UNREADABLE', str(error)) from error
    stages = approved.get('stages')
    if not isinstance(stages, list) or stage_id not in stages:
        raise A13Stop('STAGE_NOT_AUTHORIZED', str(stage_id))
    return {'stage_id': stage_id, 'authorized': True}


def _binding_entry(value, label):
    """One ``{'path': ..., 'sha256': ...}`` binding entry."""
    if not isinstance(value, dict) or set(value) != {'path', 'sha256'}:
        raise A13Stop(label + '_INVALID', repr(value))
    digest = validate_sha256(value.get('sha256'), label + '_sha256')
    if not isinstance(value.get('path'), str) or not value['path'].strip():
        raise A13Stop(label + '_PATH_INVALID', repr(value.get('path')))
    return value['path'], digest


def _verify_file_digest(path, digest, label):
    """The declared digest must be the digest of the bytes that are there."""
    target = Path(path)
    if not target.is_file():
        raise A13Stop(label + '_FILE_ABSENT', str(path))
    actual = sha256_file(target)
    if actual != digest:
        raise A13Stop(label + '_DIGEST_MISMATCH',
                      f'actual={actual} declared={digest}')
    return actual


def _relative_target(base, value, label):
    """A project-relative path that stays inside the product root."""
    if not isinstance(value, str) or not value.strip():
        raise A13Stop(label + '_PATH_INVALID', repr(value))
    relative = Path(value)
    if relative.is_absolute() or '..' in relative.parts:
        raise A13Stop(label + '_PATH_INVALID', value)
    target = base / relative
    if not target.is_file():
        raise A13Stop(label + '_FILE_ABSENT', value)
    return relative, target


def plan_campaign_issuance(inputs, *, root=None, production_root=None,
                           authority=None, lanes=None, expected_sha256=None,
                           now=None) -> dict:
    """Validate one explicit campaign issuance and compose the authority calls.

    Every value is explicit: nothing is defaulted, nothing is invented.  A
    missing, malformed, cross-lane, mismatched or over-cap input is refused
    here, before any ``reserve``/``bind`` call can happen.  The plan is
    offline: it reads the authority source and the named files and it writes
    nothing.
    """
    base = Path(root).resolve() if root is not None else resolve_product_root()
    authority = authority if authority is not None else load_authority(base)
    if not isinstance(inputs, dict):
        raise A13Stop('ISSUANCE_INPUT_INVALID', 'not an object')
    if set(inputs) != ISSUANCE_INPUT_KEYS:
        raise A13Stop('ISSUANCE_INPUT_INVALID',
                      f'missing={sorted(ISSUANCE_INPUT_KEYS - set(inputs))} '
                      f'unknown={sorted(set(inputs) - ISSUANCE_INPUT_KEYS)}')
    if inputs['schema'] != ISSUANCE_SCHEMA:
        raise A13Stop('ISSUANCE_SCHEMA_MISMATCH', str(inputs['schema']))
    # -- the lane, its frozen set and its own denominator --------------------
    table = LANES if lanes is None else lanes
    lane_name = inputs['lane']
    if lane_name not in table:
        raise A13Stop('ISSUANCE_LANE_UNKNOWN', str(lane_name))
    lane = table[lane_name]
    separation = assert_lanes_separate(lanes)
    # -- the campaign identity ----------------------------------------------
    stage_id = inputs['stage_id']
    expected_stage = stage_for_lane(lane_name)
    if stage_id != expected_stage:
        raise A13Stop('ISSUANCE_STAGE_MISMATCH', str(stage_id))
    require_lane_gate(lane_name, root=base, authority=authority)
    require_authorized_stage(authority, base, stage_id)
    candidate_sha = inputs['candidate_sha']
    if not isinstance(candidate_sha, str) \
            or not re.fullmatch(r'[0-9a-f]{40}', candidate_sha):
        raise A13Stop('ISSUANCE_CANDIDATE_INVALID', repr(candidate_sha))
    campaign_id = validate_run_id(inputs['campaign_id'])
    run_id = validate_run_id(inputs['run_id'])
    endpoint = require_loopback_endpoint(inputs['endpoint'])
    cleanup_owner = inputs['cleanup_owner']
    if not isinstance(cleanup_owner, str) or not cleanup_owner.strip():
        raise A13Stop('ISSUANCE_CLEANUP_OWNER_INVALID', repr(cleanup_owner))
    # -- the model and the two fixed workflow assets ------------------------
    model_path, model_sha256 = _binding_entry(inputs['model'], 'ISSUANCE_MODEL')
    if Path(model_path).name != MODEL_FILE_NAME:
        raise A13Stop('ISSUANCE_MODEL_NAME_MISMATCH', Path(model_path).name)
    if model_sha256 != EXPECTED_MODEL_SHA256:
        raise A13Stop('ISSUANCE_MODEL_DIGEST_MISMATCH', model_sha256)
    _verify_file_digest(model_path, model_sha256, 'ISSUANCE_MODEL')
    # -- the model must be able to generate the text this campaign measures --
    # A MiniMax H3 weight is a conditioning checkpoint: ComfyUI loads it with
    # ``lm_head: bool = False`` and the decoder falls back to the embedding
    # matrix, so it can only emit degenerate tokens.  The probe reads the
    # safetensors header only and refuses the weight before any budget is
    # reserved.
    capability = assert_model_text_generation_capable(model_path)
    workflows = inputs['workflows']
    if not isinstance(workflows, dict) or set(workflows) != {'image', 'video'}:
        raise A13Stop('ISSUANCE_WORKFLOWS_INVALID',
                      repr(sorted(workflows) if isinstance(workflows, dict)
                           else workflows))
    workflow_digests = {}
    for kind in ('image', 'video'):
        path, digest = _binding_entry(workflows[kind],
                                      f'ISSUANCE_WORKFLOW_{kind.upper()}')
        asset = CAMPAIGN_WORKFLOW_ASSETS[kind]
        if path.replace('\\', '/') != asset:
            raise A13Stop('ISSUANCE_WORKFLOW_ASSET_MISMATCH', f'{kind}:{path}')
        if digest != EXPECTED_WORKFLOW_SHA256[kind]:
            raise A13Stop(f'ISSUANCE_WORKFLOW_{kind.upper()}_DIGEST_MISMATCH',
                          digest)
        _verify_file_digest(base / asset, digest,
                            f'ISSUANCE_WORKFLOW_{kind.upper()}')
        workflow_digests[kind] = digest
    # -- the runtime bindings -----------------------------------------------
    runtime = inputs['runtime_bindings']
    if not isinstance(runtime, dict) \
            or set(runtime) != set(CAMPAIGN_RUNTIME_BINDING_KEYS):
        raise A13Stop('ISSUANCE_RUNTIME_BINDINGS_INVALID',
                      repr(sorted(runtime) if isinstance(runtime, dict)
                           else runtime))
    runtime_digests = {}
    for key in CAMPAIGN_RUNTIME_BINDING_KEYS:
        path, digest = _binding_entry(runtime[key],
                                      f'ISSUANCE_RUNTIME_{key.upper()}')
        _verify_file_digest(path, digest, f'ISSUANCE_RUNTIME_{key.upper()}')
        runtime_digests[key] = digest
    if runtime_digests['model'] != model_sha256:
        raise A13Stop('ISSUANCE_RUNTIME_BINDING_MISMATCH', 'model')
    if runtime_digests['workflow_image'] != workflow_digests['image']:
        raise A13Stop('ISSUANCE_RUNTIME_BINDING_MISMATCH', 'workflow_image')
    if runtime_digests['workflow_video'] != workflow_digests['video']:
        raise A13Stop('ISSUANCE_RUNTIME_BINDING_MISMATCH', 'workflow_video')
    # -- the samples of exactly one frozen lane ------------------------------
    samples = inputs['samples']
    if not isinstance(samples, list) or not samples:
        raise A13Stop('ISSUANCE_SAMPLES_ABSENT', repr(samples))
    if len(samples) > CAMPAIGN_SAMPLE_CEILING:
        raise A13Stop('ISSUANCE_SAMPLE_OVER_CAP', str(len(samples)))
    if len(samples) > lane['rows']:
        raise A13Stop('ISSUANCE_SAMPLE_OVER_CAP',
                      f'{lane_name}:{len(samples)}>{lane["rows"]}')
    frozen = frozen_set_rows(lane_name, read_frozen_set(lane_name, base, lanes),
                              lanes)
    scope_samples = []
    sample_files = []
    seen = set()
    for item in samples:
        if not isinstance(item, dict) \
                or set(item) != {'sample_id', 'path', 'sha256', 'kind'}:
            raise A13Stop('ISSUANCE_SAMPLE_INVALID', repr(item))
        sample_id = item['sample_id']
        if not isinstance(sample_id, str):
            raise A13Stop('ISSUANCE_SAMPLE_INVALID', repr(sample_id))
        if sample_id in seen:
            raise A13Stop('ISSUANCE_SAMPLE_DUPLICATE', sample_id)
        seen.add(sample_id)
        if sample_id not in frozen:
            other = [name for name in table
                     if name != lane_name and sample_id in table[name]['sample_ids']]
            if other:
                raise A13Stop('ISSUANCE_SAMPLE_CROSS_LANE',
                              f'{lane_name}->{other[0]}:{sample_id}')
            raise A13Stop('ISSUANCE_SAMPLE_UNKNOWN', sample_id)
        digest = validate_sha256(item['sha256'], f'sample:{sample_id}')
        if digest != frozen[sample_id]['sha256']:
            raise A13Stop('ISSUANCE_SAMPLE_DIGEST_MISMATCH', sample_id)
        if item['kind'] != frozen[sample_id]['kind']:
            raise A13Stop('ISSUANCE_SAMPLE_KIND_MISMATCH', sample_id)
        relative, target = _relative_target(base, item['path'],
                                            'ISSUANCE_SAMPLE')
        _verify_file_digest(target, digest, 'ISSUANCE_SAMPLE')
        scope_samples.append({'sample_id': sample_id, 'sha256': digest,
                              'kind': item['kind']})
        sample_files.append({'sample_id': sample_id,
                             'path': str(relative).replace('\\', '/'),
                             'sha256': digest})
    # -- the frozen source manifest -----------------------------------------
    frozen_files = inputs['frozen_files']
    if not isinstance(frozen_files, list) or not frozen_files:
        raise A13Stop('ISSUANCE_FROZEN_FILES_ABSENT', repr(frozen_files))
    verified_frozen = []
    for item in frozen_files:
        if not isinstance(item, dict) or set(item) != {'path', 'sha256'}:
            raise A13Stop('ISSUANCE_FROZEN_FILE_INVALID', repr(item))
        digest = validate_sha256(item['sha256'], 'frozen_file')
        relative, target = _relative_target(base, item['path'],
                                            'ISSUANCE_FROZEN_FILE')
        _verify_file_digest(target, digest, 'ISSUANCE_FROZEN_FILE')
        verified_frozen.append({'path': str(relative).replace('\\', '/'),
                                'sha256': digest})
    frozen_by_path = {item['path']: item['sha256'] for item in verified_frozen}
    for relative in PRODUCTION_OWNER_SOURCES:
        expected = BOUND_PRODUCTION_SOURCE_SHA256[relative]
        if relative not in frozen_by_path:
            raise A13Stop('ISSUANCE_PRODUCTION_SOURCE_ABSENT', relative)
        if frozen_by_path[relative] != expected:
            raise A13Stop('ISSUANCE_PRODUCTION_SOURCE_DIGEST_MISMATCH',
                          relative)
    # -- the wall allowance and the budget ----------------------------------
    policy = _authority_policy(authority, base)
    duration = inputs['duration_seconds']
    if type(duration) is not int or duration <= 0:
        raise A13Stop('ISSUANCE_DURATION_INVALID', repr(duration))
    ceiling = min(policy['per_child_wall_seconds_ceiling'], _CHILD_MAX_SECONDS)
    if duration > ceiling:
        raise A13Stop('ISSUANCE_DURATION_OVER_CAP', str(duration))
    budget = inputs['budget']
    if not isinstance(budget, dict) \
            or set(budget) != {'model_calls', 'full_checkpoints'}:
        raise A13Stop('ISSUANCE_BUDGET_INVALID',
                      repr(sorted(budget) if isinstance(budget, dict) else budget))
    if type(budget['model_calls']) is not int \
            or type(budget['full_checkpoints']) is not int:
        raise A13Stop('ISSUANCE_BUDGET_INVALID', repr(budget))
    if budget['full_checkpoints'] != 0:
        raise A13Stop('ISSUANCE_BUDGET_INVALID',
                      'a campaign child is never a full checkpoint')
    if budget['model_calls'] != len(scope_samples):
        raise A13Stop('ISSUANCE_BUDGET_MISMATCH',
                      f'{budget["model_calls"]}!={len(scope_samples)}')
    if budget['model_calls'] > policy['per_child_model_actions_ceiling']:
        raise A13Stop('ISSUANCE_BUDGET_OVER_CAP', str(budget['model_calls']))
    # -- the execution bindings ---------------------------------------------
    bindings_relative, bindings_target = _relative_target(
        base, inputs['bindings_path'], 'ISSUANCE_BINDINGS')
    bindings = read_json(bindings_target)
    if not isinstance(bindings, dict) \
            or set(bindings) != set(CAMPAIGN_RUNTIME_BINDING_KEYS):
        raise A13Stop('ISSUANCE_BINDINGS_INVALID',
                      repr(sorted(bindings) if isinstance(bindings, dict)
                           else bindings))
    for key in CAMPAIGN_RUNTIME_BINDING_KEYS:
        path, digest = _binding_entry(bindings[key],
                                      f'ISSUANCE_BINDINGS_{key.upper()}')
        if digest != runtime_digests[key]:
            raise A13Stop('ISSUANCE_BINDINGS_MISMATCH', key)
        _verify_file_digest(path, digest, f'ISSUANCE_BINDINGS_{key.upper()}')
    # -- the campaign scope and the child receipt ----------------------------
    scope = {
        'schema_version': CAMPAIGN_SCOPE_SCHEMA,
        'campaign_id': campaign_id,
        'stage_id': stage_id,
        'candidate_sha': candidate_sha,
        'frozen_file_manifest_sha256': sha256_json(verified_frozen),
        'sample_manifest_sha256': sha256_json(scope_samples),
        'samples': scope_samples,
        'profile_id': PROFILE_ID,
        'model_name': MODEL_FILE_NAME,
        'model_sha256': model_sha256,
        'workflow_sha256': workflow_digests,
        'endpoint': endpoint,
        'runtime_bindings': runtime_digests,
        'cleanup_owner': cleanup_owner,
        'action_cap': len(scope_samples),
    }
    if set(scope) != CAMPAIGN_SCOPE_KEYS:
        raise A13Stop('ISSUANCE_SCOPE_KEYS_INVALID',
                      repr(sorted(set(scope) ^ CAMPAIGN_SCOPE_KEYS)))
    scope_sha256 = sha256_json(scope)
    ledger = Path(authority.LEDGER).resolve()
    _, grant_relative = authority.program_paths(base)
    grant_path = str(grant_relative)
    grant_sha256 = authority.digest(base / grant_relative)
    issued_at = time.time() if now is None else float(now)
    child = {
        'schema': CHILD_SCHEMA,
        'scope': CHILD_SCOPE,
        'lane': lane_name,
        'stage_id': stage_id,
        'run_id': run_id,
        'campaign_id': campaign_id,
        'candidate_sha': candidate_sha,
        'candidate_sha256': candidate_sha,
        'program': grant_path,
        'program_sha256': grant_sha256,
        'budget_ledger': str(ledger),
        'comfy_campaign_scope': scope,
        'frozen_files': verified_frozen,
        'frozen_file_manifest_sha256': scope['frozen_file_manifest_sha256'],
        'campaign_samples': scope_samples,
        'sample_manifest_sha256': scope['sample_manifest_sha256'],
        'samples': sample_files,
        'execution_bindings_required': True,
        'issued_at': issued_at,
        'expires_at': issued_at + duration,
    }
    contract = campaign_contract(authority=authority, root=base,
                                 production_root=production_root,
                                 expected_sha256=expected_sha256)
    if contract['missing']:
        raise A13Stop('CAMPAIGN_CONTRACT_ABSENT', ','.join(contract['missing']))
    return {'schema': ISSUANCE_PLAN_SCHEMA,
            'lane': lane_name,
            'campaign_id': campaign_id,
            'run_id': run_id,
            'stage_id': stage_id,
            'candidate_sha': candidate_sha,
            'endpoint': endpoint,
            'scope': scope,
            'scope_sha256': scope_sha256,
            'child_receipt': child,
            'child_receipt_sha256': sha256_bytes(
                (canonical_json(child) + '\n').encode('utf-8')),
            'ledger': str(ledger),
            'program': grant_path,
            'program_sha256': grant_sha256,
            'bindings_path': str((base / bindings_relative).resolve()),
            'model_path': str(Path(model_path).resolve()),
            'model_capability': capability,
            'budget': budget,
            'duration_seconds': duration,
            'contract': contract,
            'lanes': separation,
            'authority_calls': [
                {'operation': 'reserve',
                 'kwargs': {'run': run_id, 'stage': stage_id, 'budget': budget,
                            'seconds': duration, 'full': False,
                            'comfy_campaign_scope': scope}},
                {'operation': 'bind',
                 'kwargs': {'run': run_id, 'child': '<child receipt path>',
                            'require_comfy_campaign': True}},
                {'operation': 'bind_execution',
                 'kwargs': {'run': run_id,
                            'bindings_path': str((base / bindings_relative)
                                                 .resolve()),
                            'require_comfy_campaign': True,
                            'campaign_scope_sha256': scope_sha256}}]}


def issue_campaign_child(plan, *, authority, child_path) -> dict:
    """Issue one campaign child through the one existing authority.

    This is the future authorized path.  It writes the child receipt and then
    composes exactly the three existing authority calls, in this order:
    ``reserve(..., comfy_campaign_scope=<the exact scope>)``,
    ``bind(..., require_comfy_campaign=True)`` and
    ``bind_execution(..., require_comfy_campaign=True,
    campaign_scope_sha256=<the exact scope digest>)``.  Nothing else is
    created: no second ledger, no budget shim, no execution system.  This
    candidate never calls it.
    """
    if not isinstance(plan, dict) or plan.get('schema') != ISSUANCE_PLAN_SCHEMA:
        raise A13Stop('ISSUANCE_PLAN_INVALID', repr(plan))
    if plan.get('contract', {}).get('usable') is not True:
        raise A13Stop('CAMPAIGN_CONTRACT_ABSENT',
                      ','.join(plan.get('contract', {}).get('missing', [])))
    product_root = Path(authority.ROOT).resolve()
    lane_name = plan.get('lane')
    expected_stage = stage_for_lane(lane_name)
    if plan.get('stage_id') != expected_stage:
        raise A13Stop('ISSUANCE_STAGE_MISMATCH', str(plan.get('stage_id')))
    # Recheck the live predecessor/Gate0 condition immediately before the
    # first reservation.  A plan can be prepared offline and become stale.
    require_lane_gate(lane_name, root=product_root, authority=authority)
    require_authorized_stage(authority, product_root, expected_stage)
    # -- the bound model must still be able to generate text ----------------
    # The plan may have been composed earlier; the weight is re-probed here so
    # that a model that cannot generate text can never reach a reserve.
    model_path = plan.get('model_path')
    if not isinstance(model_path, str) or not model_path.strip():
        raise A13Stop('ISSUANCE_MODEL_PATH_ABSENT')
    assert_model_text_generation_capable(model_path)

    ledger = Path(authority.LEDGER).resolve()
    if str(ledger) != plan.get('ledger'):
        raise A13Stop('ISSUANCE_LEDGER_NOT_CANONICAL', str(ledger))
    scope = plan.get('scope')
    child_document = plan.get('child_receipt')
    if not isinstance(scope, dict) or not isinstance(child_document, dict):
        raise A13Stop('ISSUANCE_PLAN_SCOPE_ABSENT')
    expected_child_digest = sha256_bytes(
        (canonical_json(child_document) + '\n').encode('utf-8'))
    if plan.get('child_receipt_sha256') != expected_child_digest:
        raise A13Stop('ISSUANCE_CHILD_RECEIPT_DIGEST_MISMATCH')
    candidate_sha = plan.get('candidate_sha')
    child_scope = child_document.get('comfy_campaign_scope')
    if (not isinstance(candidate_sha, str)
            or not re.fullmatch(r'[0-9a-f]{40}', candidate_sha)
            or child_document.get('candidate_sha') != candidate_sha
            or child_document.get('candidate_sha256') != candidate_sha
            or scope.get('candidate_sha') != candidate_sha
            or not isinstance(child_scope, dict)
            or child_scope.get('candidate_sha') != candidate_sha):
        raise A13Stop('ISSUANCE_CANDIDATE_BINDING_MISMATCH')
    if (scope.get('stage_id') != expected_stage
            or child_document.get('stage_id') != expected_stage
            or child_document.get('lane') != lane_name
            or child_document.get('campaign_id') != plan.get('campaign_id')
            or child_document.get('run_id') != plan.get('run_id')
            or child_document.get('comfy_campaign_scope') != scope
            or plan.get('scope_sha256') != sha256_json(scope)
            or plan.get('endpoint') != scope.get('endpoint')):
        raise A13Stop('ISSUANCE_PLAN_BINDING_MISMATCH')
    budget = plan.get('budget')
    if (not isinstance(budget, dict)
            or set(budget) != {'model_calls', 'full_checkpoints'}
            or type(budget.get('model_calls')) is not int
            or type(budget.get('full_checkpoints')) is not int
            or budget.get('model_calls') != scope.get('action_cap')
            or budget.get('full_checkpoints') != 0
            or plan.get('run_id') != child_document.get('run_id')):
        raise A13Stop('ISSUANCE_PLAN_BUDGET_MISMATCH')
    if child_document.get('campaign_samples') != scope.get('samples'):
        raise A13Stop('ISSUANCE_PLAN_SAMPLE_BINDING_MISMATCH')
    if sha256_json(child_document.get('frozen_files')) \
            != scope.get('frozen_file_manifest_sha256'):
        raise A13Stop('ISSUANCE_PLAN_FROZEN_MANIFEST_MISMATCH')
    if sha256_json(child_document.get('campaign_samples')) \
            != scope.get('sample_manifest_sha256'):
        raise A13Stop('ISSUANCE_PLAN_SAMPLE_MANIFEST_MISMATCH')
    # Re-hash the bound files after the offline plan and immediately before
    # reserving the child.  Refuse missing, traversing, or changed paths.
    for label, entries in (('frozen', child_document.get('frozen_files')),
                           ('sample', child_document.get('samples'))):
        if not isinstance(entries, list) or not entries:
            raise A13Stop('ISSUANCE_PLAN_FILES_ABSENT', label)
        for entry in entries:
            if not isinstance(entry, dict):
                raise A13Stop('ISSUANCE_PLAN_FILE_INVALID', label)
            _relative_target(product_root, entry.get('path'),
                             'ISSUANCE_PLAN_' + label.upper())
            _verify_file_digest(product_root / entry['path'],
                                entry.get('sha256'),
                                'ISSUANCE_PLAN_' + label.upper())
    duration = plan.get('duration_seconds')
    issued_at = child_document.get('issued_at')
    expires_at = child_document.get('expires_at')
    if (type(duration) is not int or not isinstance(issued_at, (int, float))
            or not isinstance(expires_at, (int, float))
            or abs((expires_at - issued_at) - duration) > 0.001):
        raise A13Stop('ISSUANCE_PLAN_LIFETIME_MISMATCH')
    target = Path(child_path)
    if not target.is_absolute():
        target = product_root / target
    target = target.resolve()
    try:
        target.relative_to(product_root)
    except ValueError:
        raise A13Stop('ISSUANCE_CHILD_PATH_OUTSIDE_ROOT', str(target)) from None

    # Start the child lifetime immediately before reserve.  Since reserve's
    # ledger timestamp is written after this instant, the receipt can expire
    # slightly earlier than the ledger but can never outlive its reservation.
    receipt = dict(plan['child_receipt'])
    issued_at = time.time()
    receipt['issued_at'] = issued_at
    receipt['expires_at'] = issued_at + plan['duration_seconds']
    reserved = False
    written = None
    artifact_preexisted = target.exists() or target.is_symlink()
    try:
        authority.reserve(run=plan['run_id'], stage=plan['stage_id'],
                          budget=plan['budget'], seconds=plan['duration_seconds'],
                          full=False, comfy_campaign_scope=plan['scope'],
                          ledger=ledger, root=product_root)
        reserved = True
        written = write_json_once(target, receipt)
        authority.bind(plan['run_id'], written['path'],
                       require_comfy_campaign=True, ledger=ledger,
                       root=product_root)
        authority.bind_execution(plan['run_id'], plan['bindings_path'],
                                 require_comfy_campaign=True,
                                 campaign_scope_sha256=plan['scope_sha256'],
                                 ledger=ledger)
    except Exception as error:
        if reserved:
            try:
                authority.settle(plan['run_id'], 0, ledger=ledger)
            except Exception as settle_error:
                raise A13Stop('ISSUANCE_RECOVERY_REQUIRED',
                              f'run={plan["run_id"]}; original={error}; '
                              f'settle={settle_error}; receipt=' +
                              (written['path'] if written else str(target))) from error
            if written is not None or not artifact_preexisted \
                    and (target.exists() or target.is_symlink()):
                try:
                    target.unlink()
                except OSError as cleanup_error:
                    raise A13Stop('ISSUANCE_RECOVERY_REQUIRED',
                                  f'run={plan["run_id"]}; settled=0; '
                                  f'receipt_cleanup={cleanup_error}; '
                                  f'receipt={target}') from error
            raise A13Stop('ISSUANCE_FAILED_SETTLED',
                          f'run={plan["run_id"]}; observed_actions=0; '
                          f'cause={error}') from error
        raise
    return {'child_path': written['path'], 'child_sha256': written['sha256'],
            'scope_sha256': plan['scope_sha256'], 'ledger': str(ledger),
            'run_id': plan['run_id'], 'operations': ['reserve', 'bind',
                                                    'bind_execution']}


# --- the campaign child receipt ----------------------------------------------
def verify_child_document(child, *, lane_name, candidate_sha256, root, now,
                           grant_path, grant_sha256) -> dict:
    """Verify the campaign child receipt on its own bytes.

    An expired receipt, a receipt of another scope, another lane, another
    candidate, another program approval, another ledger or a drifted frozen
    file or sample is refused.
    """
    if not isinstance(child, dict):
        raise A13Stop('CHILD_RECEIPT_INVALID', 'not an object')
    if child.get('schema') != CHILD_SCHEMA:
        raise A13Stop('CHILD_RECEIPT_SCHEMA_MISMATCH', str(child.get('schema')))
    if child.get('scope') != CHILD_SCOPE:
        raise A13Stop('CHILD_RECEIPT_SCOPE_MISMATCH', str(child.get('scope')))
    if child.get('lane') != lane_name:
        raise A13Stop('CHILD_RECEIPT_LANE_MISMATCH', str(child.get('lane')))
    expected_stage = stage_for_lane(lane_name)
    if child.get('stage_id') != expected_stage:
        raise A13Stop('CHILD_RECEIPT_STAGE_MISMATCH', str(child.get('stage_id')))
    run_id = validate_run_id(child.get('run_id'))
    if child.get('candidate_sha256') != candidate_sha256:
        raise A13Stop('CHILD_RECEIPT_CANDIDATE_MISMATCH',
                      str(child.get('candidate_sha256')))
    scope = child.get('comfy_campaign_scope')
    if isinstance(scope, dict) and scope.get('stage_id') != expected_stage:
        raise A13Stop('CHILD_RECEIPT_SCOPE_STAGE_MISMATCH',
                      str(scope.get('stage_id')))
    if isinstance(scope, dict) and scope.get('candidate_sha') != candidate_sha256:
        # A campaign child carries the frozen candidate in its reserved scope
        # as well; the two identities may never drift apart.
        raise A13Stop('CHILD_RECEIPT_CANDIDATE_MISMATCH',
                      str(scope.get('candidate_sha')))
    if child.get('program') != grant_path:
        raise A13Stop('CHILD_RECEIPT_PROGRAM_MISMATCH', str(child.get('program')))
    if child.get('program_sha256') != grant_sha256:
        raise A13Stop('CHILD_RECEIPT_PROGRAM_DIGEST_MISMATCH',
                      str(child.get('program_sha256')))
    issued = child.get('issued_at')
    expires = child.get('expires_at')
    if not isinstance(issued, (int, float)) or isinstance(issued, bool) \
            or not isinstance(expires, (int, float)) or isinstance(expires, bool):
        raise A13Stop('CHILD_RECEIPT_LIFETIME_ABSENT')
    if not 0 < expires - issued <= _CHILD_MAX_SECONDS:
        raise A13Stop('CHILD_RECEIPT_LIFETIME_INVALID')
    if now >= expires:
        raise A13Stop('CHILD_RECEIPT_EXPIRED', str(expires))
    if now < issued:
        raise A13Stop('CHILD_RECEIPT_NOT_YET_ISSUED', str(issued))
    base = Path(root).resolve()
    frozen_files = child.get('frozen_files')
    if not isinstance(frozen_files, list) or not frozen_files:
        raise A13Stop('CHILD_RECEIPT_FROZEN_FILES_ABSENT')
    verified_files = []
    for item in frozen_files:
        if not isinstance(item, dict):
            raise A13Stop('CHILD_RECEIPT_FROZEN_FILE_INVALID')
        relative = item.get('path')
        if not isinstance(relative, str) or not relative:
            raise A13Stop('CHILD_RECEIPT_FROZEN_FILE_INVALID')
        rel = Path(relative)
        if rel.is_absolute() or '..' in rel.parts:
            raise A13Stop('CHILD_RECEIPT_FROZEN_FILE_INVALID', relative)
        digest = validate_sha256(item.get('sha256'), f'frozen:{relative}')
        target = base / rel
        if not target.is_file():
            raise A13Stop('CHILD_RECEIPT_FROZEN_FILE_ABSENT', relative)
        if sha256_file(target) != digest:
            raise A13Stop('CHILD_RECEIPT_FROZEN_FILE_DRIFT', relative)
        verified_files.append({'path': relative, 'sha256': digest})
    samples = child.get('samples')
    if not isinstance(samples, list) or not samples:
        raise A13Stop('CHILD_RECEIPT_SAMPLES_ABSENT')
    verified_samples = []
    for item in samples:
        if not isinstance(item, dict):
            raise A13Stop('CHILD_RECEIPT_SAMPLE_INVALID')
        relative = item.get('path')
        if not isinstance(relative, str) or not relative:
            raise A13Stop('CHILD_RECEIPT_SAMPLE_INVALID')
        rel = Path(relative)
        if rel.is_absolute() or '..' in rel.parts:
            raise A13Stop('CHILD_RECEIPT_SAMPLE_INVALID', relative)
        digest = validate_sha256(item.get('sha256'), f'sample:{relative}')
        target = base / rel
        if not target.is_file():
            raise A13Stop('CHILD_RECEIPT_SAMPLE_ABSENT', relative)
        if sha256_file(target) != digest:
            raise A13Stop('CHILD_RECEIPT_SAMPLE_DRIFT', relative)
        verified_samples.append({'path': relative, 'sha256': digest})
    return {'run_id': run_id, 'lane': lane_name, 'scope': CHILD_SCOPE,
            'candidate_sha256': candidate_sha256,
            'issued_at': issued, 'expires_at': expires,
            'frozen_files': verified_files, 'samples': verified_samples}


def verify_child_receipt(child_path, *, lane_name, candidate_sha256,
                          authority=None, now=None, root=None) -> dict:
    """Verify one campaign child receipt against the existing authority.

    The document layer is checked on its own bytes; the binding layer is
    checked against the reservation row of the one authority ledger, read
    only.  A receipt that no reservation binds is refused.  No issuer for this
    receipt exists yet; see ``budget_authority_contract``.  This check never
    debits, never settles and never reserves.
    """
    base = Path(root).resolve() if root is not None else resolve_product_root()
    authority = authority if authority is not None else load_authority(base)
    now = time.time() if now is None else now
    child = read_json(child_path)
    _, relative = authority.program_paths(base)
    grant_path = str(relative)
    grant_sha256 = authority.digest(base / relative)
    document = verify_child_document(child, lane_name=lane_name,
                                     candidate_sha256=candidate_sha256,
                                     root=base, now=now,
                                     grant_path=grant_path,
                                     grant_sha256=grant_sha256)
    ledger = authority_ledger_path(authority)
    if child.get('budget_ledger') != str(ledger):
        raise A13Stop('CHILD_RECEIPT_LEDGER_MISMATCH',
                      str(child.get('budget_ledger')))
    row = read_authority_row(authority, document['run_id'])
    receipt_digest = sha256_file(child_path)
    if row.get('child_path') != str(Path(child_path).resolve()):
        raise A13Stop('CHILD_RECEIPT_BINDING_ABSENT', document['run_id'])
    if row.get('child_hash') != receipt_digest:
        raise A13Stop('CHILD_RECEIPT_BINDING_DRIFT', document['run_id'])
    if row.get('active') != 1:
        raise A13Stop('CHILD_RECEIPT_RESERVATION_INACTIVE', str(row.get('active')))
    expected_stage = stage_for_lane(lane_name)
    if row.get('stage') != expected_stage:
        raise A13Stop('CHILD_RECEIPT_RESERVATION_STAGE_MISMATCH',
                      str(row.get('stage')))
    if float(row.get('expires') or 0) <= now:
        raise A13Stop('CHILD_RECEIPT_EXPIRED', str(row.get('expires')))
    document['child_path'] = str(Path(child_path).resolve())
    document['child_sha256'] = receipt_digest
    document['ledger'] = str(ledger)
    document['reservation'] = {key: row.get(key) for key in
                                ('run', 'stage', 'cap', 'seconds', 'full', 'cpu',
                                 'calls', 'active', 'issued', 'expires')}
    return document


# --- the formal coordinate ---------------------------------------------------
def coordinate_gate(root=None) -> dict:
    """The formal coordinate this candidate is bound to."""
    base = Path(root).resolve() if root is not None else resolve_product_root()
    path = base / 'plans/execution-control.json'
    control = read_json(path)
    coordinate = control.get('coordinate')
    if not isinstance(coordinate, dict):
        raise A13Stop('COORDINATE_ABSENT')
    return {'stage_id': coordinate.get('stage_id'),
            'gate': coordinate.get('gate'),
            'workpack_id': coordinate.get('workpack_id'),
            'state': coordinate.get('state'),
            'execution_control_path': str(path),
            'execution_control_sha256': sha256_file(path)}


def require_gate_open(root=None) -> dict:
    """Refuse the campaign while the coordinate is preparation only."""
    coordinate = coordinate_gate(root)
    if coordinate.get('stage_id') != STAGE_ID:
        raise A13Stop('COORDINATE_STAGE_MISMATCH', str(coordinate.get('stage_id')))
    if coordinate.get('gate') == 'S3_GATE0_PREPARATION_ONLY':
        raise A13Stop('GATE0_STILL_PREPARATION_ONLY', str(coordinate.get('gate')))
    return coordinate


def require_lane_gate(lane_name, *, root=None, authority=None) -> dict:
    """Keep the R0 Q01 campaign distinct from S3 Gate0 execution."""
    base = Path(root).resolve() if root is not None else resolve_product_root()
    authority = authority if authority is not None else load_authority(base)
    stage_id = stage_for_lane(lane_name)
    require_authorized_stage(authority, base, stage_id)
    if lane_name != 'Q01':
        coordinate = require_gate_open(base)
        return {'lane': lane_name, 'stage_id': stage_id,
                'coordinate': coordinate}

    control = read_json(base / 'plans/execution-control.json')
    coordinate = coordinate_gate(base)
    if coordinate.get('stage_id') != STAGE_ID \
            or coordinate.get('gate') != 'S3_GATE0_PREPARATION_ONLY':
        raise A13Stop('R0_Q01_COORDINATE_MISMATCH',
                      f'{coordinate.get("stage_id")}/{coordinate.get("gate")}')
    outline = control.get('development_outline')
    if not isinstance(outline, list):
        raise A13Stop('R0_Q01_OUTLINE_ABSENT')
    rows = {row.get('stage_id'): row for row in outline
            if isinstance(row, dict)}
    r0 = rows.get('R0')
    v0s1 = rows.get('V0-S1')
    if not isinstance(r0, dict) or not isinstance(v0s1, dict):
        raise A13Stop('R0_Q01_DEPENDENCY_STATUS_ABSENT')
    if not (type(r0.get('completed_substeps')) is int
            and type(r0.get('total_substeps')) is int
            and r0['completed_substeps'] < r0['total_substeps']):
        raise A13Stop('R0_Q01_NOT_OPEN')
    if not (v0s1.get('completed_substeps') == v0s1.get('total_substeps')
            and v0s1.get('human_signoff') == 'APPROVED'):
        raise A13Stop('R0_Q01_DEPENDENCY_NOT_ACCEPTED')
    return {'lane': lane_name, 'stage_id': stage_id,
            'coordinate': coordinate,
            'r0_remaining': r0['total_substeps'] - r0['completed_substeps'],
            's3_gate0_opened': False}


# --- the campaign ------------------------------------------------------------
def campaign_preflight(*, manifest_path, child_path, candidate_sha256,
                        endpoint, authority=None, root=None, now=None,
                        lanes=None, ceilings=None) -> dict:
    """Everything the campaign proves before the first byte is uploaded.

    The order is fixed and fail closed: the coordinate, the manifest, the
    campaign contract of the one existing authority and the child receipt.
    The contract is reached before any transport is built, so no media, no
    prompt and no budget is touched before it.
    """
    base = Path(root).resolve() if root is not None else resolve_product_root()
    authority = authority if authority is not None else load_authority(base)
    now = time.time() if now is None else now
    endpoint = require_loopback_endpoint(endpoint)
    manifest_header = read_json(manifest_path)
    if not isinstance(manifest_header, dict):
        raise A13Stop('MANIFEST_INVALID', str(manifest_path))
    lane_name = manifest_header.get('lane')
    gate = require_lane_gate(lane_name, root=base, authority=authority)
    plan = verify_manifest(manifest_path, root=base, lanes=lanes,
                           ceilings=ceilings)
    contract = require_campaign_contract(authority=authority, root=base)
    child = verify_child_receipt(child_path, lane_name=plan['lane'],
                                  candidate_sha256=candidate_sha256,
                                  authority=authority, now=now, root=base)
    return {'coordinate': gate['coordinate'], 'lane_gate': gate,
            'plan': plan, 'budget_contract': contract,
            'child': child, 'endpoint': endpoint}


def continue_after_row(row: dict) -> bool:
    """Continue after a deterministic size refusal or a sealed terminal fail.

    A terminal failed row is a fixed-denominator failure, never a success. It
    is safe to advance only when the submitted preview identity is known, the
    service confirms terminal execution and cleanup is released. BUSY,
    timeout, unknown state, mismatched identity or uncertain cleanup remains
    fail-stop because the execution outcome or resource state is unresolved.
    """
    verdict = row.get('verdict') if isinstance(row, dict) else None
    if not isinstance(verdict, dict):
        return False
    if (verdict.get('code') == VERDICT_NOT_REPLAYED
            and row.get('campaign_disposition') ==
                'FIXED_DENOMINATOR_ROW_NOT_REPLAYED'
            and not row.get('media_id') and not row.get('preview_id')):
        # The row was never submitted, so its state is known: it stays a
        # fixed-denominator row that is not a pass and the campaign may
        # continue with the independent later rows.
        return True
    if (verdict.get('code') == VERDICT_MEDIA_LIMIT
            and row.get('campaign_disposition') ==
                'EXPECTED_FIXED_DENOMINATOR_REFUSAL'
            and not row.get('media_id') and not row.get('preview_id')):
        return True
    return bool(
        verdict.get('code') == VERDICT_FAILED
        and verdict.get('terminal') is True
        and verdict.get('phase') == 'failed'
        and verdict.get('execution_state') == 'terminal'
        and verdict.get('submission_state') == 'identified'
        and verdict.get('cleanup_state') == 'released'
        and row.get('submission_state') == 'identified'
        and row.get('cleanup_state') == 'released'
        and isinstance(row.get('preview_id'), str) and row['preview_id']
        and isinstance(row.get('media_id'), str) and row['media_id']
    )


def run_campaign(*, manifest_path, child_path, candidate_sha256, endpoint,
                 receipt_path, authority=None, timeout=900.0, interval=2.0,
                 clock=time.monotonic, sleep=time.sleep, now=None, root=None,
                 lanes=None, client=None) -> dict:
    """Coordinate one fixed campaign over the public LVW chain.

    The order is fixed and fail closed: the coordinate, the manifest and the
    budget authority contract are proven first, and only then is a single
    sample uploaded.  A BUSY, a refusal or an unknown state stops the
    campaign and keeps the evidence that was already collected.
    """
    base = Path(root).resolve() if root is not None else resolve_product_root()
    authority = authority if authority is not None else load_authority(base)
    now = time.time() if now is None else now
    preflight = campaign_preflight(
        manifest_path=manifest_path, child_path=child_path,
        candidate_sha256=candidate_sha256, endpoint=endpoint,
        authority=authority, root=base, now=now, lanes=lanes)
    plan = preflight['plan']
    contract = preflight['budget_contract']
    child = preflight['child']
    client = client if client is not None else LvwClient(preflight['endpoint'])
    rows = []
    for item in plan['rows']:
        item = dict(item, lane=plan['lane'])
        row = coordinate_row(client, item, timeout=timeout, interval=interval,
                              clock=clock, sleep=sleep)
        rows.append(row)
        if (row['verdict']['code'] != VERDICT_SUCCEEDED
                and not continue_after_row(row)):
            # Only a manifest-derived pre-request size refusal or an
            # identity-bound, terminal failed row with released cleanup can
            # be recorded as a fixed-denominator failure while continuing.
            # BUSY, timeout, unknown state, identity mismatch or uncertain
            # cleanup stops the campaign. No row is ever submitted twice.
            break
    receipt = {'schema': RECEIPT_SCHEMA, 'lane': plan['lane'],
               'candidate_sha256': candidate_sha256,
               'child_sha256': child['child_sha256'],
               'budget_contract': contract,
               'endpoint': client.endpoint,
               'rows': rows, 'row_count': len(rows),
               'no_replay_rows': plan.get('no_replay_rows', []),
               'oversize_rows': plan.get('oversize_rows', []),
               'not_replayed': [
                   {'sample_id': row['sample_id'],
                    'reason_code': row.get('no_replay_reason'),
                    'evidence_path': row.get('no_replay_evidence'),
                    'evidence_sha256': row.get('no_replay_evidence_sha256')}
                   for row in rows
                   if row['verdict']['code'] == VERDICT_NOT_REPLAYED],
               'completed': sum(1 for row in rows
                                if row['verdict']['code'] == VERDICT_SUCCEEDED)}
    written = write_json_once(receipt_path, receipt)
    receipt['receipt_path'] = written['path']
    receipt['receipt_sha256'] = written['sha256']
    return receipt


# --- the offline command line ------------------------------------------------
def _print(value) -> None:
    sys.stdout.write(canonical_json(value) + '\n')


def main(argv=None) -> int:
    """The one public entry of this candidate.

    Only offline proofs are offered.  ``run`` is refused while the coordinate
    is preparation only and while the campaign contract of the one existing
    authority is missing; it never starts a service, a model or a Comfy run.
    ``issue-plan`` validates one explicit issuance input and composes the
    authority calls; it writes nothing and it never reserves, binds, debits
    or settles.
    """
    import argparse

    parser = argparse.ArgumentParser(
        prog='a13_campaign_coordinator',
        description='A13 Scheme A thin campaign coordinator (offline proofs only)')
    commands = parser.add_subparsers(dest='command', required=True)

    plan_parser = commands.add_parser('plan', help='verify the fixed manifest')
    plan_parser.add_argument('--manifest', required=True)

    contract_parser = commands.add_parser(
        'campaign-contract',
        help='report the campaign contract of the one existing authority')
    contract_parser.add_argument('--production-root', default=None)
    contract_parser.add_argument('--require-bound-sources', action='store_true')

    issue_parser = commands.add_parser(
        'issue-plan',
        help='validate one explicit issuance input and compose the calls')
    issue_parser.add_argument('--inputs', required=True)
    issue_parser.add_argument('--production-root', default=None)
    issue_parser.add_argument('--root', default=None)

    child_parser = commands.add_parser('verify-child-receipt',
                                       help='verify one campaign child receipt')
    child_parser.add_argument('--child', required=True)
    child_parser.add_argument('--lane', required=True, choices=sorted(LANES))
    child_parser.add_argument('--candidate-sha256', required=True)

    run_parser = commands.add_parser('run', help='coordinate one campaign')
    run_parser.add_argument('--manifest', required=True)
    run_parser.add_argument('--child', required=True)
    run_parser.add_argument('--candidate-sha256', required=True)
    run_parser.add_argument('--endpoint', required=True)
    run_parser.add_argument('--receipt', required=True)

    arguments = parser.parse_args(argv)
    try:
        if arguments.command == 'plan':
            _print(verify_manifest(arguments.manifest))
        elif arguments.command == 'campaign-contract':
            expected = (BOUND_PRODUCTION_SOURCE_SHA256
                        if arguments.require_bound_sources else None)
            contract = campaign_contract(
                production_root=arguments.production_root,
                expected_sha256=expected)
            contract['bound_production_sources'] = {
                relative: {'bound_sha256': digest,
                           'actual_sha256': contract['production']
                           ['sources'].get(relative, {}).get('sha256'),
                           'matches_bound': digest == contract['production']
                           ['sources'].get(relative, {}).get('sha256')}
                for relative, digest in
                sorted(BOUND_PRODUCTION_SOURCE_SHA256.items())}
            _print(contract)
        elif arguments.command == 'issue-plan':
            inputs = read_json(arguments.inputs)
            _print(plan_campaign_issuance(
                inputs, root=arguments.root,
                production_root=arguments.production_root))
        elif arguments.command == 'verify-child-receipt':
            _print(verify_child_receipt(
                arguments.child, lane_name=arguments.lane,
                candidate_sha256=arguments.candidate_sha256))
        elif arguments.command == 'run':
            _print(run_campaign(
                manifest_path=arguments.manifest, child_path=arguments.child,
                candidate_sha256=arguments.candidate_sha256,
                endpoint=arguments.endpoint, receipt_path=arguments.receipt))
    except A13Stop as error:
        sys.stdout.write(canonical_json({'status': 'REFUSED',
                                         'code': error.code,
                                         'detail': error.detail}) + '\n')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
