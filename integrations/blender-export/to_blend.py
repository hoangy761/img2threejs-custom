"""Runs inside Blender: import a GLB, save a .blend, reopen it, and check it still holds the model."""
import json
import sys

import bpy
from mathutils import Vector

GLB, BLEND, REPORT = sys.argv[sys.argv.index("--") + 1:]


def meshes():
    return [item for item in bpy.context.scene.objects if item.type == "MESH"]


def bounds(objects):
    points = [item.matrix_world @ vertex.co for item in objects for vertex in item.data.vertices]
    return [[pick(point[axis] for point in points) for axis in range(3)] for pick in (min, max)]


with open(REPORT, encoding="utf-8") as handle:
    report = json.load(handle)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
for item in meshes():
    if item.data.materials and item.data.materials[0]:
        item.color = item.data.materials[0].diffuse_color
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)

# Everything below is measured on the saved file, not on the scene that produced it.
bpy.ops.wm.open_mainfile(filepath=BLEND)
bpy.context.view_layer.update()
found = meshes()
problems = []
if len(found) != report["meshObjects"]:
    problems.append(f"{len(found)} mesh objects instead of {report['meshObjects']}")
missing = sorted(set(report["objects"]) - {item.name for item in found})
if missing:
    problems.append("missing or renamed parts: " + ", ".join(missing[:10]))
if found:
    # glTF is Y-up and Blender is Z-up: (x, y, z) becomes (x, -z, y). Scale must be unchanged.
    low, high = report["boundsThreejs"]["min"], report["boundsThreejs"]["max"]
    expected = [[low[0], -high[2], low[1]], [high[0], -low[2], high[1]]]
    actual = bounds(found)
    size = max((Vector(expected[1]) - Vector(expected[0])).length, 1e-9)
    drift = max(abs(a - b) for pair in zip(actual, expected) for a, b in zip(*pair))
    if drift > size * 1e-3:
        problems.append(f"bounds {actual} do not match the expected {expected}")
    report["boundsBlender"] = {"min": actual[0], "max": actual[1]}
if problems:
    raise RuntimeError("the saved .blend does not match the model: " + "; ".join(problems))
report["blender"] = bpy.app.version_string
with open(REPORT, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2)
    handle.write("\n")
