"""Parametric Maya arena. Author in metres. Angle zero faces the main approach (+Z)."""
import sys, json, random, math, collections, argparse
from pathlib import Path
from math import sin,cos,pi,sqrt,atan2,hypot,dist,radians as rad
from itertools import chain
from statistics import mean
HOME=Path(__file__).resolve().parents[3]/'modeler-lab-p03'
TAU=pi*2
pal={
 'Chalk':'f4dcbe ebcba9 f5d5b8 eec5a8 e6bea4',
 'Rose':'d99f89 e8b499 d09884 eab29b c78d7a',
 'Ochre':'b17b68 a76c5e bf826c b47c6f',
 'Umber':'925f58 825559 80565b 986862',
 'Shale':'71535b 644956 775863 79565c 886364',
 'Light':'f9deb6','Gold':'ffd479','Brass':'bc824a','Shade':'493845','Throat':'31293b',
 'Velvet':'378c89','Silk':'58ada5','Marine':'1e666a','Lime':'c7cd54 b3be47 a5b33e',
 'Grass':'91a83f 95a641 a2b44b 849333 819333','Ivy':'577832 608233 466334 789038',
 'Bark':'684539 7f5841 5d4537','Petal':'fff4d2','Pollen':'ffbb43','Teal':'74d5bd',
 'Clay':'ccbfb3','Iron':'53454b'}
colors={s+str(i):list(bytes.fromhex(c)) for s,row in pal.items() for i,c in enumerate(row.split())}
def col(s):
    return s if s in colors else s+str(rng.randrange(len(pal[s].split())))
def radial(a,r,y,x=0):return (sin(a)*r+cos(a)*x,y,cos(a)*r-sin(a)*x)
def mix(p,q,t):return tuple(x+(y-x)*t for x,y in zip(p,q))
def vsub(p,q):return tuple(x-y for x,y in zip(p,q))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def dot(p,q):return sum(x*y for x,y in zip(p,q))
def unit(v):return [x/sqrt(dot(v,v)) for x in v]
def put(key,c,v,f):
    # consistent winding on every closed shell
    s=sum(dot(v[j[0]],cross(v[a],v[b])) for j in f for a,b in zip(j[1:],j[2:]))
    if s<0:f=[h[::-1] for h in f]
    assert abs(s)>1e-11,(key,v)
    assets.setdefault(key,[]).append(dict(m=col(c),v=v,f=f))
def loft(key,c,rings):
    n=len(rings[0]);l=n*(len(rings)-1)
    f=[list(reversed(range(n))),list(range(l,l+n))]
    for j in range(0,l,n):
        for i in range(n):
            a,b=j+i,j+(i+1)%n
            f.append([a,b,b+n,a+n])
    put(key,c,list(chain.from_iterable(rings)),f)
def inset(loop,b):
    # cut each corner along its two adjacent edges
    return [mix(v,loop[j%len(loop)],min(.29,b/dist(v,loop[j%len(loop)]))) for i,v in enumerate(loop) for j in (i-1,i+1)]
def prism(key,c,loop,offset,b=0,ch=0):
    if ch:loop=inset(loop,ch)
    def level(t,pad=0):
        center=[mean(k) for k in zip(*loop)]
        return [tuple(x+off*t+(mid-x)*pad for x,off,mid in zip(p,offset,center)) for p in loop]
    if b:
        k=min(.24,b/sqrt(dot(offset,offset)))
        pad=min(.24,b*2/min(dist(loop[i],loop[i-1]) for i in range(len(loop))))
        loft(key,c,[level(0,pad),level(k),level(1-k),level(1,pad)])
    else:loft(key,c,[level(0),level(1)])
def box(key,c,a,x,r,y,w,d,h,b=0,ch=0):
    prism(key,c,[radial(a,r+z*d/2,y-h/2,x+u*w/2) for u,z in [(-1,-1),(1,-1),(1,1),(-1,1)]],(0,h,0),b,ch)
def facade(key,c,a,x,z,xy,d,b=0,ch=0):
    prism(key,c,[radial(a,z,y,x+u) for u,y in xy],radial(a,d,0),b,ch)
def arc(key,c,a,x,z,y,ri,ro,d,lo,hi,n,b=0,breaks=0):
    for i in range(n):
        t0=lo+(hi-lo)*i/n+breaks;t1=lo+(hi-lo)*(i+1)/n-breaks
        pts=[(cos(t)*r,y+sin(t)*r) for t,r in [(t0,ri),(t0,ro),(t1,ro),(t1,ri)]]
        facade(key,c,a,x,z,pts,d,b)
