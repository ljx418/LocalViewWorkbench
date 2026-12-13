"""Offline exact-binding checks for the pinned R0 PE-import runner."""
import copy
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_DIR = ROOT / 'reports/r0-route-reconciliation-01/ffmpeg-candidate-01/pe-closure-16'
RUNNER_PATH = CANDIDATE_DIR / 'inspect_pinned_pe_imports.py'
PLAN_PATH = CANDIDATE_DIR / 'plan.json'
MANIFEST_PATH = CANDIDATE_DIR / 'candidate-manifest.json'
AUTHORITY_PATH = ROOT / 'tools/local_program_authority.py'
def load_frozen_source_module(module_name, source_path):
    source_bytes = source_path.read_bytes()
    module = __import__('types').ModuleType(module_name)
    module.__file__ = str(source_path)
    module.__source_sha256__ = __import__('hashlib').sha256(source_bytes).hexdigest()
    code = compile(source_bytes, str(source_path), 'exec', dont_inherit=True)
    exec(code, module.__dict__)
    return module

# The test itself is run as a direct script with -B; candidate code is compiled
# from frozen source bytes. The runner independently source-loads its authority owner.
RUNNER = load_frozen_source_module('r0_pe_import_runner_16', RUNNER_PATH)
AUTHORITY = RUNNER.authority



