"""Verify a blocked P03.2 delivery without promoting offline tests to UI proof."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile


def verify(root):
    root=Path(root)
    manifest=json.loads((root/'SHA256.json').read_text())
    for name,expected in manifest['files'].items():
        path=root/name
        if Path(name).is_absolute() or '..' in Path(name).parts: raise ValueError('MANIFEST_PATH')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=expected: raise ValueError('HASH_MISMATCH: '+name)
    before=json.loads((root/'discovery-before.json').read_text())
    after=json.loads((root/'discovery-after.json').read_text())
    if before['installed_files']!=after['installed_files']: raise ValueError('INSTALLED_SOURCE_CHANGED')
    history=json.loads((root/'attempt-history.json').read_text())
    if history['status']!='HOLD' or history['manual_fallback']: raise ValueError('UNSUPPORTED_UI_CLAIM')
    for attempt in history['attempts']:
        if attempt['autonomous_timer']!='NOT_VERIFIED': raise ValueError('UNSUPPORTED_TIMER_CLAIM')
        host=json.loads((root/attempt['directory']/'host-receipt.json').read_text())
        if not all(host[k] for k in ('installed_sources_unchanged','original_listeners_preserved','working_pids_preserved','child_gone')):
            raise ValueError('HOST_PRESERVATION')
    for name in ('regression.log','archive-regression.log'):
        log=(root/name).read_text()
        if not log.rstrip().endswith('OK') or not re.search(r'Ran 90 tests in ',log): raise ValueError('REGRESSION_FAILED')
    source=json.loads((root/'source-receipt.json').read_text())
    with zipfile.ZipFile(root/'FORGE-CODE-MODE-P03.2-source.zip') as archive:
        if archive.comment.decode()!=source['commit']: raise ValueError('COMMIT_MISMATCH')
        if set(archive.namelist())!=set(source['archive_entries']): raise ValueError('SOURCE_INVENTORY')
        for name,expected in source['archive_file_sha256'].items():
            if hashlib.sha256(archive.read(name)).hexdigest()!=expected: raise ValueError('SOURCE_HASH')
    return dict(evidence_integrity='PASS',integration='HOLD',autonomous_timer='NOT_VERIFIED',
                blocker='ADLSDK_STATUS_LICENSE_CHECKOUT_ERROR',regression=90,manual_fallback=False,
                installed_source_files=len(before['installed_files']),checksums=len(manifest['files']),commit=source['commit'])


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--evidence',required=True,type=Path)
    print(json.dumps(verify(p.parse_args().evidence),indent=2))
