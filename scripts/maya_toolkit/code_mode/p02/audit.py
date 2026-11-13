"""Content-addressed full audit: repeated large intermediates stored once locally."""
import hashlib
from pathlib import Path

from ..core import Fault, encoded
from ..mcp_server import Audit


class AuditStore:
    def __init__(self, root, limit=256*1024*1024):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=False)
        (self.root/'objects').mkdir()
        self.events = Audit(self.root/'events.jsonl')
        self.limit, self.used = limit, 0
        self.objects = set()

    def __call__(self, value):
        event = dict(value)
        if 'result' in event:
            raw = encoded(event.pop('result'))
            digest = hashlib.sha256(raw).hexdigest()
            if digest not in self.objects:
                if len(raw)+self.used > self.limit: raise Fault('AUDIT_OBJECT_LIMIT')
                (self.root/'objects'/digest).write_bytes(raw)
                self.objects.add(digest); self.used += len(raw)
            event['result_sha256'], event['result_bytes'] = digest, len(raw)
        self.events(event)

    def close(self):
        self.events.close()
