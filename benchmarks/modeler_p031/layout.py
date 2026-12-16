"""Reassemble the Maya input from two portable files. Coordinates are Y-up metres."""
from pathlib import Path
import argparse, json, math, copy
import numpy as np

def rot(y):
    c,s=math.cos(y),math.sin(y)
    return np.array([[c,0,s],[0,1,0],[-s,0,c]])

def shape(lib,item):
    out=copy.deepcopy(lib[item['module']])
    sc=item['scale']
    if len(sc)!=3 or 0 in sc:raise ValueError('scale')
    for i,b in enumerate(out):
        p=(np.array(b['v'])*sc)@rot(item['yaw']).T+item['t']
        if not np.isfinite(p).all():raise ValueError('coordinates')
        b['v']=p.tolist()
        if np.prod(sc)<0:b['f']=[f[::-1] for f in b['f']]
        if 'palette' in item:b['m']=item['palette'][i]
    return out

def replay(lib,layout):
    out={k:v for k,v in layout.items() if k!='items'}
    out['groups']={}
    for e in layout['items']:
        k=e['key']
        if k in out['groups']:raise ValueError('duplicate '+k)
        out['groups'][k]=shape(lib,e)
        if k in out['pivots']:out['pivots'][k]=e['t']
    return out

def decompose(source,lib,entries):
    layout={k:v for k,v in source.items() if k!='groups'}
    existing={e['key']:e for e in entries}
    layout['items']=[]
    worst=0.
    for k,parts in source['groups'].items():
        if k in existing:e=existing[k]
        else:
            name=k.replace('/','-')
            angle=0
            for prefix in ['Arcades/Bay','Supports/FlyingRib','Joinery/Saddle','Supports/Spur']:
                if k.startswith(prefix+'_'):
                    j=int(k.split('_')[-1])
                    angle=math.pi/8*(j+(.5 if 'FlyingRib' in k else 0))
                    name=prefix.split('/')[1]+str(j%2)
            local=copy.deepcopy(parts)
            for b in local:b['v']=(np.array(b['v'])@rot(angle)).tolist()
            if name in lib:
                ref=lib[name]
                if len(ref)!=len(local) or any(a['f']!=b['f'] or not np.allclose(a['v'],b['v'],rtol=0,atol=1e-7) for a,b in zip(local,ref)):
                    name=k.replace('/','-')
            lib.setdefault(name,local)
            e=dict(key=k,module=name,yaw=angle,t=[0,0,0],scale=[1,1,1])
            if [b['m'] for b in parts]!=[b['m'] for b in lib[name]]:e['palette']=[b['m'] for b in parts]
        regen=shape(lib,e)
        assert len(regen)==len(parts),k
        for b,q in zip(parts,regen):
            assert {n:v for n,v in b.items() if n!='v'}=={n:v for n,v in q.items() if n!='v'},k
            worst=max(worst,float(np.abs(np.array(b['v'])-q['v']).max()))
        layout['items'].append(e)
    assert worst<1e-7,worst
    print('library',len(lib),'placements',len(layout['items']),'worst (m)',worst)
    return layout

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    read=lambda name:json.loads((a.directory/(name+'.json')).read_bytes())
    result=replay(read('library'),read('layout'))
    with a.output.open('x') as f:json.dump(result,f,separators=(',',':'))