class PeImportRunner16BindingTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(PLAN_PATH.read_text(encoding='utf-8'))
        self.plan_hash = RUNNER.sha_file(PLAN_PATH)
        self.runner_hash = RUNNER.sha_file(RUNNER_PATH)
        self.ack = {
            'schema_version': 'lvw.local-child/1',
            'status': 'ISSUED_WITHIN_PARENT_AUTHORITY',
            'run_id': self.plan['run_id'],
            'candidate_sha': self.plan['candidate_fingerprint'],
            'plan_sha256': self.plan_hash,
            'runner_sha256': self.runner_hash,
            'download_scope': self.plan['download_scope'],
            'max_seconds': 600,
            'expires_at_epoch': time.time() + 600,
            'budget': self.plan['child_budget'],
            'process_budget': self.plan['process_budget'],
            'network_budget': self.plan['network_budget'],
            'program': RUNNER.authority.COMPLETE_APPROVAL,
            'program_sha256': RUNNER.authority.digest(ROOT / RUNNER.authority.COMPLETE_APPROVAL),
            'authorization_id': 'AUTH-PROGRAM-V1-COMPLETE-03',
            'budget_ledger': str(RUNNER.authority.LEDGER.resolve()),
            'proxy_binding': self.plan['proxy_binding'],
        }


    def test_candidate_identity_graph_targets_this_package(self):
        manifest = json.loads(MANIFEST_PATH.read_text(encoding='utf-8'))
        self.assertEqual(RUNNER_PATH.parent.name, 'pe-closure-16')
        self.assertEqual(self.plan['run_id'], 'R0-FFMPEG-PE-IMPORTS-20261203-16')
        self.assertEqual(self.plan['runner_path'], str(RUNNER_PATH.relative_to(ROOT)).replace('\\', '/'))
        self.assertEqual(self.plan['evidence_root'], str(CANDIDATE_DIR.relative_to(ROOT)).replace('\\', '/'))
        self.assertEqual(self.plan['candidate_manifest_path'], str(MANIFEST_PATH.relative_to(ROOT)).replace('\\', '/'))
        self.assertEqual(RUNNER.PLAN_PATH.resolve(), PLAN_PATH.resolve())
        self.assertEqual(RUNNER.authority, AUTHORITY)
        self.assertEqual(AUTHORITY.__source_sha256__, RUNNER.sha_file(AUTHORITY_PATH))
        self.assertFalse(any(CANDIDATE_DIR.rglob('*.pyc')))
        with self.assertRaisesRegex(RuntimeError, 'AUTHORITY_SOURCE_HASH_MISMATCH'):
            RUNNER.load_authority_source(expected_sha256='0' * 64)
        self.assertEqual(manifest['run_id'], self.plan['run_id'])
        self.assertEqual(manifest['runner_sha256'], RUNNER.sha_file(RUNNER_PATH))
        self.assertEqual(AUTHORITY.__source_sha256__, RUNNER.sha_file(AUTHORITY_PATH))
        self.assertEqual(manifest['test_sha256'], RUNNER.sha_file(Path(__file__)))
        manifest_sha = RUNNER.sha_file(MANIFEST_PATH)
        self.assertEqual(manifest_sha, self.plan['candidate_fingerprint'])
        self.assertEqual(manifest_sha, self.plan['candidate_manifest_sha256'])

    def test_frozen_plan_and_child_bindings_match(self):
        RUNNER.load_and_check(self.plan, self.ack, self.plan_hash, self.runner_hash)
        RUNNER.check_child_scope(self.ack)

    def test_candidate_fingerprint_is_bound_to_manifest_bytes(self):
        plan = copy.deepcopy(self.plan)
        plan['candidate_fingerprint'] = '0' * 64
        ack = copy.deepcopy(self.ack)
        ack['candidate_sha'] = plan['candidate_fingerprint']
        with self.assertRaisesRegex(RuntimeError, 'CANDIDATE_MANIFEST_FINGERPRINT_MISMATCH'):
            RUNNER.load_and_check(plan, ack, self.plan_hash, self.runner_hash)

    def test_child_budget_mismatch_fails_before_any_run(self):
        ack = copy.deepcopy(self.ack)
        ack['process_budget']['objdump_starts'] = 11
        with self.assertRaisesRegex(RuntimeError, 'CHILD_PROCESS_BUDGET_MISMATCH'):
            RUNNER.load_and_check(self.plan, ack, self.plan_hash, self.runner_hash)

    def test_plan_runtime_root_is_fixed_to_unique_run_root(self):
        plan = copy.deepcopy(self.plan)
        plan['runtime_root'] = '/tmp/some-other-directory'
        with self.assertRaisesRegex(RuntimeError, 'RUNTIME_ROOT_NOT_THE_UNIQUE_RUN_ROOT'):
            RUNNER.load_and_check(plan, self.ack, self.plan_hash, self.runner_hash)

    def test_zip_path_checks_include_directory_members_and_drive_paths(self):
        self.assertTrue(RUNNER.safe_member('root/bin/', is_dir=True))
        self.assertFalse(RUNNER.safe_member('../outside.exe'))
        self.assertFalse(RUNNER.safe_member('C:/outside.exe'))
        self.assertFalse(RUNNER.safe_member('root/../outside.exe'))


    def test_network_budget_matches_child_and_plan(self):
        self.ack['network_budget'] = self.plan['network_budget']
        RUNNER.load_and_check(self.plan, self.ack, self.plan_hash, self.runner_hash)
        self.ack['network_budget'] = dict(self.plan['network_budget'], max_redirects=3)
        with self.assertRaisesRegex(RuntimeError, 'CHILD_NETWORK_BUDGET_MISMATCH'):
            RUNNER.load_and_check(self.plan, self.ack, self.plan_hash, self.runner_hash)

    def test_network_read_uses_single_bounded_read_and_respects_cleanup_reserve(self):
        response = Mock()
        response.read1.return_value = b'partial'
        self.assertEqual(RUNNER.read_bounded_chunk(response, RUNNER.time.monotonic(), 64), b'partial')
        response.read1.assert_called_once_with(64)
        with self.assertRaisesRegex(TimeoutError, 'EXHAUSTED_BEFORE_NETWORK_READ'):
            RUNNER.read_bounded_chunk(response, RUNNER.time.monotonic() - 568.0, 64)
        self.assertEqual(response.read1.call_count, 1)

    def test_redirect_count_is_bounded(self):
        handler = RUNNER.PinnedGitHubRedirect()
        request = urllib.request.Request('https://github.com/a')
        handler.redirect_count = 2
        with self.assertRaisesRegex(RuntimeError, 'GITHUB_REDIRECT_BUDGET_EXCEEDED'):
            handler.redirect_request(request, None, 302, 'Found', {}, 'https://github.com/b')


    def test_redirect_closes_response_without_draining_its_body(self):
        class RedirectResponse:
            closed = False
            def close(self): self.closed = True
            def read(self, *args, **kwargs): raise AssertionError('redirect body must not be drained')
        handler = RUNNER.PinnedGitHubRedirect()
        handler.parent = Mock()
        handler.parent.open.return_value = 'followed-response'
        request = urllib.request.Request('https://github.com/archive.zip')
        request.timeout = 3
        response = RedirectResponse()
        result = handler.http_error_302(
            request, response, 302, 'Found', {'location': 'https://objects.githubusercontent.com/archive'})
        self.assertEqual(result, 'followed-response')
        self.assertTrue(response.closed)
        handler.parent.open.assert_called_once()
        self.assertEqual(handler.parent.open.call_args.kwargs['timeout'], 3)

    def test_bounded_dns_times_out_without_waiting_for_resolver(self):
        def stalled_resolver(*_args, **_kwargs):
            time.sleep(0.2)
            return []
        started = time.monotonic()
        with self.assertRaisesRegex(RUNNER.socket.timeout, 'DNS_RESOLUTION_DEADLINE_EXCEEDED'):
            RUNNER.bounded_getaddrinfo(stalled_resolver, 0.01, 'example.invalid', 443)
        self.assertLess(time.monotonic() - started, 0.1)

    def test_dns_result_caps_connect_fallbacks_to_one_per_family(self):
        items = [
            (RUNNER.socket.AF_INET6, 1, 6, '', ('::1', 443, 0, 0)),
            (RUNNER.socket.AF_INET6, 1, 6, '', ('::2', 443, 0, 0)),
            (RUNNER.socket.AF_INET, 1, 6, '', ('127.0.0.1', 443)),
            (RUNNER.socket.AF_INET, 1, 6, '', ('127.0.0.2', 443)),
        ]
        bounded = RUNNER.bounded_getaddrinfo(lambda *_a, **_k: items, 0.1, 'example.invalid', 443)
        self.assertEqual(len(bounded), 2)
        self.assertEqual([item[0] for item in bounded], [RUNNER.socket.AF_INET6, RUNNER.socket.AF_INET])

    def test_http_error_response_is_closed_before_propagation(self):
        class ErrorResponse:
            closed = False
            def close(self): self.closed = True
        response = ErrorResponse()
        error = urllib.error.HTTPError('https://github.com/archive.zip', 503, 'Unavailable', {}, response)
        opener = Mock()
        opener.open.side_effect = error
        with self.assertRaises(urllib.error.HTTPError):
            RUNNER.open_response(opener, urllib.request.Request('https://github.com/archive.zip'), 3)
        self.assertTrue(response.closed)

    def test_pinned_opener_uses_only_exact_loopback_proxy(self):
        handler = RUNNER.PinnedGitHubRedirect()
        opener = RUNNER.build_pinned_opener(handler)
        proxies = [item for item in opener.handlers if isinstance(item, urllib.request.ProxyHandler)]
        self.assertEqual(len(proxies), 1)
        self.assertEqual(proxies[0].proxies, {'http': 'http://127.0.0.1:10808', 'https': 'http://127.0.0.1:10808'})

    def test_force_proxy_routing_clears_bypass_without_reading_config(self):
        with patch.dict(RUNNER.os.environ, {'NO_PROXY': 'github.com', 'no_proxy': 'github.com'}):
            RUNNER.force_pinned_proxy_for_process()
            self.assertEqual(RUNNER.os.environ['NO_PROXY'], '')
            self.assertEqual(RUNNER.os.environ['no_proxy'], '')

    def test_terminal_json_is_exclusive_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'terminal.json'
            RUNNER.write_json(path, {'value': 1})
            with self.assertRaises(FileExistsError):
                RUNNER.write_json(path, {'value': 2})
            self.assertEqual(json.loads(path.read_text()), {'value': 1})



