"""Audit a kit after STL export using its world origins and assembly order."""
import argparse
import itertools
import json
from pathlib import Path
import numpy as np
from printkit import check, load, unit

def audit(folder, order=None, increment=2., hd=False):
    folder = Path(folder)
    data = json.loads((folder/'parts.json').read_text())
    steps = json.loads(Path(order).read_text()) if order else data.get('steps')
    check(steps and increment > 0, 'Provide ordered pairs and a positive step length')
    parts = {}
    for item in data['parts']:
        name = item['name']
        check(name and Path(name).name == name and name not in parts, f"Invalid part {name}")
        path = folder/'STL'/(name+'.stl')
        parts[name] = load(path).translate(item['origin'])
        if hd:
            import trimesh as tr
            from meshcheck import clashes
            mesh = tr.load_mesh(path, process=True)
            check(item.get('triangles',len(mesh.faces)) == len(mesh.faces), f"Face count changed in {name}")
            hits = clashes(np.array(mesh.vertices,dtype='f'), np.array(mesh.faces,dtype='i'))
            check(not len(hits), f"{name} has {len(hits)} self-intersections, first pairs {hits[:5]}")
    check(set(parts)=={p.stem for p in (folder/'STL').glob('*.stl')}, 'STL inventory mismatch')
    links = data['joints']
    for j in links:
        check(j['male'] in parts and j['female'] in parts and j['male']!=j['female'], 'Invalid link')
    boxes = {k:np.reshape(p.bounding_box(),(2,3)) for k,p in parts.items()}
    def report(hits, where):
        rows = sorted(hits.items(), key=lambda q:-q[1][1])
        check(not rows, f"{len(rows)} collision(s) {where}: " + '; '.join(
            f"{a} with {b}, {vol:.4g} mm3 at displacement {np.round(shift,3).tolist()} mm"
            for (a,b),(shift,vol) in rows))
    def clear(a,b,shift,hits):
        lo,hi = boxes[a]+shift
        u,v = boxes[b]
        if (hi<=u).any() or (v<=lo).any():
            return
        volume = (parts[a].translate(shift) ^ parts[b]).volume()
        if volume >= 1e-6:
            hits[a,b] = shift, volume
    hits = {}
    for a,b in itertools.combinations(parts,2):
        clear(a,b,np.zeros(3),hits)
    report(hits, 'in the assembled pose')
    groups = {k:{k} for k in parts}
    for i,(src,dst) in enumerate(steps,1):
        A,B = groups[src],groups[dst]
        check(A.isdisjoint(B),f"Repeated merge {src},{dst}")
        axes, approaches = [], []
        for j in links:
            if j['male'] in A and j['female'] in B:
                axes.append(-unit(j['axis']))
                sign = 1
            elif j['female'] in A and j['male'] in B:
                axes.append(unit(j['axis']))
                sign = -1
            else:
                continue
            if 'approach' in j:
                path = j['approach']
                length = float(path['axial_mm'])
                check(np.isfinite(length) and length > 0, f"Invalid axial travel at merge {i}")
                approaches.append((length, sign*unit(path['outward'])))
        check(axes and np.allclose(axes,axes[0],atol=1e-6),f"No common axis at merge {i}")
        # Reverse insertion. Optional side entry is specified for the male
        # part relative to the socket, after clearing the pin along its axis.
        n = axes[0]
        origin = np.zeros(3)
        hits = {}
        if approaches:
            length, outward = approaches[0]
            check(all(np.isclose(t,length) and np.allclose(v,outward) for t,v in approaches),
                  f"Incompatible approach paths at merge {i}")
            for d in np.unique(np.r_[.05,.2,.5,1.,np.arange(increment,length,increment),length]):
                if d <= length:
                    for a,b in itertools.product(A,B):
                        if (a,b) not in hits:
                            clear(a,b,d*n,hits)
            origin, n = length*n, outward
        def extent(k):
            return (boxes[k]*n).min(axis=0).sum(), (boxes[k]*n).max(axis=0).sum()
        for a,b in itertools.product(A,B):
            travel = extent(b)[1]-extent(a)[0]-np.dot(origin,n)
            for d in np.unique(np.r_[.05,.2,.5,1.,np.arange(increment,travel,increment)]):
                if d < travel and (a,b) not in hits:
                    clear(a,b,origin+d*n,hits)
        report(hits, f'while joining {src} to {dst} (step {i})')
        for key in A|B:
            groups[key] = A|B
    check(len(steps)==len(parts)-1 and all(len(g)==len(parts) for g in groups.values()),
          "Assembly incomplete")
    if hd:
        print(f"PASS {len(parts)} STL files without self-intersections")
    print(f"PASS {len(parts)} single solids, {len(links)} links, {len(steps)} sampled moves, step {increment} mm")

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--order', type=Path)
    p.add_argument('--step', type=float,default=2.)
    p.add_argument('--hd', action='store_true', help='Check float32 STL self-intersections with MeshLib')
    a = p.parse_args()
    audit(a.folder,a.order,a.step,a.hd)
