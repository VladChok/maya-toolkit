"""Standard-library owned-process resource accounting for the bounded B10 diagnostic worker."""
import ctypes
import os
import signal
import subprocess
from pathlib import Path

GIB=1024**3

def available_ram():
    if os.name!='nt':
        values=dict(line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines())
        return int(values['MemAvailable'].split()[0])*1024
    class Status(ctypes.Structure):
        _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(name,ctypes.c_ulonglong) for name in ('total','available','total_page','available_page','total_virtual','available_virtual','extended')]
    value=Status();value.length=ctypes.sizeof(value)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(value)):raise OSError('GlobalMemoryStatusEx unavailable')
    return value.available


def processes():
    """Return pid -> (parent pid, RSS, creation identity); inaccessible owned data is not zero."""
    if os.name!='nt':
        rows={}
        for folder in Path('/proc').iterdir():
            if not folder.name.isdecimal():continue
            try:
                fields=(folder/'stat').read_text().rsplit(')',1)[1].split()
                rss=int(fields[21])*os.sysconf('SC_PAGE_SIZE')
                rows[int(folder.name)]=(int(fields[1]),rss,fields[19])
            except (OSError,ValueError,IndexError):continue
        return rows
    from ctypes import wintypes as w
    class Entry(ctypes.Structure):
        _fields_=[('size',w.DWORD),('usage',w.DWORD),('pid',w.DWORD),('heap',ctypes.c_size_t),('module',w.DWORD),('threads',w.DWORD),('parent',w.DWORD),('priority',w.LONG),('flags',w.DWORD),('exe',w.WCHAR*260)]
    class Memory(ctypes.Structure):
        _fields_=[('cb',w.DWORD),('faults',w.DWORD)]+[(name,ctypes.c_size_t) for name in ('peak','rss','paged_peak','paged','nonpaged_peak','nonpaged','pagefile','peak_pagefile')]
    kernel=ctypes.windll.kernel32;psapi=ctypes.windll.psapi
    kernel.CreateToolhelp32Snapshot.argtypes=[w.DWORD,w.DWORD];kernel.CreateToolhelp32Snapshot.restype=w.HANDLE
    kernel.Process32FirstW.argtypes=[w.HANDLE,ctypes.POINTER(Entry)];kernel.Process32NextW.argtypes=[w.HANDLE,ctypes.POINTER(Entry)]
    kernel.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];kernel.OpenProcess.restype=w.HANDLE
    kernel.GetProcessTimes.argtypes=[w.HANDLE,ctypes.POINTER(w.FILETIME),ctypes.POINTER(w.FILETIME),ctypes.POINTER(w.FILETIME),ctypes.POINTER(w.FILETIME)]
    kernel.CloseHandle.argtypes=[w.HANDLE]
    psapi.GetProcessMemoryInfo.argtypes=[w.HANDLE,ctypes.POINTER(Memory),w.DWORD]
    snapshot=kernel.CreateToolhelp32Snapshot(2,0)
    if snapshot==ctypes.c_void_p(-1).value:raise OSError('process snapshot unavailable')
    rows={};entry=Entry();entry.size=ctypes.sizeof(entry)
    try:
        okay=kernel.Process32FirstW(snapshot,ctypes.byref(entry))
        while okay:
            handle=kernel.OpenProcess(0x1010,False,entry.pid);rss=birth=None
            if handle:
                try:
                    memory=Memory();memory.cb=ctypes.sizeof(memory)
                    times=[w.FILETIME() for _ in range(4)]
                    if psapi.GetProcessMemoryInfo(handle,ctypes.byref(memory),memory.cb):rss=memory.rss
                    if kernel.GetProcessTimes(handle,*[ctypes.byref(t) for t in times]):birth=(times[0].dwHighDateTime<<32)|times[0].dwLowDateTime
                finally:kernel.CloseHandle(handle)
            # A process that exited during enumeration is not missing accounting.
            if handle or kernel.GetLastError()!=87:
                rows[entry.pid]=(entry.parent,rss,birth)
            okay=kernel.Process32NextW(snapshot,ctypes.byref(entry))
    finally:kernel.CloseHandle(snapshot)
    return rows


def owned(rows,root):
    selected={root};changed=True
    while changed:
        added={pid for pid,(parent,_,_) in rows.items() if parent in selected}-selected
        changed=bool(added);selected.update(added)
    return {pid:rows[pid] for pid in selected if pid in rows}


def disk_bytes(root,exclude=None):
    total=0
    for path in Path(root).rglob('*'):
        if exclude is not None and Path(exclude) in path.parents:continue
        try:
            if path.is_file() or path.is_symlink():total+=path.lstat().st_size
        except FileNotFoundError:pass
    return total


def terminate_worker(proc):
    """Only the live Popen-owned process tree/group is terminated."""
    if proc.poll() is not None:return
    if os.name=='nt':
        subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],capture_output=True,timeout=10)
    else:
        os.killpg(proc.pid,signal.SIGTERM)
    try:proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        if os.name=='nt':proc.kill()
        else:os.killpg(proc.pid,signal.SIGKILL)
        proc.wait(timeout=5)
