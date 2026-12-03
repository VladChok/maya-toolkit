"""Bounded client for the one classified existing socket. Credentials stay off argv and logs."""
import http.client
import json
import time
from .authority import ARGS, OP, Refused, require
from .windows import owns_socket


def connected(peer):
    target,port=peer['target'],peer['port']
    if port==17557:
        # Only the active permanent edition may send to its registered
        # Companion. Verify both sockets before sending any credential.
        from forge_installation import local_pilot
        from .operator import active,instance
        root=local_pilot()
        active(root)
        require(instance(root,target['epoch'])==peer,'PRIMARY_REGISTRATION')
    require(type(port) is int and 1024<=port<=65535
            and port not in (17556,45000,50007) and owns_socket(target,port),'LISTENER_IDENTITY')
    con=http.client.HTTPConnection('127.0.0.1',port,timeout=2)
    try:
        con.connect()
        require(owns_socket(target,port,con.sock.getsockname()[1]),'PEER_IDENTITY')
        return con
    except BaseException:
        con.close()
        raise


def send(peer,role,key,message):
    require(role in ('panel','client'),'ROLE')
    con=connected(peer)
    try:
        con.request('POST','/v1/forge/live/1/'+role,json.dumps({**message,'target':peer['target']},separators=(',',':')),
                    {'Content-Type':'application/json','Authorization':'FORGE-Live '+key})
        response=con.getresponse()
        raw=response.read(2049)
        require(len(raw)<=2048,'OVERSIZED_RESPONSE')
        result=json.loads(raw)
        if response.status!=200:raise Refused(result.get('reason','DENIED'))
        return result
    finally:con.close()


class Reader:
    def __init__(self,config):
        self.config=config

    def wire(self,action,rid,**extra):
        cfg=self.config
        return send(cfg['peer'],'client',cfg['secret'],dict(pair=cfg['pair'],grant=cfg['grant'],id=rid,action=action,**extra))

    def action(self,op,payload,rid):
        require(op==OP and payload==ARGS and type(payload['limit']) is int and type(payload['offset']) is int,'SCOPE')
        self.wire('submit',rid,op=op,args=payload)
        until=time.monotonic()+2.5
        while time.monotonic()<until:
            state=self.wire('status',rid)['state']
            if state=='READY':
                result=self.wire('take',rid)
                require(result['state']=='DELIVERED' and set(result.get('summary',{}))=={'selection_count'},'UNKNOWN')
                return result
            require(state in ('QUEUED','RUNNING'),state)
            time.sleep(.06)
        raise Refused('UNKNOWN')
