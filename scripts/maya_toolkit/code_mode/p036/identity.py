"""Host-only enrollment of durable client identities. No credential endpoint."""
import hashlib
import hmac
from pathlib import Path
import secrets
import sqlite3
import threading
import uuid

from ..p031.reconciliation import identifier
from ..p031.registry import Denied


class ClientDirectory:
    """Provisioned by a trusted operator, in its application-owned local directory."""
    def __init__(self, directory):
        self.db = sqlite3.connect(Path(directory)/'client-authority.sqlite',check_same_thread=False)
        self.lock = threading.RLock()
        self.db.execute('PRAGMA synchronous=FULL')
        with self.db:
            self.db.execute('CREATE TABLE IF NOT EXISTS clients (id TEXT PRIMARY KEY, verifier BLOB NOT NULL, '
                            'revoked INTEGER NOT NULL CHECK (revoked IN (0,1)))')

    def enroll(self):
        with self.lock,self.db:
            if self.db.execute('SELECT COUNT(*) FROM clients').fetchone()[0] >= 128:
                raise Denied('HOLD_CLIENT_LIMIT')
            key, secret = str(uuid.uuid4()), secrets.token_urlsafe(32)
            self.db.execute('INSERT INTO clients VALUES (?,?,0)',(key,hashlib.sha256(secret.encode()).digest()))
            return key,secret

    def authenticate(self, client_id, secret):
        identifier(client_id)
        if type(secret) is not str or len(secret)!=43 or not secret.isascii():
            raise Denied('HOLD_CLIENT_AUTH')
        with self.lock:
            row = self.db.execute('SELECT verifier,revoked FROM clients WHERE id=?',(client_id,)).fetchone()
            if not row or row[1] or not hmac.compare_digest(row[0],hashlib.sha256(secret.encode()).digest()):
                raise Denied('HOLD_CLIENT_AUTH')
        return client_id

    def enabled(self, client_id):
        with self.lock:
            return self.db.execute('SELECT 1 FROM clients WHERE id=? AND revoked=0',(client_id,)).fetchone() is not None

    def revoke(self, client_id):
        with self.lock,self.db:
            self.db.execute('UPDATE clients SET revoked=1 WHERE id=?',(client_id,))

    def close(self):
        with self.lock:
            self.db.close()

    def revoke_all(self):
        with self.lock,self.db:
            self.db.execute('UPDATE clients SET revoked=1 WHERE revoked=0')
