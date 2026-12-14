"""Parent-run native check of B1.1 in one disposable Maya. No Codex, model, API key or MCP client.

python -B native_check.py LABEL [--trust-plugin-path]
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from unittest.mock import patch
from uuid import uuid4

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent/'forge_b1')]
import private_control as pc
from evidence import require
import oracle as O

PIN = O.load(pc.HERE/'evidence/pins.json')['arms']['B1']['runtime']
SOURCES = ('__init__.py','client.py','forge_b11_plugin.py','host.py','native.py','native_check.py','native_hook.py',
           'scenario.py','transaction.py','ui.py')


def bootstrap(code, host, trust):
    """Point the generated disposable bootstrap at B1.1. The B1 runtime it imports stays the pinned release copy."""
    prefix, sep, tail = code.partition('; from maya_toolkit.code_mode.v1.ui')
    require(sep and tail.startswith(' import start; start('), 'BOOTSTRAP')
    prefix += '; sys.path.append('+repr(str(HERE.parent))+')'
    if trust:
        # Maya's own Trust Center list, in the disposable profile only, for this one folder.
        prefix += "; import maya.cmds; maya.cmds.optionVar(stringValueAppend=('SafeModeAllowedlistPaths',"
        prefix += repr(HERE.as_posix())+'))'
    prefix += '; from forge_b11.native_hook import install; install('+repr(str(host))+')'
    return prefix+'; from forge_b11.ui'+tail


def launch(host, trust):
    from forge_owner import check_install, run
    pc.check_source(pc.REPO, PIN)
    bridge = Path.home()/'Documents/maya/2026/scripts'
    companion = Path(os.environ['LOCALAPPDATA'])/'MeshScout/forge-p04/p04'
    check_install(pc.STAGE, bridge, companion)
    original = Path.write_text

    def inject(path, content, *args, **kwargs):
        if path == host/'bootstrap.mel':
            require(content.startswith('python(') and content.rstrip().endswith(');'), 'BOOTSTRAP')
            content = 'python('+json.dumps(bootstrap(json.loads(content.rstrip()[7:-2]), host, trust))+');\n'
        return original(path, content, *args, **kwargs)

    with patch.object(Path, 'write_text', inject):
        return run(pc.STAGE, host, bridge, 'v1-session', companion, qualification_viewport=True)


def control(out, trust):
    from maya_toolkit.code_mode.v1.b1.owner import submit
    from forge_b11.client import SessionB11
    from forge_b11 import scenario
    pc.check_source(pc.REPO, PIN)
    require(shutil.disk_usage(pc.HOME).free > 42*1024**3 and shutil.disk_usage('C:/').free > 5*1024**3, 'STORAGE')
    out.mkdir(exist_ok=False)
    host, checks, notes, error = out/'maya', {}, {}, None
    sources = {n:O.sha(HERE/n) for n in SOURCES}
    with (out/'launcher.log').open('xb') as log:
        proc = subprocess.Popen([sys.executable,'-I','-B',str(Path(__file__).resolve()),*sys.argv[1:],'--child'],
                                stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)

    def wait(path, limit):
        deadline = time.monotonic()+limit
        while not path.is_file():
            require(proc.poll() is None and time.monotonic() < deadline, 'FIXTURE_HOLD '+path.name)
            time.sleep(.08)
        return O.load(path)

    def qa(name, value=None):
        rid, folder = str(uuid4()), host/'b11-qa'
        pending = folder/(rid+'.tmp')
        pc.save(pending, dict(id=rid, name=name, value=value))
        pending.rename(folder/'request.json')
        reply = wait(folder/('reply-'+rid+'.json'), 30)
        require('error' not in reply, 'QA_CONTROL '+str(reply.get('error')))
        return reply

    marker = host/'b11-session.json'
    try:
        wait(marker, 240)
        require(submit(host,'grant-assembly')['state'] == 'DONE', 'GRANT')
        scenario.run(qa, SessionB11(host), O.primitive, checks, notes)
    except Exception as failure:
        error = type(failure).__name__+': '+str(failure)[:400]
    finally:
        # Same order as B1: revoke and stop through the owner mailbox, then wait for the owned process only.
        if proc.poll() is None:
            try:
                if marker.is_file():
                    require(submit(host,'stop')['state'] == 'DONE', 'STOP_HOLD')
            except Exception as failure:
                error = error or type(failure).__name__+': '+str(failure)[:400]
            finally:
                proc.wait(timeout=90 if marker.is_file() else 330)
    launched = O.load(host/'launch.json') if (host/'launch.json').is_file() else {}
    passed = not error and proc.returncode == 0 and launched.get('status') == 'PASS' and all(checks.values())
    result = dict(status='PASS' if passed else 'HOLD', error=error, checks=checks, notes=notes, runtime=PIN,
                  sources=sources, trusted_plugin_path=trust, launch=dict(status=launched.get('status'),
                  reason=launched.get('reason')), model_runs=0)
    pc.save(out/'result.json', result)
    print(json.dumps(result, indent=2))
    return 0 if passed else 2


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('label', help='new output folder next to the repository')
    p.add_argument('--trust-plugin-path', action='store_true',
                   help="add this folder to Maya's trusted plug-in locations in the disposable profile")
    p.add_argument('--child', action='store_true', help=argparse.SUPPRESS)
    a = p.parse_args()
    folder = pc.HOME/a.label
    require(re.fullmatch('[a-z0-9-]{1,28}', a.label) and pc.HOME.drive.upper() == 'D:'
            and folder.resolve() == folder and folder.parent == pc.HOME, 'OUTPUT')
    sys.path[:0] = [str(pc.REPO/'tools'), str(pc.REPO/'scripts')]
    for key in ('OPENAI_API_KEY','CODEX_API_KEY'):
        os.environ.pop(key, None)
    os.environ['TEMP'] = os.environ['TMP'] = str(pc.HOME/'temp')
    sys.exit(launch(folder/'maya', a.trust_plugin_path) if a.child else control(folder, a.trust_plugin_path))
