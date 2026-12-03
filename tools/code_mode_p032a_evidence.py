"""Read-only validation of P03.2a evidence, preserving limited native acceptance."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def verify(root):
    root=Path(root)
    manifest=json.loads((root/'SHA256.json').read_text())
    for name,checksum in manifest['files'].items():
        if Path(name).is_absolute() or '..' in Path(name).parts: raise ValueError('MANIFEST_PATH')
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=checksum: raise ValueError('HASH_MISMATCH: '+name)
    inventory=json.loads((root/'installation.json').read_text())
    if not all(inventory[k] for k in ('service_running','previous_native_maya_matches','previous_native_mayapy_matches','previous_on_disk_bin_matches')):
        raise ValueError('INSTALLATION_EVIDENCE')
    history=json.loads((root/'attempt-summary.json').read_text())
    cases={a['name']:a for a in history['attempts']}
    if cases['preflight-prefs-v3']['returncode']!=0 or cases['preflight-job-one']['license_error']!='ADLSDK_STATUS_LICENSE_CHECKOUT_ERROR':
        raise ValueError('CONTROL_EVIDENCE')
    ui=cases['ui-timer-job-eight']
    if not ui['autonomous_timer_observed'] or ui['native_read_events']!=1 or not ui['exit_timer_removed']:
        raise ValueError('TIMER_EVIDENCE')
    if history['queue']!='HOLD_BASELINE_DRIFT' or history['production']!='HOLD': raise ValueError('ACCEPTANCE_SCOPE')
    if not json.loads((root/'final-cleanup.json').read_text())['all_owned_children_gone']: raise ValueError('CLEANUP')
    for name in ('regression.log','archive-regression.log'):
        text=(root/name).read_text()
        if 'Ran 97 tests in ' not in text or not text.rstrip().endswith('OK'): raise ValueError('REGRESSION')
    receipt=json.loads((root/'source-receipt.json').read_text())
    with zipfile.ZipFile(root/'FORGE-P03.2a-source.zip') as archive:
        if archive.comment.decode()!=receipt['commit']: raise ValueError('SOURCE_COMMIT')
        for name,expected in receipt['archive_file_sha256'].items():
            if hashlib.sha256(archive.read(name)).hexdigest()!=expected: raise ValueError('SOURCE_FILE')
    return dict(integrity='PASS',regression=97,license_factor='ONE_PROCESS_JOB_LIMIT_REPRODUCED',
                autonomous_timer='OBSERVED',native_read_events=1,full_queue='HOLD',production='HOLD',
                checksums=len(manifest['files']),commit=receipt['commit'])


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--evidence',required=True,type=Path)
    print(json.dumps(verify(p.parse_args().evidence),indent=2))
