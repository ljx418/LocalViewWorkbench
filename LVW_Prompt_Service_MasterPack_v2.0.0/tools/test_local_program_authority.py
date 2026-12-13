"""Real SQLite transactions in private copies; never issues a project execution child."""
import concurrent.futures
import contextlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import hashlib
from tools import local_program_authority as authority


class AuthorityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'reports').mkdir()
        self.request = json.loads((authority.ROOT / authority.REQUEST).read_text())
        (self.root / authority.REQUEST).write_text(json.dumps(self.request))
        self.grant = {'status': 'ACTIVE', 'decision': 'APPROVED', 'granted_by': 'project_owner',
                      'authorization_id': 'AUTH-PROGRAM-V1-LOCAL-02',
                      'request_sha256': authority.digest(self.root / authority.REQUEST)}
        (self.root / authority.APPROVAL).write_text(json.dumps(self.grant))
        self.ledger = self.root / 'state.sqlite'
        self.budget = dict(model_calls=2, provider_calls=2, full_checkpoints=1, api_starts=1)

    def test_digest_reads_files_in_bounded_chunks(self):
        path = self.root / 'large-model.bin'
        payload = bytes(range(256)) * (3 * 1024 * 1024 // 256 + 1)
        path.write_bytes(payload)
        expected = hashlib.sha256(payload).hexdigest()
        original_open = Path.open
        read_sizes = []

        class Reader:
            def __init__(self, wrapped):
                self.wrapped = wrapped

            def __enter__(self):
                self.wrapped.__enter__()
                return self

            def __exit__(self, *args):
                return self.wrapped.__exit__(*args)

            def read(self, size=-1):
                read_sizes.append(size)
                return self.wrapped.read(size)

        def tracked_open(candidate, *args, **kwargs):
            return Reader(original_open(candidate, *args, **kwargs))

        with patch.object(Path, 'open', tracked_open), \
                patch.object(Path, 'read_bytes', side_effect=AssertionError('unbounded read')):
            actual = authority.digest(path)

        self.assertEqual(actual, expected)
        self.assertGreater(len(read_sizes), 1)
        self.assertEqual(set(read_sizes), {1024 * 1024})

    def reserve(self, run='test-01', stage='R1', seconds=100, budget=None, full=True):
        authority.reserve(run, stage, budget if budget is not None else self.budget,
                          seconds, full, ledger=self.ledger, root=self.root)

    def child(self, run='test-01'):
        self.reserve(run)
        source = self.root / 'source.py'
        source.write_text('frozen')
        child = self.root / (run + '.json')
        child.write_text(json.dumps(dict(run_id=run, budget_ledger=str(self.ledger),
            program_sha256=authority.digest(self.root / authority.APPROVAL),
            frozen_files=[dict(path='source.py',sha256=authority.digest(source))])))
        authority.bind(run, child, ledger=self.ledger)
        return child

    def action(self, child):
        with patch.object(authority, 'ROOT', self.root):
            return authority.model_action(child)

    def _comfy_child(self, run='comfy-test', sample_count=1, h3=False):
        sample_files = []
        for index in range(1, sample_count + 1):
            sample_path = self.root / f'sample-{index:02d}.png'
            sample_path.write_bytes(f'fixed sample {index}'.encode())
            sample_files.append(sample_path)
        source = self.root / 'source.py'; source.write_text('frozen')
        frozen_files = [{'path': 'source.py', 'sha256': authority.digest(source)}]
        bindings = {}
        for key, content in (('model', b'model'), ('workflow_image', b'image workflow'),
                             ('workflow_video', b'video workflow')):
            path = self.root / (key + '.bin'); path.write_bytes(content)
            bindings[key] = {'path': str(path), 'sha256': authority.digest(path)}
        samples = [{'sample_id': f'image-{index:02d}',
                    'sha256': authority.digest(sample_path), 'kind': 'image'}
                   for index, sample_path in enumerate(sample_files, 1)]
        workflow = {'image': bindings['workflow_image']['sha256'],
                    'video': bindings['workflow_video']['sha256']}
        scope = {
            'schema_version': (authority.COMFY_CAMPAIGN_H3_SCHEMA if h3
                               else authority.COMFY_CAMPAIGN_SCHEMA),
            'campaign_id': 'q01-campaign-01', 'stage_id': 'R0',
            'candidate_sha': 'a' * 40,
            'frozen_file_manifest_sha256': hashlib.sha256(authority._dump_json(frozen_files).encode()).hexdigest(),
            'sample_manifest_sha256': hashlib.sha256(authority._dump_json(samples).encode()).hexdigest(),
            'samples': samples,
            'profile_id': (authority.COMFY_CAMPAIGN_H3_PROFILE if h3
                           else 'comfy-qwen35-9b-v1'),
            'model_name': (authority.COMFY_CAMPAIGN_H3_MODEL if h3
                           else 'Qwen3.5-9B-abliterated_int8_convrot.safetensors'),
            'model_sha256': bindings['model']['sha256'], 'workflow_sha256': workflow,
            'endpoint': 'http://127.0.0.1:8188',
            'runtime_bindings': {key: value['sha256'] for key, value in bindings.items()},
            'cleanup_owner': 'test-owner', 'action_cap': sample_count,
        }
        budget = {'model_calls': sample_count, 'full_checkpoints': 0}
        h3_expected_patch = patch.object(authority, 'COMFY_CAMPAIGN_H3_MODEL_SHA256',
                                          bindings['model']['sha256']) if h3 else contextlib.nullcontext()
        with patch.object(authority, 'LEDGER', self.ledger), h3_expected_patch:
            authority.reserve(run, 'R0', budget, 100, False, ledger=self.ledger,
                              root=self.root, comfy_campaign_scope=scope)
        child = self.root / (run + '.json')
        child_value = {
            'run_id': run, 'stage_id': 'R0', 'candidate_sha': scope['candidate_sha'],
            'budget_ledger': str(self.ledger), 'program': authority.APPROVAL,
            'program_sha256': authority.digest(self.root / authority.APPROVAL),
            'frozen_files': frozen_files, 'frozen_file_manifest_sha256': scope['frozen_file_manifest_sha256'],
            'samples': [{'sample_id': sample['sample_id'],
                         'path': sample_file.name, 'sha256': sample['sha256']}
                        for sample_file, sample in zip(sample_files, samples)],
            'sample_manifest_sha256': scope['sample_manifest_sha256'],
            'campaign_samples': scope['samples'], 'comfy_campaign_scope': scope,
            'execution_bindings_required': True,
        }
        child.write_text(json.dumps(child_value))
        with patch.object(authority, 'LEDGER', self.ledger):
            authority.bind(run, child, ledger=self.ledger, root=self.root,
                           require_comfy_campaign=True)
        binding_path = self.root / (run + '-bindings.json')
        binding_path.write_text(json.dumps(bindings))
        with patch.object(authority, 'LEDGER', self.ledger):
            authority.bind_execution(
                run, binding_path, ledger=self.ledger, require_comfy_campaign=True,
                campaign_scope_sha256=hashlib.sha256(
                    authority._dump_json(scope).encode()).hexdigest())
        sample = samples[0]
        action = {'sample_id': sample['sample_id'], 'media_sha256': sample['sha256'],
                  'media_kind': sample['kind'], 'profile_id': scope['profile_id'],
                  'model_name': scope['model_name'], 'workflow_sha256': workflow['image'],
                  'endpoint': scope['endpoint']}
        if h3:
            action['model_sha256'] = scope['model_sha256']
        return child, action

    def test_comfy_campaign_budget_scope_is_exact_and_debits_each_sample_once(self):
        child, action = self._comfy_child()
        with patch.object(authority, 'ROOT', self.root), patch.object(authority, 'LEDGER', self.ledger):
            with self.assertRaisesRegex(ValueError, 'does not match'):
                bad = dict(action, endpoint='http://127.0.0.1:8189')
                authority.comfy_campaign_action(child, bad)
            with sqlite3.connect(self.ledger) as db:
                self.assertEqual(db.execute('SELECT calls FROM children WHERE run=?',
                                             ('comfy-test',)).fetchone()[0], 0)
            authority.comfy_campaign_action(child, action)
            with self.assertRaisesRegex(ValueError, 'exhausted'):
                authority.comfy_campaign_action(child, action)
        report = authority.settle('comfy-test', 1, ledger=self.ledger)
        self.assertEqual(report['actual_model_actions'], 1)

    def test_h3_campaign_scope_is_versioned_and_debits_the_exact_model_digest(self):
        child, action = self._comfy_child('comfy-h3-test', h3=True)
        scope = json.loads(child.read_text())['comfy_campaign_scope']
        self.assertEqual(scope['schema_version'], authority.COMFY_CAMPAIGN_H3_SCHEMA)
        self.assertEqual(scope['model_name'], authority.COMFY_CAMPAIGN_H3_MODEL)
        with patch.object(authority, 'ROOT', self.root), patch.object(authority, 'LEDGER', self.ledger):
            with self.assertRaisesRegex(ValueError, 'does not match'):
                authority.comfy_campaign_action(child, dict(action, model_sha256='0' * 64))
            with patch.object(authority, 'COMFY_CAMPAIGN_H3_MODEL_SHA256', '0' * 64):
                with self.assertRaisesRegex(ValueError, 'H3 campaign model identity'):
                    authority._comfy_campaign_scope(
                        scope, 'R0', {'model_calls': 1, 'full_checkpoints': 0})
            authority.comfy_campaign_action(child, action)
        report = authority.settle('comfy-h3-test', 1, ledger=self.ledger)
        self.assertEqual(report['actual_model_actions'], 1)

    def test_duplicate_comfy_sample_rejected_while_child_budget_remains(self):
        child, action = self._comfy_child('comfy-test-duplicate', sample_count=2)
        with patch.object(authority, 'ROOT', self.root), patch.object(authority, 'LEDGER', self.ledger):
            authority.comfy_campaign_action(child, action)
            with self.assertRaisesRegex(ValueError, 'already submitted'):
                authority.comfy_campaign_action(child, action)
            with sqlite3.connect(self.ledger) as db:
                self.assertEqual(db.execute('SELECT calls FROM children WHERE run=?',
                    ('comfy-test-duplicate',)).fetchone()[0], 1)

    def test_comfy_campaign_scope_rejects_changed_version_and_excess_comfy_start(self):
        scope_child, _ = self._comfy_child('comfy-test-1')
        scope = json.loads(scope_child.read_text())['comfy_campaign_scope']
        with self.assertRaisesRegex(ValueError, 'identity is invalid'):
            with patch.object(authority, 'LEDGER', self.ledger):
                authority.reserve('comfy-test-2', 'R0', {'model_calls': 1, 'full_checkpoints': 0},
                                  100, False, ledger=self.ledger, root=self.root,
                                  comfy_campaign_scope=dict(scope, schema_version='lvw.comfy-campaign-scope/3'))
        with self.assertRaisesRegex(ValueError, 'reserve no Comfy start'):
            with patch.object(authority, 'LEDGER', self.ledger):
                authority.reserve('comfy-test-3', 'R0', {'model_calls': 1, 'full_checkpoints': 0,
                                  'comfy_starts': 1}, 100, False, ledger=self.ledger, root=self.root,
                                  comfy_campaign_scope=scope)

    def test_comfy_scope_rejects_non_string_hash_and_empty_source_manifest(self):
        scope_child, _ = self._comfy_child('comfy-test-types')
        scope = json.loads(scope_child.read_text())['comfy_campaign_scope']
        with patch.object(authority, 'LEDGER', self.ledger):
            with self.assertRaisesRegex(ValueError, 'identity is invalid'):
                authority.reserve('comfy-test-bad-hash', 'R0',
                    {'model_calls': 1, 'full_checkpoints': 0}, 100, False,
                    ledger=self.ledger, root=self.root,
                    comfy_campaign_scope=dict(scope, candidate_sha=10 ** 40))
            with self.assertRaisesRegex(ValueError, 'exact image/video workflow digests required'):
                authority.reserve('comfy-test-bad-workflow', 'R0',
                    {'model_calls': 1, 'full_checkpoints': 0}, 100, False,
                    ledger=self.ledger, root=self.root,
                    comfy_campaign_scope=dict(scope, workflow_sha256={
                        'image': 10 ** 64, 'video': scope['workflow_sha256']['video']}))
            source_value = json.loads(scope_child.read_text())
            empty_scope = dict(scope, frozen_file_manifest_sha256=
                hashlib.sha256(authority._dump_json([]).encode()).hexdigest())
            empty_value = dict(source_value, run_id='comfy-test-empty-source',
                               frozen_files=[], frozen_file_manifest_sha256=
                               empty_scope['frozen_file_manifest_sha256'],
                               comfy_campaign_scope=empty_scope)
            empty_child = self.root / 'comfy-test-empty-source.json'
            empty_child.write_text(json.dumps(empty_value))
            authority.reserve('comfy-test-empty-source', 'R0',
                {'model_calls': 1, 'full_checkpoints': 0}, 100, False,
                ledger=self.ledger, root=self.root, comfy_campaign_scope=empty_scope)
            with self.assertRaisesRegex(ValueError, 'frozen source manifest is empty'):
                authority.bind('comfy-test-empty-source', empty_child, ledger=self.ledger,
                               root=self.root)

    def test_wrong_comfy_ledger_is_rejected_before_sqlite_open(self):
        child, _ = self._comfy_child('comfy-test-wrong-ledger')
        value = json.loads(child.read_text())
        wrong_ledger = self.root / 'other-program.sqlite'
        value['budget_ledger'] = str(wrong_ledger)
        child.write_text(json.dumps(value))
        bindings = self.root / 'wrong-ledger-bindings.json'
        bindings.write_text('{}')

        with patch.object(authority, 'LEDGER', self.ledger), \
                patch.object(authority.sqlite3, 'connect') as sqlite_connect:
            with self.assertRaisesRegex(ValueError, 'canonical program ledger'):
                authority.bind('comfy-test-wrong-ledger', child, ledger=self.ledger,
                               root=self.root)
            sqlite_connect.assert_not_called()

            with self.assertRaisesRegex(ValueError, 'canonical program ledger'):
                authority.bind_execution('comfy-test-wrong-ledger', bindings,
                                         ledger=wrong_ledger, require_comfy_campaign=True,
                                         campaign_scope_sha256=hashlib.sha256(
                                             authority._dump_json(
                                                 value['comfy_campaign_scope']).encode()).hexdigest())
            sqlite_connect.assert_not_called()

    def test_missing_comfy_scope_is_rejected_before_sqlite_open(self):
        child = self.root / 'comfy-test-missing-scope.json'
        child.write_text(json.dumps({'run_id': 'comfy-test-missing-scope',
                                     'comfy_campaign_scope': None}))
        bindings = self.root / 'missing-scope-bindings.json'
        bindings.write_text('{}')
        with patch.object(authority, 'LEDGER', self.ledger), \
                patch.object(authority.sqlite3, 'connect') as sqlite_connect:
            with self.assertRaisesRegex(ValueError, 'scope required before ledger bind'):
                authority.bind('comfy-test-missing-scope', child, ledger=self.ledger,
                               root=self.root, require_comfy_campaign=True)
            with self.assertRaisesRegex(ValueError, 'scope digest required before execution bind'):
                authority.bind_execution('comfy-test-missing-scope', bindings,
                                         ledger=self.ledger, require_comfy_campaign=True)
            sqlite_connect.assert_not_called()

    def test_non_campaign_binding_keeps_isolated_ledger_compatibility(self):
        child = self.child('isolated-ledger-compat')
        bindings = self.root / 'isolated-ledger-bindings.json'
        tool = self.root / 'isolated-tool'
        tool.write_text('installed')
        bindings.write_text(json.dumps({'tool': {'path': str(tool),
                                                 'sha256': authority.digest(tool)}}))
        authority.bind_execution('isolated-ledger-compat', bindings, ledger=self.ledger)

    def test_comfy_campaign_uses_only_canonical_ledger_and_local_validator(self):
        child, action = self._comfy_child('comfy-test-ledger')
        with patch.object(authority, 'ROOT', self.root), patch.object(authority, 'LEDGER', self.ledger):
            authority.comfy_campaign_validate(child, action)
            wrong_ledger = self.root / 'other.sqlite'
            with self.assertRaisesRegex(ValueError, 'canonical program ledger'):
                authority.reserve('comfy-test-alt-ledger', 'R0',
                    {'model_calls': 1, 'full_checkpoints': 0}, 100, False,
                    ledger=wrong_ledger, root=self.root,
                    comfy_campaign_scope=json.loads(child.read_text())['comfy_campaign_scope'])

    def test_absent_revoked_and_hash_changed_approval(self):
        for field, value in [('status','REVOKED'),('decision','PENDING'),('request_sha256','0'*64)]:
            grant = dict(self.grant, **{field:value})
            (self.root / authority.APPROVAL).write_text(json.dumps(grant))
            with self.assertRaises(ValueError): self.reserve()
        (self.root / authority.APPROVAL).unlink()
        with self.assertRaises(FileNotFoundError): self.reserve()
        self.assertFalse(self.ledger.exists())

    def test_exact_action_cap_one_over_and_full_claim_before_send(self):
        child = self.child()
        self.action(child); self.action(child)
        with self.assertRaises(ValueError): self.action(child)
        report = authority.settle('test-01', 2, ledger=self.ledger)
        self.assertTrue(report['effective_full_checkpoint'])
        self.assertEqual(report['actual_model_actions'],2)
        with self.assertRaises(ValueError): self.action(child)
        with self.assertRaises(ValueError): self.reserve()

    def test_zero_model_startup_separate_full_not_consumed(self):
        self.reserve()
        report = authority.settle('test-01',0,ledger=self.ledger)
        self.assertFalse(report['effective_full_checkpoint'])
        self.assertTrue(report['zero_model_startup'])

    def test_no_refund_if_evidence_count_differs(self):
        child = self.child(); self.action(child)
        with self.assertRaises(ValueError): authority.settle('test-01',0,ledger=self.ledger)
        with authority.transaction(self.ledger) as db:
            self.assertEqual(db.execute('SELECT active FROM children').fetchone()[0],1)

    def test_terminal_with_unknown_cleanup_disables_send_keeps_reservation(self):
        child=self.child()
        authority.close_retaining_reservation('test-01',ledger=self.ledger)
        with self.assertRaises(ValueError):self.action(child)
        with authority.transaction(self.ledger) as db:
            rows=list(db.execute('SELECT * FROM children'))
            self.assertEqual(rows[0]['active'],2)
            self.assertEqual(authority.totals(rows)['model'],2)

    def test_source_child_tamper_and_expiry_deny_before_count(self):
        child = self.child(); original=child.read_bytes()
        child.write_bytes(original+b' ')
        with self.assertRaises(ValueError): self.action(child)
        child.write_bytes(original)
        (self.root/'source.py').write_text('drift')
        with self.assertRaises(ValueError): self.action(child)
        (self.root/'source.py').write_text('frozen')
        with authority.transaction(self.ledger) as db:
            db.execute('UPDATE children SET expires=0')
        with self.assertRaises(ValueError): self.action(child)
        with authority.transaction(self.ledger) as db:
            self.assertEqual(db.execute('SELECT calls FROM children').fetchone()[0],0)

    def test_unknown_stage_side_effects_boolean_negative_and_ceiling(self):
        with self.assertRaises(ValueError): self.reserve(stage='R3')
        for budget in (dict(self.budget,downloads=1), dict(self.budget,model_calls=True),
                       dict(self.budget,model_calls=-1),dict(self.budget,model_calls=129),
                       dict(self.budget,unknown=1)):
            with self.assertRaises(ValueError): self.reserve(budget=budget)
        self.reserve(seconds=21600)
        with self.assertRaises(ValueError): self.reserve('other',seconds=21601)

    def test_stage_full_reservations_survive_crash_exact_and_over(self):
        for i in range(3):self.reserve(f'run-{i}')
        with self.assertRaises(ValueError):self.reserve('over')

    def test_zero_startup_limit_exact_and_over(self):
        for i in range(4):
            run=f'zero-{i}';self.reserve(run);authority.settle(run,0,ledger=self.ledger)
        with self.assertRaises(ValueError):self.reserve('zero-over')

    def test_zero_production_start_not_cpu_fixture(self):
        for i in range(4):
            run=f'zero-{i}';self.reserve(run,budget={'api_starts':1},full=False)
            report=authority.settle(run,0,ledger=self.ledger)
            self.assertTrue(report['zero_model_startup'])
        with self.assertRaises(ValueError):self.reserve('over',budget={'api_starts':1},full=False)

    def test_concurrent_action_cap_atomic(self):
        child=self.child()
        def act(_):
            try:authority.model_action(child);return True
            except ValueError:return False
        with patch.object(authority,'ROOT',self.root):
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
                result=list(pool.map(act,range(8)))
        self.assertEqual(sum(result),2)

    def test_program_budget_across_stages(self):
        budget=dict(model_calls=128,provider_calls=128,full_checkpoints=1)
        for i,stage in enumerate(['R0','R1a','R1','R2']):self.reserve(f'run-{i}',stage,budget=budget)
        with self.assertRaises(ValueError):self.reserve('over','V0-S2',budget=budget)

    def test_extra_full_run_requires_exact_one_shot_hash_bound_approval(self):
        for i in range(3):self.reserve(f'used-{i}')
        with self.assertRaises(ValueError):self.reserve('live-08')
        request=dict(authorization_id='AUTH-BUDGET-V1-R1-RESIDUAL-01',run_id='live-08',stage_id='R1',
            parent_approval_sha256=authority.digest(self.root/authority.APPROVAL),
            old_stage_full_limit=3,new_stage_full_limit=4,additional_full_runs=1,budget=self.budget,max_seconds=100)
        path=self.root/(authority.AMENDMENT+'.request.json');path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(request))
        with self.assertRaises(ValueError):self.reserve('live-08')
        grant=dict(authorization_id=request['authorization_id'],decision='APPROVED',status='ACTIVE',
                   granted_by='project_owner',request_sha256=authority.digest(path))
        grant_path=self.root/(authority.AMENDMENT+'.approval.json')
        for field,value in [('decision','PENDING'),('status','REVOKED'),('request_sha256','0'*64),('granted_by','implementer')]:
            grant_path.write_text(json.dumps(dict(grant,**{field:value})))
            with self.assertRaises(ValueError):self.reserve('live-08')
        grant_path.write_text(json.dumps(grant))
        with self.assertRaises(ValueError):self.reserve('live-09')
        with self.assertRaises(ValueError):self.reserve('live-08',seconds=101)
        self.reserve('live-08')
        with self.assertRaises(ValueError):self.reserve('live-08')
        with self.assertRaises(ValueError):self.reserve('live-09')
        grant_path.with_suffix('.terminal.json').write_text('{}')
        with self.assertRaises(ValueError):authority.extra_full_grant('live-08','R1',root=self.root)

    def test_execution_tool_binding_required_and_tamper_rejected(self):
        child=self.child()
        data=json.loads(child.read_text());data['execution_bindings_required']=True
        # Private fixture re-issue before any send, using a new DB to retain immutable bind semantics.
        self.ledger.unlink();self.reserve();child.write_text(json.dumps(data))
        authority.bind('test-01',child,ledger=self.ledger)
        with self.assertRaises(ValueError):self.action(child)
        tool=self.root/'tool';tool.write_text('installed')
        bindings=self.root/'bindings.json'
        bindings.write_text(json.dumps({'tool':{'path':str(tool),'sha256':authority.digest(tool)}}))
        with patch.object(authority, 'LEDGER', self.ledger):
            authority.bind_execution('test-01',bindings,ledger=self.ledger)
        self.action(child)
        tool.write_text('changed')
        with self.assertRaises(ValueError):self.action(child)


