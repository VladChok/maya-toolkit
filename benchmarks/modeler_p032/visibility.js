// P03.2 · optional per-view culling for a static GLTFLoader scene above the P03.1 Meadow/Sward cylinder.
// Single perspective camera, no dynamic shadows. Nothing is hidden permanently: reset() restores
// visibility, instance order and counts. Call reset() before editing the scene or rendering shadows.
// No mesh names or indices are used. Culling below the base is enabled only when an opaque mesh
// whose world box spans the cylinder is found (see `occluder`).
import {BackSide,Frustum,Matrix4,Vector3} from 'three'

// Unchanged P03.1 assumption: a solid convex cylinder of radius 14.6 m, y=-.43..-.062, lies inside
// Meadow/Sward (96 sides, radius >=14.70), and no part of the base rises above y=TOP.
const R=14.6,PLANE=-.1,BELOW=-.12,TOP=.05,BOTTOM=-.43,CAP=-.062,EPS=1e-4

export function staticVisibility(scene){
  const entries=[],singles=[],vp=new Matrix4(),world=new Matrix4(),mat=new Matrix4(),frustum=new Frustum(),eye=new Vector3(),fwd=new Vector3(),v=new Vector3()
  const polyA=new Float64Array(64),polyB=new Float64Array(64)
  let occluder=null,minDepth=0,active=false
  scene.updateMatrixWorld(true)

  const opaque=m=>m&&!Array.isArray(m)&&!m.transparent&&m.depthTest&&m.depthWrite&&!m.alphaTest&&!m.alphaHash&&!m.alphaToCoverage&&m.side!==BackSide&&m.visible!==false
  // World-space vertices and triangles of one placement. `order` visits vertices far from the axis
  // first, so that a visible part usually fails on its first vertices.
  function points(geometry,matrix){
    const pos=geometry.attributes.position,n=pos.count,xyz=new Float32Array(n*3),r=new Float32Array(n),order=new Uint32Array(n)
    for(let i=0;i<n;i++){
      v.fromBufferAttribute(pos,i).applyMatrix4(matrix)
      xyz[i*3]=v.x;xyz[i*3+1]=v.y;xyz[i*3+2]=v.z;r[i]=v.x*v.x+v.z*v.z;order[i]=i
    }
    order.sort((a,b)=>r[b]-r[a])
    const index=geometry.index?geometry.index.array:Uint32Array.from({length:n},(_,i)=>i)
    return {xyz,order,index,flag:new Uint8Array(n)}
  }
  function part(geometry,matrix){
    const box=geometry.boundingBox.clone().applyMatrix4(matrix).expandByScalar(.001)
    return {box,pts:box.max.y<BELOW?points(geometry,matrix):null}
  }

  scene.traverseVisible(mesh=>{
    if(!mesh.isMesh)return
    const g=mesh.geometry
    g.computeBoundingBox()
    const deformed=mesh.isSkinnedMesh||!!g.morphAttributes.position||!!mesh.morphTargetInfluences||g.drawRange.count!==Infinity||g.groups.length>1
    if(!mesh.isInstancedMesh){
      const p=deformed?{box:null,pts:null}:part(g,mesh.matrixWorld)
      singles.push([mesh,p])
      const b=p.box
      if(b&&opaque(mesh.material)&&b.min.x<=-R&&b.max.x>=R&&b.min.z<=-R&&b.max.z>=R&&b.min.y<=BOTTOM+.002&&b.max.y>=CAP&&b.max.y<=TOP)occluder=mesh
      return
    }
    // Three computes the instance sphere lazily from the current count; fix it for the full set.
    mesh.computeBoundingSphere()
    const attrs=[mesh.instanceMatrix,mesh.instanceColor].filter(Boolean).map(a=>[a,a.array.slice()]),src=attrs[0][1],list=[]
    for(let i=0;i<mesh.count;i++){
      mat.fromArray(src,i*16)
      world.multiplyMatrices(mesh.matrixWorld,mat)
      list.push(deformed?{box:null,pts:null}:part(g,world))
    }
    entries.push({mesh,list,indices:list.map((_,i)=>i),attrs})
  })

  // A point is hidden if its segment to the eye crosses y=PLANE inside the cylinder and the base
  // surface in front of it is not clipped by the near plane. The base lies below TOP, so the ray
  // enters it no earlier than at s=(eye.y-TOP)/(eye.y-y); view depth is linear along the ray.
  function hiddenPoint(x,y,z){
    if(y>=BELOW)return false
    const h=eye.y-y,t=(eye.y-PLANE)/h,px=eye.x+t*(x-eye.x),pz=eye.z+t*(z-eye.z)
    if(px*px+pz*pz>=R*R)return false
    return (fwd.x*(x-eye.x)+fwd.y*(y-eye.y)+fwd.z*(z-eye.z))*(eye.y-TOP)/h>=minDepth
  }
  // Triangles below PLANE project centrally onto it as the triangles of the projected vertices, so a
  // convex piece is hidden when all its corners are. Only the piece inside the view frustum is drawn:
  // a vertex that fails inside the frustum makes the part visible at once; a triangle with a vertex
  // that fails outside it is clipped by the frustum, with a small outward margin, and the corners of
  // the clipped polygon are tested instead.
  function inside(x,y,z){
    for(const p of frustum.planes)if(p.normal.x*x+p.normal.y*y+p.normal.z*z+p.constant<-EPS)return false
    return true
  }
  function clippedHidden(xyz,a,b,c){
    let n=3,src=polyA,dst=polyB
    src.set(xyz.subarray(a*3,a*3+3),0);src.set(xyz.subarray(b*3,b*3+3),3);src.set(xyz.subarray(c*3,c*3+3),6)
    for(const p of frustum.planes){
      const nx=p.normal.x,ny=p.normal.y,nz=p.normal.z,k=p.constant+EPS
      let m=0
      for(let i=0;i<n;i++){
        const j=(i+1)%n,ax=src[i*3],ay=src[i*3+1],az=src[i*3+2],bx=src[j*3],by=src[j*3+1],bz=src[j*3+2]
        const da=nx*ax+ny*ay+nz*az+k,db=nx*bx+ny*by+nz*bz+k
        if(da>=0){dst[m*3]=ax;dst[m*3+1]=ay;dst[m*3+2]=az;m++}
        if((da>=0)!==(db>=0)){const t=da/(da-db);dst[m*3]=ax+t*(bx-ax);dst[m*3+1]=ay+t*(by-ay);dst[m*3+2]=az+t*(bz-az);m++}
      }
      n=m;const swap=src;src=dst;dst=swap
      if(!n)return true
    }
    for(let i=0;i<n;i++)if(!hiddenPoint(src[i*3],src[i*3+1],src[i*3+2]))return false
    return true
  }
  function hidden({box,pts}){
    if(!active||!pts)return false
    let corners=true
    for(const x of [box.min.x,box.max.x])for(const y of [box.min.y,box.max.y])for(const z of [box.min.z,box.max.z])
      if(corners&&!hiddenPoint(x,y,z))corners=false
    if(corners)return true
    const {xyz,order,index,flag}=pts
    let failed=false
    for(let o=0;o<order.length;o++){
      const i=order[o],x=xyz[i*3],y=xyz[i*3+1],z=xyz[i*3+2]
      flag[i]=hiddenPoint(x,y,z)?0:1
      if(flag[i]){
        if(inside(x,y,z))return false
        failed=true
      }
    }
    if(!failed)return true
    for(let t=0;t<index.length;t+=3){
      const a=index[t],b=index[t+1],c=index[t+2]
      if((flag[a]|flag[b]|flag[c])&&!clippedHidden(xyz,a,b,c))return false
    }
    return true
  }
  const visible=p=>!p.box||(frustum.intersectsBox(p.box)&&!hidden(p))

  function apply(cam){
    if(cam){
      cam.updateMatrixWorld(true);cam.getWorldPosition(eye);cam.getWorldDirection(fwd)
      frustum.setFromProjectionMatrix(vp.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse))
      minDepth=cam.near*1.01
      active=!!occluder&&!!cam.isPerspectiveCamera&&eye.y>TOP+cam.near
    }
    for(const [mesh,p] of singles)mesh.visible=!cam||visible(p)
    let count=0
    for(const {mesh,list,indices,attrs} of entries){
      let cursor=0,dirty=false
      for(let i=0;i<list.length;i++){
        if(cam&&!visible(list[i]))continue
        if(indices[cursor]!==i){
          for(const [a,src] of attrs){
            const s=a.itemSize
            a.array.set(src.subarray(i*s,i*s+s),cursor*s)
          }
          indices[cursor]=i;dirty=true
        }
        cursor++
      }
      mesh.visible=cursor>0
      mesh.count=cursor
      if(dirty)for(const [a] of attrs)a.needsUpdate=true
      count+=cursor
    }
    return count
  }
  return {update:apply,reset:()=>apply(null),get occluder(){return occluder?occluder.name||occluder.uuid:null}}
}
