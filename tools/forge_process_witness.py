"""Read-only Windows witnesses for the disposable Maya launcher and its private job."""
import ctypes as ct
from ctypes import wintypes as w
import json
from pathlib import Path
import threading
import time


class Entry(ct.Structure):
    _fields_ = [('size',w.DWORD),('usage',w.DWORD),('pid',w.DWORD),('heap',ct.c_size_t),
                ('module',w.DWORD),('threads',w.DWORD),('parent',w.DWORD),('priority',w.LONG),
                ('flags',w.DWORD),('exe',w.WCHAR*260)]


def api(name, result, *args):
    fn = getattr(kernel,name)
    fn.argtypes,fn.restype = args,result
    return fn


def checked(value):
    if not value:
        raise ct.WinError(ct.get_last_error())
    return value


kernel = ct.WinDLL('kernel32',use_last_error=True)
open_process = api('OpenProcess',w.HANDLE,w.DWORD,w.BOOL,w.DWORD)
close_handle = api('CloseHandle',w.BOOL,w.HANDLE)
times = api('GetProcessTimes',w.BOOL,w.HANDLE,*([ct.POINTER(w.FILETIME)]*4))
image_name = api('QueryFullProcessImageNameW',w.BOOL,w.HANDLE,w.DWORD,w.LPWSTR,ct.POINTER(w.DWORD))
in_job = api('IsProcessInJob',w.BOOL,w.HANDLE,w.HANDLE,ct.POINTER(w.BOOL))
wait = api('WaitForSingleObject',w.DWORD,w.HANDLE,w.DWORD)
exit_code = api('GetExitCodeProcess',w.BOOL,w.HANDLE,ct.POINTER(w.DWORD))
snapshot = api('CreateToolhelp32Snapshot',w.HANDLE,w.DWORD,w.DWORD)
first = api('Process32FirstW',w.BOOL,w.HANDLE,ct.POINTER(Entry))
following = api('Process32NextW',w.BOOL,w.HANDLE,ct.POINTER(Entry))
query_job = api('QueryInformationJobObject',w.BOOL,w.HANDLE,ct.c_int,w.LPVOID,w.DWORD,ct.POINTER(w.DWORD))


def filetime(value):
    return (value.dwHighDateTime<<32) | value.dwLowDateTime


def process_times(handle):
    values = [w.FILETIME() for _ in range(4)]
    checked(times(handle,*(ct.byref(v) for v in values)))
    return [filetime(v) for v in values]


def process_table():
    handle = snapshot(2,0)
    if handle==ct.c_void_p(-1).value:
        raise ct.WinError(ct.get_last_error())
    try:
        row = Entry()
        row.size = ct.sizeof(row)
        checked(first(handle,ct.byref(row)))
        result = {}
        while True:
            result[row.pid] = (row.parent,row.exe)
            if not following(handle,ct.byref(row)):
                if ct.get_last_error()!=18:  # ERROR_NO_MORE_FILES
                    raise ct.WinError(ct.get_last_error())
                return result
    finally:
        close_handle(handle)


class Process:
    def __init__(self,pid,*,job_witness=None):
        self.pid = pid
        # SYNCHRONIZE and query-limited-information. No terminate or write rights.
        self.handle = open_process(0x100000|0x1000,False,pid)
        if not self.handle:
            raise OSError(f'OpenProcess({pid}): {ct.WinError(ct.get_last_error())}')
        try:
            self.created = self.clock()[0]
            # The process table and mapped executable can become observable at
            # different times during Windows process creation. Keep this exact
            # kernel handle pinned for every retry. Never substitute a PID.
            table_parent,table_name = process_table()[pid]
            self.parent = table_parent
            deadline=time.monotonic()+.12 if job_witness else 0
            while True:
                buf,size = ct.create_unicode_buffer(32768),w.DWORD(32768)
                if image_name(self.handle,0,buf,ct.byref(size)):
                    self.image=buf.value
                    break
                error=ct.get_last_error()
                if job_witness:
                    job_witness('job_image_pending',pid=pid,created_filetime=self.created,
                                parent_pid=table_parent,image_name=table_name,winerror=error)
                if error!=5 or time.monotonic()>=deadline or not self.alive():
                    raise OSError(f'QueryFullProcessImageName({pid}): {ct.WinError(error)}')
                time.sleep(.01)
            if not self.alive():
                raise RuntimeError('PROCESS_EXITED_DURING_IDENTIFICATION')
        except BaseException:
            self.close()
            raise

    def clock(self):
        return process_times(self.handle)

    def alive(self,timeout_ms=0):
        result = wait(self.handle,timeout_ms)
        if result not in (0,258):
            raise ct.WinError(ct.get_last_error())
        return result==258

    def member(self,job):
        value = w.BOOL()
        checked(in_job(self.handle,job,ct.byref(value)))
        return bool(value.value)

    def existed_at(self, created):
        if created < self.created:
            return False
        return self.alive() or created <= self.clock()[1]

    def identity(self):
        return dict(pid=self.pid,created_filetime=self.created,parent_pid=self.parent,image=self.image)

    def state(self):
        if self.alive():
            return dict(pid=self.pid,created_filetime=self.created,alive=True)
        code = w.DWORD()
        checked(exit_code(self.handle,ct.byref(code)))
        return dict(pid=self.pid,created_filetime=self.created,alive=False,
                    exit_filetime=self.clock()[1],exit_code=code.value)

    def close(self):
        if self.handle:
            checked(close_handle(self.handle))
            self.handle=None


