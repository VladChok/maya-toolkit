"""Signed clearance along the front viewing axis, in cm, with a witness point.
At the intersection of two projected triangles the depth difference is affine.
Extrema occur at projected vertices or edge crossings. Include collapsed
edges and vertical faces, which a raster cannot see. No geometry is changed.
"""
from .plan import require

EPS=1e-10


def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def at(p,tri):
    a,b,c=tri
    area=cross(a,b,c)
    if abs(area)>EPS:
        weights=(cross(p,b,c)/area,cross(p,c,a)/area,cross(p,a,b)/area)
        if min(weights)>=-EPS:
            yield sum(w*q[2] for w,q in zip(weights,tri))
        return
    # In projection the triangle is a segment or point. Its extrema lie on edges.
    for i,b in enumerate(tri):
        a=tri[i-1]
        axis=int(abs(b[1]-a[1])>abs(b[0]-a[0]))
        length=b[axis]-a[axis]
        if abs(length)<=EPS:
            if max(abs(p[j]-a[j]) for j in (0,1))<=EPS:
                yield a[2]
                yield b[2]
        elif abs(cross(a,b,p))<=EPS:
            t=(p[axis]-a[axis])/length
            if -EPS<=t<=1+EPS:
                yield a[2]+t*(b[2]-a[2])


def gaps(source,crest):
    for p in crest:
        for z in at(p,source):
            yield (p[2]-z,p[0],p[1])
    for q in source:
        for z in at(q,crest):
            yield (z-q[2],q[0],q[1])
    for i,b in enumerate(source):
        a=source[i-1]
        for j,d in enumerate(crest):
            c=crest[j-1]
            den=cross(a,b,d)-cross(a,b,c)
            if abs(den)<=EPS:
                continue  # collinear edges were covered by endpoint tests
            t=cross(a,c,d)/den
            u=cross(a,c,b)/den
            if -EPS<=t<=1+EPS and -EPS<=u<=1+EPS:
                yield (c[2]+u*(d[2]-c[2])-a[2]-t*(b[2]-a[2]),
                       a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]))


def indexed(mesh):
    for i,face in enumerate(mesh['triangles']):
        require(len(face)==3,'TRIANGLE')
        tri=[mesh['vertices'][j] for j in face]
        x,y,_=zip(*tri)
        yield i,tri,(min(x),max(x),min(y),max(y))


def measure(source,crest):
    best=None
    triangles=list(indexed(source))
    for j,relief,(x0,x1,y0,y1) in indexed(crest):
        for i,back,(l,r,b,t) in triangles:
            if x1<l or r<x0 or y1<b or t<y0:
                continue
            for gap,x,y in gaps(back,relief):
                row=(gap,x,y,i,j)
                if best is None or row<best:
                    best=row
    require(best is not None,'NO_BACKING')
    return dict(min_gap_cm=best[0],xy_cm=list(best[1:3]),source_triangle=best[3],crest_triangle=best[4])


def projected(mesh):
    # The agreed format has planar convex polygons. Check again on Maya's own triangles.
    return dict(vertices=mesh['vertices'],triangles=[
        [f[0],f[i],f[i+1]] for f in mesh['faces'] for i in range(1,len(f)-1)])
