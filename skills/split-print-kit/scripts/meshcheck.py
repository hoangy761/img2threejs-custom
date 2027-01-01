"""Detect intersections in the actual float32 print geometry."""
import numpy as np
from meshlib import mrmeshpy as mr, mrmeshnumpy as mn

def clashes(v,f):
    mesh=mn.meshFromFacesVerts(f,v)
    if mesh.topology.numValidFaces()!=len(f) or mesh.topology.findNumHoles():
        raise ValueError('Mesh import changed topology')
    hits=mr.findSelfCollidingTriangles(mr.MeshPart(mesh))
    return np.array([[int(pair.aFace),int(pair.bFace)] for pair in hits],dtype=int)

def resolve(a):
    # After STL rounding, move only the vertices of crossing facets a tiny
    # fraction towards their incident centroids. Keep the same face IDs.
    v=np.array(a.vertices,dtype='f')
    f=np.array(a.faces,dtype='i')
    start=v.copy()
    for j in range(12):
        hits=clashes(v,f)
        if not len(hits):
            a.vertices=v.astype('d')
            return float(np.linalg.norm(v-start,axis=1).max())
        ids=np.unique(f[hits.ravel()])
        centers=v[f].mean(axis=1)
        adj=np.array(a.vertex_faces[ids])
        delta=np.where(adj[:,:,None]>=0,centers[adj],0).sum(axis=1)/(adj>=0).sum(axis=1)[:,None]-v[ids]
        factor=np.minimum(min(.25,.0002*3**j),.004/np.maximum(1e-10,np.linalg.norm(delta,axis=1)))
        v[ids]+=delta*factor[:,None]
        if np.linalg.norm(v-start,axis=1).max()>.018:
            return None
    return None
