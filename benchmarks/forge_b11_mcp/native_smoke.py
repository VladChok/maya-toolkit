"""Owner-run smoke of the MCP adapter in one disposable Maya. No model, Codex, API key or retry.

python -B native_smoke.py LABEL [--stop redo|undo|foreign]          check pins and storage, start nothing
python -B native_smoke.py LABEL [--stop redo|undo|foreign] --run    start the disposable Maya once

Maya may ask whether to load forge_b11_plugin.py. Only a person may answer, for this one file and this one time. The
script never answers, never edits trusted locations and reports HOLD_PLUGIN_APPROVAL_REQUIRED if the load was refused.
"""
import argparse
import json
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from unittest.mock import patch
from uuid import uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT/'scripts'), str(ROOT/'tools'), str(HERE.parent)]
from forge_b11_mcp import MARKER, pins

pins.verify(ROOT/'scripts/maya_toolkit/code_mode')  # before the first import of the code it covers
from forge_b11 import EDITION, native_check, scenario

pc, require = native_check.pc, native_check.require
APPROVAL = 'HOLD_PLUGIN_APPROVAL_REQUIRED'
# What happens between the proven write and `stop`, then: host status, its reason, Undo steps made by `stop`.
STOPS = {'redo': (('undo','redo'), 'PASS', None, 1),
         'undo': (('undo',), 'PASS', None, 0),
         'foreign': (('seed',), 'HOLD', 'HISTORY_NOT_OWNED', 0)}


def bootstrap(code, host):
    """The generated disposable bootstrap with another host. Pins are checked by the first import."""
    prefix, sep, tail = code.partition('; from maya_toolkit.code_mode.v1.ui')
    require(sep and tail.startswith(' import start; start('), 'BOOTSTRAP')
    return (prefix+'; sys.path.append('+repr(str(HERE.parent))+'); import forge_b11_mcp.host'
            '; from forge_b11.native_hook import install; install('+repr(str(host))+'); from forge_b11_mcp.smoke_probe import attach; attach(); from forge_b11_mcp.host'+tail)


def preflight(out):
    """Read-only."""
    from forge_owner import check_install, runtime_digest
    require(not out.exists(), 'OUTPUT_EXISTS')
    require(runtime_digest(ROOT) == native_check.PIN, 'UNPINNED_RUNTIME')
    require(shutil.disk_usage(pc.HOME).free > 42*1024**3 and shutil.disk_usage('C:/').free > 5*1024**3, 'STORAGE')
    check_install(pc.STAGE, *installed())
    require(pins.verify(ROOT/'scripts/maya_toolkit/code_mode') ==
            'b902f2a794d08a4df58b906b5c6481a40428834773deb8661a697541ea559928', 'BUNDLE_DRIFT')
    plugin = HERE.parent/'forge_b11/forge_b11_plugin.py'
    require(plugin.resolve() == plugin and pins.sha(plugin) ==
            '6bc416a66461995d7a3929e9514e31b42f2a039736bb5520ad6ae21b75d82155', 'PLUGIN_DRIFT')
    print('Owner only, load once:', plugin, pins.sha(plugin), file=sys.stderr, flush=True)


def installed():
    return Path.home()/'Documents/maya/2026/scripts', Path(os.environ['LOCALAPPDATA'])/'MeshScout/forge-p04/p04'


def launch(host):
    """Child process: the existing launcher with its job limits, peer checks and deadlines."""
    from forge_owner import run
    bridge, companion = installed()
    original = Path.write_text

    def inject(path, text, *args, **kwargs):
        if path == host/'bootstrap.mel':
            require(text.startswith('python(') and text.rstrip().endswith(');'), 'BOOTSTRAP')
            text = 'python('+json.dumps(bootstrap(json.loads(text.rstrip()[7:-2]), host))+');\n'
        return original(path, text, *args, **kwargs)

    with patch.object(Path, 'write_text', inject):
        return run(pc.STAGE, host, bridge, 'v1-session', companion, qualification_viewport=True)


