"""Light and draw actual Maya readback triangles. Wire overlay shows polygon edges."""
from pathlib import Path
import sys,json,math
import numpy as np
from PIL import Image
home=Path(__file__).resolve().parents[3]/'modeler-lab-p032'
sys.path.insert(0,str(home.parent/'modeler-lab-p03/tools'))
import moderngl as gl
def unit(v):return v/np.linalg.norm(v)
def matrix(cam,aspect):
    z=np.subtract(cam['eye'],cam['target']).astype(float)
    d=np.linalg.norm(z)
    z=unit(z)
    x=unit(np.cross([0,1,0] if abs(z[1])<.998 else [0,0,-np.sign(z[1])],z))
    y=np.cross(z,x)
    m=np.eye(4);m[:3,:3]=[x,y,z];m[:3,3]=-m[:3,:3]@cam['eye']
    s=2/cam['width'];n=.3;f=140.
    p=np.diag([s,s*aspect,-2/(f-n),1.]);p[2,3]=-(f+n)/(f-n)
    if not cam['ortho']:
        p[0,0]*=d;p[1,1]*=d;p[2,2]=-(f+n)/(f-n);p[2,3]=-2*f*n/(f-n);p[3]=[0,0,-1,0]
    return p@m
def upload(m):return np.ascontiguousarray(m.T,'f4').tobytes()
def buffers(data):
    pts=[];edges=[];colors={k:np.array(rgb)/255 for k,rgb in data['colors'].items()}
    for key,m in data['meshes'].items():
        p=np.array(m['points']);tri=np.array(m['tris']).reshape(-1,3)
        cols=np.repeat([colors[z] for z in m['labels']],m['ts'],axis=0)
        pts.append(np.column_stack((p[tri].reshape(-1,3),np.repeat(cols,3,axis=0))))
        ids=np.array(m['indices']);ends=np.cumsum(m['counts']);nxt=np.roll(ids,-1)
        nxt[ends-1]=ids[ends-m['counts']]
        edges.append(p[np.column_stack((ids,nxt)).reshape(-1)])
    return np.concatenate(pts).astype('f4'),np.concatenate(edges).astype('f4')
