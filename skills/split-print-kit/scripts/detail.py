"""Carry face materials through Manifold booleans to a verified STL + paint map."""
import hashlib
import io
from pathlib import Path

import manifold3d as md
import numpy as np
import trimesh as tr
from printkit import M, check, solid
from meshcheck import clashes, resolve


class Surfaces:
    def __init__(self, cut_material):
        check(isinstance(cut_material, str) and cut_material, "Name the cut material")
        self.cut = cut_material
        self.tags = {}

    def tag(self, m, material):
        """Mark a single-material input before any booleans."""
        check(isinstance(material, str) and material, "Missing material")
        source = solid(m, material).as_original()
        self.tags[int(source.original_id())] = material
        return source

    def source(self, vertices, faces, materials):
        """One closed input in assembled mm, with a material name per triangle."""
        v = np.ascontiguousarray(vertices, dtype='d')
        f = np.ascontiguousarray(faces)
        labels = np.asarray(materials, dtype=str)
        check(v.ndim == 2 and v.shape[1] == 3 and np.isfinite(v).all(), "Invalid vertices")
        check(f.shape == (len(f), 3) and len(f) and f.dtype.kind in 'iu'
              and f.min() >= 0 and f.max() < len(v), "Invalid triangles")
        check(labels.shape == (len(f),) and (labels != '').all(), "Invalid material names")
        first = np.r_[0, np.flatnonzero(labels[1:] != labels[:-1]) + 1]
        ids = np.arange(len(first), dtype=np.uint32) + M.reserve_ids(len(first))
        runs = np.asarray(np.r_[first, len(f)] * 3, dtype=np.uint64)
        m = solid(M(md.Mesh64(v, f.astype(np.uint64), run_index=runs,
                             run_original_id=ids)), "source")
        self.tags.update(zip(map(int, ids), map(str, labels[first])))
        return m

    def save(self, m, folder, name, tolerance=.0001):
        """Export once, preserving the face order of the exact binary STL."""
        solid(m, name)
        check(name and Path(name).name == name and name != '..', "Invalid name")
        check(np.isfinite(tolerance) and tolerance >= 0, "Invalid tolerance in mm")
        stl = Path(folder)/'STL'/(name+'.stl')
        paint = Path(folder)/'Paint'/(name+'.paint.npz')
        check(not stl.exists() and not paint.exists(), f"Already exported {name}")
        lo, hi = np.reshape(m.bounding_box(), (2, 3))
        origin = (lo + hi) / 2
        origin[2] = lo[2]
        local = m.translate(-origin)
        mesh = (local.simplify(tolerance) if tolerance else local).to_mesh64()
        labels = [self.tags.get(int(i), self.cut) for i in mesh.run_original_id]
        counts = (np.diff(mesh.run_index) // 3).astype(int)
        check(any(int(i) in self.tags and n for i,n in zip(mesh.run_original_id,counts)),
              f"{name} lost source tags")
        palette, inv = np.unique(labels, return_inverse=True)
        idx = np.repeat(inv, counts).astype('i')
        a = tr.Trimesh(vertices=mesh.vert_properties[:, :3].astype('f'),
                       faces=mesh.tri_verts, process=False)
        a.merge_vertices()
        valid = a.area_faces > 0
        idx = idx[valid]
        a.update_faces(valid)
        a.remove_unreferenced_vertices()
        check(a.is_volume and a.body_count == 1, f"Repair disconnected or open shells in {name}")
        change = resolve(a)
        check(change is not None, f"Unresolved intersections in {name}")
        raw = tr.exchange.stl.export_stl(a)
        b = tr.load_mesh(io.BytesIO(raw), file_type='stl', process=True)
        check(b.is_volume and b.body_count == 1 and len(b.faces) == len(idx)
              and (b.area_faces > 0).all(), f"Invalid exported mesh {name}")
        check(abs(b.volume - m.volume()) < max(.001, m.volume() * .001), f"Volume changed in {name}")
        check(not len(clashes(np.array(b.vertices,dtype='f'), np.array(b.faces,dtype='i'))),
              f"Self-intersections in {name}")
        stl.parent.mkdir(parents=True, exist_ok=True)
        paint.parent.mkdir(parents=True, exist_ok=True)
        with stl.open('xb') as out:
            out.write(raw)
        with paint.open('xb') as out:
            np.savez_compressed(out, palette=palette, idx=idx, sha=hashlib.sha256(raw).hexdigest())
        return dict(name=name, origin=origin.tolist(), dimensions=b.extents.tolist(),
                    triangles=len(idx), volume_cm3=b.volume/1000, tolerance_mm=tolerance,
                    max_stl_adjustment_mm=change)
