"""Verify approved Code Mode payload and preservation of the integration base.

No Maya imports, network, dependency installation or changes to original files.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT/'docs/architecture/forge/code-mode-integration/evidence'


def digest(raw, normalize=False):
    if normalize:
        raw = raw.replace(b'\r\n', b'\n')
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def check():
    manifest = json.loads((EVIDENCE/'IMPORT.json').read_text(encoding='utf8'))
    for name, item in manifest['imported'].items():
        path = ROOT/name
        assert '..' not in Path(name).parts and not Path(name).is_absolute(), name
        assert digest(path.read_bytes(), item['normalize_lf']) == item['content_sha256'], name
    base = json.loads((EVIDENCE/'BASE.json').read_text(encoding='utf8'))
    for name, item in base['protected_files'].items():
        assert digest((ROOT/name).read_bytes(), item['normalize_lf']) == item['content_sha256'], name
    registry = json.loads((ROOT/'contracts/maya_knowledge_index.json').read_text(encoding='utf8'))
    original = registry['entries'][:base['registry_entry_count']]
    assert digest(canonical(original)) == base['registry_entries_sha256'], 'Original registry entries changed'
    metadata = {k:v for k,v in registry.items() if k != 'entries'}
    assert digest(canonical(metadata)) == base['registry_metadata_sha256'], 'Registry metadata changed'
    readme=(ROOT/'README.md').read_bytes().replace(b'\r\n',b'\n')
    # Current main added CLEAR inside the historical prefix. Pin the complete
    # reconciliation with #42, then independently reconstruct the original prefix.
    assert digest(readme)=='36d14bf6014dc5b38d8f14d546eebd540c5afb9148042fdbbe63460c3fe9e9eb', 'Integrated README changed'
    clear=(b'## External Maya integrations\n[Accepted CLEAR Clean Groups P04 and ToolVault ownership]'
           b'(docs/integrations/clear-clean-groups.md).\n\n\n')
    assert readme.count(clear)==1
    previous=readme.replace(clear,b'',1)
    assert digest(previous[:base['readme_prefix_bytes']])==base['readme_prefix_sha256'], 'Historical README changed'
    added = registry['entries'][base['registry_entry_count']:]
    assert len(added) == 1 and added[0]['id'] == 'MAYA-029', 'Unexpected registry delta'
    assert added[0]['verified'] == 0 and not added[0]['maya_verified']
    for field in ('source_path', 'card_path', 'skill_path', 'integration_evidence'):
        assert (ROOT/added[0][field]).exists(), field
    print(json.dumps(dict(status='PASS', imported_files=len(manifest['imported']),
                          protected_base_files=len(base['protected_files']),
                          original_registry_entries=len(original), added_registry_entries=1,
                          source=manifest['source_candidate'], production='HOLD')))


if __name__ == '__main__':
    check()
