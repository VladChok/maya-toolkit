"""Verify and export owner acceptance, native crash and genuine T3/Ollama evidence."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import zipfile

from forge_owner_acceptance import check, check_closure, load
from forge_owner import BASE_RUNTIME_SHA, check_runtime
from forge_t3 import verify_model_run
from forge_v1_verify import ROOT, receipts, verify_run
from maya_toolkit.code_mode.p032a.privacy import sanitize

FILES=('launch.json','pre-gui.json','runtime.json','listeners.json','peer-observations.json','p04-port.json',
       'installer.json','ui-events.jsonl','request-audit.jsonl','ui-result.json','wire-checks.json',
       'preservation-before.json','preservation-after.json','modeling-after.json','owner-pins.json',
       'owner-acceptance.json','owner-codex-calls.json','dispatch-crash.json','before-process-death.json','client-intent.json')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_fixture(folder, added, *, groups=None):
    proof=check_closure(folder)
    before=load(folder/'preservation-before.json')
    edited=load(folder/'modeling-after.json')
    meshes=edited['meshes']
    expected={'|'+name+'|'+name+'Shape' for name in added}
    check(set(meshes)-set(before['meshes'])==expected,'UNEXPECTED_ADDED_MESH')
    check(all(meshes[k]==v for k,v in before['meshes'].items()),'EXISTING_MESH_CHANGED')
    check(all(edited[k]==before[k] for k in ('references','animation','textures','fixture_plugin','selection',
                                              'time','units','scene')),'PROTECTED_SCOPE')
    for name,(xyz,faces,verts) in added.items():
        mesh=meshes['|'+name+'|'+name+'Shape']
        coordinates=[edited['attributes']['|'+name]['translate'+k][0] for k in 'XYZ']
        check(coordinates==xyz and len(mesh['points'])==verts and len(mesh['topology'][0])==faces,'NATIVE_GEOMETRY')
        group=groups[name] if groups else 'P032_SG'
        check(name+'Shape' in edited['set_members'][group],'NATIVE_ASSIGNMENT')
    events=[json.loads(l) for l in (folder/'ui-events.jsonl').read_bytes().splitlines()]
    inv=Counter(e['request_id'] for e in events if e['event']=='v1_dispatch')
    check(inv and all(v==1 for v in inv.values()),'NATIVE_REPLAY')
    check(all(e['main_thread'] for e in events if e['event']=='v1_dispatch'),'MAIN_THREAD')
    endpoints={l.split()[1] for s in load(folder/'listeners.json') for l in s['listeners']}
    check(endpoints=={'127.0.0.1:'+str(load(folder/'p04-port.json')['port'])}
          and load(folder/'runtime.json')['ports']==[],'UNEXPECTED_LISTENER')
    rows=receipts(folder/'request-audit.jsonl')
    check(set(inv)==set(rows) and all(r['state']=='COMPLETED' for r in rows.values()),'RECEIPT_REPLAY')
    proof.update(native_invocations=sum(inv.values()),native_meshes=sorted(added))
    return proof


def package(output,owner,crash,model_sessions,regression,probe=None,uncertain=None):
    output.mkdir(parents=True,exist_ok=False)
    git=['git','-c','safe.directory='+ROOT.as_posix(),'-c','core.autocrlf=false','-C',str(ROOT)]
    commit=subprocess.check_output([*git,'rev-parse','HEAD']).decode().strip()
    check(check_runtime(ROOT)==load(owner/'owner-pins.json')['runtime_sha256']==BASE_RUNTIME_SHA,'V1_RUNTIME_PIN')
    subprocess.run([*git,'archive','--format=zip','--output',str(output/'source.zip'),commit],check=True)
    info=load(owner/'owner-acceptance.json')
    check(info['status']=='PASS' and len(load(owner/'owner-codex-calls.json'))==info['calls']==23,'ACCEPTANCE')
    controls=info['live_controls']
    check(controls['denied']=={'model.preview':'HOLD_CAPABILITY','geometry.bevel':'HOLD_CAPABILITY'}
          and controls['revoked_client']=='HOLD_AUTH'
          and controls['reconnected_request'] in receipts(owner/'request-audit.jsonl'),'LIVE_CONTROLS')
    check(all(sha((owner/k).read_bytes())==v for k,v in info['original_files'].items()),'SAVED_FIXTURE')
    results={'owner':verify_fixture(owner,{'Forge_OwnerCube':([2,0,0],6,8),'Forge_OwnerPlane':([-2,0,1],1,4)}),
             'crash':verify_run(crash,source=ROOT)}
    entries={}
    folders=[owner,crash,*model_sessions]
    def add(archive,name,path,root):
        raw=path.read_bytes()
        text=sanitize(raw.decode('utf-8-sig'),[(str(root),'<FIXTURE>'),(str(ROOT),'<SOURCE>'),
                                               (str(Path.home()),'<USERPROFILE>')])
        host=os.environ.get('COMPUTERNAME')
        if host:
            text=text.replace(host,'<HOST>')
        shared=text.encode()
        entries[name]=dict(original_sha256=sha(raw),shared_sha256=sha(shared))
        archive.writestr(name,shared)
    with zipfile.ZipFile(output/'source.zip') as src,zipfile.ZipFile(output/'evidence.zip','x',zipfile.ZIP_DEFLATED) as archive:
        for folder in folders:
            label=folder.name
            manifest=folder/'profile/forge-v1/releases/1.0.0/manifest.json'
            for name,pin in load(manifest)['files'].items():
                if name.startswith('scripts/'):
                    check(sha(src.read(name))==pin,'SOURCE_INSTALLED_DIFFERENCE')
            add(archive,label+'/installed-manifest.json',manifest,folder)
            for name in FILES:
                if (folder/name).is_file():
                    add(archive,label+'/'+name,folder/name,folder)
            if folder not in model_sessions:
                continue
            runs=list((folder/'t3-runs').glob('*/t3-verified.json'))
            check(len(runs)==1,'AMBIGUOUS_VERIFIED_TURN')
            run=runs[0].parent
            proof=verify_model_run(run,folder)
            check(proof==load(runs[0]),'MODEL_VERIFICATION_CHANGED')
            denied=[p['name'] for p in load(run/'opencode-tool-trace.json') if p['state']['status']!='completed']
            results[label]=dict(native=verify_fixture(folder,{'Forge_T3Cube':([2,0,0],6,8)}),model=proof,
                                denied_model_calls=denied)
            for path in [*sorted(run.glob('model-*.json')),*(run/n for n in ('binding.json','local-model.json',
                         'wall.json','t3-cli-result.json','t3-verified.json','opencode-tool-trace.json','t3-selection.json'))]:
                add(archive,label+'/t3/'+path.name,path,folder)
            if (run/'loaded-model.json').is_file():
                add(archive,label+'/t3/loaded-model.json',run/'loaded-model.json',folder)
        add(archive,'regression.log',regression,ROOT)
        if probe:
            direct=load(probe)
            check(direct['model']=='devstral:24b' and direct['tool_calls'][0]['function']['name']=='fixture_health',
                  'DIRECT_MODEL_TOOL')
            add(archive,'preflight/ollama-probe.json',probe,probe.parent)
        if uncertain:
            launch=load(uncertain/'launch.json')
            recovery=load(uncertain/'owner-recovery-final.json')
            check(launch['returncode']==0xC0000409 and launch['peers_preserved'] and recovery['clients']=='REVOKED'
                  and recovery['held'] and recovery['recovery_dispatches']==0,'PRELIMINARY_RECOVERY')
            for name in ('launch.json','owner-recovery-final.json'):
                add(archive,'preliminary-exit/'+name,uncertain/name,uncertain)
            direct_calls=[p for p in (uncertain/'t3-runs').glob('*/model-*.json')
                          if any(c['name']=='maya_forge_inspect' and json.loads(c['arguments']).get('request_id')=='summary'
                                 for c in load(p)['calls'])]
            check(len(direct_calls)==1,'DIRECT_SCHEMA_EVIDENCE')
            add(archive,'preflight/direct-mcp-inspect.json',direct_calls[0],uncertain)
        archive.writestr('manifest.json',json.dumps(entries,indent=2))
        archive.writestr('independent-results.json',json.dumps(results,indent=2,ensure_ascii=False))
    with zipfile.ZipFile(output/'evidence.zip') as archive:
        check(not archive.testzip() and all(sha(archive.read(k))==v['shared_sha256'] for k,v in entries.items()),
              'ARCHIVE_HASH')
    report=dict(base='b44a13ac5ddd3cbc76957c32d4ed05612385c357',candidate=commit,runs=results,
                files={n:sha((output/n).read_bytes()) for n in ('source.zip','evidence.zip')})
    (output/'verified.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(json.dumps(dict(candidate=commit,files=report['files'])))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('owner',type=Path)
    p.add_argument('crash',type=Path)
    p.add_argument('regression',type=Path)
    p.add_argument('t3',type=Path,nargs='+')
    p.add_argument('--ollama-probe',type=Path)
    p.add_argument('--uncertain-session',type=Path)
    a=p.parse_args()
    package(a.output.resolve(),a.owner.resolve(),a.crash.resolve(),[x.resolve() for x in a.t3],a.regression.resolve(),
            a.ollama_probe,a.uncertain_session)
