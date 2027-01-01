"""A simple object is built in three passes, and no requirement of the other five is dropped."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORGE = ROOT / "forge"
for folder in ("_shared", "stage2_spec", "stage3_build", "stage4_review"):
    sys.path.insert(0, str(FORGE / folder))

import append_review  # noqa: E402
import generate_threejs_factory as generator  # noqa: E402
import orchestrate_passes as passes  # noqa: E402
from new_sculpt_spec import apply_pass_profile, make_spec  # noqa: E402

FIXTURE = ROOT / "forge/tests/fixtures/reference_target_conformance_spec.json"
SIMPLE = ["blockout", "structural-pass", "material-pass"]


def continue_review(spec: dict, pass_id: str) -> dict:
    return {
        "passId": pass_id, "action": "continue", "aiVisionScore": 0.95, "visualAcceptanceThreshold": 0.7,
        "mapStrippedRender": "stripped.png",
        "visualEvidence": {"renderScreenshot": "render.png", "comparisonImage": "sheet.png"},
        "featureReviews": [{"id": target["id"], "score": 0.95} for target in spec["featureReviewTargets"]
                           if pass_id in target.get("passIds", [])],
    }


class PassProfileTests(unittest.TestCase):
    def author(self, tier: str | None, *extra: str) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            assessment, out = Path(tmp) / "assessment.json", Path(tmp) / "spec.json"
            command = [sys.executable, str(FORGE / "stage2_spec/new_sculpt_spec.py"), "Block", "--out", str(out)]
            if tier:
                subprocess.run([sys.executable, str(FORGE / "stage2_spec/new_pre_spec_assessment.py"), "Block",
                                "--complexity", tier, "--out", str(assessment)], check=True, capture_output=True)
                command += ["--assessment", str(assessment)]
            result = subprocess.run([*command, *extra], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(out.read_text(encoding="utf-8"))

    def simple_strict_spec(self) -> dict:
        spec = json.loads(FIXTURE.read_text(encoding="utf-8"))
        spec["preSpecAssessment"]["complexity"]["tier"] = "simple"
        starter = make_spec("Block", None)
        for field in ("buildPasses", "sculptPipeline"):
            spec[field] = copy.deepcopy(starter[field])
        apply_pass_profile(spec)
        return spec

    def test_only_the_simple_tier_is_shortened(self):
        self.assertEqual([item["id"] for item in self.author("simple")["buildPasses"]], SIMPLE)
        for tier in (None, "moderate", "complex", "ultra-complex"):
            with self.subTest(tier=tier):
                spec = self.author(tier)
                self.assertEqual([item["id"] for item in spec["buildPasses"]], passes.DEFAULT_PASS_ORDER)
                self.assertFalse(any("absorbs" in item for item in spec["buildPasses"]))

    def test_the_character_template_keeps_its_own_passes(self):
        ids = [item["id"] for item in self.author("simple", "--character")["buildPasses"]]
        self.assertIn("proportion-lock", ids)

    def test_every_list_of_pass_ids_agrees(self):
        spec = self.author("simple")
        self.assertEqual(spec["sculptPipeline"]["passOrder"], SIMPLE)
        self.assertEqual(spec["selfCorrectLoop"]["reviewAfterPasses"], SIMPLE)
        self.assertEqual(spec["selfCorrectLoop"]["screenshotPolicy"]["requiredForPasses"], SIMPLE)
        for target in spec["featureReviewTargets"]:
            self.assertTrue(target["passIds"])
            self.assertLessEqual(set(target["passIds"]), set(SIMPLE))

    def test_no_acceptance_line_is_lost(self):
        full = {line for item in make_spec("Block", None)["buildPasses"] for line in item["acceptance"]}
        short = {line for item in self.author("simple")["buildPasses"] for line in item["acceptance"]}
        self.assertEqual(full, short)

    def test_absorbed_checks_still_block(self):
        spec = self.simple_strict_spec()
        spec["componentTree"][0]["surfaceDetail"] = {"normal": {"pattern": "grain", "strength": 0.3}}
        self.assertEqual(passes.pass_specific_gaps(spec, "material-pass"), [])
        spec["lightingFromPhoto"] = []
        for component in spec["componentTree"]:
            component.pop("surfaceDetail", None)
        gaps = " ".join(passes.pass_specific_gaps(spec, "material-pass"))
        self.assertIn("lightingFromPhoto", gaps)
        self.assertIn("surfaceDetail", gaps)

    def test_a_simple_spec_is_strict_and_reaches_complete(self):
        spec = self.simple_strict_spec()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "spec.json"
            path.write_text(json.dumps(spec), encoding="utf-8")
            strict = subprocess.run([sys.executable, str(FORGE / "stage2_spec/validate_sculpt_spec.py"), str(path),
                                     "--strict-quality"], capture_output=True, text=True)
        self.assertEqual(strict.returncode, 0, strict.stdout + strict.stderr)
        self.assertNotIn("passOrder", strict.stdout)
        for pass_id in SIMPLE:
            self.assertEqual(passes.sync_pipeline(spec)["currentPass"], pass_id)
            append_review.sync_pipeline(spec)
            self.assertEqual(spec["sculptPipeline"]["currentPass"], pass_id)
            spec["reviewHistory"].append(continue_review(spec, pass_id))
        self.assertEqual(passes.sync_pipeline(spec)["currentPass"], "complete")

    def test_the_last_simple_pass_emits_micro_components(self):
        spec = self.simple_strict_spec()
        micro = {item["id"] for item in spec["componentTree"] if item.get("level") == "micro"}
        self.assertTrue(micro)
        source = generator.generate(spec, "material-pass")
        for component_id in micro:
            self.assertIn(json.dumps(component_id), source)


if __name__ == "__main__":
    unittest.main()
