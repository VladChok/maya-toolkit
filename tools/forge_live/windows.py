"""Query-only process identity and OS socket ownership. No process control handles."""
import ctypes as ct
from ctypes import wintypes as w
import hashlib
import os
import socket
import struct


def process_identity(pid):
    k=ct.WinDLL('kernel32',use_last_error=True)
    k.OpenProcess.restype=w.HANDLE
    k.CloseHandle.argtypes=[w.HANDLE]
    handle=k.OpenProcess(0x1000,False,pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:raise OSError('PROCESS_IDENTITY')
    try:
        h=w.HANDLE(handle)
        times=[w.FILETIME() for _ in range(4)]
        path=ct.create_unicode_buffer(32768)
        length=w.DWORD(len(path))
        if not k.GetProcessTimes(h,*(ct.byref(t) for t in times)) or not k.QueryFullProcessImageNameW(h,0,path,ct.byref(length)):
            raise OSError('PROCESS_IDENTITY')
        if times[1].dwLowDateTime or times[1].dwHighDateTime:raise OSError('PROCESS_EXITED')
        return dict(pid=pid,created=(times[0].dwHighDateTime<<32)|times[0].dwLowDateTime,
                    image=image_id(path.value))
    finally:k.CloseHandle(handle)


def image_id(path):
    return hashlib.sha256(os.path.normcase(os.path.abspath(path)).encode('utf-8')).hexdigest()


def process_ended(target):
    """Positive Windows proof. Denied queries and missing sockets are inconclusive."""
    kernel=ct.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD]
    kernel.OpenProcess.restype=w.HANDLE
    kernel.CloseHandle.argtypes=[w.HANDLE]
    handle=kernel.OpenProcess(0x1000,False,target['pid'])
    if not handle:
        return ct.get_last_error()==87 and target['pid']>0
    try:
        times=[w.FILETIME() for _ in range(4)]
        if not kernel.GetProcessTimes(w.HANDLE(handle),*(ct.byref(t) for t in times)):
            return False
        birth=(times[0].dwHighDateTime<<32)|times[0].dwLowDateTime
        return birth!=target['created'] or bool(times[1].dwHighDateTime or times[1].dwLowDateTime)
    finally:kernel.CloseHandle(handle)


def owns_socket(target, port, peer_port=0):
    """Check a listener before connecting and its accepted socket before sending credentials."""
    if process_identity(target['pid'])!={k:target[k] for k in ('pid','created','image')}:
        return False
    size=w.DWORD()
    table=ct.windll.iphlpapi.GetExtendedTcpTable
    for _ in range(4):
        buf=ct.create_string_buffer(size.value) if size.value else None
        error=table(buf,ct.byref(size),False,socket.AF_INET,5,0)
        if error==122:continue
        if error:raise OSError('TCP_OWNER_TABLE')
        n=struct.unpack_from('<I',buf)[0]
        loop=struct.unpack('<I',socket.inet_aton('127.0.0.1'))[0]
        for state,local,lp,remote,rp,pid in struct.iter_unpack('<6I',buf.raw[4:4+n*24]):
            if (local,socket.ntohs(lp),pid)!=(loop,port,target['pid']):continue
            if peer_port and (state,remote,socket.ntohs(rp))==(5,loop,peer_port):return True
            if not peer_port and state==2:return True
        return False
    raise OSError('TCP_OWNER_UNAVAILABLE')