def wedge(key,c,a0,a1,r0,r1,bottom,top,b=0,cut=0,div=1):
    k=[a0+(a1-a0)*i/div for i in range(div+1)]
    pts=[radial(t,r1,bottom) for t in k]+([radial(t,r0,bottom) for t in k[::-1]] if r0 else [(0,bottom,0)])
    prism(key,c,pts,(0,top-bottom,0),b,cut)
def cyl(key,c,x,z,levels,n=16,phase=0):
    loft(key,c,[[(x+sin(t*TAU/n+phase)*r,y,z+cos(t*TAU/n+phase)*r) for t in range(n)] for y,r in levels])
def pole(key,c,a,x,z,levels,n=8):
    p=radial(a,z,0,x)
    cyl(key,c,p[0],p[2],levels,n,a+pi/n)
def edges(n,start=0,jit=0):
    return [start+(j+(rng.uniform(-jit,jit) if jit and j not in (0,n) else 0))*TAU/n for j in range(n+1)]
def pairs(arr):return zip(arr,arr[1:])
def tube(key,c,path,n=6):
    rings=[]
    for i,(p,r) in enumerate(path):
        tang=unit(vsub(path[min(i+1,len(path)-1)][0],path[max(i-1,0)][0]))
        axis=[1,0,0] if not rings else u
        if abs(dot(axis,tang))>.98:axis=[0,0,1] if abs(tang[2])<.8 else [0,1,0]
        w=unit(cross(axis,tang));u=unit(cross(tang,w))
        rings.append([tuple(p[j]+r*(u[j]*cos(t*TAU/n)+w[j]*sin(t*TAU/n)) for j in range(3)) for t in range(n)])
    loft(key,c,rings)
