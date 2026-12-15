"""Local file hand-off using the disposable Maya QA polling pattern.
No server, command port, credentials on disk or model-selected paths. The owner of
both processes must provision a fresh shared secret, isolated folder and deadline.
"""
from pathlib import Path
import hmac
import json
import time
from .plan import BUDGET, digest, encode, require
from .host import scope


def emit(folder, index, kind, key, data):
    raw=encode(data)
    require(len(raw)<=2*BUDGET['payload_bytes'],'DATA_LIMIT')
    base=folder/f'{index:03}-{kind}'
    with base.with_suffix('.data').open('xb') as stream:
        stream.write(raw)
    tag=hmac.digest(key,base.name.encode()+raw,'sha256').hex()
    header=encode(dict(size=len(raw),sha256=digest(raw),tag=tag))
    require(len(header)<=1024,'CONTROL_LIMIT')
    temp=base.with_suffix('.tmp')
    with temp.open('xb') as stream:
        stream.write(header)
    temp.rename(base.with_suffix('.ready'))


def receive(folder,index,kind,key):
    base=folder/f'{index:03}-{kind}'
    marker=base.with_suffix('.ready')
    if not marker.exists():
        return None
    payload=base.with_suffix('.data')
    require(marker.resolve()==marker and payload.resolve()==payload and marker.stat().st_size<=1024,'PATH')
    meta=json.loads(marker.read_bytes())
    require(payload.stat().st_size==meta['size']<=2*BUDGET['payload_bytes'],'DATA_SIZE')
    raw=payload.read_bytes()
    require(digest(raw)==meta['sha256'] and hmac.compare_digest(
        hmac.digest(key,base.name.encode()+raw,'sha256').hex(),meta['tag']),'BINDING')
    return json.loads(raw)


class End:
    def __init__(self,folder,arm,key,deadline):
        require(arm in ('A','B') and folder.is_dir() and folder.resolve()==folder and
                folder.parent.name==arm and folder.name=='channel' and len(key)==32,'CHANNEL')
        self.folder,self.key,self.arm,self.deadline=folder,key,arm,deadline
        self.index=0
        self.closed=False

    def check(self):
        require(not self.closed and self.index<80 and time.monotonic()<self.deadline,'CHANNEL_CLOSED')


class Dispatcher(End):
    """Call poll on the existing main-thread idle timer only, never recursively."""
    def __init__(self,host,**config):
        super().__init__(**config)
        require(host.arm==self.arm and host.folder==self.folder.parent,'HOST')
        self.host=host
        self.busy=False

    def poll(self):
        if self.busy or self.closed:
            return
        self.busy=True
        try:
            self.check()
            item=receive(self.folder,self.index,'request',self.key)
            if item is None:
                return
            method,args=item['method'],item['args']
            require(item['arm']==self.arm and time.monotonic()<item['until']<=self.deadline,'EXPIRED')
            allowed={'witness','undo_owned','verify_created','history_check','capture'}
            allowed.update({'direct'} if self.arm=='A' else {'forge_create','forge_validate'})
            require(method in allowed,'ROUTE')
            if method in ('direct','forge_create','forge_validate'):
                scope(args[0])
            if method=='capture':
                require(len(args)==1 and type(args[0])==int and 1<=args[0]<=BUDGET['turns'],'TURN')
            value=getattr(self.host,method)(*args)
            if method=='capture':
                require(value==self.folder.parent/f'view-{args[0]}','CAPTURE_DIR')
                value=value.name
            emit(self.folder,self.index,'reply',self.key,dict(ok=True,value=value))
            self.index+=1
        except Exception as exc:
            self.closed=True
            emit(self.folder,self.index,'reply',self.key,dict(ok=False,error=type(exc).__name__))
            raise
        finally:
            self.busy=False


class Remote(End):
    """Single synchronous caller. An interrupted send or unknown result is terminal."""
    check_payload=staticmethod(scope)

    def call(self,method,*args):
        self.check()
        self.closed=True
        end=min(self.deadline,time.monotonic()+60)
        emit(self.folder,self.index,'request',self.key,dict(arm=self.arm,method=method,args=args,until=end))
        while time.monotonic()<end:
            reply=receive(self.folder,self.index,'reply',self.key)
            if reply is not None:
                require(reply['ok'] is True,'HOST_HOLD')
                self.index+=1
                self.closed=False
                return reply['value']
            time.sleep(.04)
        raise TimeoutError('UNKNOWN_NO_RETRY')

    def capture(self,turn):
        require(self.call('capture',turn)==f'view-{turn}','CAPTURE_PATH')
        return self.folder.parent/f'view-{turn}'

    def witness(self):
        return self.call('witness')

    def undo_owned(self,state):
        return self.call('undo_owned',state)

    def history_check(self,state,initial):
        return self.call('history_check',state,initial)

    def direct(self,mesh):
        return self.call('direct',mesh)

    def forge_validate(self,mesh):
        return self.call('forge_validate',mesh)

    def forge_create(self,mesh):
        return self.call('forge_create',mesh)

    def verify_created(self,mesh,receipt,initial):
        return self.call('verify_created',mesh,receipt,initial)
