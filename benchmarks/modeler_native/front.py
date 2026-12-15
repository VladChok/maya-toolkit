"""Common compact input for both tools. All contour and ridge points come from the artist.
Triangulate in XY. Project onto evaluated +Z depth, preserving requested relief heights.
"""
from math import dist,hypot,isfinite
from modeler_lab.clearance import at,indexed,gaps
from modeler_lab.plan import require,TARGET


def inside(x,y,loop):
    parity=False
    for i,(u,v,_) in enumerate(loop):
        a,b,_=loop[i-1]
        if (v>y)!=(b>y) and x<(a-u)*(y-v)/(b-v)+u:
            parity=not parity
    return parity


def fit(source,relief):
    import scipy.spatial as spatial
    from numpy import asarray
    require(set(relief)=={'outline','interior','gap'},'RELIEF_FIELDS')
    contour,control,gap=relief['outline'],relief['interior'],relief['gap']
    require(3<=len(contour)<=40 and len(control)<=24 and .02<=gap<=.09,'BOUNDS')
    require(all(len(p)==3 and all(type(n) in (float,int) and isfinite(n) for n in p)
                and -6<=p[0]<=6 and 50<=p[1]<=70 and .5<=p[2]<=1.8 for p in contour+control),'XYZ')
    require(all(inside(x,y,contour) for x,y,_ in control),'INTERIOR')
    pts=list(contour+control)
    require(all(dist(p[:2],q[:2])>.04 for i,p in enumerate(pts) for q in pts[:i]),'DUPLICATE')
    boundary=list(range(len(contour)))
    area=sum(contour[i-1][0]*p[1]-p[0]*contour[i-1][1] for i,p in enumerate(contour))
    if area<0:
        boundary.reverse()
    patch=[t for i,t,(a,b,c,d) in indexed(source) if a<=6 and b>=-6 and c<=70 and d>=50]
    def depth(p):
        return max(z for tri in patch for z in at(p,tri))
    def midpoint(a,b):
        return [(s+t)*.5 for s,t in zip(pts[a],pts[b])]
    # Bisect any absent boundary edge until no triangle crosses the artist's outline.
    heights=[depth(p) for p in pts]
    for _ in range(100):
        require(len(pts)<=97,'TRIANGLE_LIMIT')
        simplices=spatial.Delaunay(asarray(pts)[:,:2]).simplices.tolist()
        edges={tuple(sorted((tri[i-1],k))) for tri in simplices for i,k in enumerate(tri)}
        missing=next((i for i,b in enumerate(boundary) if tuple(sorted((boundary[i-1],b))) not in edges),None)
        if missing is not None:
            p=midpoint(boundary[missing-1],boundary[missing])
            boundary.insert(missing,len(pts))
        else:
            # Delaunay faces are counterclockwise. Flood from the interior
            # (left) side of the directed perimeter, never across its edges.
            directed={(t[i-1],b):j for j,t in enumerate(simplices) for i,b in enumerate(t)}
            border={(boundary[i-1],b) for i,b in enumerate(boundary)}
            require(border<=directed.keys(),'ORIENTATION')
            todo=[directed[edge] for edge in sorted(border)]
            seen=set()
            while todo:
                j=todo.pop()
                if j in seen:
                    continue
                seen.add(j)
                t=simplices[j]
                for i,b in enumerate(t):
                    a=t[i-1]
                    if (a,b) not in border:
                        require((b,a) in directed,'BOUNDARY')
                        todo.append(directed[b,a])
            faces=[simplices[j] for j in sorted(seen)]
            require(len(faces)==2*len(pts)-len(boundary)-2,'NON_SIMPLE')
            # Split long edges across folds. Stop within the triangle budget.
            def deviation(e):
                a,b=e
                p=midpoint(a,b)
                return abs(depth(p)-(heights[a]+heights[b])*.5)
            sides=sorted({tuple(sorted((f[i-1],v))) for f in faces for i,v in enumerate(f)})
            errors=[(deviation(e),e) for e in sides]
            err,(a,b)=max(errors)
            # Split the longest edge of an incident triangle to avoid sliver cascades.
            neighborhood={tuple(sorted((f[i-1],v))) for f in faces if a in f and b in f for i,v in enumerate(f)}
            a,b=max(sorted(neighborhood),key=lambda e:dist(pts[e[0]][:2],pts[e[1]][:2]))
            if err<.025 or len(pts)>=90:
                break
            p=midpoint(a,b)
            index=next((i for i,v in enumerate(boundary) if {boundary[i-1],v}=={a,b}),None)
            if index is not None:
                boundary.insert(index,len(pts))
        require(min(dist(p[:2],q[:2]) for q in pts)>.004,'TINY_SPLIT')
        pts.append(p)
        heights.append(depth(p))
    else:
        raise ValueError('OUTLINE')
    n=len(pts)
    back=[[x,y,h+gap] for (x,y,_),h in zip(pts,heights)]
    # Local conservative clearance correction on the hidden support only.
    lift=[0.]*n
    for f in faces:
        support=[back[i] for i in f]
        low=min(g[0] for t in patch for g in gaps(t,support))
        for i in f:
            lift[i]=max(lift[i],.005-low)
    for i,p in enumerate(back):
        p[2]+=lift[i]
    front=[[x,y,h+dz] for (x,y,dz),h in zip(pts,heights)]
    require(all(f[2]-b[2]>.025 for f,b in zip(front,back)),'SUPPORT')
    verts=front+back
    polys=faces+[[n+k for k in reversed(f)] for f in faces]
    tex=[[.25+x*.038,.39+(y-60)*.037] for x,y,_ in pts]+[[.75-x*.038,.39+(y-60)*.037] for x,y,_ in pts]
    ids=[f[:] for f in polys]
    lengths=[dist(pts[boundary[i-1]][:2],pts[v][:2]) for i,v in enumerate(boundary)]
    s=0.
    for i,b in enumerate(boundary):
        a=boundary[i-1]
        polys.append([b,a,a+n,b+n])
        u=.01+.98*s/sum(lengths)
        s+=lengths[i]
        v=.01+.98*s/sum(lengths)
        # Each side has its own four UV ids. Positive orientation, spaced gutters.
        margin=(v-u)*.02
        ids.append(list(range(len(tex),len(tex)+4)))
        tex.extend([[u+margin,.79],[v-margin,.79],[v-margin,.98],[u+margin,.98]])
    normals=[]
    for f in polys:
        a,b,c=[verts[i] for i in f[:3]]
        x,y,z=[i-j for i,j in zip(b,a)]
        u,v,w=[i-j for i,j in zip(c,a)]
        normal=[y*w-z*v,z*u-x*w,x*v-y*u]
        normals.extend([[i/hypot(*normal) for i in normal]]*len(f))
    return dict(name=TARGET,vertices=verts,faces=polys,uvs=tex,uv_faces=ids,normals=normals)
