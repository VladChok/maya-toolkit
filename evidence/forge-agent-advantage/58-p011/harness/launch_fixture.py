"""Reuse FORGE's job-controlled QA launcher without editing the installed release."""
import json
import os
from pathlib import Path
import sys

release, stage, output, arm = sys.argv[1:]
release, stage, output = map(Path, (release, stage, output))
assert output.is_relative_to(Path(__file__).resolve().parent / "runs")
sys.path[:0] = [str(release/"tools"), str(release/"scripts")]
from forge_owner import check_install, check_runtime, run

check_runtime(release)
bridge=Path.home()/"Documents/maya/2026/scripts"
companion=Path(os.environ["LOCALAPPDATA"])/"MeshScout/forge-p04/p04"
check_install(stage,bridge,companion)
original=Path.write_text
hook=str(Path(__file__).resolve().with_name("native_hook.py"))

def inject(path, content, *args, **kwargs):
    if path == output/"bootstrap.mel":
        assert content.startswith("python(") and content.rstrip().endswith(");")
        stock=json.loads(content.rstrip()[7:-2])
        before, sep, tail=stock.partition("; from maya_toolkit.code_mode.v1.ui")
        assert sep and tail.startswith(" import start; start(")
        stock=before+"; import runpy; runpy.run_path("+repr(hook)+")['install']("+repr(str(output))+","+repr(arm)+")"+sep+tail
        content="python("+json.dumps(stock)+");\n"
    return original(path, content, *args, **kwargs)

Path.write_text=inject
try:
    sys.exit(run(stage,output,bridge,"v1-session",companion,qualification_viewport=True))
finally:
    Path.write_text=original
