"""Read only minidump exception and module metadata for an explicitly selected owned Maya crash."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PureWindowsPath
import struct


def extract(path, launch):
    receipt=json.loads(launch.read_bytes())
    if path.name.casefold()!=f"maya.exe.{receipt['owned_pid']}.dmp" or receipt['returncode']!=0xc0000409:
        raise ValueError('OWNED_CRASH_REQUIRED')
    limit=path.stat().st_size
    with path.open('rb') as fp:
        def read(offset,size):
            if not (0<=offset<=limit and 0<=size<=1024*1024 and offset+size<=limit):
                raise ValueError('STREAM_RANGE')
            fp.seek(offset)
            return fp.read(size)
        head=read(0,32)
        magic,_,count,rva,_,stamp=struct.unpack_from('<4sIIIII',head)
        if magic!=b'MDMP' or not 1<=count<=256:
            raise ValueError('MINIDUMP_HEADER')
        streams={kind:(length,offset) for kind,length,offset in struct.iter_unpack('<III',read(rva,12*count))}
        length,offset=streams[6]
        record=read(offset, min(168,length))
        thread_id,_,code=struct.unpack_from('<III',record)
        address,parameters=struct.unpack_from('<QI',record,24)
        if code!=receipt['returncode'] or not 1<=parameters<=15:
            raise ValueError('EXCEPTION_CODE')
        fastfail=struct.unpack_from('<Q',record,40)[0]
        length,offset=streams[4]
        total=struct.unpack('<I',read(offset,4))[0]
        if 4+108*total>length or total>10000:
            raise ValueError('MODULE_LIST')
        for index in range(total):
            module=read(offset+4+index*108,108)
            base,size=struct.unpack_from('<QI',module)
            if base<=address<base+size:
                name_offset=struct.unpack_from('<I',module,20)[0]
                n=struct.unpack('<I',read(name_offset,4))[0]
                name=PureWindowsPath(read(name_offset+4,n).decode('utf-16le')).name
                major,minor=struct.unpack_from('<II',module,32)
                break
        else:
            raise ValueError('EXCEPTION_ADDRESS_MODULE')
        fp.seek(0)
        raw_hash=hashlib.file_digest(fp,'sha256').hexdigest()
    return dict(pid=receipt['owned_pid'],thread_id=thread_id,code=hex(code),first_parameter=fastfail,
                fault_module=name,module_version='.'.join(map(str,(major>>16,major&65535,minor>>16,minor&65535))),
                module_offset=hex(address-base),dump_sha256=raw_hash,bytes=limit,
                timestamp_utc=datetime.fromtimestamp(stamp,timezone.utc).isoformat())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dump',type=Path)
    parser.add_argument('launch',type=Path)
    args=parser.parse_args()
    print(json.dumps(extract(args.dump,args.launch),indent=2))
