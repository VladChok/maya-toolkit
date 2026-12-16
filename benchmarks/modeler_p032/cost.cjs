// CPU cost of visibility only, without rasterisation or per-frame readbacks.
const fs=require('node:fs'),path=require('node:path')
const [home,lib]=process.argv.slice(2)
const req=x=>require(path.join(home,'../modeler-lab-p031/tools/node_modules',x))
const js=req('esbuild').buildSync({stdin:{resolveDir:__dirname,contents:`
import {adaptiveVisibility as adaptive} from './adaptive.js'
import {staticVisibility as prev} from '../modeler_p031/visibility.js'
import {staticVisibility as next} from './visibility.js'
import * as T from 'three'
import {GLTFLoader} from 'loader'
window.cost=async b=>{
  const {scene}=await new GLTFLoader().parseAsync(Uint8Array.from(atob(b),c=>c.charCodeAt(0)).buffer,'')
  const cam=new T.PerspectiveCamera(35,4/3,.1,220)
  const run=(factory,move)=>{
    const t=performance.now(),c=factory(scene),init=performance.now()-t
    cam.position.set(0,1.5,8)
    let k=0
    const block=()=>{
      const a=performance.now()
      for(let j=0;j<12;j++){
        cam.rotation.set(-.093477,move?Math.PI*2*k++/180:0,0,'YXZ')
        c.update(cam)
      }
      return (performance.now()-a)/12
    }
    for(let i=0;i<5;i++)block()
    const v=Array.from({length:45},block).sort((a,b)=>a-b)
    c.reset()
    return {init,blocks:45,frames_per_block:12,p50:v[22],p95:v[42]}
  }
  return {static43:[run(prev,false),run(next,false),run(adaptive,false)],yaw:[run(prev,true),run(next,true),run(adaptive,true)]}
}`},bundle:true,write:false,alias:{three:path.join(lib,'build/three.module.min.js'),loader:path.join(lib,'examples/jsm/loaders/GLTFLoader.js')}}).outputFiles[0].text
async function main(){
 const browser=await req('playwright-core').chromium.launch({channel:'chrome',headless:true,args:['--enable-gpu']})
 try{
   const page=await browser.newPage({offline:true})
   await page.addScriptTag({content:js})
   const out={}
   for(const [key,p] of [['P03.1','../modeler-lab-p031/delivery'],['P03.2','delivery']]){
     out[key]=await page.evaluate(b=>window.cost(b),fs.readFileSync(path.join(home,p,'Arena.glb')).toString('base64'))
     console.log(key,out[key])
   }
   fs.writeFileSync(path.join(home,'delivery/cpu.json'),JSON.stringify(out,null,2))
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
