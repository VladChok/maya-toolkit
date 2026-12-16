"""Build reusable modules, WebGL2 test pages and binary glTF from Maya readback."""
import base64, collections, io, json, math, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from layout import decompose,rot
HOME=HERE.parents[2]/'modeler-lab-p032'
D=HOME/'final04'
BASE=HOME.parent/'modeler-lab-p031/delivery'
OUT=HOME/'delivery'
read=lambda path:json.loads(path.read_bytes())
compact=lambda data:json.dumps(data,separators=(',',':'),allow_nan=False)
enc=lambda x:base64.b64encode(x).decode()
ident=dict(t=[0,0,0],yaw=0,scale=[1]*3)

def atlas():
    # Two padded tiles. Generate coverage analytically at 4x resolution.
    y,x=np.indices((512,1024));y=1-y/512;x=(x%512)/256-1
    pix=np.zeros((512,1024,4),np.uint8)
    for flower,start in enumerate([0,512]):
        tile=pix[:,start:start+512];a=x[:,:512];b=y[:,:512]
        tile[:,:,:3]=(155,181,55) if not flower else (251,241,188)
        tile[(abs(a)<.025)&(b>.03)&(b<.82)]=(95,126,44,255)
        for j in range(4 if flower else 7):
            s=(-1)**j;h=.08+j*.094
            u=a*s;v=b-h-.32*u
            w=.74-.052*j
            mask=(u>=0)&(u<w)&(abs(v)<.084*np.sin(np.pi*np.clip(u/w,0,1))**.72)
            tile[mask]=(112+10*j,149+6*j,48,255)
            tile[mask&(v>0)]=(145+10*j,169+6*j,58,255)
        if flower:
            for t in np.arange(6)*math.pi/3:
                mask=((a-.275*math.cos(t))/.24)**2+((b-.74-.119*math.sin(t))/.094)**2<1
                tile[mask]=(255,246,205,255)
            tile[a*a+4*(b-.74)**2<.034]=(251,173,33,255)
        else:tile[(a/.145)**2+((b-.797)/.158)**2<1]=(205,214,61,255)
    png=io.BytesIO()
    Image.fromarray(pix).resize((256,128),Image.Resampling.BOX).save(png,'PNG')
    return png.getvalue()

def surface(scene,key,entry=None,keep=None):
    mesh=scene['meshes'][key]
    p=np.array(mesh['points'],float)
    t=np.array(mesh['tris']).reshape(-1,3)
    c=np.repeat([scene['colors'][m] for m in mesh['labels']],mesh['ts'],axis=0)
    if entry:
        p=((p-entry['t'])@rot(entry['yaw']))/np.abs(entry['scale'])
    if keep is not None:
        mask=np.repeat(keep,mesh['ts'])
        t,c=t[mask],c[mask]
    return p[t],c

def cards(spec):
    pts=[];uv=[]
    for origin,angle,width,height,tilt,flower in spec:
        d=np.array([math.cos(angle),0,-math.sin(angle)])*width/2
        up=np.array([math.sin(angle)*math.sin(tilt),math.cos(tilt),math.cos(angle)*math.sin(tilt)])*height
        o=np.array(origin)
        ids=[[0,1,2],[2,3,0]]
        pts.extend(np.array([o-d,o+d,o+d+up,o-d+up])[ids])
        uv.extend((np.array([[0,1],[.5,1],[.5,0],[0,0]])+[.5*flower,0])[ids])
    return np.array(pts),np.full((len(pts),3),255),np.array(uv)

def matrix(e):
    a=np.eye(4);a[:3,:3]=rot(e['yaw'])*np.abs(e['scale']);a[:3,3]=e['t']
    return a

def pack(name,points,colors,uv=None,items=None):
    items=items or [ident]
    n=np.cross(points[:,1]-points[:,0],points[:,2]-points[:,0])
    n/=np.linalg.norm(n,axis=1)[:,None]
    assert np.isfinite(n).all(),name
    attrs=[points.reshape(-1,3).astype('f4'),np.repeat(np.rint(n*127),3,axis=0),(np.repeat(colors,3,axis=0) if colors.ndim==2 else colors.reshape(-1,3))]
    if uv is not None:attrs.append(np.rint(uv.reshape(-1,2)*65535))
    rows,i=np.unique(np.column_stack(attrs),axis=0,return_inverse=True)
    k=[e.get('rgb',[255]*3) for e in items]
    return dict(name=name,p=rows[:,:3].astype('<f4'),n=rows[:,3:6].astype('i1'),c=rows[:,6:9].astype('u1'),
                u=rows[:,9:].astype('<u2') if uv is not None else None,i=i.ravel().astype('<u4'),
                t=np.array([matrix(e).T for e in items],'<f4'),k=np.array(k,'u1'),items=items)

