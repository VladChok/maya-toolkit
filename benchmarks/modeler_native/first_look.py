"""Blind first-proposal comparison only. Rasterize the same evaluated throne and the two
actual pre-write polygon buffers. No Maya writes, inference, scene edits or trial grades.
"""
import json,sys,math,secrets,zipfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from modeler_lab.plan import LAB,save,require,pin,digest,encode,PINS
from modeler_lab.capture import pose
from modeler_lab.clearance import projected
from modeler_mesh import validate


def read(f):
    return json.loads(f.read_bytes())


def project(mesh,name,close):
    mat,width=pose(name)
    basis=np.asarray(mat).reshape(4,4)[:3,:3]
    px=np.asarray(mesh['vertices'])@basis.T
    if close:
        centre=np.array([0.,60.,5.])@basis.T
        width=25
    else:
        x,y,_=PINS['views'][name]['view_center']
        centre=[x,-y]
    px[:,0]=(px[:,0]-centre[0])*1440/width+720
    px[:,1]=(px[:,1]-centre[1])*1440/width+720
    return px


def draw(mesh,name,close,zbuf,color):
    pts=project(mesh,name,close)
    vertices=np.array(mesh['vertices'])
    for tri in mesh['triangles']:
        a,b,c=pts[tri]
        u,v=b-a,c-a
        det=u[0]*v[1]-u[1]*v[0]
        if det<=1e-8:
            continue
        x0,x1=max(0,math.floor(min(a[0],b[0],c[0]))),min(1440,math.ceil(max(a[0],b[0],c[0])))
        y0,y1=max(0,math.floor(min(a[1],b[1],c[1]))),min(1440,math.ceil(max(a[1],b[1],c[1])))
        if x1<=x0 or y1<=y0:
            continue
        yy,xx=np.ogrid[y0:y1,x0:x1]
        xx,yy=xx+.5-a[0],yy+.5-a[1]
        s=(xx*v[1]-yy*v[0])/det
        t=(yy*u[0]-xx*u[1])/det
        z=a[2]+s*u[2]+t*v[2]
        tile=zbuf[y0:y1,x0:x1]
        inside=(s>=-1e-8)&(t>=-1e-8)&(s+t<=1+1e-8)&(z>tile)
        tile[inside]=z[inside]
        p,q,r=vertices[tri]
        normal=np.cross(q-p,r-p)
        normal/=np.linalg.norm(normal)
        value=62+145*max(0,normal@[-.52,.61,.59])+45*max(0,normal@[.92,.16,.33])
        color[y0:y1,x0:x1][inside]=np.clip(value*np.array([.967,.982,1]),0,255)


def create():
    base=LAB/'run-02'
    dest=LAB/'blind-art'
    dest.mkdir()
    src={}
    proposal={}
    for arm in 'AB':
        folder=base/arm
        item=read(folder/'proposal-1.json')
        trace=read(folder/'trial.json')
        require(digest(encode(item))==trace['events'][0]['input_sha256'],'PAYLOAD')
        f=folder/'view-1/evaluated.json'
        require(trace['captures'][0]['files'][f.name]==pin(f),'SOURCE_DRIFT')
        src[arm]=read(f)['source']
        require(validate(item['mesh'])['ok'],'MESH')
        proposal[arm]=projected(item['mesh'])
    require(src['A']==src['B'],'DIFFERENT_SOURCE')
    order=list('AB')
    secrets.SystemRandom().shuffle(order)
    save(dest/'private-key.json',dict(zip('XY',order)))
    out=dest/'views'
    out.mkdir()
    font=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',22)
    bold=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',30)
    for name,close in [('front',True),('three_quarter',True),('front',False),('side',True),('rear',False),('front',2),('three_quarter',2)]:
        result=Image.new('RGB',(1528,884),'#151a21')
        label=ImageDraw.Draw(result)
        label.text((34,28),'THREE TONGUES OF FLAME',fill='#f1f4f7',font=bold)
        label.text((1494,35),'FIRST PROPOSALS   /   '+name.replace('_',' ').upper()+('   /   CREST' if close==2 else '   /   DETAIL' if close else ''),
                   fill='#b5c3d0',font=font,anchor='ra')
        depth=np.full((1440,1440),-np.inf)
        rgb=np.full((1440,1440,3),42,dtype='uint8')
        if close!=2:
            draw(src['A'],name,close,depth,rgb)
        for i,arm in enumerate(order):
            tile=rgb.copy()
            combined=depth.copy()
            draw(proposal[arm],name,close,combined,tile)
            if close and close!=2:
                # Soft contact darkening on the supporting surface only, equal in both renders.
                from scipy.ndimage import gaussian_filter
                visible=combined>depth
                occlusion=gaussian_filter(visible.astype(float),sigma=18)
                tile[~visible]=(tile[~visible]*(1-.62*occlusion[~visible,None])).astype('uint8')
            im=Image.fromarray(tile[::-1]).resize((720,720),Image.Resampling.LANCZOS)
            x=34+740*i
            result.paste(im,(x,86))
            label.text((x+360,818),'XY'[i],anchor='ma',fill='#f4c883',font=bold)
        result.save(out/(name+('_crest' if close==2 else '_detail' if close else '')+'.png'))
    with zipfile.ZipFile(dest/'First-proposals-XY.zip','x') as z:
        for f in sorted(out.glob('*.png')):
            z.writestr(zipfile.ZipInfo(f.name),f.read_bytes())
    with zipfile.ZipFile(dest/'First-proposals-XY.zip') as z:
        require(len(z.namelist())==7 and z.testzip() is None,'ZIP')
    print(pin(dest/'First-proposals-XY.zip'))


if __name__=='__main__':
    create()
