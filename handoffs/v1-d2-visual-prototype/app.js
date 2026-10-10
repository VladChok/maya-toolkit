'use strict';
const $=s=>document.querySelector(s), esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const state={page:'home',category:'',query:'',sort:'name',mode:'grid',density:'comfortable',scenario:'normal',selected:null,highlight:null,limit:12,evidenceLimit:20};
let origin=null,newBoundary=false;
const cat=id=>categories.find(c=>c.id===id);
const status=f=>'<div class="status"><div><span>Inventory</span><b>'+esc(f.inventoryStatus)+'</b></div><div><span>Verification</span><b>'+esc(f.verificationStatus)+'</b></div></div>';
const tile=c=>'<button class="tile" data-category="'+c.id+'"><span class="icon" aria-hidden="true">'+c.icon+'</span><strong>'+c.label+'</strong><span class="meta">'+c.description+'</span><span class="count">'+families.filter(f=>f.categoryIds.includes(c.id)).length+' synthetic families</span></button>';
function announce(t){$('#announce').textContent=t}
function filtered(){return families.filter(f=>(!state.category||f.categoryIds.includes(state.category))&&(!state.query||(f.displayName+' '+f.summary).toLowerCase().includes(state.query.toLowerCase()))&&(state.scenario!=='unknown'||f.familyId==='synthetic-family-1')).sort((a,b)=>(state.sort==='category'?a.categoryIds[0].localeCompare(b.categoryIds[0]):0)||a.displayName.localeCompare(b.displayName))}
function render(){
const content=$('#catalog-content');
$('#catalog').className=(state.mode==='compact'?'compact ':'')+(state.density==='dense'?'dense':'');
document.querySelectorAll('[data-nav]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.nav===state.page)));
if(['loading','empty','error','409','503'].includes(state.scenario)){
const copy={loading:['Loading library','Waiting for synthetic catalog data.'],empty:['The library is empty','There are no recorded families in this synthetic scenario.'],error:['Catalog request failed','The request did not complete. No data or status is inferred.'],409:['Library revision changed · 409','Refresh the catalog before using an old cursor. Current detail has been cleared.'],503:['Registry unavailable · 503','Library data cannot be read right now. This message is shown once.']}[state.scenario];
content.innerHTML='<div class="state '+(state.scenario==='loading'?'':'error')+'" '+(state.scenario==='loading'?'role="status" aria-busy="true"':'role="status"')+'><h1>'+copy[0]+'</h1><p>'+copy[1]+'</p><button data-recover>Return to normal demo</button></div>'+(state.scenario==='loading'?'<div class="cards" style="margin-top:24px"><div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div></div>':'');
}else if(state.page==='home'||state.page==='categories'){
content.innerHTML='<div class="intro"><span class="eyebrow">EXPLORE YOUR WORKFLOWS</span><h1>'+(state.page==='home'?'Find the right tool.':'Browse categories.')+'</h1><p>Start with the task you want to do. Explore recorded purpose and authority before deciding what to investigate.</p></div><div class="tiles">'+categories.map(tile).join('')+'</div><button class="all" data-all><span><strong>All Tools</strong><br><span class="meta">Browse every recorded family, including uncategorized tools</span></span><span aria-hidden="true">→</span></button><p class="meta">Counts belong to this synthetic fixture. No global Registry total is asserted.</p>';
}else{
content.innerHTML='<span class="eyebrow">LIBRARY / '+esc(state.category?cat(state.category).label:'ALL TOOLS')+'</span><h1>'+esc(state.category?cat(state.category).label:'All Tools')+'</h1><div class="category-strip"><button data-category="">All Tools</button>'+categories.map(c=>'<button data-category="'+c.id+'" aria-pressed="'+(state.category===c.id)+'">'+c.icon+' '+c.label+'</button>').join('')+'</div><div class="toolbar"><label class="sr" for="search">Search recorded names and purpose</label><input id="search" maxlength="128" placeholder="Search tools (optional)" value="'+esc(state.query)+'"><label>Sort <select id="sort"><option value="name">Name</option><option value="category">Category</option></select></label><div class="segmented" aria-label="Catalog presentation"><button data-mode="grid" aria-pressed="'+(state.mode==='grid')+'">Grid</button><button data-mode="compact" aria-pressed="'+(state.mode==='compact')+'">Compact List</button></div><label>Density <select id="density"><option value="comfortable">Comfortable</option><option value="dense">Dense</option></select></label></div><div id="results"></div>';
$('#sort').value=state.sort;$('#density').value=state.density;renderResults();
}
renderDetail();
}
function renderResults(){
const items=filtered();
$('#results').innerHTML=items.length?'<p class="meta">'+Math.min(state.limit,items.length)+' loaded in this synthetic view · counts are not installed tools</p><div class="cards">'+items.slice(0,state.limit).map(f=>'<button id="'+f.familyId+'" class="card '+((state.selected===f.familyId||state.highlight===f.familyId)?'selected':'')+'" data-family="'+f.familyId+'" aria-pressed="'+((state.selected===f.familyId||state.highlight===f.familyId))+'"><span class="eyebrow">'+esc(cat(f.categoryIds[0]).label)+'</span><h3>'+esc(f.displayName)+'</h3><p class="purpose">'+esc(f.summary)+'</p><span class="meta">'+f.versionCount+' registered package version'+(f.versionCount===1?'':'s')+'</span>'+status(f)+'<span class="grade">Family evidence grades: '+esc(f.evidenceGrades.join(', ')||'None recorded')+'</span></button>').join('')+'</div>'+(items.length>state.limit?'<button class="more" data-more>Load next synthetic page</button>':'<p class="meta">End of synthetic catalog</p>'):'<div class="state"><h2>No matching tools</h2><p>Try another name or purpose, or browse a category.</p><button data-clear>Clear search</button></div>';
}
function renderDetail(){
const pane=$('#inspector'),f=families.find(f=>f.familyId===state.selected);
pane.hidden=!f;$('#workspace').classList.toggle('with-detail',!!f);if(!f)return;
const header='<div class="detail-top"><button data-back>← Back to selected tool</button><h2 id="detail-heading" tabindex="-1">'+esc(f.displayName)+'</h2><p>'+esc(f.summary)+'</p></div>';
if(state.scenario==='413'){pane.innerHTML=header+'<div class="section" role="status"><h3>Detail exceeds the supported limit · 413</h3><p>Some records cannot be displayed within the current API limit. They are unavailable, not empty. No package or claim continuation is invented.</p></div>';return}
pane.innerHTML=header+'<div class="section">'+status(f)+'<p class="meta">'+esc(cat(f.categoryIds[0]).label)+' · Tool is a registered family</p></div><section class="section"><h3>Registered package versions</h3>'+f.packages.map(p=>'<div class="record"><strong>'+esc(p.versionLabel)+'</strong><p class="meta">Source: '+p.sourceKind+' · '+p.packageVersionId+'</p></div>').join('')+(!f.packages.length?'<p>No package versions recorded. This does not describe installation.</p>':'')+'</section><section class="section"><h3>Claims & provenance</h3>'+f.claims.map(c=>'<div class="record"><b>'+c.claimClass+'</b><p>'+esc(c.value)+'</p></div>').join('')+(!f.claims.length?'<p>No claims recorded.</p>':'')+'<p>Origin: '+f.familyProvenance.originKind+'<br>Trust: '+f.familyProvenance.trustLevel+'</p><p class="meta">'+esc(f.familyProvenance.observedAt)+'</p></section><section class="section"><h3>Family evidence</h3><p class="meta">Family scope only · evidence grade is not Verification</p><div id="evidence">'+f.evidence.slice(0,state.evidenceLimit).map((e,i)=>'<div class="record" tabindex="-1" id="evidence-'+(i+1)+'">'+(newBoundary&&i===20?'<span class="new">New evidence</span>':'')+'<p><b>'+e.grade+'</b></p><p>'+esc(e.claim)+'</p></div>').join('')+'</div>'+(!f.evidence.length?'<p>No evidence recorded.</p>':'')+(f.evidence.length>state.evidenceLimit?'<button data-evidence>Load more evidence · '+Math.min(20,f.evidence.length-state.evidenceLimit)+' more</button>':'<p class="meta">No further family evidence</p>')+'</section><section class="section"><h3>Unavailable / Unknown</h3><p>Compatibility: UNKNOWN<br>Installed state: UNKNOWN<br>Source preview: Unavailable in Registry mode</p><p class="meta">No fixture source code is substituted for Registry records.</p></section>';
}
function clearDetail(){state.selected=null;state.evidenceLimit=20;newBoundary=false}
function navigate(page,category=''){clearDetail();state.highlight=null;state.page=page;state.category=category;state.query='';state.limit=12;state.scenario='normal';$('#scenario').value='normal';render();$('#catalog').scrollTop=0;$('#catalog').focus();window.scrollTo(0,0)}
document.addEventListener('click',e=>{
const b=e.target.closest('button');if(!b)return;
if(b.dataset.nav)navigate(b.dataset.nav);
else if(b.hasAttribute('data-category'))navigate('catalog',b.dataset.category);
else if(b.hasAttribute('data-all'))navigate('catalog');
else if(b.dataset.family){state.highlight=b.id;origin={id:b.id,catalogScroll:$('#catalog').scrollTop,windowScroll:window.scrollY};state.selected=b.dataset.family;state.evidenceLimit=20;newBoundary=false;renderResults();renderDetail();$('#inspector').scrollTop=0;$('#detail-heading').focus({preventScroll:true});if(innerWidth<=900)$('#inspector').scrollIntoView({block:'start'});announce('Inspector opened');}
else if(b.hasAttribute('data-back')){clearDetail();render();if(origin){$('#catalog').scrollTop=origin.catalogScroll;window.scrollTo(0,origin.windowScroll);const row=document.getElementById(origin.id);if(row){row.focus({preventScroll:true});const r=row.getBoundingClientRect(),panel=$('#catalog').getBoundingClientRect();const split=innerWidth>900&&innerHeight>=650;const top=split?panel.top:0,bottom=split?panel.bottom:innerHeight;if(r.top<top||r.bottom>bottom)row.scrollIntoView({block:r.height>bottom-top?'start':'nearest'});}}announce('Returned to selected tool');}
else if(b.dataset.mode){state.mode=b.dataset.mode;render();document.querySelector('[data-mode="'+state.mode+'"]').focus();}
else if(b.hasAttribute('data-more')){state.limit+=12;renderResults();announce('Next synthetic page appended');}
else if(b.hasAttribute('data-evidence')){const oldScroll=$('#inspector').scrollTop,oldWindow=window.scrollY;state.evidenceLimit+=20;newBoundary=true;renderDetail();$('#inspector').scrollTop=oldScroll;window.scrollTo(0,oldWindow);const first=$('#evidence-21');first.focus({preventScroll:true});first.scrollIntoView({block:'nearest'});announce('New family evidence appended');}
else if(b.hasAttribute('data-clear')){state.query='';render();$('#search').focus();}
else if(b.hasAttribute('data-recover')){state.scenario='normal';$('#scenario').value='normal';clearDetail();state.page='catalog';render();$('#catalog').focus();announce('Synthetic catalog refreshed');}
});
let searchTimer;
document.addEventListener('input',e=>{if(e.target.id==='search'){clearTimeout(searchTimer);searchTimer=setTimeout(()=>{state.query=e.target.value;state.limit=12;state.highlight=null;clearDetail();renderResults();renderDetail();announce('Search results updated');},150)}});
document.addEventListener('change',e=>{
if(e.target.id==='sort'){state.sort=e.target.value;renderResults();}
if(e.target.id==='density'){state.density=e.target.value;$('#catalog').classList.toggle('dense',state.density==='dense');}
if(e.target.id==='scenario'){clearDetail();state.scenario=e.target.value;if(['unknown','413'].includes(state.scenario)){state.page='catalog';state.category='';state.query='';if(state.scenario==='413')state.selected='synthetic-family-2';}render();$('#catalog').focus();}
});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&state.selected){e.preventDefault();$('[data-back]').click()}});
const initial=new URLSearchParams(location.search);
if(['home','categories','catalog'].includes(initial.get('view')))state.page=initial.get('view');
if(initial.get('density')==='dense')state.density='dense';
if(initial.get('mode')==='compact')state.mode='compact';
if(initial.get('tool')){state.page='catalog';state.selected='synthetic-family-'+initial.get('tool');state.highlight=state.selected;}
render();