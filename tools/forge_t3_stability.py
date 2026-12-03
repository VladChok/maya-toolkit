"""Check native results, model provenance and measurements independently of model text."""
from collections import Counter
import hashlib
import json
import re
from pathlib import Path

from forge_owner_acceptance import check, load
from forge_t3_cases import EXPECTED, MATERIAL
from forge_v1_verify import receipts


def label(kind, value):
    return kind+'_'+hashlib.sha256(value.encode()).hexdigest()[:16]


def size(value):
    return len(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())


def expected_edits(spec, uid):
    start,end,shape,xyz,group,duv=spec
    edits=[dict(kind='primitive.create',name=start,shape=shape)]
    if start!=end:
        edits.append(dict(kind='object.rename',object=uid,name=end))
    if any(xyz):
        edits.append(dict(kind='transform.set',object=uid,xyz=xyz))
    if group==MATERIAL:
        edits.append(dict(kind='material.assign',object=uid,group='fixture'))
    if any(duv):
        edits.append(dict(kind='uv.translate',object=uid,duv=duv))
    return edits


def check_case(case, folder, parts, rows):
    from maya_toolkit.code_mode.p031.reconciliation import digest
    successful=[p for p in parts if p['state']['status']=='completed']
    names=[p['name'] for p in successful]
    check({'maya_health','maya_inspect','maya_plan'}<=set(names) and names.index('maya_health')<names.index('maya_inspect')<names.index('maya_plan')
          <min(i for i,n in enumerate(names) if n.startswith('maya_preview_')), 'READ_PLAN_FIRST')
    check(all(row['state']=='COMPLETED' for row in rows.values()),'UNEXPECTED_NATIVE_STATE')
    aliases={label('receipt',rid):rid for rid in rows}
    seen,previews={},{}
    compact_bytes=[]
    errors=[]
    for p in parts:
        state=p['state']
        if state['status']!='completed':
            errors.append(dict(tool=p['name'],error=state.get('error'),call=p['id']))
            compact_bytes.append(len(state.get('error',{}).get('message','').encode('utf8')))
            continue
        raw=state['content'][0]['text']
        compact_bytes.append(len(raw.encode('utf8')))
        result=json.loads(raw)
        if result.get('stage')=='PREVIEW_NOT_ADMITTED':
            check(p['name'].startswith('maya_preview_') and not result['changed_scene'],'SERIAL_ADMISSION')
            errors.append(dict(tool=p['name'],error='WAITING_FOR_APPLY',call=p['id']))
            continue
        if 'receipt' not in result:
            check(p['name'] in ('maya_health','maya_plan'),'MISSING_NATIVE_RECEIPT')
            if p['name']=='maya_health':
                check(result['scope']=='DISPOSABLE_SCENE' and not result['held']
                      and set(result['operations'])=={'scene.inspect','model.preview','model.apply','object.validate'}
                      and result['context']['session_id']==load(folder/'binding.json')['context']['session_id'],
                      'MODEL_GRANT_SCOPE')
            continue
        rid=aliases[result['receipt']]
        row=rows[rid]
        check(result['state']==row['state'],'STATE_MISMATCH')
        seen[rid]=seen.get(rid,0)+1
        op, args=row['request']['operation'],row['request']['arguments']
        inp=state['input']
        if p['name']=='maya_status':
            check(inp['handle']==result['receipt'],'STATUS_BINDING')
        elif op=='model.preview':
            preview=label('preview',rid)
            check(result['dry_run'] and result['preview']==preview and row['result']['edit']==args,'BAD_PREVIEW')
            accepted_create=('maya_preview_create','maya_preview_plane') if args.get('shape')=='plane' else ('maya_preview_create',)
            check(p['name'] in {'primitive.create':accepted_create,
                              'object.rename':('maya_preview_rename',),'uv.translate':('maya_preview_uv',),
                              'material.assign':('maya_preview_material',),'transform.set':('maya_preview_move',)}[args['kind']],
                  'PREVIEW_TOOL')
            for key in inp:
                check(inp[key]==(label('object',args[key]) if key=='object' else args[key]),'MODEL_PREVIEW_ARGUMENT')
            previews[preview]=rid
        elif op=='model.apply':
            check(p['name']=='maya_apply' and previews[inp['preview']]==args['preview'] and result['verified']
                  and result['object']==label('object',row['result']['object']),'MODEL_WRITE_BINDING')
        elif op=='object.validate':
            check(p['name']=='maya_validate' and inp['object']==result['object']==label('object',args['object'])
                  and all(row['result'][k]==v for k,v in result.items() if k not in ('state','receipt','object','readback')),
                  'MODEL_VALIDATION_BINDING')
        else:
            check(op=='scene.inspect' and p['name']=='maya_inspect','UNEXPECTED_NATIVE_OP')
    check(set(seen)==set(rows),'UNEXPLAINED_NATIVE_ROW')
    baseline=load(folder/'binding.json')
    for row in rows.values():
        req=row['request']
        check(req['client_id']==baseline['client_id'] and all(req[k]==baseline['context'][k]
              for k in ('session_id','scene_id','bridge_generation')),'FOREIGN_NATIVE_RECEIPT')
    applied=[(rid,r) for rid,r in rows.items() if r['request']['operation']=='model.apply']
    edits=[]
    initial={}
    for rid,r in applied:
        pid=r['request']['arguments']['preview']
        pr=rows[pid]
        check(r['preservation']=='SCOPED_DELTA' and r['result']['verified']
              and pr['request']['fingerprint']==r['request']['fingerprint'],'UNVERIFIED_WRITE')
        edit=pr['request']['arguments']
        edits.append(edit)
        if edit['kind']=='primitive.create':
            initial[edit['name']]=r['result']['observed']
    want=[]
    objects=[]
    for spec in EXPECTED[case]:
        start,end,shape,xyz,group,duv=spec
        created=initial[start]
        uid=created['object']
        want.extend(expected_edits(spec,uid))
        matches=[r for r in rows.values() if r['request']['operation']=='object.validate'
                 and r['result']['object']==uid]
        check(matches,'FINAL_VALIDATE_'+end)
        final=matches[-1]['result']
        check(final['name']==end and final['xyz']==xyz and final['groups']==[group]
              and final['faces']==final['assigned_faces']==(6 if shape=='cube' else 1)
              and final['vertices']==(8 if shape=='cube' else 4) and final['uv_sets']==['map1'] and final['shells']==1
              and final['findings']==([] if group==MATERIAL else ['FIXTURE_MATERIAL_REQUIRED'])
              and set(final['unchecked'])=={'uv_overlap','self_intersection'},'NATIVE_READBACK_'+end)
        check(all(abs(after-before-delta)<1e-6 for oa,na,delta in zip(created['uv_bounds'],final['uv_bounds'],duv)
                  for before,after in zip(oa,na)) and final['uv_assignment']==created['uv_assignment'],'UV_READBACK_'+end)
        # The final validation must follow the last write to this exact object.
        order=list(rows)
        check(order.index(matches[-1]['request']['request_id'])>max(order.index(rid) for rid,r in applied
              if r['result']['object']==uid),'EARLY_VALIDATE')
        objects.append(final)
    check(Counter(map(digest,edits))==Counter(map(digest,want)),'ADDITIONAL_OR_MISSING_WRITE')
    reply_sizes=[size({k:r[k] for k in ('request','state','result','reason','checks','preservation')}) for r in rows.values()]
    failures=[load(p) for p in sorted(folder.glob('upstream-failure-*.json'))]
    call_args=Counter((p['name'],json.dumps(p['state']['input'],sort_keys=True)) for p in parts)
    return dict(case=case,objects=objects,successful_tool_calls=len(parts)-len(errors),model_errors=errors,
                upstream_failures=failures,
                repeated_model_call_args=sum(n-1 for n in call_args.values()),
                repeated_receipt_reads=sum(n-1 for n in seen.values()),writes=len(edits),
                mcp_output_text_bytes=compact_bytes,mcp_output_total_bytes=sum(compact_bytes),
                mcp_output_peak_bytes=max(compact_bytes),journal_projection_bytes=reply_sizes)


