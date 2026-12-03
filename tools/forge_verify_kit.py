"""Trusted Windows entry point. Run the reviewed copy with Python -I -B and a published ZIP SHA."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import re
import sys
import types
import zipfile


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('plan','install','uninstall','restore'))
    parser.add_argument('--kit',required=True,type=Path)
    parser.add_argument('--sha256',required=True)
    parser.add_argument('--root',type=Path)
    parser.add_argument('--receipt',type=Path)
    parser.add_argument('--receipt-sha256')
    parser.add_argument('--owner-and-friday-approved',action='store_true')
    a=parser.parse_args()
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise ValueError('USE_ISOLATED_PYTHON_-I_-B')
    if not re.fullmatch('[0-9a-fA-F]{64}',a.sha256):
        raise ValueError('PUBLISHED_KIT_SHA256_REQUIRED')
    kit=a.kit.resolve(strict=True)
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    create=k.CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,
                     wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype=wintypes.HANDLE
    # Share read only: the verified archive cannot be rewritten, renamed or
    # deleted while zipimport and the installer read from it.
    h=create(str(kit),0x80000000,1,None,3,0x80,None)
    if h==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY)
    with os.fdopen(fd,'rb') as archive:
        if hashlib.file_digest(archive,'sha256').hexdigest()!=a.sha256.lower():
            raise ValueError('KIT_DIGEST_BEFORE_BOOTSTRAP')
        # Load the two installer modules from the very same open file object.
        # No second path lookup, extraction or search for installer modules.
        with zipfile.ZipFile(archive) as z:
            for name in ('forge_installation','forge_pilot_setup'):
                module=types.ModuleType(name)
                module.__file__=str(kit/(name+'.py'))
                sys.modules[name]=module
                exec(compile(z.read(name+'.py'),module.__file__,'exec'),module.__dict__)
        args=[a.action,'--kit',str(kit),'--sha256',a.receipt_sha256 if a.action=='restore' else a.sha256.lower()]
        if a.root is not None:args.extend(['--root',str(a.root)])
        if a.receipt is not None:args.extend(['--receipt',str(a.receipt)])
        if a.action=='restore' and not a.receipt_sha256:raise ValueError('BACKUP_SHA256_REQUIRED')
        if a.owner_and_friday_approved:args.append('--owner-and-friday-approved')
        sys.argv=['forge_pilot_setup',*args]
        print(json.dumps(module.main(),ensure_ascii=True))


if __name__=='__main__':
    try:main()
    except Exception as exc:
        print(json.dumps(dict(state='HOLD',reason=str(exc))))
        sys.exit(2)
