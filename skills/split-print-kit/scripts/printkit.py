"""Millimetre-space keyed splits. Use as a module for planned multi-part kits."""
import argparse
import json
from pathlib import Path
import manifold3d as md
import numpy as np
import trimesh as tr

M = md.Manifold

def check(ok, message):
    if not ok:
        raise ValueError(message)

def unit(v):
    a = np.asarray(v, dtype=float)
    check(a.shape == (3,) and np.isfinite(a).all() and np.linalg.norm(a) > 1e-10,
          f"Invalid axis {v}")
    return a / np.linalg.norm(a)

def solid(m, name):
    check(m.status() == md.Error.NoError and not m.is_empty() and m.volume() > 0
          and len(m.decompose()) == 1, f"{name} must be a single valid solid")
    return m

def load(path):
    mesh = tr.load_mesh(str(path), process=True)
    check(mesh.is_volume and mesh.is_watertight and mesh.body_count == 1
          and np.all(mesh.area_faces > 0), f"Invalid STL {path}")
    return solid(M(md.Mesh64(np.ascontiguousarray(mesh.vertices, dtype='d'),
                             np.ascontiguousarray(mesh.faces, dtype=np.uint64))), path)

def save(m, folder, name):
    solid(m, name)
    check(Path(name).name == name and name, "Use a simple part name")
    path = Path(folder) / (name + ".stl")
    check(not path.exists(), f"Already exists {path}")
    lo, hi = np.reshape(m.bounding_box(), (2, 3))
    origin = (lo + hi) / 2
    origin[2] = lo[2]
    data = m.translate(-origin).as_original().simplify(.002).to_mesh64()
    mesh = tr.Trimesh(vertices=data.vert_properties, faces=data.tri_verts, process=False)
    mesh = tr.Trimesh(vertices=mesh.vertices.astype('f'), faces=mesh.faces, process=True)
    mesh.update_faces(mesh.area_faces > 0)
    mesh.remove_unreferenced_vertices()
    mesh.export(path)
    actual = load(path)
    check(abs(actual.volume() - m.volume()) < max(.001, m.volume() * .001),
          f"Volume changed in {name}")
    return dict(name=name, origin=origin.tolist(), dimensions=(hi-lo).tolist(),
                volume_cm3=actual.volume()/1000, triangles=actual.num_tri())

def profile(w, h, gap=0):
    a, b = w/2, h/2
    cut = .34 * min(w, h)
    poly = md.CrossSection([np.array([[-a,-b],[a,-b],[a,b-cut],[a-cut,b],[-a,b]])])
    return poly.offset(gap, md.JoinType.Miter) if gap else poly

def pin(w, h, depth, anchor):
    q = profile(w, h)
    bevel = min(.45, depth*.135)
    stem = q.extrude(anchor + depth - bevel).translate([0,0,-anchor])
    nose = q.extrude(bevel, scale_top=(.86,.86)).translate([0,0,depth-bevel])
    return stem + nose

def frame(axis):
    n = unit(axis)
    x = unit(np.cross([0,1,0] if abs(n[1]) < .9 else [0,0,1], n))
    return np.column_stack([x, np.cross(n,x), n])

def fit(piece, center, axis):
    return piece.transform(np.column_stack([frame(axis),center]))

def joint(a, b, center, axis, size, gap=.24, wall=1., seam=.13, extra=.46):
    """Add a key across flat seats at +/- seam/2. Axis points from a into b."""
    w, h, depth = map(float, size)
    check(min(w,h,depth,gap,wall,extra)>0 and 0 <= seam < depth, 'Invalid fit dimensions')
    anchor = min(depth, max(1., wall))
    for body, sign, grow, length in [(a,-1,wall,anchor),(b,1,gap+wall,depth+extra+wall)]:
        start = seam/2 + .001
        check(length > start, 'Insufficient seat depth')
        offset = start if sign == 1 else -length
        probe = profile(w,h,grow).extrude(length-start).translate([0,0,offset])
        test = fit(probe, center, axis)
        check((test-body).volume() < 1e-6, 'Insufficient material at seat or socket. Move or reinforce it.')
    peg = fit(pin(w,h,depth,anchor), center, axis)
    cutter = profile(w,h,gap).extrude(depth+extra+1).translate([0,0,-1])
    return solid(a+peg,'male'), solid(b-fit(cutter,center,axis),'female')

