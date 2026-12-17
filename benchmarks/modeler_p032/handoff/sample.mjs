// Offline emulation of WebGLRenderer call/triangle counting (r172 projectObject rules) + ray proof.
import * as THREE from 'three'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
import {staticVisibility as oldVis} from '../../modeler_p031/visibility.js'
import {staticVisibility as newVis} from '../visibility.js'
import fs from 'node:fs'
globalThis.self=globalThis;globalThis.createImageBitmap=async()=>({width:1,height:1,close(){}})
const file=process.argv[2]
const bytes=fs.readFileSync(file)
const {scene:root}=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.length),'')
const scene=new THREE.Scene();scene.add(root);scene.updateMatrixWorld(true)
scene.traverse(n=>{if(n.isInstancedMesh)n.computeBoundingSphere()})
const fr=new THREE.Frustum(),m=new THREE.Matrix4()
function count(cam){
  cam.updateMatrixWorld(true);fr.setFromProjectionMatrix(m.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse))
  let calls=0,tris=0,list=[]
  const walk=o=>{if(!o.visible)return
    if(o.isMesh&&(!o.frustumCulled||fr.intersectsObject(o))){const c=o.isInstancedMesh?o.count:1;if(c>0){calls++;tris+=c*o.geometry.index.count/3;list.push(o.name)}}
    o.children.forEach(walk)}
  walk(scene);return {calls,tris,list}
}
const cam=new THREE.PerspectiveCamera(35,4/3,.1,220);cam.position.set(0,1.5,8);cam.rotation.x=THREE.MathUtils.degToRad(-5.355825)
const eye=new THREE.Vector3(0,10.6,48),target=new THREE.Vector3(0,-3.85,0)
const hero=new THREE.PerspectiveCamera(THREE.MathUtils.radToDeg(2*Math.atan(40.3*9/32/eye.distanceTo(target))),16/9,.3,140);hero.position.copy(eye);hero.lookAt(target)
const view=(fov,asp,e,t,up=[0,1,0])=>{const c=new THREE.PerspectiveCamera(fov,asp,.1,220);c.position.set(...e);c.up.set(...up);c.lookAt(...t);c.updateMatrixWorld(true);return c}
const cams=[['Game43',cam],['Hero',hero]]
for(let k=1;k<8;k++){const c=cam.clone();c.rotation.set(THREE.MathUtils.degToRad(-5.355825),k*Math.PI/4,0,'YXZ');cams.push(['Inside_yaw'+k*45,c])}
for(const [i,[e,t]] of [[[0,1.7,0],[6,-1.5,6]],[[0,1.7,0],[-6,-2.5,-4]],[[11,1.6,-6],[0,-1,0]],[[-9,2.2,9],[3,-.5,-3]]].entries())cams.push(['Inside_down'+i,view(50,4/3,e,t)])
for(let k=0;k<8;k++){const a=k*Math.PI/4;cams.push(['Outside_'+k*45,view(40,16/9,[24*Math.sin(a),3,24*Math.cos(a)],[0,-2,0])])}
for(let k=0;k<4;k++){const a=Math.PI/8+k*Math.PI/2;cams.push(['Outside_high'+k,view(40,16/9,[30*Math.sin(a),16,30*Math.cos(a)],[0,-3,0])])}
cams.push(['Below_axis',view(55,16/9,[0,-26,.01],[0,-2,0],[0,0,-1])],['Below_side',view(45,16/9,[20,-9,20],[0,-4,0])],['Below_edge',view(45,16/9,[0,-.6,22],[0,-.2,0])])
const ov=oldVis(scene),nv=newVis(scene)
console.log('occluder',nv.occluder)
// Sample in-frustum points of hidden geometry against real Deck triangles.
const occ=scene.getObjectByName(nv.occluder),ray=new THREE.Raycaster();ray.firstHitOnly=true

