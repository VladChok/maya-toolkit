"""BaseColor-only CPU review images, not a Maya viewport verification."""
import numpy as np
from .transfer import raster, sample


def render(meshes, image, view, right, up, focus, size=(500,600)):
    width, height = size
    vertices = np.vstack([m.vertices for m in focus])
    center = (vertices.min(axis=0)+vertices.max(axis=0))/2
    projected = np.column_stack([(vertices-center) @ right, -(vertices-center) @ up])
    extent = np.maximum(np.ptp(projected, axis=0), 1e-9)
    scale = min((width-30)/extent[0], (height-30)/extent[1])
    output = np.tile(np.array([30,34,42],np.uint8), (height,width,1))
    depth = np.full((height,width), -np.inf)
    for mesh in meshes:
        v = mesh.vertices-center
        screen = np.column_stack([v @ right, -v @ up])*scale+[width/2,height/2]
        z = v @ view
        for ids, uv in zip(mesh.triangles, mesh.uv):
            hit = raster(screen[ids],width,height)
            if hit is None:
                continue
            x,y,weights = hit
            distance = weights @ z[ids]
            visible = distance > depth[y,x]
            x,y,weights,distance = x[visible],y[visible],weights[visible],distance[visible]
            output[y,x] = sample(image,weights @ uv)[:,:3]
            depth[y,x] = distance
    return output


def comparison_views(source,target,protected,before,after,plane_normal):
    from PIL import Image,ImageDraw
    right=np.asarray(plane_normal,float)
    # Canonical left-to-right for the normal in the review frame.
    if right[np.argmax(np.abs(right))]<0:
        right=-right
    up=np.array([0.,1.,0.])
    if abs(up @ right)>.95:
        up=np.array([0.,0.,1.])
    up-=np.dot(up,right)*right;up/=np.linalg.norm(up)
    front=np.cross(right,up)
    meshes=[source,target,*protected]
    views={}
    for angle,label in [(0,"Front"),(180,"Back"),(-45,"Left_3-4"),(45,"Right_3-4")]:
        a=np.deg2rad(angle);view=front*np.cos(a)+right*np.sin(a)
        screen_right=np.cross(up,view)
        panel=Image.new("RGB",(1000,630),(22,26,33));draw=ImageDraw.Draw(panel)
        draw.text((12,9),label+" | BEFORE",fill="white");draw.text((512,9),label+" | AFTER",fill="white")
        for x,texture in [(0,before),(500,after)]:
            panel.paste(Image.fromarray(render(meshes,texture,view,screen_right,up,[source,target])),(x,30))
        views[label+".png"]=panel
    return views
