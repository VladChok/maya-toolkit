"""Rebuild the internal FORGE RC02 from exact Git objects, without merging or checking out branches."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import zipfile

BASE = '3ac9eefae5a2ed10aa50b98ec09fb32814db6db0'
ARTIST = 'tools/forge_artist/'
INSTALL = 'tools/forge_install/'
RELEASE = 'tools/forge_release/'
TOOLKIT = ('scripts/', 'tests/', 'contracts/', 'skills/', 'docs/architecture/forge/', 'docs/tools/')
SCOUT = 'p09/payload/maya/'
FILE = 'RC02_Manifest.json'
EXAMPLE = '08203d53b7cc0612fa8f76dc5870a37da4182d18a4b831adfe20da5b83e9f513'
GENERATOR = '27e0d52f621a64c25014e4884017ffd20012e92c4c58365f880df01a1ffda80b'

def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False)+'\n').encode('utf8')

def digest(data):
    return hashlib.sha256(data).hexdigest()

def git(repo,*args,input=None):
    return subprocess.run(['git','-c','safe.directory='+repo.as_posix(),'-C',repo,*args],
                          input=input,capture_output=True,check=True).stdout

def safe(name):
    # The candidate ships one set of case-independent local Windows paths.
    p=PurePosixPath(name)
    if (not name or p.is_absolute() or p.as_posix()!=name or '..' in p.parts or
            '__pycache__' in p.parts or p.suffix.lower() in ('.pyc','.pyo') or
            re.search(r'[\\\x00-\x1f:\x7f"<>|?*]',name) or
            any(part.rstrip(' .')!=part or part.upper().split('.')[0] in
                {'CON','NUL','AUX','PRN',*(f'COM{i}' for i in range(10)),*(f'LPT{i}' for i in range(10))}
                for part in p.parts)):
        raise ValueError('Unsafe candidate path: '+repr(name))

def paths(repo,rev):
    if not re.fullmatch(r'[0-9a-f]{40}',rev) or git(repo,'rev-parse',rev+'^{commit}').strip().decode()!=rev:
        raise ValueError('Expected full commit ID')
    rows={}
    for line in git(repo,'ls-tree','-rz',rev).split(b'\0'):
        if not line: continue
        fields,raw=line.split(b'\t',1)
        mode,kind,oid=fields.decode().split()
        name=raw.decode('utf8')
        rows[name]=(mode,kind,oid)
    return rows

def blobs(repo,tree,names):
    names=sorted(names)
    for name in names:
        safe(name)
        if tree[name][:2] not in (('100644','blob'),('100755','blob')):
            raise ValueError('Refuse non-regular Git member: '+name)
    ids=[tree[n][2] for n in names]
    data=git(repo,'cat-file','--batch',input=('\n'.join(ids)+'\n').encode()) if ids else b''
    start=0
    out={}
    for name,oid in zip(names,ids):
        i=data.index(b'\n',start)
        observed,kind,size=data[start:i].split()
        length=int(size)
        content=data[i+1:i+1+length]
        if (observed.decode()!=oid or kind!=b'blob' or len(content)!=length or data[i+1+length:i+2+length]!=b'\n'
                or hashlib.sha1(b'blob '+str(length).encode()+b'\0'+content).hexdigest()!=oid):
            raise ValueError('Git object boundary or identity mismatch')
        out[name]=content
        start=i+2+length
    if start!=len(data): raise ValueError('Unexpected Git bytes')
    return out

def union_paths(base,core,artist,installer,release):
    """Prove that every side-branch delta is an addition in its exclusive directory."""
    owners={}
    public={}
    for role,table,prefix in [('core',core,None),('artist',artist,ARTIST),('installer',installer,INSTALL),
                              ('release',release,RELEASE)]:
        changes={p for p in set(base)|set(table) if table.get(p)!=base.get(p)}
        aliases={p.casefold() for p in changes}
        if len(aliases)!=len(changes) or any(p in owners for p in aliases):
            raise ValueError('Overlapping branch changes')
        if prefix is not None:
            if not changes or any(not p.startswith(prefix) or p in base or p not in table for p in changes):
                raise ValueError('Unexpected '+role+' overlay')
        for p in aliases: owners[p]=role
        public[role]=sorted(changes)
    combined=set(core).union(*(public[side] for side in ('artist','installer','release')))
    folded={p.casefold() for p in combined}
    if len(combined)!=len(folded) or any(parent.as_posix().casefold() in folded
                for name in combined for parent in PurePosixPath(name).parents):
        raise ValueError('File and directory alias in candidate')
    return public

def example(script):
    if digest(script)!=GENERATOR:
        raise ValueError('Unreviewed example generator')
    with tempfile.TemporaryDirectory() as directory:
        tmp=Path(directory)
        generator=tmp/'fixture.py'
        generator.write_bytes(script)
        product=tmp/'ForgeBrackets.glb'
        subprocess.run([sys.executable,'-I','-B',generator,product,'--solid'],cwd=tmp,check=True,
                       capture_output=True,timeout=30)
        data=product.read_bytes()
        if digest(data)!=EXAMPLE: raise ValueError('Example generation changed')
        return data

def build(lock,repos,output):
    pins=lock['sources']
    if lock.get('schema')!='forge-rc-build/2' or set(pins)!=set(repos):
        raise ValueError('Invalid review lock')
    for stage in ('core','artist','installer','release'):
        git(repos[stage],'merge-base','--is-ancestor',BASE,pins[stage])
    tree={stage:paths(repo,pins[stage]) for stage,repo in repos.items()}
    base=paths(repos['core'],BASE)
    changes=union_paths(base,tree['core'],tree['artist'],tree['installer'],tree['release'])
    entries={}; origins={}
    def collect(stage,prefix,names):
        got=blobs(repos[stage],tree[stage],names)
        for name,data in got.items():
            path=prefix+name
            if path in entries: raise ValueError('Duplicate archive entry')
            entries[path]=data
            origins[path]=[stage,tree[stage][name][2]]
    collect('core','maya-toolkit/',[n for n in tree['core'] if n.startswith(TOOLKIT) or n in ('README.md','pyproject.toml')])
    collect('artist','maya-toolkit/',changes['artist'])
    collect('installer','maya-toolkit/',changes['installer'])
    collect('release','maya-toolkit/',changes['release'])
    fixture='p09/tests/forge_parts_fixture.py'
    collect('scout','mesh-scout/',[n for n in tree['scout'] if n.startswith(SCOUT) and n.endswith('.py') or n==fixture])
    entries['examples/ForgeBrackets.glb']=example(entries['mesh-scout/'+fixture])
    entries['Build_Lock.json']=canonical(lock)
    entries['Source_Revisions.json']=canonical({'sources':pins,'producer_references':lock['producer_references'],
        'common_toolkit_base':BASE,'branch_differences':changes,'git_blobs':origins})
    if Path(__file__).read_bytes().replace(b'\r\n',b'\n') != entries['maya-toolkit/'+RELEASE+'rebuild_rc02.py']:
        raise ValueError('Builder differs from its committed source')
    entries['RC02_START.md']=lock['start_md'].encode('utf8')
    entries[FILE]=canonical({'schema':'forge-internal-rc/2','files':{n:digest(v) for n,v in entries.items()}})
    if len({n.casefold() for n in entries})!=len(entries): raise ValueError('Case collision')
    for name in entries: safe(name)
    # STORE intentionally avoids linking reproducibility to an individual deflate version.
    if output.exists():
        raise ValueError('Choose a new output path')
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        staged=Path(temporary)/'candidate.zip'
        with zipfile.ZipFile(staged,'x',compression=zipfile.ZIP_STORED,allowZip64=False) as archive:
            for name,content in sorted(entries.items()):
                info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
                info.create_system=3
                info.external_attr=0o100644 << 16
                archive.writestr(info,content,compress_type=zipfile.ZIP_STORED)
        with zipfile.ZipFile(staged) as check:
            if check.namelist()!=sorted(entries) or any(check.read(n)!=v for n,v in entries.items()):
                raise ValueError('ZIP contents differ from selected source bytes')
        # Create the public name only once the archive is verified; racing writers lose.
        import os
        os.link(staged,output)
    return {'sha256':digest(output.read_bytes()),'manifest_sha256':digest(entries[FILE]),'files':len(entries),
            'size_bytes':output.stat().st_size,'source_revisions_sha256':digest(entries['Source_Revisions.json'])}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--lock-sha256',required=True)
    for role in ('core','artist','installer','release','scout'):
        parser.add_argument('--'+role,type=Path,required=True)
    args=parser.parse_args()
    lock_bytes=args.lock.read_bytes()
    if digest(lock_bytes)!=args.lock_sha256:
        raise SystemExit('HOLD_BUILD_LOCK_DIGEST')
    print(json.dumps(build(json.loads(lock_bytes),
          {role:getattr(args,role).resolve() for role in ('core','artist','installer','release','scout')},args.output)))
