"""Local operator-owned jobs. Imported documents never define a path or callable."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import tempfile
from uuid import uuid4

from ..asset_paths import local_file_path
from ..mirror_texture_transfer.files import sha256
from ..shared_asset import artifact, require

AREAS = ('inputs','provenance','inspection','visual','plans','execution','validation','outputs','reports')


def local(path):
    path = Path(path).absolute()
    require(local_file_path(str(path),literal=True) == path,'HOLD_UNSAFE_LOCAL_PATH')
    return path


def read(path):
    return json.loads(local(path).read_text(encoding='utf8'))


def save(path, value):
    path=local(path)
    with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=path.parent,delete=False) as stream:
        temp=Path(stream.name)
        try:
            json.dump(value,stream,ensure_ascii=False,indent=2,allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)


def create(jobs,source,profile,strategy):
    job=local(jobs)/uuid4().hex
    job.mkdir()
    for name in AREAS:
        (job/name).mkdir()
    state=dict(schema=1,job_id=job.name,asset=source.name,status='STAGING',source=str(source),
               profile=profile,strategy=strategy,gates={f'G{i}':'NOT_VERIFIED' for i in range(1,9)},
               artifacts={},pins={},history=[])
    save(job/'state.json',state)
    return job,state


def lookup(jobs, key):
    require(isinstance(key,str) and re.fullmatch(r'[0-9a-f]{32}',key),'HOLD_JOB_ID')
    job=local(Path(jobs)/key)
    state=read(artifact(job,'state.json'))
    require(state['job_id']==key and state['schema']==1,'HOLD_JOB_RECORD')
    return job,state


@contextmanager
def writer(job):
    """An OS advisory write lock is released even when the Python process dies."""
    with local(job/'writer.lock').open('a+b') as f:
        if f.tell()==0:
            f.write(b'0')
            f.flush()
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            try:
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError as exc:
                raise ValueError('HOLD_JOB_BUSY') from exc
        else:
            import fcntl
            try:
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ValueError('HOLD_JOB_BUSY') from exc
        yield


def inventory(root, *, limit=128*1024*1024):
    """Strict local tree. Reject links before descent, bound total bytes and entries."""
    root=local(root)
    require(root.is_dir(),'HOLD_MISSING_DIRECTORY')
    result={}
    pending=[root]
    count=total=0
    while pending:
        for entry in pending.pop().iterdir():
            local(entry)
            count+=1
            require(count<=2048,'HOLD_PACKAGE_FILE_COUNT')
            if entry.is_dir():
                pending.append(entry)
            else:
                require(entry.is_file(),'HOLD_NONREGULAR_FILE')
                total+=entry.stat().st_size
                require(total<=limit,'HOLD_PACKAGE_SIZE')
                result[entry.relative_to(root).as_posix()]=sha256(entry)
    return result


def pin(job,state,key,path):
    path=local(path)
    rel=path.relative_to(job).as_posix()
    state['artifacts'][key]=rel
    state['pins'][key]=inventory(path) if path.is_dir() else sha256(path)


def check(job,state):
    """Re-bind every checkpoint to its original bytes, including complete visual packages."""
    for key,rel in state['artifacts'].items():
        require(rel and not Path(rel).is_absolute() and '..' not in Path(rel).parts,'HOLD_RECORD_PATH')
        path=local(job/rel)
        require(path.is_relative_to(job),'HOLD_RECORD_PATH')
        expected=state['pins'][key]
        actual=inventory(path) if isinstance(expected,dict) else sha256(artifact(job,rel))
        require(actual==expected,'HOLD_CHANGED_ARTIFACT '+key)
    if 'originals' in state:
        base=local(Path(state['source']).parent)
        for rel,expected in state['originals'].items():
            require(sha256(artifact(base,rel))==expected,'HOLD_CHANGED_SOURCE')
    return True


def stage(job,state,status):
    state.update(status=status,error=None)
    state['history'].append(status)
    save(job/'state.json',state)
