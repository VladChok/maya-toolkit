"""Copy an allowlist only. Local profiles are excluded."""
from pathlib import Path
import hashlib,shutil,json,sys
HERE=Path(__file__).resolve().parent
L=HERE.parents[2]/'modeler-lab-p032'
D=L/'delivery'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def copy(f,rel):
    target=D/rel
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(f,target)
    assert sha(target)==sha(f)
src=L/'final04/run00'
for tag in ['final04','kit02','replay02']:
    folder=L/tag/'run00'
    p=json.loads((folder/'process.json').read_bytes())
    assert p['peers_unchanged'] and p['ports_unchanged'] and not p['rc']
    for f in ['process.json','verified.json']:copy(folder/f,'proof/'+('' if tag=='final04' else tag+'-')+f)
    if tag!='replay02':
        for f in folder.glob('*.png'):copy(f,'views/'+('Kit-' if tag=='kit02' else '')+f.name)
assert sha(src/'readback.json')==sha(L/'replay02/run00/readback.json')
old=L.parent/'modeler-lab-p031/delivery'
read=lambda path:json.loads(path.read_bytes())
assert all(read(src/'readback.json')['cameras'][k]==c for k,c in read(old/'layout.json')['cameras'].items())
assert sha(L/'Base.ma')==sha(old/'ArenaKit.ma')
for file in ['layout.json','library.json']:copy(src.parent/file,file)
for tag in ['transfer01','transfer02','art01','art02','final03']:
    copy(L/tag/'run00/audit.json','proof/'+tag+'-audit.json')
copy(L/'transfer02/run00/Hero-gray.png','views/Transfer.png')
copy(L/'art01/run00/Front-color.png','views/First.png')
(D/'proof/replay.json').write_text(json.dumps(dict(snapshot=sha(src/'readback.json'),replay=sha(L/'replay02/run00/readback.json'),baseline=sha(L/'Base.ma'),preserved_cameras=7,grass_same=read(D/'coordinates.json')==read(old/'coordinates.json')),indent=2))
for file in ('ArenaFront.ma','ArenaFront.fbx'):copy(src/file,file)
copy(L/'kit02/run00/ArenaFront_kit02.ma','Modules.ma')
copy(src/'audit.json','proof/audit.json')
(D/'.gitattributes').write_text('* -text\n',newline='\n')
(D/'SHA256SUMS.txt').write_text(''.join(sha(f)+'  '+f.relative_to(D).as_posix()+'\n' for f in sorted(D.rglob('*')) if f.is_file() and f.name!='SHA256SUMS.txt'),newline='\n')
print('Bytes',sum(f.stat().st_size for f in D.rglob('*') if f.is_file()))
