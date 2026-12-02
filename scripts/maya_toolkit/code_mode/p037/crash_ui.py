"""One controlled process-death barrier, exclusively in a contained fixture."""
import json
import os
from pathlib import Path
import threading

from ..p031.reconciliation import digest
from ..p033.ui import schedule
from ..p036.ui import RegisteredHost


class CrashHost(RegisteredHost):
    def client_work(self):
        client = self.clients[0]
        request = client.request('geometry.inspect')
        self.save('client-intent.json', request)
        client.receipt('submit',request)
        threading.Event().wait(35)

    def native(self, operation):
        result = super().native(operation)
        request_id = self.engine.active
        row = self.journal.records[request_id]
        if row['state'] != 'RUNNING' or operation != 'geometry.inspect':
            raise RuntimeError('NATIVE_BARRIER_NOT_REACHED')
        hashes = {Path(p).name:pin for p,pin in self.file_pins.items()}
        self.save('precrash-file-pins.json',hashes)
        after = self.oracle()
        self.save('before-process-death.json',after)
        if after != self.initial:
            raise RuntimeError('NATIVE_READ_CHANGED_SCENE')
        marker = dict(pid=os.getpid(),request_id=request_id,state=row['state'],owner_id=self.journal.owner_id,
                      computed_sha256=digest(result),baseline=digest(after),file_pins=hashes)
        tmp = self.out/'dispatch-crash.tmp'
        with tmp.open('xb') as file:
            file.write(json.dumps(marker).encode())
            file.flush()
            os.fsync(file.fileno())
        tmp.replace(self.out/'dispatch-crash.json')
        if not threading.Event().wait(30):
            raise RuntimeError('FAULT_CONTROLLER_TIMEOUT')


def start(request):
    schedule(request,CrashHost)
