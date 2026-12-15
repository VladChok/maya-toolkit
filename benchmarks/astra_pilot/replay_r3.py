"""Replay archived native reply shapes, including S08 with a verified pre-loss receipt. No calls to Maya."""
import sys,json,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pilot as p,fixture
for i,(pair,case,arm) in enumerate(p.ITEMS):
 name=(case+'-'+arm).lower()+('-final' if arm=='B1' else '-aligned' if i==7 else '')
 trace=p.O.load(p.FROZEN/'evidence/traces'/(name+'.json'))
 replies=[e for e in trace if e['event']=='tool_result']
 with tempfile.TemporaryDirectory(dir=p.WORK/'temp') as tmp, patch.object(fixture,'setup'):
  f=fixture.Fixture(i,{})
  driver=p.Interface(Path(tmp),'thread','turn',p.catalog(p.C.dynamic_catalog(f)),f)
  f.committed=lambda rid:True
  for k,e in enumerate(replies):
   tool=e['tool']
   args={}
   if tool=='forge_inspect':args=dict(section='hierarchy',offset=0,limit=16)
   if tool=='direct_batch':args=dict(operations=[dict(shape='cube' if val[1]==6 else 'plane',name=n,xyz=list(val[0])) for n,val in p.O.CASES[case].items()])
   if tool=='forge_preview':args=dict(edit=e['result']['result']['edit'])
   if tool=='forge_apply':args=dict(preview=replies[k-1]['request_id'])
   if tool.endswith('_status'):args=dict(request_id=e['request_id'])
   f.send=lambda n,a: replies[k+1]['result'] if e['result'].get('state')=='UNKNOWN' else e['result']
   with patch('agent_r3.uuid4',return_value=e['request_id']):
    result=driver(tool,args,'call-'+str(k),{})
    assert result==e['result'],(name,k)
  print(name,len(replies),'archived receipt path OK')
