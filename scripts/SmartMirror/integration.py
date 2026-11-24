"""Add the prototype to an isolated CLEAR document without changing the legacy entry."""
from . import ui

COMMAND_ID = "clear_smart_mirror_p08"


def add_to_mesh(document):
    if any(command["id"] == COMMAND_ID for command in document["commands"]):
        return document
    mesh = next(group for group in document["groups"] if group["id"]=="vlad_group_modeling")
    command = dict(id=COMMAND_ID,label="Smart Mirror",kind="python",
                   source="from SmartMirror.ui import show\nshow().visible.setChecked(True)",
                   short="Mirror",tags="mesh mirror symmetry",icon=":polyMirrorGeometry.png")
    document["commands"].append(command)
    legacy = mesh["commands"].index("vlad_09") if "vlad_09" in mesh["commands"] else -1
    mesh["commands"].insert(legacy+1,COMMAND_ID)
    return document

