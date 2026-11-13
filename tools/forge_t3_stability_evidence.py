"""Recompute five real T3 cases and connection controls, then publish an allowlisted evidence archive."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import zipfile

from forge_owner import BASE_RUNTIME_SHA, ROOT, check_runtime
from forge_owner_acceptance import check, load
from forge_t3 import verify_model_run
from forge_t3_cases import EXPECTED
from forge_t3_connection_qa import verify as verify_connection
from forge_t3_evidence import FILES
from forge_t3_stability import check_snapshots
from forge_v1_verify import verify_run
from maya_toolkit.code_mode.p032a.privacy import sanitize


def checksum(raw):
    return hashlib.sha256(raw).hexdigest()


def baseline_measurements(path):
    data=path.read_bytes()
    check(checksum(data)=='d3e3f5936995e6e548785f03e11848fefbd5a9af87351a70576b98290d012043',
          'BASELINE_ARCHIVE_SHA')
    prefix='owner-phrase/t3/'
    with zipfile.ZipFile(path) as archive:
        summary=json.loads(archive.read(prefix+'t3-verified.json'))
        trace=json.loads(archive.read(prefix+'opencode-tool-trace.json'))
    sizes=[]
    errors=0
    for call in trace:
        state=call['state']
        if state['status']=='completed':
            content=state['content'][0]['text']
        else:
            content=state['error']['message']
            errors+=1
        sizes.append(len(content.encode('utf8')))
    check(len(trace)==len(summary['model_calls']) and summary['wall_ms']==159853,'BASELINE_CAPTURE')
    return dict(archive_sha256=checksum(data),wall_ms=summary['wall_ms'],elapsed_model_ms=summary['elapsed_model_ms'],
                model_sha256=summary['model_sha256'],model_requests=summary['model_requests'],tool_calls=len(trace),
                model_errors=errors,native_receipts=summary['native_receipts'],prompt_tokens=summary['prompt_tokens'],
                completion_tokens=summary['completion_tokens'],peak_prompt_tokens=summary['peak_prompt_tokens'],
                mcp_output_text_bytes=sizes,mcp_output_total_bytes=sum(sizes),mcp_output_peak_bytes=max(sizes))


def package(output,sessions,suite,regression,baseline_evidence):
    labels={}
    for folder in sessions:
        records=list(folder.glob('t3-runs/*/t3-verified.json'))
        check(len(records)==1,'ONE_VERIFIED_TURN_PER_SESSION')
        case=load(records[0])['case']
        check(case not in labels,'DUPLICATE_CASE')
        labels[case]=(folder,records[0].parent)
    check(set(labels)==set(EXPECTED),'FIVE_CASES')
    check(check_runtime(ROOT)==BASE_RUNTIME_SHA,'V1_RUNTIME')
    baseline=baseline_measurements(baseline_evidence)
    output.mkdir(parents=True,exist_ok=False)
    git=['git','-c','safe.directory='+ROOT.as_posix(),'-c','core.autocrlf=false','-C',str(ROOT)]
    source=subprocess.check_output([*git,'rev-parse','HEAD']).decode().strip()
    subprocess.run([*git,'archive','--format=zip','--output',str(output/'source.zip'),source],check=True)
    results={}
    manifest={}
    def add(archive,dest,file,root):
        raw=file.read_bytes()
        text=sanitize(raw.decode('utf-8-sig'),[(str(root),'<FIXTURE>'),(str(ROOT),'<SOURCE>'),(str(Path.home()),'<USERPROFILE>')])
        hostname=os.environ.get('COMPUTERNAME')
        if hostname:
            text=text.replace(hostname,'<HOST>')
        encoded=text.encode()
        check(dest not in manifest,'DUPLICATE_ARCHIVE_PATH')
        manifest[dest]=dict(original_sha256=checksum(raw),shared_sha256=checksum(encoded))
        archive.writestr(dest,encoded)
    def host_files(archive,label,session,src):
        installed=session/'profile/forge-v1/releases/1.0.0/manifest.json'
        for name,pin in load(installed)['files'].items():
            if name.startswith('scripts/'):
                check(checksum(src.read(name))==pin,'INSTALLED_SOURCE_DIFF')
        add(archive,label+'/installed-manifest.json',installed,session)
        for name in (*FILES,'fixture-file-pins.json','stability-native.json','connection-qa.json','workflow-steps.json',
                     'workflow-result.json','rollback-before.json','rollback-after.json'):
            if (session/name).is_file():
                add(archive,label+'/'+name,session/name,session)
    with zipfile.ZipFile(output/'source.zip') as src, zipfile.ZipFile(output/'evidence.zip','x',zipfile.ZIP_DEFLATED) as ar:
        for case,(session,run) in sorted(labels.items()):
            model=verify_model_run(run,session)
            native=check_snapshots(session,case)
            for frame in sorted(run.glob('model-*.json')):
                observation=load(frame)
                check(observation['native_ollama']['options']==dict(num_ctx=16384,num_gpu=20,temperature=0,num_predict=1024)
                      and observation['model']==model['model'],'QUALIFYING_NATIVE_MODEL')
            check(baseline['model_sha256']==model['model_sha256'],'MODEL_DIGEST_DRIFT')
            check(model==load(run/'t3-verified.json') and native==load(session/'stability-native.json'),'QA_DRIFT')
            check(load(session/'owner-pins.json')['runtime_sha256']==BASE_RUNTIME_SHA,'PINS')
            results[case]=dict(model=model,native=native)
            host_files(ar,case,session,src)
            for f in sorted(run.iterdir()):
                if (f.name.startswith(('model-','upstream-failure-')) and f.suffix=='.json') or f.name in {
                    'binding.json','local-model.json','loaded-model.json','component-pins.json','t3-process.json',
                    't3-shutdown.json','t3-cli-result.json','t3-selection.json','stability-case.json','wall.json',
                    't3-verified.json','opencode-tool-trace.json','provider-errors.jsonl','verify-only.json',
                    'first-turn.json','followup.json','discovery-first-turn.json','discovery-followup.json'}:
                    add(ar,case+'/t3/'+f.name,f,session)
        for label in ('tcp-controls','crash-controls'):
            session=suite/label
            results[label]=verify_run(session,source=ROOT)
            host_files(ar,label,session,src)
        connection=suite/'connection-controls'
        results['connection-controls']=verify_connection(connection)
        host_files(ar,'connection-controls',connection,src)
        for name in ('crash-metadata.json','windows-events.json','windows-system.json','attempts.json',
                     'events-during-qa.json','runtime-components.json','historical-session.json'):
            add(ar,'diagnostics/'+name,suite/name,suite)
        for file in sorted(suite.glob('*/t3-runs/*/t3-interrupt-qa.json')):
            session=file.parents[2]
            for witness in (file,file.parent/'t3-shutdown.json',session/'launch.json'):
                add(ar,'diagnostics/owned-t3-loss/'+witness.name,witness,session)
        add(ar,'regression.log',regression,ROOT)
        add(ar,'import-check.json',suite/'import-check.json',ROOT)
        for filename in ('QA-REPORT.md','PERFORMANCE.md','CRASH-INVESTIGATION.md','ROLLBACK.md','OWNER.md'):
            report=ROOT/'docs/architecture/forge/code-mode-v1/stability'/filename
            add(ar,'reports/'+filename,report,ROOT)
        ar.writestr('manifest.json',json.dumps(manifest,indent=2))
        ar.writestr('baseline.json',json.dumps(baseline,indent=2))
        ar.writestr('results.json',json.dumps(results,indent=2,ensure_ascii=False))
    with zipfile.ZipFile(output/'evidence.zip') as ar:
        check(ar.testzip() is None and all(checksum(ar.read(n))==v['shared_sha256'] for n,v in manifest.items()),'EVIDENCE_SHA')
    verified=dict(source=source,baseline='685b3e1a0d729bb143e2f4a021144859eced0667',runs=results,
                  files={n:checksum((output/n).read_bytes()) for n in ('source.zip','evidence.zip')})
    (output/'verified.json').write_text(json.dumps(verified,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(json.dumps(dict(source=source,files=verified['files'])))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('suite',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('sessions',nargs=5,type=Path)
    p.add_argument('--baseline-evidence',required=True,type=Path,help='Published evidence ZIP for PR #39 at 685b3e1')
    args=p.parse_args()
    package(args.output.resolve(),[p.resolve() for p in args.sessions],args.suite.resolve(),
            args.suite.resolve()/'regression.log',args.baseline_evidence.resolve())
