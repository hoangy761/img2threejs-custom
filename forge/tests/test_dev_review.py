"""Exports the user reviews: versions, drafts, feedback kept in the spec, and approval of one file."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "forge/_shared"), str(ROOT / "forge/tests")]

from test_emit_target import WRITES_JSON_TOOL, _write_plugin_target  # noqa: E402
from workflow_state import mark_steps, new_state, save_state, set_current_pass, sync_from_spec  # noqa: E402

FIXTURES = ROOT / "forge/tests/fixtures"
STATE = ".img2threejs/state.json"


class DevReviewBase(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.work, True)
        self.home = self.work / "home"
        _write_plugin_target(self.home, "fixture-export", kind="mesh-json", artifact_rel=".img2/artifacts/fixture-export/out.json",
                     tool_source=WRITES_JSON_TOOL)
        (self.work / "src").mkdir()
        self.model = self.work / "src/createObjectModel.ts"
        self.model.write_text("// v1", encoding="utf-8")
        self.spec = {"componentTree": [{"id": "lid", "name": "Lid"}], "buildPasses": [{"id": "blockout"}]}

    def write_spec(self):
        (self.work / "spec.json").write_text(json.dumps(self.spec), encoding="utf-8")

    def read_spec(self):
        self.spec = json.loads((self.work / "spec.json").read_text(encoding="utf-8"))
        return self.spec

    def state(self):
        return json.loads((self.work / STATE).read_text(encoding="utf-8"))

    def finished(self):
        """A run whose passes are complete and whose next step is the export."""
        state = new_state("ref.png", spec="spec.json", profile="generic")
        for row in state["checklist"]:
            if row["scope"] != "final" or row["id"] in {"part-coverage", "action-ready"}:
                row.update(status="done", evidence=["fixture"])
        set_current_pass(state, "complete")
        save_state(self.work / STATE, state)
        self.write_spec()

    def stopped(self):
        state = new_state("ref.png", spec="spec.json", profile="generic", max_per_pass=1, max_total=2)
        mark_steps(state, [row["id"] for row in state["checklist"] if row["scope"] == "setup"], status="done",
                   evidence=["fixture"])
        self.spec["reviewHistory"] = [{"passId": "blockout", "action": "refine-code", "mismatches": ["lid too tall"]}] * 2
        sync_from_spec(state, self.spec, "blockout")
        self.assertEqual(state["status"], "stopped")
        save_state(self.work / STATE, state)
        self.write_spec()

    def run_cli(self, script, *args, code=0):
        result = subprocess.run([sys.executable, str(ROOT / script), *args], cwd=self.work, capture_output=True,
                                text=True, env={**os.environ, "IMG2_HOME": str(self.home)})
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result

    def export(self, *extra, code=0):
        return self.run_cli("forge/stage3_build/emit_target.py", "--spec", "spec.json", "--workspace", ".",
                            "--target", "mesh-json", "--export-dir", "exports", *extra, code=code)

    def review(self, command, *args, code=0):
        return self.run_cli("forge/stage4_review/dev_review.py", command, "--spec", "spec.json", *args, code=code)

    def skip_gates(self):
        self.run_cli("forge/state.py", "mark", "plugin-gates", "--status", "skipped", "--reason", "none installed")


class DevRound(DevReviewBase):
    def test_feedback_is_kept_fixed_exported_again_and_approved(self):
        self.finished()
        self.export()
        self.skip_gates()
        self.assertEqual(self.state()["currentStep"], "dev-review")
        self.assertIn("only the user", self.run_cli("forge/state.py", "mark", "dev-review", "--status", "skipped",
                                                    "--reason", "looks fine", code=2).stderr)
        self.review("feedback", "--item", "Lid|front|too tall|half as tall")
        item = self.read_spec()["devFeedback"][0]
        self.assertEqual((item["id"], item["componentId"], item["status"], item["export"]),
                         ("dev-1", "lid", "open", "exports/model-v1.json"))
        state = self.state()
        self.assertEqual((state["currentStep"], state["devReview"]["round"], state["loops"]["total"]),
                         ("dev-fix", 1, 0))
        self.assertIn("open", self.run_cli("forge/state.py", "mark", "dev-fix", "--evidence", "fixed", code=2).stderr)
        self.assertIn("still open", self.export(code=1).stderr)
        self.assertIn("has not changed", self.review("resolve", "--id", "dev-1", "--spec-change", "shorter", "--tag", "proportion", "--cause", "misread",
                                                     code=2).stderr)
        self.spec["componentTree"][0]["height"] = 0.5
        self.write_spec()
        self.review("resolve", "--id", "dev-1", "--spec-change", "lid height 1 to 0.5", "--tag", "proportion",
                    "--cause", "height read from a foreshortened view")
        self.model.write_text("// v2", encoding="utf-8")
        self.run_cli("forge/state.py", "mark", "dev-fix", "--evidence", "lid height changed in the spec")
        self.run_cli("forge/state.py", "mark", "part-coverage", "--status", "skipped", "--reason", "fixture model")
        self.assertIn("exported before", self.review("approve", "--export", "exports/model-v1.json", "--note", "ok",
                                                     code=2).stderr)
        self.export()
        self.skip_gates()
        self.assertEqual(sorted(path.name for path in (self.work / "exports").iterdir()),
                         ["model-v1.json", "model-v2.json"])
        self.assertIn("only the latest", self.review("approve", "--export", "exports/model-v1.json", "--note", "ok",
                                                     code=2).stderr)
        self.assertIn("quote", self.review("approve", "--export", "exports/model-v2.json", "--note", " ",
                                           code=2).stderr)
        self.review("approve", "--export", "exports/model-v2.json", "--note", "user: good, approved")
        state = self.state()
        self.assertEqual(state["status"], "complete")
        self.assertEqual(state["devReview"]["history"][-1]["export"], "exports/model-v2.json")
        self.assertEqual(self.read_spec()["devFeedback"][0]["change"], "lid height 1 to 0.5")

    def test_a_changed_source_must_be_exported_again(self):
        self.finished()
        self.export()
        self.skip_gates()
        self.model.write_text("// edited after the export", encoding="utf-8")
        self.assertIn("export again", self.review("approve", "--export", "exports/model-v1.json", "--note", "ok",
                                                  code=2).stderr)

    def test_a_separate_module_may_carry_a_fix_the_spec_cannot_express(self):
        self.finished()
        self.export()
        self.skip_gates()
        self.review("feedback", "--item", "Lid|front|flat|engraved")
        self.assertIn("other than", self.review("resolve", "--id", "dev-1", "--spec-change", "engraving", "--tag", "preference",
                                                "--module", "src/createObjectModel.ts", code=2).stderr)
        (self.work / "src/engraving.ts").write_text("// engraving", encoding="utf-8")
        self.review("resolve", "--id", "dev-1", "--spec-change", "engraving", "--tag", "preference", "--module", "src/engraving.ts")

    def test_malformed_feedback_changes_nothing(self):
        self.finished()
        self.export()
        self.skip_gates()
        before = (self.work / STATE).read_bytes(), (self.work / "spec.json").read_bytes()
        self.review("feedback", "--item", "make it nicer", code=2)
        self.assertEqual(((self.work / STATE).read_bytes(), (self.work / "spec.json").read_bytes()), before)

    def test_no_step_is_added_to_older_runs_or_other_profiles(self):
        shutil.copy(FIXTURES / "state_before_dev_review.json", self.work / "old.json")
        old = json.loads((self.work / "old.json").read_text(encoding="utf-8"))
        self.assertNotIn("dev-review", [row["id"] for row in old["checklist"]])
        self.write_spec()
        self.review("feedback", "--state", "old.json", "--item", "Lid|front|a|b", code=2)
        self.assertNotIn("dev-review", [row["id"] for row in new_state("r.png", profile="textured")["checklist"]])


class DraftExport(DevReviewBase):
    def test_a_draft_is_only_for_a_run_out_of_corrections_and_is_never_approved(self):
        self.finished()
        self.assertIn("draft refused", self.export("--draft", code=1).stderr)
        self.spec = {**self.spec}
        self.stopped()
        self.assertIn("not recorded", self.export(code=1).stderr)
        self.assertIn("DRAFT", self.export("--draft").stderr)
        note = json.loads((self.work / "exports/model-v1.draft.json").read_text(encoding="utf-8"))
        self.assertEqual((note["accepted"], note["pass"], note["openDefects"]), (False, "blockout", ["lid too tall"]))
        rows = {row["id"]: row["status"] for row in self.state()["checklist"]}
        self.assertEqual(rows["emission-target"], "pending")
        self.assertIn("draft", self.review("approve", "--export", "exports/model-v1.json", "--note", "ok",
                                           code=2).stderr)

    def test_feedback_on_a_draft_resumes_the_pass_with_a_fresh_budget(self):
        self.stopped()
        self.export("--draft")
        self.review("feedback", "--item", "Lid|front|too tall|half as tall")
        self.run_cli("forge/next.py", "--state", STATE)
        state = self.state()
        self.assertEqual((state["status"], state["currentStep"], state["loops"]["total"]),
                         ("active", "build-current-pass", 0))
        self.assertEqual(len(self.read_spec()["reviewHistory"]), 2)
        self.assertEqual(self.spec["devFeedback"][0]["export"], "exports/model-v1.json")

    def test_no_export_leaves_the_workspace(self):
        self.finished()
        self.run_cli("forge/stage3_build/emit_target.py", "--spec", "spec.json", "--workspace", ".", "--target",
                     "mesh-json", "--export-dir", "../outside", code=1)
        self.assertEqual(self.state().get("exports"), None)


if __name__ == "__main__":
    unittest.main()
