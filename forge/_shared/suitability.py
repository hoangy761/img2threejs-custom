"""Read the input-suitability verdict (`suitability.json`) shared by the state CLI and the assessment."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

VERDICTS = ("pass", "conditional", "reject")


def load_suitability(path: Path) -> dict[str, Any]:
    """Return verdict, missing and assumptions; raise ValueError when they contradict each other."""
    try:
        doc = json.loads(path.expanduser().read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"cannot read suitability verdict {path}: {error}") from error
    if not isinstance(doc, dict) or doc.get("verdict") not in VERDICTS:
        raise ValueError(f"{path} needs a verdict: pass, conditional or reject")
    missing, assumptions = doc.get("missing", []), doc.get("assumptions", [])
    if not isinstance(missing, list) or not all(isinstance(item, dict) for item in missing):
        raise ValueError(f"{path}: missing must be a list of objects with what, why, need and required")
    if not isinstance(assumptions, list) or not all(isinstance(item, str) and item.strip() for item in assumptions):
        raise ValueError(f"{path}: assumptions must be a list of sentences")
    if doc["verdict"] == "pass" and missing:
        raise ValueError(f"{path}: a pass verdict cannot list missing data")
    if doc["verdict"] == "reject" and not any(item.get("required") is True for item in missing):
        raise ValueError(f"{path}: a reject verdict must name the required data that is missing")
    if doc["verdict"] == "conditional" and not missing and not assumptions:
        raise ValueError(f"{path}: a conditional verdict must name missing data or the assumptions it rests on")
    return {"verdict": doc["verdict"], "missing": missing, "assumptions": assumptions}
