"""Verify the original Modeler Lab files and sample the front of this exact throne.
No Maya import or scene execution. Triangle fans are estimates, not a collision oracle.
"""
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[3]
SOURCE = BASE/'vi-modeler-p03-tron-20261213/artifacts'
VIEWS = BASE/'vi-modeler-p03-views-20261213/artifacts'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect():
    scene = SOURCE/'Tron_baseline.ma'
    ref = json.loads((VIEWS/'baseline.json').read_bytes())
    if sha(scene) != 'b7acdd197d3cc9c776e68214f2690c847411a48ef0b76d04d8d10755967f01b6' or not (
        sha(SOURCE/'Tron.fbx') == ref['source_sha256'] == 'ecd86cbbfe1f7a56f5fa85ac3a7265a78f76493ea5cad6960b3bb4dab91c7986'):
        raise ValueError('SOURCE_DRIFT')
    text = scene.read_bytes().decode('utf8', errors='replace')

    def triples(field, cast):
        triples = []
        for block in re.findall(r'setAttr "\.'+field+r'\[\d+:\d+\]"\s+([^;]+);', text):
            values = list(map(cast, block.split()))
            triples.extend(values[i:i+3] for i in range(0,len(values),3))
        return triples

    vertices = triples('vt',float)
    edges = triples('ed',int)
    faces = []
    for row in re.findall(r'^\s*f (\d+ [\d -]+)',text,re.M):
        n,*ids = map(int,row.split())
        if len(ids)!=n:
            raise ValueError('FACE')
        faces.append([edges[i][0] if i>=0 else edges[-i-1][1] for i in ids])
    if (len(vertices),len(edges),len(faces),sum(len(f)-2 for f in faces))!=(1286,2979,1697,2564):
        raise ValueError('TOPOLOGY')
    triangles = [(fi, face[0],face[i],face[i+1]) for fi,face in enumerate(faces) for i in range(1,len(face)-1)]

    def front(x,y):
        hits = []
        for fi,i,j,k in triangles:
            a,b,c = vertices[i],vertices[j],vertices[k]
            ux,uy,uz = (v-w for v,w in zip(b,a))
            vx,vy,vz = (v-w for v,w in zip(c,a))
            det = ux*vy-uy*vx
            if abs(det)<1e-9:
                continue
            s = ((x-a[0])*vy-(y-a[1])*vx)/det
            t = ((y-a[1])*ux-(x-a[0])*uy)/det
            if min(s,t,1-s-t)>=-1e-8:
                hits.append((a[2]+s*uz+t*vz,fi))
        if not hits:
            raise ValueError(('NO_SURFACE',x,y))
        z,fi = max(hits)
        return dict(x=x,y=y,z=round(z,4),face=fi)

    samples = [front(x,y) for y in range(50,71,2) for x in range(-6,7,2)]
    images = [VIEWS/(name+suffix+'.png') for name in ref['views'] for suffix in ('','_mask','_wire')]
    files = [scene,SOURCE/'Tron.fbx',VIEWS/'baseline.json',*images]
    return dict(source_sha256={f.name:sha(f) for f in files},views=ref['views'],
                bounds=ref['bounds'],vertices=len(vertices),edges=len(edges),polygons=len(faces),
                triangles=len(triangles),direction='from +Z along -Z, cm',surface_samples=samples)


if __name__=='__main__':
    data = collect()
    if data != json.loads((HERE/'throne.json').read_bytes()):
        raise ValueError('ASSET_OR_REFERENCE_DRIFT')
    print('PASS',len(data['source_sha256']),'files,',len(data['surface_samples']),'surface samples')
