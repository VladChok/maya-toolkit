"""Offline-only exercise of walk with synthetic transport and the unaltered four smoke observations.
Run with -I -B. No credentials or client, no requests to Maya. Temporary outputs are never native evidence.
"""
import sys, json, tempfile, hashlib
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import practical as p
from practical import r,O,persist
import test_geometry as g,test_bridge as b
from bridge import measure,canonical,CAPABILITIES
src=g.ARCHIVE.parent
rows=[x['record'] for x in map(json.loads,(src/'request-audit.jsonl').read_bytes().splitlines()) if x['record'].get('state')=='COMPLETED']
class Stub(b.Tape):
 def close(self):return 0
class Adapter:
 def inventory(self):return O.digest(r.mcp.DEFINITIONS)
 def tool(self,name,**args):
  req=rows[0]['request']
  ctx={k:req[k] for k in ('bridge_generation','fingerprint','revision','scene_id','session_id')}
  client=req['client_id']
  if name=='health':return dict(scope='DISPOSABLE_SCENE',registry_version=r.mcp.EDITION,held=False,operations=list(CAPABILITIES),context=ctx,client_id=client)
  row=rows[int(name=='apply')]
  rid=args.pop('request_id')
  req,size=measure(ctx,client,rid,'model.'+name,args.get('edit',args))
  intents=host/'client-intents'/client
  intents.mkdir(parents=True,exist_ok=True)
  persist(intents/rid,req)
  persist(host/('wire-'+rid+'.json'),dict(operation='model.'+name,request_id=rid,bytes=size,intent_sha256=hashlib.sha256(canonical(req)).hexdigest()))
  return dict(state=row['state'],result=row['result'],preservation=row['preservation'],scene_current=True,request_id=rid)
with tempfile.TemporaryDirectory(dir=r.HOME/'temp') as temp:
 root=Path(temp)
 host=root/'maya'
 host.mkdir()
 ss=g.archive()
 seq=iter(zip(['observe','observe','undo','redo'],ss))
 def qa(name):
  action,snapshot=next(seq)
  assert action==name
  return snapshot
 with patch.object(r,'OUT',root),patch.object(r,'client',return_value=Stub()),patch.object(r,'session',return_value={'threadId':'thread'}):
  checks,notes={},{}
  r.walk(Adapter().tool,qa,'redo',checks,notes)
  assert all(checks.values()) and notes['geometry']['status']=='PASS' and (host/'verified-redo.json').is_file()
  print('offline only',checks,notes['geometry']['record'],(host/'verified-redo.json').is_file())
