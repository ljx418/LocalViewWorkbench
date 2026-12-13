"""Zero-process production-path checks for the S3 video residue owner.

The guarded S3 runner must be installed before importing this module.  These
tests create only fresh temporary directories and never contact a service.
"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from tools.v0_s2_driver import base
from tools.v0_s2_runtime import NativeRuntime
from tools.v0_s2_checkpoint_oracles import EvidenceError
from unittest.mock import patch


class VideoSnapshotResidueTests(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory(prefix="lvw-s3-residue-")
        self.root = Path(self._tmp.name) / "run"
        (self.root / "temp").mkdir(parents=True)
        args = SimpleNamespace(max_public_submissions=1, max_native_clock_reads=1)
        self.driver = NativeRuntime(args, {"owned_run_root": str(self.root)})
        self.driver.bind_video_snapshot_root(self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def test_empty_directory_is_observed_only_after_binding(self):
        result = self.driver.video_snapshot_residue()
        self.assertEqual(result["status"], "OBSERVED_EMPTY")
        self.assertEqual(result["entry_count"], 0)
        self.assertEqual(result["residue_count"], 0)
        self.assertTrue(result["read_only"])

    def test_matching_residue_is_reported_without_deletion(self):
        residue = self.root / "temp" / "lvw-video-sample"
        residue.mkdir()
        result = self.driver.video_snapshot_residue()
        self.assertEqual(result["status"], "OBSERVED_RESIDUES")
        self.assertEqual(result["residues"][0]["name"], residue.name)
        self.assertTrue(residue.is_dir())

    def test_entry_limit_exact_and_one_over(self):
        temp = self.root / "temp"
        for i in range(512):
            (temp / f"ordinary-{i:03d}").touch()
        self.assertEqual(self.driver.video_snapshot_residue()["entry_count"], 512)
        (temp / "ordinary-over").touch()
        with self.assertRaises(base.StopProbe):
            self.driver.video_snapshot_residue()

    def test_residue_limit_exact_and_one_over(self):
        temp = self.root / "temp"
        for i in range(256):
            (temp / f"lvw-video-{i:03d}").touch()
        self.assertEqual(self.driver.video_snapshot_residue()["residue_count"], 256)
        (temp / "lvw-video-over").touch()
        with self.assertRaises(base.StopProbe):
            self.driver.video_snapshot_residue()

    def test_missing_temp_is_unknown_not_empty(self):
        (self.root / "temp").rmdir()
        with self.assertRaises(base.StopProbe):
            self.driver.video_snapshot_residue()

    def test_replaced_root_identity_is_rejected(self):
        old = self.root.with_name("run-old")
        self.root.rename(old)
        self.root.mkdir()
        (self.root / "temp").mkdir()
        with self.assertRaises(base.StopProbe):
            self.driver.video_snapshot_residue()

    @unittest.skipUnless(hasattr(os, "symlink"), "symlink creation is unavailable")
    def test_matching_symlink_is_rejected(self):
        target = self.root / "outside"
        target.mkdir()
        link = self.root / "temp" / "lvw-video-link"
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"symlink creation unavailable: {type(error).__name__}")
        with self.assertRaises(base.StopProbe):
            self.driver.video_snapshot_residue()


class FirstProfileBindingTests(unittest.TestCase):
    def setUp(self):
        import hashlib
        from tools.v0_s3_coordinator import S3InstalledRuntimeFactory
        self.factory = object.__new__(S3InstalledRuntimeFactory)
        self.factory._budget_binding = {"path": "/tmp/s3-binding.json", "sha256": "a" * 64}
        self.run_id = "s3-offline-test-01"
        self.candidate = "b" * 40
        self.child = "c" * 64
        self.model = "d" * 64
        self.child_binding = {
            "run_id": self.run_id,
            "candidate_sha": self.candidate,
            "child_sha256": self.child,
            "model_digest": self.model,
            "stage_id": "V0-S3",
        }
        self.proof = {"candidate_sha": self.candidate, "complete_rehash": True,
                      "manifest_sha256": "e" * 64}
        self.source = {"candidate_sha": self.candidate,
                       "file_sha256": {"tools/s3_asset_inventory.py": hashlib.sha256(
                           Path(__file__).with_name("s3_asset_inventory.py").read_bytes()
                       ).hexdigest()}}

    def call_provider(self, **changes):
        values = dict(run_id=self.run_id, candidate_sha=self.candidate,
            authorization_sha256=self.child, model_digest=self.model,
            stage_label="default", owned_run_root="/tmp/owned-run",
            binding_proof=self.proof, source_identity=self.source,
            tool_sha256={"python": "1" * 64})
        values.update(changes)
        return self.factory._provide_budget_binding(**values)

    def test_exact_child_is_revalidated_and_reference_preserved(self):
        with patch("tools.v0_s3_coordinator.program_budget.load_binding",
                   return_value=(self.child_binding, "a" * 64)), \
             patch("tools.v0_s3_coordinator.program_budget.validate_config",
                   return_value=self.child_binding):
            self.assertEqual(self.call_provider(), self.factory._budget_binding)

    def test_wrong_candidate_is_refused(self):
        with self.assertRaises(EvidenceError):
            self.call_provider(candidate_sha="0" * 40)

    def test_unbound_inventory_source_is_refused(self):
        self.source = {"candidate_sha": self.candidate, "file_sha256": {}}
        with self.assertRaises(EvidenceError):
            self.call_provider()

    def test_wrong_bound_child_is_refused(self):
        wrong = dict(self.child_binding, run_id="another-run")
        with patch("tools.v0_s3_coordinator.program_budget.load_binding",
                   return_value=(wrong, "a" * 64)), \
             patch("tools.v0_s3_coordinator.program_budget.validate_config",
                   return_value=wrong):
            with self.assertRaises(EvidenceError):
                self.call_provider()


class FirstProfileWritePathTests(unittest.TestCase):
    """Drive the inherited production _prepare branch with a zero-service fake."""

    def make_factory(self, directory, *, warm):
        from tools.v0_s3_coordinator import S3InstalledRuntimeFactory
        from tools.v0_s2_stage_runtime import TOOL_KEYS
        from LVW_V0_RuntimePatch.custom_nodes.lvw_v0_bridge import resource_policy

        factory = object.__new__(S3InstalledRuntimeFactory)
        factory.directory = Path(directory).resolve()
        factory.run_id = "warm-component-01" if warm else "s3-first-write-default-01"
        factory.candidate = "b" * 40
        factory.auth = "c" * 64
        factory.model = resource_policy.MODEL_DIGEST
        factory.paths = {key: Path(directory) / (key + ".exe") for key in TOOL_KEYS}
        factory.digests = {key: "a" * 64 for key in TOOL_KEYS}
        artifacts = {
            "tools/v0_s2_browser_acceptance.cjs": "1" * 64,
            "tools/v0_s2_browser_policy.cjs": "2" * 64,
            "LVW_V0_RuntimePatch/workflows/video_reverse_prompt_v0.ui.json": "3" * 64,
        }
        import hashlib
        inventory_path = Path(__file__).with_name("s3_asset_inventory.py")
        factory.source_identity = {
            "candidate_sha": factory.candidate,
            "execution_artifact_sha256": artifacts,
            "file_sha256": {"tools/s3_asset_inventory.py": hashlib.sha256(
                inventory_path.read_bytes()).hexdigest()},
        }
        fixture = {"path": "fixture.bin", "sha256": "4" * 64, "bytes": 1}
        factory.samples = {"image": {"path": "image.png", **fixture},
                           "video": {"path": "video.mp4", **fixture}}
        factory.plan = {"categories": {"tracking": fixture}, "negatives": {}}
        factory.component_scope = (
            "DIRECTED_WARM_COMPONENT_DEPENDENCIES_NOT_FULL_STAGE_SEAL" if warm else None
        )
        factory.used = set()
        factory.contexts = {}
        factory.evidence = {}
        factory.user_roots = {}
        factory.manifest = None
        factory.write_events = []
        factory.binding_ref = {"path": str(Path(directory) / "budget-binding.json"),
                               "sha256": "5" * 64}
        factory._budget_binding = dict(factory.binding_ref)

        class Archive:
            def register(self, *_args):
                return None

            def lease(self, *_args):
                return None

        factory.archive = Archive()
        factory.authorize = lambda *_args: None
        proof = {
            "binding_scope": factory.component_scope,
            "complete_rehash": True,
            "candidate_sha": factory.candidate,
            "manifest_sha256": "6" * 64,
            "tool_bindings": {
                key: {"path": str(path), "sha256": factory.digests[key]}
                for key, path in factory.paths.items()
            },
        }
        factory.verify_complete = lambda: proof
        factory.guard_critical = lambda: {}

        actual_provider = factory._provide_budget_binding

        def provide(**kwargs):
            factory.write_events.append(("provider", kwargs["stage_label"],
                                         kwargs["candidate_sha"], kwargs["owned_run_root"]))
            return actual_provider(**kwargs)

        factory.s3_budget_binding_provider = provide
        factory._preparation_boundary = lambda: None

        def allocate(label):
            import tempfile
            root = Path(tempfile.mkdtemp(prefix="prepare-" + label + "-",
                                         dir=factory.directory)).resolve()
            factory.write_events.append(("allocate", label, str(root)))
            return root

        def prepare_directories(root, _label):
            for name in ("input", "output", "temp", "custom_nodes"):
                (root / name).mkdir()

        def start_runtime(args, evidence):
            class Driver:
                def __init__(self):
                    self.args = args
                    self.evidence = evidence
                    self.warm_benchmark = warm
                    self.submissions = 0
                    self.resource_observer = None
                    self.owned_listener_evidence = {
                        "8191": {"lineage_proven": True},
                        "11434": {"lineage_proven": True},
                    }

                def preflight(self):
                    return {"max_used_mib": 1}

                def _powershell(self, _command):
                    # Match Get-CimInstance's FreePhysicalMemory KiB unit;
                    # production converts to MiB by dividing by 1024.
                    return "4194304"

                def start_ollama(self, _path):
                    return None

                def no_cloud_remote_gate(self):
                    return {"network_policy": "LOOPBACK_ONLY"}

                def verify_model(self):
                    return {"model": resource_policy.MODEL_TAG,
                            "digest": resource_policy.MODEL_DIGEST}

                def start_comfy(self, root, _path):
                    (root / "user").mkdir()

                def registry(self):
                    factory.write_events.append(("registry",))
                    return {name: {"available": True}
                            for name in (
                                "LVWControlledImageInput", "LVWImagePromptBridge",
                                "LVWManualPromptOwner", "LVWDraftStateOwner",
                                "LVWVideoPromptOwner", "LVWControlledVideoInput",
                            )}

                def bind_video_snapshot_root(self, root):
                    factory.write_events.append(("bind-root", str(root)))
                    return {"status": "BOUND"}

                def write_native_binding(self, root, **kwargs):
                    factory.write_events.append(("write-native", dict(kwargs)))
                    return {"profile": "native", "expires_at": 4102444800, **kwargs}

                def write_warm_binding(self, root, **kwargs):
                    factory.write_events.append(("write-warm", dict(kwargs)))
                    return {"profile": "warm", "expires_at": 4102444800, **kwargs}

                def start_sampler(self, *_args, **_kwargs):
                    self.resource_observer = lambda: None
                    return object()

                def ownership_summary(self):
                    return self.owned_listener_evidence

            return Driver()

        factory._allocate_preparation_root = allocate
        factory._prepare_directories = prepare_directories
        factory._deploy = lambda _root: None
        factory._copy = lambda source, target, expected, **_kwargs: {
            "reference": Path(target).name,
            "sha256": expected["sha256"],
            "bytes": expected["bytes"],
        }
        factory._references = lambda _driver, _root: {"tracking": "tracking.png"}
        factory._user_root = lambda _driver, root: {"pid": 123, "root": str(root)}
        factory._persist_preparation_evidence = lambda *_args: None
        factory._persist_preparation_failure = lambda *_args: self.fail(
            "unexpected preparation failure"
        )
        return factory, start_runtime

    def _assert_first_write(self, *, warm):
        import tempfile
        from unittest.mock import patch
        from tools.v0_s2_stage_runtime import StageRuntimeFactory

        with tempfile.TemporaryDirectory(prefix="lvw-s3-first-write-") as directory:
            factory, start_runtime = self.make_factory(directory, warm=warm)
            label = "warm" if warm else "default"
            write_kind = "write-warm" if warm else "write-native"
            child_binding = {
                "run_id": factory.run_id,
                "candidate_sha": factory.candidate,
                "child_sha256": factory.auth,
                "model_digest": factory.model,
                "stage_id": "V0-S3",
            }
            with patch("tools.v0_s2_stage_runtime.NativeRuntime",
                       side_effect=lambda args, evidence: start_runtime(args, evidence)), \
                    patch("tools.v0_s3_coordinator.program_budget.load_binding",
                          return_value=(child_binding, "7" * 64)), \
                    patch("tools.v0_s3_coordinator.program_budget.validate_config",
                          return_value=child_binding):
                context = StageRuntimeFactory._prepare(factory, warm)

            events = factory.write_events
            writes = [event for event in events if event[0] == write_kind]
            self.assertEqual(len(writes), 1)
            self.assertEqual(writes[0][1]["s3_budget_binding"], factory.binding_ref)
            self.assertEqual(writes[0][1]["candidate_sha"], factory.candidate)
            self.assertEqual(writes[0][1]["authorization_sha256"], factory.auth)
            self.assertLess(next(i for i, e in enumerate(events) if e[0] == "registry"),
                            next(i for i, e in enumerate(events) if e[0] == "provider"))
            self.assertLess(next(i for i, e in enumerate(events) if e[0] == "provider"),
                            next(i for i, e in enumerate(events) if e[0] == "bind-root"))
            self.assertLess(next(i for i, e in enumerate(events) if e[0] == "bind-root"),
                            next(i for i, e in enumerate(events) if e[0] == write_kind))
            self.assertEqual(context.binding["profile"], "warm" if warm else "native")

    def test_default_s3_reference_reaches_first_native_profile_write(self):
        self._assert_first_write(warm=False)

    def test_warm_s3_reference_reaches_first_warm_profile_write(self):
        self._assert_first_write(warm=True)


class S3TwelveKeyAggregatorTests(unittest.TestCase):
    def setUp(self):
        from tools.v0_s3_coordinator import (
            AGGREGATE_RECEIPT_KIND, S3_RECEIPT_NAMES,
            aggregate_twelve_keys,
        )
        self.aggregate = aggregate_twelve_keys
        self.receipt_names = S3_RECEIPT_NAMES
        self.kind = AGGREGATE_RECEIPT_KIND
        self.binding = {"run_id": "s3-aggregate-test-01", "candidate_sha": "a" * 40,
                        "authorization_sha256": "c" * 64}

    def complete_receipts(self):
        receipts = {
            name: {"kind": self.kind, "status": "PASS",
                   "run_id": self.binding["run_id"],
                   "candidate_sha": self.binding["candidate_sha"],
                   "authorization_sha256": self.binding["authorization_sha256"],
                   "stage_pass_claim": False}
            for name in self.receipt_names
        }
        receipts["a06_isolation"]["real_isolation"] = True
        receipts["independent_score"]["independent"] = True
        receipts["cleanup"]["cleanup_proven"] = True
        return receipts

    def test_fixed_twelve_keys_only_pass_from_bound_typed_receipts(self):
        from tools.v0_s3_coordinator import S3_CASES
        summary = self.aggregate(receipts=self.complete_receipts(), binding=self.binding)
        self.assertEqual(set(summary["keys"]), set(S3_CASES))
        self.assertEqual((summary["key_count"], summary["pass_count"],
                          summary["not_run_count"]), (12, 12, 0))
        self.assertTrue(summary["cleanup_proven"])
        self.assertFalse(summary["stage_pass_claim"])
        self.assertFalse(summary["product_gate0"])

    def test_missing_cleanup_or_independent_score_cannot_pass(self):
        receipts = self.complete_receipts()
        del receipts["cleanup"]
        receipts["independent_score"]["independent"] = False
        summary = self.aggregate(receipts=receipts, binding=self.binding)
        self.assertNotEqual(summary["keys"]["V0-A01"]["status"], "PASS")
        self.assertNotEqual(summary["keys"]["V0-A11"]["status"], "PASS")
        self.assertFalse(summary["cleanup_proven"])

    def test_prior_s2_case_map_cannot_fill_s3_receipts(self):
        old_s2 = {f"V0-A{i:02d}": "PASS" for i in (1, 2, 3, 4, 5, 7, 8, 9, 10)}
        with self.assertRaises(EvidenceError):
            self.aggregate(receipts=old_s2, binding=self.binding)

    def test_wrong_candidate_receipt_is_never_green(self):
        receipts = self.complete_receipts()
        receipts["image_input"]["candidate_sha"] = "b" * 40
        summary = self.aggregate(receipts=receipts, binding=self.binding)
        self.assertEqual(summary["keys"]["V0-A01"]["status"], "FAIL")
        self.assertIn("image_input:BINDING_MISMATCH",
                      summary["keys"]["V0-A01"]["reasons"])

    def test_wrong_child_authorization_receipt_is_never_green(self):
        receipts = self.complete_receipts()
        receipts["image_input"]["authorization_sha256"] = "d" * 64
        summary = self.aggregate(receipts=receipts, binding=self.binding)
        self.assertEqual(summary["keys"]["V0-A01"]["status"], "FAIL")
        self.assertIn("image_input:BINDING_MISMATCH",
                      summary["keys"]["V0-A01"]["reasons"])


class ParentOriginalEvidenceTests(unittest.TestCase):
    @staticmethod
    def _verified_supervisor(terminal):
        from types import SimpleNamespace
        from tools.v0_s3_supervisor import ParentSupervisor, SupervisionProtocol

        supervisor = ParentSupervisor.__new__(ParentSupervisor)
        protocol = SupervisionProtocol(run_id="s3-parent-originals-test-01",
            candidate_sha="a" * 40, authorization_sha256="b" * 64,
            row_plan=[{"ordinal": i, "asset_id": f"SYN-{i:02d}"}
                      for i in range(1, 17)])
        protocol.terminal = True
        protocol.row_finished = set(range(1, 17))
        supervisor.protocol = protocol
        supervisor.process = SimpleNamespace(poll=lambda: 0, returncode=0)
        supervisor.terminal_receipt = terminal
        supervisor._terminal_verified = True
        return supervisor

    def _sealed_owner(self, root, *, seal=True):
        import hashlib
        import json
        from tools.v0_s3_coordinator import ParentOriginalEvidence
        from tools.v0_s3_quality_phase import (
            QD_RECEIPT_KIND, SOURCE_PLAN_SCHEMA_VERSION,
        )

        root = Path(root)
        (root / "temp/s3-quality/rows/SYN-01").mkdir(parents=True)
        rows = []
        plan_rows = []
        canonical_rows = []
        for ordinal in range(1, 17):
            raw = f"source-{ordinal}".encode()
            asset_id = f"SYN-{ordinal:02d}"
            source_sha256 = hashlib.sha256(raw).hexdigest()
            path = str(root / "input" / f"{ordinal:02d}.bin")
            identity = [10, ordinal, len(raw), ordinal + 100, ordinal + 200]
            row = {"ordinal": ordinal, "asset_id": asset_id,
                         "media_kind": "image" if ordinal <= 10 else "video",
                         "source_sha256": source_sha256,
                         "source_bytes": len(raw),
                         "input_reference": f"input/{ordinal:02d}.bin"}
            rows.append(row)
            plan_rows.append({**row, "path": path, "identity": identity})
            canonical_row = {**row, "source_evidence":
                             {"path": path, "identity": identity}}
            canonical_row["raw_artifact"] = (
                "rows/SYN-01/raw.txt" if ordinal == 1 else None)
            canonical_rows.append(canonical_row)
        source_plan_raw = json.dumps({
            "schema_version": SOURCE_PLAN_SCHEMA_VERSION,
            "run_id": "s3-parent-originals-test-01",
            "candidate_sha": "a" * 40,
            "authorization_sha256": "b" * 64,
            "projection_sha256": "c" * 64,
            "rows": plan_rows,
        }, sort_keys=True, separators=(",", ":")).encode()
        (root / "temp/s3-quality/qd-source-plan.json").write_bytes(source_plan_raw)
        (root / "temp/s3-quality/rows/SYN-01/raw.txt").write_bytes(b"raw response")
        canonical = {
            "kind": QD_RECEIPT_KIND,
            "run_id": "s3-parent-originals-test-01",
            "candidate_sha": "a" * 40,
            "authorization_sha256": "b" * 64,
            "projection_sha256": "c" * 64,
            "run_root": str(root),
            "published_as": "qd-receipt.json",
            "receipt_persisted": True,
            "terminal_status": "TERMINAL_RECEIPT_PERSISTED",
            "source_plan": {"path": "qd-source-plan.json",
                             "bytes": len(source_plan_raw),
                             "sha256": hashlib.sha256(source_plan_raw).hexdigest(),
                             "schema_version": SOURCE_PLAN_SCHEMA_VERSION,
                             "rows": 16},
            "rows": canonical_rows,
        }
        canonical_raw = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
        (root / "temp/s3-quality/qd-receipt.json").write_bytes(canonical_raw)
        owner = ParentOriginalEvidence(
            run_id="s3-parent-originals-test-01", candidate_sha="a" * 40,
            child_sha256="b" * 64, root=root, projection_sha256="c" * 64)
        owner.seal_plan(rows)
        info = root.stat()
        owner.seal_root([info.st_dev, info.st_ino])
        terminal = {"reference": "temp/s3-quality/qd-receipt.json",
                    "bytes": len(canonical_raw),
                    "sha256": hashlib.sha256(canonical_raw).hexdigest(),
                    "read_by_parent": True}
        if seal:
            owner.seal_originals(
                canonical="temp/s3-quality/qd-receipt.json",
                source_plan="temp/s3-quality/qd-source-plan.json",
                raw=["temp/s3-quality/rows/SYN-01/raw.txt"])
        return owner, terminal

    def test_parent_originals_manifest_rechecks_actual_root_files(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as directory:
            owner, _terminal = self._sealed_owner(directory)
            manifest = owner.manifest()
            self.assertEqual(manifest["kind"], "lvw.s3-parent-originals/1")
            self.assertEqual(manifest["row_count"], 16)
            self.assertEqual(len(manifest["reverification"]["checked"]), 3)
            self.assertFalse(manifest["stage_pass_claim"])

    def test_quality_output_seal_consumes_parent_verified_canonical_source_plan_and_raw(self):
        from tempfile import TemporaryDirectory
        from tools.v0_s3_coordinator import seal_parent_quality_outputs
        with TemporaryDirectory() as directory:
            owner, terminal = self._sealed_owner(directory, seal=False)
            manifest = seal_parent_quality_outputs(evidence=owner,
                supervisor=self._verified_supervisor(terminal))
            self.assertEqual(manifest["kind"], "lvw.s3-parent-originals/1")
            self.assertEqual(len(manifest["originals"]["raw"]), 1)
            self.assertEqual(manifest["originals"]["canonical"][0]["sha256"],
                             terminal["sha256"])

    def test_quality_output_seal_rejects_unowned_terminal_document(self):
        from tempfile import TemporaryDirectory
        from tools.v0_s2_checkpoint_oracles import EvidenceError
        from tools.v0_s3_coordinator import seal_parent_quality_outputs
        with TemporaryDirectory() as directory:
            owner, terminal = self._sealed_owner(directory, seal=False)
            with self.assertRaises(EvidenceError):
                seal_parent_quality_outputs(evidence=owner, supervisor=terminal)

    def test_summary_consumes_parent_manifest_and_preserves_non_gate_status(self):
        from tempfile import TemporaryDirectory
        from tools.v0_s3_coordinator import (
            AGGREGATE_RECEIPT_KIND, S3_RECEIPT_NAMES,
            summarize_parent_verified_run,
        )
        with TemporaryDirectory() as directory:
            owner, terminal = self._sealed_owner(directory, seal=False)
            binding = {"run_id": owner.run_id,
                       "candidate_sha": owner.candidate_sha,
                       "authorization_sha256": owner.child_sha256}
            receipts = {name: {"kind": AGGREGATE_RECEIPT_KIND, "status": "PASS",
                **binding, "stage_pass_claim": False} for name in S3_RECEIPT_NAMES}
            receipts["a06_isolation"]["real_isolation"] = True
            receipts["independent_score"]["independent"] = True
            receipts["cleanup"]["cleanup_proven"] = True
            summary = summarize_parent_verified_run(evidence=owner,
                supervisor=self._verified_supervisor(terminal),
                receipts=receipts, binding=binding)
            self.assertEqual(summary["key_count"], 12)
            self.assertTrue(summary["parent_originals_verified"])
            self.assertRegex(summary["parent_originals_manifest_sha256"],
                             r"^[0-9a-f]{64}$")
            self.assertFalse(summary["stage_pass_claim"])
            self.assertFalse(summary["product_gate0"])

    def test_parent_originals_manifest_rejects_post_seal_rewrite(self):
        from tempfile import TemporaryDirectory
        from tools.v0_s2_checkpoint_oracles import EvidenceError
        with TemporaryDirectory() as directory:
            owner, _terminal = self._sealed_owner(directory)
            Path(directory, "temp/s3-quality/rows/SYN-01/raw.txt").write_bytes(
                b"raw response changed")
            with self.assertRaises(EvidenceError):
                owner.manifest()

    def test_parent_originals_cannot_be_resampled_after_first_seal(self):
        from tempfile import TemporaryDirectory
        from tools.v0_s2_checkpoint_oracles import EvidenceError
        with TemporaryDirectory() as directory:
            owner, _terminal = self._sealed_owner(directory)
            with self.assertRaises(EvidenceError):
                owner.seal_originals(
                    canonical="temp/s3-quality/qd-receipt.json",
                    source_plan="temp/s3-quality/qd-source-plan.json",
                    raw=[])


class ParentSupervisedCoordinatorEntryTests(unittest.TestCase):
    def _plan(self, root, worker_sha256):
        import time
        return {
            "python_path": "/usr/bin/python3",
            "python_sha256": "1" * 64,
            "context_path": str(Path(root) / "sealed-worker-context.json"),
            "context_sha256": "2" * 64,
            "worker_sha256": worker_sha256,
            "child_deadline": time.monotonic() + 300,
            "phase_timeout_seconds": 10800,
            "history_timeout_seconds": 600,
            "grace_seconds": 5.0,
        }

    def _owner(self, root):
        import hashlib
        from tools.v0_s3_coordinator import ParentOriginalEvidence
        owner = ParentOriginalEvidence(run_id="s3-coordinator-entry-01",
            candidate_sha="a" * 40, child_sha256="b" * 64, root=root,
            projection_sha256="c" * 64)
        owner.rows = [{"ordinal": i, "asset_id": f"SYN-{i:02d}"}
                      for i in range(1, 17)]
        owner.root_identity = [root.stat().st_dev, root.stat().st_ino]
        owner.plan_sha256 = hashlib.sha256(b"sealed-row-plan").hexdigest()
        return owner

    def test_installed_stage_runtime_routes_to_nonpromoting_coordinator(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from tools.v0_s3_coordinator import S3InstalledRuntimeFactory

        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            evidence = self._owner(root)
            worker_plan = {"context_path": str(root / "context.json")}
            receipts = {"A01": {"status": "NOT_RUN"}}
            expected = {"stage_pass_claim": False, "product_gate0": False,
                        "summary": {"key_count": 12}}
            runtime = object.__new__(S3InstalledRuntimeFactory)
            with patch("tools.v0_s3_coordinator.run_parent_supervised_quality",
                       return_value=expected) as coordinator:
                self.assertIs(runtime.run_stage_quality(evidence=evidence,
                    worker_plan=worker_plan, receipts=receipts), expected)
            coordinator.assert_called_once_with(evidence=evidence,
                worker_plan=worker_plan, receipts=receipts)

    def test_installed_stage_runtime_refuses_promoted_result(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from tools.v0_s3_coordinator import S3InstalledRuntimeFactory

        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            runtime = object.__new__(S3InstalledRuntimeFactory)
            with patch("tools.v0_s3_coordinator.run_parent_supervised_quality",
                       return_value={"stage_pass_claim": True,
                                     "product_gate0": False}):
                with self.assertRaisesRegex(EvidenceError, "PROMOTION_REFUSED"):
                    runtime.run_stage_quality(evidence=self._owner(root),
                        worker_plan={}, receipts={})

    def test_fixed_coordinator_entry_runs_parent_then_summarizes_verified_terminal(self):
        import hashlib
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import patch
        from tools.v0_s3_coordinator import run_parent_supervised_quality
        from tools.v0_s3_quality_worker import WorkerContext
        from tools.v0_s3_supervisor import ParentSupervisor

        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            owner = self._owner(root)
            runtime_binding = {"run_id": owner.run_id,
                "candidate_sha": owner.candidate_sha,
                "child_sha256": owner.child_sha256, "stage_id": "V0-S3"}
            worker_context = SimpleNamespace(value={
                "run_id": owner.run_id, "candidate_sha": owner.candidate_sha,
                "authorization_sha256": owner.child_sha256,
                "root_identity": owner.root_identity,
                "projection_sha256": owner.projection_sha256,
            }, root=root, read_json=lambda *_args, **_kwargs: runtime_binding)
            run_order = []

            def run_supervisor(supervisor):
                run_order.append("parent_run")
                supervisor._terminal_verified = True
                return {"decision": "WORKER_TERMINAL_RECEIPT_VERIFIED_NOT_STAGE_PASS",
                        "exit_code": 0}

            def summarize(**kwargs):
                run_order.append("parent_originals_then_twelve_key_summary")
                self.assertIs(kwargs["evidence"], owner)
                self.assertIs(kwargs["supervisor"]._terminal_verified, True)
                self.assertEqual(kwargs["binding"], {
                    "run_id": owner.run_id,
                    "candidate_sha": owner.candidate_sha,
                    "authorization_sha256": owner.child_sha256,
                })
                return {"kind": "lvw.s3-twelve-key-summary/1",
                        "key_count": 12, "parent_originals_verified": True,
                        "stage_pass_claim": False, "product_gate0": False}

            worker_path = Path(__file__).with_name("v0_s3_quality_worker.py")
            worker_sha = hashlib.sha256(worker_path.read_bytes()).hexdigest()
            with patch.object(WorkerContext, "load", return_value=worker_context), \
                    patch.object(ParentSupervisor, "run", run_supervisor), \
                    patch("tools.v0_s3_coordinator.summarize_parent_verified_run",
                          side_effect=summarize):
                result = run_parent_supervised_quality(evidence=owner,
                    worker_plan=self._plan(root, worker_sha), receipts={})

            self.assertEqual(run_order, ["parent_run",
                "parent_originals_then_twelve_key_summary"])
            self.assertEqual(result["summary"]["key_count"], 12)
            self.assertEqual(result["external_native_cleanup"], "UNPROVEN")
            self.assertFalse(result["stage_pass_claim"])
            self.assertFalse(result["product_gate0"])

    def test_coordinator_rejects_context_identity_before_constructing_parent(self):
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import patch
        from tools.v0_s3_coordinator import (
            ParentOriginalEvidence, S3IntegrationError,
            run_parent_supervised_quality,
        )
        from tools.v0_s3_quality_worker import WorkerContext
        from tools.v0_s3_supervisor import ParentSupervisor

        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            owner = self._owner(root)
            wrong_context = SimpleNamespace(value={
                "run_id": "another-run", "candidate_sha": owner.candidate_sha,
                "authorization_sha256": owner.child_sha256,
                "root_identity": owner.root_identity,
                "projection_sha256": owner.projection_sha256,
            }, root=root, read_json=lambda *_args, **_kwargs: {})
            plan = self._plan(root, "d" * 64)
            with patch.object(WorkerContext, "load", return_value=wrong_context), \
                    patch.object(ParentSupervisor, "__init__") as construct:
                with self.assertRaisesRegex(S3IntegrationError,
                                            "CONTEXT_BINDING_MISMATCH"):
                    run_parent_supervised_quality(evidence=owner,
                        worker_plan=plan, receipts={})
                construct.assert_not_called()

if __name__ == "__main__":
    unittest.main()
