"""Bake a small reusable material atlas, top-left UV in the GLB, bottom-left in Maya."""
import numpy as np,math,random,hashlib
from scipy.ndimage import zoom
from pathlib import Path
from PIL import Image

def tile(i):
    y,x=np.indices((256,256))/255
    rng=np.random.default_rng(5800+i)
    def noise(n):
        return zoom(rng.uniform(-1,1,(n,n)),256/n,order=1)
    n=noise(6)*.052+noise(13)*.035+noise(28)*.021+noise(64)*.008+noise(128)*.003
    value=.906+.078*(1-y)+n
    value+=.064*np.exp(-((y-.059)/.026)**2)-.141*np.exp(-((1-y)/.158)**2)
    value-=.064*np.exp(-np.minimum(x,1-x)*13)
    def stroke(points,w,tone,highlight=.0):
        for (u,v),(s,t) in zip(points,points[1:]):
            dx,dy=s-u,t-v
            a=np.clip(((x-u)*dx+(y-v)*dy)/(dx*dx+dy*dy),0,1)
            d=np.hypot(x-u-a*dx,y-v-a*dy)
            r=np.maximum(.001,w*(1-.32*a))
            value[:]+=tone*np.exp(-(d/r)**2)
            if highlight:
                value[:]+=highlight*np.exp(-((d-r*1.44)/(.72*r))**2)*(y>v+a*dy)
            w*=.76
    if i in (0,2,4,6,9,12):
        path=[(.06,.006),(.203,.175),(.262,.182),(.37,.324),(.362,.389),(.489,.57),(.502,.689),(.569,.746)]
        if i in (2,6):path=[(1-u,v) for u,v in path]
        if i in (4,12):path=[(u,1-v) for u,v in path]
        stroke(path,.009,-.33,.115)
        p,q=path[3];stroke([(p,q),(p+.129,q-.053),(p+.237,q-.037),(p+.321,q-.086)],.0045,-.23,.095)
    if i in (0,3,7,10):
        stroke([(.903,.998),(.837,.783),(.77,.74),(.759,.642),(.665,.55)],.0073,-.36,.126)
    if i==0:
        stroke([(.689,0),(.594,.113),(.55,.118),(.409,.288),(.36,.315)],.009,-.39,.12)
        stroke([(.592,.106),(.63,.183),(.766,.23),(.811,.287)],.005,-.29,.09)
        stroke([(.966,.413),(.877,.554),(.796,.586),(.697,.747),(.566,.786)],.012,-.41,.14)
    if i==11:
        for r in [.178,.26]:
            value+=.18*np.exp(-((abs(x-.5)+abs(y-.5)-r)/.013)**2)
            value-=.21*np.exp(-((abs(x-.5)+abs(y-.513)-r)/.014)**2)
    if i==14:
        value[:]=.93+n*.5
        for j in range(8):
            value+=.06*np.sin(x*24+j+y*4)*np.exp(-((x-j*.13+.035*np.sin(y*5+j))/.053)**2)
    if i==15:value[:]=1
    for j in range(0 if i==15 else 19):
        a,b=rng.uniform(.064,.94,2);r=rng.uniform(.004,.016)
        f=np.abs(x-a+.48*(y-b))+abs(y-b)*1.2
        value-=rng.uniform(.042,.185)*np.exp(-(f/r)**2)
    warm=0 if i==15 else (1-y)*.047
    rgb=np.stack([value+warm,value,value-warm*.82],-1)
    return np.clip(rgb*255,0,255).astype('u1')

def bake(path):
    art=np.vstack([np.hstack([tile(i+j) for j in range(4)]) for i in range(0,16,4)])
    Image.fromarray(art).resize((512,512),Image.Resampling.LANCZOS).save(path,optimize=True)

def paint(scene):
    # Per-shell local coordinates. Reserve tiles 0..3 exclusively for four focal faces.
    hero={'GreatStone':0,'West':1,'East':2,'Heart':3}
    groups=scene['groups'];counts={}
    for k,parts in groups.items():
        if not k.startswith(('FrontArch/','FrontStone/','FrontCrown/','FrontRoot/','FrontBase/')):continue
        for j,b in enumerate(parts):
            p=np.asarray(b['v']);mn=p.min(0);q=(p-mn)/np.maximum(np.ptp(p,axis=0),1e-6)
            shade=.862+.127*q[:,1]+.074*q[:,2]
            height=np.clip((-p[:,1]-1.25)/5.1,0,1)
            b['tint']=np.round(shade[:,None]*[1.025,1.01,1.014]+height[:,None]*[-.081,-.012,.071],5).tolist()
            uv=[]
            for f,ids in enumerate(b['f']):
                xyz=p[ids];center=xyz.mean(0)
                n=np.cross(xyz-center,np.roll(xyz,-1,axis=0)-center).sum(0)
                axis=np.argmax(np.abs(n))
                proj=q[ids][:,[(2,1),(0,2),(0,1)][axis]]
                proj[:,1]=1-proj[:,1]
                idx=4+int(hashlib.sha1((k+str(j)).encode()).hexdigest()[:6],16)%6
                if k.startswith('FrontCrown/') and f==1:idx=hero.get(k.split('/')[-1],idx)
                if k.startswith('FrontRoot'):idx=14
                if k.startswith('FrontBase'):idx=12+j%2
                if k=='FrontArch/Piers' and j%5==4 and axis==2:idx=11
                if k=='FrontArch/Vault' and j==5 and f==1:idx=10
                if not np.isfinite(proj).all():raise ValueError(k)
                counts[idx]=counts.get(idx,0)+1
                uv.append(np.round((proj*.934+.033+[idx%4,idx//4])/4,7).tolist())
            b['uv']=uv
    return counts
