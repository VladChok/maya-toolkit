"""Validate independent archive + manifest pins and every member before creating the QA copy."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
import zipfile

def sha(data):return hashlib.sha256(data).hexdigest()
def extract(archive,destination,expected_zip,expected_manifest):
    if archive.stat().st_size>65*1024**2:
        raise ValueError('HOLD_ARCHIVE_SIZE')
    sealed=archive.read_bytes()
    if sha(sealed)!=expected_zip:
        raise ValueError('HOLD_ARCHIVE_HASH')
    if os.path.lexists(destination):
        raise ValueError('HOLD_DESTINATION_OCCUPIED')
    destination=destination.absolute()
    if (destination.resolve()!=destination or not destination.parent.is_dir()
            or destination.is_relative_to(Path.home()/'Documents'/'maya')):
        raise ValueError('HOLD_DESTINATION_LOCATION')
    with zipfile.ZipFile(io.BytesIO(sealed)) as z:
        info=z.infolist()
        names=[f.filename for f in info]
        if (len(names)!=len(set(n.casefold() for n in names)) or len(names)>2000 or
                sum(f.file_size for f in info)>64*1024**2 or 'RC02_Manifest.json' not in names):
            raise ValueError('HOLD_ARCHIVE_LAYOUT')
        for f in info:
            parts=f.filename.split('/')
            if (f.flag_bits & 1 or f.is_dir() or f.compress_type!=zipfile.ZIP_STORED or
                    f.external_attr>>16!=0o100644 or any(
                    not p or p in ('.','..') or p.rstrip('. ')!=p or PureWindowsPath(p).is_reserved() or
                    any(c in p for c in '\\:"<>|*?') or any(ord(c)<32 for c in p) for p in parts)):
                raise ValueError('HOLD_MEMBER_NAME_OR_TYPE')
        manifest=z.read('RC02_Manifest.json')
        if sha(manifest)!=expected_manifest: raise ValueError('HOLD_MANIFEST_HASH')
        m=json.loads(manifest)
        if set(m)!= {'schema','files'} or m['schema']!='forge-internal-rc/2' or set(m['files'])!=set(names)-{'RC02_Manifest.json'}:
            raise ValueError('HOLD_UNDECLARED_MEMBER')
        table={name:z.read(name) for name in names}
        if any(sha(table[p])!=pin for p,pin in m['files'].items()):
            raise ValueError('HOLD_MEMBER_HASH')
    # Destination and its parent are operator-selected local QA paths.
    with TemporaryDirectory(dir=destination.parent) as tmp:
        staged=Path(tmp)/'ready'
        staged.mkdir()
        for name,data in table.items():
            target=staged/name
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as stream:stream.write(data)
        if any(sha((staged/n).read_bytes())!=sha(b) for n,b in table.items()):
            raise ValueError('HOLD_STORAGE_READBACK')
        staged.rename(destination)
    return dict(status='VERIFIED_EXTRACTED',files=len(table),archive_sha256=expected_zip,manifest_sha256=expected_manifest)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('archive',type=Path);p.add_argument('directory',type=Path)
    p.add_argument('--archive-sha256',required=True);p.add_argument('--manifest-sha256',required=True)
    args=p.parse_args()
    print(json.dumps(extract(args.archive,args.directory,args.archive_sha256,args.manifest_sha256)))