def paving():
    cyl('Paving/Bed','Ochre',0,0,[(-.42,9.12),(-.019,9.12)],96)
    cyl('Paving/Sun','Chalk',0,0,[(-.12,.89),(-.018,.89),(0,.865)],24)
    for no,(ri,ro,n) in enumerate([(.91,3.06,12),(3.085,5.54,16),(5.59,6.42,20),(6.47,8.05,24),(8.08,9.0,32)]):
        key='Paving/Course_%02d'%no
        for i,(a,b) in enumerate(pairs(edges(n,no*.383,.115 if detail else 0))):
            wedge(key,'Chalk' if no!=2 else 'Rose1',a+.009/ro,b-.009/ro,ri,ro,-.14,0,.016 if detail else 0,0,96//n)
    cyl('Meadow/Sward','Grass1',0,0,[(-.43,14.7),(-.062,14.77)],96)
    for end in [0,1]:
        for j,(ri,ro,n) in enumerate([(8.97,10.35,3),(10.36,11.75,4),(11.76,13.16,4),(13.17,14.4,5)]):
            w=.18+.008*j
            if end:w+=.04
            e=[end*pi-w+2*w*(i+(rng.uniform(-.18,.18) if i not in (0,n) else 0))/n for i in range(n+1)]
            for a,b in pairs(e):
                wedge('Paths/Gate_'+str(end),'Chalk',a+.001,b-.001,ri,ro,-.18,-.021,.022,.065)
def rim():
    # recessed substrate keeps every joint closed behind the dressed stone
    cyl('Coping/Bed','Umber',0,0,[(-1.22,14.72),(-.155,14.86)],96)
    for j,(a,b) in enumerate(pairs(edges(52,-.054,.14))):
        wedge('Coping/Band_%02d'%(j//4),'Rose',a+.00065,b-.00065,14.03,15+rng.uniform(-.02,.06),-1.02,rng.uniform(-.055,.026),.036 if detail else 0,.1 if detail else 0)
    for j,(a,b) in enumerate(pairs(edges(48))):
        wedge('Coping/String_%02d'%(j//6),'Ochre',a+.0004,b-.0004,14.3,14.93,-1.28,-.99,.025 if detail else 0)
def sector(i):
    a=i*TAU/16; small=i%2==0
    key='Arcades/Bay_%02d'%i
    w=1.42 if small else 1.91
    d=.48 if small else .52
    y=-3.32 if small else -3.94
    z=14.08 if small else 13.98
    # lintel, arch and legs, open to the recessed ring below
    arc(key,'Rose',a,0,z,y,w,w+d,.69,0,pi,9 if small else 11,.018 if detail else 0)
    for s in [-1,1]:
        x=s*(w+d*.5)
        box(key,'Ochre',a,x,z+.31,y-.46,d,.66,.925)
        box(key,'Rose',a,x,z+.33,y-.91,d+.10,.74,.19)
    for s in [-1,1]:
        half=(2.87-w)/2
        box(key,'Umber',a,s*(w+half),13.55,(y-1.1)/2,2*half,.93,-1.1-y)
    # spandrels behind the voussoirs
    for j in range(12):
        l=j*pi/12;h=l+pi/12
        xy=[(w*cos(t),y+w*sin(t)) for t in (l,h)]
        facade(key,'Ochre',a,0,13.35,xy+[(xy[1][0],-1.1),(xy[0][0],-1.1)],.79)
    if small:
        for j in range(-1,2):
            arc(key,'Umber',a,j*.88,13.13,y+.06,.377,.475,.44,0,pi,5)
        for x in [-1.32,-.44,.44,1.32]:
            box(key,'Shale',a,x,13.4,y-.44,.15,.34,1.01)
        box(key,'Ochre',a,0,13.46,y-1.19,2.97,1.15,.54,.035 if detail else 0)
        box(key,'Rose',a,0,13.56,y-.935,3.14,1.14,.16)
    else:
        for x in [-1.34,0,1.34]:
            box(key,'Shale',a,x,12.94,-4.18,.21,.34,2.76)
        box(key,'Umber',a,0,12.87,-5.1,4.2,.64,.37)
    if detail:trim(i,key,a,small,w,y,z)
def underside():
    cyl('Arcades/Recess','Throat',0,0,[(-5.41,11.72),(-4.6,12.35),(-2.21,12.75),(-1,13.65)],96)
    cyl('Supports/Inner','Shale',0,0,[(-10.06,3.04),(-8.48,6.13),(-6.44,10.66),(-4.94,12.02)],64)
    for j,(r,ry,y,h,n) in enumerate([(12.8,12.34,-4.87,.72,40),(12.32,11.7,-5.58,.94,40),(11.67,10.28,-6.5,.68,40),(10.6,8.93,-7.15,.64,32),(9,7.1,-7.76,.84,32),(7.3,5.7,-8.57,.74,24),(5.9,4.5,-9.22,.91,24)]):
        for k,(a,b) in enumerate(pairs(edges(n,.094*j,.1))):
            r1=r+rng.uniform(-.08,.08)
            loft('Supports/Tier_%02d'%j,'Umber' if j<3 else 'Shale',[[radial(t,rr,yy) for t,rr in [(a+.001,R),(b-.001,R),(b-.001,R-1.4),(a+.001,R-1.4)]] for R,yy in [(ry,y-h),(r1,y)]])
    for i in range(16):
        a=(i+.5)*TAU/16
        k='Supports/Spur_%02d'%i
        tip=-5.95-(i*7%6)*.32
        box(k,'Ochre',a,0,13.35,(-2.3+tip)/2,.5,.67,-tip-2.3,0,.07)
        pole(k,'Rose',a,0,13.35,[(tip-.53,.18),(tip-.48,.215),(tip,.215)])
        box(k,'Umber',a,0,13.4,-3.12,.86,1.08,2,.02,.12)
        box(k,'Rose',a,0,13.47,-3.94,.87,1.1,.21)
        # radial braces, seen from below
        for j in range(3):
            box(k,'Ochre' if j==0 else 'Umber',a,0,11.54-2.18*j,-6.05-j*1.02,.68+.19*j,2.5,1.42,.045 if detail else 0,.09)
    for j,(y,r,h,n) in enumerate([(-9.35,4.8,1.15,16),(-10.23,3.82,1.46,14),(-11.48,2.42,1.45,10),(-12.66,1.35,1.24,8),(-13.52,.77,.84,7)]):
        cyl('Finial/Core','Shale',0,0,[(y-h,.61*r),(y,.88*r)],n*2)
        for a,b in pairs(edges(n,j*.2,.1)):
            lo=y-h-rng.uniform(-.12,.26)
            loft('Finial/Teeth_%d'%j,'Umber' if j<2 else 'Shale',[[radial(t,R*f,H) for t,f in [(a+.002,1),(b-.002,1),(b-.002,.58),(a+.002,.58)]] for R,H in [(r*.72,lo),(r,y)]])

def ruins():
    for sign in (1,-1):
        angle=sign*rad(87); k='Ruins/Oculus_'+('East' if sign>0 else 'West')
        z=13.38
        arc(k,'Chalk',angle,0,z-.38,1.55,.981,1.38,.8,0,TAU,16,.02)
        for s in (1,-1):
            x=1.54*s
            box(k,'Rose',angle,x,z,.31,1.07,1.12,.73,.05,.085)
            box(k,'Chalk',angle,x,z,1.1,.8,.9,.96,.048,.06)
            box(k,'Rose',angle,x,z,1.64,.91,1.01,.21,.035)
            facade(k,'Rose',angle,0,z-.35,[(s*1.12,1.57),(s*1.88,1.57),(s*.77,2.87),(s*.41,2.83)],.71)
        box(k,'Chalk',angle,0,z,2.93,1.92,1.01,.26,.044,.054)
        box(k,'Ochre',angle,0,z,.13,2.86,.93,.39)
        pivot(k,radial(angle,z,0),-sign*rad(36))
        k='Ruins/Rail_'+('East' if sign>0 else 'West')
        for j in range(4):
            a=sign*rad(99.25+j*8.55)
            arc(k,'Chalk',a,0,z-.21,.73,.813,1.02,.45,0,pi,7,.012 if detail else 0)
            box(k,'Chalk',a,0,z,1.78,2.06,.64,.22,.03)
            box(k,'Rose',a,0,z,.092,2.03,.57,.25)
            s=sign*.992
            box(k,'Rose',a,s,z,.58,.342,.53,.99)
            box(k,'Chalk',a,s,z,.99,.447,.62,.17)
        a=sign*rad(132.3);k='Ruins/Spire_'+('East' if sign>0 else 'West')
        box(k,'Rose',a,0,z,.336,1.83,1.64,.89,.054,.165)
        box(k,'Chalk',a,0,z,1.34,1.43,1.32,1.21,.052,.095)
        for j in range(3):
            h=[2.89,4.04,4.72][j]+(.16 if sign==1 else -.1)
            box(k,'Chalk',a,sign*(j-1)*.54,z,(1.9+h)/2,.532,.84,h-1.90,.06,.085)
        for j in range(2):
            a=sign*rad(141+j*14)
            for h in [.12,.64]:box(k,'Rose',a,0,z,h,3.31,.48,.18,.022)
            for s in (-1,0,1):box(k,'Rose',a,s*1.09,z,.37,.19,.37,.54)
        box(k,'Chalk',sign*rad(147),0,z,.89,.67,.76,1.97,.05,.084)
def flags():
    for i,degrees in enumerate([29,-28,75,-78,154,-150]):
        a=rad(degrees);z=15.14;key='Banners/Standard_%02d'%i
        box(key,'Iron',a,0,14.86,-.77,2.53,.27,.48)
        tube(key,'Brass',[(radial(a,z,-.72,x),.064) for x in (-1.24,1.24)],8)
        for x in [-1.18,-.53,.53,1.18]:
            pole(key,'Gold',a,x,z,[(-.94,.054),(-.57,.065),(-.49,.023)])
        h=4.03 if i in (0,4) else 3.47
        cloth(key,a,z,h,i)
def cloth(key,a,z,h,idx):
    # One watertight panel with gold selvage, shallow folds and a torn hem.
    xs=[-.49,-.43,-.31,-.165,-.092,-.05,.045,.168,.28,.43,.49]
    steps=[0,.055,.34,.58,.78,.96,1]
    bottom=[.19,.14,.0,.12,.08,.18,.26,.41,.36,.54,.47]
    if idx%2:bottom.reverse()
    def wave(x):return .054*sin(x*6+.7)+.019*sin(12*x)
    def xyz(x,y,offset):return radial(a,z+wave(x)+(-y-.68)*.051+offset,y,x)
    rows=[[(x,-.68-t*(h-bottom[n])-.12*(1-t)*cos(3*x)) for n,x in enumerate(xs)] for t in steps]
    v=[xyz(x,y,s) for s in [-.026,.006] for row in rows for x,y in row]
    f=[];colorset=[]
    w=len(xs);n=w*len(rows)
    def face(q,m):f.append(q);colorset.append(m)
    for j in range(len(steps)-1):
        for i in range(w-1):
            p=j*w+i
            q=[p,p+1,p+w+1,p+w]
            c='Gold0' if i in (0,w-2) or j==len(steps)-2 else ('Silk0' if i in (2,3) else 'Velvet0')
            face(q,c);face([t+n for t in q[::-1]],c)
    boundary=list(range(w))+list(range(2*w-1,n,w))+list(range(n-2,n-w-1,-1))+list(range(n-w*2,0,-w))
    for i,j in zip(boundary,boundary[1:]+boundary[:1]):face([j,i,i+n,j+n],'Gold0')
    put(key,'Velvet0',v,f);assets[key][-1]['labels']=colorset
    # Embroidery follows the cloth in depth. Sink the back face of the emblem into the weave.
    loops=[]
    for m in range(16):
        t=TAU*m/16
        loops.append([xyz(r*cos(t),-2.14+1.36*r*sin(t),s) for r,s in [(.24,-.016),(.278,-.016),(.278,.029),(.24,.029)]])
    put(key,'Gold0',list(chain.from_iterable(loops)),[[i*4+j,i*4+(j+1)%4,(i+1)%16*4+(j+1)%4,(i+1)%16*4+j] for i in range(16) for j in range(4)])
    for y in (-1.69,-2.59):
        prism(key,'Gold0',[xyz(x,b,-.016) for x,b in [(0,y+.115),(.078,y),(0,y-.115),(-.078,y)]],radial(a,.047,0))
    for x in (-1.17,1.17,-.416,.416):
        box(key,'Brass0',a,x,z-.135,-.742,.121,.481,.148,.018)
def trim(i,key,a,small,w,y,z):
    saved=rng.getstate()
    rng.seed(800+i)
    # coursed ashlar follows the spring line and intrados
    k='Arcades/Masonry_%02d'%i
    R=w+(.44 if small else .465)
    start=y-.19
    for row in range(5):
        y0=start+(-1.24-start)*row/5
        y1=start+(-1.24-start)*(row+1)/5
        def cut(t):return sqrt(max(0,R**2-max(0,t-y)**2))
        for side in [-1,1]:
            a0=cut(y0);a1=cut(y1)
            end=2.833
            if min(a0,a1)>end-.05:continue
            n=max(1,round((end-min(a0,a1))/1.01+rng.uniform(-.22,.22)))
            bounds=[(a0,a1)]
            for j in range(1,n):
                mid=(end-max(a0,a1))*(j+rng.uniform(-.18,.18))/n+max(a0,a1)
                bounds.append((mid,mid))
            bounds.append((end,end))
            for ((u,v),(p,q)) in pairs(bounds):
                pts=[(side*u,y0),(side*p,y0),(side*q,y1),(side*v,y1)]
                facade(k,'Rose' if row>2 else 'Ochre',a,0,14.025,pts,.31+rng.uniform(-.023,.023),.026)
    for side in (-1,1):
        box(k,'Ochre',a,side*(w+(.24 if small else .26)),z+.35,y-.039,.59,.81,.16,.019)
        box(k,'Umber',a,side*2.58,13.74,y-.654,.47,.59,.88,.03,.035)
    if small:
        for x in [-1.32,-.44,.44,1.32]:
            for h in (.01,-.84):
                box(k,'Ochre',a,x,13.41,y+h,.22,.435,.145,.018)
        for j in [-1,0,1]:
            box(k,'Ochre',a,.94*j,13.96,y-1.205,.923,.34,.47,.035)
        for j in [-1,1]:
            x=j*1.05
            box(k,'Umber',a,x,12.73,-5.7,.55,1.25,1.29,.052,.055)
            box(k,'Rose',a,x,12.79,-6.27,.56,1.3,.13,.018)
        box(k,'Umber',a,0,12.87,-5.095,3.18,1.28,.41,.044,.04)
    else:
        for x in [-1.34,0,1.34]:
            for h in [-3.06,-4.73]:
                box(k,'Umber',a,x,13,h,.38,.47,.18,.017)
        for j in [-1,1]:
            arc(k,'Shale',a,.665*j,12.83,-3.08,.56,.693,.312,0,pi,7,.009)
        pole(k,'Rose',a,0,13.59,[(-7.46,.17),(-7.25,.21),(-7.06,.21),(-6.93,.294),(-3.66,.294),(-3.5,.31)],6)
        box(k,'Shale',a,0,13.59,-3.19,.28,.32,1.04)
        box(k,'Umber',a,0,13.59,-2.73,.39,.43,.24,.032)
        for h in [-6.92,-5.21,-3.71]:
            box(k,'Ochre',a,0,13.59,h,.592,.608,.145,.017,.046)
    rng.setstate(saved)
def pivot(key,center,angle):
    for s in assets[key]:
        v=[]
        for p in s['v']:
            dx,dy,dz=vsub(p,center)
            v.append((center[0]+dx*cos(angle)+dz*sin(angle),p[1],center[2]+dz*cos(angle)-dx*sin(angle)))
        s['v']=v
def heap(k,c,p,r,h,n=6):
    # Low-poly crown, buried at the base
    x,y,z=p; angle=rng.random()*TAU
    ring=[(x+r*sin(angle+i*TAU/n)*rng.uniform(.79,1.15),y+h*rng.uniform(.19,.55),z+r*cos(angle+i*TAU/n)*rng.uniform(.85,1.1)) for i in range(n)]
    v=ring+[(x,y+h,z),(x,y-h*.52,z)]
    put(k,c,v,[[i,(i+1)%n,n] for i in range(n)]+[[(i+1)%n,i,n+1] for i in range(n)])
def shoot(k,c,pos,dir,h,spread,width):
    dx,dz=sin(dir),cos(dir)
    def at(t,out,side):return(pos[0]+out*dx+side*dz,pos[1]+t*h,pos[2]+out*dz-side*dx)
    put(k,c,[at(-.08,0,0),at(.36,spread*.24,-width*.55),at(.36,spread*.24,width*.55),at(1,spread,0),at(.47,spread*.44,0)],
        [[0,1,4],[4,1,3],[4,3,2],[0,4,2],[0,2,1],[1,2,3]])
def grove(k,p,r,n=8):
    for i in range(n):
        a=TAU*i/n+rng.uniform(-.2,.2)
        b=rng.uniform(.12,.94)
        u=radial(a,r*b*.45,0)
        x=tuple(i+j for i,j in zip(u,p))
        shoot(k,rng.choice(['Ivy','Grass','Lime']),x,a,r*(1.36-b)*rng.uniform(.55,1.33),r*b,r*rng.uniform(.16,.34))
def vines():
    # Multiple distinct silhouettes, fixed to the coping and underside
    for j,t in enumerate([-69,-54,-37,-14,10,34,62,80,101,126,143,168,193,215,237,265]):
        a=rad(t);r=15.126;k='Roots/Cascade_%02d'%j;g='Greenery/Spill_%02d'%j
        for side in [-1,1]:
            height=rng.uniform(1.1,3.6)
            if j%3==0:height*=1.27
            x=side*rng.uniform(.16,.39)
            pt=[(radial(a,13.34,-.115,x),.105),(radial(a,14.25,.111,x),.13),
                (radial(a,14.96,.067,x*.58),.117),(radial(a,r,-.18,x*.61),.11)]
            for r0 in range(1,7):
                l=r0/6
                pt.append((radial(a,r+.101*sin(4*l+j),-.18-height*l,x*(l+.61)+.15*sin(l*10)),.108-.098*l))
            tube(k,'Bark',pt,5)
            for u in (3,5,7):
                base=pt[u][0]
                tube(k,'Bark',[(base,.061),(tuple(i+j for i,j in zip(base,radial(a,.05,-.28,.21*side))),.041),
                     (tuple(i+j for i,j in zip(base,radial(a,-.083,-.71,.25*side))),.008)],4)
            if j%4!=3:
                for i in range(15 if side==1 else 8):
                    l=i/16
                    b=3+int(l*6)
                    point=mix(pt[b][0],pt[b+1][0],l*6-int(l*6))
                    size=rng.uniform(.135,.24)*(1.23-l)
                    heap(g,'Ivy' if i>3 else 'Grass',point,size,size*.98,5)
                    if i%2==0:
                        shoot(g,'Grass',point,a+i,-size*1.7,size,size*.85)
        for q in range(11):
            b=rng.uniform(13.25,14.99)
            off=rng.uniform(-.91,.91)
            heap(g,rng.choice(['Grass','Ivy']),radial(a,b,-.045,off),rng.uniform(.17,.46),rng.uniform(.215,.394))
        grove(g,radial(a,14.45,-.064),.39,11)
    for j in range(16):
        k='Roots/Tendril_%02d'%j
        a=(j+.5)*TAU/16;r=rng.uniform(8.6,11.9);d=rng.uniform(1.13,2.64)
        y=-6.3-(11.9-r)*.58
        path=[]
        for q in range(11):
            t=q/10
            path.append((radial(a,r-.38*sin(t*4),y+.3-d*4*t*(1-t),2.88*t-1.3),.055+.024*cos(7*t)))
        tube(k,'Bark',path,5)
        for side in [-1,1]:
            if j%3==1 and side==1:continue
            b=path[5+side][0]
            knots=[(tuple(u+v for u,v in zip(b,radial(a,.12*sin(i*2),-d*.085*i,side*(i*.066+.19*sin(i))))),.065-.0093*i) for i in range(7)]
            tube(k,'Bark',knots,4)
            if j%2==0:
                for ii,(p,w) in enumerate(knots[:-1]):
                    heap('Greenery/Pendants','Ivy',p,3.5*w,4.5*w,5)
    for j in range(8):
        a=(2*j+.5)*TAU/16
        k='Roots/Swag_%02d'%j
        seq=[(radial(a,13.24+sin(t*pi)*.29-.94*t,-4.44-1.76*sin(t*pi),4.92*t),.067) for t in [q/12 for q in range(13)]]
        tube(k,'Bark',seq,5)
def trim_ruins():
    for sign in (1,-1):
        a=sign*rad(132.3)
        k='Ruins/Relics_'+('East' if sign==1 else 'West')
        box(k,'Chalk',a,0,13.38,1.87,1.66,1.46,.19,.04,.054)
        for j in range(3):
            h=[2.89,4.04,4.72][j]+(.16 if sign==1 else -.1)
            x=sign*(j-1)*.54
            for s in (-1,1):
                z=13.38+s*.417
                pts=[(-.076,h-.68),(.074,h-.68),(.074,h-.415),(0,h-.29),(-.076,h-.415)]
                facade(k,'Umber',a,x,z,pts,s*.021)
                for q in range(2):
                    r=rng.uniform(.02,.075)
                    u=x+rng.uniform(-.16,.16)
                    v=rng.uniform(2,h-.25)
                    facade(k,'Ochre',a,u,z,[(0,v),(-r,v+.63*r),(.28*r,v+1.34*r),(.91*r,v+r)],s*.012)
            box(k,'Rose',a,x,13.38,2.16,.545,.865,.057)
        # abutment between the rotated oculus and the first railing
        a=rad(96)*sign
        box(k,'Rose',a,0,13.97,.19,.89,1.82,.49,.035,.09)
        box(k,'Chalk',a,0,13.95,1.006,.64,1.49,1.16,.045,.07)
        box(k,'Chalk',a,0,13.94,1.654,.79,1.69,.22,.04,.05)
        for j in range(8):
            angle=sign*rad(130+j*.46)
            heap('Greenery/SpireIvy','Ivy',radial(angle,12.72,.23+j*.218,-.17*sign),.355-j*.012,.32)
        for i in range(8):
            a=sign*rad(164+1.62*i)
            box(k,'Rose',a,0,rng.uniform(11.7,13.81),.032,rng.uniform(.32,.72),rng.uniform(.4,.86),rng.uniform(.18,.43),.032,.055)
    for i,t in enumerate([34,40,69,75,82,105,114,139,210,236,262,275,292,310,330]):
        a=rad(t)
        for j in range(1+i%3):
            r=rng.uniform(10.7,13.2)
            w=rng.uniform(.47,1.45)
            key='Ruins/Fallen_%02d'%i
            box(key,'Rose' if i%3==1 else 'Chalk',a+rng.uniform(-.04,.04),0,r,.015,w,.52*w,.14+w*rng.uniform(.12,.46),.036,.097)
            grove('Greenery/Rubble',radial(a,r-.28,-.095,w*.43),.225)
def scatter():
    rng.seed(30583)
    trim_ruins()
    # Turf mottling. Keep both approaches and the entire playing disk clear.
    for i in range(340):
        t=rng.uniform(.237,pi-.26)+pi*(i%2)
        r=rng.uniform(9.29,13.94)
        k='Greenery/Turf_%02d'%int(t*12/TAU)
        h=rng.uniform(.24,.72)
        heap(k,rng.choice(['Grass','Grass','Lime']),radial(t,r,-.078),min(h*1.15,r-9.04),rng.uniform(.042,.089),7)
        if i%2==0:grove(k,radial(t,r,-.07),rng.uniform(.13,.32),rng.randint(5,11))
        if i%9==0:
            for j in range(4):
                p=radial(t,r+rng.uniform(-.175,.175),-.104,rng.uniform(-.39,.39))
                h=rng.uniform(.124,.22)
                tube('Greenery/Daisies','Ivy',[(p,.014),((p[0],h,p[2]),.007)],3)
                heap('Greenery/Daisies','Petal',(p[0],h,p[2]),rng.uniform(.051,.092),.049)
                if j==1:heap('Greenery/Daisies','Pollen',(p[0],h+.04,p[2]),.032,.023,4)
    for i in range(100):
        t=rng.uniform(.2,pi-.21)+pi*(i%2)
        r=rng.uniform(9.55,13.72)
        w=rng.uniform(.075,.22)
        heap('Ruins/Scree',rng.choice(['Chalk','Rose']),radial(t,r,-.068),w,w*.7,5)
    vines()
def buttresses():
    rng.seed(715)
    for j in range(16):
        a=TAU*(j+.5)/16
        k='Supports/FlyingRib_%02d'%j
        # sloped vault braces, a saddle and flanking stringers
        for i,(r0,r1,b,t) in enumerate([(5.05,7.17,-10.47,-9.52),(7.17,9.68,-9.52,-8.22),(9.68,12.19,-8.22,-6.95)]):
            w=.76 if j%2 else 1.05
            loft(k,'Ochre' if j%2==0 else 'Umber',[[radial(a,r,y+dy,x) for x,dy in [(-w/2,.12),(-w/2+.12,0),(w/2-.12,0),(w/2,.12),(w/2,1.02),(-w/2,1.02)]] for r,y in [(r0-.018,b),(r1+.021,t)]])
        if j%2==0:
            for r,y in [(5.7,-10.27),(11.65,-7.33)]:
                box(k,'Rose',a,0,r,y+.14,1.15,.64,.91,.024,.14)
                pole(k,'Ochre',a,0,r,[(y-.71,.237),(y-.53,.325),(y-.26,.325),(y-.21,.404)],8)
            for s in [-1,1]:
                x=s*.327
                tube(k,'Shale',[(radial(a,r,y+.026,x),.096) for r,y in [(5.4,-10.31),(7.17,-9.52),(9.68,-8.22),(11.75,-7.17)]],5)
        if j%3!=0:
            r=4.51
            tip=rng.uniform(-12.55,-11.18)
            k='Finial/Drop_%02d'%j
            pole(k,'Shale',a,0,r,[(tip,.241),(tip+.15,.337),(-10.12,.416),(-9.42,.531)],6)
            pole(k,'Umber',a,0,r,[(tip+.23,.358),(tip+.52,.39)],6)
            if j%2:
                tube('Roots/KeystoneRunners','Bark0',[(radial(a,r+.384,-10.03-q*.229,.15*sin(q)),.036) for q in range(8)],4)
                for q in range(8):
                    heap('Greenery/KeystoneIvy','Ivy',radial(a,r+.384,-10.03-q*.229,.15*sin(q)),.32-q*.029,.285-q*.019)
    for i in range(9):
        a=i*TAU/9
        tip=-13.15-(i*5%7)*.21
        k='Finial/Lancets'
        pole(k,'Umber' if i%2 else 'Shale',a,0,1.61,[(tip,.19),(tip+.47,.315),(-11.1,.478)],5)
        box(k,'Ochre',a,0,1.95,-11.93,.23,.22,1.03,.026)
    cyl('Finial/Pendant','Shale2',0,0,[(-15.52,.13),(-15.08,.53),(-13.42,.83)],7)
    # a few hand-placed accents along the broken parapet and approaches
    for i,deg in enumerate([47,62,71,103,115,123,142,219,234,247,257,278,292,300,318,329]):
        a=rad(deg)
        r=rng.uniform(10.61,12.72)
        for j in range(rng.randrange(2,5)):
            x=rng.uniform(-.63,.63)
            box('Ruins/Fragments_%02d'%(i//4),'Chalk',a,x,r+j*.43,-.042,rng.uniform(.4,1.23),.4,rng.uniform(.118,.23),.015,.086)
        grove('Greenery/Sedges',radial(a,r,-.084,.61),rng.uniform(.28,.48),10)

def cam(pos,target,width,ortho=False):
    return dict(eye=pos,target=target,width=width,ortho=ortho)
def build(mode):
    global assets,rng,detail
    rng=random.Random(58);assets={};detail=mode!='block'
    paving();rim()
    for i in range(16):sector(i)
    underside();ruins();flags()
    if detail:
        scatter()
        buttresses()
    cams=dict(Hero=cam((0,10.6,48),(0,-3.85,0),40.3),
        Plan=cam((0,68,0),(0,0,0),36,True),Elevation=cam((0,0,58),(0,-5.28,0),40.2,True),
        Below=cam((0,-62,0),(0,0,0),36,True),Reverse=cam((-32,18,-38),(0,-4.82,0),42.2),
        Sector=cam((7,-4.9,26),(2.9,-3.46,13.45),15.55),Undercroft=cam((-26,-25,34),(0,-2.98,0),50.6))
    return dict(groups=assets,colors=colors,cameras=cams,gray=mode=='block')
def save(data,path):
    path.write_text(json.dumps(data,separators=(',',':')))
if __name__=='__main__':
    mode=sys.argv[1];d=HOME/mode;d.mkdir(exist_ok=False)
    data=build(mode)
    save(data,d/'source.json')
    print(len(assets),sum(len(g) for g in assets.values()),sum(len(f)-2 for g in assets.values() for s in g for f in s['f']))