let rays=0,bad=0
const pos=occ.geometry.attributes.position
const vertices=Array.from({length:pos.count},(_,i)=>new THREE.Vector3().fromBufferAttribute(pos,i).applyMatrix4(occ.matrixWorld))
const idx=occ.geometry.index.array,tri=[]
for(let t=0;t<idx.length;t+=3){
 const points=[vertices[idx[t]],vertices[idx[t+1]],vertices[idx[t+2]]]
 tri.push({points,c:new THREE.Box3().setFromPoints(points).getCenter(new THREE.Vector3())})
}
function build(a){
 const box=new THREE.Box3()
 for(const t of a)for(const p of t.points)box.expandByPoint(p)
 box.expandByScalar(1e-7)
 if(a.length<=8)return {box,a}
 const ext=box.getSize(new THREE.Vector3()).toArray(),dim=['x','y','z'][ext.indexOf(Math.max(...ext))]
 a.sort((i,j)=>i.c[dim]-j.c[dim])
 const n=a.length>>1
 return {box,l:build(a.slice(0,n)),r:build(a.slice(n))}
}
const tree=build(tri),hitPosition=new THREE.Vector3()
function covered(node,r,limit){
 if(!r.intersectsBox(node.box))return false
 if(!node.a)return covered(node.l,r,limit)||covered(node.r,r,limit)
 for(const {points:q} of node.a){
  if(r.intersectTriangle(q[0],q[1],q[2],false,hitPosition)&&hitPosition.distanceTo(r.origin)<=limit)return true
 }
 return false
}

function prove(c){
  const e=c.getWorldPosition(new THREE.Vector3()),p=new THREE.Vector3(),d=new THREE.Vector3()
  scene.traverse(o=>{
    if(!o.isMesh||o===occ)return
    const pos=o.geometry.attributes.position,mats=[]
    if(o.isInstancedMesh){/* hidden instances = all originals not among current count */
      const cur=new Set();for(let i=0;i<o.count;i++)cur.add(o.instanceMatrix.array.slice(i*16,i*16+16).join())
      const base=o.userData.src;for(let i=0;i<base.length/16;i++){const k=base.slice(i*16,i*16+16);if(!cur.has(k.join()))mats.push(new THREE.Matrix4().fromArray(k).premultiply(o.matrixWorld))}
    }else if(!o.visible)mats.push(o.matrixWorld)
    const idx=o.geometry.index.array,A=new THREE.Vector3(),B=new THREE.Vector3(),C=new THREE.Vector3()
    for(const mw of mats)for(let t=0;t<idx.length;t+=3){
      A.fromBufferAttribute(pos,idx[t]).applyMatrix4(mw);B.fromBufferAttribute(pos,idx[t+1]).applyMatrix4(mw);C.fromBufferAttribute(pos,idx[t+2]).applyMatrix4(mw)
      for(const [u,w] of [[1,0],[0,1],[0,0],[1/3,1/3],[rnd(),rnd()],[rnd(),rnd()]]){
        let uu=u,ww=w;if(uu+ww>1){uu=1-uu;ww=1-ww}
        p.copy(A).multiplyScalar(uu).addScaledVector(B,ww).addScaledVector(C,1-uu-ww)
        if(!fr.containsPoint(p))continue
        d.subVectors(p,e);const L=d.length();d.divideScalar(L)
        ray.set(e,d);ray.far=L;const hit=covered(tree,ray.ray,L-.005);rays++
        if(!hit)bad++
      }
    }
  })
}
scene.traverse(o=>{if(o.isInstancedMesh)o.userData.src=Array.from(o.instanceMatrix.array)})
let seed=1;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647
const rows=[]
for(const [label,c] of cams){
  const r0=rays,b0=bad;ov.reset();nv.reset();const b=count(c)
  ov.update(c);const o=count(c);ov.reset()
  nv.update(c);const n=count(c)
  prove(c)
  const extra=o.list.filter(x=>!n.list.includes(x))
  nv.reset()
  rows.push({label,rays:rays-r0,bad:bad-b0,before:[b.calls,b.tris],p031:[o.calls,o.tris],p032:[n.calls,n.tris],dropped_calls:extra.join(' ')})
}

const sha256=(await import('node:crypto')).createHash('sha256').update(bytes).digest('hex')
const result={sha256,rays,bad,deck:occ.name,triangles:tri.length,clearance_m:.005,seed:1,rows}
const expected=JSON.parse(fs.readFileSync(process.argv[3],'utf8'))
const {deepStrictEqual}=await import('node:assert/strict')
deepStrictEqual(result,expected)
if(bad||!rays||rows.length!==28)throw Error('Invalid coverage')
console.log('PASS',sha256,rays,'samples',bad,'exposed',rows.filter(row=>row.rays).length,'poses with samples')
