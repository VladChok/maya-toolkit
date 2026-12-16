import {staticVisibility} from './visibility.js'
import * as THREE from 'three'
import {GLTFLoader} from 'loader'
window.testGLB=async function(encoded){
  const buffer=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0)).buffer
  const start=performance.now()
  const {scene:root}=await new GLTFLoader().parseAsync(buffer,'')
  const scene=new THREE.Scene();scene.add(root)
  const parse_ms=performance.now()-start
  let objects=0,placements=0,instances=0,tinted=0,triangles=0
  const mats=new Set(),geos=new Set()
  scene.traverse(n=>{
    if(!n.isMesh)return
    objects++;mats.add(n.material);geos.add(n.geometry)
    placements+=n.count||1
    if(n.isInstancedMesh){instances++;if(n.instanceColor)tinted++}
    triangles+=(n.count||1)*n.geometry.index.count/3
  })
  const r=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true})
  r.setSize(1440,1080)
  const cam=new THREE.PerspectiveCamera(35,4/3,.1,220)
  cam.position.set(0,1.5,8);cam.rotation.x=THREE.MathUtils.degToRad(-5.355825)
  scene.background=new THREE.Color(0xb3d4e7)
  const key=new THREE.DirectionalLight(0xffefd8,2.1)
  key.position.set(-.74,1,.49)
  scene.add(key,new THREE.HemisphereLight(0xffffff,0xffdbc9,1.72))
  r.render(scene,cam)
  const image=r.domElement.toDataURL()
  const stats={three:THREE.REVISION,parse_ms,objects,placements,instances,tinted,triangles,
    materials:mats.size,geometries:geos.size,calls:r.info.render.calls,visible_triangles:r.info.render.triangles,image}
  const visibility=staticVisibility(scene)
  const check=(camera,label)=>{
    visibility.reset()
    r.render(scene,camera)
    const original=r.domElement.toDataURL()
    const before=[r.info.render.calls,r.info.render.triangles]
    const remaining=visibility.update(camera)
    r.render(scene,camera)
    const after=[r.info.render.calls,r.info.render.triangles]
    if(original!==r.domElement.toDataURL())throw Error('visibility mismatch '+label)
    stats[label]={before,after,remaining,same_pixels:true}
  }
  check(cam,'Game43')
  const eye=new THREE.Vector3(0,10.6,48),target=new THREE.Vector3(0,-3.85,0)
  const hero=new THREE.PerspectiveCamera(THREE.MathUtils.radToDeg(2*Math.atan(40.3*9/32/eye.distanceTo(target))),16/9,.3,140)
  hero.position.copy(eye);hero.lookAt(target)
  r.setSize(1280,720)
  check(hero,'Hero')
  r.setSize(1440,1080)
  check(cam,'Game43_repeat')
  visibility.reset()
  r.dispose()
  return stats
}
