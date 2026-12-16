"""Copy an allowlist only. Local profiles are excluded."""
from pathlib import Path
import hashlib,shutil,json,sys
HERE=Path(__file__).resolve().parent
L=HERE.parents[2]/'modeler-lab-p031'
D=L/'delivery'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def copy(f,rel):
    target=D/rel
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(f,target)
    assert sha(target)==sha(f)
src=L/'final01/run00'
for tag in ['final01','kit02','replay01']:
    folder=L/tag/'run00'
    p=json.loads((folder/'process.json').read_bytes())
    assert p['peers_unchanged'] and p['ports_unchanged'] and not p['rc']
    for f in ['process.json','verified.json']:copy(folder/f,'proof/'+('' if tag=='final01' else tag+'-')+f)
    if tag!='replay01':
        for f in folder.glob('*.png'):copy(f,'views/'+('Kit-' if tag=='kit02' else '')+f.name)
assert sha(src/'readback.json')==sha(L/'replay01/run00/readback.json')
assert json.loads((src/'readback.json').read_bytes())['cameras']==json.loads((L.parent/'modeler-lab-p03/final02/run00/readback.json').read_bytes())['cameras']
for file in ('ArenaKit.ma','ArenaKit.fbx'):copy(src/file,file)
copy(L/'kit02/run00/ArenaKit_kit02.ma','Modules.ma')
copy(src/'audit.json','proof/audit.json')
copy(L/'first/run00/audit.json','proof/first-audit.json')
copy(L/'first/run00/Hero-color.png','views/First.png')
(D/'proof/replay.json').write_text(json.dumps(dict(readback_sha256=sha(src/'readback.json'),replay_sha256=sha(L/'replay01/run00/readback.json'),p03_cameras_equal=True,baseline_glb_sha256=sha(L/'P03.glb')),indent=2))
(D/'.gitattributes').write_text('* -text\n',newline='\n')
(D/'SHA256SUMS.txt').write_text(''.join(sha(f)+'  '+f.relative_to(D).as_posix()+'\n' for f in sorted(D.rglob('*')) if f.is_file() and f.name!='SHA256SUMS.txt'),newline='\n')
print('Bytes',sum(f.stat().st_size for f in D.rglob('*') if f.is_file()))
