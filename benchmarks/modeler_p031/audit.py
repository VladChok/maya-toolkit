"""Read-only checks on Maya triangle buffers and stable shell connectivity."""
import sys,json,itertools,collections
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
HOME=Path(__file__).resolve().parents[3]/'modeler-lab-p031'
def any_contact(A,B):
    """Triangle SAT incl. in-plane normals, tolerance 50 micrometres."""
    av=np.roll(A,1,axis=1)-A; bv=np.roll(B,1,axis=1)-B
    na=np.cross(av[:,0],av[:,1]);nb=np.cross(bv[:,0],bv[:,1])
    axes=np.concatenate((na[:,None],nb[:,None],np.cross(av[:,:,None],bv[:,None,:]).reshape(-1,9,3),np.cross(na[:,None],av),np.cross(nb[:,None],bv)),axis=1)
    l=np.linalg.norm(axes,axis=2)
    p=A@axes.transpose(0,2,1);q=B@axes.transpose(0,2,1)
    sep=(np.maximum(p.min(1)-q.max(1),q.min(1)-p.max(1))>l*.00005+1e-14)&(l>1e-14)
    return ~np.any(sep,axis=1)
def audit(folder):
    data=json.loads((folder/'readback.json').read_bytes())
    shells=json.loads((folder.parent/'source.json').read_bytes())['groups']
    labels=[];xyz=[];tris=[];ids=[];bad=[];open_edges=0;inverted=0;flat=0;dups=0
    for k,m in data['meshes'].items():
        p=np.array(m['points']); idx=np.array(m['tris']).reshape(-1,3)
        raw=np.vstack([s['v'] for s in shells[k]])
        assert np.max(abs(raw-p))<.00001,k
        t=p[idx];n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        ar=np.linalg.norm(n,axis=1)
        flat+=int((ar<1e-9).sum())
        faces=np.repeat(np.arange(len(m['ts'])),m['ts']);avg=np.zeros((len(m['ts']),3));np.add.at(avg,faces,n)
        inverted+=int(((n*avg[faces]).sum(1)<=0).sum())
        verts=np.repeat(np.arange(len(shells[k])),[len(s['v']) for s in shells[k]])
        si=verts[idx[:,0]]
        assert (verts[idx]==si[:,None]).all()
        vol=np.bincount(si,(n*t[:,0]).sum(1))
        assert min(vol)>0,k
        edges=collections.Counter((int(a),int(b)) for w in idx for a,b in zip(w,[w[1],w[2],w[0]]))
        open_edges+=sum(1 for e in edges if edges[e]!=1 or edges[e[::-1]]!=1)
        for i in range(len(shells[k])):
            labels.append(k+'#'+str(i))
        ids.append(si+len(labels)-len(shells[k]))
        xyz.append(p);tris.append(t)
    t=np.vstack(tris);ids=np.concatenate(ids);pts=np.vstack(xyz);mn=t.min(1);mx=t.max(1)
    # Spatial index split by triangle radius
    from scipy.spatial import cKDTree
    centers=(mn+mx)*.5
    r=(mx-mn).max(1)*.5
    bins=np.floor(np.log2(r+1.e-7))
    layers=[]
    for j in sorted(set(bins)):
        ix=np.flatnonzero(bins==j)
        layers.append((ix,r[ix].max(),cKDTree(centers[ix])))
    edges=set()
    for z,(ix,r0,tree) in enumerate(layers):
        for iy,r1,other in layers[z:]:
            pairs=tree.sparse_distance_matrix(other,r0+r1+.00006,p=np.inf,output_type='coo_matrix')
            u=ix[pairs.row];v=iy[pairs.col]
            ok=(ids[u]!=ids[v])&(u<v if ix is iy else True)
            u=u[ok];v=v[ok]
            for ax in (0,1,2):
                ok=(mn[u,ax]<=mx[v,ax]+.00005)&(mn[v,ax]<=mx[u,ax]+.00005)
                u=u[ok];v=v[ok]
            for q in range(0,len(u),12000):
                a=u[q:q+12000];b=v[q:q+12000]
                hit=any_contact(t[a],t[b])
                edges.update(zip(ids[a[hit]],ids[b[hit]]))
                dups+=int((abs(np.sort(t[a],axis=1)-np.sort(t[b],axis=1)).max(axis=(1,2))<1e-7).sum())
    graph=coo_matrix((np.ones(len(edges)),list(zip(*edges))),shape=(len(labels),len(labels)))
    count,parts=connected_components(graph,directed=False)
    clusters=collections.defaultdict(list)
    for label,j in zip(labels,parts):clusters[int(j)].append(label)
    large=max(clusters,key=lambda k:len(clusters[k]))
    free=[q for i,q in clusters.items() if i!=large]
    # vertical ray samples of the walkable disk; 2.5 cm spacing
    x=np.arange(-8.98,9,.025);grid=np.full((len(x),len(x)),-100.)
    for j in np.flatnonzero((mx[:,1]>-.10)&(mn[:,0]<9)&(mn[:,2]<9)&(mx[:,0]>-9)&(mx[:,2]>-9)):
        a,b,c=t[j];v=b-a;w=c-a
        det=v[0]*w[2]-v[2]*w[0]
        if abs(det)<1e-11:continue
        lo=np.searchsorted(x,mn[j]);hi=np.searchsorted(x,mx[j],'right')
        X=x[lo[0]:hi[0],None]-a[0];Z=x[None,lo[2]:hi[2]]-a[2]
        u=(X*w[2]-Z*w[0])/det;q=(Z*v[0]-X*v[2])/det
        h=grid[lo[0]:hi[0],lo[2]:hi[2]]
        np.maximum(h,a[1]+v[1]*u+w[1]*q,out=h,where=(u>=-1e-8)&(q>=-1e-8)&(u+q<=1.00000001))
    checks=grid[x[:,None]**2+x[None,:]**2<=8.98**2]
    out=dict(meshes=len(shells),shells=len(labels),tris=len(t),nonmanifold_or_boundary_edges=open_edges,degenerate=flat,folded=inverted,
      identical_triangles=dups,disconnected_clusters=count-1,disconnected=free,disk_samples=len(checks),disk_height_m=[float(checks.min()),float(checks.max())],
      bounds_m=[pts.min(0).tolist(),pts.max(0).tolist()])
    print({k:v for k,v in out.items() if k!='disconnected'})
    print(collections.Counter(q[0].split('/')[0] for q in free),[q[0] for q in free[:14]])
    (folder/'audit.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':audit(HOME/sys.argv[1]/sys.argv[2])
