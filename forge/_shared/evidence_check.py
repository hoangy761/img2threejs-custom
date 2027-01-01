"""Check what `state.py mark ... --status done` claims, before the checklist accepts it.

`mark_steps` only knows that evidence is non-empty text. This module, called by the CLI, refuses a
missing file, a failing report, and a gate that does not pass on the current spec. It is not called
from `mark_steps`, because internal callers record steps they have already verified themselves.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

from export_record import open_feedback
from suitability import load_suitability
from workflow_state import WorkflowStateError

_FORGE = Path(__file__).resolve().parents[1]
_PATH_LIKE = re.compile(r"[^\s]*\.[A-Za-z][A-Za-z0-9]{0,5}\Z")

# Steps whose evidence must include a JSON report, and the test that report has to meet.
_REPORTS = {
    "reference-admission": ("admission report", lambda doc: doc.get("admitted"), lambda doc: doc["admitted"] is True),
    "multi-angle-review": ("multi-angle report", lambda doc: doc.get("degenerate"),
                           lambda doc: doc["degenerate"] is False),
    "part-coverage": ("part-coverage report", lambda doc: doc.get("result"), lambda doc: doc["result"] == "pass"),
    "turntable-gate": ("turntable report", lambda doc: doc.get("passed"), lambda doc: doc["passed"] is True),
    "self-intersection": ("self-intersection report", lambda doc: doc.get("selfIntersecting"),
                          lambda doc: doc["selfIntersecting"] is False),
    "attachment-anchor": ("attachment report", lambda doc: doc.get("passed"), lambda doc: doc["passed"] is True),
}
# Steps that exist to produce a file: a sentence saying it was done is not evidence.
_FILE_STEPS = {"pre-spec-assessment", "detail-inventory", "spec-authoring", "render-capture"}


def _looks_like_path(value: str) -> bool:
    return "://" not in value and _PATH_LIKE.fullmatch(value.rsplit("/", 1)[-1]) is not None


def _json(path: Path) -> dict[str, Any] | None:
    if path.suffix.lower() != ".json":
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WorkflowStateError(f"evidence {path} is not readable JSON: {error}") from error
    return value if isinstance(value, dict) else None


def _state_spec(state: dict[str, Any]) -> tuple[Path, dict[str, Any]]:
    recorded = str(state["artifacts"].get("spec") or "")
    path = Path(recorded).expanduser()
    if not recorded or not path.is_file():
        raise WorkflowStateError(f"this step is checked against the spec, but {recorded or '<spec>'} does not exist")
    return path, _json(path) or {}


def _check_gate_on_spec(state: dict[str, Any], step_id: str) -> None:
    for folder in ("stage2_spec", "stage3_build"):
        if str(_FORGE / folder) not in sys.path:
            sys.path.append(str(_FORGE / folder))
    path, spec = _state_spec(state)
    pass_id = str(state.get("currentPass") or "")
    if step_id == "strict-validation":
        from validate_sculpt_spec import validate_spec
        errors, warnings = validate_spec(spec)
        problems = [*errors, *(item for item in warnings if item.startswith("quality:"))]
        if problems:
            raise WorkflowStateError(f"{path} does not pass --strict-quality: " + "; ".join(problems[:3]))
    elif step_id == "tier1-diagnostics":
        from orchestrate_passes import VISUAL_PASS_IDS, has_passing_tier1_result
        if pass_id in VISUAL_PASS_IDS and not has_passing_tier1_result(spec, pass_id):
            raise WorkflowStateError(f"{path} records no passing Tier 1 result for {pass_id}; fix the render, or record "
                                     "a refine review")
    elif step_id == "pass-gate-check":
        from orchestrate_passes import check_pass
        ok, message, _pipeline = check_pass(spec, pass_id)
        if not ok:
            raise WorkflowStateError(f"the pass gate does not pass: {message}")


def check_evidence(state: dict[str, Any], step_ids: list[str], evidence: list[str]) -> dict[str, Any]:
    """Raise WorkflowStateError when the evidence does not support `done`; return what it recorded."""
    paths = []
    for value in evidence:
        path = Path(value).expanduser()
        if path.is_file():
            paths.append(path)
        elif _looks_like_path(value):
            raise WorkflowStateError(f"evidence file does not exist: {value}")
    found: dict[str, Any] = {}
    for step_id in step_ids:
        if step_id in _FILE_STEPS and not paths:
            raise WorkflowStateError(f"{step_id} needs the file it produced as evidence")
        if step_id == "reference-suitability":
            verdicts = [path for path in paths if path.suffix.lower() == ".json"]
            if len(verdicts) != 1:
                raise WorkflowStateError("reference-suitability needs one JSON verdict file as evidence, for example "
                                         "suitability.json; see grimoire/intake/validation_rubric.md")
            try:
                found["suitability"] = load_suitability(verdicts[0])
            except ValueError as error:
                raise WorkflowStateError(str(error)) from error
        elif step_id in _REPORTS:
            label, present, passes = _REPORTS[step_id]
            reports = [doc for doc in map(_json, paths) if doc is not None and present(doc) is not None]
            if not reports:
                raise WorkflowStateError(f"{step_id} needs its {label} as evidence; if the gate cannot run, mark the "
                                         "step skipped with --reason")
            if not all(passes(doc) for doc in reports):
                raise WorkflowStateError(f"{step_id}: the {label} did not pass; fix the cause, or mark the step skipped "
                                         "with --reason")
            if step_id == "reference-admission":
                hashes = [(doc.get("provenance") or {}).get("pHash") for doc in reports]
                found["hashes"] = [value for value in hashes if isinstance(value, int)]
        elif step_id == "dev-fix":
            pending = open_feedback(_state_spec(state)[1])
            if pending:
                raise WorkflowStateError("feedback is still open: " + ", ".join(str(item["id"]) for item in pending))
        elif step_id in {"strict-validation", "tier1-diagnostics", "pass-gate-check"}:
            _check_gate_on_spec(state, step_id)
    return found
