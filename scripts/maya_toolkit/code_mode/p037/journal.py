import errno
import json
import os
import uuid

from ..p031.reconciliation import Journal, TRANSITIONS, canonical, identifier
from ..p031.registry import Denied


class RecoverableJournal(Journal):
    """Kernel-held lease. A persistent lease inode is never removed or replaced."""
    def _claim(self):
        if self.guard.exists():
            raise Denied('LEGACY_OWNER_REQUIRES_REVIEW')
        lease = self.path.with_suffix(self.path.suffix + '.lease')
        if self.path.exists() and not lease.is_file():
            raise Denied('OWNER_LINEAGE_MISSING')
        self.fd = os.open(lease, os.O_RDWR | os.O_CREAT, 0o600)
        self.owner_id = str(uuid.uuid4())
        self.recovered_owner = None
        try:
            if os.name == 'nt':
                import msvcrt
                os.lseek(self.fd, 0, os.SEEK_SET)
                msvcrt.locking(self.fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            os.close(self.fd)
            self.fd = None
            if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise Denied('QUEUE_OWNER_PRESENT') from None
            raise
        try:
            raw = os.read(self.fd, 1025)
            if raw:
                old = json.loads(raw)
                if set(old) != {'owner','open'} or type(old['open']) is not bool:
                    raise Denied('OWNER_METADATA_INCOMPLETE')
                identifier(old['owner'])
                if old['open']:
                    self.recovered_owner = old['owner']
            elif self.path.exists():
                raise Denied('OWNER_LINEAGE_MISSING')
        except BaseException:
            self._abort_open()
            raise

    def _finish_open(self):
        # Only record the successor after every original journal byte and
        # transition validated with the kernel lease held.
        self._owner_state(True)

    def _abort_open(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def _owner_state(self, occupied):
        raw = canonical(dict(owner=self.owner_id, open=occupied))
        os.lseek(self.fd, 0, os.SEEK_SET)
        if os.write(self.fd, raw) != len(raw):
            raise OSError('SHORT_LEASE_WRITE')
        os.ftruncate(self.fd, len(raw))
        os.fsync(self.fd)

    def _validate_loaded(self, row):
        super()._validate_loaded(row)
        rid = identifier(row['request']['request_id'])
        old = self.records.get(rid)
        if old is None:
            if row['state'] != 'ACCEPTED':
                raise Denied('JOURNAL_LINEAGE')
        elif (row['payload_sha256'] != old['payload_sha256']
                or (row['state'] not in TRANSITIONS.get(old['state'], ())
                    and not (row['state'] == old['state'] and row['state'] in ('RUNNING','UNKNOWN')
                             and row['cancel_requested'] is True))):
            raise Denied('JOURNAL_LINEAGE')

    def close(self):
        if self.fd is not None:
            try:
                self._owner_state(False)
            finally:
                os.close(self.fd)
                self.fd = None
