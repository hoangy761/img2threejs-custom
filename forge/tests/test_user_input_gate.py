"""Ask the user instead of guessing: suitability verdicts, evidence checks, answers and reopening."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORGE = ROOT / "forge"
for folder in ("_shared", "stage2_spec", "stage3_build"):
    sys.path.insert(0, str(FORGE / folder))

from generate_threejs_factory import blocked_report  # noqa: E402
from validate_sculpt_spec import validate_spec  # noqa: E402
from workflow_state import (  # noqa: E402
    WorkflowStateError,
    answer_user,
    ask_user,
    mark_steps,
    new_state,
    reopen_run,
    set_current_pass,
    status_payload,
    sync_from_spec,
)

FIXTURES = ROOT / "forge/tests/fixtures"
STRICT_SPEC = FIXTURES / "reference_target_conformance_spec.json"
MISSING = {"what": "The two rear legs are hidden", "why": "their joint is unknown",
           "need": "a photo showing all four legs", "required": True}
OPTIONAL = {**MISSING, "what": "The back is not visible", "required": False}


class StateHelpers(unittest.TestCase):
    def in_pass(self, pass_id="blockout", **limits):
        state = new_state("reference.png", spec="spec.json", **limits)
        setup = [row["id"] for row in state["checklist"] if row["scope"] == "setup"]
        mark_steps(state, setup, status="done", evidence=["setup.json"])
        set_current_pass(state, pass_id)
        return state


class QuestionGate(StateHelpers):
    def test_asking_halts_until_the_user_answers(self):
        state = new_state("reference.png")
        ask_user(state, [OPTIONAL, MISSING])
        payload = status_payload(state)
        self.assertEqual((payload["status"], payload["currentStep"]), ("awaiting-user", "awaiting-user"))
        self.assertIsNone(payload["nextCommand"])
        self.assertEqual([item["required"] for item in payload["questions"]], [True, False])
        with self.assertRaisesRegex(WorkflowStateError, "waiting for the user"):
            mark_steps(state, ["image-analysis"], status="done", evidence=["a.md"])
        with self.assertRaisesRegex(WorkflowStateError, "silence"):
            answer_user(state, "  ")
        answer_user(state, "Here is another photo", images=["rear.png"])
        self.assertEqual(status_payload(state)["currentStep"], "image-analysis")
        self.assertEqual(state["userInput"]["history"][0]["answer"], "Here is another photo")

    def test_questions_are_specific_and_bounded(self):
        state = new_state("reference.png")
        with self.assertRaisesRegex(WorkflowStateError, "at most 5"):
            ask_user(state, [MISSING] * 6)
        with self.assertRaisesRegex(WorkflowStateError, "'need'"):
            ask_user(state, [{**MISSING, "need": ""}])
        self.assertEqual(state["status"], "active")

    def test_a_third_round_stops_and_can_be_reopened(self):
        state = new_state("reference.png")
        for _ in range(2):
            ask_user(state, [MISSING])
            answer_user(state, "I do not have it")
        ask_user(state, [MISSING])
        self.assertEqual(state["status"], "stopped")
        self.assertIn("input-insufficient:intake: The two rear legs", state["stopReason"])
        reopen_run(state, "the user found the photo")
        self.assertEqual(status_payload(state)["currentStep"], "image-analysis")
        ask_user(state, [MISSING])
        self.assertEqual(state["status"], "awaiting-user")

    def test_only_the_new_image_is_admitted_again(self):
        state = new_state("reference.png")
        mark_steps(state, ["image-analysis", "reference-admission"], status="done", evidence=["admission.json"])
        state["artifacts"]["admittedHashes"] = [77]
        ask_user(state, [MISSING])
        answer_user(state, "Rear view attached", images=["rear view.png"])
        payload = status_payload(state)
        self.assertEqual(payload["currentStep"], "reference-admission")
        self.assertIn("'rear view.png' --against 77", payload["nextCommand"])
        self.assertNotIn("reference.png", payload["nextCommand"])

    def test_the_reference_can_be_replaced(self):
        state = new_state("broken.png")
        mark_steps(state, ["image-analysis"], status="done", evidence=["a.md"])
        ask_user(state, [MISSING])
        answer_user(state, "Original file", images=["original.png"], replace_reference=True)
        self.assertIn("original.png", status_payload(state)["nextCommand"])

    def test_request_input_review_waits_and_costs_no_correction(self):
        state = self.in_pass()
        spec = {"reviewHistory": [{"passId": "blockout", "action": "request-input", "summary": "depth unclear",
                                   "mismatches": ["side depth", "rear shape"]}]}
        sync_from_spec(state, spec, "blockout")
        payload = status_payload(state)
        self.assertEqual(payload["status"], "awaiting-user")
        self.assertEqual([item["what"] for item in payload["questions"]], ["side depth", "rear shape"])
        self.assertEqual(payload["loop"]["totalCount"], 0)
        sync_from_spec(state, spec, "blockout")
        self.assertEqual(state["status"], "awaiting-user")
        answer_user(state, "It is as deep as it is wide")
        sync_from_spec(state, spec, "blockout")
        payload = status_payload(state)
        self.assertEqual((payload["status"], payload["currentStep"]), ("active", "build-current-pass"))
        self.assertIn("--force", payload["nextCommand"])


class Reopen(StateHelpers):
    def stopped(self):
        state = self.in_pass(max_per_pass=1, max_total=2)
        spec = {"reviewHistory": [{"passId": "blockout", "action": "refine-code"}] * 3}
        sync_from_spec(state, spec, "blockout")
        self.assertEqual(state["status"], "stopped")
        return state, spec

    def test_reopening_needs_a_reason_and_limits_that_cover_what_was_used(self):
        state, spec = self.stopped()
        with self.assertRaisesRegex(WorkflowStateError, "requires a reason"):
            reopen_run(state, " ", max_per_pass=4, max_total=4)
        with self.assertRaisesRegex(WorkflowStateError, "must cover"):
            reopen_run(state, "more budget")
        before = json.dumps(spec)
        reopen_run(state, "the user allowed two more", max_per_pass=4, max_total=5)
        sync_from_spec(state, spec, "blockout")
        payload = status_payload(state)
        self.assertEqual((payload["status"], payload["currentStep"]), ("active", "build-current-pass"))
        self.assertEqual(json.dumps(spec), before)
        self.assertEqual(state["reopenHistory"][0]["previousLimits"], {"maxPerPass": 1, "maxTotal": 2})

    def test_other_runs_cannot_be_reopened(self):
        state = new_state("reference.png")
        with self.assertRaisesRegex(WorkflowStateError, "only a stopped run"):
            reopen_run(state, "why not")
        state.update(status="stopped", stopReason="lifecycle-terminal")
        with self.assertRaisesRegex(WorkflowStateError, "cannot be reopened"):
            reopen_run(state, "why not")


class RejectedInput(unittest.TestCase):
    def test_a_rejected_spec_is_readable_but_not_strict(self):
        spec = json.loads(STRICT_SPEC.read_text(encoding="utf-8"))
        spec["suitability"] = "reject"
        errors, warnings = validate_spec(spec)
        self.assertEqual(errors, [])
        self.assertTrue(any(item.startswith("quality: suitability is reject") for item in warnings))

    def test_missing_input_is_asked_for_and_other_blocks_still_refine(self):
        for cause, action in (("preSpecAssessment has unresolved unknowns before implementation", "request-input"),
                              ("suitability is reject; ask", "request-input"),
                              ("componentTree is too shallow", "refine-spec")):
            with self.subTest(cause=cause):
                report = blocked_report(Path("spec.json"), [f"strict quality failure: {cause}"], [], None)
                self.assertTrue(report["nextAction"].startswith(action))


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, True)
        self.run_cli("forge/state.py", "init", "--reference", "ref.png", "--spec", "spec.json",
                     "--profile", "procedural-generic")

    def run_cli(self, script, *args, code=0):
        result = subprocess.run([sys.executable, str(ROOT / script), *args], cwd=self.work,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result

    def write(self, name, value):
        (self.work / name).write_text(json.dumps(value), encoding="utf-8")

    def state(self):
        return json.loads((self.work / ".img2threejs/state.json").read_text(encoding="utf-8"))

    def mark(self, step, evidence, code=0):
        return self.run_cli("forge/state.py", "mark", step, "--evidence", evidence, code=code)

    def admitted(self):
        self.mark("image-analysis", "One chair on a white background")
        self.write("admission.json", {"admitted": True, "provenance": {"pHash": 5}})
        self.mark("reference-admission", "admission.json")

    def test_a_rejected_or_missing_report_cannot_be_marked_done(self):
        self.mark("image-analysis", "One chair on a white background")
        self.assertIn("does not exist", self.mark("reference-admission", "admission.json", 2).stderr)
        self.write("admission.json", {"admitted": False, "reasons": ["coverage"]})
        self.assertIn("did not pass", self.mark("reference-admission", "admission.json", 2).stderr)
        self.assertIn("needs its admission report", self.mark("reference-admission", "looks fine", 2).stderr)
        self.run_cli("forge/state.py", "mark", "reference-admission", "--status", "skipped",
                     "--reason", "no plain background; the user accepts it")

    def test_missing_data_asks_waits_and_resumes_without_init(self):
        self.admitted()
        self.assertIn("one JSON verdict file", self.mark("reference-suitability", "Conditional: fine", 2).stderr)
        self.write("suitability.json", {"verdict": "reject", "missing": [MISSING]})
        self.assertIn("WAIT", self.mark("reference-suitability", "suitability.json", 3).stdout)
        shown = self.run_cli("forge/next.py", "--state", ".img2threejs/state.json", code=3).stdout
        self.assertIn("The two rear legs are hidden", shown)
        self.assertNotIn("next command", shown)
        self.run_cli("forge/state.py", "answer", "--text", "here", "--image", "rear.png", code=2)
        (self.work / "rear.png").write_bytes(b"x")
        self.run_cli("forge/state.py", "answer", "--text", "here", "--image", "rear.png")
        self.assertIn("--against 5", self.run_cli("forge/next.py", "--state", ".img2threejs/state.json").stdout)
        self.write("admission-user-1.json", {"admitted": True, "provenance": {"pHash": 9}})
        self.mark("reference-admission", "admission-user-1.json")
        self.write("suitability.json", {"verdict": "conditional", "assumptions": ["The back is flat"]})
        self.mark("reference-suitability", "suitability.json")
        state = self.state()
        self.assertEqual(state["currentStep"], "local-spec-search")
        self.assertEqual(state["artifacts"]["admittedHashes"], [5, 9])

    def test_contradictory_verdicts_are_refused(self):
        self.admitted()
        for verdict in ({"verdict": "pass", "missing": [MISSING]}, {"verdict": "reject", "missing": [OPTIONAL]},
                        {"verdict": "conditional"}, {"verdict": "maybe"}):
            with self.subTest(verdict=verdict):
                self.write("suitability.json", verdict)
                self.mark("reference-suitability", "suitability.json", 2)
        self.assertEqual(self.state()["status"], "active")

    def test_the_verdict_and_assumptions_reach_the_spec(self):
        self.write("suitability.json", {"verdict": "conditional", "assumptions": ["The back is flat"]})
        self.run_cli("forge/stage2_spec/new_pre_spec_assessment.py", "Chair", "--suitability", "suitability.json",
                     "--out", "assessment.json")
        self.run_cli("forge/stage2_spec/new_sculpt_spec.py", "Chair", "--assessment", "assessment.json",
                     "--out", "spec.json")
        spec = json.loads((self.work / "spec.json").read_text(encoding="utf-8"))
        self.assertEqual(spec["suitability"], "conditional")
        self.assertEqual(spec["preSpecAssessment"]["inputAssumptions"], ["The back is flat"])

    def test_gates_are_re_run_on_the_spec_not_believed(self):
        state = self.state()
        spec = json.loads(STRICT_SPEC.read_text(encoding="utf-8"))
        for row in state["checklist"]:
            if row["scope"] == "setup" and row["id"] != "strict-validation":
                row.update(status="done", evidence=["fixture"])
        state["currentStep"] = "strict-validation"
        self.write(".img2threejs/state.json", state)
        self.write("spec.json", {**spec, "suitability": "reject"})
        self.assertIn("--strict-quality", self.mark("strict-validation", "it passed", 2).stderr)
        self.write("spec.json", spec)
        self.mark("strict-validation", "it passed")
        self.run_cli("forge/next.py", "--state", ".img2threejs/state.json")
        state = self.state()
        for row in state["checklist"]:
            if row["id"] in {"build-current-pass", "render-capture", "review-contract-read"}:
                row.update(status="done", evidence=["fixture"])
        self.write(".img2threejs/state.json", state)
        self.assertIn("no passing Tier 1", self.mark("tier1-diagnostics", "IoU 0.9", 2).stderr)

    def test_a_state_written_before_this_change_still_works(self):
        shutil.copy(FIXTURES / "state_before_dev_review.json", self.work / ".img2threejs/state.json")
        self.mark("image-analysis", "One chair")
        self.assertEqual(self.state()["currentStep"], "reference-suitability")
        self.write("suitability.json", {"verdict": "pass"})
        self.mark("reference-suitability", "suitability.json")
        self.assertIn("check_reference_admission.py", self.run_cli("forge/next.py", "--state",
                                                                   ".img2threejs/state.json").stdout)


if __name__ == "__main__":
    unittest.main()
