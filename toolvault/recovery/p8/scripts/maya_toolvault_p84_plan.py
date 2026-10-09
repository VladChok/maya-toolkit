#!/usr/bin/env python3
"""ToolVault P8.4: read-only, fail-closed installation planning. No vendor execution."""
import argparse
import collections
import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

EXPECTED_ROOT = r'<LOCAL_PATH>'
PACKAGES = ('PlugIt', 'ziRail', 'Quick Copy Paste')

def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def within(path, root):
    try:
        return os.path.commonpath((os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(root)))) == os.path.normcase(os.path.abspath(root))
    except ValueError:
        return False

def ancestor_symlink(path, stop):
    p = Path(path)
    stop = Path(stop)
    while True:
        if p.is_symlink():
            return str(p)
        if p == stop or p == p.parent:
            return None
        p = p.parent

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--preflight', required=True)
    ap.add_argument('--static-audit', required=True)
    ap.add_argument('--maya-dir', required=True, help='Exact Maya userAppDir, confirmed inside Maya')
    args = ap.parse_args()
    pre = json.loads(Path(args.preflight).read_text(encoding='utf-8-sig'))
    audit = json.loads(Path(args.static_audit).read_text(encoding='utf-8-sig'))
    if pre.get('schema') != 'maya_toolvault_p82_preflight_v0.2' or audit.get('schema') != 'maya_toolvault_p83_static_audit_v0.1':
        sys.exit('STOP: unexpected input schema')
    base = Path(args.maya_dir)
    target_root = base / '2026'
    pre_root = Path(pre.get('target_2026', ''))
    if os.path.normcase(os.path.normpath(str(pre_root))) != os.path.normcase(os.path.normpath(str(target_root))):
        sys.exit('STOP: Maya directory differs from P8.2')
    files = pre.get('files', [])
    if len(files) != audit.get('input_files') or len(files) != 302:
        sys.exit('STOP: file counts differ from P8.3 or expected P8.2')
    report = {'schema':'maya_toolvault_p84_install_plan_v0.1',
              'policy':'READ_ONLY_PLAN_NO_INSTALL_NO_VENDOR_EXECUTION',
              'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'maya_user_dir':str(base), 'source_root':EXPECTED_ROOT,
              'install_authorized':False, 'rollback_prepared':False,
              'packages':{}, 'blockers':[], 'warnings':[],
              'required_before_install':['Close Maya before any future installation',
                'Verify actual vendor entrypoints and Qt selection logic',
                'Verify ziRail native binary compatibility without loading during planning',
                'Prepare per-package backup/transaction journal and rollback procedure',
                'Explicit user approval of a separate installer after review']}
    if audit.get('issues') or audit.get('warnings'):
        report['warnings'].append('P8.3 audit has issues/warnings: inspect original report')
    seen = set()
    grouped = collections.defaultdict(list)
    for row in files:
        package = row.get('package')
        src = row.get('source', '')
        dst = row.get('destination', '')
        if package not in PACKAGES:
            report['blockers'].append('Unexpected package in plan')
            continue
        if not within(src, EXPECTED_ROOT) or not within(dst, target_root):
            report['blockers'].append('Out-of-scope source or destination for '+package)
            continue
        if os.path.normcase(os.path.abspath(dst)) in seen:
            report['blockers'].append('Duplicate destination for '+package)
        seen.add(os.path.normcase(os.path.abspath(dst)))
        grouped[package].append(row)
    for package in PACKAGES:
        rows = grouped[package]
        summary = {'files':len(rows), 'extensions':dict(collections.Counter(Path(r['destination']).suffix.lower() or '<none>' for r in rows)),
                   'planned_new':0, 'existing_or_changed':0, 'missing_source':0, 'hash_mismatch':0,
                   'symlinks':0, 'manifest_hash_missing':0, 'native_binaries':[],
                   'example_destinations':[r['destination'] for r in rows[:4]], 'status':'REVIEW_REQUIRED'}
        for r in rows:
            src, dst = Path(r['source']), Path(r['destination'])
            if not r.get('manifest_hash_present'):
                summary['manifest_hash_missing'] += 1
            if src.suffix.lower() == '.mll':
                summary['native_binaries'].append(dst.name)
            if ancestor_symlink(src, Path(EXPECTED_ROOT)) or ancestor_symlink(dst, target_root):
                summary['symlinks'] += 1
                continue
            if not src.is_file():
                summary['missing_source'] += 1
                continue
            try:
                if digest(src).lower() != str(r.get('source_actual_sha256', '')).lower():
                    summary['hash_mismatch'] += 1
            except OSError:
                summary['missing_source'] += 1
            if dst.exists() or dst.is_symlink():
                summary['existing_or_changed'] += 1
            else:
                summary['planned_new'] += 1
        if any(summary[k] for k in ('existing_or_changed','missing_source','hash_mismatch','symlinks')):
            report['blockers'].append(package+': destination/source changed since P8.2 or symlink detected')
            summary['status']='BLOCKED'
        report['packages'][package] = summary
    if report['packages']['Quick Copy Paste']['files'] != 1 or report['packages']['PlugIt']['files'] != 291 or report['packages']['ziRail']['files'] != 10:
        report['blockers'].append('Unexpected package file count')
    report['warnings'] += [
      'Quick Copy Paste: PySide2 dependency; Maya 2026 compatibility not established',
      'PlugIt: PySide2/PySide6 conditional imports and entrypoint need review',
      'ziRail: two native .mll files are not verified by syntax audit',
      '243 PlugIt files have no P8 manifest baseline hashes; P8.2 observed hashes are checked for changes here',
      'P8.4 cannot prove runtime compatibility or safe vendor startup behavior']
    report['decision'] = 'BLOCKED_ENVIRONMENT_CHANGED' if report['blockers'] else 'READY_FOR_MANUAL_REVIEW_NOT_INSTALL'
    output = Path(tempfile.gettempdir()) / ('maya_toolvault_p84_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'.json')
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('P8.4 report:',output)
    for p,v in report['packages'].items():
        print(p, '| files:',v['files'],'| new:',v['planned_new'],'| changed/missing/hash/symlink:',v['existing_or_changed'],v['missing_source'],v['hash_mismatch'],v['symlinks'])
    print('Decision:',report['decision'],'| blockers:',len(report['blockers']))
    print('No installation performed.')

if __name__ == '__main__':
    main()
