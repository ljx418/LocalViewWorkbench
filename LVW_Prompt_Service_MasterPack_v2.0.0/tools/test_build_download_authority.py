"""Bounded tests for the additive build-only download byte ledger."""
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from tools import local_program_authority as authority


class BuildDownloadAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        reports = self.root / 'reports'
        reports.mkdir()

        parent_request = json.loads((authority.ROOT / authority.REQUEST).read_text())
        parent_request_path = self.root / authority.REQUEST
        parent_request_path.parent.mkdir(parents=True, exist_ok=True)
        parent_request_path.write_text(json.dumps(parent_request))
        parent_approval = json.loads((authority.ROOT / authority.APPROVAL).read_text())
        (self.root / authority.APPROVAL).write_text(json.dumps(parent_approval))

        complete = json.loads((authority.ROOT / authority.COMPLETE_REQUEST).read_text())
        complete['existing_program_approval_sha256'] = authority.digest(self.root / authority.APPROVAL)
        complete['build_only_dependency_acquisition']['aggregate_download_bytes_limit'] = 150
        complete_path = self.root / authority.COMPLETE_REQUEST
        complete_path.parent.mkdir(parents=True, exist_ok=True)
        complete_path.write_text(json.dumps(complete))
        grant = {
            'status': 'ACTIVE', 'decision': 'APPROVED', 'granted_by': 'project_owner',
            'authorization_id': 'AUTH-PROGRAM-V1-COMPLETE-03',
            'request_sha256': authority.digest(complete_path),
        }
        (self.root / authority.COMPLETE_APPROVAL).write_text(json.dumps(grant))

        receipt = {
            'schema': 'lvw.r0.build-dependency-acquisition-receipt/1',
            'receipt_id': 'legacy-download-01',
            'status': 'DOWNLOADED_AND_HASH_VERIFIED_STATIC_INVENTORY_ONLY',
            'authorization': {
                'approval': authority.COMPLETE_APPROVAL,
                'request': authority.COMPLETE_REQUEST,
                'request_sha256': authority.digest(complete_path),
            },
            'artifact': {'observed_size_bytes': 50, 'expected_sha256': 'a' * 64},
            'observed': {'downloaded_bytes': 50, 'archive_sha256': 'a' * 64},
            'temporary_cleanup': {
                'download_cache_removed': True,
                'extracted_binary_directory_removed': True,
            },
        }
        prior = self.root / 'reports' / 'prior' / 'download-receipt.json'
        prior.parent.mkdir(parents=True)
        prior.write_text(json.dumps(receipt))
        receipt_rel = str(prior.relative_to(self.root)).replace('\\', '/')
        index_path = prior.parent / 'evidence-index.json'
        index = {'files': [{'path': receipt_rel, 'bytes': prior.stat().st_size,
                            'sha256': hashlib.sha256(prior.read_bytes()).hexdigest()}]}
        index_path.write_text(json.dumps(index))
        index_rel = str(index_path.relative_to(self.root)).replace('\\', '/')
        review_path = prior.parent / 'review.md'
        review_path.write_text('Independent review accepted the bounded historical receipt.\n')
        review_receipt_path = prior.parent / 'review-receipt.json'
        review_receipt = {
            'decision': 'ACCEPT_BOUNDED_EVIDENCE_ONLY_R0_OPEN_1_OF_2',
            'review_sha256': hashlib.sha256(review_path.read_bytes()).hexdigest(),
            'inputs': [{'path': index_rel, 'sha256': hashlib.sha256(index_path.read_bytes()).hexdigest()}],
        }
        review_receipt_path.write_text(json.dumps(review_receipt))
        self.legacy_anchor = {
            'receipt_path': receipt_rel,
            'receipt_sha256': hashlib.sha256(prior.read_bytes()).hexdigest(),
            'receipt_id': 'legacy-download-01',
            'bytes': 50,
            'artifact_sha256': 'a' * 64,
            'index_path': index_rel,
            'index_sha256': hashlib.sha256(index_path.read_bytes()).hexdigest(),
            'review_receipt_path': str(review_receipt_path.relative_to(self.root)).replace('\\', '/'),
            'review_receipt_sha256': hashlib.sha256(review_receipt_path.read_bytes()).hexdigest(),
            'review_path': str(review_path.relative_to(self.root)).replace('\\', '/'),
            'review_sha256': hashlib.sha256(review_path.read_bytes()).hexdigest(),
        }
        self.ledger = self.root / 'runtime' / 'program02.sqlite'
        self.scope = {
            'url': 'https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/tag/archive.zip',
            'artifact_sha256': 'b' * 64,
            'max_bytes': 100,
            'purpose': 'FFmpeg required build/test dependency',
        }

    def reserve_download(self, run='download-01', *, byte_cap=100, scope=None):
        budget = {'downloads': 1, 'download_bytes': byte_cap}
        with patch.object(authority, 'ROOT', self.root), patch.object(
                authority, 'LEGACY_BUILD_DOWNLOAD_IMPORTS', (self.legacy_anchor,)), patch.object(
                authority, 'LEGACY_BUILD_DOWNLOAD_RECONCILIATION', None):
            authority.reserve(run, 'R0', budget, 100, False, ledger=self.ledger,
                              root=self.root, download_scope=scope or dict(self.scope, max_bytes=byte_cap))

    def make_child(self, run='download-01'):
        path = self.root / (run + '.json')
        scope = dict(self.scope)
        scope['max_bytes'] = 100
        data = {
            'authorization_id': 'AUTH-PROGRAM-V1-COMPLETE-03',
            'program': authority.COMPLETE_APPROVAL,
            'program_sha256': authority.digest(self.root / authority.COMPLETE_APPROVAL),
            'budget_ledger': str(self.ledger.resolve()),
            'run_id': run,
            'budget': {'downloads': 1, 'download_bytes': 100},
            'download_scope': scope,
        }
        path.write_text(json.dumps(data))
        authority.bind(run, path, ledger=self.ledger)
        return path

    def test_imports_prior_bytes_and_rejects_aggregate_overflow(self):
        self.reserve_download(byte_cap=100)
        with self.assertRaisesRegex(ValueError, 'aggregate build download byte allowance exhausted'):
            self.reserve_download('download-02', byte_cap=1)
        with authority.transaction(self.ledger) as db:
            self.assertEqual(db.execute('SELECT SUM(bytes) FROM imported_build_downloads').fetchone()[0], 50)
            self.assertEqual(db.execute('SELECT download_cap FROM children WHERE run=?',
                                        ('download-01',)).fetchone()[0], 100)

    def test_tampered_legacy_receipt_is_rejected_before_first_import(self):
        path = self.root / self.legacy_anchor['receipt_path']
        receipt = json.loads(path.read_text())
        receipt['observed']['downloaded_bytes'] = 1
        receipt['artifact']['observed_size_bytes'] = 1
        path.write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError, 'pinned SHA-256 anchors'):
            self.reserve_download()
        self.assertTrue(self.ledger.exists())
        with authority.transaction(self.ledger) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM children').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM imported_build_downloads').fetchone()[0], 0)

    def test_download_requires_exact_scope_and_parent_route(self):
        with self.assertRaises(ValueError):
            self.reserve_download(scope={**self.scope, 'url': 'http://github.com/x'})
        with self.assertRaises(ValueError):
            self.reserve_download(scope={**self.scope, 'artifact_sha256': 'bad'})
        with self.assertRaises(ValueError):
            self.reserve_download(scope={**self.scope, 'max_bytes': 99})

    def test_child_binding_single_start_and_byte_settlement(self):
        self.reserve_download()
        child = self.make_child()
        with patch.object(authority, 'ROOT', self.root):
            result = authority.begin_build_download(child, ledger=self.ledger)
        self.assertEqual(result['max_bytes'], 100)
        with patch.object(authority, 'ROOT', self.root):
            with self.assertRaises(ValueError):
                authority.begin_build_download(child, ledger=self.ledger)
        settled = authority.settle_build_download('download-01', 90, 'c' * 64, ledger=self.ledger)
        self.assertFalse(settled['matches_expected_sha256'])
        self.assertEqual(authority.settle('download-01', 0, ledger=self.ledger)['actual_model_actions'], 0)
        self.reserve_download('download-02', byte_cap=10)
        with self.assertRaisesRegex(ValueError, 'aggregate build download byte allowance exhausted'):
            self.reserve_download('download-03', byte_cap=11)

    def test_unresolved_started_download_cannot_settle(self):
        self.reserve_download()
        child = self.make_child()
        with patch.object(authority, 'ROOT', self.root):
            authority.begin_build_download(child, ledger=self.ledger)
        with self.assertRaisesRegex(ValueError, 'must be reconciled'):
            authority.settle('download-01', 0, ledger=self.ledger)
        authority.close_retaining_reservation('download-01', ledger=self.ledger)
        with authority.transaction(self.ledger) as db:
            row = db.execute('SELECT active,download_cap FROM children WHERE run=?',
                             ('download-01',)).fetchone()
            self.assertEqual((row['active'], row['download_cap']), (2, 100))

    def test_existing_program02_ledger_migrates_additively(self):
        self.ledger.parent.mkdir(parents=True)
        db = sqlite3.connect(self.ledger)
        db.execute('CREATE TABLE children (run TEXT PRIMARY KEY, stage TEXT, cap INTEGER, seconds INTEGER, '
                   'full INTEGER, cpu INTEGER, starts TEXT, issued REAL, expires REAL, calls INTEGER DEFAULT 0, '
                   'checkpoint INTEGER DEFAULT 0, active INTEGER DEFAULT 1, elapsed INTEGER DEFAULT 0, '
                   'child_path TEXT, child_hash TEXT, bindings_path TEXT, bindings_hash TEXT)')
        db.commit(); db.close()
        with authority.transaction(self.ledger) as db:
            columns = {row['name'] for row in db.execute('PRAGMA table_info(children)')}
            self.assertTrue({'download_cap', 'download_actual', 'download_scope_hash',
                             'download_started', 'download_sha256',
                             'download_expected_sha256'}.issubset(columns))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM children').fetchone()[0], 0)

    def test_historical_downloads_conservatively_import_all_pinned_evidence(self):
        self.ledger.parent.mkdir(parents=True)
        actual_request = json.loads((authority.ROOT / authority.COMPLETE_REQUEST).read_text())
        with authority.transaction(self.ledger) as db:
            total = authority._legacy_build_download_bytes(authority.ROOT, actual_request, db)
            self.assertEqual(total, 249132249)
        with authority.transaction(self.ledger) as db:
            total = authority._legacy_build_download_bytes(authority.ROOT, actual_request, db)
            self.assertEqual(total, 249132249)
            rows = list(db.execute('SELECT receipt_id,bytes FROM imported_build_downloads'))
            self.assertEqual(len(rows), 2)
            self.assertEqual(sum(row['bytes'] for row in rows), 249132249)


if __name__ == '__main__':
    unittest.main()
