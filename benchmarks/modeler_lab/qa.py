"""Independent controller QA on Maya-evaluated triangles. Approximate contact at pixel centres."""
import math
from .clearance import measure
from .capture import pose
from .plan import VIEWS, PINS, require, save


def raster(mesh,view,near=True,scale=None):
    import numpy as np
    matrix,width=pose(view)
    points=np.asarray(mesh['vertices'],dtype=np.float64)
    basis=np.asarray(matrix).reshape((4,4))[:3,:3]
    uvz=points@basis.T
    x,y,_=PINS['views'][view]['view_center']
    uvz[:,0]=(uvz[:,0]-x)*1200/width+600
    uvz[:,1]=(-uvz[:,1]-y)*1200/width+600
    if scale:
        uvz[:,0]=points[:,0]*40+300
        uvz[:,1]=(71-points[:,1])*40
    depth=np.full((880,600) if scale else (1200,1200),-np.inf)
    for tri in mesh['triangles']:
        a,b,c=uvz[tri]
        u,v=b-a,c-a
        det=u[0]*v[1]-u[1]*v[0]
        if abs(det)<1e-9:
            continue
        x0=max(0,math.floor(min(a[0],b[0],c[0])))
        x1=min(depth.shape[1],math.ceil(max(a[0],b[0],c[0])))
        y0=max(0,math.floor(min(a[1],b[1],c[1])))
        y1=min(depth.shape[0],math.ceil(max(a[1],b[1],c[1])))
        if x1<=x0 or y1<=y0:
            continue
        yy,xx=np.ogrid[y0:y1,x0:x1]
        xx=xx+.5-a[0]
        yy=yy+.5-a[1]
        s=(xx*v[1]-yy*v[0])/det
        t=(yy*u[0]-xx*u[1])/det
        inside=(s>=-1e-9)&(t>=-1e-9)&(s+t<=1+1e-9)
        z=a[2]+s*u[2]+t*v[2]
        tile=depth[y0:y1,x0:x1]
        np.maximum(tile,z if near else -z,out=tile,where=inside)
    return depth if near else -depth


def assess(folder,meshes):
    import numpy as np
    from PIL import Image
    source,crest=meshes['source'],meshes.get('crest')
    views={}
    for name in VIEWS:
        base=raster(source,name)
        mask=np.isfinite(base)
        require(mask.any(),'EMPTY_PROJECTION')
        visible=changed=0
        if crest:
            actual=raster(crest,name)
            visible=int((actual>base+1e-5).sum())
            changed=int((np.isfinite(actual)&~mask).sum())
            mask |= np.isfinite(actual)
        views[name]=dict(outside_source_px=changed,visible_crest_px=visible)
        Image.fromarray(mask.astype('uint8')*255).save(folder/(name+'_mask.png'))
    result=dict(views=views)
    if crest:
        result["clearance"]=measure(source,crest)
        back=raster(crest,'front',near=False,scale=True)
        face=raster(crest,'front',scale=True)
        throne=raster(source,'front',scale=True)
        hit=np.isfinite(back)
        require(hit.any() and np.all(np.isfinite(throne[hit])),'NO_BACKING')
        gap=back[hit]-throne[hit]
        height=face[hit]-throne[hit]
        xys=np.array(crest['vertices'])[:,:2]
        contacts=np.column_stack(np.where(hit))[(gap>=-1e-5)&(gap<=.1)]
        anchors=[]
        if len(contacts):
            # Conservative evidence of separated contact, not three adjacent pixels.
            dist=np.full(len(contacts),np.inf)
            for _ in range(3):
                k=int(np.argmax(dist))
                if dist[k]<(2*40)**2:
                    break
                row,col=contacts[k]
                anchors.append([(int(col)+.5-300)/40,71-(int(row)+.5)/40])
                dist=np.minimum(dist,((contacts-contacts[k])**2).sum(axis=1))
        result.update(contact_xy_cm=anchors,dimensions_cm=np.ptp(xys,axis=0).tolist(),
                      min_gap_cm=float(gap.min()),max_gap_cm=float(gap.max()),
                      relief_range_cm=[float(height.min()),float(height.max())],
                      contact_pixels=int(((gap>=-1e-5)&(gap<=.1)).sum()),
                      penetration_pixels=int((gap< -1e-5).sum()))
        # Sections in world coordinates through the centre of the relief.
        section=[]
        for y in range(0,880,4):
            if hit[y,300]:
                section.append([71-(y+.5)/40,float(throne[y,300]),float(back[y,300]),float(face[y,300])])
        save(folder/'section-y-source-back-front.json',section)
    save(folder/'measurements.json',result)
    return result
