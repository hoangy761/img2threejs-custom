#!/usr/bin/env python3
"""Register this exporter so `emit_target.py --target glb|blend` can find it.

Writes only its own entry: a link at $IMG2_HOME/plugins/blender-export and one row in
$IMG2_HOME/plugins.json (default ~/.img2). Other plugins and their rows are left alone.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN_ID = "blender-export"


def install(home: Path) -> str:
    registry = home / "plugins.json"
    document = {"plugins": []}
    if registry.exists():
        document = json.loads(registry.read_text(encoding="utf-8"))
        if not isinstance(document, dict) or not isinstance(document.get("plugins"), list):
            raise ValueError(f"{registry} is not a plugin registry; nothing was changed")
    link = home / "plugins" / PLUGIN_ID
    if link.is_symlink() and link.resolve() != HERE:
        link.unlink()  # our own link, left behind by a moved checkout
    elif link.exists() and link.resolve() != HERE:
        raise ValueError(f"{link} already exists and was not made by this installer; nothing was changed")
    link.parent.mkdir(parents=True, exist_ok=True)
    if not link.exists():
        link.symlink_to(HERE, target_is_directory=True)
    row = {"id": PLUGIN_ID, "repo": "local", "ref": "local"}
    rows = document["plugins"]
    index = next((i for i, item in enumerate(rows) if isinstance(item, dict) and item.get("id") == PLUGIN_ID), None)
    if index is None:
        rows.append(row)
    else:
        rows[index] = row
    handle, temporary = tempfile.mkstemp(dir=home, prefix=".plugins.", suffix=".tmp")
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        json.dump(document, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    os.replace(temporary, registry)
    return f"registered {PLUGIN_ID} in {registry}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--home", type=Path,
                        default=Path(os.environ.get("IMG2_HOME") or Path.home() / ".img2"))
    try:
        print(install(parser.parse_args().home.expanduser()))
    except (OSError, ValueError) as error:
        print(f"install error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
