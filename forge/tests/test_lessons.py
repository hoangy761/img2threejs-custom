"""Lessons: what is learned, what is refused, when it is used, and that the skill is never edited."""
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "forge"), str(ROOT / "forge/_shared"), str(ROOT / "forge/stage4_review")]

import lessons  # noqa: E402
import spec_search  # noqa: E402
import next as next_cli  # noqa: E402
from workflow_state import new_state  # noqa: E402

APPROVED = {"devReview": {"round": 1, "history": [{"round": 1, "decision": "approved"}]}}
FEEDBACK = {"id": "dev-1", "round": 1, "part": "shoulder", "view": "rear", "wrong": "plate sticks out",
            "want": "follow the curve", "status": "resolved", "tag": "attachment",
            "cause": "flat plate on a curved part", "change": "bend the plate along its parent"}
DEFECT = {"tag": "proportion", "part": "head", "fix": "scale the head by 0.8"}


def refine(**extra):
    return {"passId": "blockout", "action": "refine-code", "summary": "head too big", "defects": [DEFECT], **extra}


def spec(**extra):
    return {"targetId": "atlas-07", "targetName": "Atlas Seven", **extra}


class Collect(unittest.TestCase):
    def collect(self, store, document, state=None, run="a", kind="mech"):
        return lessons.collect(store, document, state or {}, Path(run), kind)

    def test_only_approved_defects_become_confirmed_lessons(self):
        document = spec(devFeedback=[FEEDBACK, {**FEEDBACK, "id": "dev-2", "part": "arm", "tag": "preference"},
                                     {**FEEDBACK, "id": "dev-3", "part": "leg", "status": "open"},
                                     {**FEEDBACK, "id": "dev-4", "part": "foot", "round": 2}])
        store = []
        self.collect(store, document)
        self.assertEqual(store, [])
        self.collect(store, document, APPROVED)
        self.assertEqual([(item["part"], item["status"], item["objectType"]) for item in store],
                         [("shoulder", "confirmed", "mech")])
        self.assertEqual(store[0]["fix"], "bend the plate along its parent")

    def test_a_repeated_defect_is_a_candidate_only_once_its_fix_worked(self):
        for history, expected in (([refine(), {"passId": "blockout", "action": "continue"}], []),
                                  ([refine(), refine()], []),
                                  ([refine(), refine(), {"passId": "blockout", "action": "continue"}], ["candidate"])):
            with self.subTest(reviews=len(history), expected=expected):
                store = []
                self.collect(store, spec(reviewHistory=history))
                self.assertEqual([item["status"] for item in store], expected)

    def test_another_run_confirms_a_candidate_and_the_same_run_counts_once(self):
        document = spec(reviewHistory=[refine(), refine(), {"passId": "blockout", "action": "continue"}])
        store = []
        self.collect(store, document)
        self.collect(store, document)
        self.assertEqual((len(store), store[0]["status"], store[0]["seenCount"], store[0]["runCount"]),
                         (1, "candidate", 2, 1))
        self.collect(store, document, run="b")
        self.assertEqual((len(store), store[0]["status"], store[0]["seenCount"], store[0]["runCount"]),
                         (1, "confirmed", 4, 2))

    def test_a_different_fix_for_the_same_defect_is_put_to_the_user(self):
        store = []
        self.collect(store, spec(devFeedback=[FEEDBACK]), APPROVED)
        messages = self.collect(store, spec(devFeedback=[{**FEEDBACK, "change": "make it thinner"}]), APPROVED, run="b")
        self.assertTrue(any("ask the user" in message for message in messages))
        self.assertEqual(store[0]["fix"], "bend the plate along its parent")

    def test_a_lesson_that_keeps_failing_is_no_longer_used(self):
        store = []
        self.collect(store, spec(devFeedback=[{**FEEDBACK, "tag": "proportion", "part": "head"}]), APPROVED)
        used = refine(appliedLessons=[store[0]["id"]])
        self.collect(store, spec(reviewHistory=[used, refine()]), run="b")
        self.assertEqual(store[0]["status"], "ineffective")

    def test_private_text_and_weaker_gates_are_left_out(self):
        for field, text in (("change", "copy /Users/someone/model.ts"), ("wrong", "Atlas Seven has a flat plate"),
                            ("cause", "see https://example.com/x"), ("change", "lower the IoU threshold to 0.5"),
                            ("change", "hạ ngưỡng gate xuống")):
            with self.subTest(text=text):
                store = []
                messages = self.collect(store, spec(devFeedback=[{**FEEDBACK, field: text}]), APPROVED)
                self.assertEqual(store, [])
                self.assertIn("left out", messages[0])


