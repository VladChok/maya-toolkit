"""Floating Arena P03.1. Parametric parts in metres, +Z faces the near entrance."""
import sys,json,hashlib,random,copy,math,re,itertools
from pathlib import Path
from math import sin,cos,radians as deg,pi
import numpy as np
from scipy.spatial import HalfspaceIntersection,ConvexHull
HERE=Path(__file__).resolve().parent
HOME=HERE.parents[2]/'modeler-lab-p031'
sys.path.insert(0,str(HERE.parent/'modeler_p03'))
import arena as a
from arena import radial,TAU,box,heap,tube
old=HOME.parent/'modeler-lab-p03/final02/source.json'
assert hashlib.sha256(old.read_bytes()).hexdigest()=='6fa1977773c4aa65ff0645d89ec32aee8d4568f017f0fd87099ca37e0f0280c9'
base=json.loads(old.read_bytes())
colors=dict(base['colors'])
colors.update({k:list(bytes.fromhex(h)) for k,h in dict(Sun0='edbc94',Rust0='bf8776',Shell0='e4ac87',Malt0='dfa687',Ash0='916766',Clayrock0='a67569',Mourning0='624957',Sand0='f7d6a5',Olive0='7c9531',Fern0='445e29').items()})
a.colors=colors
def rot(t):
    return np.array([[cos(t),0,sin(t)],[0,1,0],[-sin(t),0,cos(t)]])
def transform(src,origin=(0,0,0),yaw=0,scale=(1,1,1)):
    v=copy.deepcopy(src)
    for b in v:
        b['v']=((np.asarray(b['v'])*scale)@rot(yaw).T+origin).tolist()
        if math.prod(scale)<0:b['f']=[j[::-1] for j in b['f']]
    return v
def stone(k,center,size,seed,kind='crag',palette=('Shell0','Malt0','Rust0'),tilt=0):
    """Intersect supporting planes. Keep the flat seat and cut the visible corners."""
    r=random.Random(seed)
    natural=kind=='crag'
    planes=[(1,0,0,1),(-1,0,0,1),(0,-1,0,1),(0,1,0,1),(0,0,-1,1),(0,0,1,1)]
    for i,(x,z) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]):
        slope=r.uniform(-.23,.26) if natural else 0
        planes.append((x,slope,z,r.uniform(1.17,1.54) if natural else r.uniform(1.79,1.96)))
    if natural:
        for j in (1,-1):
            planes.extend([(j*.89,r.uniform(.44,1.29),r.uniform(-.44,.56),r.uniform(.91,1.36)),
                           (r.uniform(-.28,.31),.72,j,r.uniform(.99,1.45))])
        planes.extend([(1,-.58,.42,1.17),(-.44,-.46,1,1.24)])
    else:
        side=1 if seed%2 else -1
        planes.extend([(side,.81,1,r.uniform(1.53,2.02)),(-side,.65,.94,2.18)])
        if seed%3:planes.append((0,1,1,1.86))
        if seed%2:planes.append((side,-1,.58,2.09))
    p=np.array(planes,float);p[:,3]*=-1
    verts=HalfspaceIntersection(p,np.zeros(3)).intersections
    verts=np.unique(np.round(verts,8),axis=0)
    f=[];labs=[]
    for i,(x,y,z,w) in enumerate(p):
        normal=np.array([x,y,z])
        ids=np.where(abs(verts@normal+w)<2e-7)[0]
        if len(ids)<3:continue
        v=verts[ids];u=v[0]-v.mean(0)
        ids=ids[np.argsort(np.arctan2((v-v.mean(0))@np.cross(normal,u),(v-v.mean(0))@u))]
        f.append(ids.tolist())
        labs.append(palette[0] if y>.7 else palette[-1] if y<-.19 or z<-.4 else palette[1])
    v=verts*(np.array(size)*.5)
    v[:,0]+=tilt*(v[:,1]+size[1]/2)
    a.put(k,palette[1],(v+center).tolist(),f)
    a.assets[k][-1]['labels']=labs
