#!/usr/bin/env python3
"""P8.10: exercise the actual P8.9 transaction functions ONLY in an isolated temp sandbox.
Never uses P8.5 staging, CLEAN, or a real Maya directory. No vendor code is executed.
"""
import argparse, hashlib, importlib.util, json, os, tempfile, uuid
from pathlib import Path
from datetime import datetime, timezone

CASES = ['commit_rollback', 'existing_destination', 'corrupt_source', 'interrupted_transaction', 'modified_destination', 'symlink_destination']
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def load_module(path):
    spec=importlib.util.spec_from_file_location('toolvault_p89_under_test',path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod

def run(mod):
    tests={};details={}
    with tempfile.TemporaryDirectory(prefix='toolvault_p810_') as td:
        root=Path(td).resolve()
        def setup(name,n=2):
            base=root/name;src=base/'source';dest=base/'fake_maya'/'2026'/'scripts'/'PlugIt'
            src.mkdir(parents=True);dest.mkdir(parents=True)
            entries=[]
            for i in range(n):
                s=src/f'file{i}.txt';s.write_bytes(f'{name}-{i}'.encode())
                entries.append({'source':str(s),'destination':str(dest/f'file{i}.txt'),'sha256':digest(s)})
            return base,entries
        def record(name,ok,info=''):
            tests[name]=bool(ok);details[name]=str(info)[:180]
        base,e=setup('commit_rollback');j=base/'journal.json'
        try:
            count=mod.install(e,j);before=all(Path(x['destination']).is_file() for x in e)
            removed,skipped=mod.rollback(j,str(base/'fake_maya'))
            record('commit_rollback',count==2 and before and removed==2 and skipped==0 and all(not Path(x['destination']).exists() for x in e),f'installed={count},removed={removed},skipped={skipped}')
        except Exception as ex:record('commit_rollback',False,type(ex).__name__+':'+str(ex))
        base,e=setup('existing_destination');j=base/'journal.json';d=Path(e[0]['destination']);d.write_text('KEEP',encoding='utf8')
        try:
            problems=mod.verify(e);blocked=any(x['reason']=='DEST_EXISTS' for x in problems)
            record('existing_destination',blocked and d.read_text()=='KEEP' and not j.exists(),f'blocked={blocked}')
        except Exception as ex:record('existing_destination',False,str(ex))
        base,e=setup('corrupt_source');j=base/'journal.json';Path(e[0]['source']).write_bytes(b'corrupted')
        try:
            problems=mod.verify(e);blocked=any(x['reason']=='SOURCE_HASH' for x in problems)
            record('corrupt_source',blocked and not j.exists(),f'blocked={blocked}')
        except Exception as ex:record('corrupt_source',False,str(ex))
        base,e=setup('interrupted_transaction');j=base/'journal.json'
        # Force a failure on second file after first is committed, exercising P8.9 recovery.
        Path(e[1]['source']).write_bytes(b'corrupted')
        try:
            try:mod.install(e,j);raised=False
            except RuntimeError:raised=True
            state=json.loads(j.read_text())['state']
            removed,skipped=mod.rollback(j,str(base/'fake_maya'))
            record('interrupted_transaction',raised and state=='INTERRUPTED' and removed==1 and skipped==0 and not Path(e[0]['destination']).exists(),f'interrupted={raised},removed={removed},skipped={skipped}')
        except Exception as ex:record('interrupted_transaction',False,str(ex))
        base,e=setup('modified_destination',1);j=base/'journal.json'
        try:
            mod.install(e,j);d=Path(e[0]['destination']);d.write_text('USER EDIT',encoding='utf8')
            removed,skipped=mod.rollback(j,str(base/'fake_maya'))
            record('modified_destination',removed==0 and skipped==1 and d.read_text()=='USER EDIT',f'removed={removed},skipped={skipped}')
        except Exception as ex:record('modified_destination',False,str(ex))
        base,e=setup('symlink_destination',1);j=base/'journal.json'
        try:
            target=base/'outside.txt';target.write_text('KEEP',encoding='utf8')
            Path(e[0]['destination']).symlink_to(target)
            problems=mod.verify(e);blocked=any(x['reason']=='DEST_PARENT_LINK' for x in problems)
            record('symlink_destination',blocked and target.read_text()=='KEEP' and not j.exists(),f'blocked={blocked}')
        except (OSError,NotImplementedError) as ex:
            record('symlink_destination',False,'SYMLINK_UNAVAILABLE: '+str(ex))
    return tests,details

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--installer',required=True);ap.add_argument('--report',default=str(Path(tempfile.gettempdir())/'maya_toolvault_p810_validation.json'))
    a=ap.parse_args();installer=Path(a.installer).resolve();report=Path(a.report).resolve()
    if not installer.is_file():raise SystemExit('INSTALLER_MISSING')
    if report.exists():raise SystemExit('REPORT_EXISTS: choose a new report path')
    if report.parent!=Path(tempfile.gettempdir()).resolve():raise SystemExit('REPORT_MUST_BE_IN_SYSTEM_TEMP')
    mod=load_module(installer)
    tests,details=run(mod)
    out={'schema':'maya_toolvault_p810_validation_v0.1','created_utc':datetime.now(timezone.utc).isoformat(),'mode':'ISOLATED_SANDBOX_ONLY','tested_script_sha256':digest(installer),'install_executed_on_real_maya':False,'tests':tests,'details':details,'decision':'P810_SANDBOX_PASSED_NOT_INSTALL_AUTHORIZED' if all(tests.values()) else 'P810_REVIEW_REQUIRED'}
    with report.open('x',encoding='utf8') as f:json.dump(out,f,indent=2)
    print(json.dumps(out,indent=2));print('REPORT:',report)
if __name__=='__main__':main()
