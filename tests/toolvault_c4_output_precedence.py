"""Deterministic I0.2.3 real ZIP/CLI controls; imported by existing frozen test identities.

Standalone: python -B -m tests.toolvault_c4_output_precedence --group all --evidence DIRECTORY
The positive scaffold is shared; mutation, ZIP/envelope binding and expected verdicts are test-owned.
"""
import argparse
import copy
import hashlib
import io
import json
import os
import platform
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest import mock

from tests import test_toolvault_c4_acceptance_policy as p


def row(records, field, os_name, suite=None):
    return next(r for doc in records if doc['os'] == os_name and (suite is None or doc['suite'] == suite)
                for r in doc['results'] if field in r)


def compound_cases():
    for os_name in ('linux', 'windows'):
        def add(name, mutate, tokens, expected='FAIL'):
            return (os_name + ':' + name, mutate, expected, tokens)
        # Freeze os_name in each closure: the generator is materialized before execution.
        for name, updates, remove, tokens in (
            ('short_bool_warmup', {'samples':[1]*29, 'warmup':True}, None, ('warmup',)),
            ('short_array_unit', {'samples':[1]*29, 'unit':[]}, None, ('unit',)),
            ('missing_warmup_array_unit', {'unit':[]}, 'warmup', ('unit',)),
            ('bad_samples_missing_warmup', {'samples':[True]}, 'warmup', ('samples',)),
            ('bad_warmup_missing_samples', {'warmup':True}, 'samples', ('warmup',)),
            ('bad_unit_missing_samples', {'unit':[]}, 'samples', ('unit',)),
            ('empty_samples_bad_warmup', {'samples':[], 'warmup':True}, None, ('warmup',)),
        ):
            def mutate(rs, updates=updates, remove=remove, os_name=os_name):
                r=row(rs,'samples',os_name,'workload');r.update(copy.deepcopy(updates))
                if remove:r.pop(remove)
            yield add(name,mutate,tokens)
        for count in (1,29,30):
            for incomplete in ('warmup','unit'):
                def mutate(rs, count=count, incomplete=incomplete, os_name=os_name):
                    r=row(rs,'samples',os_name,'workload')
                    c=next(c for s in p.MANIFEST['scenarios'] for c in s.get('subcases',[]) if c['id']==r['subcase'])
                    r['samples']=[1]*(count-1)+[p.THRESHOLDS['metrics'][c['metric']]['stop']['value']+1]
                    r.pop(incomplete)
                yield add(f'stop_{count}_missing_{incomplete}',mutate,('hard STOP',))
        for field,bad,token in (
            ('profiles',[{}],'profiles'),('evidence_class',[],'evidence class'),('datasets',[],'dataset'),
            ('assertions',[],'assertion'),('schedule',[],'schedule'),('privacy',[],'privacy'),
            ('walk',[],'walk'),('values',[],'values'),('max_json_body_bytes',True,'JSON body'),
            ('warmup',True,'warmup'),('unit',[],'unit'),('samples',[True],'samples'),
        ):
            def mutate(rs,field=field,bad=bad,os_name=os_name):
                r=row(rs,field,os_name);r['outcome']='NOT_RUN';r[field]=copy.deepcopy(bad)
                # Independent missing evidence, not a mutation of the malformed field.
                next(d for d in rs if d['os']==os_name and d['suite']=='workload').pop('environment')
            yield add('not_run_bad_'+field,mutate,(token,))
        for name,changes,remove,tokens in (
            ('value_bool_missing_unit',{'value':True},'unit',('value',)),
            ('unit_array_missing_value',{'unit':[]},'value',('unit',)),
            ('stop_value_missing_unit',{'value':1801},'unit',('hard STOP',)),
            ('stop_value_extra_key',{'value':1801,'extra':0},None,('hard STOP','unknown keys')),
        ):
            def mutate(rs,changes=changes,remove=remove,os_name=os_name):
                entry=next(r for d in rs if d['os']==os_name for r in d['results'] if 'T1' in r.get('values',{}))['values']['T1']
                entry.update(copy.deepcopy(changes))
                if remove:entry.pop(remove)
            yield add(name,mutate,tokens)
        def missing_and_bad_environment(rs,os_name=os_name):
            d=next(d for d in rs if d['os']==os_name and d['suite']=='workload')
            d.pop('results');d['environment']['cpu_model']=[]
        yield add('missing_results_bad_environment',missing_and_bad_environment,('cpu_model',))
        def short(rs,os_name=os_name):
            r=row(rs,'samples',os_name,'workload');r['samples']=[1]*29;r.pop('warmup')
        yield add('well_typed_short_missing_warmup',short,('sample count','warm-up'), 'NOT_COMPLETE')
        def ordinary_limit_without_warmup(rs,os_name=os_name):
            r=row(rs,'samples',os_name,'workload')
            c=next(c for s in p.MANIFEST['scenarios'] for c in s.get('subcases',[]) if c['id']==r['subcase'])
            metric=p.THRESHOLDS['metrics'][c['metric']]
            r['samples']=[metric['limit'][os_name]+1]*c['samples']['timed'];r.pop('warmup')
        yield add('ordinary_limit_missing_warmup',ordinary_limit_without_warmup,('warm-up',),'NOT_COMPLETE')
        def not_run_absent(rs,os_name=os_name):
            r=row(rs,'profiles',os_name);identity={k:r[k] for k in ('scenario','subcase')};r.clear();r.update(identity,outcome='NOT_RUN')
        yield add('not_run_absent_nested',not_run_absent,('outcome NOT_RUN',),'NOT_COMPLETE')


