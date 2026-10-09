#!/usr/bin/env python3
"""ToolVault P8.6: STRICTLY READ-ONLY installer rehearsal. No apply mode."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
from datetime import datetime, timezone

SCHEMA = 'maya_toolvault_p85_transaction_draft_v0.1'
EXPECTED = {'PlugIt': 291, 'ziRail': 10, 'Quick Copy Paste': 1}
SOURCE_ROOT = PureWindowsPath(r'<LOCAL_PATH>')

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def inside(child, parent):
    c, p = PureWindowsPath(child), PureWindowsPath(parent)
    return c != p and p in c.parents

def main():
    ap = argparse.ArgumentParser(description='P8.6 read-only pre-install rehearsal; NEVER installs')
    ap.add_argument('--staging', required=True, help='P8.5 staging JSON')
    ap.add_argument('--maya-dir', default=str(Path.home() / 'Documents' / 'maya'))
    ap.add_argument('--report', help='Optional report destination (default TEMP)')
    args = ap.parse_args()
    staging = Path(args.staging).expanduser()
    data = json.loads(staging.read_text(encoding='utf-8-sig'))
    issues = []
    rows = []
    if data.get('schema') != SCHEMA or data.get('policy') != 'READ_ONLY_NO_INSTALL':
        issues.append('INVALID_STAGING_SCHEMA_OR_POLICY')
    if data.get('install_authorized') is not False or data.get('installer_present') is not False:
        issues.append('STAGING_FLAGS_UNEXPECTED')
    pkgs = data.get('packages', {})
    if set(pkgs) != set(EXPECTED):
        issues.append('PACKAGE_SET_MISMATCH')
    maya_root = PureWindowsPath(args.maya_dir)
    if os.name != 'nt':
        issues.append('WINDOWS_REQUIRED')
    seen = set()
    for pkg, expected_count in EXPECTED.items():
        block = pkgs.get(pkg, {})
        entries = block.get('entries', [])
        if (len(entries) != expected_count or block.get('files') != expected_count
            or block.get('checked') != expected_count or block.get('issues') != {}
            or block.get('state') != 'STAGED_READ_ONLY'):
            issues.append('PACKAGE_INTEGRITY_FAILED:' + pkg)
        for i, entry in enumerate(entries):
            src_raw, dst_raw, sha = entry.get('source',''), entry.get('destination',''), entry.get('sha256','')
            row = {'package': pkg, 'index': i, 'destination': dst_raw, 'status': 'UNVERIFIED'}
            rows.append(row)
            if (entry.get('operation') != 'CREATE_ONLY' or
                entry.get('rollback') != 'DELETE_ONLY_IF_SHA256_MATCHES'):
                row['status'] = 'INVALID_OPERATION'; issues.append('INVALID_OPERATION'); continue
            if not (len(sha) == 64 and all(c in '0123456789abcdef' for c in sha)):
                row['status'] = 'INVALID_SHA'; issues.append('INVALID_SHA'); continue
            if not inside(src_raw, SOURCE_ROOT):
                row['status'] = 'SOURCE_OUTSIDE_CLEAN'; issues.append('SOURCE_OUTSIDE_CLEAN'); continue
            target_root = maya_root / '2026'
            if not (inside(dst_raw, target_root / 'scripts') or inside(dst_raw, target_root / 'plug-ins') or PureWindowsPath(dst_raw).parent == target_root / 'plug-ins'):
                row['status'] = 'DEST_OUTSIDE_MAYA2026'; issues.append('DEST_OUTSIDE_MAYA2026'); continue
            if pkg == 'PlugIt' and not inside(dst_raw, target_root / 'scripts' / 'PlugIt'):
                row['status'] = 'PLUGIT_BAD_DEST'; issues.append('PLUGIT_BAD_DEST'); continue
            if pkg == 'Quick Copy Paste' and PureWindowsPath(dst_raw) != target_root / 'scripts' / 'idTools.py':
                row['status'] = 'QUICK_COPY_BAD_DEST'; issues.append('QUICK_COPY_BAD_DEST'); continue
            if pkg == 'ziRail' and not (inside(dst_raw, target_root / 'scripts') or
                                       PureWindowsPath(dst_raw).parent == target_root / 'plug-ins'):
                row['status'] = 'ZIRAIL_BAD_DEST'; issues.append('ZIRAIL_BAD_DEST'); continue
            key = str(PureWindowsPath(dst_raw)).casefold()
            if key in seen:
                row['status'] = 'DUPLICATE_DEST'; issues.append('DUPLICATE_DEST'); continue
            seen.add(key)
            if os.name != 'nt':
                row['status'] = 'WINDOWS_REQUIRED'; continue
            src, dst = Path(src_raw), Path(dst_raw)
            try:
                if not src.is_file():
                    row['status'] = 'SOURCE_MISSING'; issues.append('SOURCE_MISSING'); continue
                if src.is_symlink():
                    row['status'] = 'SOURCE_SYMLINK'; issues.append('SOURCE_SYMLINK'); continue
                if digest(src) != sha:
                    row['status'] = 'SOURCE_HASH_MISMATCH'; issues.append('SOURCE_HASH_MISMATCH'); continue
                if dst.exists() or dst.is_symlink():
                    row['status'] = 'DEST_EXISTS'; issues.append('DEST_EXISTS'); continue
                if any(p.is_symlink() for p in list(dst.parents) if p.exists()):
                    row['status'] = 'DEST_PARENT_SYMLINK'; issues.append('DEST_PARENT_SYMLINK'); continue
                row['status'] = 'WOULD_CREATE'
            except OSError as exc:
                row['status'] = 'IO_ERROR'; row['error_type'] = type(exc).__name__; issues.append('IO_ERROR')
    counts = {}
    for row in rows:
        counts[row['status']] = counts.get(row['status'], 0) + 1
    result = {
        'schema': 'maya_toolvault_p86_dry_run_v0.1',
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'mode': 'DRY_RUN_ONLY', 'install_executed': False,
        'staging_file': str(staging), 'maya_dir': args.maya_dir,
        'expected_files': sum(EXPECTED.values()), 'actual_files': len(rows),
        'counts': counts, 'issues': sorted(set(issues)),
        'decision': ('READY_FOR_REVIEW_NOT_INSTALL' if not issues and len(rows) == 302 else 'BLOCKED'),
        'rows': rows
    }
    report = Path(args.report) if args.report else Path(os.environ.get('TEMP', os.environ.get('TMPDIR', '/tmp'))) / 'maya_toolvault_p86_dry_run.json'
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print('P8.6:', result['decision'])
    print('Files:', len(rows), 'Counts:', counts)
    print('Issues:', result['issues'])
    print('Report:', report)
    print('NO INSTALLATION PERFORMED')
    return 0 if result['decision'] == 'READY_FOR_REVIEW_NOT_INSTALL' else 2

if __name__ == '__main__':
    raise SystemExit(main())