class CompleteProgramTests(unittest.TestCase):
    def setUp(self):
        self.fixture=AuthorityTests(methodName='runTest')
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.legacy_import_patch=patch.object(authority,'LEGACY_BUILD_DOWNLOAD_IMPORTS',())
        self.legacy_import_patch.start();self.addCleanup(self.legacy_import_patch.stop)
        self.root=self.fixture.root;self.ledger=self.fixture.ledger
        request=json.loads((authority.ROOT/authority.COMPLETE_REQUEST).read_text())
        request['existing_program_approval_sha256']=authority.digest(self.root/authority.APPROVAL)
        (self.root/authority.COMPLETE_REQUEST).write_text(json.dumps(request))
        self.save_grant()

    def save_grant(self):
        grant=dict(status='ACTIVE',decision='APPROVED',granted_by='project_owner',
                   authorization_id='AUTH-PROGRAM-V1-COMPLETE-03',
                   request_sha256=authority.digest(self.root/authority.COMPLETE_REQUEST))
        (self.root/authority.COMPLETE_APPROVAL).write_text(json.dumps(grant))

    def test_same_ledger_history_not_reset_and_live08_no_second_grant(self):
        for i in range(3):
            self.fixture.reserve(f'history-{i}')
            with authority.transaction(self.ledger) as db:
                db.execute('UPDATE children SET calls=3,cap=8,checkpoint=1,active=0,elapsed=60 WHERE run=?',(f'history-{i}',))
        self.fixture.reserve('live-08')
        with authority.transaction(self.ledger) as db:
            rows=list(db.execute('SELECT * FROM children'))
            self.assertEqual(authority.totals(rows)['model'],11)
            self.assertEqual(authority.totals(rows)['full'],4)
            self.assertEqual(len(rows),4)

    def test_no_stage_start_cpu_or_zero_model_count_caps(self):
        for i in range(18):
            run=f'cpu-{i}'
            authority.reserve(run,'R1',{},1,False,ledger=self.ledger,root=self.root,cpu_fixture=True)
            authority.settle(run,0,ledger=self.ledger)
        for i in range(14):
            run=f'zero-{i}'
            self.fixture.reserve(run,budget={'api_starts':1},full=False)
            authority.settle(run,0,ledger=self.ledger)

    def test_global_full_exact_and_one_over(self):
        for i in range(24):self.fixture.reserve(f'full-{i}')
        with self.assertRaises(ValueError):self.fixture.reserve('full-over')

    def test_global_model_exact_and_one_over(self):
        for i in range(8):self.fixture.reserve(f'model-{i}',budget={'model_calls':128,'full_checkpoints':1})
        with self.assertRaises(ValueError):self.fixture.reserve('model-over')

    def test_global_production_seconds_excludes_cpu(self):
        for i in range(8):self.fixture.reserve(f'time-{i}',seconds=21600)
        with self.assertRaises(ValueError):self.fixture.reserve('time-over')
        authority.reserve('cpu','R1',{},100,False,ledger=self.ledger,root=self.root,cpu_fixture=True)

    def test_cutover_marker_blocks_missing_new_grant_old_grant_not_fallback(self):
        (self.root/'plans').mkdir()
        (self.root/'plans/execution-control.json').write_text(json.dumps({'authorization_record':authority.COMPLETE_APPROVAL}))
        (self.root/authority.COMPLETE_APPROVAL).unlink()
        with self.assertRaises(FileNotFoundError):self.fixture.reserve()

    def test_revocation_hash_change_and_scope_rejected(self):
        grant=json.loads((self.root/authority.COMPLETE_APPROVAL).read_text())
        for key,value in [('status','REVOKED'),('request_sha256','0'*64),('granted_by','implementer')]:
            (self.root/authority.COMPLETE_APPROVAL).write_text(json.dumps(dict(grant,**{key:value})))
            with self.assertRaises(ValueError):self.fixture.reserve()
        self.save_grant()
        with self.assertRaises(ValueError):self.fixture.reserve(stage='R3')
        with self.assertRaises(ValueError):self.fixture.reserve(budget={'model_calls':129,'full_checkpoints':1})
        with self.assertRaises(ValueError):self.fixture.reserve(budget={'model_calls':1,'full_checkpoints':1,'downloads':1})

    def test_send_binds_new_grant_and_no_live08_amendment_needed(self):
        self.fixture.reserve('live-08')
        source=self.root/'source';source.write_text('source')
        child=self.root/'live08.json'
        child.write_text(json.dumps(dict(run_id='live-08',stage_id='R1',budget_ledger=str(self.ledger),
            program=authority.COMPLETE_APPROVAL,program_sha256=authority.digest(self.root/authority.COMPLETE_APPROVAL),
            frozen_files=[{'path':'source','sha256':authority.digest(source)}])))
        authority.bind('live-08',child,ledger=self.ledger)
        with patch.object(authority,'ROOT',self.root):authority.model_action(child)
        result=authority.settle('live-08',1,ledger=self.ledger)
        self.assertTrue(result['effective_full_checkpoint'])


