"""Run the P02 bounded read language over the live fixture. No model-visible intermediate rows."""
import uuid
from ..core import Fault
from ..p02.audit import AuditStore
from ..p02.engine import Engine
from ..p031.reconciliation import digest
from .contract import SECTIONS


class ScenePlans:
    def __init__(self, client):
        self.client = client
        self.audit = AuditStore(client.folder/('plan-audit-'+str(uuid.uuid4())))
        self.engine = None
        self.binding = None

    def identity(self):
        return (self.client.principal.client_id, digest(self.client.context().wire()))

    def read(self, section, arguments):
        rows, offset = [], 0
        while True:
            req = dict(section=section,offset=offset,limit=16)
            receipt = self.client.action('scene.inspect',req,str(uuid.uuid4()))
            if receipt['state'] != 'COMPLETED':
                raise Fault('READ_UNCONFIRMED')
            page = receipt['result']
            if page['offset'] != offset or len(rows)+len(page['rows']) > 4096:
                raise Fault('PAGE_BOUNDARY')
            rows.extend(page['rows'])
            if page['next_offset'] is None:
                if len(rows) != page['total']:
                    raise Fault('INCOMPLETE_PAGE')
                break
            if page['next_offset'] <= offset:
                raise Fault('PAGE_BOUNDARY')
            offset = page['next_offset']
        return [dict(path=s) for s in rows] if section=='selection' else rows

    def execute(self, program):
        binding = self.identity()
        if self.engine is None or self.binding != binding:
            if self.engine:
                self.engine.close()
            self.engine = Engine(self.read,self.audit,identity=self.identity,allowed=SECTIONS,timeout=20,
                                 max_response=8192,max_intermediate=8*1024**2,max_retained=4*1024**2)
            self.binding = binding
        return self.engine.execute(program)

    def details(self, args):
        if self.engine is None:
            raise Fault('UNKNOWN_EXPIRED_DETAIL')
        return self.engine.fetch(**args)

    def close(self):
        if self.engine:
            self.engine.close()
        self.audit.close()
