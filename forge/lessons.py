#!/usr/bin/env python3
"""Keep the defects that came back, and the fix that worked, for the next model.

`collect` reads one finished run. It never edits SKILL.md, grimoire/ or forge/: `propose` only prints a
report, and a person decides. See docs/lessons/README.md for the statuses.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "forge/_shared"))
from defects import PREFERENCE  # noqa: E402
from workflow_state import REFINE_ACTIONS, WorkflowStateError, load_state  # noqa: E402

STATUSES = ("candidate", "confirmed", "ineffective", "promoted")
REPEATS_IN_ONE_RUN = 2
FAILURES_BEFORE_INEFFECTIVE = 2
RUNS_BEFORE_PROPOSAL = 3
TEXT_FIELDS = ("objectType", "part", "symptom", "cause", "fix", "check")
_PATH = re.compile(r"(?:^|[\s\"'(])(?:~?/[\w.-]+/|[A-Za-z]:\\)|https?://")
_LOWERS_A_GATE = re.compile(
    r"\b(?:lower|reduce|relax|loosen|disable|skip|bypass)\w*\b.{0,40}\b(?:threshold|gate|check)s?\b"
    r"|(?:hạ|giảm|nới|tắt|bỏ qua).{0,40}(?:ngưỡng|gate)", re.IGNORECASE)


def read_lessons(folder: Path) -> list[dict[str, Any]]:
    path = folder / "lessons.jsonl"
    lessons = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines() if path.exists() else (), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"{path}:{number} is not JSON: {error}") from error
        if not isinstance(item, dict) or not item.get("id") or item.get("status") not in STATUSES:
            raise ValueError(f"{path}:{number} needs an id and a status from: {', '.join(STATUSES)}")
        lessons.append(item)
    return lessons


def search_record(lesson: dict[str, Any]) -> dict[str, Any]:
    values = {field: str(lesson.get(field) or "") for field in TEXT_FIELDS}
    content = f"Symptom: {values['symptom']}. Cause: {values['cause']}. Fix: {values['fix']}. Check: {values['check']}."
    return {
        "record_id": f"lessons.{lesson['id']}", "collection": "lessons", "domain": values["objectType"] or "any",
        "kind": "lesson", "entity": values["part"] or "any", "title": f"{lesson.get('tag')}: {values['part']}",
        "aliases": [str(lesson.get("tag")), values["objectType"]], "content": content,
        "constraints": ["A hint only: the reference image and the user's request take precedence."],
        "measurements": [], "source_refs": [{"path": "docs/lessons/lessons.jsonl"}], "evidence_refs": [],
        "observation_status": "observed", "confidence": 0.5,
        "assumptions": [f"Seen {lesson.get('seenCount', 1)} times in {lesson.get('runCount', 1)} runs."],
    }


def write_lessons(folder: Path, lessons: list[dict[str, Any]]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    confirmed = [search_record(item) for item in lessons if item["status"] == "confirmed"]
    for name, rows in (("lessons.jsonl", lessons), ("search.jsonl", confirmed)):
        temporary = folder / f".{name}.tmp"
        temporary.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
        os.replace(temporary, folder / name)


def object_type(spec: dict[str, Any]) -> str:
    declared = ((spec.get("preSpecAssessment") or {}).get("objectClass") or {}).get("primaryType")
    return str(declared or "").strip()


def key(item: dict[str, Any]) -> tuple[str, str, str]:
    return tuple(" ".join(str(item.get(field) or "").casefold().split()) for field in ("tag", "objectType", "part"))


def run_key(spec: dict[str, Any], state_path: Path) -> str:
    """Tells runs apart without storing which project they were."""
    return hashlib.sha256(f"{state_path.resolve()}\0{spec.get('targetId')}".encode()).hexdigest()[:12]


def findings(spec: dict[str, Any], state: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    """What this run taught: feedback the user approved, and defects the reviews saw twice and then fixed."""
    found: dict[tuple[str, str, str], dict[str, Any]] = {}
    history = (state.get("devReview") or {}).get("history") or []
    approved_round = max((item["round"] for item in history if item.get("decision") == "approved"), default=0)
    for item in spec.get("devFeedback") or []:
        if item.get("status") != "resolved" or item.get("round", 0) > approved_round \
                or item.get("tag") in {None, PREFERENCE}:
            continue
        lesson = {"tag": item["tag"], "objectType": kind, "part": item["part"], "symptom": item["wrong"],
                  "cause": item.get("cause", ""), "fix": item["change"], "check": f"View: {item['view']}"}
        entry = found.setdefault(key(lesson), {**lesson, "status": "confirmed", "source": "dev", "count": 0})
        entry["count"] += 1

    reviews = [item for item in spec.get("reviewHistory") or [] if isinstance(item, dict)]
    repeated: dict[tuple[str, str, str], list[tuple[int, dict[str, Any], dict[str, Any]]]] = {}
    for index, review in enumerate(reviews):
        if review.get("action") in REFINE_ACTIONS:
            for defect in review.get("defects") or []:
                repeated.setdefault(key({**defect, "objectType": kind}), []).append((index, review, defect))
    for name, seen in repeated.items():
        index, review, defect = seen[-1]
        fixed = any(later.get("passId") == review.get("passId") and later.get("action") == "continue"
                    for later in reviews[index + 1:])
        if name in found:
            found[name]["count"] += len(seen)
        elif len(seen) >= REPEATS_IN_ONE_RUN and fixed:
            found[name] = {"tag": defect["tag"], "objectType": kind, "part": defect["part"],
                           "symptom": str(review.get("summary") or ""), "cause": "", "fix": defect["fix"],
                           "check": f"Pass: {review.get('passId')}", "status": "candidate", "source": "review",
                           "count": len(seen)}
    return list(found.values())


def failures_after_use(spec: dict[str, Any], lesson: dict[str, Any], kind: str) -> int:
    """How often the defect was still reported once a review said the lesson had been applied."""
    applied, failures = False, 0
    for review in spec.get("reviewHistory") or []:
        applied = applied or lesson["id"] in (review.get("appliedLessons") or [])
        if applied and review.get("action") in REFINE_ACTIONS:
            failures += any(key({**defect, "objectType": kind}) == key(lesson) for defect in review.get("defects") or [])
    return failures


def refusal(item: dict[str, Any], private_names: set[str]) -> str | None:
    text = " ".join(str(item.get(field) or "") for field in TEXT_FIELDS)
    if _PATH.search(text):
        return "it contains a file path or link"
    # The object type is meant to be stored, so a target simply named after it reveals nothing.
    kind = str(item["objectType"]).casefold()
    for name in private_names:
        if name and name.casefold() != kind and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.IGNORECASE):
            return f"it names this project ({name})"
    if _LOWERS_A_GATE.search(str(item["fix"])):
        return "its fix lowers or skips a gate"
    return None


def new_id(item: dict[str, Any], taken: set[str]) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", f"{item['tag']}-{item['part']}".casefold()).strip("-")
    return next(f"{slug}-{n:03d}" for n in range(1, 1000) if f"{slug}-{n:03d}" not in taken)


def collect(lessons: list[dict[str, Any]], spec: dict[str, Any], state: dict[str, Any], state_path: Path,
            kind: str) -> list[str]:
    """Merge one run into the lessons. Collecting the same run again changes nothing."""
    run = run_key(spec, state_path)
    names = {str(spec.get("targetName") or ""), str(spec.get("targetId") or "")}
    messages = []
    by_key = {key(item): item for item in lessons}
    for item in findings(spec, state, kind):
        reason = refusal(item, names)
        if reason:
            messages.append(f"left out {item['tag']} / {item['part']}: {reason}; reword it in the spec to keep it")
            continue
        count = item.pop("count")
        lesson = by_key.get(key(item))
        if lesson is None:
            lesson = {"id": new_id(item, {row["id"] for row in lessons}), **item, "runs": {}}
            lessons.append(lesson)
            by_key[key(item)] = lesson
            messages.append(f"new {lesson['status']} {lesson['id']}: {lesson['fix']}")
        else:
            if lesson["fix"].casefold() != item["fix"].casefold():
                messages.append(f"{lesson['id']} already says {lesson['fix']!r}; this run used {item['fix']!r}. "
                                "If they contradict, ask the user which one to keep")
            if lesson["status"] == "candidate" and (item["status"] == "confirmed" or set(lesson["runs"]) - {run}):
                lesson["status"] = "confirmed"
                messages.append(f"confirmed {lesson['id']}")
        lesson["runs"][run] = count
    for lesson in lessons:
        failed = failures_after_use(spec, lesson, kind)
        if failed:
            lesson.setdefault("failedRuns", {})[run] = failed
        if lesson["status"] == "confirmed" and sum(lesson.get("failedRuns", {}).values()) >= FAILURES_BEFORE_INEFFECTIVE:
            lesson["status"] = "ineffective"
            messages.append(f"ineffective {lesson['id']}: it was applied and the defect still came back")
        # A lesson typed in by hand has no per-run record; its own counts stand.
        if lesson.get("runs"):
            lesson.update(seenCount=sum(lesson["runs"].values()), runCount=len(lesson["runs"]))
    return messages


def proposal(lessons: list[dict[str, Any]], wanted: str | None) -> str:
    chosen = [item for item in lessons if (item["id"] == wanted if wanted else item["status"] == "confirmed"
                                           and item.get("runCount", 0) >= RUNS_BEFORE_PROPOSAL)]
    if not chosen:
        return (f"no lesson {wanted!r}" if wanted
                else f"no lesson is confirmed in {RUNS_BEFORE_PROPOSAL} or more runs yet")
    parts = ["# Proposed skill changes\n\nNothing has been changed. Decide on each one separately."]
    for item in chosen:
        parts.append(f"""## {item['id']} (seen {item.get('seenCount', 1)} times in {item.get('runCount', 1)} runs)