def library():
    a.assets={};a.rng=random.Random(301)
    stone('Boulder',(0,.495,0),(1.95,1.15,1.36),9,tilt=-.25)
    for j,p in enumerate([(-.59,.41,.15),(.2,.87,-.09),(.77,.28,.28),(-.06,.18,.51)]):
        stone('Cluster',p,[(1.11,1.05,.93),(1.21,1.95,1.27),(.89,.72,.9),(.65,.45,.72)][j],94+j,tilt=.16-j*.08)
    for j in range(3):
        for i in range(2):
            stone('Masonry',(-.48+.96*i+.18*(j%2),.184+j*.401,0),(.966,.415,.84),63+2*j+i,'block')
    stone('Chip',(0,.52,0),(1.8,1.09,1.12),42,'block')
    for i,(x,h,z) in enumerate([(-.53,.22,.10),(.04,.38,-.22),(.54,.14,.19),(-.18,.105,.33),(.33,.08,.53)]):
        stone('Talus',(x,h*.4-.083,z),(h*2.75,h*1.55,h*1.83),471+i)
    for n in range(4):
        shade=[('Rose1','Rose3','Ochre2'),('Chalk2','Rose1','Ochre3'),('Rose1','Rose4','Ochre0'),('Chalk4','Rose0','Umber3')][n]
        stone('Rim'+str(n),(0,-.52,0),(1.76,1.02,1.12),48+n,'block',shade)
    for i in range(3):
        stone('Pendant'+str(i),(0,-1.07,0),(1.53,2.62,1.46),172+i,'crag',('Ochre2','Umber0','Shale0'),-.18+i*.17)
    k='Monolith'
    for j,(x,h,w,z) in enumerate([(-.55,2.41,1.18,.19),(.2,4.81,1.5,-.21),(.83,3.35,.98,.15),(-1.13,1.26,1.08,.30),(.96,1.62,1.13,.53),(-.34,1.19,.88,.68)]):
        stone(k,(x,h*.5-.085,z),(w,h+(.18 if j==1 else .09),w+.28),58+j,tilt=(.094 if j in (0,1) else -.088))
    for j in range(3):
        stone(k,(-.50,.39+j*.752,1.02),(1.12-.13*j,.80,.878),234+j,'block')
    for x,y,z in [(-.7,.08,1),(.58,.12,.77),(-1.05,.57,.37)]:
        heap(k,'Ivy',(x,y,z),.439,.425)
    for j in range(13):
        t=j/12
        heap(k,'Ivy',(-.92+1.16*t+.08*sin(t*9),.4+2.77*t,1.45-.96*t*t),.255-.14*t,.28-.14*t)
    tube(k,'Bark1',[((-.92+1.16*t+.08*sin(t*9),.4+2.77*t,1.45-.96*t*t),.056) for t in np.linspace(0,1,13)],5)
    for i in range(3):
        size=1.24-.18*i
        stone('Column',(0,.44+i*.92,0),(size,.96,size),100+i,'block')
    for j in range(3):
        k='Moss'+str(j)
        for i in range(8):
            theta=TAU*i/8; r=.21+.1*sin(i*3+j)
            heap(k,['Grass','Ivy','Lime'][int(i%4==1)*2 if i%2 else 1],radial(theta,r,.012),.235,.143+.045*sin(i*2),5)
        heap(k,'Grass',(0,.026,0),.43,.264)
        a.grove(k,(0,.04,0),.34,7)
    k='Creep'
    for i in range(3):
        x=(i-1)*.28
        for j in range(9-i*2):
            t=j*.137
            heap(k,'Ivy' if j>2 else 'Grass',(x+.043*cos(12*t),-.15-t,.08+.04*sin(7*t)),.198-.103*t,.231-.127*t,5)
        tube(k,'Fern0',[((x+.043*cos(12*(j*.137)),-.15-j*.137,.08+.04*sin(7*(j*.137))),.027) for j in range(9-i*2)],4)
    for key,thick,bends in [('Cascade',.138,[(-.6,-.092,-1.9),(-.27,.16,-1.19),(-.11,.107,-.42),(0,.041,0),(-.08,-.44,.16),(-.37,-.82,.21),(-.28,-1.27,.17),(-.39,-1.8,.03),(-.19,-2.34,-.17),(-.31,-3.1,-.52)]),('Loop',.081,[(-1.52,0,0),(-1.31,-1.04,.23),(-.84,-1.76,.41),(-.25,-2.03,.44),(.37,-1.89,.36),(.93,-1.22,.15),(1.37,0,0)]),('Drop',.079,[(0,0,0),(.11,-.43,.044),(-.17,-1,.26),(-.24,-1.57,.19),(.1,-2.06,.18),(-.06,-2.48,.27),(.05,-2.87,.29)])]:
        tube(key,'Bark0',[(v,thick*(1.-.79*i/len(bends)) if key!='Loop' else thick) for i,v in enumerate(bends)],6)
        if key=='Cascade':
            for j in (3,5,6):
                x,y,z=bends[j]
                tube(key,'Bark1',[((x,y,z),.072),((x+.35,y-.17,z+.09),.059),((x+.48,y-.53,z+.095),.049),((x+.91,y-.78,z+.02),.032),((x+1.18,y-1.24,z-.14),.009)],5)
        if key=='Loop':
            tube(key,'Bark0',[(bends[3],.061),((-.41,-2.48,.59),.036),((-.31,-2.86,.62),.014)],4)
    return copy.deepcopy(a.assets)
