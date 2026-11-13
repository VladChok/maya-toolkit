"""Static discovery only. Never imports installed code, config secrets or live Maya."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys

P04_FILES = ('adapter.py', 'server.py', 'runner.py', 'worker.py', 'summary.py', 'pins.py',
             'process_tree.py', 'operator_host/config.py', 'operator_host/bootstrap.py')
MAYA_FILES = ('mesh_scout_maya.py', 'mesh_scout_receiver.py', 'mesh_scout_recovery.py',
              'mesh_scout_forge_p04.py', 'userSetup.py')


def inventory(p04, maya, app):
    paths = [(f'p04/{n}', p04/n) for n in P04_FILES] + [(f'maya/{n}', maya/n) for n in MAYA_FILES]
    paths += [('extension/manifest.json', app/'extension/manifest.json'),
              ('rc02/Source_Revisions.json', p04.parent/'rc02/Source_Revisions.json'),
              ('rc02/host.py', p04.parent/'rc02/maya-toolkit/scripts/maya_toolkit/forge/host.py')]
    result = {}
    for label, path in paths:
        raw = path.read_bytes()
        record = dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), size=len(raw))
        if path.suffix == '.py':
            tree = ast.parse(raw)
            record['symbols'] = {node.name: node.lineno for node in ast.walk(tree)
                                 if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
        result[label] = record
    revisions = json.loads((p04.parent/'rc02/Source_Revisions.json').read_text())
    cfg = json.loads((p04.parent/'operator.json').read_text())
    # Explicit allowlist: no token, pairing bytes, credentials or live config import.
    settings = {k: cfg[k] for k in ('schema', 'mode', 'receiver_cohort', 'mayapy', 'mayapy_sha256',
                                   'maya_exe', 'maya_exe_sha256')}
    for executable in ('mayapy', 'maya_exe'):
        settings[executable+'_actual_sha256'] = hashlib.sha256(Path(cfg[executable]).read_bytes()).hexdigest()
    return dict(schema='forge-p031-static-discovery/1', production='HOLD', installed_files=result,
                settings=settings, rc02_source_revisions=revisions['sources'],
                extension_version=json.loads((app/'extension/manifest.json').read_text())['version'],
                python=dict(version=sys.version, executable=sys.executable),
                live_requests=0, working_scene_operations=0, installed_changes=0,
                limitations=['On-disk source identity only; loaded working-process identity not queried',
                             'No pairing file opened; no unclassified ports probed'])


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--p04-root', required=True, type=Path)
    p.add_argument('--maya-scripts', required=True, type=Path)
    p.add_argument('--app-root', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    value = inventory(a.p04_root, a.maya_scripts, a.app_root)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(value, indent=2)+'\n', encoding='utf8')
    print(json.dumps(dict(status='PASS', source_files=len(value['installed_files']),
                          extension_version=value['extension_version'], live_requests=0)))


if __name__ == '__main__': main()
