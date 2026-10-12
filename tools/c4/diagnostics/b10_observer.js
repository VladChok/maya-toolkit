// Passive diagnostic observer; no product source edit and no forced click/readiness mutation.
(() => {
  const label = __LABEL__;
  const d = window.__b10 = {events:[], requests:{}, pending:new Set(), overflow:false, nodeSeq:0};
  const nodes = new WeakMap();
  const nodeId = n => { if (!n) return null; if(!nodes.has(n)) nodes.set(n,++d.nodeSeq); return nodes.get(n); };
  const emit = (type,fields={}) => {if(d.events.length>=5000){d.overflow=true;return;} d.events.push({type,t:performance.now(),domain:'browser',...fields});};
  const rows = () => [...document.querySelectorAll('#catalog-list button[role=option]')].map(n=>({id:n.dataset.familyId,node:nodeId(n),text:n.textContent,attached:n.isConnected}));
  const categories = () => [...document.querySelectorAll('#category option')].filter(n=>n.value).map(n=>({id:n.value,text:n.textContent}));
  d.snapshot = () => ({rows:rows(),categories:categories(),pending:[...d.pending],requests:d.requests,events:d.events,overflow:d.overflow,
    catalogText:document.querySelector('#catalog-state')?.textContent,categoryText:document.querySelector('#category-state')?.textContent,
    inspector:document.querySelector('#inspector')?.textContent,statusText:document.querySelector('#registry-status')?.textContent});
  d.applied = (stream,revision) => {
    const candidates=Object.values(d.requests).filter(r=>r.path===`/api/v1/${stream}` && r.body && r.status===200);
    const r=candidates[candidates.length-1]; if(!r || r.body.catalog_revision!==revision)return false;
    const actual=stream==='catalog'?rows().map(x=>x.id):categories().map(x=>x.id);
    const expected=r.body.items.map(x=>stream==='catalog'?x.tool_id:x.category_id);
    return JSON.stringify(actual)===JSON.stringify(expected);
  };
  let seq=0;const fetchOriginal=window.fetch.bind(window);
  window.fetch=(input,init={})=>{
    const url=new URL(typeof input==='string'?input:input.url,location.href);
    if(!url.pathname.startsWith('/api/v1/'))return fetchOriginal(input,init);
    const id=`${label}.${++seq}`; const headers=new Headers(init.headers);headers.set('X-C4-Diagnostic-Sequence',id);
    const request=d.requests[id]={id,url:url.href,path:url.pathname};d.pending.add(id);emit('fetch_dispatch',{id,url:url.href});
    const promise=fetchOriginal(input,{...init,headers});
    // Observe the ORIGINAL promises, rather than returning an added awaited chain.
    promise.then(response=>{
      request.status=response.status;emit('response_headers',{id,status:response.status});
      const read=response.json.bind(response);
      response.json=(...args)=>{
        const bodyPromise=read(...args);
        bodyPromise.then(body=>{request.body=body;d.pending.delete(id);emit('json_delivered',{id,status:response.status,revision:body.catalog_revision??null,error:body.error?.code??null});},error=>{d.pending.delete(id);emit('json_failed',{id,error:String(error)});});
        return bodyPromise;
      };
    },error=>{d.pending.delete(id);emit('fetch_failed',{id,error:String(error)});});
    return promise;
  };
  let appliedSignature='';
  new MutationObserver(()=>{
    const renderedRows=rows(),renderedCategories=categories();
    const signature=JSON.stringify([renderedRows,renderedCategories]);
    if(signature!==appliedSignature){emit('dom_applied',{rows:renderedRows,categories:renderedCategories,pending:[...d.pending]});appliedSignature=signature;}
  }).observe(document,{subtree:true,childList:true});
  const replace=Element.prototype.replaceChildren;
  Element.prototype.replaceChildren=function(...children){
    const root=this.id;const relevant=root==='catalog-list'||root==='category';const before=relevant?(root==='catalog-list'?rows():categories()):null;
    const result=replace.apply(this,children);
    if(relevant)emit('dom_replace',{root,before,after:root==='catalog-list'?rows():categories()});
    return result;
  };
  for(const type of ['pointerdown','pointerup','click'])document.addEventListener(type,event=>{
    const n=event.target.closest?.('#catalog-list button[role=option],#reload');if(n)emit('trusted_'+type,{node:nodeId(n),family:n.dataset.familyId??null,element:n.id||null,isTrusted:event.isTrusted,attached:n.isConnected});
  },true);
  let last='';
  const frame=()=>{
    const n=document.querySelector('#catalog-list button[data-family-id="family-001"]');
    if(n){const r=n.getBoundingClientRect();const style=getComputedStyle(n);const geometry={node:nodeId(n),attached:n.isConnected,x:r.x,y:r.y,width:r.width,height:r.height,transform:style.transform,transition:style.transitionDuration,animation:style.animationName};
      const key=JSON.stringify(geometry);if(key!==last){emit('target_geometry',geometry);last=key;}}
    else if(last){emit('target_absent');last='';}
    requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
})();
