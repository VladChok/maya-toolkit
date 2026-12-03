"""Test Operator controller for one explicitly selected, already-open private Maya."""
import argparse
import json
from pathlib import Path
import secrets
import sys
import time
from uuid import uuid4

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from forge_live.authority import ABI, HEARTBEAT, digest, require
from forge_live.client import send
from forge_live.windows import image_id, owns_socket
from forge_installation import local_pilot, plain, site_record


def select(room,pid):
    room=plain(room)
    require(room.name in ('A','B') and room.parent.name.startswith('FORGE-P041-QA-') and
            room.parent.parent==local_pilot().parent,'PRIVATE_ROOM')
    peer=json.loads((room/'target.json').read_bytes())
    spec=json.loads((room/'manifest.json').read_bytes())
    target=peer['target']
    require(pid==target['pid']==json.loads((room/'opened.json').read_bytes())['pid']
            and target['abi']==ABI and target['build']==spec['build']
            and target['installation']==site_record(local_pilot())['id']
            and target['image']==image_id(spec['stage_exe']) and owns_socket(target,peer['port']), 'TARGET')
    return peer


def run(room,pid):
    peer=select(room,pid)
    pair=str(uuid4())
    secret=secrets.token_hex(32)
    panel_key=(room/'panel.private').read_text(encoding='ascii')
    def command(action,**extra):
        return send(peer,'panel',panel_key,dict(action=action,pair=pair,**extra))
    run_dir=room/('connection-'+pair)
    run_dir.mkdir()
    command('select',client='codex',client_hash=digest(secret))
    print('Maya',room.name,'PID',pid,'Codex ·',pair[:8],flush=True)
    (run_dir/'challenge.json').write_text(json.dumps(dict(pid=pid,code=pair[:8],state='CONFIRM_IN_MAYA')))
    issued=False
    try:
        while not (run_dir/'detach').exists():
            reply=command('heartbeat')
            if reply['state']=='READ_ONLY' and not issued:
                cfg=dict(peer=peer,grant=reply['grant'],pair=pair,secret=secret)
                temp=run_dir/'reader.pending'
                temp.write_text(json.dumps(cfg))
                temp.rename(run_dir/'reader.private.json')
                issued=True
                print('READ_ONLY',flush=True)
            time.sleep(HEARTBEAT)
        reply=command('detach')
        require(reply['state']=='DISCONNECTED','DETACH_ACK')
        final='DETACHED'
    except (OSError,ValueError):
        final='UNKNOWN_OR_REVOKED'
    finally:
        (run_dir/'reader.private.json').unlink(missing_ok=True)
        (run_dir/'closed.json').write_text(json.dumps(dict(state=locals().get('final','UNKNOWN'))))
        print(locals().get('final','UNKNOWN'),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('room',type=Path)
    source=p.add_mutually_exclusive_group(required=True)
    source.add_argument('--pid',type=int)
    source.add_argument('--selected-room',action='store_true')
    a=p.parse_args()
    pid=json.loads((a.room/'opened.json').read_bytes())['pid'] if a.selected_room else a.pid
    run(a.room,pid)
