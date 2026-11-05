"""Build an internal QA bundle from the two nominated local Git revisions."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile


def git(repo, *args):
    return subprocess.check_output(['git', '-c', 'safe.directory='+repo.as_posix(), '-C', str(repo), *args])


def tracked(repo, include):
    head = git(repo, 'rev-parse', 'HEAD').decode().strip()
    paths = git(repo, 'ls-tree', '-r', '--name-only', head).decode().splitlines()
    selected = [path for path in paths if include(path)]
    data = git(repo, 'archive', '--format=zip', head, '--', *selected)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = {name: archive.read(name) for name in selected}
    return head, files


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2).encode()


def build(scout, destination):
    toolkit = Path(__file__).resolve().parents[1]
    scout = scout.resolve()
    helpers = {'portable_clean_pilot','portable_pilot_read','mesh_scout_pilot','preserve_asset_pilot',
               'preserve_arnold_acceptance','forge_repair_readback','forge_multi_pbr'}
    def include(name):
        path = Path(name)
        return (name.startswith(('scripts/maya_toolkit/', 'docs/architecture/forge/'))
                or name.startswith('tests/test_forge_')
                or (path.parent.as_posix()=='tests' and path.stem in helpers)
                or name in ('contracts/agent_issue.schema.json','contracts/visual_issue.schema.json',
                            'tests/evidence/forge_rc01.json','tests/evidence/forge_materials_worker.json'))
    toolkit_head, toolkit_files = tracked(toolkit,include)
    scout_head, scout_files = tracked(scout,lambda n: (n.startswith('p09/payload/maya/') and n.endswith('.py'))
                                    or n=='p09/tests/forge_parts_fixture.py')
    entries = {'maya-toolkit/'+k:v for k,v in toolkit_files.items()}
    entries.update({'mesh-scout/'+k:v for k,v in scout_files.items()})
    for key in ('forge-host.example.json','RC01_INSTALL.md'):
        entries[key] = toolkit_files['docs/architecture/forge/'+key]
    entries['Source_Revisions.json'] = encode({'mesh-scout':scout_head,'maya-toolkit':toolkit_head})
    # Run only the committed, reviewed example generator in the operator's Mesh Scout build.
    with tempfile.TemporaryDirectory() as directory:
        import sys
        scratch = Path(directory)
        generator = scratch/'fixture.py'
        generator.write_bytes(scout_files['p09/tests/forge_parts_fixture.py'])
        examples = scratch/'examples'
        examples.mkdir()
        subprocess.run([sys.executable,'-I',str(generator),str(examples/'ForgeBrackets.glb'),'--solid'],check=True)
        subprocess.run([sys.executable,'-I',str(generator),str(examples/'ExternalBrackets'),'--external'],check=True)
        for member in examples.rglob('*'):
            if member.is_file():
                entries['examples/'+member.relative_to(examples).as_posix()] = member.read_bytes()
    pins = {name:hashlib.sha256(data).hexdigest() for name,data in entries.items()}
    entries['RC01_Manifest.json'] = encode({'schema':'forge-internal-rc/1','files':pins})
    # Fixed timestamps allow a second build of the two revisions to be compared directly.
    with zipfile.ZipFile(destination,'x') as out:
        for name,data in sorted(entries.items()):
            out.writestr(zipfile.ZipInfo(name),data,compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(destination) as verify:
        if verify.testzip() or set(verify.namelist()) != set(entries):
            raise ValueError('Invalid internal archive')
        for key, expected in pins.items():
            if hashlib.sha256(verify.read(key)).hexdigest()!=expected:
                raise ValueError('RC member changed: '+key)
    return hashlib.sha256(destination.read_bytes()).hexdigest()


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mesh-scout',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args = parser.parse_args()
    print(build(args.mesh_scout,args.output))
