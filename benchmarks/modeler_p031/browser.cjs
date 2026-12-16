// Offline: node browser.cjs <lab> <path-to-Three-web-root>
const fs=require('node:fs'),path=require('node:path'),url=require('node:url')
const [home,lib]=process.argv.slice(2), dir=path.join(home,'delivery')
const req=x=>require(path.join(home,'tools','node_modules',x))
const save=(name,data)=>fs.writeFileSync(path.join(dir,name),JSON.stringify(data,null,2))
const png=(name,data)=>fs.writeFileSync(path.join(dir,'views',name+'.png'),Buffer.from(data.split(',')[1],'base64'))
const open=(page,f)=>page.goto(url.pathToFileURL(f).href)
async function main(){
  const browser=await req('playwright-core').chromium.launch({channel:'chrome',headless:true,args:['--enable-gpu']})
  try{
    const page=await browser.newPage({viewport:{width:1440,height:1080},offline:true})
    const errors=[]
    page.on('pageerror',e=>errors.push(e.message))
    page.on('console',m=>{if(m.type()==='error'||m.text().includes('GL_INVALID'))errors.push(m.text())})
    fs.mkdirSync(path.join(dir,'views'),{recursive:true})
    for(const name of (process.argv.includes('--loader-only')?[]:['Foliage','Arena'])){
      await open(page,path.join(dir,name+'.html'))
      const ready=await page.evaluate(()=>arena.ready)
      console.log(ready)
      if(!ready.atlas||!ready.shadow)throw Error('missing resources')
      const coverage={}
      for (const v of ready.variants)for(const c of (name==='Arena'?['Hero','Plan','Sector','Below','Reverse']:ready.cameras)){
        const data=await page.evaluate(([v,c])=>{arena.set(v,c,false);return arena.capture()},[v,c])
        if(v==='P03.1')coverage[c]=await page.evaluate(()=>arena.coverage())
        png(name+'-'+v+'-'+c,data)
      }
      save(name+'-coverage.json',coverage)
      if(name==='Arena'){
        const runs=[]
        for(const variants of [['P03','P03.1'],['P03.1','P03'],['P03','P03.1']]){
          const stats=await page.evaluate(v=>arena.bench({variants:v}),variants)
          runs.push(stats)
          console.log(stats.ratio_p031_vs_p03)
        }
        save('webgl.json',runs)
      }
    }
    if(lib){
      const js=req('esbuild').buildSync({entryPoints:[path.join(__dirname,'loader.js')],bundle:true,write:false,alias:{
        'three':path.join(lib,'build/three.module.min.js'),'loader':path.join(lib,'examples/jsm/loaders/GLTFLoader.js')}}).outputFiles[0].text
      await page.goto('about:blank')
      await page.addScriptTag({content:js})
      const report={}
      for(const [name,f] of [['P03',path.join(home,'P03.glb')],['P03.1',path.join(dir,'Arena.glb')]]){
        const bytes=fs.readFileSync(f)
        const check=await req('gltf-validator').validateBytes(new Uint8Array(bytes),{maxIssues:0})
        if(check.issues.numErrors||check.issues.numWarnings)throw Error('glTF validation failed')
        const r=await page.evaluate(b=>window.testGLB(b),bytes.toString('base64'))
        png('Loader-'+name,r.image);delete r.image;report[name]={...r,bytes:bytes.length,validation:{version:req('gltf-validator').version(),errors:check.issues.numErrors,warnings:check.issues.numWarnings,codes:[...new Set(check.issues.messages.map(x=>x.code))]}};console.log(report[name])
      }
      save('loader.json',report)
    }
    if(errors.length)throw Error(errors.slice(0,5))
  }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
