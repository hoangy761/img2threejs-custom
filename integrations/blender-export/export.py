#!/usr/bin/env python3
"""Three.js -> GLB -> .blend. Called by `emit_target.py --target glb|blend`; not a second export path.

Settings are optional and live in the workspace at `.img2threejs/export.json`:
  {"entry": "src/createObjectModel.ts", "factory": "createChairModel", "blender": "/path/to/Blender"}
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT_DIR = Path(".img2/artifacts/blender-export")
DEFAULT_ENTRY = "src/createObjectModel.ts"
MAC_BLENDER = Path("/Applications/Blender.app/Contents/MacOS/Blender")


class ExportError(RuntimeError):
    pass


def settings(workspace: Path) -> dict:
    path = workspace / ".img2threejs/export.json"
    if not path.is_file():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ExportError(f"cannot read {path}: {error}") from error
    if not isinstance(value, dict) or not all(isinstance(item, str) for item in value.values()):
        raise ExportError(f"{path} must be an object of strings: entry, factory, blender")
    return value


def find_blender(configured: str | None) -> str:
    if configured:
        if not Path(configured).expanduser().is_file():
            raise ExportError(f"the configured Blender does not exist: {configured}")
        return str(Path(configured).expanduser())
    found = shutil.which("blender") or (str(MAC_BLENDER) if MAC_BLENDER.is_file() else None)
    if not found:
        raise ExportError("Blender was not found; install it, set \"blender\" in .img2threejs/export.json, "
                          "or export with --target glb instead")
    return found


def run(command: list[str], *, cwd: Path, what: str) -> None:
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    except OSError as error:
        raise ExportError(f"{what} could not start: {error}") from error
    if result.returncode:
        detail = (result.stderr.strip() or result.stdout.strip())[-2000:]
        raise ExportError(f"{what} failed (exit {result.returncode}): {detail}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=("glb", "blend"), required=True)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args(argv)
    workspace = args.workspace.resolve()
    out = workspace / OUT_DIR
    glb, blend, report = out / "model.glb", out / "model.blend", out / "export-report.json"
    try:
        config = settings(workspace)
        # Resolved first, so a missing Blender is reported before any work is done.
        blender = find_blender(config.get("blender")) if args.kind == "blend" else None
        out.mkdir(parents=True, exist_ok=True)
        run(["node", str(HERE / "export_glb.mjs"), str(workspace), config.get("entry", DEFAULT_ENTRY),
             config.get("factory", ""), str(glb), str(report)], cwd=workspace, what="GLB export")
        if blender:
            run([blender, "--background", "--factory-startup", "--python-exit-code", "1",
                 "--python", str(HERE / "to_blend.py"), "--", str(glb), str(blend), str(report)],
                cwd=workspace, what="Blender conversion")
    except ExportError as error:
        print(f"blender-export: {error}", file=sys.stderr)
        return 1
    print(report.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
