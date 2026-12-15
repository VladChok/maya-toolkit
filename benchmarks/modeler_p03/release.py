"""Collect only replayable outputs. Never copy Maya profiles, env, or transient receipts."""
import sys,hashlib,json,math,shutil,collections,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from arena import HOME as H,build
from sector_input import extract
read=lambda f:json.loads(f.read_bytes())
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def same(shape):
    # Normalize yaw and translation, keep vertex order, scale, and face indices.
    pts=[p for s in shape for p in s['v']]
    x0,y0,z0=pts[0]
    x,y,z=next(p for p in pts if math.hypot(p[0]-x0,p[2]-z0)>.0001)
    a=math.atan2(x-x0,z-z0)
    def key(x,y,z):
        return tuple(round(v*1e5) for v in ((x-x0)*math.cos(a)-(z-z0)*math.sin(a),y-y0,(x-x0)*math.sin(a)+(z-z0)*math.cos(a)))
    return tuple(key(*p) for p in pts),tuple(tuple(tuple(f) for f in s['f']) for s in shape)
def collect():
    d=H/'final02/run00';out=H/'delivery';dst=out/'proof'
    dst.mkdir(exist_ok=True,parents=True)
    def dump(n,obj):
        (dst/n).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf-8',newline='\n')
    def cp(src,to):
        target=out/to
        target.parent.mkdir(exist_ok=True,parents=True)
        if not target.exists():shutil.copyfile(src,target)
        assert sha(target)==sha(src)
    source=read(d.parent/'source.json')
    assert json.loads(json.dumps(build('final02')))==source
    info=read(d/'verified.json')
    groups=source['groups']
    by_family=collections.Counter(re.sub(r'_(East|West|[0-9]+)$','',s) for s in groups)
    geom=len(set(same(shape) for shape in groups.values()))
    print('families',len(by_family),'unique',geom)
    dump('modules.json',dict(families=by_family,shape_count=info['meshes'],unique_ordered_yaw_normalized=geom))
    for name,field in [('FloatingArena.ma','sha256'),('FloatingArena.fbx','fbx_sha256')]:
        assert sha(d/name)==info[field]
        cp(d/name,name)
    for f in d.glob('*.png'):cp(f,'views/'+f.name)
    for fn in ['verified.json','process.json','audit.json']:cp(d/fn,'proof/'+fn)
    assert not any(read(d/'audit.json')[k] for k in ('degenerate','nonmanifold_or_boundary_edges','folded','identical_triangles','disconnected_clusters'))
    for ver,views in [('block','Hero-gray Plan-gray Elevation-gray Below-gray Reverse-gray'),('detail','Hero-gray Sector-color Undercroft-gray'),('foliage','Hero-color Below-gray')]:
        for v in views.split():cp(H/ver/'run00'/(v+'.png'),'history/'+ver+'-'+v+'.png')
    cp(H/'block/run00/FloatingArena_block.ma','history/FloatingArena_block.ma')
    for ver in ('foliage','final01'):cp(H/ver/'run00/audit.json','proof/'+ver+'-audit.json')
    sect=H/'sector/sector03'
    assert read(sect/'input.json')==extract(source)
    cp(sect/'input.json','proof/sector-input.json')
    records=[]
    for run in ['sector01','sector02','sector03']:
        root=H/'sector'/run
        su=read(root/'summary.json')
        assert su['status']=='PASS'
        rows=[]
        for folder,h in su['rows'].items():
            assert sha(root/folder/'compare.json')==h
            r=read(root/folder/'compare.json')
            assert r['compare']['status']=='MATCH' and r['compare']['max_ab_point']==0
            for arm in 'AB':
                z=root/folder/arm
                assert sha(z/'native.json')==r[arm]['native'] and sha(z/'Result.ma')==r[arm]['export']
                raw=read(z/'native.json')
                assert all(raw[k] for k in ('undo','redo','identity','reopen','closed_scene')) and raw['trust']=='EMPTY'
                r[arm].pop('preview',None)
                r[arm].update({k:raw[k] for k in ('reopen_max_point','reopen_mesh_equal','reopen_deltas','reopen_digest') if k in raw})
                if run=='sector03':
                    assert r[arm]['reopen_digest']==r['compare']['reopen_digest']
                    cp(z/'Result.ma','sector/'+folder+'-'+arm+'.ma')
            rows.append(r)
        su.pop('rows');su.update(packets_detail=rows,preview_total_ms=sum(r['B']['preview_ms'] for r in rows),admission_total_ms=sum(r['B']['apply_admission_ms'] for r in rows))
        records.append(su)
        print(run,su['totals'],su['preview_total_ms'],su['admission_total_ms'])
    dump('sector-results.json',records)
    print('OK',len(list(out.rglob('*'))))
if __name__=='__main__':collect()