def web(meshes):
    return dict(size=32,meshes=[{k:(v if k=='name' or v is None else enc(v.tobytes()))
                                for k,v in m.items() if k!='items'} for m in meshes])

def game(scene,src,layout,poly=False):
    fronts=[]
    meshes=[];buckets=collections.defaultdict(list);shared=collections.defaultdict(list)
    for e in layout['items']:
        # Bake reflections once into distinct meshes to preserve triangle winding.
        shared[e['module'],tuple(np.sign(e['scale']))].append(e)
    sample=None
    for (mod,sign),items in shared.items():
        e=items[0];key=e['key'];shells=src['groups'][key]
        if 'uv' in shells[0]:
            m=scene['meshes'][key];assert m['painted']
            p,c=surface(scene,key)
            tc=[];lut=np.vstack([s['tint'] for s in shells]);offset=0;fi=0;tr=0
            ix=np.array(m['tris']).reshape(-1,3)
            for b in shells:
                for f,uv in zip(b['f'],b['uv']):
                    uvmap={v+offset:u for v,u in zip(f,uv)}
                    for a in ix[tr:tr+m['ts'][fi]]:tc.append([uvmap[i] for i in a])
                    tr+=m['ts'][fi];fi+=1
                offset+=len(b['v'])
            assert len(tc)==len(p)
            fronts.append((p,np.rint(np.clip(c[:,None,:]*lut[ix]*1.038,0,255)),np.array(tc)))
            continue
        if key=='Greenery/Daisies' and not poly:
            flowers=[]
            for j,b in enumerate(shells):
                if b['m'].startswith('Petal'):
                    pos=np.mean(b['v'],axis=0);h=pos[1]+.08
                    flowers.append(dict(t=[pos[0],-.071,pos[2]],scale=[.42,h/.74,.42],yaw=j*1.94))
            meshes.append(pack('Flowers',*cards([([0,0,0],a,.66,1,.12,1) for a in [0,math.pi/2]]),items=flowers))
            continue
        mask=None
        if not poly and (mod.startswith('Moss') or mod=='Creep' or key.startswith('Greenery/Turf')):
            mask=[(len(b['v'])!=5 if mod!='Creep' else len(b['v'])>7 or j%3==0)
                  for j,b in enumerate(shells) for f in b['f']]
        if len(items)==1:
            p,c=surface(scene,key,keep=mask)
            if key.split('/')[0] in ['Paving','Meadow','Paths']:
                buckets['Deck'].append((p,c))
            else:
                mid=p.mean(1)
                sector=((np.arctan2(mid[:,0],mid[:,2])%(2*math.pi))*4/math.pi).astype(int)
                # Bound each static batch in azimuth AND elevation for the inside view.
                top=p[:,:,1].max(1)
                ids=sector+8*(top<-.85)
                ids[(top<-4.9)|(np.hypot(mid[:,0],mid[:,2])<8.6)]=16
                for q in np.unique(ids):
                    buckets['Sector%02d'%q].append((p[ids==q],c[ids==q]))
            continue
        name=mod+('_mirror' if min(sign)<0 else '')
        p,c=surface(scene,key,e,mask)
        original=np.array(scene['meshes'][key]['points'])
        local=(original-e['t'])@rot(e['yaw'])/np.abs(e['scale'])
        for j,q in enumerate(items):
            dest=local@matrix(q)[:3,:3].T+q['t']
            assert np.max(np.abs(dest-scene['meshes'][q['key']]['points']))<5e-6,q['key']
            q['rgb']=[255-j*7%14,255-j*3%11,255-j*11%17]
        core=pack(name,p,c,items=items)
        meshes.append(core)
        if not poly and (mod.startswith('Moss') or mod=='Creep'):
            spec=[]
            if mod=='Creep':
                for j,b in enumerate(shells):
                    if len(b['v'])==7 and j%3:
                        pt=(np.mean(b['v'],axis=0)-e['t'])@rot(e['yaw'])/np.abs(e['scale'])+[0,.094,.031]
                        spec.append((pt,.25*math.sin(j),.33,.29,2.67,0))
            else:
                for j in range(4):
                    ang=j*1.571+int(mod[-1])*.83
                    spec.append(([.13*math.sin(ang),.086,.13*math.cos(ang)],ang,.44,.46-j*.045,.59+j*.13,0))
            leaves=cards(spec)
            meshes.append(pack(name+'_tips',*leaves,items=items))
            if mod=='Moss0':
                sample=([pack('Solid',*surface(scene,key,e))],[pack('Core',p,c),pack('Leaves',*leaves)])
    meshes.append(pack('Handpaint',*[np.concatenate(a) for a in zip(*fronts)]))
    for name,b in buckets.items():
        meshes.append(pack(name,*[np.concatenate(a) for a in zip(*b)]))
    for m in meshes:
        for mat in m['t']:
            xyz=m['p']@mat[:3,:3]+mat[3,:3]
            assert np.isfinite(xyz).all() and abs(xyz).max()<16,m['name']
            if m['u'] is not None and m['name']!='Handpaint':assert xyz[:,1].min()>-9 and xyz[:,1].max()<1.8,m['name']
    return meshes,sample


