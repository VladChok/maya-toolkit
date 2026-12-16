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
assert sha('ArenaKit.ma')==v['sha256'] and sha('ArenaKit.fbx')==v['fbx_sha256']
a=load('proof/audit.json')
assert not any(a[k] for k in ['degenerate','folded','identical_triangles','disconnected_clusters','nonmanifold_or_boundary_edges'])
assert a['disk_height_m']==[-.019,0] and a['disk_samples']==405310
plan=load('layout.json')
lib=load('library.json')
scene=replay(lib,plan)
assert len(scene['groups'])==398 and len(lib)==134
assert sum(len(f)-2 for g in scene['groups'].values() for b in g for f in b['f'])==120576
for n in ['Bay0','Bay1']:assert sum(e['module']==n for e in plan['items'])==8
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
assert len(doc['meshes'])==48 and len(doc['materials'])==2 and len(buf)==doc['buffers'][0]['byteLength']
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
assert (nt,ni)==(106006,533)
report=load('loader.json')['P03.1']
assert report['instances']==report['tinted']==30 and report['triangles']==nt and report['placements']==ni
assert all(report[k]['same_pixels'] for k in ('Game43','Hero','Game43_repeat'))
for r in load('webgl.json'):
    assert not r['software'] and r['shadow'] and r['canvas']==[1280,720]
    for name,expected in [('P03',116456),('P03.1',nt)]:
        m=r['variants'][name]
        assert m['triangles']==expected and m['camera']=='Hero' and m['gpu_ms']['n']==90
print('PASS: hashes, independent replacement, layout, Maya, grass, GLB, viewer and loader')