class PeImportProcessAccountingTests(unittest.TestCase):
    def test_receipt_initializes_attempt_and_success_counters(self):
        receipt = RUNNER.new_terminal_receipt({}, 'a' * 64, 'b' * 64)
        self.assertEqual(receipt['objdump_start_attempts'], 0)
        self.assertEqual(receipt['objdump_starts'], 0)
        self.assertEqual(receipt['process_starts']['objdump'], 0)

    def test_failed_popen_counts_attempt_but_not_started_process(self):
        receipt = {'objdump_start_attempts': 0, 'objdump_starts': 0, 'process_starts': {'objdump': 0}}
        with patch.object(RUNNER.subprocess, 'Popen', side_effect=OSError('mock launch failure')):
            with self.assertRaisesRegex(OSError, 'mock launch failure'):
                RUNNER.start_objdump_process(['objdump', '-p', 'x.exe'], receipt, None, None)
        self.assertEqual(receipt['objdump_start_attempts'], 1)
        self.assertEqual(receipt['objdump_starts'], 0)
        self.assertEqual(receipt['process_starts']['objdump'], 0)

    def test_successful_popen_counts_attempt_and_started_process(self):
        receipt = {'objdump_start_attempts': 0, 'objdump_starts': 0, 'process_starts': {'objdump': 0}}
        process = Mock()
        with patch.object(RUNNER.subprocess, 'Popen', return_value=process):
            self.assertIs(RUNNER.start_objdump_process(['objdump', '-p', 'x.exe'], receipt, None, None), process)
        self.assertEqual(receipt['objdump_start_attempts'], 1)
        self.assertEqual(receipt['objdump_starts'], 1)
        self.assertEqual(receipt['process_starts']['objdump'], 1)


if __name__ == '__main__':
    unittest.main()
