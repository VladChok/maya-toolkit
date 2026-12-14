"""B1 MCP entry point. Same tool names and message loop as B0, with a separately versioned catalog."""
import copy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from maya_toolkit.code_mode.v1 import mcp as b0
from maya_toolkit.code_mode.v1.b1 import EDITION
from maya_toolkit.code_mode.v1.b1.client import PlansB1, SessionB1
from maya_toolkit.code_mode.v1.b1.contract import ASSEMBLY, ASSEMBLY_GRANT, MAX_ITEMS


def assembly_schema():
    primitive = b0.edit_schema('primitive.create')['properties']
    xyz = b0.edit_schema('transform.set')['properties']['xyz']
    item = b0.obj(dict(shape=primitive['shape'],name=primitive['name'],xyz=xyz))
    return b0.obj(dict(kind={'const':ASSEMBLY},items=dict(type='array',minItems=1,maxItems=MAX_ITEMS,items=item)))


NOTES = {
    'forge_preview': 'assembly.create places 1-4 new primitives as one apply and one Undo. It needs the '
                     +ASSEMBLY_GRANT+' capability, and the whole request must fit in 1024 bytes.',
    'forge_apply': 'After a lost reply call forge_status with the same request_id. Never repeat the edit under a new ID.',
    'forge_inspect': 'hierarchy rows give isReferenced from Maya for each transform and Shape: true, false, '
                     'or null with status UNKNOWN and a reason.',
    'forge_health': 'Edition '+EDITION+'.',
}
DEFINITIONS = copy.deepcopy(b0.DEFINITIONS)
DEFINITIONS['forge_preview']['inputSchema']['properties']['edit']['oneOf'].append(assembly_schema())
for _name, _note in NOTES.items():
    DEFINITIONS[_name]['description'] += ' '+_note


def serve(folder):
    client = SessionB1(folder)
    plans = PlansB1(client)
    try:
        b0.messages(client, plans, definitions=DEFINITIONS)
    finally:
        plans.close()


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[2] != 'serve':
        raise SystemExit('usage: mcp.py SESSION_DIRECTORY serve')
    serve(Path(sys.argv[1]))