class JobPids(ct.Structure):
    # Launcher limits the job to at most 14 processes.
    _fields_=[('assigned',w.DWORD),('listed',w.DWORD),('pids',ct.c_size_t*64)]


def exited_identity(pid, expected_created=None):
    """Reopen the listed identity. Only a signalled handle and OS exit time count."""
    handle = checked(open_process(0x100000|0x1000, False, pid))
    try:
        result = wait(handle, 0)
        if result == 258:
            return None
        if result != 0:
            raise ct.WinError(ct.get_last_error())
        created, ended, _, _ = process_times(handle)
        if not ended or (expected_created is not None and created != expected_created):
            raise RuntimeError('EXIT_IDENTITY_MISMATCH')
        code = w.DWORD()
        checked(exit_code(handle, ct.byref(code)))
        return dict(pid=pid, created_filetime=created, exit_filetime=ended, exit_code=code.value)
    finally:
        checked(close_handle(handle))


class Accounting(ct.Structure):
    _fields_=[('user',ct.c_int64),('kernel',ct.c_int64),('period_user',ct.c_int64),('period_kernel',ct.c_int64),
              ('page_faults',w.DWORD),('total',w.DWORD),('active',w.DWORD),('terminated',w.DWORD)]


class Memory(ct.Structure):
    _fields_=[('length',w.DWORD),('load',w.DWORD)]+[(name,ct.c_uint64) for name in
        ('total','available','commit_limit','commit_available','virtual','virtual_available','extended')]


memory_status=api('GlobalMemoryStatusEx',w.BOOL,ct.POINTER(Memory))


def job_metrics(job):
    a=Accounting()
    checked(query_job(job,1,ct.byref(a),ct.sizeof(a),None))
    memory=Memory()
    memory.length=ct.sizeof(memory)
    checked(memory_status(ct.byref(memory)))
    return dict(active=a.active,total=a.total,terminated=a.terminated,user_100ns=a.user,
                kernel_100ns=a.kernel,page_faults=a.page_faults,machine_available_ram=memory.available,
                machine_memory_load_percent=memory.load)


def job_pids(job):
    info=JobPids()
    checked(query_job(job,3,ct.byref(info),ct.sizeof(info),None))
    if info.listed!=info.assigned or info.listed>len(info.pids):
        raise RuntimeError('INCOMPLETE_JOB_OBSERVATION')
    return list(info.pids[:info.listed])


