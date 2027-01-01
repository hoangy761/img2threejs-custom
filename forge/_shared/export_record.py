"""Versioned exports: what was delivered to the user, and whether the sources changed since."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path
from typing import Any

MODEL_SOURCE = "src/createObjectModel.ts"
_SOURCE_SUFFIXES = {".ts", ".tsx", ".js", ".mjs", ".json"}
# Written by the review tooling, not part of the design: recording a review does not outdate an export.
_BOOKKEEPING = {"reviewHistory", "visualEvidence", "tier1Results", "sculptPipeline", "devFeedback", "localSpecSearch"}
_VERSION = re.compile(r"model-v(\d+)\.")


def design_hash(spec: dict[str, Any]) -> str:
    design = {key: value for key, value in spec.items() if key not in _BOOKKEEPING}
    return hashlib.sha256(json.dumps(design, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def source_hash(workspace: Path) -> str:
    """One hash over the model code and the export settings; an export may import more than one module."""
    files = [path for path in sorted((workspace / "src").rglob("*"))
             if path.is_file() and path.suffix in _SOURCE_SUFFIXES] if (workspace / "src").is_dir() else []
    settings = workspace / ".img2threejs/export.json"
    digest = hashlib.sha256()
    for path in [*files, *([settings] if settings.is_file() else [])]:
        digest.update(path.relative_to(workspace).as_posix().encode("utf-8") + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def open_feedback(spec: dict[str, Any]) -> list[dict[str, Any]]:
    items = spec.get("devFeedback")
    return [item for item in items if isinstance(item, dict) and item.get("status") != "resolved"] \
        if isinstance(items, list) else []


def last_review_defects(spec: dict[str, Any]) -> list[str]:
    """What the last review said was still wrong; this is what a draft hands over."""
    history = [item for item in spec.get("reviewHistory") or [] if isinstance(item, dict)]
    if not history:
        return []
    last = history[-1]
    defects = [f"[{item.get('tag')}] {item.get('part')}: {item.get('fix')}"
               for item in last.get("defects") or [] if isinstance(item, dict)]
    return defects or [str(item) for item in last.get("mismatches") or []] or [str(last.get("summary") or "")]


def publish(workspace: Path, artifact: Path, export_dir: str, *, kind: str, spec: dict[str, Any],
            state: dict[str, Any], draft: bool) -> dict[str, Any]:
    """Copy a verified artifact to the next model-vN file. An earlier version is never overwritten."""
    folder = (workspace / export_dir).resolve()
    if not folder.is_relative_to(workspace.resolve()):
        raise ValueError(f"--export-dir must stay inside the workspace: {export_dir}")
    folder.mkdir(parents=True, exist_ok=True)
    used = [int(match[1]) for match in (_VERSION.match(path.name) for path in folder.iterdir()) if match]
    used += [int(item["version"]) for item in state.get("exports", [])]
    version = max(used, default=0) + 1
    target = folder / f"model-v{version}{artifact.suffix}"
    shutil.copyfile(artifact, target)
    record = {
        "version": version, "path": target.relative_to(workspace.resolve()).as_posix(), "kind": kind, "draft": draft,
        "passId": state.get("currentPass"), "round": (state.get("devReview") or {}).get("round", 0),
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "designHash": design_hash(spec), "sourceHash": source_hash(workspace),
    }
    if draft:
        record["openDefects"] = last_review_defects(spec)
        (folder / f"model-v{version}.draft.json").write_text(json.dumps({
            "draft": True, "accepted": False, "pass": state.get("currentPass"),
            "stopReason": state.get("stopReason"), "openDefects": record["openDefects"],
        }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    state.setdefault("exports", []).append(record)
    return record