vs="""#version 330
uniform mat4 vp;
in vec3 pos;
in vec3 rgb;
out vec3 P;out vec3 C;
void main(){gl_Position=vp*vec4(pos,1);P=pos;C=rgb;}
"""
fs="""#version 330
in vec3 P;in vec3 C;
uniform mat4 light; uniform sampler2D shadow;uniform int clay;
layout(location=0)out vec4 col;
layout(location=1)out vec4 wp;
layout(location=2)out vec4 nor;
void main(){
vec3 N=normalize(cross(dFdx(P),dFdy(P)));
vec3 L=normalize(vec3(-.74,1.,.49));
float dl=max(dot(N,L),0.),sky=.5+.5*N.y;
vec3 a=(light*vec4(P+N*.012,1)).xyz*.5+.5;
float sun=0.;
for(int i=0;i<24;i++){
 float beta=float(i)*2.4;vec2 uv=a.xy+vec2(cos(beta),sin(beta))*sqrt(float(i))*.00024;
 sun+=step(a.z-.00009,texture(shadow,uv).r)/24.;
}
vec3 albedo=clay==1?vec3(.818,.804,.78):C;
vec3 ambient=mix(vec3(.52,.44,.53),vec3(.81,.833,.93),sky);
vec3 color=albedo*(ambient+vec3(.425,.345,.23)*sun*dl);
color+=.046*max(dot(N,normalize(vec3(.6,.6,-.94))),0.);
col=vec4(color,1); wp=vec4(P,1.);nor=vec4(N,1.);
}
"""
full="""#version 330
out vec2 uv;
void main(){uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(uv*2.-1.,0,1);}
"""
post="""#version 330
in vec2 uv;out vec4 outCol;
uniform sampler2D geom;uniform sampler2D src;uniform sampler2D nr;
uniform float ppm;
void main(){
vec4 v=texture(geom,uv);vec2 pix=1./vec2(textureSize(src,0));
vec3 bg=mix(vec3(.94,.917,.864),vec3(.6,.756,.823),smoothstep(.12,1.12,uv.y));
bg+=.055*(1.-length(uv-.5)*1.6);
if(v.a<.5){outCol=vec4(bg,1);return;}
vec3 N=texture(nr,uv).xyz;
float ao=0.,edge=0.;
float r=fract(sin(dot(floor(gl_FragCoord.xy),vec2(12.9898,78.233)))*43758.5453);
for(int i=0;i<36;i++){
 float t=(float(i)+r)/36.;
 float phi=float(i)*2.39996+r*6.28;
 vec2 q=uv+pix*vec2(cos(phi),sin(phi))*(1.8+t*t*ppm*1.65);
 vec4 b=texture(geom,q);vec3 V=b.xyz-v.xyz;
 float l=max(length(V),.0001);
 ao+=max(0.,dot(N,V)/l-.07)*(1.-smoothstep(.05,2.5,l))*b.a;
}
for(int i=0;i<4;i++){
 vec2 q=uv+pix*vec2(cos(float(i)*1.5708),sin(float(i)*1.5708))*1.35;
 vec4 b=texture(geom,q);float l=length(b.xyz-v.xyz);
 edge=max(edge,max(1.-b.a,smoothstep(.095,.35,l))+.25*max(0.,1.-dot(N,texture(nr,q).xyz)));
}
vec3 color=texture(src,uv).xyz;
color*=vec3(1.)-min(.53,ao/22.)*vec3(.93,1.,.90);
color*=1.-.205*edge;
color+=vec3(.017,.009,.006);
outCol=vec4(color,1);
}
"""
def main():
    folder=home/sys.argv[1]/sys.argv[2]
    data=json.loads((folder/'readback.json').read_bytes())
    ctx=gl.create_standalone_context()
    p,e=buffers(data)
    prog=ctx.program(vertex_shader=vs,fragment_shader=fs)
    screen=ctx.program(vertex_shader=full,fragment_shader=post)
    simple=ctx.program(vertex_shader=vs,fragment_shader='#version 330\nout vec4 c;void main(){c=vec4(.12,.18,.22,1);}')
    vb=ctx.buffer(p);va=ctx.vertex_array(prog,[(vb,'3f 3f','pos','rgb')])
    dep=ctx.vertex_array(simple,[(vb,'3f 12x','pos')])
    wire=ctx.vertex_array(simple,[(ctx.buffer(e),'3f','pos')])
    quad=ctx.vertex_array(screen,[])
    light=matrix(dict(eye=[-29.6,36,19.6],target=[0,-4,0],width=39,ortho=True),1)
    shadow=ctx.depth_texture((4096,4096));shadow.compare_func=''
    sh=ctx.framebuffer(depth_attachment=shadow);sh.use();sh.clear(depth=1);ctx.enable(gl.DEPTH_TEST)
    simple['vp'].write(upload(light));dep.render()
    prog['light'].write(upload(light));prog['shadow']=3
    screen['src']=0;screen['geom']=1;screen['nr']=2
    for name in sys.argv[3:]:
        camname,style=name.split('-');cam=data['cameras'][camname]
        size=(2640,2640) if camname in ('Plan','Below') else (3456,1944)
        m=matrix(cam,size[0]/size[1])
        tex=[ctx.texture(size,4,dtype=t) for t in ['f2','f4','f2']]
        depth=ctx.depth_texture(size)
        target=ctx.framebuffer(tex,depth);target.use();ctx.enable(gl.DEPTH_TEST);target.clear()
        shadow.use(3);prog['vp'].write(upload(m));prog['clay']=int(style!='color');va.render()
        if style=='wire':
            z=m.copy();z[2]-=.000055*z[3]
            simple['vp'].write(upload(z));ctx.line_width=1.37
            target.color_mask=((True,True,True,True),(False,)*4,(False,)*4)
            target.use();wire.render(gl.LINES)
        out=ctx.simple_framebuffer(size);out.use();ctx.disable(gl.DEPTH_TEST)
        for i,t in enumerate(tex):t.filter=(gl.NEAREST,gl.NEAREST);t.use(i)
        screen['ppm']=size[0]/cam['width']
        quad.render(vertices=3)
        im=Image.frombytes('RGB',size,out.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        im.resize((size[0]//2,size[1]//2),Image.Resampling.LANCZOS).save(folder/(name+'.png'))
        print(name,flush=True)
        for f in (target,depth,*tex,out):f.release()
if __name__=='__main__':main()