def glb(path,meshes,png):
    binary=bytearray()
    d=dict(asset=dict(version='2.0',generator='FORGE P03.1'),scene=0,scenes=[dict(nodes=list(range(len(meshes))))],
           nodes=[],meshes=[],bufferViews=[],accessors=[],materials=[dict(name='Stone and turf',doubleSided=True,
           pbrMetallicRoughness=dict(metallicFactor=0,roughnessFactor=1))])
    def view(blob):
        v=dict(buffer=0,byteOffset=len(binary),byteLength=len(blob))
        binary.extend(blob);binary.extend(bytes(-len(binary)%4))
        d['bufferViews'].append(v)
        return len(d['bufferViews'])-1
    def accessor(x,bounds=False):
        r=dict(bufferView=view(x.tobytes()),count=len(x),componentType={'f':5126,'B':5121,'H':5123,'I':5125,'L':5125}[x.dtype.char],
               type='SCALAR' if x.ndim==1 else 'VEC%d'%x.shape[1])
        d['bufferViews'][r['bufferView']]['target']=34963 if x.ndim==1 else 34962
        if x.ndim>1 and x.dtype.kind=='u':r['normalized']=True
        if bounds:r.update(min=x.min(0).tolist(),max=x.max(0).tolist())
        d['accessors'].append(r)
        return len(d['accessors'])-1
    def normal8(x):
        # glTF requires four-byte alignment even for three signed bytes.
        padded=np.zeros((len(x),4),np.int8);padded[:,:3]=x
        v=view(padded.tobytes())
        d['bufferViews'][v].update(target=34962,byteStride=4)
        d['accessors'].append(dict(bufferView=v,count=len(x),type='VEC3',componentType=5120,normalized=True))
        return len(d['accessors'])-1
    def linear(c):
        v=c/255.
        return np.where(v<.04045,v/12.92,((v+.055)/1.055)**2.4)
    if any(m['u'] is not None for m in meshes):
        d.update(images=[dict(mimeType='image/png',bufferView=view(png))],textures=[dict(source=0)])
        d['materials'].append(dict(name='Foliage',doubleSided=True,alphaMode='MASK',alphaCutoff=.44,
                            pbrMetallicRoughness=dict(baseColorTexture=dict(index=0),metallicFactor=0,roughnessFactor=1)))
    d['images'].append(dict(mimeType='image/png',bufferView=view((OUT/'Stone.png').read_bytes())))
    d['textures'].append(dict(source=1))
    d['materials'].append(dict(name='Handpaint',doubleSided=True,pbrMetallicRoughness=dict(baseColorTexture=dict(index=1),metallicFactor=0,roughnessFactor=1)))
    for j,m in enumerate(meshes):
        normals=m['n'].astype('f4')
        normals/=np.linalg.norm(normals,axis=1)[:,None]
        colors=np.column_stack((np.rint(linear(m['c'])*255),np.full(len(normals),255))).astype('u1')
        attr=dict(POSITION=accessor(m['p'],True),NORMAL=normal8(m['n']),COLOR_0=accessor(colors))
        if m['u'] is not None:attr['TEXCOORD_0']=accessor(m['u'])
        prim=dict(attributes=attr,indices=accessor(m['i'].astype('<u2') if len(normals)<65535 else m['i']),material=2 if m['name']=='Handpaint' else int(m['u'] is not None))
        d['meshes'].append(dict(name=m['name'],primitives=[prim]))
        node=dict(name=m['name'],mesh=j)
        if len(m['items'])>1:
            d['extensionsRequired']=d['extensionsUsed']=['EXT_mesh_gpu_instancing','KHR_mesh_quantization']
            arr=lambda vals:accessor(np.array(vals,'<f4'))
            trs=dict(TRANSLATION=arr([e['t'] for e in m['items']]),
                     SCALE=arr([np.abs(e['scale']) for e in m['items']]),
                     ROTATION=arr([[0,math.sin(e['yaw']/2),0,math.cos(e['yaw']/2)] for e in m['items']]),
                     _COLOR_0=arr(linear(m['k'])))
            node['extensions']=dict(EXT_mesh_gpu_instancing=dict(attributes=trs))
        else:assert np.allclose(m['t'][0],np.eye(4))
        d['nodes'].append(node)
    d['buffers']=[dict(byteLength=len(binary))]
    data=compact(d).encode()
    data+=b' '*(-len(data)%4)
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,len(data)+len(binary)+28,len(data),b'JSON')+data+struct.pack('<I4s',len(binary),b'BIN\0')+binary)