def check_snapshots(session,case):
    from forge_t3_evidence import verify_fixture
    from maya_toolkit.code_mode.p031.reconciliation import digest
    specs=EXPECTED[case]
    added={end:(xyz,6,8) if shape=='cube' else (xyz,1,4) for _,end,shape,xyz,group,duv in specs}
    proof=verify_fixture(session,added,groups={end:group for _,end,_,_,group,_ in specs})
    before=load(session/'preservation-before.json')
    edited=load(session/'modeling-after.json')
    rows=receipts(session/'request-audit.jsonl')
    run=next((session/'t3-runs').glob('*/t3-verified.json')).parent
    objects=load(run/'t3-verified.json')['objects']
    for final in objects:
        name=final['name']
        mesh=edited['meshes']['|'+name+'|'+name+'Shape']
        u=mesh['uv']['map1']
        check(final['uv_bounds']==[[min(a),max(a)] for a in u['coordinates']]
              and final['uv_assignment']==digest(u['assigned'])
              and final['connectivity']==digest(mesh['topology']),'SNAPSHOT_READBACK_'+name)
    base_ids={item[2][0] for item in before['nodes']}
    after_ids={item[2][0] for item in edited['nodes']}
    check(base_ids<=after_ids and len(after_ids-base_ids)==2*len(specs),'UNEXPECTED_NODE_CHANGE')
    check(all(n in edited['nodes'] for n in before['nodes'])
          and all(edited['attributes'][k]==v for k,v in before['attributes'].items()),'ORIGINAL_NODE_DRIFT')
    expected_new={name for _,end,_,_,_,_ in specs for name in ('|'+end,'|'+end+'|'+end+'Shape')}
    for key in ('attributes','connections'):
        check(set(edited[key])==set(before[key])|expected_new,'UNEXPECTED_DG_OBJECT')
    for group,members in before['set_members'].items():
        shapes={end+'Shape' for _,end,_,_,g,_ in specs if g==group}
        check(Counter(edited['set_members'][group])==Counter(members)+Counter(shapes),'UNRELATED_ASSIGNMENT')
    check(set(edited['set_members'])==set(before['set_members']),'SET_COUNT')
    for node,previous in before['connections'].items():
        prior=Counter(previous)
        current=Counter(edited['connections'][node])
        shapes=[end+'Shape.instObjGroups' for _,end,_,_,g,_ in specs if g==node]
        extra=current-prior
        check(not (prior-current) and all(extra[s]==1 for s in shapes),'UNRELATED_CONNECTION')
        slots=extra-Counter(shapes)
        check(sum(slots.values())==len(shapes) and all(re.fullmatch(re.escape(node)+r'\.dagSetMembers\[\d+\]',s)
              for s in slots),'UNRELATED_CONNECTION_SLOT')
    events=[json.loads(line) for line in (session/'ui-events.jsonl').read_bytes().splitlines()]
    dispatched=Counter((e['request_id'],e['operation']) for e in events if e['event']=='v1_dispatch')
    expected=Counter((rid,row['request']['operation']) for rid,row in rows.items())
    check(dispatched==expected and len(rows)==proof['native_invocations'],'DISPATCH_RECEIPT_MISMATCH')
    pins=load(session/'fixture-file-pins.json')
    check(all(hashlib.sha256((session/name).read_bytes()).hexdigest()==pin for name,pin in pins.items()),
          'SAVED_FIXTURE_CHANGED')
    proof['original_files']=pins
    proof['protected_nodes']=len(base_ids)
    return proof
