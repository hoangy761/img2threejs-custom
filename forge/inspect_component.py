#!/usr/bin/env python3
"""Print one component of a sculpt spec with only what a fix to that component needs.

It replaces reading the whole spec and the whole generated factory again on every correction.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from export_record import open_feedback  # noqa: E402

DEFAULT_MAX_CHARS = 12000
# Generated lines can embed a whole component as JSON, which is already printed above.
MAX_LINE = 240
_BLOCK_START = re.compile(r"  const (attachment|endpoint)_\w+ = ")
_BLOCK_END = re.compile(r"  (const attachment_\w+ = |// repetition system|root\.userData\.sculptRuntime = )")


def find_component(spec: dict[str, Any], wanted: str) -> dict[str, Any]:
    items = [item for item in spec.get("componentTree") or [] if isinstance(item, dict)]
    for key in ("id", "name"):
        matches = [item for item in items if str(item.get(key)).casefold() == wanted.casefold()]
        if len(matches) == 1:
            return matches[0]
    raise ValueError(f"no single component {wanted!r}; ids: {', '.join(str(item.get('id')) for item in items)}")


def code_block(source: str, component_id: str) -> tuple[int, list[str]] | None:
    """The generated lines that build one component, found from its `nodes["id"] =` assignment."""
    lines = source.splitlines()
    marker = f"  nodes[{json.dumps(component_id)}] = "
    anchor = next((i for i, line in enumerate(lines) if line.startswith(marker)), None)
    if anchor is None:
        return None
    start = next((i for i in range(anchor, -1, -1) if _BLOCK_START.match(lines[i])), anchor)
    if start and lines[start - 1].startswith("  const attachment_"):
        start -= 1
    end = next((i for i in range(anchor + 1, len(lines))
                if _BLOCK_END.match(lines[i]) or _BLOCK_START.match(lines[i])), len(lines))
    return start + 1, [line if len(line) <= MAX_LINE else line[:MAX_LINE] + " ...(cut)" for line in lines[start:end]]


def mentions(value: Any, words: set[str]) -> bool:
    text = json.dumps(value, ensure_ascii=False).casefold()
    return any(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text) for word in words)


def describe(spec: dict[str, Any], wanted: str, source: str | None) -> str:
    item = find_component(spec, wanted)
    component_id = str(item.get("id"))
    names = {component_id.casefold(), str(item.get("name")).casefold()}
    materials = {str(item.get("material")), *map(str, item.get("materialLayers") or [])}
    sections: list[tuple[str, Any]] = [
        ("component", item),
        ("direct children", [f"{child.get('id')} ({child.get('name')})" for child in spec["componentTree"]
                             if isinstance(child, dict) and child.get("parent") == component_id]),
        ("materials", [entry for entry in spec.get("materials") or []
                       if isinstance(entry, dict) and str(entry.get("id")) in materials]),
        ("open feedback", [entry for entry in open_feedback(spec)
                           if entry.get("componentId") == component_id
                           or str(entry.get("part")).casefold() in names]),
        ("last review", [entry for entry in (spec.get("reviewHistory") or [])[-1:] if mentions(entry, names)]),
    ]
    output = [f"## {title}\n{json.dumps(value, indent=1, ensure_ascii=False)}" for title, value in sections if value]
    if source is not None:
        block = code_block(source, component_id)
        output.append("## generated code\n" + (f"from line {block[0]}\n" + "\n".join(block[1]) if block else
                                              "not found: this pass does not emit the component yet"))
    return "\n\n".join(output)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("spec", type=Path)
    parser.add_argument("--component-id", required=True, help="component id or exact name")
    parser.add_argument("--code", type=Path, help="generated factory, for example src/createObjectModel.ts")
    parser.add_argument("--max-chars", type=int, default=DEFAULT_MAX_CHARS)
    args = parser.parse_args(argv)
    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        text = describe(spec, args.component_id, args.code.read_text(encoding="utf-8") if args.code else None)
    except (OSError, ValueError) as error:
        print(f"inspect error: {error}", file=sys.stderr)
        return 2
    if len(text) > args.max_chars:
        text = (text[:args.max_chars] + f"\n...(cut: {len(text) - args.max_chars} more characters; "
                "raise --max-chars to see them)")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
