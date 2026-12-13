from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from build_r0_pe_import_plan_v5 import PlanBuildError, build


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")


class DeterministicPlanBuilderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "runner.py").write_text("MAX_PE_PROCESSES = 0\n", encoding="utf-8")
        (self.root / "parser.py").write_text("def parse(): return []\n", encoding="utf-8")
        self.template = {
            "schema": "lvw.r0.pe-import-plan-template/1",
            "run_id": "R0-FFMPEG-PE-IMPORTS-TEST-01",
            "plan_path": "out/plan.json",
            "candidate_manifest_path": "out/manifest.json",
            "candidate_manifest_meta": {"candidate_id": "R0-FFMPEG-PE-IMPORTS-TEST-01"},
            "plan_fields": {"runner_path": "runner.py", "runtime_root": "/tmp/lvw-test-01"},
            "frozen_paths": ["runner.py", "parser.py"],
        }
        self.template_path = self.root / "template.json"
        write_json(self.template_path, self.template)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_hashes_are_recomputed_and_manifest_matches_frozen_list(self):
        plan_path, manifest_path = build(self.root, self.template_path)
        plan = json.loads(plan_path.read_text())
        self.assertEqual(plan["schema"], "lvw.r0.ffmpeg-pe-import-plan/5")
        manifest = json.loads(manifest_path.read_text())
        runner = self.root / "runner.py"
        runner_sha = hashlib.sha256(runner.read_bytes()).hexdigest()
        self.assertEqual(plan["runner_sha256"], runner_sha)
        self.assertEqual(plan["frozen_files"], manifest["source_files"])
        self.assertEqual(plan["candidate_fingerprint"], hashlib.sha256(manifest_path.read_bytes()).hexdigest())
        self.assertNotIn("plan_sha256", plan)

    def test_same_inputs_in_independent_roots_produce_identical_outputs(self):
        first_plan, first_manifest = build(self.root, self.template_path)
        other = Path(self.tmp.name) / "independent"
        other.mkdir()
        (other / "runner.py").write_bytes((self.root / "runner.py").read_bytes())
        (other / "parser.py").write_bytes((self.root / "parser.py").read_bytes())
        second_template = dict(self.template)
        second_template_path = other / "template.json"
        write_json(second_template_path, second_template)
        second_plan, second_manifest = build(other, second_template_path)
        self.assertEqual(first_plan.read_bytes(), second_plan.read_bytes())
        self.assertEqual(first_manifest.read_bytes(), second_manifest.read_bytes())

    def test_duplicate_frozen_paths_fail_closed(self):
        self.template["frozen_paths"] = ["runner.py", "runner.py"]
        write_json(self.template_path, self.template)
        with self.assertRaisesRegex(PlanBuildError, "FROZEN_PATHS_DUPLICATE"):
            build(self.root, self.template_path)

    def test_symlink_frozen_input_is_rejected(self):
        (self.root / "alias.py").symlink_to(self.root / "runner.py")
        self.template["frozen_paths"] = ["alias.py"]
        self.template["plan_fields"]["runner_path"] = "alias.py"
        write_json(self.template_path, self.template)
        with self.assertRaisesRegex(PlanBuildError, "FROZEN_PATH_SYMLINK"):
            build(self.root, self.template_path)

    def test_existing_output_is_never_overwritten(self):
        (self.root / "out").mkdir()
        (self.root / "out/plan.json").write_text("preserve\n", encoding="utf-8")
        with self.assertRaisesRegex(PlanBuildError, "OUTPUT_ALREADY_EXISTS"):
            build(self.root, self.template_path)
        self.assertEqual((self.root / "out/plan.json").read_text(), "preserve\n")

    def test_identical_plan_and_manifest_outputs_fail_before_writing(self):
        self.template["candidate_manifest_path"] = self.template["plan_path"]
        write_json(self.template_path, self.template)
        with self.assertRaisesRegex(PlanBuildError, "OUTPUT_PATH_COLLISION"):
            build(self.root, self.template_path)
        self.assertFalse((self.root / "out/plan.json").exists())

    def test_normalized_output_alias_fails_before_writing(self):
        self.template["candidate_manifest_path"] = "out/./plan.json"
        write_json(self.template_path, self.template)
        with self.assertRaisesRegex(PlanBuildError, "OUTPUT_PATH_COLLISION"):
            build(self.root, self.template_path)
        self.assertFalse((self.root / "out/plan.json").exists())


if __name__ == "__main__":
    unittest.main()
