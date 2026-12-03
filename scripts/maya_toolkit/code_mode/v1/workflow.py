"""Offline deterministic planning through the installed Codex app-server and public MCP tools."""
import json
from pathlib import Path
import sys
import time
import uuid

sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from maya_toolkit.code_mode.p031.reconciliation import canonical
from maya_toolkit.code_mode.p039.client import CodexClient, CODEX_SHA
from maya_toolkit.code_mode.v1.contract import SECTIONS, require
from maya_toolkit.code_mode.v1.mcp import DEFINITIONS


def run(folder):
    codex = CodexClient(folder,Path(__file__).with_name('mcp.py'))
    steps = []
    def call(name, **args):
        if name not in ('health','disconnect','plan','details') and 'request_id' not in args:
            args['request_id'] = str(uuid.uuid4())
        start = time.monotonic()
        raw = codex.call(dict(name='forge_'+name,arguments=args))
        reply = json.loads(raw)
        steps.append(dict(tool=name, arguments=args, reply=reply, text_bytes=len(raw.encode()),
                          elapsed_ms=round((time.monotonic()-start)*1000,2)))
        if name in ('inspect','validate','preview','apply','status'):
            require(reply.get('state') == 'COMPLETED', 'WORKFLOW_STEP_'+str(reply.get('reason')))
        return reply
    def inspect(section):
        return call('inspect',section=section,offset=0,limit=3)['result']
    def change(edit):
        proposal = call('preview', edit=edit)
        require(proposal['result']['dry_run'] and proposal['result']['edit'] == edit, 'INVALID_PREVIEW')
        row = call('apply',preview=proposal['request_id'])
        require(row['result']['verified'] and row['preservation']=='SCOPED_DELTA', 'INVALID_WRITE_RECEIPT')
        return row
    try:
        inventory = codex.connect(folder,DEFINITIONS)
        health = call('health')
        require(not health['held'] and health['scope']=='DISPOSABLE_SCENE', 'HOST_HELD')
        initial = inspect('summary')
        # Codex sends one bounded dataflow. Source geometry and the missing texture stay in the local audit.
        program = dict(version=2,steps=[
            dict(id='meshes',op='read',tool='geometry'),
            dict(id='polys',op='aggregate',inputs=['meshes'],spec={'field':'faces'}),
            dict(id='assets',op='read',tool='textures'),
            dict(id='present',op='filter',inputs=['assets'],spec=dict(field='status',predicate='eq',value='PRESENT')),
            dict(id='names',op='select',inputs=['present'],spec=dict(fields=['node']))],returns=['polys','names'])
        plan = call('plan',program=program)
        require(plan['results']['polys']['sum']==initial['polygons'] and plan['coverage']['findings'].get(
                'STATUS_MISSING')==initial['texture_status']['MISSING'], 'REDUCER_COVERAGE')
        detail = call('details',ref=plan['details']['assets']['ref'],offset=0,limit=1)
        require(len(detail['rows'])==1 and detail['total_rows']==initial['counts']['textures'],'DETAIL_PAGE')
        for section in SECTIONS:
            page = inspect(section)
            require(page['total'] == initial['counts'][section], 'INSPECTION_COVERAGE')
        first = change(dict(kind='primitive.create',shape='cube',name='Forge_Block'))
        uid = first['result']['object']
        check = call('validate',object=uid)['result']
        require(check['faces']==6 and 'FIXTURE_MATERIAL_REQUIRED' in check['findings'], 'NO_REPAIR_FINDING')
        fixed = change(dict(kind='repair.material',object=uid))
        require(not fixed['result']['observed']['findings'], 'REPAIR_FAILED')
        change(dict(kind='transform.set',object=uid,xyz=[2.0,1.0,-3.0]))
        change(dict(kind='object.rename',object=uid,name='Forge_ReviewedBlock'))
        change(dict(kind='uv.translate',object=uid,duv=[.25,-.125]))
        verified = call('validate',object=uid)['result']
        require(verified['name']=='Forge_ReviewedBlock' and verified['xyz']==[2,1,-3] and verified['findings']==[],
                'BLOCK_VALIDATION')
        second = change(dict(kind='primitive.create',shape='plane',name='Forge_Panel'))
        panel = second['result']['object']
        change(dict(kind='material.assign',object=panel,group='fixture'))
        panel_check = call('validate',object=panel)['result']
        require(panel_check['faces']==1 and not panel_check['findings'], 'PANEL_VALIDATION')
        after = inspect('summary')
        require(after['polygons']==initial['polygons']+7 and after['vertices']==initial['vertices']+12
                and after['texture_status']==initial['texture_status'], 'SUMMARY_DELTA')
        receipt = call('status',request_id=first['request_id'])
        require(receipt == first, 'STATUS_CHANGED_AFTER_EDITS')
        require(call('disconnect')['disconnected'], 'DISCONNECT_UNCONFIRMED')
        require(20 <= len(steps) <= 50, 'WORKFLOW_LENGTH')
        report = dict(status='PASS',steps=len(steps), objects=[uid,panel], verified_faces=7,
                      verified_vertices=12, repairs=1, findings=verified['findings']+panel_check['findings'],
                      remaining_texture_findings=after['texture_status'], max_tool_text_bytes=max(s['text_bytes'] for s in steps),
                      model_turns=0, planner='DETERMINISTIC_OWNER_FIXTURE',codex=codex.version,codex_sha256=CODEX_SHA,
                      tools=sorted(t['name'] for t in inventory))
        (folder/'workflow-result.json').write_bytes(canonical(report))
    finally:
        (folder/'workflow-steps.json').write_bytes(canonical(steps))
        codex.close()

if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve())
