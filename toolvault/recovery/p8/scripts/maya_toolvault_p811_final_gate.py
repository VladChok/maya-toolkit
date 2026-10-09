#!/usr/bin/env python3
"""P8.11: Windows read-only final gate for P8.9. No install or rollback calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

EXPECTED = {'PlugIt': 291, 'ziRail': 10, 'Quick Copy Paste': 1}
TESTED_SHA256 = '1474ef0f67eb078e32a19967832b98ef5abdc89f3691588068fcf925366fdd7c'

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def main():
    p = argparse.ArgumentParser(description='P8.11 read-only final gate; no installation')
    p.add_argument('--installer', required=True)
    p.add_argument('--staging', required=True)
    p.add_argument('--maya-dir', required=True)
    p.add_argument('--report', required=True)
    args = p.parse_args()
    if os.name != 'nt':
        raise SystemExit('BLOCKED: WINDOWS_REQUIRED')
    installer, staging, report = map(Path, (args.installer, args.staging, args.report))
    result = {
        'schema': 'maya_toolvault_p811_final_gate_v0.1',
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'mode': 'READ_ONLY_PREFLIGHT',
        'install_executed': False,
        'rollback_executed': False,
        'tested_installer_sha256': TESTED_SHA256,
        'observed_installer_sha256': None,
        'packages': {},
        'issues': [],
        'decision': 'BLOCKED',
    }
    if not installer.is_file() or installer.is_symlink():
        result['issues'].append('INSTALLER_MISSING_OR_LINK')
    else:
        result['observed_installer_sha256'] = digest(installer)
        if result['observed_installer_sha256'] != TESTED_SHA256:
            result['issues'].append('INSTALLER_HASH_DIFFERS_FROM_P810_TESTED')
    if not staging.is_file() or staging.is_symlink():
        result['issues'].append('STAGING_MISSING_OR_LINK')
    if not result['issues']:
        for name, count in EXPECTED.items():
            command = [sys.executable, str(installer), 'preflight', '--staging', str(staging),
                       '--maya-dir', args.maya_dir, '--package', name]
            try:
                proc = subprocess.run(command, capture_output=True, text=True, timeout=180,
                                      check=False, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                if proc.returncode != 0:
                    result['packages'][name] = {'status': 'FAILED', 'returncode': proc.returncode,
                                                'error_tail': proc.stderr[-500:] or proc.stdout[-500:]}
                    result['issues'].append('PREFLIGHT_PROCESS_FAILED:' + name)
                    continue
                data = json.loads(proc.stdout)
                ok = (data.get('command') == 'preflight' and data.get('package') == name
                      and data.get('files') == count and data.get('issues') == []
                      and data.get('install_executed') is False
                      and data.get('decision') == 'READY_FOR_REVIEW_NOT_INSTALL')
                result['packages'][name] = {'status': 'PASS' if ok else 'FAILED',
                                            'files': data.get('files'), 'issues': data.get('issues')}
                if not ok:
                    result['issues'].append('PREFLIGHT_CONTRACT_FAILED:' + name)
            except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                result['packages'][name] = {'status': 'FAILED', 'error': type(exc).__name__}
                result['issues'].append('PREFLIGHT_EXCEPTION:' + name)
    if not result['issues'] and len(result['packages']) == 3:
        result['decision'] = 'FINAL_PREFLIGHT_PASSED_INSTALL_NOT_AUTHORIZED'
    # Reports only in an existing directory; never overwrite.
    if not report.parent.is_dir() or report.is_symlink() or report.exists():
        raise SystemExit('BLOCKED: REPORT_PARENT_MISSING_OR_REPORT_EXISTS')
    with report.open('x', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result['issues']:
        raise SystemExit(2)

if __name__ == '__main__':
    main()
