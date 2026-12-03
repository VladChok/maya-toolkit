"""Private stdio profile. Only one bounded V1 tool is advertised."""
import json
from pathlib import Path
import sys

root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/'tools'),str(root/'scripts')]
from forge_live.client import Reader
from maya_toolkit.code_mode.v1.mcp import messages, tool, UID


if __name__=='__main__':
    definition=tool('inspect','Read the selected test Maya selection count, once per request.',
                    dict(request_id=UID,section={'const':'summary'},offset={'type':'integer','const':0},limit={'type':'integer','const':1}))
    messages(Reader(json.loads(Path(sys.argv[1]).read_bytes())),None,definitions={'forge_inspect':definition})
