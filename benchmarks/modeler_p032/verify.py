"""Offline acceptance of the delivery, independent of Maya and the authoring cache."""
from pathlib import Path
import hashlib,struct,json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from layout import replay
D=Path(sys.argv[1])
load=lambda f:json.loads((D/f).read_bytes())
sha=lambda f:hashlib.sha256((D/f).read_bytes()).hexdigest()
for line in (D/'SHA256SUMS.txt').read_text().splitlines():
    h,f=line.split('  ',1)
    assert sha(f)==h,f
v=load('proof/verified.json')
assert sha('ArenaFront.ma')==v['sha256'] and sha('ArenaFront.fbx')==v['fbx_sha256']
a=load('proof/audit.json')
assert not any(a[k] for k in ['degenerate','folded','identical_triangles','disconnected_clusters','nonmanifold_or_boundary_edges'])
assert a['disk_height_m']==[-.019,0] and a['disk_samples']==405310
plan=load('layout.json')
lib=load('library.json')
scene=replay(lib,plan)
assert len(scene['groups'])==503 and len(lib)==165
assert sum(len(f)-2 for g in scene['groups'].values() for b in g for f in b['f'])==132796
for n in ['Bay0','Bay1']:assert sum(e['module']==n for e in plan['items'])==(7 if n=='Bay0' else 8)
assert len({e['module'] for e in plan['items'] if e['key'].startswith('Arcades/Masonry_')})==16
# Replace a single hanging module. All other placements including the other facade must survive.
item=next(e for e in plan['items'] if e['key'].startswith('WestBreak/') and e['module'].startswith('Pendant'))
item['module']='Pendant'+str((int(item['module'][-1])+1)%3)
other=replay(lib,plan)
assert [k for k in scene['groups'] if scene['groups'][k]!=other['groups'][k]]==[item['key']]
points=load('coordinates.json')
assert len(points)==3000 and points==load('grass.json')['points']
for x,z,yaw,h,t,b,kind in points:
    r=np.hypot(x,z)
    assert 9.4199<=15*r<=12.7001 and abs(x)>=.29999*r and 0<h<.04 and abs(t)<=.5 and abs(b)<=.12 and kind in (0,1)
blob=(D/'Arena.glb').read_bytes()
magic,ver,total,size,tag=struct.unpack_from('<4sIII4s',blob)
assert (magic,ver,total,tag)==(b'glTF',2,len(blob),b'JSON')
doc=json.loads(blob[20:20+size]);buf=blob[28+size:]
assert len(doc['meshes'])==57 and len(doc['materials'])==3 and len(buf)==doc['buffers'][0]['byteLength']
def array(idx):
    a=doc['accessors'][idx];vw=doc['bufferViews'][a['bufferView']]
    return np.frombuffer(buf,dtype={5126:'<f4',5123:'<u2',5121:'u1',5125:'<u4'}[a['componentType']],offset=vw['byteOffset'],count=a['count']*{'SCALAR':1,'VEC3':3,'VEC4':4,'VEC2':2}[a['type']]).reshape(a['count'],-1)
nt=ni=0
for node in doc['nodes']:
    p=doc['meshes'][node['mesh']]['primitives'][0];pos=array(p['attributes']['POSITION']);idx=array(p['indices'])
    assert idx.max()<len(pos) and len(idx)%3==0
    n=1
    if 'extensions' in node:
        attrs=node['extensions']['EXT_mesh_gpu_instancing']['attributes']
        t,q,s,k=[array(attrs[v]) for v in ['TRANSLATION','ROTATION','SCALE','_COLOR_0']]
        n=len(t)
        assert n==len(q)==len(s)==len(k) and np.all(s>0) and np.allclose((q*q).sum(1),1)
        for origin,quat,scale in zip(t,q,s):
            from layout import rot
            xyz=(pos*scale)@rot(2*np.arctan2(quat[1],quat[3])).T+origin
            assert abs(xyz).max()<16,node['name']
            if p['material']==1:assert xyz[:,1].min()>-9 and xyz[:,1].max()<1.8
    nt+=n*len(idx)//3;ni+=n
assert (nt,ni)==(118338,615)
report=load('loader.json')['P03.2']
assert report['instances']==report['tinted']==38 and report['triangles']==nt and report['placements']==ni
assert all(report[k]['same_pixels'] for k in ('Game43','Hero','Game43_repeat'))
for r in load('webgl.json'):
    assert not r['software'] and r['shadow'] and r['canvas']==[1280,720]
    for name,expected in [('P03.1',106006),('P03.2',nt),('Poly',132796),('Split',nt)]:
        m=r['variants'][name]
        assert m['triangles']==expected and m['camera']=='Hero' and m['gpu_ms']['n']==90
print('PASS: hashes, independent replacement, layout, Maya, grass, GLB, viewer and loader')
for view in load('loader.json').values():
    assert len(view['frames'])==30
    assert all(row[m]['diff_pixels']==0 for m in ['p031','p032'] for row in view['frames'])
assert v['painted_meshes']==21
tiles={}
for k,parts in scene['groups'].items():
    for b in parts:
        if 'uv' not in b:continue
        assert len(b['tint'])==len(b['v']) and len(b['uv'])==len(b['f'])
        for face,uv in zip(b['f'],b['uv']):
            assert len(face)==len(uv)
            q=np.array(uv)
            assert np.all((q>0)&(q<1)) and np.all(np.floor(4*q)==np.floor(4*q[0]))
            u,w=q.T
            assert abs(u@np.roll(w,1)-w@np.roll(u,1))>1e-10,k
            cell=int(4*u[0])+4*int(4*w[0])
            tiles[cell]=tiles.get(cell,0)+1
assert all(tiles[j]==1 for j in range(4))
assert sha('Modules.ma')==load('proof/kit02-verified.json')['sha256']
assert all((r['variants']['P03.2']['triangles']==r['variants']['Split']['triangles']) for r in load('webgl.json'))
print('PASS: game camera, module UV placement, tiles',tiles)

for frame in load('adaptive.json')['frames']:
    assert frame['p032']['diff_pixels']==0
    assert frame['motion']['moving']==frame['motion']['returned']==frame['p031']['after']
assert load('proof/replay.json')['grass_same']
assert load('proof/replay.json')['snapshot']==load('proof/replay.json')['replay']
