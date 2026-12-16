// P03.2 loader check. Same entry point and report keys as ../modeler_p031/loader.js.
// Compares the P03.1 culling (unchanged import) with the P03.2 culling on identical pixels.
import {staticVisibility as baselineVisibility} from '../modeler_p031/visibility.js'
import {staticVisibility} from './visibility.js'
import {adaptiveVisibility} from './adaptive.js'
import * as THREE from 'three'
import {GLTFLoader} from 'loader'
window.testGLB=async function(encoded,adaptive=false){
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
    triangles+=(n.count||1)*(n.geometry.index?n.geometry.index.count:n.geometry.attributes.position.count)/3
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

  // Canonical state, to prove that nothing stays hidden after reset().
  const state=()=>{
    const s=[]
    scene.traverse(n=>{
      if(!n.isMesh)return
      s.push([n.visible,n.count??1])
      if(n.isInstancedMesh)for(const a of [n.instanceMatrix,n.instanceColor])if(a)s.push(a.array.slice())
    })
    return s
  }
  const canonical=state()
  const snapshot=()=>{
    const s=state()
    return s.length===canonical.length&&s.every((x,i)=>x.length===canonical[i].length&&x.every((y,j)=>Object.is(y,canonical[i][j])))?canonical:s
  }
  const baseline=baselineVisibility(scene),improved=adaptive?adaptiveVisibility(scene):staticVisibility(scene)
  const gl=r.getContext()
  let pixels=null
  const grab=()=>{
    const w=gl.drawingBufferWidth,h=gl.drawingBufferHeight,buf=new Uint8Array(w*h*4)
    gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,buf)
    return buf
  }
  const hash=buf=>{let h=0x811c9dc5;for(let i=0;i<buf.length;i++)h=Math.imul(h^buf[i],16777619);return (h>>>0).toString(16).padStart(8,'0')}
  const diff=(a,b)=>{if(a.length!==b.length)return Infinity;let n=0;for(let i=0;i<a.length;i+=4)if(a[i]!==b[i]||a[i+1]!==b[i+1]||a[i+2]!==b[i+2]||a[i+3]!==b[i+3])n++;return n}
  const draw=camera=>{r.render(scene,camera);return [r.info.render.calls,r.info.render.triangles]}
  const frames=[],hashes={}
  const frame=(label,camera,size)=>{
    r.setSize(...size)
    camera.aspect=size[0]/size[1];camera.updateProjectionMatrix()
    baseline.reset();improved.reset()
    const before=draw(camera);pixels=grab()
    const row={label,size,eye:camera.position.toArray().map(x=>+x.toFixed(3)),hash:hash(pixels),before}
    for(const [name,v] of [['p031',baseline],['p032',improved]]){
      let remaining=v.update(camera),after=draw(camera),d=diff(pixels,grab())
      if(adaptive&&name==='p032'){
        const moving=after
        for(let j=0;j<2;j++){
          remaining=v.update(camera);after=draw(camera);d+=diff(pixels,grab())
        }
        const rot=camera.quaternion.clone()
        camera.rotation.y+=.25;v.update(camera)
        camera.quaternion.copy(rot);v.update(camera)
        row.motion={moving,settled:after,returned:draw(camera)}
        d+=diff(pixels,grab())
      }
      v.reset()
      row[name]={after,remaining,diff_pixels:d}
      if(d)throw Error(`visibility mismatch ${name} ${label}: ${d} pixels`)
    }
    if(snapshot()!==canonical)throw Error('state not restored after '+label)
    frames.push(row);hashes[label]=row.hash
    return row
  }
  const legacy=(row)=>({before:row.before,after:row.p032.after,remaining:row.p032.remaining,same_pixels:true,p031:{after:row.p031.after,remaining:row.p031.remaining}})
  const view=(fov,eye,target,up=[0,1,0],near=.1,far=220)=>{
    const c=new THREE.PerspectiveCamera(fov,1,near,far)
    c.position.set(...eye);c.up.set(...up);c.lookAt(...target)
    return c
  }

  stats.Game43=legacy(frame('Game43',cam,[1440,1080]))
  const eye=new THREE.Vector3(0,10.6,48),target=new THREE.Vector3(0,-3.85,0)
  const hero=new THREE.PerspectiveCamera(THREE.MathUtils.radToDeg(2*Math.atan(40.3*9/32/eye.distanceTo(target))),16/9,.3,140)
  hero.position.copy(eye);hero.lookAt(target)
  stats.Hero=legacy(frame('Hero',hero,[1280,720]))
  // Inside: Game43 eye turned around the vertical axis, then looking down from the centre and the rim.
  for(let k=1;k<8;k++){
    const c=cam.clone();c.rotation.set(THREE.MathUtils.degToRad(-5.355825),k*Math.PI/4,0,'YXZ')
    frame('Inside_yaw'+k*45,c,[1440,1080])
  }
  for(const [i,[e,t]] of [[[0,1.7,0],[6,-1.5,6]],[[0,1.7,0],[-6,-2.5,-4]],[[11,1.6,-6],[0,-1,0]],[[-9,2.2,9],[3,-.5,-3]]].entries())
    frame('Inside_down'+i,view(50,e,t),[1440,1080])
  // Outside: orbit at eye level of the deck and from above.
  for(let k=0;k<8;k++){
    const a=k*Math.PI/4
    frame('Outside_'+k*45,view(40,[24*Math.sin(a),3,24*Math.cos(a)],[0,-2,0]),[1280,720])
  }
  for(let k=0;k<4;k++){
    const a=Math.PI/8+k*Math.PI/2
    frame('Outside_high'+k,view(40,[30*Math.sin(a),16,30*Math.cos(a)],[0,-3,0]),[1280,720])
  }
  // Below: the base cannot hide anything here, both versions must leave the frame untouched.
  frame('Below_axis',view(55,[0,-26,.01],[0,-2,0],[0,0,-1]),[1280,720])
  frame('Below_side',view(45,[20,-9,20],[0,-4,0]),[1280,720])
  frame('Below_edge',view(45,[0,-.6,22],[0,-.2,0]),[1280,720])
  // Return.
  r.setSize(1440,1080)
  stats.Game43_repeat=legacy(frame('Game43_repeat',cam,[1440,1080]))
  stats.Hero_repeat=legacy(frame('Hero_repeat',hero,[1280,720]))
  if(hashes.Game43_repeat!==hashes.Game43||hashes.Hero_repeat!==hashes.Hero)throw Error('return frame differs from first frame')
  baseline.reset();improved.reset()
  if(snapshot()!==canonical)throw Error('state not restored')
  r.setSize(1440,1080)
  const sum=k=>frames.reduce((s,f)=>s+f[k].after[1],0)
  stats.occluder=improved.occluder
  stats.frames=frames
  stats.summary={frames:frames.length,triangles_before:frames.reduce((s,f)=>s+f.before[1],0),triangles_p031:sum('p031'),triangles_p032:sum('p032'),
    game43:{before:stats.Game43.before,p031:stats.Game43.p031.after,p032:stats.Game43.after}}
  r.dispose()
  return stats
}