class Witness:
    def __init__(self,folder,peers):
        self.log=(folder/'process-witness.jsonl').open('x',encoding='utf8')
        self.log_lock=threading.Lock()
        self.stop=threading.Event()
        self.observer=None
        self.observation_error=None
        self.peers=[]
        self.worker=self.host=None
        self.descendants={}
        self.began=False
        try:
            for pid in peers:
                self.peers.append(Process(pid))
            self.record('peers_before',peers=[p.identity() for p in self.peers])
            self.observer=threading.Thread(target=self.watch_peers,name='FORGE peer observation')
            self.observer.start()
        except BaseException:
            self.close()
            raise

    def record(self,event,**fields):
        with self.log_lock:
            self.log.write(json.dumps(dict(event=event,utc_ns=time.time_ns(),monotonic_ns=time.monotonic_ns(),**fields))+'\n')
            self.log.flush()

    def watch_peers(self):
        # Independent of blocking preflight, listener queries and job cleanup.
        # The retained handle supplies the OS exit time even between two samples.
        try:
            while not self.stop.is_set():
                states=[p.state() for p in self.peers]
                self.record('peer_watch',peers=states)
                if not all(p['alive'] for p in states):
                    return
                self.stop.wait(.12)
        except Exception as exc:
            self.observation_error=exc

    def begin(self,tree):
        self.worker=Process(tree.child.pid)
        if (self.worker.created != process_times(int(tree.child._handle))[0]
                or not self.worker.member(tree.handle) or job_pids(tree.handle)!=[tree.child.pid]):
            raise RuntimeError('WORKER_JOB_UNCONFIRMED')
        self.assert_disjoint(tree.handle)
        self.began=True
        self.record('before_worker_go',worker=self.worker.identity(),worker_member=True,
                    peer_members=[],job_pids=[tree.child.pid])

    def assert_disjoint(self,job):
        members=[p.pid for p in self.peers if p.member(job)]
        if members:
            self.record('foreign_job_members',pids=members)
            raise RuntimeError('FOREIGN_PROCESS_IN_OWNED_JOB')

    def verify_members(self,job):
        members=job_pids(job)
        if not members:
            return []
        if not self.began or not self.worker.member(job):
            raise RuntimeError('JOB_PROVENANCE_UNKNOWN')
        known={self.worker.pid:self.worker,**self.descendants}
        fresh={}
        inactive=set()
        try:
            for pid in members:
                if pid in known:
                    if known[pid].alive():
                        continue
                    expected=known[pid].created
                else:
                    try:
                        fresh[pid]=Process(pid,job_witness=self.record)
                        continue
                    except (OSError,RuntimeError,KeyError) as exc:
                        self.record('job_identity_lookup_failed',pid=pid,error=str(exc))
                    expected=None
                if pid not in job_pids(job):
                    inactive.add(pid)
                    continue
                try:
                    ended=exited_identity(pid,expected)
                except OSError as exc:
                    self.record('job_exit_lookup_failed',pid=pid,error=str(exc))
                    ended=None
                if ended:
                    self.record('job_member_already_exited',process=ended)
                    inactive.add(pid)
                elif pid not in job_pids(job):
                    inactive.add(pid)
                else:
                    self.record('unresolved_job_member',pid=pid,members=job_pids(job),
                                process_table_row=process_table().get(pid))
                    raise RuntimeError('ACTIVE_JOB_IDENTITY_UNKNOWN')
            while fresh:
                proved=[p for p in fresh.values() if p.parent in known and known[p.parent].existed_at(p.created)
                        and p.member(job)]
                if not proved:
                    raise RuntimeError('FOREIGN_JOB_LINEAGE')
                for p in proved:
                    self.record('job_descendant',process=p.identity(),parent_created=known[p.parent].created)
                    known[p.pid]=self.descendants[p.pid]=fresh.pop(p.pid)
            return [pid for pid in members if pid not in inactive]
        finally:
            for p in fresh.values():
                p.close()

    def identify_host(self,tree,pid,expected):
        proc=Process(pid)
        try:
            if (not proc.member(tree.handle) or proc.parent!=self.worker.pid or proc.created<self.worker.created
                    or Path(proc.image)!=expected or not self.worker.alive()):
                raise RuntimeError('HOST_OWNERSHIP_MISMATCH')
            self.record('host_identified',host=proc.identity(),member=True)
        except BaseException:
            proc.close()
            raise
        self.host=proc

    def sample(self,job=None):
        if self.observation_error is not None:
            raise RuntimeError('PEER_OBSERVATION_FAILED') from self.observation_error
        states=[p.state() for p in self.peers]
        self.record('peer_sample',peers=states,job_pids=self.verify_members(job) if job else None,
                    job=job_metrics(job) if job else None)
        return all(v['alive'] for v in states)

    def cleanup(self,tree,*,on_hold=None):
        # No orphan/foreign PID is ever adopted from a marker. The private job had
        # one authenticated worker before GO and inherits only its descendants.
        # Keep the kill-on-close handle open on ambiguity until natural exit.
        try:
            members=self.verify_members(tree.handle)
            self.assert_disjoint(tree.handle)
            if self.host and self.host.alive() and not self.host.member(tree.handle):
                raise RuntimeError('HOST_OWNERSHIP_MISMATCH')
            self.record('before_job_cleanup',job_pids=members,peer_members=[],job=job_metrics(tree.handle),
                        peers=[p.state() for p in self.peers],worker=self.worker.state() if self.worker else None,
                        host=self.host.state() if self.host else None)
        except (OSError,RuntimeError) as exc:
            self.record('cleanup_held',reason=str(exc))
            if on_hold:
                on_hold(tree,self,exc)
                raise
            # A failed query is not a witness of an empty job.
            while True:
                try:
                    if not job_pids(tree.handle):
                        break
                except (OSError,RuntimeError):
                    pass
                time.sleep(.25)
            self.record('job_empty_after_hold')
            tree.close()
            raise
        tree.close()
        for owned in (self.worker,self.host):
            if owned and owned.alive(5000):
                raise RuntimeError('OWNED_PROCESS_EXIT_UNCONFIRMED')
        self.record('after_job_cleanup',worker=self.worker.state() if self.worker else None,
                    host=self.host.state() if self.host else None)

    def close(self):
        self.stop.set()
        if self.observer and self.observer.ident is not None:
            self.observer.join()
        for p in [self.host,self.worker,*self.peers,*self.descendants.values()]:
            if p:
                p.close()
        self.log.close()