class Adapter:
    """The real server.py over stdio."""
    def __init__(self, host):
        self.count, self.lines = 0, queue.Queue()
        self.proc = subprocess.Popen([sys.executable,'-I','-B',str(HERE/'server.py'),str(host),'serve'],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Thread(target=lambda:[self.lines.put(line) for line in self.proc.stdout], daemon=True).start()

    def tool(self, name, **args):
        self.count += 1
        self.proc.stdin.write(json.dumps(dict(jsonrpc='2.0', id=self.count, method='tools/call',
                                              params=dict(name='forge_'+name, arguments=args))).encode()+b'\n')
        self.proc.stdin.flush()
        try:
            reply = json.loads(self.lines.get(timeout=60))
        except queue.Empty:
            raise RuntimeError('ADAPTER_TIMEOUT') from None
        value = json.loads(reply['result']['content'][0]['text'])
        require(reply['id'] == self.count and not reply['result']['isError'], 'ADAPTER '+str(value.get('error')))
        return value

    def close(self):
        self.proc.stdin.close()  # the server ends on end of input
        self.proc.wait(timeout=70)


def walk(tool, qa, stop, checks, notes):
    """One assembly, stopping at the first difference."""
    def check(name, passed, **detail):
        checks[name] = bool(passed)
        if not passed:
            notes[name] = detail
            raise scenario.Hold(name)

    def status(name, current):
        got = tool('status', request_id=rid)
        check(name, got == dict(row, scene_current=current), got=got)

    start = qa('observe')
    health = tool('health')
    check('health', health['registry_version'] == EDITION and health['held'] is False)
    preview = tool('preview', edit=scenario.PLAN, request_id=str(uuid4()))
    check('preview', preview['state'] == 'COMPLETED', reason=preview['reason'])
    rid = str(uuid4())
    row = tool('apply', preview=preview['request_id'], request_id=rid)
    check('apply', (row['state'],row['preservation'],row.get('scene_current')) == ('COMPLETED','SCOPED_DELTA',True),
          state=row['state'], reason=row['reason'])
    check('repeat_same_id', tool('apply', preview=preview['request_id'], request_id=rid) == row)
    status('status', True)
    done = qa('observe')
    notes['history'] = dict(start=start['history'], done=done['history'])
    check('one_undo_entry', done['history']['undo_depth'] == start['history']['undo_depth']+1)
    for step in STOPS[stop][0]:
        seen = qa(step)
        notes['history'][step] = seen['history']
        if step == 'undo':
            check('undo_scene', scenario.scene(seen) == scenario.scene(start))
        elif step == 'redo':
            check('redo_scene', scenario.scene(seen) == scenario.scene(done))
        else:  # one foreign edit on top, two more undone
            check('foreign_entry_on_top', seen['history']['undo_depth'] == done['history']['undo_depth']+1)
        status(step+'_status', step == 'redo')


def verdict(stop, error, ready, dialog, launched, events, checks):
    """Return (status, reason). Only the exact expected shutdown is a PASS."""
    if not ready:
        # Maya reports a refused and a failed load alike. Without the dialog it is not an approval question.
        if launched.get('reason') == 'TRANSACTION_PLUGIN' or dialog and launched.get('reason') in (None,'GUI_DEADLINE'):
            return 'HOLD', APPROVAL if dialog else 'PLUGIN_LOAD_FAILED'
        return 'HOLD', launched.get('reason') or error or 'HOST_NOT_READY'
    if error:
        return 'HOLD', error
    _, expected, reason, undone = STOPS[stop]
    if (launched.get('status'),launched.get('reason')) != (expected,reason):
        return 'HOLD', 'UNEXPECTED_SHUTDOWN '+str(launched.get('reason'))
    kept = ('child_gone','peers_preserved','peer_listeners_preserved','pins_preserved')
    if not all(launched.get(k) is True for k in kept):
        return 'HOLD', 'LAUNCHER_WITNESS'
    ends = [e.get('chunks', e.get('undone')) for e in events if e['event'] in ('verified_undo_sequence','shutdown_hold')]
    if ends != [undone] or not checks or not all(checks.values()):
        return 'HOLD', 'UNDO_COUNT'
    return 'PASS', None


def control(out, stop, child):
    from maya_toolkit.code_mode.v1.b1.owner import submit
    out.mkdir(exist_ok=False)
    host, checks, notes, error, adapter = out/'maya', {}, {}, None, None
    marker, journal = host/MARKER, host/'ui-events.jsonl'
    with (out/'launcher.log').open('xb') as log:
        proc = subprocess.Popen(child, stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)

    def dialog():
        if not journal.is_file():
            return False
        for line in journal.read_bytes().splitlines():
            try:
                event = json.loads(line)
            except ValueError:  # journal may still be appending its last line
                continue
            if event.get('event') == 'owned_dialog_shown' and event.get('title') == 'Untrusted Plugin Loading - Security Warning':
                return True
        return False

    def qa(name):
        rid, folder = str(uuid4()), host/'b11-qa'
        pending, answer = folder/(rid+'.tmp'), folder/('reply-'+rid+'.json')
        pc.save(pending, dict(id=rid, name=name, value=None))
        pending.rename(folder/'request.json')
        deadline = time.monotonic()+30
        while not answer.is_file():
            require(proc.poll() is None and time.monotonic() < deadline, 'QA_TIMEOUT '+name)
            time.sleep(.08)
        reply = json.loads(answer.read_bytes())
        require('error' not in reply, 'QA_CONTROL '+str(reply.get('error')))
        return reply

    try:
        # The launcher bounds the startup, including an unanswered dialog. This loop only waits for it.
        told, deadline = False, time.monotonic()+420
        while not marker.is_file():
            require(proc.poll() is None and time.monotonic() < deadline, 'HOST_NOT_READY')
            if not told and dialog():
                told = True
                print('WAITING: Maya asks about an untrusted plug-in. A person decides, only for forge_b11_plugin.py and '
                      'only once. Do not trust the folder.', file=sys.stderr, flush=True)
            time.sleep(.1)
        if not dialog():
            raise scenario.Hold(APPROVAL)
        from forge_b11_mcp import ADAPTER
        require(json.loads(marker.read_bytes()) == dict(adapter=ADAPTER, edition=EDITION,
                bundle=pins.verify(ROOT/'scripts/maya_toolkit/code_mode')), 'HOST_BUNDLE')
        require(submit(host,'grant-assembly')['state'] == 'DONE', 'GRANT')
        adapter = Adapter(host)
        walk(adapter.tool, qa, stop, checks, notes)
    except Exception as failure:
        error = APPROVAL if str(failure)==APPROVAL else type(failure).__name__+': '+str(failure)[:300]
    ready = marker.is_file()
    # Close in any case: end the client, revoke and stop through the owner mailbox, wait for the owned launcher only.
    try:
        if adapter:
            adapter.close()
    except Exception as failure:
        error = error or 'ADAPTER_CLOSE '+type(failure).__name__
    try:
        if proc.poll() is None and ready:
            require(submit(host,'stop')['state'] == 'DONE', 'STOP_UNCONFIRMED')
    except Exception as failure:
        error = error or type(failure).__name__+': '+str(failure)[:300]
    try:
        proc.wait(timeout=120 if ready else 60)
    except subprocess.TimeoutExpired:
        # Never kill by force here: the owner closes this disposable Maya and the launcher then ends by itself.
        error = 'LAUNCHER_STILL_RUNNING pid '+str(proc.pid)
    if (host/'codex-grant.private').exists():
        error = error or 'GRANT_FILE_LEFT'
    launched = json.loads((host/'launch.json').read_bytes()) if (host/'launch.json').is_file() else {}
    events = [json.loads(line) for line in journal.read_bytes().splitlines()] if journal.is_file() else []
    notes['queue'] = [e for e in events if e['event']=='smoke_queue']
    if ready and not error:
        from forge_b11_mcp.smoke_probe import matches
        checks['queue_witness'] = matches(notes['queue'], stop)
        if not checks['queue_witness']:
            error = 'QUEUE_WITNESS'
    status, reason = verdict(stop, error, ready, dialog(), launched, events, checks)
    result = dict(status=status, reason=reason, error=error, stop=stop, checks=checks, notes=notes, model_runs=0,
                  trusted_plugin_path=False, plugin_dialog_shown=dialog(),
                  sources={n:pins.sha(HERE/n) for n in (*pins.OWN,'native_smoke.py','smoke_probe.py')},
                  launch={k:launched.get(k) for k in ('status','reason','returncode')})
    pc.save(out/'result.json', result)
    print(json.dumps(result, indent=2))
    return 0 if status == 'PASS' else 2


def main(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('label', help='new output folder next to the repository')
    p.add_argument('--stop', choices=STOPS, default='redo', help='what precedes the final stop')
    p.add_argument('--run', action='store_true', help='start Maya. Needs the owner\'s permission for this run')
    p.add_argument('--child', action='store_true', help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    out = pc.HOME/a.label
    require(re.fullmatch('[a-z0-9-]{1,28}', a.label) and pc.HOME.drive.upper() == 'D:' and out.resolve() == out
            and out.parent == pc.HOME, 'OUTPUT')
    for key in ('OPENAI_API_KEY','CODEX_API_KEY'):
        os.environ.pop(key, None)
    os.environ['TEMP'] = os.environ['TMP'] = str(pc.HOME/'temp')
    if a.child:
        require(a.run, 'RUN_FLAG')
        return launch(out/'maya')
    try:
        preflight(out)
    except (OSError, RuntimeError, ValueError) as failure:
        print(json.dumps(dict(status='HOLD', reason='PREFLIGHT '+str(failure)[:300], started=False)))
        return 2
    if not a.run:
        print(json.dumps(dict(status='READY', started=False, stop=a.stop, next='owner permission, then --run')))
        return 0
    return control(out, a.stop, [sys.executable,'-I','-B',str(Path(__file__).resolve()),*argv,'--child'])


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
