"""Transport qualification with real private Receiver/Companion and offline Codex; no Maya."""
import argparse
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import threading
import time
from uuid import uuid4

REPO=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(REPO/'tools'),str(REPO/'scripts')]
from forge_live.authority import ABI, ARGS, OP, LiveRead, digest
from forge_live.client import connected, send
from forge_live.private_copy import copied_sources
from forge_live.windows import process_identity
from forge_client_builds import STABILITY, builds
from maya_toolkit.code_mode.p039.client import CodexClient


def legacy_job(peer, origin, key):
    """Start, query and cancel a private GLB intake job without importing a scene."""
    job=str(uuid4())
    def post(route,body):
        con=connected(peer)
        try:
            con.request('POST',route,json.dumps(body),{'Origin':origin,'Authorization':'Bearer '+key,'Content-Type':'application/json'})
            res=con.getresponse(); data=json.loads(res.read(2048))
            assert res.status in (200,201,202),(res.status,data)
            return data
        finally:con.close()
    assert post('/v1/uploads/'+job,{'kind':'glb','source_host':'qa'})['job_id']==job
    assert post('/v1/jobs/'+job,{})['status']=='receiving'
    post('/v1/cancel/'+job,{})
    assert post('/v1/jobs/'+job,{})['status']=='cancelled'
    return 'RECEIVING_TO_CANCELLED'


def codex_read(directory,config,request_id=None):
    process=CodexClient(directory,REPO/'tools/forge_live/mcp_entry.py',build=builds(STABILITY)['codex'],
                        stdio_args=['-I','-B',str(REPO/'tools/forge_live/mcp_entry.py'),str(config)])
    try:
        tools=process.connect(directory,required_tools=('forge_inspect',))
        assert {t['name'] for t in tools}=={'forge_inspect'}
        rid=request_id or str(uuid4())
        result=json.loads(process.call(dict(name='forge_inspect',arguments={**ARGS,'request_id':rid})))
        assert result['id']==rid
        return dict(version=process.version,tool='forge_inspect',state=result['state'],
                    summary_fields=list(result['summary']),selection_count=result['summary']['selection_count'])
    finally:process.close()


def check():
    with tempfile.TemporaryDirectory(dir=Path(os.environ['LOCALAPPDATA']),prefix='FORGE-P041-wire-') as tmp:
        root=Path(tmp)
        vendor=root/'vendor'
        copied_sources(Path.home()/'Documents/maya/2026/scripts',Path(os.environ['LOCALAPPDATA'])/'MeshScout/forge-p04/p04',vendor)
        # This isolated CPython process can bind exactly one ephemeral existing Receiver socket.
        import code_mode_p032b_site as guard
        sys.modules['sitecustomize']=guard
        sys.path.insert(0,str(vendor))
        from mesh_scout_receiver import Receiver
        import adapter
        origin='chrome-extension://'+'a'*32;legacy=secrets.token_hex(32)
        rec=Receiver(origin,legacy,port=0,import_root=root)
        target=dict(**process_identity(os.getpid()),abi=ABI,build='b'*64,installation=str(uuid4()),epoch=str(uuid4()),generation=1)
        peer=dict(target=target,port=rec.server.server_port)
        panel_key=secrets.token_hex(32);client_key=secrets.token_hex(32);pair=str(uuid4())
        host=LiveRead(target,panel_key,lambda:True)
        service=adapter.attach(rec,None,port=0,live=host)
        def panel(action,**extra):
            return send(peer,'panel',panel_key,dict(action=action,pair=pair,**extra))
        ordinary=legacy_job(peer,origin,legacy)
        panel('select',client='codex',client_hash=digest(client_key))
        host.confirm_in_maya(pair)  # controlled host double, never a native owner's confirmation
        cfg=dict(peer=peer,grant=host.metadata()['grant'],pair=pair,secret=client_key)
        config=root/'reader.private.json'; config.write_text(json.dumps(cfg))
        done=threading.Event()
        def tick():
            last=0
            while not done.wait(.04):
                host.tick(lambda:3)
                if time.monotonic()-last>4:
                    panel('heartbeat');last=time.monotonic()
        worker=threading.Thread(target=tick);worker.start()
        try:codex=codex_read(root,config)
        finally:done.set();worker.join()
        assert codex['state']=='DELIVERED' and codex['selection_count']==3
        assert panel('detach')['state']=='DISCONNECTED'
        assert service.server is rec.server and rec.thread.is_alive()
        after=legacy_job(peer,origin,legacy)
        service.close()
        assert rec.thread.is_alive()
        rec.close()
        return dict(host='controlled Python scene double',codex=codex,legacy_before=ordinary,legacy_after=after,
                    same_listener=True, legacy_after_extension_close=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native-config',type=Path)
    parser.add_argument('--codex-home-parent',type=Path)
    a=parser.parse_args()
    if a.native_config:
        a.codex_home_parent.mkdir(exist_ok=False)
        result=codex_read(a.codex_home_parent,a.native_config)
    else:result=check()
    print(json.dumps(result))