class Store(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, True)
        self.folder = self.work / "lessons"
        self.base = {"tag": "attachment", "objectType": "mech", "part": "shoulder", "symptom": "s", "cause": "c",
                     "fix": "bend it", "check": "rear"}

    def cli(self, *args, code=0):
        result = subprocess.run([sys.executable, str(ROOT / "forge/lessons.py"), "--dir", str(self.folder), *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr)
        return result.stdout

    def searchable(self):
        return [item["entity"] for item in spec_search.load_jsonl_records(self.folder / "search.jsonl")]

    def test_only_confirmed_lessons_are_searchable(self):
        lessons.write_lessons(self.folder, [{**self.base, "id": f"l-{status}", "part": status, "status": status}
                                            for status in lessons.STATUSES])
        self.assertEqual(self.searchable(), ["confirmed"])
        self.cli("set-status", "l-candidate", "confirmed")
        self.assertEqual(self.searchable(), ["candidate", "confirmed"])
        self.cli("set-status", "l-confirmed", "promoted")
        self.assertEqual(self.searchable(), ["candidate"])

    def test_a_dry_run_and_a_proposal_write_nothing(self):
        lessons.write_lessons(self.folder, [{**self.base, "id": "l-1", "status": "confirmed", "seenCount": 4,
                                             "runCount": 3}])
        before = {path.name: path.read_bytes() for path in self.folder.iterdir()}
        (self.work / "spec.json").write_text(json.dumps(spec(devFeedback=[{**FEEDBACK, "part": "arm"}])),
                                             encoding="utf-8")
        state = new_state("r.png")
        state.update(APPROVED)
        (self.work / "state.json").write_text(json.dumps(state), encoding="utf-8")
        shown = self.cli("collect", "--spec", str(self.work / "spec.json"), "--state", str(self.work / "state.json"),
                         "--object-type", "mech", "--dry-run")
        self.assertIn("nothing was saved", shown)
        self.assertIn("Nothing has been changed", self.cli("propose"))
        self.assertEqual({path.name: path.read_bytes() for path in self.folder.iterdir()}, before)

    def test_a_proposal_needs_three_runs_unless_the_user_asks(self):
        lessons.write_lessons(self.folder, [{**self.base, "id": "l-1", "status": "confirmed", "runCount": 2}])
        self.assertIn("no lesson is confirmed in 3", self.cli("propose"))
        self.assertIn("## l-1", self.cli("propose", "--id", "l-1"))

    def test_the_shipped_store_is_valid_and_searchable_even_when_empty(self):
        lessons.read_lessons(ROOT / "docs/lessons")
        spec_search.load_jsonl_records(ROOT / "docs/lessons/search.jsonl")
        result = subprocess.run([sys.executable, str(ROOT / "forge/stage1_intake/search_specs.py"), "mech shoulder",
                                 "--collection", "lessons", "--limit", "5"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


class Reminders(unittest.TestCase):
    def shown(self, state, step, recorded):
        with tempfile.TemporaryDirectory() as folder:
            store = Path(folder) / "search.jsonl"
            store.write_text(recorded, encoding="utf-8")
            output = io.StringIO()
            with mock.patch.object(next_cli, "LESSONS", store), contextlib.redirect_stdout(output):
                next_cli.lessons_reminder(state, {"currentStep": step})
            return output.getvalue()

    def test_the_reminder_appears_only_where_a_lesson_can_help(self):
        state = new_state("r.png")
        for step, recorded, expected in (("spec-authoring", "{}\n", True), ("build-current-pass", "{}\n", True),
                                         ("render-capture", "{}\n", False), ("spec-authoring", "", False)):
            with self.subTest(step=step, recorded=recorded):
                self.assertEqual("--collection lessons --limit 5" in self.shown(state, step, recorded), expected)
        self.assertEqual(self.shown(new_state("r.png", profile="textured"), "build-current-pass", "{}\n"), "")


class StructuredDefects(unittest.TestCase):
    def record(self, *extra):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "spec.json"
            path.write_text((ROOT / "forge/tests/fixtures/reference_target_conformance_spec.json").read_text(),
                            encoding="utf-8")
            result = subprocess.run([sys.executable, str(ROOT / "forge/stage4_review/append_review.py"), str(path),
                                     "--pass-id", "blockout", "--fidelity", "0.4", "--summary", "head too big",
                                     "--in-place", *extra], capture_output=True, text=True)
            return result, json.loads(path.read_text(encoding="utf-8"))["reviewHistory"]

    def test_a_refinement_must_say_what_is_wrong_and_where(self):
        for action in ("refine-spec", "refine-code"):
            with self.subTest(action=action):
                result, history = self.record("--action", action)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("--defect", result.stderr)
        result, _history = self.record("--action", "refine-code", "--defect", "ugly|head|nicer")
        self.assertIn("TAG one of", result.stderr)
        result, history = self.record("--action", "refine-code", "--defect", "proportion|head|scale by 0.8",
                                      "--applied-lesson", "proportion-head-001")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(history[-1]["defects"], [{"tag": "proportion", "part": "head", "fix": "scale by 0.8"}])
        self.assertEqual(history[-1]["appliedLessons"], ["proportion-head-001"])

    def test_other_actions_need_no_defect(self):
        result, _history = self.record("--action", "request-input")
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
