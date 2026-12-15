"""Share only allow-listed counters and code hashes from a native attempt."""
import json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from modeler_lab.plan import LAB,verify,pin,save,require


def record(root,arm):
    require(pin(root/arm/"Tron.ma")==json.loads((root/"plan.json").read_bytes())["common"]["scene"],"SOURCE")
    host=root/arm
    def get(name):
        file=host/(name+'.json')
        return json.loads(file.read_bytes()) if file.is_file() else {}
    permit=get('permit')
    launch=get('launch')
    runtime=get('runtime')
    trial=get('trial')
    require(permit['plan_sha256']==pin(root/'plan.json'),'PLAN')
    closure={k:launch.get(k) for k in ['child_gone','peers_preserved','peer_listeners_preserved','pins_preserved']}
    result=dict(attempt=root.name,scope='views' if permit.get('capture_only') else 'qualification' if permit['qualification'] else arm,
         input_sha256=pin(host/'Tron.ma'),plan_sha256=permit['plan_sha256'],driver=permit['driver'],
         plugin_sha256=permit['plugin_sha256'],api=runtime.get('api'),private_profile=runtime.get('profile_owned'),
         production_imported=runtime.get('production_bridge_imported'),command_ports=len(runtime.get('ports',[])),
         prompted=bool(get('prompt-1')),ready=bool(get('ready')),closure=closure,
         host_result=get('ui-result').get('status'),closed=bool(get('closed')),trial_status=trial.get('status'),
         turns=len(trial.get('turns',[])),model_tools=trial.get('model_calls',0),corrections=trial.get('corrections',0),
         fault=get('fault').get('status'),undo_redo_cycles=get('qualification').get('cycles',0),
         native_receipt=get('receipt').get('status'),exported=bool(get('export')))
    return result


if __name__=='__main__':
    kind=sys.argv[1]
    require(kind in ('qual','views','run') and len(sys.argv[2])==2 and sys.argv[2].isdigit(),'ATTEMPT')
    root=LAB/(kind+'-'+sys.argv[2])
    print(json.dumps([record(root,a) for a in ('B' if kind!='run' else 'AB')],indent=2))
