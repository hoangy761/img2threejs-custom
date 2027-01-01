"""Do not re-read what has not changed, and do not let an unmeasured geometry gate look like a pass."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "forge"), str(ROOT / "forge/_shared"), str(ROOT / "forge/stage3_build")]

import workflow_state  # noqa: E402
from evidence_check import check_evidence  # noqa: E402
from generate_threejs_factory import generate  # noqa: E402
from inspect_component import code_block, describe  # noqa: E402
from workflow_state import GEOMETRY_GATE_IDS, WorkflowStateError, mark_steps, new_state, set_current_pass, status_payload  # noqa: E402

STRICT_SPEC = ROOT / "forge/tests/fixtures/reference_target_conformance_spec.json"


def rows(state, scope="pass"):
    return [row["id"] for row in state["checklist"] if row["scope"] == scope]


class PassBase(unittest.TestCase):
    def in_pass(self):
        state = new_state("reference.png", spec="spec.json")
        mark_steps(state, rows(state, "setup"), status="done", evidence=["setup.json"])
        set_current_pass(state, "blockout")
        return state

    def finish(self, state, skipped=None):
        for step in rows(state):
            row = next(item for item in state["checklist"] if item["id"] == step)
            if row["status"] == "done":
                continue
            if step == skipped:
                mark_steps(state, [step], status="skipped", reason="unmeasured: Playwright is not installed")
            else:
                mark_steps(state, [step], status="done", evidence=["e"])


class ReviewContract(PassBase):
    def status(self, state):
        return next(row["status"] for row in state["checklist"] if row["id"] == "review-contract-read")

    def test_an_unchanged_contract_is_not_read_again(self):
        state = self.in_pass()
        self.finish(state)
        set_current_pass(state, "structural-pass")
        self.assertEqual(self.status(state), "done")
        self.finish(state)
        self.assertEqual(status_payload(state)["currentStep"], "await-pass-transition")

    def test_a_changed_contract_is_read_again(self):
        state = self.in_pass()
        self.finish(state)
        with mock.patch.object(workflow_state, "_review_contract_hash", return_value="changed"):
            set_current_pass(state, "structural-pass")
        self.assertEqual(self.status(state), "pending")

    def test_it_can_be_asked_for_again_after_the_context_was_summarized(self):
        state = self.in_pass()
        self.finish(state)
        set_current_pass(state, "structural-pass")
        mark_steps(state, ["review-contract-read"], status="pending")
        self.assertEqual(self.status(state), "pending")
        self.assertEqual(status_payload(state)["currentStep"], rows(state)[0])

    def test_states_without_a_recorded_hash_read_it_every_pass(self):
        state = self.in_pass()
        self.finish(state)
        del state["reviewContractHash"]
        set_current_pass(state, "structural-pass")
        self.assertEqual(self.status(state), "pending")


class GeometryGates(PassBase):
    def test_only_the_generic_profile_gets_the_rows_before_the_pass_gate(self):
        order = rows(new_state("r.png"))
        self.assertEqual(order[order.index("pass-gate-check") - 3:order.index("pass-gate-check")],
                         ["turntable-gate", "self-intersection", "attachment-anchor"])
        textured = {row["id"] for row in new_state("r.png", profile="textured")["checklist"]}
        self.assertFalse(GEOMETRY_GATE_IDS & textured)

    def test_a_skipped_gate_says_unmeasured_and_is_listed_at_the_end(self):
        state = self.in_pass()
        order = rows(state)
        mark_steps(state, order[:order.index("self-intersection")], status="done", evidence=["e"])
        with self.assertRaisesRegex(WorkflowStateError, "unmeasured:"):
            mark_steps(state, ["self-intersection"], status="skipped", reason="looks fine to me")
        self.finish(state, skipped="self-intersection")
        self.assertNotIn("unmeasuredGates", status_payload(state))
        set_current_pass(state, "complete")
        self.assertEqual(status_payload(state)["unmeasuredGates"],
                         ["blockout/self-intersection: Playwright is not installed"])

    def test_a_failing_report_is_not_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.json"
            for step, failing, passing in (("turntable-gate", {"passed": False}, {"passed": True}),
                                           ("self-intersection", {"selfIntersecting": True}, {"selfIntersecting": False}),
                                           ("attachment-anchor", {"passed": False}, {"passed": True})):
                with self.subTest(step=step):
                    path.write_text(json.dumps(failing), encoding="utf-8")
                    with self.assertRaisesRegex(WorkflowStateError, "did not pass"):
                        check_evidence({}, [step], [str(path)])
                    path.write_text(json.dumps(passing), encoding="utf-8")
                    check_evidence({}, [step], [str(path)])


class InspectComponent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = json.loads(STRICT_SPEC.read_text(encoding="utf-8"))
        cls.source = generate(cls.spec, "blockout")

    def test_every_emitted_component_has_its_own_block(self):
        emitted = [item["id"] for item in self.spec["componentTree"] if f'nodes["{item["id"]}"] = ' in self.source]
        self.assertGreater(len(emitted), 1)
        for component_id in emitted:
            with self.subTest(component=component_id):
                _line, block = code_block(self.source, component_id)
                self.assertEqual(sum(line.startswith("  nodes[") for line in block), 1)
                self.assertTrue(any(f'meshes["{component_id}"] = ' in line for line in block))

    def test_only_related_feedback_is_shown(self):
        spec = {**self.spec, "devFeedback": [
            {"id": "dev-1", "part": "Lid", "componentId": "lid", "status": "open", "want": "half as tall"},
            {"id": "dev-2", "part": "latch", "componentId": "latch", "status": "open", "want": "rounder"},
            {"id": "dev-3", "part": "Lid", "componentId": "lid", "status": "resolved", "want": "darker"}]}
        text = describe(spec, "Lid", None)
        self.assertIn("half as tall", text)
        self.assertNotIn("rounder", text)
        self.assertNotIn("darker", text)

    def test_long_output_says_it_was_cut_and_unknown_ids_list_the_choices(self):
        command = [sys.executable, str(ROOT / "forge/inspect_component.py"), str(STRICT_SPEC), "--component-id"]
        cut = subprocess.run([*command, "lid", "--max-chars", "300"], capture_output=True, text=True)
        self.assertIn("more characters", cut.stdout)
        unknown = subprocess.run([*command, "nope"], capture_output=True, text=True)
        self.assertEqual(unknown.returncode, 2)
        self.assertIn("lidRidge", unknown.stderr)


if __name__ == "__main__":
    unittest.main()