def grass(src):
    rng=np.random.default_rng(603)
    avoid=[]
    for k,parts in src['groups'].items():
        if k.split('/')[0] in ('Meadow','Greenery','Paving'):continue
        for shell in parts:
            p=np.array(shell['v'])
            if p[:,1].max()<-.062 or p[:,1].min()>.32:continue
            avoid.append(p[:,[0,2]])
    lo=np.array([v.min(0) for v in avoid])-.105
    hi=np.array([v.max(0) for v in avoid])+.105
    rows=[]
    for x,z in rng.uniform(-12.7,12.7,(40000,2)):
        r=math.hypot(x,z)
        if r<9.42 or r>12.7 or abs(x)/r<.30:continue
        if np.any(np.all(([x,z]>lo)&([x,z]<hi),axis=1)):continue
        rows.append([round(float(a),6) for a in (x/15,z/15,rng.uniform(0,6.28),rng.uniform(.105,.29)/15,rng.uniform(-.5,.5),rng.uniform(-.12,.12))]+[int(rng.random()>.6)])
        if len(rows)==3000:break
    assert len(rows)==3000
    return dict(radius_m=15,base_y_m=-.062,seed=603,columns=['x/R','z/R','yawRad','height/R','tint','brightness','type'],points=rows)


def page(path,cams,variants,png):
    data=dict(cameras=cams,atlas='data:image/png;base64,'+enc(png),stone='data:image/png;base64,'+enc((OUT/'Stone.png').read_bytes()),variants=variants)
    template=(HERE/'viewer.html').read_text('utf8')
    assert template.count('__DATA__')==1
    path.write_text(template.replace('__DATA__',compact(data)),encoding='utf8',newline='\n')

def planting(src):
    raw=read(BASE/'grass.json')
    # Use actual disk height. Exclude all newly occupied sockets.
    blocked=[]
    for k,parts in src['groups'].items():
        if k.split('/')[0] in ('Meadow','Greenery','Paving'):continue
        for sh in parts:
            v=np.array(sh['v'])
            if v[:,1].max()<-.062 or v[:,1].min()>.32:continue
            blocked.append(v[:,[0,2]])
    lo=np.array([p.min(0) for p in blocked])-.105
    hi=np.array([p.max(0) for p in blocked])+.105
    def ok(row):
        pt=np.array(row[:2])*15
        r=np.linalg.norm(pt)
        return 9.41<r<12.71 and abs(pt[0])>.299*r and not np.any(np.all((pt>lo)&(pt<hi),axis=1))
    rows=raw['points']
    fresh=iter(grass(src)['points'])
    seen={tuple(r[:2]) for r in rows};changed=[]
    for j,row in enumerate(rows):
        if ok(row):continue
        alt=next(x for x in fresh if ok(x) and tuple(x[:2]) not in seen)
        changed.append(j);seen.add(tuple(alt[:2]));rows[j]=alt
    assert len(rows)==3000 and all(map(ok,rows))
    raw['reseated']=changed
    (OUT/'grass.json').write_text(compact(raw))
    (OUT/'coordinates.json').write_text(compact(rows))

if __name__=='__main__':
    import copy,paint
    OUT.mkdir(exist_ok=True)
    src=read(D/'source.json');scene=read(D/'run00/readback.json')
    plan=read(D/'layout.json')
    planting(src)
    paint.bake(OUT/'Stone.png')
    tex=atlas()
    assert tex==(BASE/'atlas.png').read_bytes()
    (OUT/'Plants.png').write_bytes(tex)
    new,sample=game(scene,src,copy.deepcopy(plan))
    poly,_=game(scene,src,copy.deepcopy(plan),True)
    glb(OUT/'Arena.glb',new,tex)
    html=(BASE/'Arena.html').read_text('utf8')
    old=json.JSONDecoder().raw_decode(html.split('try{DATA=',1)[1])[0]['variants']['P03.1']
    page(OUT/'Arena.html',scene['cameras'],{'P03.1':old,'P03.2':web(new),'Poly':web(poly)},tex)
    cams={k:dict(eye=v,target=[0,.135,0],ortho=True,width=1.95) for k,v in dict(Hero=[.64,1.03,2.27],Plan=[0,3,0],Profile=[3,.135,0]).items()}
    page(OUT/'Foliage.html',cams,{'Poly':web(sample[0]),'Cards':web(sample[1])},tex)
    for meshes in [new,poly,*sample]:print(len(meshes),sum(len(m['i'])//3*len(m['items']) for m in meshes))
