"""Immutable editions for operator-created isolated Maya profiles."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import uuid

from ..p031.reconciliation import canonical
from ..p036.stage import prepare, file_sha
from ..p037.journal import RecoverableJournal
from . import VERSION
from .contract import require

READ_VERSION = '0.9.0'
PINS = {'mesh_scout_maya.py':'ed72e99689ea26001910e7379ca3d21ce9d1db3b81cfd82e5674c68eb6821187',
        'server.py':'961565229289a2a278ae3044e67bce15b5e40c3f9cfa471f1d1710f8d918fcfc'}
BRIDGE = {'mesh_scout_maya.py':'e151c3a76b83e3fc14a85deded3e0912148639b0e1646d72dc2a9bf0b3ff240c',
          'mesh_scout_receiver.py':'9af1b72303ab24109cd1cf789b897e766aaca4eafe83ec4124fabee8a967e479',
          'mesh_scout_recovery.py':'14623a725cca01ecced315fd15b2cf2875f10b8a11c20a101457db1a904e61ca'}


def plain(path):
    path = Path(path).absolute()
    for part in (path, *path.parents):
        if part.exists() or part.is_symlink():
            info = part.lstat()
            require(not part.is_symlink() and not (getattr(info,'st_file_attributes',0) &
                    stat.FILE_ATTRIBUTE_REPARSE_POINT), 'LINK_DENIED')
    return path


def save_new(path, data):
    with path.open('xb') as fp:
        fp.write(canonical(data))
        fp.flush()
        os.fsync(fp.fileno())


def initialize(profile):
    profile = plain(profile)
    require(profile.name == 'profile' and not profile.exists() and profile.parent.is_dir(), 'FRESH_PROFILE_REQUIRED')
    forbidden = [Path.home()/'Documents'/'maya']
    if os.getenv('MAYA_APP_DIR'):
        forbidden.append(Path(os.environ['MAYA_APP_DIR']))
    require(all(not profile.is_relative_to(p.resolve()) for p in forbidden), 'WORKING_PROFILE_DENIED')
    profile.mkdir()
    root = profile/'forge-v1'
    root.mkdir()
    (root/'releases').mkdir()
    (root/'history').mkdir()
    save_new(root/'identity.json', dict(scope='ISOLATED_FIXTURE_ONLY', path=str(profile), id=str(uuid.uuid4())))
    save_new(root/'active.json', dict(version=None, manifest=None))
    return root


def root_for(profile):
    profile = plain(profile)
    root = plain(profile/'forge-v1')
    marker = json.loads(plain(root/'identity.json').read_bytes())
    require(marker.get('scope') == 'ISOLATED_FIXTURE_ONLY' and marker.get('path') == str(profile)
            and profile.name == 'profile', 'PROFILE_IDENTITY')
    return root


@contextmanager
def exclusive(profile):
    root = root_for(profile)
    journal = RecoverableJournal(plain(root/'lifecycle'))
    try:
        yield root
    finally:
        journal.close()


def file_map(folder):
    # Autodesk's embedded Python 3.11 silently omits long unprefixed names
    # during rglob on Windows. Enumerate and hash those files using Win32's
    # extended path form; manifest keys stay relative and unchanged.
    folder=plain(folder)
    if os.name=='nt' and not str(folder).startswith('\\\\?\\'):
        name=str(folder)
        folder=Path('\\\\?\\UNC\\'+name[2:] if name.startswith('\\\\') else '\\\\?\\'+name)
    files = {}
    for path in folder.rglob('*'):
        plain(path)
        if path.is_file() and path != folder/'manifest.json':
            files[path.relative_to(folder).as_posix()] = file_sha(path)
    return files


def verify(root, pointer):
    require(set(pointer) == {'version','manifest'}, 'POINTER_SCHEMA')
    version = pointer['version']
    if version is None:
        require(pointer['manifest'] is None, 'POINTER_SCHEMA')
        return None
    require(version in (READ_VERSION, VERSION), 'EDITION')
    release = plain(root/'releases'/version)
    manifest = plain(release/'manifest.json')
    require(file_sha(manifest) == pointer['manifest'], 'MANIFEST_DRIFT')
    info = json.loads(manifest.read_bytes())
    require(info['version'] == version and file_map(release) == info['files'], 'PAYLOAD_DRIFT')
    return release


def switch(root, previous, target):
    verify(root, previous)
    verify(root, target)
    receipt = str(uuid.uuid4())
    save_new(plain(root/'history'/receipt), dict(before=previous, after=target))
    pending = plain(root/(receipt+'.pending'))
    save_new(pending, target)
    os.replace(pending, plain(root/'active.json'))
    return dict(history=receipt, previous=previous, active=target)


def install(profile, bridge_source, p04_source, version=VERSION):
    require(version in (READ_VERSION, VERSION), 'EDITION')
    with exclusive(profile) as root:
        previous = json.loads(plain(root/'active.json').read_bytes())
        verify(root, previous)
        if previous['version'] == version:
            return dict(active=previous, already_active=True)
        releases = plain(root/'releases')
        release = plain(releases/version)
        previous_targets = [json.loads(plain(p).read_bytes())['after'] for p in plain(root/'history').iterdir()]
        if release.exists():
            recorded = [p for p in previous_targets if p['version']==version]
            if recorded:
                verify(root,recorded[-1])
            else:
                # The process died after renaming a complete edition and before activation.
                release.rename(plain(releases/('unactivated-'+str(uuid.uuid4()))))
        if not release.exists():
            candidate = plain(releases/('staging-'+str(uuid.uuid4())))
            candidate.mkdir()
            bridge = candidate/'bridge-copy'
            bridge.mkdir()
            for name, pin in BRIDGE.items():
                source = Path(bridge_source)/name
                require(file_sha(source) == pin, 'BRIDGE_INCOMPATIBLE')
                shutil.copyfile(source, bridge/name)
            pins = prepare(Path(p04_source),candidate)
            if version == VERSION:
                for name, folder in (('mesh_scout_maya.py',bridge), ('server.py',candidate/'p04-copy')):
                    patch = Path(__file__).with_name('patches')/(name+'.patch')
                    subprocess.run(['git','-c','core.longpaths=true','-c','core.autocrlf=false','apply','--recount','--whitespace=nowarn',
                                    str(patch.resolve())], cwd=folder, check=True, capture_output=True)
                    require(file_sha(folder/name) == PINS[name], 'HOST_INCOMPATIBLE')
                    pins[name]['v1'] = PINS[name]
                # Copy the pinned package closure. No startup scripts, plugin loading or user prefs.
                pkg = Path(__file__).resolve().parents[2]
                runtime = candidate/'scripts'/'maya_toolkit'
                runtime.mkdir(parents=True)
                for name in ('__init__.py', 'asset_paths.py'):
                    shutil.copyfile(pkg/name,runtime/name)
                shutil.copytree(pkg/'code_mode',runtime/'code_mode',
                                ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
            save_new(candidate/'manifest.json', dict(version=version, api=20260300, pins=pins, files=file_map(candidate)))
            candidate.rename(release)
        target = dict(version=version, manifest=file_sha(plain(release/'manifest.json')))
        return switch(root, previous, target)


def rollback(profile, receipt):
    require(type(receipt) is str and str(uuid.UUID(receipt)) == receipt, 'HISTORY_ID')
    with exclusive(profile) as root:
        current = json.loads(plain(root/'active.json').read_bytes())
        record = json.loads(plain(root/'history'/receipt).read_bytes())
        require(current == record['after'], 'ROLLBACK_BASE_MISMATCH')
        return switch(root, current, record['before'])
