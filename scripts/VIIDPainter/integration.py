"""Register and open the ID Painter using CLEAR's existing layout and dock."""

from copy import deepcopy


PANEL_ID = "vi_id_painter"
COMMAND = {
    "id": PANEL_ID, "label": "VI ID Painter", "short": "Paint ID", "kind": "python",
    "source": "from VIIDPainter.integration import show\nshow()",
    "tags": "ID color palette paint bake UV Substance Painter",
}


def controller():
    from clear import clear_core
    if clear_core._controller is None or clear_core._controller.shell is None:
        raise RuntimeError("Start CLEAR before installing or opening VI ID Painter.")
    return clear_core._controller


def edit_registration(enable):
    from clear import clear_layout
    current = controller()
    data = current.capture()
    if any(row["id"] == PANEL_ID and row["source"] != COMMAND["source"] for row in data["commands"]):
        raise RuntimeError("CLEAR already uses the command ID vi_id_painter.")
    previous = deepcopy(data)
    registered = any(row["id"] == PANEL_ID for row in data["commands"])
    if enable:
        if not registered:
            data["commands"].append(COMMAND.copy())
        if PANEL_ID not in data["ui"]["favorites"]:
            data["ui"]["favorites"].append(PANEL_ID)
    elif registered:
        data["commands"] = [row for row in data["commands"] if row["id"] != PANEL_ID]
        data["ui"]["favorites"] = [name for name in data["ui"]["favorites"] if name != PANEL_ID]
        for row in [*data["groups"], *data["panels"]]:
            row["commands"] = [name for name in row["commands"] if name != PANEL_ID]
            row.get("button_options", {}).pop(PANEL_ID, None)
    if data != previous:
        current.update_content_document(data)
        try:
            clear_layout.write(current.file, current.capture())
        except Exception:
            current.update_content_document(previous)
            raise


def install_clear():
    edit_registration(True)


def uninstall_clear():
    edit_registration(False)
    controller().shell.host.remove(PANEL_ID)


def show():
    from maya import cmds
    from shiboken6 import isValid
    from clear import clear_theme
    from .maya_ui import Panel

    current = controller()
    if not current.minimal or current.edit_mode:
        raise RuntimeError("Switch to CLEAR mode and exit Edit UI to open VI ID Painter.")
    host = current.shell.host
    panel = host.widgets.get(PANEL_ID)
    if panel is not None and isValid(panel):
        name = host.prefix + PANEL_ID
        cmds.workspaceControl(name, edit=True, restore=True)
        return panel
    panel = Panel(current)
    clear_theme.apply(panel)
    panel.setStyleSheet(panel.styleSheet() + """
        QToolButton#ViIdBakeButton { border-color: #535a63; padding: 3px 9px; }
        QToolButton#ViIdSendButton:enabled { background: #ffc34d; color: #191b1f;
            border-color: #ffce69; padding: 3px 9px; }
        QToolButton#ViIdSendButton:hover { background: #ffcf72; }
    """)
    host.create(dict(id=PANEL_ID, title="VI ID Painter", side="right", size=[325, 390],
                     floating=False, visible=True, state="", min_width=290, min_height=250), panel)
    return panel
