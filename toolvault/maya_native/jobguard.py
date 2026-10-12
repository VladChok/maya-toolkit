"""Owned processes. Windows children enter a kill-on-close Job during creation.

JOB_LIST removes even the suspended spawn-to-assignment crash window. Only the
three child pipe handles are inherited; the Job handle is never inheritable.
Unsupported platforms do not pretend to provide Windows Job guarantees.
"""
from __future__ import annotations
import ctypes
import os
import subprocess
from ctypes import wintypes as w


class JobGuard:
    supported = os.name == "nt"

    def __init__(self):
        self.handle = None
        if self.supported:
            self.api = _api()
            self.handle = self.api.CreateJobObjectW(None, None)
            if not self.handle:
                raise ctypes.WinError(ctypes.get_last_error())
            info = _ExtendedLimit()
            info.BasicLimitInformation.LimitFlags = 0x2000  # KILL_ON_JOB_CLOSE
            try:
                _check(self.api.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info)))
            except BaseException:
                self.close()
                raise

    def contains(self, process):
        if not self.supported:
            return False
        result = w.BOOL()
        _check(self.api.IsProcessInJob(process.handle, self.handle, ctypes.byref(result)))
        return bool(result.value)

    def close(self):
        if self.handle:
            _check(self.api.CloseHandle(self.handle))
            self.handle = None


def spawn_owned(argv, *, cwd, env, guard, before_resume=None):
    if os.name != "nt":
        return subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                bufsize=0, start_new_session=True)
    return WindowsChild(argv, cwd, env, guard, before_resume=before_resume)


def _check(value):
    if not value:
        raise ctypes.WinError(ctypes.get_last_error())
    return value


class _BasicLimit(ctypes.Structure):
    _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong),
                ("PerJobUserTimeLimit", ctypes.c_longlong), ("LimitFlags", w.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t), ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", w.DWORD), ("Affinity", ctypes.c_size_t),
                ("PriorityClass", w.DWORD), ("SchedulingClass", w.DWORD)]


class _IOCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in
                ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                 "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class _ExtendedLimit(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _BasicLimit), ("IoInfo", _IOCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


class _Startup(ctypes.Structure):
    _fields_ = [("cb", w.DWORD), ("lpReserved", w.LPWSTR), ("lpDesktop", w.LPWSTR),
                ("lpTitle", w.LPWSTR), ("dwX", w.DWORD), ("dwY", w.DWORD),
                ("dwXSize", w.DWORD), ("dwYSize", w.DWORD), ("dwXCountChars", w.DWORD),
                ("dwYCountChars", w.DWORD), ("dwFillAttribute", w.DWORD), ("dwFlags", w.DWORD),
                ("wShowWindow", w.WORD), ("cbReserved2", w.WORD), ("lpReserved2", ctypes.c_void_p),
                ("hStdInput", w.HANDLE), ("hStdOutput", w.HANDLE), ("hStdError", w.HANDLE)]


class _StartupEx(ctypes.Structure):
    _fields_ = [("StartupInfo", _Startup), ("lpAttributeList", ctypes.c_void_p)]


class _ProcessInfo(ctypes.Structure):
    _fields_ = [("hProcess", w.HANDLE), ("hThread", w.HANDLE), ("dwProcessId", w.DWORD), ("dwThreadId", w.DWORD)]


def _api():
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    signatures = {
        "CreateJobObjectW": ([ctypes.c_void_p, w.LPCWSTR], w.HANDLE),
        "SetInformationJobObject": ([w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD], w.BOOL),
        "IsProcessInJob": ([w.HANDLE, w.HANDLE, ctypes.POINTER(w.BOOL)], w.BOOL),
        "CloseHandle": ([w.HANDLE], w.BOOL),
        "InitializeProcThreadAttributeList": ([ctypes.c_void_p, w.DWORD, w.DWORD, ctypes.POINTER(ctypes.c_size_t)], w.BOOL),
        "UpdateProcThreadAttribute": ([ctypes.c_void_p, w.DWORD, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p], w.BOOL),
        "DeleteProcThreadAttributeList": ([ctypes.c_void_p], None),
        "CreateProcessW": ([w.LPCWSTR, w.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, w.BOOL,
                            w.DWORD, ctypes.c_void_p, w.LPCWSTR, ctypes.POINTER(_StartupEx), ctypes.POINTER(_ProcessInfo)], w.BOOL),
        "ResumeThread": ([w.HANDLE], w.DWORD),
        "GetExitCodeProcess": ([w.HANDLE, ctypes.POINTER(w.DWORD)], w.BOOL),
        "WaitForSingleObject": ([w.HANDLE, w.DWORD], w.DWORD),
        "TerminateProcess": ([w.HANDLE, w.UINT], w.BOOL),
    }
    for name, (args, result) in signatures.items():
        function = getattr(api, name)
        function.argtypes, function.restype = args, result
    return api