def unicode_cases():
    for os_name in ('linux','windows'):
        for location in ('assertions','privacy','values'):
            for name,char in (('high',chr(0xd800)),('low',chr(0xdc00)),('low_end',chr(0xdfff)),('emoji','\u0416\U0001f600')):
                def mutate(rs,location=location,char=char,os_name=os_name):
                    r=row(rs,location,os_name)
                    target=r[location]['surfaces'] if location=='privacy' else r[location]
                    target['unexpected_'+char]='PASS' if location=='assertions' else {'value':1,'unit':'s'}
                token='isolated Unicode surrogate' if name!='emoji' else ('assertion' if location=='assertions' else 'privacy surface' if location=='privacy' else 'numeric key')
                yield f'{os_name}:{location}:{name}',mutate,'FAIL',(token,)
        def valid_text(rs,os_name=os_name):
            for doc in rs:
                if doc['os']==os_name:
                    for r in doc['results']:r['note']='\u0422\u0435\u0441\u0442 \u4e2d\u6587 \U0001f600'
                    if doc['suite']=='workload':doc['environment']['cpu_model']='\u0422\u0435\u0441\u0442 \u4e2d\u6587 \U0001f600'
        yield os_name+':valid_non_ascii',valid_text,'CONTROL_PASS',()
        for field in ('note','profiles'):
            def mutate(rs,field=field,os_name=os_name):
                r=row(rs,'profiles',os_name);r[field]=['\ud800'] if field=='profiles' else '\udc00'
            yield os_name+':surrogate_value:'+field,mutate,'FAIL',('isolated Unicode surrogate',)