class BudgetIncrementTests(unittest.TestCase):
    """One exact versioned global increment on top of the single approved program."""

    def setUp(self):
        self.fixture=AuthorityTests(methodName='runTest')
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.legacy_import_patch=patch.object(authority,'LEGACY_BUILD_DOWNLOAD_IMPORTS',())
        self.legacy_import_patch.start();self.addCleanup(self.legacy_import_patch.stop)
        self.root=self.fixture.root;self.ledger=self.fixture.ledger
        request=json.loads((authority.ROOT/authority.COMPLETE_REQUEST).read_text())
        request['existing_program_approval_sha256']=authority.digest(self.root/authority.APPROVAL)
        (self.root/authority.COMPLETE_REQUEST).write_text(json.dumps(request))
        (self.root/authority.COMPLETE_APPROVAL).write_text(json.dumps(dict(
            status='ACTIVE',decision='APPROVED',granted_by='project_owner',
            authorization_id='AUTH-PROGRAM-V1-COMPLETE-03',
            request_sha256=authority.digest(self.root/authority.COMPLETE_REQUEST))))
        self.parent_limits=json.loads((self.root/authority.COMPLETE_REQUEST).read_text())['global_cumulative_limits']
        self.previous=self.parent_limits['production_runtime_seconds']

    def write_amendment(self, additional=45000, unchanged=None, request_extra=None):
        request=json.loads((authority.ROOT/(authority.COMPLETE_AMENDMENT+'.request.json')).read_text())
        request['parent_request_sha256']=authority.digest(self.root/authority.COMPLETE_REQUEST)
        request['parent_approval_sha256']=authority.digest(self.root/authority.COMPLETE_APPROVAL)
        request['previous_production_runtime_seconds']=self.previous
        request['additional_production_runtime_seconds']=additional
        request['new_production_runtime_seconds']=self.previous+additional
        request['unchanged_limits']=unchanged if unchanged is not None else {
            'model_actions':self.parent_limits['model_actions'],
            'effective_full_checkpoints':self.parent_limits['effective_full_checkpoints'],
            'per_child_model_actions_ceiling':self.parent_limits['per_child_model_actions_ceiling'],
            'per_child_wall_seconds_ceiling':self.parent_limits['per_child_wall_seconds_ceiling']}
        if request_extra:request.update(request_extra)
        (self.root/(authority.COMPLETE_AMENDMENT+'.request.json')).write_text(json.dumps(request))
        (self.root/(authority.COMPLETE_AMENDMENT+'.approval.json')).write_text(json.dumps(dict(
            status='ACTIVE',decision='APPROVED',granted_by='project_owner',
            authorization_id=authority.COMPLETE_AMENDMENT_ID,
            request_sha256=authority.digest(self.root/(authority.COMPLETE_AMENDMENT+'.request.json')),
            parent_approval_sha256=authority.digest(self.root/authority.COMPLETE_APPROVAL))))

    def policy(self):
        return authority.approved(self.root)['budget_policy']

    def test_absent_amendment_keeps_the_parent_ceiling(self):
        self.assertEqual(self.policy()['program_total_production_runtime_seconds'],self.previous)
        self.assertNotIn('budget_amendment',authority.approved(self.root))

    def test_exact_amendment_raises_only_the_production_runtime_ceiling(self):
        self.write_amendment()
        value=authority.approved(self.root)
        self.assertEqual(value['budget_policy']['program_total_production_runtime_seconds'],
                         self.previous+45000)
        self.assertEqual(value['budget_policy']['program_total_model_actions'],
                         self.parent_limits['model_actions'])
        self.assertEqual(value['budget_policy']['program_total_effective_full_checkpoints'],
                         self.parent_limits['effective_full_checkpoints'])
        self.assertEqual(value['budget_policy']['per_child_wall_seconds_ceiling'],
                         self.parent_limits['per_child_wall_seconds_ceiling'])
        self.assertEqual(value['budget_amendment']['additional_production_runtime_seconds'],45000)
        self.assertEqual(value['budget_amendment']['new_production_runtime_seconds'],
                         self.previous+45000)
        self.assertEqual(value['global_cumulative_limits']['production_runtime_seconds'],
                         self.previous+45000)
        self.assertEqual(value['global_cumulative_limits']['model_actions'],
                         self.parent_limits['model_actions'])

    def test_tampered_increment_is_refused_and_never_silently_applied(self):
        self.write_amendment()
        request=json.loads((self.root/(authority.COMPLETE_AMENDMENT+'.request.json')).read_text())
        request['additional_production_runtime_seconds']=450000
        (self.root/(authority.COMPLETE_AMENDMENT+'.request.json')).write_text(json.dumps(request))
        with self.assertRaises(ValueError):self.policy()
        grant=json.loads((self.root/(authority.COMPLETE_AMENDMENT+'.approval.json')).read_text())
        grant['request_sha256']=authority.digest(self.root/(authority.COMPLETE_AMENDMENT+'.request.json'))
        (self.root/(authority.COMPLETE_AMENDMENT+'.approval.json')).write_text(json.dumps(grant))
        with self.assertRaises(ValueError):self.policy()

    def test_incomplete_pair_and_revoked_grant_are_refused(self):
        self.write_amendment()
        (self.root/(authority.COMPLETE_AMENDMENT+'.approval.json')).unlink()
        with self.assertRaises(ValueError):self.policy()
        self.write_amendment()
        grant=json.loads((self.root/(authority.COMPLETE_AMENDMENT+'.approval.json')).read_text())
        grant['status']='REVOKED'
        (self.root/(authority.COMPLETE_AMENDMENT+'.approval.json')).write_text(json.dumps(grant))
        with self.assertRaises(ValueError):self.policy()

    def test_increment_may_not_touch_other_limits_or_reduce_the_ceiling(self):
        self.write_amendment(unchanged=dict(self.parent_limits,model_actions=9999))
        with self.assertRaises(ValueError):self.policy()
        self.write_amendment(additional=-45000)
        with self.assertRaises(ValueError):self.policy()
        self.write_amendment(request_extra={'increment_kind':'ANYTHING_ELSE'})
        with self.assertRaises(ValueError):self.policy()

    def test_increment_bound_to_the_exact_parent_approval(self):
        self.write_amendment()
        grant=json.loads((self.root/(authority.COMPLETE_AMENDMENT+'.approval.json')).read_text())
        grant['parent_approval_sha256']='0'*64
        (self.root/(authority.COMPLETE_AMENDMENT+'.approval.json')).write_text(json.dumps(grant))
        with self.assertRaises(ValueError):self.policy()

    def test_repository_amendment_pair_validates_against_the_repository_parent(self):
        value=authority.approved(authority.ROOT)
        self.assertEqual(value['budget_amendment']['authorization_id'],
                         authority.COMPLETE_AMENDMENT_ID)
        self.assertEqual(value['budget_amendment']['additional_production_runtime_seconds'],45000)
        self.assertEqual(value['budget_policy']['program_total_production_runtime_seconds'],
                         value['global_cumulative_limits']['production_runtime_seconds'])


if __name__ == '__main__':unittest.main()