def split(stock, center, axis, size, gap=.24, wall=1., seam=.13, extra=.46):
    n = unit(axis)
    dist = float(np.dot(n,center))
    a = solid(stock.trim_by_plane(-n,-dist+seam/2), 'negative cut')
    b = solid(stock.trim_by_plane(n,dist+seam/2), 'positive cut')
    return joint(a,b,center,n,size,gap,wall,seam,extra)

def coupons(out, size, gap, extra=.46):
    """One upward pin and three upward open sockets, mated by a half turn about X."""
    w,h,d = size
    check(min(w,h,d,extra)>0 and gap>.08, 'Invalid coupon sizes')
    gaps = [round(gap+s,5) for s in (-.08,0,.08)]
    pitch = max(15.,w+8+2*gap)
    length = max(18.,h+13+2*gap)
    height = d+extra+2
    handle = M.cube([pitch-1,length-4,3]).translate([-(pitch-1)/2, -(length-4)/2, 0])
    male = handle + pin(w,h,d,1).translate([0,0,3])
    strip = M.cube([3*pitch+3,length,height]).translate([-1.5*pitch-1.5,-length/2,0])
    for i,g in enumerate(gaps):
        x = (i-1)*pitch
        hole = profile(w,h,g).extrude(d+extra+1).mirror([0,1,0])
        strip -= hole.translate([x,1,2])
        for j in range(i+1):
            strip += M.cube([.85,2,.7]).translate([x+1.8*(j-i/2)-.425,-length/2+.4,height-.15])
    out = Path(out)
    out.mkdir(parents=True,exist_ok=False)
    records = [save(m,out,k) for m,k in [(male,'Test_Pin'),(strip,'Test_Sockets')]]
    m,b = [load(out/(r['name']+'.stl')).translate(r['origin']) for r in records]
    for i in range(3):
        placed = m.rotate([180,0,0]).translate([(i-1)*pitch,1,float(np.float32(height))+3])
        check((placed ^ b).volume() < 1e-6, f"Coupon {i+1} interferes")
    print('Gaps per wall in mm, by ridge count 1/2/3:', gaps)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_subparsers(dest='action', required=True)
    for action in ['mate','split','coupons']:
        sub = modes.add_parser(action)
        sub.add_argument('--size', type=float, nargs=3, required=True, metavar=('W','H','DEPTH'))
        sub.add_argument('--gap', type=float, default=.24)
        sub.add_argument('--extra', type=float, default=.46)
        sub.add_argument('--out', type=Path, required=True)
        if action == 'mate':
            sub.add_argument('male', type=Path)
            sub.add_argument('female', type=Path)
            sub.add_argument('--keep', required=True, choices=('male','female'))
            for key in ('pad','support','reach'):
                sub.add_argument('--'+key, type=float, required=True)
            sub.add_argument('--pitch', type=float, default=.22)
            sub.add_argument('--relief', type=float, default=.23)
        if action == 'split':
            sub.add_argument('file', type=Path)
        if action in ('mate','split'):
            sub.add_argument('--center', type=float, nargs=3, required=True)
            sub.add_argument('--axis', type=float, nargs=3, required=True)
            sub.add_argument('--wall', type=float, default=1.)
            sub.add_argument('--seam', type=float, default=.13)
    a = p.parse_args()
    if a.action == 'coupons':
        coupons(a.out,a.size,a.gap,a.extra)
        return
    n = unit(a.axis)
    details = {}
    if a.action == 'mate':
        from contour import mate
        details = {k:getattr(a,k) for k in ('keep','pad','reach','support','pitch','relief','wall')}
        pieces = mate(load(a.male),load(a.female),a.center,n,a.size,
                      gap=a.gap,seam=a.seam,extra=a.extra,**details)
    else:
        pieces = split(load(a.file),a.center,n,a.size,a.gap,a.wall,a.seam,a.extra)
    stl = a.out/'STL'
    a.out.mkdir(parents=True,exist_ok=False)
    stl.mkdir()
    names = ['01_Pin','02_Socket']
    rows = [save(m,stl,k) for m,k in zip(pieces,names)]
    w,h,d = a.size
    link = dict(male=names[0],female=names[1],axis=n.tolist(),center=a.center,w=w,h=h,depth=d)
    info = dict(parts=rows,joints=[link],steps=[names],gap=a.gap,seam=a.seam,extra=a.extra)
    info.update(method=a.action, **details)
    (a.out/'parts.json').write_text(json.dumps(info,indent=2))
    from audit import audit
    audit(a.out, increment=.5)

if __name__ == '__main__':
    main()
