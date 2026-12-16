// Offline: node browser.cjs <lab> <path-to-Three-web-root>
const fs=require('node:fs'),path=require('node:path'),url=require('node:url')
const [home,lib]=process.argv.slice(2), dir=path.join(home,'delivery')
const req=x=>require(path.join(home,'../modeler-lab-p031/tools','node_modules',x))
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
    if(!process.argv.includes('--loader-only')){
      for(const name of ['Front','Compare']){
        await open(page,path.join(__dirname,'references','front','Arena-P032-'+name+'.html'))
        if(name==='Front'){
          await page.locator('#closeup').click()
          await page.evaluate(()=>Promise.all(Array.from(document.images,i=>i.decode())))
        }else{
          const ok=await page.evaluate(()=>arena.ready)
          if(!ok.variants.includes('P03.2'))throw Error('reference not loaded')
          png('Reference',await page.evaluate(()=>{arena.set('P03.2','Hero',false);return arena.capture()}))
        }
      }
    }
    for(const name of (process.argv.includes('--loader-only')?[]:['Foliage','Arena'])){
      await open(page,path.join(dir,name+'.html'))
      const ready=await page.evaluate(()=>arena.ready)
      console.log(ready)
      if(!ready.atlas||!ready.shadow)throw Error('missing resources')
      const coverage={}
      for (const v of ready.variants)for(const c of (name==='Arena'?['Hero','Plan','Sector','Below','Reverse','Front','Detail','Root','Undercroft']:ready.cameras)){
        const data=await page.evaluate(([v,c])=>{arena.set(v,c,false);return arena.capture()},[v,c])
        if(v==='P03.2'||v==='Cards')coverage[c]=await page.evaluate(()=>arena.coverage())
        if(v==='Split'){
          if(!fs.readFileSync(path.join(dir,'views','Arena-P03.2-'+c+'.png')).equals(Buffer.from(data.split(',')[1],'base64')))throw Error('batch pixel mismatch '+c)
        }else if(name==='Foliage'||v!=='Poly'||['Hero','Detail'].includes(c))png(name+'-'+v+'-'+c,data)
        if(c==='Hero'&&v.startsWith('P03'))png(name+'-'+v+'-Gray',await page.evaluate(v=>{arena.set(v,'Hero',true);return arena.capture()},v))
      }
      save(name+'-coverage.json',coverage)
      if(name==='Arena'){
        const runs=[]
        for(const variants of [['P03.1','P03.2','Poly','Split'],['Split','Poly','P03.2','P03.1'],['Poly','P03.1','Split','P03.2'],['P03.2','Split','P03.1','Poly']]){
          const stats=await page.evaluate(v=>arena.bench({variants:v}),variants)
          runs.push(stats)
          console.log(stats.ratio_p032_vs_p031)
        }
        save('webgl.json',runs)
      }
    }
    if(lib&&!process.argv.includes('--viewer-only')){
      const js=req('esbuild').buildSync({entryPoints:[path.join(__dirname,'loader.js')],bundle:true,write:false,alias:{
        'three':path.join(lib,'build/three.module.min.js'),'loader':path.join(lib,'examples/jsm/loaders/GLTFLoader.js')}}).outputFiles[0].text
      await page.goto('about:blank')
      await page.addScriptTag({content:js})
      const report={}
      for(const [name,f] of [['P03.1',path.join(home,'../modeler-lab-p031/delivery/Arena.glb')],['P03.2',path.join(dir,'Arena.glb')]]){
        const bytes=fs.readFileSync(f)
        const check=await req('gltf-validator').validateBytes(new Uint8Array(bytes),{maxIssues:0})
        if(check.issues.numErrors||check.issues.numWarnings)throw Error('glTF validation failed')
        const r=await page.evaluate(b=>window.testGLB(b),bytes.toString('base64'))
        if(name==='P03.2'){
          const test=await page.evaluate(b=>window.testGLB(b,true),bytes.toString('base64'))
          delete test.image;save('adaptive.json',test)
        }
        png('Loader-'+name,r.image);delete r.image;report[name]={...r,bytes:bytes.length,validation:{version:req('gltf-validator').version(),errors:check.issues.numErrors,warnings:check.issues.numWarnings,codes:[...new Set(check.issues.messages.map(x=>x.code))]}};console.log(report[name].summary)
      }
      save('loader.json',report)
    }
    if(errors.length)throw Error(errors.slice(0,5))
  }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
