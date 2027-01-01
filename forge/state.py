#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "_shared"))

from domains import DomainRegistryError, domain_profile, registered_domains  # noqa: E402
from routing_release import ROUTING_ONLY, refuse
from textured_profile import (  # noqa: E402
    BASE_PROFILES,
    DEFAULT_MAX_GENERATIONS,
    PROCEDURAL_PREFIX,
    TEXTURED_PROFILE,
    default_profile,
    generator_available,
)
from evidence_check import check_evidence  # noqa: E402
from workflow_state import (  # noqa: E402
    HALTED_STATUSES,
    WorkflowStateError,
    answer_user,
    ask_user,
    load_state,
    mark_steps,
    new_state,
    question_lines,
    reopen_run,
    save_state,
    status_payload,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Minimal local checklist state for img2threejs")
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init")
    init.add_argument("--state", type=Path, default=Path(".img2threejs/state.json"))
    init.add_argument("--reference", required=True)
    # Choices come from the registry, so installing a domain makes its profile available here without
    # editing the base CLI. new_state() re-checks and names the available set on a bad value.
    # Guarded: registered_domains() at argparse-construction time is exactly the shape targets.py
    # documents avoiding -- a broken registry (e.g. a duplicate domain id during a half-applied
    # extraction) must degrade THIS parser to generic-only choices, not kill `status`/`mark` for
    # every profile on the machine. new_state() then reports the real registry error.
    try:
        domains = sorted(registered_domains())
    except DomainRegistryError:
        domains = []
    profile_choices = (*BASE_PROFILES, *domains,
                       *(PROCEDURAL_PREFIX + name for name in ("generic", *domains)))
    # With no explicit profile, the same generator check applies to every domain.
    init.add_argument("--profile", choices=profile_choices, default=None,
                      help="default: textured when a generator MCP tool is configured, else procedural for the selected domain")
    init.add_argument("--domain", default="generic",
                      help="registered domain for automatic profile selection, or for an explicit textured profile")
    init.add_argument("--max-generations", type=int, default=DEFAULT_MAX_GENERATIONS,
                      help="textured profile only: generation cap (default 4)")
    init.add_argument("--spec", default="")
    init.add_argument("--max-per-pass", type=int, default=3)
    init.add_argument("--max-total", type=int, default=6)

    status = commands.add_parser("status")
    status.add_argument("--state", type=Path, default=Path(".img2threejs/state.json"))
    status.add_argument("--json", action="store_true")

    mark = commands.add_parser("mark")
    mark.add_argument("step", nargs="+")
    mark.add_argument("--state", type=Path, default=Path(".img2threejs/state.json"))
    mark.add_argument("--status", choices=("done", "skipped", "pending"), default="done")
    mark.add_argument("--evidence", action="append", default=[])
    mark.add_argument("--reason", default="")

    ask = commands.add_parser("ask", help="store questions for the user and halt until they answer")
    ask.add_argument("--state", type=Path, default=Path(".img2threejs/state.json"))
    ask.add_argument("--question", action="append", required=True, metavar="WHAT|WHY|NEED[|optional]",
                     help="what is missing | why it matters | what to send; repeatable, 5 at most")

    answer = commands.add_parser("answer", help="record the user's reply and resume the run")
    answer.add_argument("--state", type=Path, default=Path(".img2threejs/state.json"))
    answer.add_argument("--text", required=True, help="what the user replied, in their words")
    answer.add_argument("--image", action="append", default=[], help="an image the user sent; repeatable")
    answer.add_argument("--replace-reference", action="store_true",
                        help="the single --image replaces the original reference")

    reopen = commands.add_parser("reopen", help="resume a stopped run with a reason and, for a budget stop, new limits")
    reopen.add_argument("--state", type=Path, default=Path(".img2threejs/state.json"))
    reopen.add_argument("--reason", required=True)
    reopen.add_argument("--max-per-pass", type=int)
    reopen.add_argument("--max-total", type=int)

    return parser


def _parse_question(value: str) -> dict:
    fields = [field.strip() for field in value.split("|")]
    if len(fields) not in {3, 4} or (len(fields) == 4 and fields[3] != "optional"):
        raise WorkflowStateError(f"a question reads WHAT|WHY|NEED or WHAT|WHY|NEED|optional, got {value!r}")
    return {"what": fields[0], "why": fields[1], "need": fields[2], "required": len(fields) == 3}


def print_status(state: dict, *, as_json: bool = False) -> None:
    payload = status_payload(state)
    if as_json:
        print(json.dumps(payload, ensure_ascii=False))
        return
    loop = payload["loop"]
    print(
        f"STATE status={payload['status']} step={payload['currentStep']} "
        f"pass={payload['currentPass'] or 'none'} "
        f"loop={loop['passCount']}/{loop['maxPerPass']} total={loop['totalCount']}/{loop['maxTotal']}"
    )
    if payload["stopReason"]:
        print(f"STOP: {payload['stopReason']}")
    elif payload.get("questions"):
        print("\n".join(question_lines(payload)))
    elif payload["nextCommand"]:
        print(f"next command: {payload['nextCommand']}")
    print("pending mandatory steps:")
    for step_id in payload["pending"]:
        print(f"- {step_id}")


def _mark(state: dict, args: argparse.Namespace) -> None:
    found = {}
    if args.status == "done" and state["status"] == "active":
        found = check_evidence(state, args.step, args.evidence)
    verdict = found.get("suitability")
    if verdict and verdict["missing"]:
        # Not enough data yet: the step stays pending and the run waits for the user.
        if state["currentStep"] != "reference-suitability":
            raise WorkflowStateError(f"out-of-order checklist update: expected {state['currentStep']}, "
                                     "received reference-suitability")
        if len(args.step) != 1:
            raise WorkflowStateError("mark reference-suitability on its own; it has open questions")
        ask_user(state, verdict["missing"])
        return
    mark_steps(state, args.step, status=args.status, evidence=args.evidence, reason=args.reason)
    artifacts = state["artifacts"]
    if found.get("hashes"):
        artifacts["admittedHashes"] = list(dict.fromkeys([*artifacts.get("admittedHashes", []), *found["hashes"]]))
    if "reference-admission" in args.step and args.status != "pending":
        artifacts.pop("newReferences", None)


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "init":
            if args.state.expanduser().exists():
                raise WorkflowStateError(f"refusing to overwrite existing state: {args.state}")
            profile = args.profile
            domain = args.domain
            if profile is None:
                profile = default_profile()
                if profile == TEXTURED_PROFILE:
                    print(f"starting the textured profile (domain {args.domain})", file=sys.stderr)
                else:
                    domain_profile(domain)  # Accept a domain id, not an explicit profile alias.
                    profile, domain = domain, "generic"
                    print(f"textured profile unavailable ({generator_available()['detail']}); "
                          f"starting the procedural-{profile} profile", file=sys.stderr)
            state = new_state(
                args.reference,
                profile=profile,
                spec=args.spec,
                max_per_pass=args.max_per_pass,
                max_total=args.max_total,
                domain_id=domain,
                max_generations=args.max_generations,
            )
            if profile == TEXTURED_PROFILE and args.domain != "generic" and not any(
                    row["scope"] == "rig" for row in state["checklist"]):
                print(f"note: domain {args.domain!r} contributes no rig rows to the textured profile; "
                      "an installed plugin that declares a rig track names its own domain id", file=sys.stderr)
            save_state(args.state, state)
            print_status(state)
            return 0
        state = load_state(args.state)
        if args.command == "status":
            print_status(state, as_json=args.json)
        else:
            if "routeChild" in state or "routeDecision" in state:
                return refuse(ROUTING_ONLY, kind="img2.state-command", version=1)
            if args.command == "mark":
                _mark(state, args)
            elif args.command == "ask":
                ask_user(state, [_parse_question(value) for value in args.question])
            elif args.command == "answer":
                missing = [path for path in args.image if not Path(path).expanduser().is_file()]
                if missing:
                    raise WorkflowStateError(f"image does not exist: {', '.join(missing)}")
                answer_user(state, args.text, images=args.image, replace_reference=args.replace_reference)
            else:
                reopen_run(state, args.reason, max_per_pass=args.max_per_pass, max_total=args.max_total)
            save_state(args.state, state)
            print_status(state)
        return 3 if state.get("status") in HALTED_STATUSES else 0
    except (OSError, WorkflowStateError, DomainRegistryError) as error:
        print(f"state error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