- Defect: {item.get('symptom')} ({item['tag']}, {item.get('objectType') or 'any object'}, {item.get('part')})
- Cause: {item.get('cause') or 'not recorded'}
- Fix that worked: {item.get('fix')}
- How to check: {item.get('check')}
- Where to put it, first that fits: a gate with a test in forge/ if a script can measure it; otherwise one short
  rule in the matching grimoire/ file; SKILL.md only if it applies to every object.
- Not allowed: lowering or skipping an existing gate.
- After it lands: python3 forge/lessons.py set-status {item['id']} promoted""")
    return "\n\n".join(parts)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", type=Path, default=ROOT / "docs/lessons")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("collect", help="learn from one run")
    command.add_argument("--spec", type=Path, required=True)
    command.add_argument("--state", type=Path, default=Path(".img2threejs/state.json"))
    command.add_argument("--object-type", help="defaults to preSpecAssessment.objectClass.primaryType")
    command.add_argument("--dry-run", action="store_true", help="show the result without saving it")
    command = commands.add_parser("set-status", help="record a decision about one lesson")
    command.add_argument("id")
    command.add_argument("status", choices=STATUSES)
    command = commands.add_parser("propose", help="print skill changes worth considering; edits nothing")
    command.add_argument("--id", help="report on this lesson even if it has not been seen in enough runs")
    commands.add_parser("rebuild", help="regenerate search.jsonl after editing lessons.jsonl by hand")
    args = parser.parse_args(argv)
    try:
        lessons = read_lessons(args.dir)
        if args.command == "propose":
            print(proposal(lessons, args.id))
            return 0
        if args.command == "collect":
            spec = json.loads(args.spec.read_text(encoding="utf-8"))
            kind = (args.object_type or object_type(spec)).strip()
            if not kind:
                raise ValueError("the spec names no objectClass.primaryType; pass --object-type")
            print("\n".join(collect(lessons, spec, load_state(args.state), args.state, kind)) or "nothing new to learn")
            if args.dry_run:
                print("dry run: nothing was saved")
                return 0
        elif args.command == "set-status":
            lesson = next((item for item in lessons if item["id"] == args.id), None)
            if lesson is None:
                raise ValueError(f"no lesson {args.id!r}")
            lesson["status"] = args.status
        write_lessons(args.dir, lessons)
        return 0
    except (OSError, ValueError, WorkflowStateError) as error:
        print(f"lessons error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
