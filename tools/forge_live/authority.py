"""Non-owning live read authority. No Maya, process control, filesystem or network I/O."""
from collections import deque
from hashlib import sha256
from hmac import compare_digest
import re
import threading
import time
from uuid import UUID, uuid4

ABI = 'forge-live/0.1'
OP = 'scene.inspect'
ARGS = {'section': 'summary', 'offset': 0, 'limit': 1}
HEARTBEAT = 5
LOSS = 10
HARD = 600
READ_DEADLINE = 2
MAX_IDS = 128


class Refused(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Refused(reason)


def uuid_text(value):
    try:
        return isinstance(value, str) and str(UUID(value)) == value
    except ValueError:
        return False


def digest(secret):
    require(isinstance(secret, str) and re.fullmatch('[0-9a-f]{64}', secret), 'CREDENTIAL')
    return sha256(secret.encode('ascii')).hexdigest()


class LiveRead:
    def __init__(self, target, panel_key, bridge_current, clock=time.monotonic):
        self.target = dict(target)
        self.panel_hash = digest(panel_key)
        self.bridge_current = bridge_current
        self.clock = clock
        self.lock = threading.RLock()
        self.document = str(uuid4())
        self.revision = 0
        self.recent_pairs = deque(maxlen=128)
        self.closed = deque(maxlen=32)
        self._clear()

    def _clear(self, reason=None):
        if reason and self.pair:
            # Private host diagnostics only. The wire schema never exposes this journal.
            self.closed.append((self.clock(), reason))
        self.pair = None
        self.grant = None
        self.rows = {}
        self.pending = None
        self.phase = 'DISCONNECTED'

    def _sweep(self):
        now = self.clock()
        if self.pair:
            if now >= self.hard:
                self._clear('ABSOLUTE_EXPIRY' if self.grant else 'CONFIRMATION_EXPIRED')
            elif now >= self.loss:
                self._clear('HEARTBEAT_LOST')
            elif not self.bridge_current():
                self._clear('BRIDGE_CHANGED')
        if self.pending:
            row = self.rows[self.pending]
            if now >= row['deadline']:
                row.update(state='EXPIRED', payload=None)
                self.pending = None

    def panel(self, key, request):
        with self.lock:
            self._sweep()
            require(compare_digest(digest(key), self.panel_hash), 'PANEL_AUTH')
            require(type(request) is dict and request.get('target') == self.target
                    and self.bridge_current(), 'TARGET')
            action, pair = request.get('action'), request.get('pair')
            require(uuid_text(pair), 'PAIR')
            if action == 'select':
                require(set(request) == {'target','pair','action','client','client_hash'}
                        and request['client'] == 'codex'
                        and isinstance(request['client_hash'],str)
                        and re.fullmatch('[0-9a-f]{64}',request['client_hash']), 'SCOPE')
                require(not self.pair and pair not in self.recent_pairs and self.document, 'RESELECT_REQUIRED')
                self.recent_pairs.append(pair)
                self.pair, self.client_hash = pair, request['client_hash']
                self.phase = 'CONFIRM_IN_MAYA'
                self.loss = self.clock() + LOSS
                self.hard = self.clock() + 60
            else:
                require(set(request) == {'target','pair','action'} and pair == self.pair, 'STALE_PAIR')
                if action == 'heartbeat':
                    self.loss = self.clock() + LOSS
                elif action == 'detach':
                    self._clear('PANEL_DETACH')
                else:
                    raise Refused('ACTION')
            return self._metadata()

    def _metadata(self):
        return {'state': self.phase, 'pair': self.pair, 'grant': self.grant}

    def metadata(self):
        with self.lock:
            self._sweep()
            return self._metadata()

    def confirm_in_maya(self, displayed_pair):
        with self.lock:
            self._sweep()
            require(self.phase == 'CONFIRM_IN_MAYA' and displayed_pair == self.pair and self.document, 'STALE_CONFIRM')
            self.grant = str(uuid4())
            self.phase = 'READ_ONLY'
            self.hard = self.clock() + HARD
            self.loss = self.clock() + LOSS

    def revoke_in_maya(self):
        with self.lock:
            self._clear('MAYA_REVOKE')

    def replace_document(self, ready):
        with self.lock:
            self._clear('DOCUMENT_REPLACED')
            self.document = str(uuid4()) if ready else None
            self.revision = 0

    def selection_changed(self):
        with self.lock:
            self.revision += 1

    def client(self, key, request):
        with self.lock:
            self._sweep()
            require(self.phase == 'READ_ONLY' and compare_digest(digest(key), self.client_hash), 'CLIENT_AUTH')
            require(type(request) is dict and request.get('target') == self.target
                    and request.get('grant') == self.grant and request.get('pair') == self.pair, 'BINDING')
            action, rid = request.get('action'), request.get('id')
            fields = {'action','id','grant','pair','target'}
            require(uuid_text(rid), 'REQUEST_ID')
            if action == 'submit':
                args = request.get('args')
                require(set(request) == fields | {'op','args'} and request['op'] == OP and args == ARGS
                        and type(args['offset']) is int and type(args['limit']) is int, 'SCOPE')
                require(rid not in self.rows, 'DUPLICATE_ID')
                require(not self.pending and len(self.rows) < MAX_IDS, 'CAPACITY')
                self.rows[rid] = dict(state='QUEUED', document=self.document, revision=self.revision,
                                      deadline=self.clock()+READ_DEADLINE, payload=None)
                self.pending = rid
            else:
                require(action in ('status','take') and set(request) == fields, 'ACTION')
            row = self.rows.get(rid)
            if not row:
                return dict(state='UNKNOWN', id=rid)
            if row['state']=='READY' and (row['revision']!=self.revision or row['document']!=self.document):
                row.update(state='STALE',payload=None)
                self.pending = None
            if action == 'take' and row['state'] == 'READY':
                # Logical publication is atomic with revocation. Never replay a consumed payload.
                value = row['payload']
                row.update(state='DELIVERED',payload=None)
                self.pending = None
                return dict(state='DELIVERED',id=rid,summary=value)
            return dict(state=row['state'],id=rid)

    def tick(self, read_count):
        # Called at most once after the real Receiver's ordinary main-thread tick.
        with self.lock:
            self._sweep()
            rid = self.pending
            if not rid or self.rows[rid]['state'] != 'QUEUED':
                return
            row = self.rows[rid]
            if (row['document'],row['revision']) != (self.document,self.revision):
                row['state'], self.pending = 'STALE', None
                return
            row['state'] = 'RUNNING'
        try:
            count = read_count()
            valid = type(count) is int and 0 <= count <= 2**31-1
        except Exception:
            valid = False
        with self.lock:
            self._sweep()
            if self.rows.get(rid) is not row or self.pending != rid or row['state'] != 'RUNNING':
                return
            if not valid or (row['document'],row['revision']) != (self.document,self.revision):
                row['state'], self.pending = 'STALE', None
                return
            row.update(state='READY',payload={'selection_count':count})
