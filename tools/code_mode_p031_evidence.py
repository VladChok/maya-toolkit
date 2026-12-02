"""Read-only verification of frozen P03.1 delivery; no Maya or network access."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile


def verify(root):
    root = Path(root)
    manifest = json.loads((root/'SHA256.json').read_text())
    for name, expected in manifest['files'].items():
        path = root/name
        if Path(name).is_absolute() or '..' in Path(name).parts or not path.is_relative_to(root):
            raise ValueError('UNSAFE_MANIFEST_PATH')
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('EVIDENCE_CHECKSUM_MISMATCH: '+name)
    before = json.loads((root/'discovery-before.json').read_text())
    after = json.loads((root/'discovery-after.json').read_text())
    if before['installed_files'] != after['installed_files']:
        raise ValueError('INSTALLED_SOURCES_CHANGED')
    native = json.loads((root/'native-final-verified/native-result.json').read_text())
    host = json.loads((root/'native-final-verified/host-receipt.json').read_text())
    if (native['status'] != 'PASS' or native['before_sha256'] != native['after_sha256']
            or native['listeners_started'] != 0 or native['command_ports_created'] != 0
            or host['returncode'] != 0 or not host['installed_sources_unchanged']):
        raise ValueError('NATIVE_EVIDENCE_FAILED')
    if (root/'native-final-verified/preservation-before.json').read_bytes() != (root/'native-final-verified/preservation-after.json').read_bytes():
        raise ValueError('PRESERVATION_ORACLE_MISMATCH')
    rpc = json.loads((root/'rpc-qa/receipt.json').read_text())
    if rpc['status'] != 'PASS' or rpc['count'] != 10 or not rpc['sources_unchanged']:
        raise ValueError('RPC_EVIDENCE_FAILED')
    log = (root/'regression.log').read_text()
    count = re.search(r'Ran (\d+) tests? in ', log)
    if count is None or not log.rstrip().endswith('OK'):
        raise ValueError('REGRESSION_FAILED')
    report = json.loads((root/'source-receipt.json').read_text())
    with zipfile.ZipFile(root/'FORGE-CODE-MODE-P03.1-source.zip') as archive:
        if archive.comment.decode() != report['commit']:
            raise ValueError('SOURCE_COMMIT_MISMATCH')
        for name, expected in report['archive_file_sha256'].items():
            if hashlib.sha256(archive.read(name)).hexdigest() != expected:
                raise ValueError('SOURCE_FILE_MISMATCH: '+name)
        if set(archive.namelist()) != set(report['archive_entries']):
            raise ValueError('SOURCE_ARCHIVE_INVENTORY_CHANGED')
    return dict(status='PASS', checksums=len(manifest['files']), regression_tests=int(count.group(1)),
                installed_source_files=len(before['installed_files']), native_dispatch=native['dispatch'],
                rpc_checks=rpc['count'], commit=report['commit'], production='HOLD')


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--evidence', required=True, type=Path)
    print(json.dumps(verify(p.parse_args().evidence), indent=2))
