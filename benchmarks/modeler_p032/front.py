"""Transfer accepted GLB deltas to authored shells and placements on a P03.1 copy."""
import sys,json,math,struct,copy,random,hashlib
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from math import pi,sin,cos
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'modeler_p03')]
from layout import replay,shape,rot
import arena as a
L=HERE.parents[2]/'modeler-lab-p032'
O=L.parent/'modeler-lab-p031/delivery'
R=HERE/'references/front'
read=lambda p:json.loads(p.read_bytes())
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def glb(f):
 b=f.read_bytes();n=struct.unpack_from('<I',b,12)[0];d=json.loads(b[20:20+n]);data=b[28+n:]
 def a(i):
  acc=d['accessors'][i];v=d['bufferViews'][acc['bufferView']];return np.frombuffer(data,dtype='f4',offset=v['byteOffset'],count=v['byteLength']//4).reshape(acc['count'],-1)
 return [(m['name'],a(m['primitives'][0]['attributes']['POSITION']),{k:a(v) for k,v in node.get('extensions',{}).get('EXT_mesh_gpu_instancing',{}).get('attributes',{}).items()}) for m,node in zip(d['meshes'],d['nodes'])]

def transfer():
    for line in (R/'SHA256SUMS.txt').read_text().splitlines():
        h,n=line.split();assert sha(R/n)==h
    for line in (O/'SHA256SUMS.txt').read_text().splitlines():
        h,n=line.split()
        if n in ('layout.json','library.json','Arena.glb','ArenaKit.ma'):assert sha(O/n)==h
    assert sha(L/'Base.ma')==sha(O/'ArenaKit.ma')
    plan=read(O/'layout.json');lib=read(O/'library.json')
    old=glb(O/'Arena.glb');new=glb(R/'Arena-P032-Silhouette.glb')
    def delta(blocks,x,y):
        tree=cKDTree(x);shift=y.astype(float)-x
        for b in blocks:
            p=np.array(b['v'])
            dis,idx=tree.query(p)
            if np.any(dis>.00002):
                assert p[:,1].min()>-.4 or max(dis)<.00002,(b['m'],dis.max())
                continue
            b['v']=(p+shift[idx]).tolist()
    pool=[];pool2=[];seen=set()
    for (name,x,tr),(name2,y,ty) in zip(old,new):
        assert name==name2 and x.shape==y.shape
        if not tr:
            pool.append(x);pool2.append(y);continue
        if name=='Flowers' or name.endswith('_tips'):continue
        mod=name.split('_mirror')[0]
        items=[e for e in plan['items'] if e['module']==mod and (min(e['scale'])<0)==name.endswith('_mirror')]
        assert len(items)==len(tr['SCALE']),name
        if np.any(x!=y):delta(lib[mod],x,y)
        for j,e in enumerate(items):
            seen.add(e['key'])
            assert np.allclose(tr['TRANSLATION'][j],e['t']) and np.allclose(tr['SCALE'][j],np.abs(e['scale']))
            for field,attr in [('t','TRANSLATION'),('scale','SCALE')]:
                if np.any(tr[attr][j]!=ty[attr][j]):
                    e[field]=(ty[attr][j]*(np.sign(e[field]) if field=='scale' else 1)).tolist()
    blocks=[]
    for e in plan['items']:
        if e['key'] in seen or e['key'].startswith(('Greenery/Turf','Greenery/Daisies','Greenery/Sedges','Skyline/Peak')):continue
        lib[e['module']]=shape(lib,e)
        e.update(t=[0,0,0],scale=[1,1,1],yaw=0)
        blocks.extend(lib[e['module']])
    delta(blocks,np.vstack(pool),np.vstack(pool2))
    for i in ('02','07'):
        name=next(e['module'] for e in plan['items'] if e['key']=='Supports/Spur_'+i)
        b=lib[name][1]
        b['v']=(np.array(b['v'])+[0,.077,0]).tolist()
    for i in range(1,16,2):
        # Stagger touching wedge ends after the non-linear lift.
        name=next(e['module'] for e in plan['items'] if e['key']=='Arcades/Masonry_%02d'%i)
        for j in range(26,40,2):
            b=lib[name][j]
            b['v']=(np.array(b['v'])+np.array(a.radial(i*pi/8,.006,0))).tolist()
    return plan,lib
def build(tag):
    plan,lib=transfer()
    scene=replay(lib,plan)
    if not tag.startswith('transfer'):art(scene,plan,lib,tag)
    dest=L/tag;dest.mkdir()
    for name,data in [('layout',plan),('library',lib),('source',scene)]:
        (dest/(name+'.json')).write_text(json.dumps(data,separators=(',',':'),allow_nan=False))
    print(tag,len(scene['groups']),len(lib))


def art(scene,plan,lib,tag):
    g=scene['groups'];a.assets=g;a.rng=random.Random(321)
    colors=scene['colors'];a.colors=colors
    colors.update({n:list(bytes.fromhex(c)) for n,c in dict(
        Honey='f2c398',Blush='e2a98c',Apricot='eca881',Amber='c98870',Salmon='d8947e',
        LightEdge='ffdaad',ShadeEdge='945765',Claret='694051',Coal='452f41',
        Lilac='816078',Basalt='65526a',Indigo='554659',Cedar='75432e',Gilt='e6ad5a',
        Mint='779327',Bud='b7c945',Pea='90ac29',Forest='47622c',OchreLeaf='d2d949').items()})
    rng=random.Random(332)
    plan['colors']=colors
    # Camera keeps the original hero and all six side views intact.
    scene['cameras'].update(Front=dict(eye=[.1,.45,26.8],target=[0,-2.53,14.2],width=11.9,ortho=False),
        Detail=dict(eye=[4.65,3.54,22.71],target=[0,-1.9,14.29],width=9.85,ortho=False),
        Root=dict(eye=[-5.25,-.17,20],target=[-1.65,-1.95,14.94],width=5.78,ortho=False))
    plan['cameras']=scene['cameras']
    def remove(k):
        del g[k];scene['pivots'].pop(k,None)
        plan['items'][:]=[e for e in plan['items'] if e['key']!=k]
    for k in ['Coping/Crown_51','Coping/Crown_00','Coping/Crown_01','WestBreak/Stone_05','WestBreak/Stone_06','WestBreak/Vine03','EastBreak/Stone_07','EastBreak/Creep04']:
        remove(k)
    # Local edits never change the seven other shared Bay0 placements.
    bay=g['Arcades/Bay_00'];wall=g['Arcades/Masonry_00']
    bay[:]=bay[13:27]+bay[46:]
    wall[:]=wall[18:19]+wall[20:21]+wall[32:]
    def masonry(k,c,xy,z,back,bev=.045,chip=.05):
        loop=[(x,y,back) for x,y in xy]
        if chip:loop=a.inset(loop,chip)
        cx,cy,_=np.mean(loop,axis=0);ex,ey,_=np.ptp(loop,axis=0)
        nose=[(cx+(x-cx)*(1-2*bev/ex),cy+(y-cy)*(1-2*bev/ey),z) for x,y,_ in loop]
        a.loft(k,c,[loop,[(x,y,z-bev) for x,y,_ in loop],nose])
        b=g[k][-1];n=len(loop)
        b['labels']=[c,c]+[c]*n+['LightEdge' if .5*(loop[j][1]+loop[(j+1)%n][1])>cy+.24*ey else 'ShadeEdge' if .5*(loop[j][1]+loop[(j+1)%n][1])<cy-.27*ey else c for j in range(n)]
    K='FrontCrown/'
    masonry(K+'GreatStone','Blush',[(-.93,-.35),(-.52,-.32),(-.34,.025),(.49,.053),(.81,-.084),(1.08,-.044),(.99,-.66),(.86,-.78),(.94,-1.03),(.68,-1.32),(-.18,-1.41),(-.84,-1.16)],15.187,13.93,.064,.067)
    masonry(K+'BrokenStep','Apricot',[(-1.15,-.025),(-.48,-.012),(-.56,-.24),(-.98,-.26),(-1.12,-.54)],14.99,13.86,.031,.024)
    masonry(K+'West','Salmon',[(-2.73,-.04),(-1.24,.019),(-1.17,-.43),(-1.34,-.92),(-1.65,-1.06),(-2.62,-.89)],15.016,13.92,.065,.094)
    masonry(K+'East','Salmon',[(1.21,-.061),(2.72,-.04),(2.62,-.82),(1.54,-1.04),(1.14,-.745)],15.046,13.89,.079,.097)
    masonry(K+'EastChip','Amber',[(1.1,-.81),(1.53,-1.08),(1.22,-1.49),(.78,-1.46),(.95,-1.24)],14.94,14.02,.028,.042)
    masonry(K+'Heart','Amber',[(-1.14,-.57),(-.98,-.36),(-.93,-1.19),(-.21,-1.48),(-.76,-1.76),(-1.29,-1.4)],14.97,13.96,.034,.033)
    # The cleft is recessed between two independent banks.
    for j,(x,y,w,xx,yy,ww) in enumerate([(1.135,.005,.12,1.047,-.66,.094),(1.047,-.66,.094,.987,-1.04,.102),(.987,-1.04,.102,.68,-1.46,.054),(.68,-1.46,.054,.42,-1.68,.014)]):
        masonry(K+'Fault','Coal',[(x-w,y),(x+w,y),(xx+ww,yy-.008),(xx-ww,yy-.008)],14.955-j*.054,14.15,.004,0)
    for s in [-1,1]:
        key='FrontStone/'+('West' if s<0 else 'East')
        rows=[(-1.01,-1.61,.9,1.21,2.23),(-1.64,-2.22,1.11,1.57,2.11),(-2.25,-2.86,1.59,1.86,2.42),(-2.89,-3.37,1.86,1.89,2.28)]
        for j,(top,low,inner,foot,seam) in enumerate(rows):
            mid=seam+s*.063
            for i,quad in enumerate([[(inner,top),(mid-.026,top),(seam-.022,low),(foot,low)],[(mid,top),(2.864,top),(2.828,low),(seam,low)]]):
                masonry(key,['Salmon','Blush','Amber','Salmon','Amber','Salmon','Amber','Amber'][j*2+i],[(s*x,y) for x,y in quad],14.59+.081*i+rng.uniform(-.06,.06),13.87,.046,.06)
    # Dressed arch, springers and stepped tracery around three separate openings.
    key='FrontArch/Vault'
    def wedge(k,c,x,y,ri,ro,lo,hi,z,d,b=.015):
        points=[(x+r*cos(t),y+r*sin(t)) for r,t in [(ri,lo),(ro,lo),(ro,hi),(ri,hi)]]
        masonry(k,c,points,z,z-d,b,0)
    for j in range(11):
        lo=pi*j/11+.004;hi=pi*(j+1)/11-.004
        z=15.055+rng.uniform(-.024,.015)+(.057 if j==5 else 0)
        wedge(key,['Blush','Apricot','Salmon','Blush'][j%4],0,-3.21,1.387,1.905,lo,hi,z,1.08,.025)
        wedge('FrontArch/Lip','Honey',0,-3.21,1.342,1.411,lo,hi,z+.018,.186,.009)
        wedge('FrontArch/Lip','Amber',0,-3.21,1.855,1.918,lo,hi,z+.009,.186,.007)
    for side in [-1,1]:
        x=side*1.636
        for i,(y,w,h,z,c) in enumerate([(-3.31,.598,.198,14.61,'Blush'),(-3.705,.46,.68,14.53,'Amber'),(-4.077,.562,.173,14.59,'Salmon'),(-4.24,.48,.19,14.45,'Amber')]):
            a.box('FrontArch/Piers',c,0,x,z,y,w,1.04,h,.019,.033)
        a.box('FrontArch/Piers','Salmon',0,x,15.04,-3.704,.254,.068,.426,.017,.037)
    for i in [-1,0,1]:
        a.arc('FrontArch/Reveal','Claret',0,i*.881,13.127,-3.157,.391,.523,.429,0,pi,7,.004)
        for j in range(7):
            wedge('FrontArch/Tracery','Amber' if j%2 else 'Salmon',i*.881,-3.157,.374,.475,j*pi/7+.004,(j+1)*pi/7-.004,14.09,.725,.008)
        # Dark spandrel bridges the small arcs to the outer arch.
        for j in range(6):
            u=i*.881+.448*cos(j*pi/6);v=i*.881+.448*cos((j+1)*pi/6)
            y0=-3.157+.448*sin(j*pi/6);y1=-3.157+.448*sin((j+1)*pi/6)
            h0=-3.17+math.sqrt(1.47**2-u*u);h1=-3.17+math.sqrt(1.47**2-v*v)
            a.facade('FrontArch/Lining','Claret',0,0,13.29,[(u,y0),(v,y1),(v,h1),(u,h0)],.431)
    for x in [-1.32,-.44,.44,1.32]:
        a.pole('FrontArch/Mullions','Amber',0,x,13.888,[(-4.07,.121),(-3.93,.124),(-3.898,.069),(-3.294,.069),(-3.263,.113),(-3.151,.113)],8)
        for y in [-3.98,-3.182]:a.box('FrontArch/Mullions','Blush',0,x,13.85,y,.217,.438,.077,.011)
    for i in range(3):
        x=(i-1)*.936
        a.box('FrontArch/Sill',['Amber','Salmon','Amber'][i],0,x,14.231,-4.268,.923,1.24,.374,.037,.045)
        a.box('FrontArch/Sill','Blush',0,x,14.253,-4.052,.931,1.373,.135,.021,.029)
        a.box('FrontArch/Corbels','Amber',0,x*.882,13.885,-4.59,.241,1.07,.38,.032,.028)
    # Local buttresses under the window, with two different exposed ends.
    for side in (-1,1):
        x=side*.947
        a.box('FrontBase/StoneFoot','Lilac',0,x,12.89,-5.37,.672,1.36,1.55 if side<0 else 1.77,.05,.123)
        a.box('FrontBase/StoneFoot','Amber',0,x,13.514,-5.34,.234,.163,1.13,.023,.029)
        a.box('FrontBase/StoneFoot','Indigo',0,x,13.565,-5.29,.109,.108,.721)
    # Shoulder spalls and two pointed rock ends under the projecting stone sill.
    for i,(x,h,r) in enumerate([(-1.381,1.28,.381),(-.605,1.97,.45),(.198,1.58,.41),(.924,2.16,.42),(1.527,1.027,.32)]):
        z=12.616-.134*abs(x)
        a.loft('FrontBase/Crags',['Lilac','Basalt','Indigo','Basalt','Lilac'][i],
               [[(x+r*scale*sin(t*pi/3)+dx,y,z+r*scale*cos(t*pi/3)) for t in range(6)]
                for y,scale,dx in [(-4.578,.91,0),(-4.99,1.16,.031),(-4.9-h*.88,.72,-.119),(-4.9-h,.33,-.155)]])
    for s in [-1,1]:
        a.box('FrontBase/StoneFoot','Gilt',0,s*.947,13.634,-5.31,.093,.043,.15,.013)
    greenery(g,lib,plan)
    register(g,lib,plan,scene,tag)
    from paint import paint
    plan['paint_tiles']=paint(scene)
    for e in plan['items']:
        if 'uv' in scene['groups'][e['key']][0]:
            for b,q in zip(lib[e['module']],scene['groups'][e['key']]):
                b.update(uv=q['uv'],tint=q['tint'])
    scene.update(replay(lib,plan))


def greenery(g,lib,plan):
    rng=random.Random(332)
    def root(points,mat='Cedar'):
        a.tube('FrontRoot/Strangler',mat,[(p[:3],p[3]) for p in points],7)
    root([(-2.98,-.12,13.36,.183),(-2.87,.133,13.96,.179),(-2.62,.155,14.44,.168),(-2.26,.13,14.92,.159),(-2.12,-.05,15.086,.147),(-2.22,-.51,15.071,.139),(-2.12,-.89,15.042,.128),(-2.31,-1.16,14.814,.114),(-2.43,-1.63,14.709,.104),(-2.31,-1.97,14.688,.084),(-2.16,-2.28,14.697,.062),(-2.26,-2.57,14.67,.045),(-2.24,-3.1,14.64,.012)])
    root([(-2.19,-.67,15.031,.094),(-1.95,-.956,15.079,.092),(-1.44,-1.05,15.037,.08),(-1.26,-1.29,14.992,.072),(-1.38,-1.57,14.74,.054),(-1.68,-1.89,14.69,.032),(-1.75,-2.18,14.605,.008)])
    root([(-2.36,-1.34,14.731,.075),(-2.75,-1.57,14.66,.067),(-2.861,-1.85,14.54,.055),(-3.33,-2.1,14.332,.042),(-3.41,-2.74,14.17,.009)])
    root([(-2.34,-1.86,14.695,.061),(-2.03,-2.15,14.706,.046),(-1.78,-2.3,14.699,.039),(-1.64,-2.77,14.65,.009)])
    root([(-2.86,.128,14.012,.111),(-3.37,.16,14.38,.09),(-3.72,.13,14.34,.069),(-4.03,-.026,14.744,.047),(-4.01,-.48,14.755,.01)])
    # Repeatable modules authored at their sockets.
    def instance(name,key,t,yaw,scale):
        e=dict(key=key,module=name,t=t,yaw=yaw,scale=scale)
        plan['items'].append(e);g[key]=shape(lib,e);plan['pivots'][key]=t
    for j in range(3):
        key='Fescue'+str(j)
        for i in range(8+j):
            t=rng.random()*pi*2
            a.shoot(key,rng.choice(['Mint','Bud','Pea','OchreLeaf']),(.057*sin(t),-.015,.057*cos(t)),t,rng.uniform(.125,.37),rng.uniform(.08,.285),rng.uniform(.041,.113))
        a.heap(key,'Forest',(0,-.05,0),.192,.135)
        lib[key]=g.pop(key)
    for j in range(2):
        key='Spray'+str(j)
        path=[]
        leaf=random.Random(610+j)
        for i in range(10-j*2):
            y=.034-i*.137
            x=.092*sin(i*.77+j)+.041*sin(i*1.39+j)+.09*j*i/8
            z=.057+.072*cos(i*.73)
            path.append(((x,y,z),.036-i*.003))
            for s in (-1,1):
                r=(.209-.013*i)*leaf.uniform(.79,1.15)
                mat=rng.choice(['Mint','Pea','Bud'] if i<4 else ['Mint','Forest','Ivy1'])
                if i in (5,8) and s==1:continue
                # A folded, tapered leaflet whose top edge meets the stem.
                o=np.array([x,y-.022+leaf.uniform(-.012,.012),z])
                length=r*leaf.uniform(1.11,1.59); reach=r*s*leaf.uniform(.41,1.13)
                v=[o+[0,.023,-.01],o+[reach*.52+r*.61,-length*.28,.054],o+[reach,-length,.077],o+[reach*.52-r*.61,-length*.28,.054],
                   o+[reach*.48,-length*.41,r*.76],o+[reach*.48,-length*.41,-.023]]
                a.put(key,mat,[q.tolist() for q in v],[[t,(t+1)%4,4] for t in range(4)]+[[(t+1)%4,t,5] for t in range(4)])
        path.insert(0,((0,.059,-.218),.039))
        path.append(((x,y-.092,z+.01),.009))
        a.tube(key,'Forest',path,5)
        lib[key]=g.pop(key)
    for j in range(3):
        key='Cushion'+str(j)
        a.heap(key,'Forest',(0,-.031,0),.392,.232,7)
        for i in range(9):
            t=2*pi*i/9
            a.heap(key,rng.choice(['Bud','Pea','Mint','Olive0']),(.248*sin(t),rng.uniform(.033,.085),.209*cos(t)),rng.uniform(.133,.198),rng.uniform(.13,.245),6)
        lib[key]=g.pop(key)
    for i in range(65):
        side=1 if i%2 else -1
        z=rng.uniform(12.7,14.64);x=(.84+rng.random()*2.63 if z>14.1 else 2.61+rng.random()*1.38)*side
        z=min(z,math.sqrt(14.71**2-x*x))
        sy=rng.uniform(.61,1.73)
        instance('Fescue'+str(i%3),'FrontLawn/Tuft%02d'%i,[x,.055 if z>=13.86 else .012,z],rng.random()*pi,[.865,sy,.86])
    for i,(x,y,z,w,h) in enumerate([(1.44,.02,14.67,.86,.86),(1.8,.069,14.92,1.3,1.19),(2.31,.04,14.56,1.42,1.31),(2.57,.035,14.91,1.12,1.04),(2.91,.024,14.68,1.32,.91),(3.33,.032,14.41,.96,.78),(1.92,.03,14.13,1.12,.96),(-2.74,.053,14.06,1.27,.85),(-3.22,.08,14.34,1.05,.93),(-1.54,.05,14.65,.67,.64),(-.79,-4.045,14.77,.66,.54),(-1.07,-4.064,14.84,.39,.42)]):
        instance('Cushion'+str(i%3),'FrontLawn/Cap%02d'%i,[x,y,z],rng.random()*pi,[w,h,w])
    for i,(x,y,z,w,h) in enumerate([(1.45,.117,15.098,.79,.77),(1.85,.139,15.16,1.1,1.54),(2.27,.136,15.102,.94,.93),(2.64,.121,15.053,.96,1.24),(3.11,.081,14.83,.7,1.24),(-.76,-4.062,14.92,.68,1.04),(-1.09,-4.055,14.891,.41,.65),(.97,-4.79,13.55,.92,1.34)]):
        instance('Spray'+str(i%2),'FrontLawn/Trail%02d'%i,[x,y,z],0,[w,h,.81])
    for i,x in enumerate([-.55,-.23,.04,.35,.59,1.26]):
        instance('Fescue'+str(i%3),'FrontLawn/Seam%02d'%i,[x,.045,14.084+.066*math.sin(i*2)],rng.random()*pi,[.57,.69,.64])
    for i in range(17):
        x,z=rng.choice([(1.81,14.71),(2.33,14.57),(2.69,14.83),(-2.96,14.19)])
        x+=rng.uniform(-.29,.29);z+=rng.uniform(-.17,.17)
        h=rng.uniform(.32,.52)
        k='FrontLawn/Blossoms'
        a.cyl(k,'Mint',x,z,[(.013,.013),(h,.011)],4)
        a.heap(k,'Petal0',(x,h,z),.073,.052,6)
        a.heap(k,'Pollen0',(x,h+.04,z),.036,.025,4)

def register(g,lib,plan,scene,tag):
    # Register one-off pieces and fork only the edited arch and its fill.
    keys={e['key']:e for e in plan['items']}
    for k,b in g.items():
        if k in keys and k not in ['Arcades/Bay_00','Arcades/Masonry_00']:continue
        name='Local_'+k.replace('/','_')
        e=dict(key=k,module=name,t=[0,0,0],yaw=0,scale=[1]*3)
        if k in keys:keys[k].clear();keys[k].update(e)
        else:plan['items'].append(e)
        lib[name]=b
    for k in list(lib):
        if not any(e['module']==k for e in plan['items']) and k not in ['Masonry','Column']:del lib[k]
    if tag.startswith('kit'):
        kit=['Local_FrontCrown_GreatStone','Local_FrontCrown_BrokenStep','Local_FrontArch_Vault','Local_FrontArch_Mullions','Local_FrontArch_Sill','Local_FrontRoot_Strangler','Cushion0','Fescue2','Spray0','Pendant2','Drop']
        plan['items']=[];plan['pivots']={}
        for i,name in enumerate(kit):
            p=np.vstack([b['v'] for b in lib[name]])
            scale=[.92,.92,.59,1.09,.76,.64,1.94,2.27,1.53,.89,.73][i]
            mid=(p.max(0)+p.min(0))/2
            loc=[(i%6-2.5)*2.89+(1.43 if i>=6 else 0),1.51 if i<6 else -1.64,0]
            t=np.array(loc)-rot(-.27)@mid*scale
            plan['items'].append(dict(key='Modules/'+name,module=name,t=t.tolist(),scale=[scale]*3,yaw=-.27))
        plan['cameras']=dict(Hero=dict(eye=[0,6.4,24],target=[0,0,0],width=18,ortho=False))
    else:
        assert set(g)==set(e['key'] for e in plan['items'])
    scene.update(replay(lib,plan))


if __name__=='__main__':
    import re
    assert len(sys.argv)==2 and re.fullmatch('[a-z0-9]+',sys.argv[1])
    build(sys.argv[1])
