"""Test Operator controller for one explicitly selected, already-open private Maya."""
import argparse
import json
from pathlib import Path
from itertools import islice
import secrets
import sys
import time
from uuid import uuid4

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from forge_live.authority import ABI, HEARTBEAT, Refused, digest, require, uuid_text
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


def reconcile(room,peer):
    """Collect only immutable credentials explicitly rejected on this same instance."""
    removed=0
    for path in islice(room.glob('connection-*/reader.private.json'),128):
        try:
            plain(path)
            if not path.is_file() or path.stat().st_size>4096:
                continue
            raw=path.read_bytes()
            cfg=json.loads(raw)
            if (type(cfg) is not dict or cfg.get('peer')!=peer or not uuid_text(cfg.get('pair')) or not uuid_text(cfg.get('grant'))
                    or path.parent.name!='connection-'+cfg['pair']):
                continue
            digest(cfg['secret'])
            send(peer,'client',cfg['secret'],dict(action='status',pair=cfg['pair'],grant=cfg['grant'],id=str(uuid4())))
        except Refused as exc:
            if str(exc)=='CLIENT_AUTH':
                try:
                    if path.read_bytes()==raw:
                        path.unlink()
                        removed+=1
                except FileNotFoundError:
                    pass  # A simultaneous clean disconnect already removed this file.
        except (OSError,ValueError,KeyError,TypeError):
            continue
    return removed


def run(room,pid):
    peer=select(room,pid)
    cleaned=reconcile(room,peer)
    started=time.monotonic_ns()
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
    except (OSError,ValueError) as exc:
        final='UNKNOWN_OR_REVOKED'
        reason=str(exc) if isinstance(exc,Refused) and str(exc) in ('STALE_PAIR','TARGET','PEER_IDENTITY','LISTENER_IDENTITY') else 'UNCONFIRMED'
    finally:
        (run_dir/'reader.private.json').unlink(missing_ok=True)
        (run_dir/'closed.json').write_text(json.dumps(dict(state=locals().get('final','UNKNOWN'),
               reason=locals().get('reason',locals().get('final','UNKNOWN')),started_ns=started,
               ended_ns=time.monotonic_ns(),prior_credentials_removed=cleaned,
               reader_removed=not (run_dir/'reader.private.json').exists())))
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
