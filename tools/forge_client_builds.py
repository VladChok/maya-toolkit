"""Fixed owner-QA client profiles. Hashes are checked before starting clients."""
import hashlib
import os
from pathlib import Path
import subprocess

from maya_toolkit.code_mode.p039.client import CODEX, CODEX_SHA

BASELINE = 'baseline'
CANDIDATE = 'rq-20261203'
STABILITY = 'p011-codex-0173'
OPERATOR = 'operator-codex-0177.1'
PROFILES = (BASELINE, CANDIDATE, STABILITY, OPERATOR)
OLLAMA_VERSIONS = {BASELINE: '0.40.16', CANDIDATE: '0.40.19', STABILITY: '0.40.19', OPERATOR: '0.40.19'}
COMPONENTS = ('t3', 't3_server', 'opencode', 'ollama')
BASE_HASHES = (
    '08c88508634ae5b1d77e9a9c2f65793ad9fba2d844b4b5a4382b4d14382e8cfc',
    '020e467c9be0cadd297a7295ef0deeeb02690d6a1d3cc1f6dbb45d6076a39051',
    'e06a04f8ec2cbaab32262e9af1474975228a5e8d9ae516da67ac4d1cf0bade8a',
    '4ccefcbfecc50fb6526471adabbc20869dd614e29e351120b15083cb174b0b8a',
)
CANDIDATE_HASHES = (
    '468aa3a88eff5872e68f591f649a2f0bf440c1c50ffbd30f901c24307239ca43',
    '7d1f34ec709016f6e65552755761230ffe92555daeab6adcef0b555638945366',
    '38153a142354634c82b5cfe6c00b19df15a71e6cf8c17ef5f5c1a4cc684a6917',
    '61bb47664837c91af44e6bb0a9d3237e89ae9d87ed20ecdccf53284125db74b0',
)


def account_folder(variable, csidl):
    value = os.environ.get(variable)
    if value:
        return Path(value)
    # A stdio host can omit AppData from the child environment. Ask Windows for
    # the same account's registered folder, including folder redirection.
    import ctypes
    folder = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, folder) or not folder.value:
        raise OSError('ACCOUNT_FOLDER_UNAVAILABLE_' + variable)
    return Path(folder.value)


def builds(profile):
    hashes = {BASELINE: BASE_HASHES, CANDIDATE: CANDIDATE_HASHES,
              STABILITY: CANDIDATE_HASHES, OPERATOR: CANDIDATE_HASHES}[profile]
    local = account_folder('LOCALAPPDATA', 0x001c)
    programs = local / 'Programs'
    codex_bin = local / 'OpenAI/Codex/bin'
    t3 = programs / 't3code'
    paths = (t3 / 'T3 Code (Beta).exe', t3 / 'resources/server.asar',
             account_folder('APPDATA', 0x001a) / 'npm/node_modules/@opencode/cli/bin/opencode.exe',
             programs / 'Ollama/ollama.exe')
    result = dict(zip(COMPONENTS, zip(paths, hashes, strict=True), strict=True))
    result['codex'] = {
        BASELINE: (CODEX, CODEX_SHA),
        CANDIDATE: (codex_bin / '05cc0fd428644ef6/codex.exe',
                    '2a1ec3f1dd463fd30224be4c0c67d3fe83d3d863a3d7539ccad366952436d2aa'),
        STABILITY: (codex_bin / '4e09a9cebd63f38b/codex.exe',
                    '47240fce05f01962ab3b12ee04b2cccdb225e8f9b7be1da8143da0ff7422f30e'),
        OPERATOR: (codex_bin / '0c5c13f43ecf19fd/codex.exe',
                   'c30054e1e11e6362f1f4f30ae50b0100cfc37fc5c5ff47a81ba541532fbbd8ef'),
    }[profile]
    if profile != BASELINE:
        result['claude'] = (Path.home() / '.local/bin/claude.exe',
                            '87e0cb6ae0f4775da388cd3043f4d8097ef961dcddbf55fe90bc61ffc3f57a30')
    return result


def inspect_build(path, expected):
    try:
        with path.open('rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    except FileNotFoundError:
        return dict(path=str(path), expected_sha256=expected, actual_sha256=None, status='MISSING')
    except OSError as exc:
        return dict(path=str(path), expected_sha256=expected, actual_sha256=None, status='UNREADABLE',
                    error=type(exc).__name__)
    return dict(path=str(path), expected_sha256=expected, actual_sha256=actual,
                status='MATCH' if actual == expected else 'CHANGED')


def inspect_profile(profile):
    selected = builds(profile)
    rows = {name: inspect_build(*spec) for name,spec in selected.items()}
    for name in ('t3','opencode','codex','claude'):
        if name not in rows or rows[name]['status']!='MATCH':
            continue
        args = [str(selected[name][0])]
        env = os.environ.copy()
        if name=='t3':
            if rows['t3_server']['status']!='MATCH':
                continue
            args.append(str(selected['t3_server'][0]/'apps/server/dist/bin.mjs'))
            env.update(ELECTRON_RUN_AS_NODE='1',T3CODE_DESKTOP_CLI_LAUNCHER='1')
        try:
            rows[name]['cli_version'] = subprocess.check_output([*args,'--version'],env=env,
                timeout=15,stderr=subprocess.STDOUT).decode('utf8').strip()
        except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
            rows[name].update(status='VERSION_UNAVAILABLE',error=type(exc).__name__)
    return rows
