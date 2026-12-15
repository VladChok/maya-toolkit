"""Seal a blind comparison. Writes no mapping or metadata under the shareable tree."""
import json,sys,hashlib,zipfile
from pathlib import Path
from PIL import Image,ImageDraw
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from modeler_lab.plan import LAB,pin,save,require
from modeler_lab.compare import blind_packet,RUBRIC,summarize


def read(p):
    return json.loads(p.read_bytes())


def split_packet(root,roots):
    from modeler_lab.capture import frames
    from modeler_lab.plan import verify
    import secrets
    verify(root)
    order=['A','B']
    secrets.SystemRandom().shuffle(order)
    views=root/'blind/views'
    views.mkdir(parents=True)
    key={}
    for label,arm in zip('XY',order):
        folder=roots[arm]/arm
        trial=read(folder/'trial.json')
        final=trial['captures'][-1]
        src=folder/f"view-{len(trial['captures'])}"
        require(frames(src)==final['images'],'DRIFT')
        dest=views/label
        dest.mkdir()
        for v in ('front','rear','side','three_quarter'):
            for suffix in ('','_mask','_wire'):
                name=v+suffix+'.png'
                data=(src/name).read_bytes()
                require(hashlib.sha256(data).hexdigest()==final['files'][name],'BLIND_HASH')
                (dest/name).write_bytes(data)
        key[label]=dict(arm=arm,trial_sha256=pin(folder/'trial.json'))
    save(views.parent/'private-key.json',key)
    save(views/'rubric.json',RUBRIC)
    return views


def seal(root,roots=None):
    blank=dict(art=dict.fromkeys(RUBRIC['art']),geometry=dict.fromkeys(RUBRIC['geometry']),
               notes='',gates=dict.fromkeys(RUBRIC['gates']))
    for arm in ('A','B'):
        f=(roots[arm] if roots else root)/arm
        require(pin(f/'Result.ma')==read(f/'export.json')['sha256'],'MISSING_EXPORT')
        check=dict(art=dict.fromkeys(RUBRIC['art'],0),geometry=dict.fromkeys(RUBRIC['geometry'],0),
                   notes='File-integrity check only',gates=dict.fromkeys(RUBRIC['gates'],False),
                   trial_sha256=pin(f/'trial.json'),manual_interventions=0)
        summarize(roots[arm] if roots else root,arm,check)  # validate traces, never assign a human score
    target=root/'blind'
    folder=split_packet(root,roots) if roots else blind_packet(root,target)
    for label in ('X','Y'):
        for p in (folder/label).glob('*.png'):
            # Strip any embedded application identity or capture time.
            with Image.open(p) as im:
                data=im.convert('RGB')
            data.info.clear()
            data.save(p)
        with Image.open(folder/label/'front.png') as im:
            im.crop((500,325,720,605)).save(folder/label/'detail.png')
    save(folder/'review.json',dict(X=blank,Y=blank))
    for view in ('front','three_quarter','side','rear','front_wire','three_quarter_wire','detail'):
        sheet=Image.new('RGB',(1600,856),'#202326')
        for i,label in enumerate('XY'):
            with Image.open(folder/label/(view+'.png')) as src:
                size=min(790/src.width,790/src.height)
                tile=src.resize((round(src.width*size),round(src.height*size)),Image.Resampling.LANCZOS)
            sheet.paste(tile,(800*i+(800-tile.width)//2,52))
            ImageDraw.Draw(sheet).text((400+800*i,25),label,anchor='mm',fill='white',font_size=26)
        sheet.save(folder/(view+'.png'))
    files=sorted(p for p in folder.rglob('*') if p.is_file())
    save(target/'pixels.json',{p.relative_to(folder).as_posix():pin(p) for p in files})
    archive=target/'FlameCrest-XY.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for p in files:
            info=zipfile.ZipInfo(p.relative_to(folder).as_posix())
            z.writestr(info,p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(archive) as z:
        require(z.testzip() is None and {k:hashlib.sha256(z.read(k)).hexdigest()
                for k in z.namelist()}==read(target/'pixels.json'),'ARCHIVE')
    print(pin(archive),archive)


if __name__=='__main__':
    n=sys.argv[1]
    require(len(n)==2 and n.isdigit(),'PAIR')
    seal(LAB/('run-'+n))
