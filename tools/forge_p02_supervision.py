"""P02 Windows job. Losing the supervisor handle never terminates job members."""
import ctypes as ct
from ctypes import wintypes as w
import time

from code_mode_p032a_launch import Tree
from code_mode_p032b_run import save
from forge_process_witness import api, checked, close_handle, job_pids, kernel, query_job


class BasicLimits(ct.Structure):
    _fields_ = [('process_time', ct.c_int64), ('job_time', ct.c_int64), ('flags', w.DWORD),
                ('min_ws', ct.c_size_t), ('max_ws', ct.c_size_t), ('processes', w.DWORD),
                ('affinity', ct.c_size_t), ('priority', w.DWORD), ('scheduling', w.DWORD)]


class Limits(ct.Structure):
    _fields_ = [('basic', BasicLimits), ('io', ct.c_uint64*6), ('process_memory', ct.c_size_t),
                ('job_memory', ct.c_size_t), ('peak_process', ct.c_size_t), ('peak_job', ct.c_size_t)]


class SupervisedJob(Tree):
    def __init__(self, child, *, memory_limit, process_limit):
        if not (1<=process_limit<=32 and 128*1024**2<=memory_limit<=16*1024**3):
            raise ValueError('INVALID_JOB_LIMITS')
        create = api('CreateJobObjectW', w.HANDLE, w.LPVOID, w.LPCWSTR)
        configure = api('SetInformationJobObject', w.BOOL, w.HANDLE, ct.c_int, w.LPVOID, w.DWORD)
        assign = api('AssignProcessToJobObject', w.BOOL, w.HANDLE, w.HANDLE)
        api('TerminateJobObject', w.BOOL, w.HANDLE, w.UINT)
        self.child, self.kernel = child, kernel
        self.handle = checked(create(None,None))
        try:
            limits = Limits()
            limits.basic.flags = 0x200 | 0x8  # JOB_MEMORY and ACTIVE_PROCESS, no breakaway or kill-on-close
            limits.basic.processes = process_limit
            limits.job_memory = memory_limit
            checked(configure(self.handle,9,ct.byref(limits),ct.sizeof(limits)))
            actual = Limits()
            checked(query_job(self.handle,9,ct.byref(actual),ct.sizeof(actual),None))
            if ((actual.basic.flags,actual.basic.processes,actual.job_memory) !=
                    (limits.basic.flags,process_limit,memory_limit)):
                raise RuntimeError('JOB_POLICY_UNCONFIRMED')
            checked(assign(self.handle,int(child._handle)))
        except BaseException:
            self.release_handle()
            raise

    def release_handle(self):
        checked(close_handle(self.handle))
        self.handle=None


class Supervision:
    make_tree=SupervisedJob

    def __init__(self, folder, controller, peers):
        self.folder, self.controller, self.peers=folder,controller,peers

    def check_peers(self, observed):
        if sorted((p.identity() for p in observed),key=lambda p:p['pid']) != sorted(self.peers,key=lambda p:p['pid']):
            raise RuntimeError('UNAPPROVED_MAYA_OPEN')

    def before_go(self, tree, witness):
        witness.record('p02_supervision',controller=self.controller,kill_on_last_handle=False,
                       limits_verified=True,final_handle='controller',allowed_peers=self.peers)

    def hold(self, tree, witness, error):
        try:
            save(self.folder/'launcher-hold.json',dict(reason=str(error),state='HOLD',
                 action='Keep session records. Check identified processes and request operator review.'))
            deadline=time.monotonic()+3
            while time.monotonic()<deadline:
                if not job_pids(tree.handle):
                    witness.record('job_empty_after_hold')
                    break
                time.sleep(.1)
        finally:
            tree.release_handle()
            witness.record('p02_handle_released',forced_cleanup=False,held=True)
