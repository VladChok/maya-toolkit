"""Start one private Maya batch process. Does not talk to a running Maya."""
import sys,json,subprocess,os,time,hashlib,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
HOME=HERE.parents[2]/'modeler-lab-p031'
STAGE=Path('D:/Agents/codex/forge-recovery-58-r01/maya-stage')
sys.path.insert(0,str(HERE.parents[1]/'tools'))
from code_mode_p032b_stage import validate,probe,private_environment
from code_mode_p032b_run import maya_pids,listeners
mode=sys.argv[1]
assert re.fullmatch('[a-z0-9]+',mode)
dst=HOME/mode
validate(STAGE)
d=dst/('run%02d'%len(list(dst.glob('run*'))))
d.mkdir()
for folder in ('temp','workspace','profile/2026/prefs'):(d/folder).mkdir(parents=True)
(d/'profile/2026/prefs/userPrefs.mel').write_text('optionVar -version 3;\noptionVar -cat "Applications" -iv "commandportOpenByDefault" 0;\noptionVar -cat "Security" -iv "SafeModeExecUserSetupScript" 0;\n')
print(probe(STAGE,d/'probe')['status'],flush=True)
env=private_environment(STAGE,d)
for key in ('OPENAI_API_KEY','CODEX_API_KEY','ANTHROPIC_API_KEY'):env.pop(key,None)
peers=sorted(maya_pids())
ports=listeners(peers)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
script=HERE/'maya_scene.py'
start=time.monotonic()
with (d/'batch.log').open('xb') as f:
    res=subprocess.run([str(STAGE/'bin/mayapy.exe'),str(script),sha(dst/'source.json')],cwd=d,env=env,stdout=f,stderr=f,stdin=subprocess.DEVNULL,timeout=240,creationflags=subprocess.CREATE_NO_WINDOW)
elapsed=time.monotonic()-start
receipt=dict(rc=res.returncode,seconds=elapsed,peers_unchanged=peers==sorted(maya_pids()),ports_unchanged=ports==listeners(peers),script=sha(script),source=sha(dst/'source.json'))
(d/'process.json').write_text(json.dumps(receipt,indent=2))
print((d/'batch.log').read_text(errors='replace')[-1100:])
print(receipt)
if res.returncode or not (d/'verified.json').exists():sys.exit(2)
