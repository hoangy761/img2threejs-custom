#!/usr/bin/env python3
"""Record what the user decided about an export: feedback, how it was resolved, or approval.

Run `approve` only after the user has said the export is accepted, and quote them in --note. This
script checks which file was approved; it cannot check who typed the command.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_shared"))
from defects import PREFERENCE, TAGS  # noqa: E402
from export_record import MODEL_SOURCE, design_hash, open_feedback, source_hash  # noqa: E402
from routing_release import ROUTING_ONLY, refuse  # noqa: E402
from workflow_state import (  # noqa: E402
    WorkflowStateError,
    close_dev_review,
    load_state,
    open_dev_round,
    save_state,
)


def write_spec(path: Path, spec: dict[str, Any]) -> None:
    path.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def parse_item(value: str) -> dict[str, str]:
    fields = [field.strip() for field in value.split("|")]
    if len(fields) != 4 or not all(fields):
        raise ValueError(f"feedback reads PART|VIEW|WHAT IS WRONG|WHAT IS WANTED, got {value!r}")
    return dict(zip(("part", "view", "wrong", "want"), fields))


def component_for(spec: dict[str, Any], part: str) -> str | None:
    for item in spec.get("componentTree") or []:
        if isinstance(item, dict) and part.casefold() in {str(item.get("id")).casefold(),
                                                          str(item.get("name")).casefold()}:
            return str(item["id"])
    return None


def latest_export(state: dict[str, Any]) -> dict[str, Any] | None:
    exports = state.get("exports") or []
    return exports[-1] if exports else None


def record_feedback(state: dict[str, Any], spec: dict[str, Any], values: list[str]) -> list[dict[str, Any]]:
    items = [parse_item(value) for value in values]
    latest = latest_export(state)
    on_draft = (state["status"] == "stopped" and latest is not None and latest["draft"]
                and "correction-loops-reached" in str(state.get("stopReason")))
    if not on_draft and state["status"] != "complete" and state["currentStep"] != "dev-review":
        raise WorkflowStateError(f"there is no export to give feedback on; current step: {state['currentStep']}")
    if open_feedback(spec):
        raise WorkflowStateError("earlier feedback is still open; resolve it first")
    round_number = open_dev_round(state)
    recorded = spec.setdefault("devFeedback", [])
    added = []
    for item in items:
        added.append({"id": f"dev-{len(recorded) + 1}", "round": round_number, **item,
                      "componentId": component_for(spec, item["part"]), "status": "open",
                      "export": latest["path"] if latest else None, "designHash": design_hash(spec)})
        recorded.append(added[-1])
    return added


def resolve(spec: dict[str, Any], item_id: str, change: str, module: str | None, workspace: Path, *, tag: str,
            cause: str) -> None:
    item = next((entry for entry in open_feedback(spec) if entry.get("id") == item_id), None)
    if item is None:
        raise ValueError(f"no open feedback {item_id!r}")
    if not change.strip():
        raise ValueError("--spec-change must say what changed")
    if tag != PREFERENCE and not cause.strip():
        raise ValueError(f"--cause must say why it went wrong; use --tag {PREFERENCE} for a wish that was not a defect")
    if module:
        path = (workspace / module).resolve()
        if not path.is_file() or path == (workspace / MODEL_SOURCE).resolve():
            raise ValueError(f"--module must be an existing file other than {MODEL_SOURCE}, which is regenerated")
        item["module"] = module
    elif design_hash(spec) == item["designHash"]:
        raise ValueError(f"the spec has not changed since {item_id} was recorded; a fix made only in {MODEL_SOURCE} "
                         "is lost when it is regenerated")
    item.update(status="resolved", change=change.strip(), tag=tag, cause=cause.strip())


def approve(state: dict[str, Any], spec: dict[str, Any], export: str | None, note: str, workspace: Path) -> None:
    if not note.strip():
        raise ValueError("--note must quote the user's approval")
    if open_feedback(spec):
        raise WorkflowStateError("feedback from the user is still open")
    latest = latest_export(state)
    rows = {row["id"]: row for row in state["checklist"]}
    if rows.get("emission-target", {}).get("status") == "skipped":
        if export:
            raise ValueError("this round skipped the export, so there is no file to approve; leave --export out")
        return close_dev_review(state, evidence=MODEL_SOURCE, note=note.strip())
    if latest is None or not export:
        raise ValueError("--export must name the exported file the user approved")
    chosen = (workspace / export).resolve()
    if chosen != (workspace / latest["path"]).resolve():
        raise ValueError(f"only the latest export can be approved: {latest['path']}")
    if latest["draft"]:
        raise ValueError(f"{latest['path']} is a draft of an unfinished pass and cannot be approved")
    if latest["round"] != (state.get("devReview") or {}).get("round", 0):
        raise ValueError(f"{latest['path']} was exported before the latest feedback; export again")
    if design_hash(spec) != latest["designHash"] or source_hash(workspace) != latest["sourceHash"]:
        raise ValueError(f"the spec or the model code changed after {latest['path']} was exported; export again")
    if not chosen.is_file():
        raise ValueError(f"{latest['path']} no longer exists")
    close_dev_review(state, evidence=latest["path"], note=note.strip())


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (("feedback", "record what the user wants changed and reopen the fix, export and review steps"),
                       ("resolve", "record how one feedback item was fixed"),
                       ("approve", "record that the user accepted the latest export")):
        command = commands.add_parser(name, help=text)
        command.add_argument("--spec", type=Path, required=True)
        command.add_argument("--state", type=Path, default=Path(".img2threejs/state.json"))
        command.add_argument("--workspace", type=Path, default=Path.cwd())
        if name == "feedback":
            command.add_argument("--item", action="append", required=True, metavar="PART|VIEW|WRONG|WANT")
        elif name == "resolve":
            command.add_argument("--id", required=True)
            command.add_argument("--spec-change", required=True)
            command.add_argument("--tag", required=True, choices=(*TAGS, PREFERENCE))
            command.add_argument("--cause", default="", help="why it went wrong; not needed for a preference")
            command.add_argument("--module", help="separate source file, for a fix the spec cannot express")
        else:
            command.add_argument("--export")
            command.add_argument("--note", required=True)
    args = parser.parse_args(argv)
    try:
        state = load_state(args.state)
        if "routeChild" in state or "routeDecision" in state:
            return refuse(ROUTING_ONLY, kind="img2.state-command", version=1)
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        if args.command == "feedback":
            added = record_feedback(state, spec, args.item)
            # The spec first: if the second write fails, the request itself is not lost.
            write_spec(args.spec, spec)
            save_state(args.state, state)
            print("\n".join(f"{item['id']}: {item['part']} -> {item['want']}" for item in added))
        elif args.command == "resolve":
            resolve(spec, args.id, args.spec_change, args.module, args.workspace.resolve(), tag=args.tag,
                    cause=args.cause)
            write_spec(args.spec, spec)
            print(f"resolved {args.id}; still open: {len(open_feedback(spec))}")
        else:
            approve(state, spec, args.export, args.note, args.workspace.resolve())
            save_state(args.state, state)
            print(f"approved; run status: {state['status']}")
            print(f"record what was learned: python3 forge/lessons.py collect --spec {args.spec}")
        return 0
    except (OSError, ValueError) as error:
        print(f"dev-review error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
