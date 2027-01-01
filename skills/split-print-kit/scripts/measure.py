"""Print-readiness numbers for an exported kit: smallest footprint, thin walls, volume and centre of mass.

Thickness is sampled along the inward normal, so sharp edges read as thin. Use it to find spots to look at, not as a pass mark.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import trimesh as tr
from printkit import check, load


def footprints(points):
    """XY box for every whole-degree turn about Z: rows of long side, short side, degrees."""
    rows = []
    for deg in range(180):
        a = np.radians(deg)
        side = np.ptp(points @ np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]), axis=0)
        rows.append((float(side.max()), float(side.min()), deg))
    return rows


def measure(path, samples=2500):
    solid = load(path)
    mesh = tr.load_mesh(str(path), process=True)
    points, faces = tr.sample.sample_surface(mesh, samples, seed=1)
    normals, far = mesh.face_normals[faces], float(np.linalg.norm(mesh.extents)) + 1
    wall = []
    for p, n in zip(points, normals):
        hit = solid.ray_cast(tuple(p - n*.002), tuple(p - n*far))
        if hit:
            wall.append(float(np.linalg.norm(np.asarray(hit[0].position) - p)))
    check(wall, f'No wall samples in {path}')
    return dict(size=mesh.extents.tolist(), turns=footprints(mesh.convex_hull.vertices[:, :2]),
                wall=np.array(wall), volume=float(mesh.volume), center=mesh.center_mass)


def place(row, bed):
    """Smallest-area turn that fits the bed, or the smallest-area turn overall. Returns (turn, fits)."""
    good = [t for t in row['turns'] if not bed or (t[0] <= max(bed[:2]) and t[1] <= min(bed[:2]) and row['size'][2] <= bed[2])]
    return min(good or row['turns'], key=lambda t: t[0]*t[1]), bool(good)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('folder', type=Path)
    p.add_argument('--bed', type=float, nargs=3, metavar=('X', 'Y', 'Z'), help='Usable printer volume in mm')
    p.add_argument('--thin', type=float, default=.8, help='Report the share of samples below this wall in mm')
    p.add_argument('--samples', type=int, default=2500)
    a = p.parse_args()
    check(a.thin > 0 and a.samples > 0 and (not a.bed or min(a.bed) > 0), 'Sizes must be positive')
    parts = json.loads((a.folder/'parts.json').read_text())['parts']
    check(parts, 'No parts')
    total, moment, big = 0., np.zeros(3), []
    for part in parts:
        r = measure(a.folder/'STL'/(part['name']+'.stl'), a.samples)
        (long, short, deg), ok = place(r, a.bed)
        if not ok:
            big.append(part['name'])
        total += r['volume']
        moment += r['volume']*(r['center']+part['origin'])
        print(f"{part['name']}: {long:.1f} x {short:.1f} x {r['size'][2]:.1f} mm at {deg} deg, "
              f"{r['volume']/1000:.1f} cm3, wall < {a.thin:g} mm {np.mean(r['wall'] < a.thin):.1%}, "
              f"1st percentile {np.percentile(r['wall'], 1):.2f} mm{'' if ok else '  TOO BIG upright'}")
    print(f"Total {total/1000:.1f} cm3, centre of mass {np.round(moment/total, 1).tolist()} (solid parts, one density)")
    if big:
        raise SystemExit(f"{len(big)} part(s) do not fit upright: {', '.join(big)}. Try another orientation or cut.")


if __name__ == '__main__':
    main()