class WindowsChild:
    """Minimal Popen contract; ownership is established before Python can execute."""
    def __init__(self, argv, cwd, env, guard, *, before_resume=None):
        import msvcrt
        self.api = guard.api
        self.handle = None
        self.pid = None
        self.stdin = self.stdout = self.stderr = None
        self.returncode = None
        self.suspended = True
        fds, streams = [], []
        attributes = None
        info = _ProcessInfo()
        try:
            # os.pipe fds start non-inheritable. Enable ONLY child ends temporarily.
            in_r, in_w = os.pipe(); fds.extend((in_r, in_w))
            out_r, out_w = os.pipe(); fds.extend((out_r, out_w))
            err_r, err_w = os.pipe(); fds.extend((err_r, err_w))
            child_fds = (in_r, out_w, err_w)
            for fd in child_fds:
                os.set_inheritable(fd, True)
            handles = (w.HANDLE * 3)(*(msvcrt.get_osfhandle(fd) for fd in child_fds))
            jobs = (w.HANDLE * 1)(guard.handle)
            size = ctypes.c_size_t()
            self.api.InitializeProcThreadAttributeList(None, 2, 0, ctypes.byref(size))
            if not size.value:
                raise ctypes.WinError(ctypes.get_last_error())
            storage = ctypes.create_string_buffer(size.value)
            _check(self.api.InitializeProcThreadAttributeList(storage, 2, 0, ctypes.byref(size)))
            attributes = storage
            _check(self.api.UpdateProcThreadAttribute(attributes, 0, 0x20002, handles, ctypes.sizeof(handles), None, None))
            _check(self.api.UpdateProcThreadAttribute(attributes, 0, 0x2000D, jobs, ctypes.sizeof(jobs), None, None))
            startup = _StartupEx()
            startup.StartupInfo.cb = ctypes.sizeof(startup)
            startup.StartupInfo.dwFlags = 0x100 | 1  # standard handles, hidden window
            startup.StartupInfo.wShowWindow = 0
            startup.StartupInfo.hStdInput, startup.StartupInfo.hStdOutput, startup.StartupInfo.hStdError = handles
            startup.lpAttributeList = ctypes.cast(attributes, ctypes.c_void_p)
            command = ctypes.create_unicode_buffer(subprocess.list2cmdline([str(a) for a in argv]))
            environment = ctypes.create_unicode_buffer("\0".join(f"{k}={v}" for k, v in sorted(env.items(), key=lambda item: item[0].upper())) + "\0\0")
            # SUSPENDED | NO_WINDOW | UNICODE_ENVIRONMENT | EXTENDED_STARTUPINFO
            _check(self.api.CreateProcessW(str(argv[0]), command, None, None, True,
                                          0x4 | 0x08000000 | 0x400 | 0x80000,
                                          environment, str(cwd), ctypes.byref(startup), ctypes.byref(info)))
            self.handle, self.pid = info.hProcess, info.dwProcessId
            if not guard.contains(self):
                raise OSError("child not assigned to Job")
            for fd in child_fds:
                os.close(fd); fds.remove(fd)
            self.stdin = os.fdopen(in_w, "wb", buffering=0); fds.remove(in_w); streams.append(self.stdin)
            self.stdout = os.fdopen(out_r, "rb", buffering=0); fds.remove(out_r); streams.append(self.stdout)
            self.stderr = os.fdopen(err_r, "rb", buffering=0); fds.remove(err_r); streams.append(self.stderr)
            if before_resume is not None:  # independent T2 observation, no runtime user hook
                before_resume(self, guard)
            if self.api.ResumeThread(info.hThread) != 1:
                raise OSError("unexpected primary thread suspension count")
            self.suspended = False
        except BaseException:
            if self.handle:
                self.kill(); self.wait(5)
                self.close_handle()
            for stream in streams:
                stream.close()
            raise
        finally:
            if info.hThread:
                self.api.CloseHandle(info.hThread)
            if attributes is not None:
                self.api.DeleteProcThreadAttributeList(attributes)
            for fd in fds:
                os.close(fd)

    def poll(self):
        if self.returncode is not None:
            return self.returncode
        result = self.api.WaitForSingleObject(self.handle, 0)
        if result == 0x102:
            return None
        if result != 0:
            raise ctypes.WinError(ctypes.get_last_error())
        code = w.DWORD()
        _check(self.api.GetExitCodeProcess(self.handle, ctypes.byref(code)))
        self.returncode = code.value
        return self.returncode

    def wait(self, timeout=None):
        if self.returncode is not None:
            return self.returncode
        result = self.api.WaitForSingleObject(self.handle, 0xffffffff if timeout is None else max(0, int(timeout * 1000)))
        if result == 0x102:
            raise subprocess.TimeoutExpired("owned child", timeout)
        if result != 0:
            raise ctypes.WinError(ctypes.get_last_error())
        return self.poll()

    def terminate(self):
        if self.poll() is None:
            _check(self.api.TerminateProcess(self.handle, 1))

    kill = terminate

    def close_handle(self):
        if self.handle:
            _check(self.api.CloseHandle(self.handle))
            self.handle = None