def bind(records, base, sha):
    # Actual member JSON -> ZIP -> collector envelope, frozen to valid suite/OS identities.
    envelope, _ = p.package(base,sha=sha)
    blobs=[]
    for i,record in enumerate(records):
        raw=json.dumps(record,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode('utf-8')
        member=envelope['artifacts'][i]['members'][0]
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w',zipfile.ZIP_STORED) as archive:
            archive.writestr(zipfile.ZipInfo(member['path'],(2026,10,12,0,0,0)),raw)
        blob=stream.getvalue()
        member.update(sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
        envelope['artifacts'][i].update(zip_sha256=hashlib.sha256(blob).hexdigest(),zip_bytes=len(blob))
        blobs.append((f'artifact-{i}.zip',blob))
    return envelope,blobs


def execute(case, encoding, *, validator=None, sha=p.SHA, directory=None):
    label,mutate,expected,tokens=case
    base=p.synthetic_records(sha=sha);records=copy.deepcopy(base);mutate(records)
    envelope,blobs=bind(records,base,sha)
    with tempfile.TemporaryDirectory(prefix='c4-i023-') as temporary:
        folder=Path(temporary)
        ep=folder/'envelope.json';ep.write_text(json.dumps(envelope),encoding='utf-8')
        out=folder/'verdict.json';out.write_text('{"verdict":"ACCEPT","stale":true}',encoding='utf-8')
        args=[sys.executable,'-B',str(validator or p.CI/'toolvault_c4_acceptance.py'),'--expected-sha',sha,'--envelope',str(ep),'--out',str(out)]
        for name,blob in blobs:
            (folder/name).write_bytes(blob);args+=['--archive',str(folder/name)]
        proc=subprocess.run(args,capture_output=True,timeout=180,env={**os.environ,'PYTHONIOENCODING':encoding+':strict'})
        raw=out.read_bytes()
        try:result=json.loads(raw)
        except (ValueError,UnicodeError):result=None
        stdout=proc.stdout.decode(encoding,errors='backslashreplace');stderr=proc.stderr.decode(encoding,errors='backslashreplace')
        ok=result is not None and 'stale' not in result and (proc.returncode,result.get('verdict'))==((3 if expected=='CONTROL_PASS' else 1),expected) and all(any(t in problem for problem in result['problems']) for t in tokens) and 'Traceback' not in stderr
        if 'emoji' in label and result is not None:
            ok=ok and any('\u0416\U0001f600' in problem for problem in result['problems'])
        record={'label':label,'encoding':encoding,'python':platform.python_version(),'expected':expected,'tokens':tokens,'exit_code':proc.returncode,'output_bytes':len(raw),'result':result,'stdout':stdout,'stderr':stderr,'ok':ok}
        if directory:
            dest=Path(directory);dest.mkdir(parents=True,exist_ok=False)
            (dest/'envelope.json').write_bytes(ep.read_bytes())
            for name,blob in blobs:(dest/name).write_bytes(blob)
            (dest/'verdict.json').write_bytes(raw)
            (dest/'stdout.txt').write_text(stdout,encoding='utf-8')
            (dest/'stderr.txt').write_text(stderr,encoding='utf-8')
            (dest/'case.json').write_text(json.dumps(record,ensure_ascii=True,indent=1),encoding='utf-8')
        return record


def output_controls(test):
    with tempfile.TemporaryDirectory(prefix='c4-output-') as temporary:
        folder=Path(temporary);out=folder/'verdict.json'
        stale=b'{"verdict":"ACCEPT","stale":true}'
        out.write_bytes(stale)
        # Serialization failure must never truncate a valid old file.
        with test.assertRaises(TypeError):p.acc._write(out,{'unserializable':object()})
        test.assertEqual(out.read_bytes(),stale)
        # Replacement failure preserves the previous bytes and cleans the temporary file.
        with mock.patch.object(p.acc.os,'replace',side_effect=PermissionError('blocked destination')):
            with test.assertRaises(PermissionError):p.acc._write(out,{'verdict':'FAIL'})
        test.assertEqual(out.read_bytes(),stale)
        test.assertEqual(list(folder.glob('.c4-verdict-*')),[])
        # Safe representation even if an exception/path diagnostic contains a surrogate.
        p.acc._write(out,{'diagnostic':'\ud800','unicode':'Ж😀'})
        test.assertEqual(json.loads(out.read_bytes()),{'diagnostic':'\ud800','unicode':'Ж😀'})
        for destination in (folder/'absent'/'verdict.json',folder):
            proc=subprocess.run([sys.executable,'-B',str(p.CI/'toolvault_c4_acceptance.py'),
                                 '--expected-sha',p.SHA,'--out',str(destination)],capture_output=True,
                                env={**os.environ,'PYTHONIOENCODING':'cp1252:strict'},timeout=30)
            test.assertEqual(proc.returncode,1)
            test.assertIn(b'OUTPUT I/O FAILURE',proc.stderr)
            test.assertIn(b'JSON verdict was not written',proc.stderr)
            test.assertNotIn(b'Traceback',proc.stderr)
            test.assertEqual(proc.stdout,b'')
        test.assertEqual(list(folder.glob('.c4-verdict-*')),[])


def boundary_controls(test):
    # Non-archive input boundaries use the same strict decoder. Reproduce actual CLI,
    # stale output, restricted display encoding and a useful surrogate diagnostic.
    for flag in ('--envelope','--manifest','--thresholds','--inventory','loose'):
        for raw in (b'{"bad\\ud800":1}',b'{"bad":"\\udc00"}'):
            with test.subTest(boundary=flag,raw=raw), tempfile.TemporaryDirectory(prefix='c4-json-') as temporary:
                folder=Path(temporary);inp=folder/'input.json';out=folder/'verdict.json'
                inp.write_bytes(raw);out.write_text('{"verdict":"ACCEPT","stale":true}',encoding='utf-8')
                args=[sys.executable,'-B',str(p.CI/'toolvault_c4_acceptance.py'),'--expected-sha',p.SHA,'--out',str(out)]
                args += [str(inp)] if flag=='loose' else [flag,str(inp)]
                proc=subprocess.run(args,capture_output=True,timeout=30,env={**os.environ,'PYTHONIOENCODING':'cp1252:strict'})
                result=json.loads(out.read_bytes())
                test.assertEqual((proc.returncode,result['verdict']),(1,'FAIL'))
                test.assertNotIn('stale',result)
                test.assertTrue(any('isolated Unicode surrogate' in problem for problem in result['problems']),result)
                test.assertNotIn(b'Traceback',proc.stderr)


def exercise(test,group):
    if group=="unicode":
        output_controls(test)
        boundary_controls(test)
    cases=list(unicode_cases() if group=='unicode' else compound_cases())
    encodings=('utf-8','cp1252') if group=='unicode' else ('utf-8',)
    for case in cases:
        for encoding in encodings:
            with test.subTest(case=case[0],encoding=encoding):
                result=execute(case,encoding)
                test.assertTrue(result['ok'],result)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--group',choices=('all','unicode','precedence'),default='all')
    parser.add_argument('--evidence',type=Path,required=True);parser.add_argument('--validator',type=Path)
    parser.add_argument('--sha',default=p.SHA);args=parser.parse_args();args.evidence.mkdir(parents=True,exist_ok=False)
    rows=[]
    for group in ('unicode','precedence'):
        if args.group not in ('all',group):continue
        cases=list(unicode_cases() if group=='unicode' else compound_cases())
        for case in cases:
            for encoding in (('utf-8','cp1252') if group=='unicode' else ('utf-8',)):
                rows.append(execute(case,encoding,validator=args.validator,sha=args.sha,directory=args.evidence/f'{len(rows):03d}'))
    (args.evidence/'summary.json').write_text(json.dumps(rows,ensure_ascii=True,indent=1),encoding='utf-8')
    print(json.dumps({'python':platform.python_version(),'cases':len(rows),'passed':sum(r['ok'] for r in rows),'failed':[r['label'] for r in rows if not r['ok']]}))
    return 0 if all(r['ok'] for r in rows) else 1

if __name__=='__main__':sys.exit(main())
