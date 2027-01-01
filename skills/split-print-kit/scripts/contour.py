"""Directional relief for two independent, assembled solids. All units are mm."""
import numpy as np
import manifold3d as md
from printkit import M, check, solid, unit, joint, frame


def _min3(z):
    padded = np.pad(z, 1, mode='edge')
    return np.minimum.reduce([padded[i:i+len(z), j:j+len(z)]
                              for i in range(3) for j in range(3)])


def _tool(kept, reach, pitch, pad, relief, face):
    # In this frame the protected part pulls away along +Z. Each column
    # starts at first contact, so no protected overhang can lock the joint.
    half = int(np.ceil(reach / pitch))
    check(half <= 300, 'Grid too large. Reduce the local reach or increase pitch.')
    t = np.linspace(-reach, reach, 2*half+1)
    spacing = reach / half
    n = len(t)
    lo = kept.bounding_box()[2] - 1
    z = np.full((n,n), reach, dtype=float)
    for i, x in enumerate(t):
        for j, y in enumerate(t):
            hits = kept.ray_cast((x,y,lo), (x,y,reach))
            if hits:
                z[i,j] = hits[0].position[2]
    # Include sharp corners that fell between sample rays.
    v = kept.to_mesh64().vert_properties[:, :3]
    ij = np.rint(v[:,:2]/spacing).astype(int) + half
    inside = ((ij >= 0) & (ij < n)).all(axis=1)
    np.minimum.at(z, tuple(ij[inside].T), v[inside,2])
    z = _min3(z) - relief
    for _ in range(5):
        z = np.minimum(z, _min3(z) + 2*spacing)
    x,y = np.meshgrid(t,t,indexing='ij')
    z = np.maximum(z, -reach)
    z[np.hypot(x,y) < pad + 1.5*spacing] = -face

    # Close the height field with vertical walls and a flat roof.
    idx = np.arange(n*n).reshape(n,n)
    a = idx[:-1,:-1].ravel()
    ring = np.r_[idx[:-1,0],idx[-1,:-1],idx[:0:-1,-1],idx[0,:0:-1]]
    nxt = np.roll(ring,-1)
    top = n*n + np.arange(len(ring))
    end = np.roll(top,-1)
    faces = np.vstack([np.column_stack(tri) for tri in (
        (a,a+1,a+n), (a+n,a+1,a+n+1), (ring,nxt,top),
        (top,nxt,end), (top,end,np.full(len(ring),n*n+len(ring))))])
    base = np.column_stack([x.ravel(),y.ravel(),z.ravel()])
    rim = base[ring].copy()
    rim[:,2] = reach + spacing
    verts = np.vstack([base,rim,[0,0,reach+spacing]])
    cutter = M(md.Mesh64(verts,faces.astype(np.uint64)))
    return solid(cutter,'directional relief').simplify(min(.01, spacing/10))


def check_source(result, source, allowed, label, preserve=False):
    """Check in assembly space before STL rounding. Exempt only declared fittings."""
    def measure(a,b):
        delta = a
        for zone in allowed:
            delta = delta - zone
        delta = delta - b
        check(delta.status() == md.Error.NoError, f'{label} source comparison failed')
        return abs(delta.volume())
    extra = measure(result,source)
    check(extra < 1e-5, f'{label} has {extra:.6g} mm3 outside its source and fittings')
    if preserve:
        missing = measure(source,result)
        check(missing < 1e-5, f'{label} lost {missing:.6g} mm3 outside its fitting')
    return extra


def mate(male, female, center, axis, size, *, keep, pad, reach, support,
         gap=.24, wall=1., seam=.13, extra=.46, pitch=.22, relief=.23):
    """Return male and female solids in input order. The protected side can be either."""
    center = np.asarray(center,dtype=float)
    check(keep in ('male','female'), 'Specify the part to preserve')
    w,h,d = size
    check(np.isfinite([*center,*size,gap,wall,seam,extra,pitch,relief,pad,reach,support]).all()
          and min(w,h,d,wall,seam,extra,gap,relief,pitch)>0, 'Invalid dimensions')
    check(seam/2 < support < reach and pad+6*pitch < reach and d+extra+wall < reach,
          'Set reach beyond the collar, seat and socket, with room for the relief')
    check(pad > np.hypot(w/2+gap+wall,h/2+gap+wall),
          'Fitting radius too small for socket and wall')
    n = unit(axis)
    orient = frame(n if keep=='female' else -n)
    kept, other = (female,male) if keep=='female' else (male,female)
    local = np.column_stack((orient.T,-orient.T@center))
    world = np.column_stack((orient,center))
    def post(start,stop,radius):
        return M.cylinder(stop-start,radius,radius,80).translate((0,0,start))
    edge = pad + 4*pitch
    face = seam/2
    seat = post(-reach,face,edge)
    positive = post(face,support,pad)
    negative = post(-support,-face,pad)
    # Keep the original outside surfaces in world space, avoiding a round trip.
    a = solid((kept-seat.transform(world))+positive.transform(world),'protected seat')
    cut = _tool(a.transform(local),reach,pitch,pad,relief,face)
    b = solid((other+negative.transform(world))-cut.transform(world),'relieved seat')
    pair = (b,a) if keep=='female' else (a,b)
    outputs = joint(*pair,center,n,size,gap,wall,seam,extra)
    zone = post(-reach, max(support,d+extra)+.01, edge).transform(world)
    for label,part,src in zip(('male','female'), outputs,(male,female)):
        check_source(part, src, [zone], label, preserve=(label==keep))
    check((outputs[0]^outputs[1]).volume()<1e-6, 'Collision outside relief. Review contact and axis.')
    return outputs
