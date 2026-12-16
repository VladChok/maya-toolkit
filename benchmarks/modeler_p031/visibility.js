// Optional for a single camera and static GLTFLoader instances without dynamic shadows.
// Keep canonical order for the next view. Call reset() before editing or shadow passes.
import {Frustum,Matrix4,Vector3} from 'three'
export function staticVisibility(scene){
  const singles=[],entries=[],vp=new Matrix4(),world=new Matrix4(),frustum=new Frustum(),eye=new Vector3()
  scene.updateMatrixWorld(true)
  scene.traverse(mesh=>{
    if(!mesh.visible)return
    if(!mesh.isInstancedMesh){
      if(mesh.isMesh&&mesh.visible){
        mesh.geometry.computeBoundingBox()
        singles.push([mesh,mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld).expandByScalar(.001)])
      }
      return
    }
    mesh.geometry.computeBoundingBox()
    const bounds=[],mat=new Matrix4()
    for(let i=0;i<mesh.count;i++){
      mesh.getMatrixAt(i,mat)
      world.multiplyMatrices(mesh.matrixWorld,mat)
      bounds.push(mesh.geometry.boundingBox.clone().applyMatrix4(world).expandByScalar(.001))
    }
    entries.push({mesh,bounds,indices:bounds.map((_,i)=>i),attrs:[mesh.instanceMatrix,mesh.instanceColor].filter(Boolean).map(a=>[a,a.array.slice()])})
  })
  // Static arena only. A convex 14.6 m disk is fully inside Meadow/Sward
  // (96 sides, radius >=14.70, y=-.43..-.062). Cull boxes below it only
  // if their entire central projection is covered, including a near-plane margin.
  function visible(b,cam){
    if(!frustum.intersectsBox(b))return false
    if(!cam.isPerspectiveCamera||cam.fov>90||cam.aspect>2||cam.zoom<1||cam.view?.enabled||eye.y<=cam.near*3||b.max.y>=-.12||Math.hypot(eye.x,eye.z)>=14.6)return true
    const t=(eye.y+.1)/(eye.y-b.max.y)
    for(const x of [b.min.x,b.max.x])for(const z of [b.min.z,b.max.z]){
      if(Math.hypot(eye.x+t*(x-eye.x),eye.z+t*(z-eye.z))>=14.6)return true
    }
    return false
  }
  function apply(cam){
    if(cam){
      cam.updateMatrixWorld(true);cam.getWorldPosition(eye)
      frustum.setFromProjectionMatrix(vp.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse))
    }
    for(const [mesh,b] of singles)mesh.visible=!cam||visible(b,cam)
    let count=0
    for(const {mesh,bounds,indices,attrs} of entries){
      let cursor=0,dirty=false
      for(let i=0;i<bounds.length;i++){
        if(cam&&!visible(bounds[i],cam))continue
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
  return {update:apply,reset:()=>apply(null)}
}
