"""Build an assembled Blender preview from binary STL + per-face paint maps."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np


def read_part(folder, paint, row):
    name = row['name']
    if not name or Path(name).name != name:
        raise ValueError("Invalid part name")
    raw = (folder/'STL'/(name+'.stl')).read_bytes()
    with np.load(paint/(name+'.paint.npz'), allow_pickle=False) as p:
        if p['sha'].item() != hashlib.sha256(raw).hexdigest():
            raise ValueError(f"Stale paint map for {name}")
        palette = list(map(str, p['palette']))
        idx = p['idx']
    count = int.from_bytes(raw[80:84], 'little')
    if (not count or len(raw) != 84+50*count or count != row.get('triangles', count)
            or idx.shape != (count,) or idx.dtype.kind not in 'iu'
            or idx.min() < 0 or idx.max() >= len(palette)):
        raise ValueError(f"Invalid binary STL or material indices for {name}")
    # Importers may reorder triangles. Read the original facet stream directly.
    st = np.frombuffer(raw, dtype=[('n','<3f4'),('v','<f4',(3,3)),('a','<u2')], offset=84)
    vs, inv = np.unique(st['v'].reshape(-1,3), axis=0, return_inverse=True)
    return vs, inv.reshape(-1,3), palette, idx.astype('i')


def setup(scene, bounds):
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = .001
    scene.unit_settings.length_unit = 'MILLIMETERS'
    scene.render.resolution_x = scene.render.resolution_y = 1600
    scene.render.resolution_percentage = 100
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 16
    scene.world = bpy.data.worlds.new('Studio')
    scene.world.color = (.4,.42,.45)
    lo, hi = np.min(bounds,axis=0), np.max(bounds,axis=0)
    center = Vector((hi+lo)/2)
    span = float(np.linalg.norm(hi-lo))
    def place(data, direction):
        obj = bpy.data.objects.new(data.name, data)
        scene.collection.objects.link(obj)
        obj.location = center + Vector(direction)*span
        obj.rotation_euler = (-Vector(direction)).to_track_quat('-Z','Y').to_euler()
        return obj
    camera = bpy.data.cameras.new('Assembly')
    camera.type = 'ORTHO'
    camera.ortho_scale = span*1.08
    camera.clip_end = max(1000, span*6)
    scene.camera = place(camera, (.85,-2,.45))
    for name, position, energy in [('Key',(-.7,-1,1.3),14),('Fill',(1,-.5,.5),6),('Rim',(.3,1,1),10)]:
        light = bpy.data.lights.new(name, 'AREA')
        light.energy = energy*span**2
        light.size = .65*span
        place(light, position)
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            sp = area.spaces.active
            sp.shading.color_type = 'MATERIAL'
            sp.overlay.show_overlays = False
            sp.shading.show_cavity = True
            sp.shading.cavity_type = 'BOTH'
            sp.clip_end = camera.clip_end
            sp.region_3d.view_rotation = scene.camera.rotation_euler.to_quaternion()
            sp.region_3d.view_distance = span*1.25
            sp.region_3d.view_location = center
            sp.region_3d.view_perspective = 'ORTHO'


def build(args):
    if not bpy.app.background or args.output.suffix != '.blend' or args.output.exists():
        raise ValueError("Use background Blender and a new .blend destination")
    rows = json.loads((args.kit/'parts.json').read_text())['parts']
    names = {r['name'] for r in rows}
    if not rows or len(names) != len(rows) or names != {p.stem for p in (args.kit/'STL').glob('*.stl')}:
        raise ValueError("STL inventory mismatch")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = 'Assembled'
    with bpy.data.libraries.load(str(args.source.resolve()), link=False) as (src, dst):
        dst.materials = list(src.materials)
    colors = {m.name:m for m in dst.materials if m}
    bounds, expected, used = [], {}, set()
    for row in rows:
        name = row['name']
        vs, faces, palette, idx = read_part(args.kit, args.paint or args.kit/'Paint', row)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vs.tolist(), [], faces.tolist())
        mesh.update()
        if mesh.validate():
            raise ValueError(f"Topology changed during import of {name}")
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        obj.location = row['origin']
        bounds.extend([vs.min(axis=0)+row['origin'], vs.max(axis=0)+row['origin']])
        for label in palette:
            if label not in colors:
                raise ValueError(f"Missing material {label} for {name}")
            mesh.materials.append(colors[label])
        mesh.polygons.foreach_set('material_index', idx)
        mesh.polygons.foreach_set('use_smooth', np.ones(len(idx), dtype=bool))
        mesh.set_sharp_from_angle(angle=.62)
        obj.color = colors[palette[np.bincount(idx).argmax()]].diffuse_color
        expected[name] = (palette, idx, row['origin'])
        used.update(palette[i] for i in np.unique(idx))
    setup(scene, bounds)
    if any(block.library for block in bpy.data.user_map()):
        raise ValueError("Localize linked shader dependencies before export")
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(args.output.resolve()), load_ui=False)
    parts = {o.name:o for o in bpy.context.scene.objects if o.type == 'MESH'}
    if set(parts) != names:
        raise ValueError("Unexpected geometry in saved scene")
    for name, (palette, idx, origin) in expected.items():
        obj = parts[name]
        actual = np.empty(len(obj.data.polygons), dtype='i')
        obj.data.polygons.foreach_get('material_index', actual)
        if (not np.array_equal(actual, idx) or not np.allclose(obj.location, origin)
                or [m.name for m in obj.data.materials] != palette):
            raise ValueError(f"Saved preview differs for {name}")
    print(f"PASS reopened {len(parts)} parts with {len(used)} used materials")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('kit', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--paint', type=Path)
    build(parser.parse_args(sys.argv[sys.argv.index('--')+1:]))