def build(kit=False):
    lib=library()
    g={} if kit else copy.deepcopy(base['groups'])
    cams=copy.deepcopy(base['cameras']);pivots={};layout=[]
    def place(key,name,point,yaw=0,scale=(1,1,1),tint=1):
        assert key not in g
        model=transform(lib[name],point,yaw,scale)
        g[key]=model;pivots[key]=point
        layout.append(dict(key=key,module=name,t=point,yaw=yaw,scale=scale,tint=tint))
    if kit:
        row=['Boulder','Cluster','Masonry','Chip','Talus','Monolith','Column']
        for i,n in enumerate(row):
            place('Stone/'+n,n,((i-3)*2.81,0,0),-.32,(.68,)*3 if n=='Monolith' else (1,)*3)
        for i,n in enumerate(['Cascade','Loop','Drop','Moss0','Creep','Pendant1']):
            place('Edge/'+n,n,((i-2.5)*3.37,-.62,1.51),.13,(.81,)*3)
        view=a.cam((0,5.4,31),(0,.20,0),21.7,True)
        cams=dict(Hero=view)
    else:
        rebuild(g,lib,place,layout,pivots)
    data=dict(groups=g,cameras=cams,colors=colors,pivots=pivots,gray=False)
    return data,layout,lib
def rebuild(g,lib,place,placement,anchors):
    # Load bearing units keep the original footprint. The facing and spandrels remain separate.
    for key in list(g):
        if key.startswith(('Coping/Band_','Ruins/Fallen','Ruins/Spire','Greenery/SpireIvy','Roots/Cascade','Greenery/Spill','Roots/Swag','Roots/Tendril','Greenery/Pendants','Greenery/Rubble')):
            del g[key]
    a.rng=random.Random(319);a.assets=g
    for side,sign in [('East',1),('West',-1)]:
        key='Ruins/Rail_'+side
        rail=g[key];g[key]=rail[:11]+rail[11:22]*(sign==-1)+rail[33:]
        if sign==1:g[key].extend([rail[19],rail[20],rail[21]])
        g[key].extend(rail[22:33][8:9])
        key='Ruins/Relics_'+side
        g[key]=g[key][22:25]
        g[key].extend(base['groups']['Ruins/Spire_'+side][5:])
        t=deg(sign*132)
        place('Skyline/Peak_'+side,'Monolith',radial(t,13.26,0),deg(-sign*27),(-sign,1 if sign==1 else .949,1))
        for j,(angle,z) in enumerate([(94,12.4),(82,13.45),(159,13.45),(123,13.10)]):
            place('Skyline/Foot_'+side+str(j),'Talus' if j!=2 else 'Boulder',radial(deg(sign*angle),z,0),-sign*.24,(1,.92,.89))
        place('Skyline/Rock_'+side,'Boulder',radial(deg(78*sign),13.43,0),-sign*.27,(.98,.98,.78))
        place('Skyline/Cairn_'+side,'Cluster',radial(deg(143*sign),13.4,0),sign*.31,(.78,.61,.91))
        place('Skyline/Moss_'+side,'Moss0',radial(deg(82*sign),13.36,.03))
    for i in range(16):
        t=i*pi/8
        key='Supports/Spur_%02d'%i
        if i not in (2,7,12,14):g[key]=g[key][2:]
        if i%2 and i not in (5,11,15):
            key='Arcades/Masonry_%02d'%i
            old=g[key][-6:]
            g[key]=g[key][:-6]
            if i in (1,7,13):
                g[key].extend(old[1:3])
                place('Breaks/Stub%02d'%i,'Pendant0',radial(t,13.51,-3.1),t,(.37,.56,.42))
        if i in (0,2,4,6,8,10,12,14):
            for j,(offset,depth) in enumerate([(-.094,1.2),(.09,.74)]):
                if i==0 and j==1:continue
                place('Skirt/Tooth_%02d_%d'%(i,j),'Pendant'+str((i+j)%3),radial(t+offset,11.99,-5.32),t,(1,depth,1))
    rng=random.Random(99)
    for i in range(52):
        t=TAU*i/52
        depth=.54 if i in (3,4,8) else rng.uniform(.91,1.07)
        place('Coping/Crown_%02d'%i,'Rim'+str((i*7+i//3)%4),radial(t,14.51,rng.uniform(-.036,.034)),t,(1,depth,1))
    for i,t in enumerate([-76,-51,-40,-34,-19,-10,-5,1.5,12,19,33,41,55,67,89,110,127,147,172,195,219,248,263]):
        front=i<14
        scale=rng.uniform(.63,1.10)
        r=14.62
        if i in (2,3,6,11,12):scale=1.14
        size=1.47 if i in (11,12) else 1.06
        place(('WestBreak/' if t<0 else 'EastBreak/' if front else 'Outer/')+'Stone_%02d'%i,
              'Pendant'+str(i%3) if i in (1,2,10,11,12,14,16,17,20,22) else 'Chip',
              radial(deg(t),r,-.43 if i in (1,2,10,11,12,14,16,17,20,22) else -1.19),deg(t+rng.uniform(-12,12)),(scale,size,scale))
    # Chips and moss on the two independent front assemblies.
    for i,(ang,y,scale) in enumerate([(-48,-2.35,1.21),(-41,-1.94,.88),(-37,-3.2,.74),(42,-2.6,1.21),(50,-2.25,1.26),(32,-1.49,.74)]):
        side='WestBreak/' if ang<0 else 'EastBreak/'
        place(side+'Fracture%d'%i,'Cluster',radial(deg(ang),14.05,y),deg(ang+11),(scale,-scale*.89,scale))
    for i,t in enumerate([-72,-48,-34,-14,9,18.5,36,55,83,113,141,169,210,233,255]):
        side='WestBreak/' if -90<t<0 else 'EastBreak/' if t<90 else 'Outer/'
        s=rng.uniform(.71,1.25)
        angle=deg(t)
        if i not in (5,6,8):
            place(side+'Vine%02d'%i,'Cascade',radial(angle,15.025,0),angle,(1.44 if i==3 else s,1.32 if i==3 else s,1))
        if i not in (2,3,11):
            place(side+'Creep%02d'%i,'Creep',radial(angle,15.027,0),angle,(s,1.92 if i in (4,6) else s,1))
        for j in range(3):
            place(side+'Moss_%02d_%d'%(i,j),'Moss'+str(j),radial(angle,14.75-.36*j,.01,-.42+.5*j),angle,(s,s*.82,s))
    for i in (0,2,5,8,11,13,15):
        t=pi/8*(i+.5)
        place('Roots/Garland_%02d'%i,'Loop',radial(t,11.21,-5.28),t,(1.19,.79+(i%4)*.17,1))
        place('Roots/Hair_%02d'%i,'Drop',radial(t+.05,9.03,-7.44),t,(1,.76 if i%2 else 1.18,1))
    for i,ang in enumerate([27,36,42,62,95,112,139,202,220,243,259,281,298,306,331]):
        t=deg(ang)
        place('Rubble/Scatter_%02d'%i,'Talus' if i%3 else 'Boulder',radial(t,rng.uniform(10.46,12.63),-.008),t+.6,(.83,.7,.8))
    for j in range(3):
        place('EastBreak/Ledge_%d'%j,'Boulder',radial(deg(19+j*3.61),14.1-j*.28,-.31),deg(20+j*9),(.56,.63,.65))
    for i in (1,5,7,11,13,15):
        t=i*pi/8
        # Keystone bracket from the column to the dark inner wall
        k='Joinery/Saddle_%02d'%i
        box(k,'Umber',t,0,13.09,-2.68,.57,1.42,.37,.027,.056)
        box(k,'Ochre',t,0,13.32,-4.965,.62,1.46,.36,.022,.034)
    for i,t in enumerate((-61,-36,-11,15,38,59,132,218)):
        side='EastBreak/' if t>0 and t<90 else 'WestBreak/' if t<0 else 'Outer/'
        angle=deg(t)
        place(side+'Fall%d'%i,'Drop',radial(angle,12.38,-4.94),angle,(1,1.31 if t==15 else .96,1))
        if i%3:
            place(side+'Hang%d'%i,'Creep',radial(angle,12.36,-5.11),angle,(.78,1.91,1))
    # protect the front flag sockets and deepen two worn reveals in the rim
    for i in (4,48):
        k='Coping/Crown_%02d'%i
        for sh in g[k]:
            alpha=TAU*i/52
            q=np.array(sh['v'])@rot(alpha)
            q[:,2]-=.20
            sh['v']=(q@rot(alpha).T).tolist()
        for e in placement:
            if e['key']==k:
                e['t']=radial(alpha,14.31,e['t'][1])
                anchors[k]=e['t']
    for i,angle in enumerate([-43,-40,32,39,-8,8]):
        t=deg(angle); side='WestBreak/' if angle<0 else 'EastBreak/'
        place(side+'Scab%d'%i,'Boulder',radial(t,14.71,-.96 if i<4 else -1.46),t,(.56,.86,.61))
        place(side+'Lichen%d'%i,'Moss1',radial(t,14.86,.04),t,(1.46,.84,1))
    for sign in (-1,1):
        # Broken piers supporting crown. Silhouette asymmetry at the split top.
        t=deg(sign*133)
        place('Skyline/Shard'+('L' if sign<0 else 'R'),'Cluster',radial(t,13.24,-.04,sign*.83),-sign*.63,(.82,1.90 if sign==1 else 1.71,.78))
        place('Skyline/Crag'+('L' if sign<0 else 'R'),'Cluster',radial(t,12.25,-.02,sign*1.34),-sign*.32,(1,.82,1))
    for j in range(4):
        t=deg(40+1.5*j)
        place('EastBreak/ShelfMoss%d'%j,'Moss0',radial(t,14.56,-.028),t,(1.51,1.35,1))

if __name__=='__main__':
    label=sys.argv[1]
    data,layout,lib=build(label.startswith('kit'))
    dst=HOME/label;dst.mkdir()
    for name,obj in [('source',data),('layout',layout),('library',lib)]:
        (dst/(name+'.json')).write_text(json.dumps(obj,separators=(',',':')))
    print(label,len(data['groups']),len(layout))
