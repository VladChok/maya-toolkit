"""Prepare two protected test profiles, or explicitly open one at the owner's request."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from uuid import uuid4

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
sys.path[:0]=[str(REPO/'tools'),str(REPO/'scripts')]
from code_mode_p032b_stage import validate
from forge_installation import local_pilot, site_record, plain
from forge_pilot_setup import private_directory
from forge_live.private_copy import copied_sources


def sha(data):
    return hashlib.sha256(data).hexdigest()


def prepare(stage):
    stage=plain(stage)
    validate(stage)
    stable=local_pilot()
    record=site_record(stable)
    if not record or record['editions']['2.1.1-rc.1']['kit']!='859eefe095ca94487f8e0702e495607c48253dbef14cb15d2b3b319b3cfc0d70':
        raise ValueError('STABLE_INSTALLATION_REQUIRED')
    arena=stable.parent/('FORGE-P041-QA-'+uuid4().hex)
    private_directory(arena)
    for label in ('A','B'):
        room=arena/label
        room.mkdir()
        for name in ('profile','temp','workspace','imports'):(room/name).mkdir()
        source=Path.home()/'Documents/maya/2026/scripts'
        pins=copied_sources(source,stable.parent/'MeshScout/forge-p04/p04',room/'vendor')
        modules={Path(n).stem:pin for n,pin in pins.items()}
        for n in ('native','authority','windows','transport','witness'):
            b=(HERE/(n+'.py')).read_bytes()
            (room/'vendor'/(n+'.py')).write_bytes(b)
            modules['forge_live.'+n]=sha(b)
        reference=(REPO/'scripts/maya_toolkit/code_mode/p031/native_qa.py').read_text(encoding='utf8')
        fn=next(n for n in ast.parse(reference).body if isinstance(n,ast.FunctionDef) and n.name=='snapshot')
        b=('import json\n'+ast.get_source_segment(reference,fn)+'\n').encode()
        (room/'vendor/forge_qa_snapshot.py').write_bytes(b)
        modules['forge_qa_snapshot']=sha(b)
        loader=(HERE/'loader.py').read_bytes()
        (room/'loader.py').write_bytes(loader)
        build=sha(json.dumps(modules,sort_keys=True).encode())
        spec=dict(label=label,stage_exe=str(stage/'bin/maya.exe'),modules=modules,build=build,installation=record['id'])
        raw=json.dumps(spec,sort_keys=True).encode()
        (room/'manifest.json').write_bytes(raw)
        prefs=room/'profile/2026/prefs'
        prefs.mkdir(parents=True)
        (prefs/'userPrefs.mel').write_text('optionVar -iv "commandportOpenByDefault" 0;\n')
        (room/'legacy.private.json').write_text(json.dumps(dict(origin='chrome-extension://'+'a'*32,token=secrets.token_hex(32))))
        (room/'workspace/Test.ma').write_text('//Maya ASCII 2026 scene\nrequires maya "2026";\n'
            'currentUnit -linear centimeter -angle degree -time film;\ncreateNode transform -n "P041_Test";\n')
        py=("import hashlib,pathlib; p=pathlib.Path("+repr(str(room/'loader.py'))+"); "
            "b=p.read_bytes(); assert hashlib.sha256(b).hexdigest()=="+repr(sha(loader))+"; "
            "ns={}; exec(compile(b,str(p),'exec'),ns); ns['activate']("+repr(str(room))+","+repr(sha(raw))+")")
        code=("import maya.utils; maya.utils.executeDeferred("+repr(py)+")")
        (room/'bootstrap.mel').write_text('python('+json.dumps(code)+');\n',encoding='ascii')
        cmd='@echo off\r\n"'+sys.executable+'" -I -B "'+str(HERE/'prepare.py')+'" open "'+str(room)+'"\r\nif errorlevel 1 pause\r\n'
        (arena/('Open Maya '+label+'.cmd')).write_bytes(cmd.encode('ascii'))
        controller='@echo off\r\n"'+sys.executable+'" -I -B "'+str(HERE/'panel.py')+'" "'+str(room)+'" --selected-room\r\npause\r\n'
        (arena/('Connect Maya '+label+'.cmd')).write_bytes(controller.encode('ascii'))
    return arena


def open_room(room):
    room=plain(room)
    if room.name not in ('A','B') or not room.parent.name.startswith('FORGE-P041-QA-') or room.parent.parent!=local_pilot().parent:
        raise ValueError('PRIVATE_ROOM_REQUIRED')
    spec=json.loads((room/'manifest.json').read_bytes())
    exe=plain(spec['stage_exe'])
    stage=exe.parents[1]
    validate(stage)
    if exe!=stage/'bin/maya.exe' or (room/'opened.json').exists():raise ValueError('ROOM_ALREADY_OPENED_OR_INVALID')
    env={**os.environ,'MAYA_LOCATION':str(stage),'PYTHONHOME':str(stage/'Python'),
         'PYTHONPATH':str(stage/'Python/Lib/site-packages'),'PYTHONNOUSERSITE':'1','PYTHONDONTWRITEBYTECODE':'1',
         'MAYA_APP_DIR':str(room/'profile'),'MAYA_SKIP_USERSETUP_PY':'1','TEMP':str(room/'temp'),'TMP':str(room/'temp'),
         'PATH':str(stage/'bin')+os.pathsep+os.environ['PATH']}
    with (room/'opened.json').open('x') as receipt:
        proc=subprocess.Popen([str(exe),'-noAutoloadPlugins','-proj',str(room/'workspace'),'-file',str(room/'workspace/Test.ma'),
                               '-script',str(room/'bootstrap.mel'),'-log',str(room/'maya.log')],cwd=room/'workspace',env=env)
        json.dump(dict(pid=proc.pid),receipt)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare','open'))
    parser.add_argument('path',type=Path)
    args=parser.parse_args()
    if args.action=='prepare':print(prepare(args.path))
    else:open_room(args.path)
