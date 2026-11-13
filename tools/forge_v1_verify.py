"""Independent evidence reader. Rebuild receipt and fixture checks without starting Maya."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from maya_toolkit.code_mode.p031.reconciliation import digest, TRANSITIONS
from maya_toolkit.code_mode.v1.install import verify as verify_edition, file_sha, root_for


def check(test, detail):
    if not test:
        raise ValueError(detail)


def load(path):
    return json.loads(path.read_bytes())


def receipts(path):
    current, previous = {}, '0'*64
    for index, line in enumerate(path.read_bytes().splitlines(),1):
        item = json.loads(line)
        checksum = item.pop('sha256')
        check(item['previous']==previous and item['sequence']==index and digest(item)==checksum,'journal chain')
        previous = checksum
        row = item['record']
        req, state = row['request'],row['state']
        rid = req['request_id']
        check(digest(req)==row['payload_sha256'],'request changed')
        old = current.get(rid)
        check((old is None and state=='ACCEPTED') or (old and old['payload_sha256']==row['payload_sha256']
              and state in TRANSITIONS.get(old['state'],())), 'transition')
        current[rid] = row
    return current


def verify_run(folder, *, source=None):
    run = Path(folder).resolve()
    launch, rt = load(run/'launch.json'), load(run/'runtime.json')
    check(rt['api']==20260300 and rt['ports']==[] and rt['profile_owned'] and rt['site_guard']
          and not rt['production_bridge_imported'],'isolation')
    check(all(launch[k] for k in ('child_gone','peers_preserved','peer_listeners_preserved','pins_preserved'))
          and launch['production']=='HOLD' and launch['samples']>0,'containment')
    pin = load(run/'p04-port.json')
    check(pin['pid']==rt['pid']==launch['owned_pid'] and pin['port'] not in (17556,17557,45000,50007),'socket owner')
    endpoints = {line.split()[1] for sample in load(run/'listeners.json') for line in sample['listeners']}
    check(endpoints=={f"127.0.0.1:{pin['port']}"},'unexpected listener')
    installation = load(run/'installer.json')
    check(installation['rollback']['active']==installation['legacy']['active'] and
          installation['reactivated']['active']==installation['upgrade']['active'],'installer rollback')
    root = root_for(run/'profile')
    release = verify_edition(root,load(root/'active.json'))
    verify_edition(root,installation['legacy']['active'])
    if source:
        package = release/'scripts'/'maya_toolkit'
        for relative in [p.relative_to(package) for p in package.rglob('*') if p.is_file()]:
            check(file_sha(package/relative)==file_sha(Path(source)/'scripts'/'maya_toolkit'/relative),
                  'installed/source mismatch '+str(relative))
    rows = receipts(run/'request-audit.jsonl')
    events = [json.loads(l) for l in (run/'ui-events.jsonl').read_bytes().splitlines()]
    native = [e for e in events if e['event']=='v1_dispatch']
    check(native and all(e['main_thread'] and e['pid']==rt['pid'] for e in native)
          and len({e['thread_id'] for e in native})==1,'main thread')
    invocations = Counter(e['request_id'] for e in native)
    check(all(n==1 for n in invocations.values()),'duplicate invocation')
    before = load(run/'preservation-before.json')
    result = dict(mode=launch['mode'],dispatches=len(native),receipts=len(rows),
                  receipt_states=dict(Counter(r['state'] for r in rows.values())),maya_api=rt['api'],
                  same_listener=True,source_verified=bool(source),installer='UPGRADE_ROLLBACK_REINSTALL',
                  lease_manifest=installation['reactivated']['active']['manifest'])
    if launch['mode']=='v1-crash':
        m = load(run/'dispatch-crash.json')
        at = load(run/'before-process-death.json')
        recovery = launch['crash_recovery']
        check(launch['status']=='PASS_FAULT_RECOVERED' and rows[m['request_id']]['state']=='UNKNOWN'
              and invocations[m['request_id']]==1 and recovery['held'] and recovery['recovery_dispatches']==0,
              'crash or replay')
        check(len(at['meshes'])==len(before['meshes'])+1 and digest(before)==m['computed']['before']
              and digest(at)==m['computed']['after'] and all(file_sha(run/k)==v for k,v in m['file_pins'].items()),
              'write was not observed before crash or files changed')
        result.update(crash_state='UNKNOWN',recovery_dispatches=0)
        return result
    ui,checks = load(run/'ui-result.json'),load(run/'wire-checks.json')
    check(launch['status']=='PASS' and ui['status']=='PASS' and ui['autonomous_timer'] and ui['manual_callback_calls']==0
          and any(e['event']=='maya_exiting' and e['timer_cleared'] for e in events),'native UI')
    after = load(run/'preservation-after.json')
    check(before==after and digest(before)==digest(after)==ui['initial']==ui['final'],'undo preservation')
    if launch['mode']=='v1-session':
        check(checks['session_closed'] and not (run/'codex-grant.private').exists(),'manual stop or revoke')
        manual = load(run/'operator-qa.json')
        check(manual['scope_denied'] and manual['revoked'] and manual['fresh_principal'] and manual['lease_denied']
              and manual['stable_binding'] and manual['empty_initial_grant'],'operator controls')
        result.update(operator_session='PASS',reconnect='SAME_BINDING',undo_snapshot=digest(after))
        return result
    check(digest(load(run/'rollback-before.json'))==digest(load(run/'rollback-after.json')),'failed write undo drift')
    loss = checks['loss']
    check(loss['admission_http_replies_read']==0 and loss['durable_before_reset'] and loss['submit_count']==1
          and invocations[loss['request_id']]==1 and rows[loss['request_id']]['state']=='COMPLETED','lost ACK')
    check(checks['failed_write_rollback']['reason']=='EDIT_REJECTED_ROLLED_BACK' and
          rows[checks['failed_write_rollback']['request_id']]['preservation']=='PASS' and checks['revoked']=='HOLD_AUTH'
          and checks['cancel']=='CANCELLED' and checks['foreign_receipt_and_write_scope']=='DENIED','negative controls')
    steps,summary = load(run/'workflow-steps.json'),load(run/'workflow-result.json')
    check(20<=len(steps)==summary['steps']<=50 and summary['model_turns']==0 and
          steps[-1]['reply']['disconnected'] and 'codex-cli' in summary['codex'],'actual offline workflow')
    plans = [s for s in steps if s['tool']=='plan']
    detail = next(s['reply'] for s in steps if s['tool']=='details')
    check(len(plans)==1 and plans[0]['reply']['coverage']['findings']['STATUS_MISSING']==1 and detail['total_rows']==2
          and plans[0]['reply']['bridge_reads']==2,'source finding or detail lost')
    seen_previews, successful = set(), []
    for step in steps:
        args, value = step['arguments'],step['reply']
        if step['tool'] in ('inspect','validate','preview','apply','status'):
            rid = args['request_id']
            check(rid==value['request_id'] and value['state']=='COMPLETED'
                  and value['result']==rows[rid]['result'] and invocations[rid]==1,'tool receipt mismatch')
            if step['tool']=='preview':
                check(value['result']['edit']==args['edit'],'preview payload')
                seen_previews.add(rid)
            if step['tool']=='apply':
                p = args['preview']
                check(p in seen_previews and rows[p]['request']['fingerprint']==rows[rid]['request']['fingerprint']
                      and value['result']['verified'],'preview lineage')
                seen_previews.remove(p)
                successful.append(rows[p]['request']['arguments']['kind'])
    check(set(successful)=={'primitive.create','repair.material','material.assign','transform.set','object.rename',
                            'uv.translate'} and successful.count('primitive.create')==2,'modeling coverage')
    at = load(run/'modeling-after.json')
    expected = {'Forge_LinkProof':(6,8),'Forge_ReviewedBlock':(6,8),'Forge_Panel':(1,4)}
    meshes = at['meshes']
    new = {k.split('|')[1]:v for k,v in meshes.items() if k not in before['meshes']}
    check(set(new)==set(expected) and all((len(new[k]['topology'][0]),len(new[k]['points']))==v
                                           for k,v in expected.items()),'new mesh geometry')
    check(all(meshes[k]==v for k,v in before['meshes'].items()),'existing mesh delta')
    check(all(before[k]==at[k] for k in ('references','animation','textures','selection','units','time','fixture_plugin')),
          'protected fixture scope')
    check(all(any(name in entry for entry in at['set_members']['P032_SG']) for name in ('Forge_ReviewedBlock','Forge_Panel')),
          'material coverage')
    result.update(steps=len(steps),writes=len(successful),model_turns=0,compact_max_bytes=summary['max_tool_text_bytes'],
                  undo_snapshot=digest(after),rollback_after_command='PASS',repair='FIXTURE_MATERIAL_REQUIRED',
                  codex=summary['codex'],codex_sha256=summary['codex_sha256'])
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--source',type=Path)
    args=parser.parse_args()
    print(json.dumps(verify_run(args.folder,source=args.source),indent=2))
