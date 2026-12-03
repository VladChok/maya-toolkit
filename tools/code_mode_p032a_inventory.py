"""Read-only, credential-free inventory of the explicitly selected Maya installation."""
import argparse
import ctypes
from ctypes import wintypes as w
import hashlib
import json
from pathlib import Path
import re
import subprocess


def version(path):
    dll=ctypes.WinDLL('version',use_last_error=True)
    dll.GetFileVersionInfoSizeW.argtypes=[w.LPCWSTR,ctypes.POINTER(w.DWORD)]; dll.GetFileVersionInfoSizeW.restype=w.DWORD
    dll.GetFileVersionInfoW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,ctypes.c_void_p]; dll.GetFileVersionInfoW.restype=w.BOOL
    dll.VerQueryValueW.argtypes=[ctypes.c_void_p,w.LPCWSTR,ctypes.POINTER(ctypes.c_void_p),ctypes.POINTER(w.UINT)]; dll.VerQueryValueW.restype=w.BOOL
    unused=w.DWORD(); size=dll.GetFileVersionInfoSizeW(str(path),ctypes.byref(unused))
    if not size: return None
    data=ctypes.create_string_buffer(size)
    if not dll.GetFileVersionInfoW(str(path),0,size,data): return None
    pointer=ctypes.c_void_p(); length=w.UINT()
    if not dll.VerQueryValueW(data,'\\',ctypes.byref(pointer),ctypes.byref(length)): return None
    values=ctypes.cast(pointer,ctypes.POINTER(w.DWORD))
    ms,ls=values[2],values[3]
    return '.'.join(str(v) for v in (ms>>16,ms&65535,ls>>16,ls&65535))


def main():
    p=argparse.ArgumentParser(); p.add_argument('--bin',required=True,type=Path)
    p.add_argument('--previous-discovery',required=True,type=Path); p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    files={}
    licensing=Path('C:/Program Files (x86)/Common Files/Autodesk Shared/AdskLicensing/Current')
    paths=[a.bin/'maya.exe',a.bin/'mayapy.exe',a.bin/'adlmint.dll',
           licensing/'AdskLicensingService/AdskLicensingService.exe',
           licensing/'helper/AdskLicensingInstHelper.exe',
           licensing/'AdskLicensingAgent/AdskLicensingAgent.exe']
    for path in paths:
        files[path.name]=dict(present=path.is_file())
        if path.is_file(): files[path.name].update(bytes=path.stat().st_size,version=version(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    previous=json.loads(a.previous_discovery.read_text())['settings']
    service=subprocess.check_output(['sc.exe','query','AdskLicensingService'],text=True)
    result=dict(schema='forge-p032a-installation/1',maya_bin='E:/apps/Maya_2026/Maya2026/bin',files=files,
                service_running=bool(re.search(r'STATE\s*:\s*4\s+RUNNING',service)),
                licensing_package=licensing.resolve().name,
                previous_native_maya_matches=files['maya.exe']['sha256']==previous['maya_exe_actual_sha256'],
                previous_native_mayapy_matches=files['mayapy.exe']['sha256']==previous['mayapy_actual_sha256'],
                previous_on_disk_bin_matches=Path(previous['mayapy']).parent.resolve()==a.bin.resolve(),
                credentials_read=False,license_config_changes=False,production='HOLD')
    a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
