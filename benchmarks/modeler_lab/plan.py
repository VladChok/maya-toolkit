"""Prepare two byte-identical, independent inputs. Never execute scene data."""
import hashlib
import json
import os
from pathlib import Path
from practical_assembly import check_throne as source

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[2]/'modeler-lab-p01'
PINS = json.loads((source.HERE/'throne.json').read_bytes())
VIEWS = tuple(PINS['views'])
BUDGET = dict(seconds=900, seconds_per_turn=240, turns=4, proposals=3, corrections=2,
              model_tools=6, tokens=120000, triangles=384, payload_bytes=262144)
MODEL = dict(model='gpt-6.3-astra', effort='high', auth='chatgpt', tier='default',
             client='0.177.1', extra_credits=False, fallback=False)
TARGET = 'Forge_FlameCrest'


def require(ok, label):
    if not ok:
        raise ValueError(label)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pin(file):
    return digest(file.read_bytes())


def save(file, obj):
    with file.open('xb') as f:
        f.write(encode(obj)+b'\n')


def contract():
    return dict(task=pin(source.HERE/'MODELER-LAB.md'), references=pin(source.HERE/'throne.json'),
                model=MODEL, budget=BUDGET, views=list(VIEWS), units='cm',
                handshake_pin=pin(HERE.parent/'first_assembly/plan.json'),
                trust_guard=pin(HERE.parent/'first_assembly_hold/guard.py'),
                source_check=pin(source.HERE/'check_throne.py'),
                scene=PINS['source_sha256']['Tron_baseline.ma'], rubric=pin(HERE/'rubric.json'),
                controller={f.name:pin(f) for f in sorted(HERE.glob('*.py'))},
                mesh_backend={n:pin(HERE.parent/'modeler_mesh'/n) for n in
                              ('__init__.py','geometry.py','transaction.py','host.py','modeler_mesh_plugin.py')})


def verify(root):
    require(root.parent==LAB and root.resolve()==root and source.collect()==PINS,'SOURCE_DRIFT')
    plan=json.loads((root/'plan.json').read_bytes())
    require(plan==spec(),'PLAN_DRIFT')
    paths=[source.SOURCE/'Tron_baseline.ma']
    for arm in ('A','B'):
        p=root/arm/'Tron.ma'
        require(p.resolve()==p and p.is_file() and pin(p)==plan['common']['scene'],'COPY_DRIFT')
        require(p.stat().st_nlink==1,'SHARED_FILE')
        require(all(not os.path.samefile(p,q) for q in paths),'SHARED_FILE')
        paths.append(p)
    for name in PINS['source_sha256']:
        if name.endswith('.png'):
            p=root/'refs'/name
            require(p.resolve()==p and pin(p)==PINS['source_sha256'][name],'REFERENCE')
    return plan


def spec():
    return dict(stage='OFFLINE_ONLY_NEW_GO_REQUIRED',common=contract(),
                arms={'A':'Maya Python API 2.0','B':'FORGE mesh preview/apply'},
                separate_sessions=True, sequential=True, order=['A','B'], automatic_launch=False)


def prepare(root):
    require(root.resolve()==root and root.parent==LAB and source.collect()==PINS,'INPUT')
    root.mkdir()
    (root/'refs').mkdir()
    for name in PINS['source_sha256']:
        if name.endswith('.png'):
            with (root/'refs'/name).open('xb') as fp:
                fp.write((source.VIEWS/name).read_bytes())
    for arm in ('A','B'):
        (root/arm).mkdir()
        with (root/arm/'Tron.ma').open('xb') as fp:
            fp.write((source.SOURCE/'Tron_baseline.ma').read_bytes())
    save(root/'plan.json',spec())
    return verify(root)
