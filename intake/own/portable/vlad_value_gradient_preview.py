"""
VLAD Viewport Gradient Preview
================================

Author  : vlad_chok
Target  : Autodesk Maya 2026.3, Windows, Python 3 (Maya's built-in interpreter)
Purpose : Stage 1 MVP of a handpaint/diffuse viewport-check tool.

    VALUE grayscale texture
      -> 3/4-point gradient map (linear interpolation)
      -> generated preview_basecolor PNG
      -> Maya lambert material (file -> place2dTexture network)
      -> assigned to selected mesh
      -> visible in Viewport 2.0 (Textured display)

This is intentionally NOT a procedural Maya shading network (file -> ramp ->
remapColor -> mix -> shader). Viewport 2.0 can display those inconsistently.
Instead, the gradient remap is done once in Python/Pillow/numpy and baked to
a flat PNG, which is then plugged into a plain lambert. That PNG is what
Viewport 2.0 shows -- simple and predictable.

Explicitly OUT of scope for this stage (see project brief):
    ID mask, per-channel (R/G/B) gradients, presets, gradient JSON save/load,
    batch generation, V-Ray/OSL shaders, Substance API integration, Blender
    export, UV edits, geometry edits, texture baking inside Maya.

--------------------------------------------------------------------------
HOW TO RUN
--------------------------------------------------------------------------
With UI (Script Editor or shelf button):

    import vlad_value_gradient_preview
    vlad_value_gradient_preview.show_ui()

Without UI, editing the VALUE_PATH / OUTPUT_PATH / GRADIENT constants below:

    import vlad_value_gradient_preview
    vlad_value_gradient_preview.generate_and_assign()
--------------------------------------------------------------------------
"""

import os

# ---------------------------------------------------------------------------
# Maya
# ---------------------------------------------------------------------------
import maya.cmds as cmds
from maya import OpenMayaUI as omui

# ---------------------------------------------------------------------------
# Optional third-party dependencies (Pillow, numpy).
# Both are required for image processing, but we import them defensively so
# the tool can give a clear, actionable error instead of a raw traceback.
# ---------------------------------------------------------------------------
try:
    from PIL import Image
except ImportError:
    Image = None

try:
    import numpy as np
except ImportError:
    np = None

# ---------------------------------------------------------------------------
# Qt (UI). PySide6 is the target for Maya 2026; PySide2 kept only as a
# compatibility fallback for older Maya (matches vlad_chok's other tools).
# ---------------------------------------------------------------------------
try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets  # Maya 2024 and older fallback
    from shiboken2 import wrapInstance


# ===========================================================================
# CONFIG -- edit these for no-UI usage (generate_and_assign() with no args)
# ===========================================================================

VALUE_PATH = ""    # path to a grayscale VALUE texture, e.g. r"<SET_VALUE_TEXTURE_PATH>"
OUTPUT_PATH = ""   # leave empty to auto-save next to VALUE_PATH

# Default 4-point gradient: dark shadow -> mid shadow -> base -> highlight.
GRADIENT = [
    (0.00, "#202020"),
    (0.35, "#5A4A42"),
    (0.70, "#A08070"),
    (1.00, "#E0C0A8"),
]

# ===========================================================================
# Maya node names -- fixed, so repeated runs update the same network instead
# of creating duplicates.
# ===========================================================================

MATERIAL_NAME = "VLAD_VALUE_PREVIEW_MAT"
SG_NAME = "VLAD_VALUE_PREVIEW_MAT_SG"
FILE_NODE_NAME = "VLAD_VALUE_PREVIEW_FILE"
PLACE2D_NAME = "VLAD_VALUE_PREVIEW_PLACE2D"

# Standard place2dTexture -> file passthrough attributes (the same set Maya
# wires up automatically via Hypershade's "Create" workflow).
_PLACE2D_PASSTHROUGH_ATTRS = [
    "coverage", "translateFrame", "rotateFrame", "mirrorU", "mirrorV",
    "stagger", "wrapU", "wrapV", "repeatUV", "offset", "rotateUV", "noiseUV",
    "vertexUvOne", "vertexUvTwo", "vertexUvThree", "vertexCameraOne",
]
_PLACE2D_UV_ATTRS = [("outUV", "uvCoord"), ("outUvFilterSize", "uvFilterSize")]


class VladPreviewError(Exception):
    """Raised for any expected/user-facing failure (missing file, no
    selection, bad gradient, missing dependency, ...). Kept separate from
    raw exceptions so the UI and the no-UI entry points can show a clean
    message instead of a traceback.
    """
    pass


# ===========================================================================
# Dependency checks
# ===========================================================================

def _require_pillow():
    if Image is None:
        raise VladPreviewError(
            "Pillow (PIL) is not installed in Maya's Python.\n\n"
            "Install it from a Windows command prompt (run as the same user "
            "that runs Maya):\n\n"
            '    mayapy '
            "-m pip install --user Pillow\n\n"
            "Then restart Maya and try again."
        )


def _require_numpy():
    if np is None:
        raise VladPreviewError(
            "numpy is not available in Maya's Python.\n\n"
            "Install it from a Windows command prompt:\n\n"
            '    mayapy '
            "-m pip install --user numpy\n\n"
            "Then restart Maya and try again."
        )


# ===========================================================================
# Color / gradient helpers
# ===========================================================================

def hex_to_rgb01(hex_color):
    """'#RRGGBB' (or 'RRGGBB' / '#RGB') -> (r, g, b) floats in 0.0-1.0."""
    text = hex_color.strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        raise VladPreviewError("Invalid gradient color: '%s'" % hex_color)
    try:
        r = int(text[0:2], 16) / 255.0
        g = int(text[2:4], 16) / 255.0
        b = int(text[4:6], 16) / 255.0
    except ValueError:
        raise VladPreviewError("Invalid gradient color: '%s'" % hex_color)
    return (r, g, b)


def normalize_gradient(gradient_points):
    """Validate + sort gradient points by position.

    gradient_points: list of (position, color) where color is a '#RRGGBB'
    string or an (r, g, b) 0-1 tuple. Returns a sorted list of
    (position, (r, g, b)) with positions clamped to 0.0-1.0 and guaranteed
    strictly increasing (duplicates are nudged apart so interpolation
    doesn't divide by zero).
    """
    if not gradient_points or len(gradient_points) < 2:
        raise VladPreviewError(
            "Gradient must contain at least two points (positions 0.0-1.0)."
        )

    points = []
    for position, color in gradient_points:
        clamped_pos = max(0.0, min(1.0, float(position)))
        rgb = hex_to_rgb01(color) if isinstance(color, str) else tuple(color)
        points.append((clamped_pos, rgb))

    points.sort(key=lambda p: p[0])

    for i in range(1, len(points)):
        if points[i][0] <= points[i - 1][0]:
            points[i] = (points[i - 1][0] + 1e-6, points[i][1])

    return points


# ===========================================================================
# Image processing (pure Python/Pillow/numpy -- no Maya calls here, so this
# half of the tool stays testable / reusable outside Maya if needed).
# ===========================================================================

def load_value_luminance(value_path):
    """Load the VALUE texture and return an (H, W) float array, 0.0-1.0.

    RGB images are reduced to luminance (Rec.709 weights); grayscale images
    come out unchanged since R == G == B after the RGBA conversion.
    """
    if not value_path or not os.path.isfile(value_path):
        raise VladPreviewError("VALUE texture path does not exist:\n%s" % value_path)

    try:
        img = Image.open(value_path)
        img.load()
    except Exception as exc:
        raise VladPreviewError(
            "Could not read the VALUE texture:\n%s\n\n%s" % (value_path, exc)
        )

    rgba = np.asarray(img.convert("RGBA"), dtype=np.float64) / 255.0
    r, g, b = rgba[..., 0], rgba[..., 1], rgba[..., 2]
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return luminance


def apply_gradient_to_luminance(luminance, gradient_points):
    """Remap an (H, W) 0.0-1.0 luminance array to an (H, W, 3) uint8 RGB
    array by linearly interpolating between sorted gradient points.
    Values below the first point use the first color; above the last point
    use the last color (numpy.interp does this by default).
    """
    positions = np.array([p[0] for p in gradient_points], dtype=np.float64)
    colors = np.array([p[1] for p in gradient_points], dtype=np.float64)  # N x 3

    flat = luminance.reshape(-1)
    remapped = np.empty((flat.shape[0], 3), dtype=np.float64)
    for channel in range(3):
        remapped[:, channel] = np.interp(flat, positions, colors[:, channel])

    rgb_float = remapped.reshape(luminance.shape[0], luminance.shape[1], 3)
    rgb8 = np.clip(rgb_float * 255.0 + 0.5, 0, 255).astype(np.uint8)
    return rgb8


def auto_output_path(value_path):
    """<value_texture_name>_gradient_preview.png next to the VALUE map."""
    base, _ext = os.path.splitext(value_path)
    return base + "_gradient_preview.png"


def save_preview_texture(rgb8_array, output_path):
    out_dir = os.path.dirname(output_path)
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    Image.fromarray(rgb8_array, mode="RGB").save(output_path, format="PNG")
    return output_path


def generate_texture_only(value_path=None, gradient_points=None, output_path=None):
    """Read VALUE texture -> remap through gradient -> save PNG.
    Returns the output path. Does not touch the Maya scene.
    """
    _require_pillow()
    _require_numpy()

    value_path = (value_path or VALUE_PATH or "").strip()
    if not value_path:
        raise VladPreviewError("No VALUE texture path given.")

    gradient_points = normalize_gradient(gradient_points or GRADIENT)

    output_path = (output_path or "").strip() or (OUTPUT_PATH or "").strip()
    if not output_path:
        output_path = auto_output_path(value_path)

    luminance = load_value_luminance(value_path)
    rgb8 = apply_gradient_to_luminance(luminance, gradient_points)
    save_preview_texture(rgb8, output_path)
    return output_path


# ===========================================================================
# Maya material network (idempotent: reuses existing nodes on re-run)
# ===========================================================================

def _connect_place2d_to_file(place2d, file_node):
    for attr in _PLACE2D_PASSTHROUGH_ATTRS:
        src, dst = place2d + "." + attr, file_node + "." + attr
        if not cmds.isConnected(src, dst):
            cmds.connectAttr(src, dst, force=True)
    for src_attr, dst_attr in _PLACE2D_UV_ATTRS:
        src, dst = place2d + "." + src_attr, file_node + "." + dst_attr
        if not cmds.isConnected(src, dst):
            cmds.connectAttr(src, dst, force=True)


def _force_file_node_reload(file_node, texture_path):
    """Make Viewport 2.0 pick up a freshly overwritten PNG.

    Re-setting a file node's path to the SAME string does not reliably
    trigger a re-read if Maya already cached the previous image, so the
    path is cleared first and then set back before refreshing.
    """
    cmds.setAttr(file_node + ".fileTextureName", "", type="string")
    cmds.setAttr(file_node + ".fileTextureName", texture_path, type="string")
    cmds.refresh(force=True)


def create_or_update_material(texture_path):
    """Create (first run) or reuse (later runs) the preview material
    network and point its file node at texture_path.
    Returns (material, shading_group, file_node, place2d).
    """
    if not texture_path or not os.path.isfile(texture_path):
        raise VladPreviewError("Generated texture not found on disk:\n%s" % texture_path)

    # --- lambert material ---
    if cmds.objExists(MATERIAL_NAME):
        material = MATERIAL_NAME
    else:
        material = cmds.shadingNode("lambert", asShader=True, name=MATERIAL_NAME)

    # --- shading group ---
    if cmds.objExists(SG_NAME):
        sg = SG_NAME
    else:
        sg = cmds.sets(name=SG_NAME, renderable=True, noSurfaceShader=True, empty=True)
    if not cmds.isConnected(material + ".outColor", sg + ".surfaceShader"):
        cmds.connectAttr(material + ".outColor", sg + ".surfaceShader", force=True)

    # --- file + place2dTexture ---
    if cmds.objExists(FILE_NODE_NAME):
        file_node = FILE_NODE_NAME
    else:
        file_node = cmds.shadingNode(
            "file", asTexture=True, isColorManaged=True, name=FILE_NODE_NAME
        )

    if cmds.objExists(PLACE2D_NAME):
        place2d = PLACE2D_NAME
    else:
        place2d = cmds.shadingNode("place2dTexture", asUtility=True, name=PLACE2D_NAME)

    _connect_place2d_to_file(place2d, file_node)

    if not cmds.isConnected(file_node + ".outColor", material + ".color"):
        cmds.connectAttr(file_node + ".outColor", material + ".color", force=True)

    _force_file_node_reload(file_node, texture_path)

    return material, sg, file_node, place2d


def assign_to_selected(shading_group):
    """Assign shading_group to every mesh in the current selection."""
    selection = cmds.ls(selection=True, long=True) or []
    if not selection:
        raise VladPreviewError("Select a mesh before assigning the preview material.")

    mesh_targets = []
    for node in selection:
        shapes = cmds.listRelatives(node, shapes=True, fullPath=True, noIntermediate=True) or []
        if cmds.objExists(node) and cmds.nodeType(node) == "mesh":
            mesh_targets.append(node)
        elif any(cmds.nodeType(s) == "mesh" for s in shapes):
            mesh_targets.append(node)

    if not mesh_targets:
        raise VladPreviewError("Selection contains no mesh objects.")

    cmds.sets(mesh_targets, edit=True, forceElement=shading_group)


def assign_existing_preview_to_selection():
    """UI 'Assign to Selected' action: assign the already-generated preview
    material without regenerating the texture.
    """
    if not cmds.objExists(SG_NAME):
        raise VladPreviewError(
            'No preview material exists yet. Click "Generate Preview Texture" first.'
        )
    assign_to_selected(SG_NAME)
    cmds.refresh(force=True)


# ===========================================================================
# No-UI entry point (for shelf buttons / Script Editor one-liners)
# ===========================================================================

def generate_and_assign(value_path=None, gradient_points=None, output_path=None):
    """Full pipeline: generate PNG -> create/update material -> assign to
    the current selection. Uses VALUE_PATH / OUTPUT_PATH / GRADIENT module
    constants when arguments are omitted. Errors are reported via
    cmds.warning rather than raised, so this is safe to call from a shelf
    button.
    """
    try:
        output = generate_texture_only(value_path, gradient_points, output_path)
        create_or_update_material(output)
        assign_to_selected(SG_NAME)
        cmds.refresh(force=True)
        print("[VLAD Viewport Gradient Preview] Generated and assigned: %s" % output)
        return output
    except VladPreviewError as exc:
        cmds.warning("[VLAD Viewport Gradient Preview] %s" % exc)
        return None


# ===========================================================================
# UI
# ===========================================================================

def _maya_main_window():
    ptr = omui.MQtUtil.mainWindow()
    if ptr is None:
        return None
    return wrapInstance(int(ptr), QtWidgets.QWidget)


class _GradientPointRow(QtWidgets.QWidget):
    """One editable gradient stop: position + color swatch + hex field."""

    def __init__(self, position=0.5, hex_color="#808080", parent=None):
        super(_GradientPointRow, self).__init__(parent)

        self.color_hex = hex_color.upper()

        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.position_spin = QtWidgets.QDoubleSpinBox()
        self.position_spin.setRange(0.0, 1.0)
        self.position_spin.setSingleStep(0.05)
        self.position_spin.setDecimals(2)
        self.position_spin.setValue(position)

        self.color_button = QtWidgets.QPushButton()
        self.color_button.setFixedWidth(50)
        self.color_button.clicked.connect(self._pick_color)

        self.hex_edit = QtWidgets.QLineEdit(self.color_hex)
        self.hex_edit.setFixedWidth(80)
        self.hex_edit.editingFinished.connect(self._hex_edited)

        layout.addWidget(QtWidgets.QLabel("Position"))
        layout.addWidget(self.position_spin)
        layout.addWidget(QtWidgets.QLabel("Color"))
        layout.addWidget(self.color_button)
        layout.addWidget(self.hex_edit)
        layout.addStretch()

        self._update_swatch()

    def _update_swatch(self):
        self.color_button.setStyleSheet("background-color: %s;" % self.color_hex)

    def _pick_color(self):
        initial = QtGui.QColor(self.color_hex)
        color = QtWidgets.QColorDialog.getColor(initial, self, "Pick Gradient Color")
        if color.isValid():
            self.color_hex = color.name().upper()
            self.hex_edit.setText(self.color_hex)
            self._update_swatch()

    def _hex_edited(self):
        text = self.hex_edit.text().strip()
        if not text.startswith("#"):
            text = "#" + text
        color = QtGui.QColor(text)
        if color.isValid():
            self.color_hex = color.name().upper()
            self.hex_edit.setText(self.color_hex)
            self._update_swatch()
        else:
            self.hex_edit.setText(self.color_hex)  # revert to last valid value

    def get_point(self):
        return (self.position_spin.value(), self.color_hex)


class VladGradientPreviewUI(QtWidgets.QDialog):

    def __init__(self, parent=None):
        super(VladGradientPreviewUI, self).__init__(parent or _maya_main_window())
        self.setWindowTitle("VLAD Viewport Gradient Preview")
        self.setMinimumWidth(480)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.Tool)

        self._point_rows = []
        self._build_ui()
        self._populate_defaults()

    # -- layout -------------------------------------------------------

    def _build_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)

        value_layout = QtWidgets.QHBoxLayout()
        self.value_path_edit = QtWidgets.QLineEdit()
        value_browse = QtWidgets.QPushButton("Browse")
        value_browse.clicked.connect(self._browse_value)
        value_layout.addWidget(QtWidgets.QLabel("VALUE Map:"))
        value_layout.addWidget(self.value_path_edit)
        value_layout.addWidget(value_browse)
        main_layout.addLayout(value_layout)

        gradient_group = QtWidgets.QGroupBox("Gradient")
        self.gradient_layout = QtWidgets.QVBoxLayout(gradient_group)
        main_layout.addWidget(gradient_group)

        point_buttons = QtWidgets.QHBoxLayout()
        add_point_btn = QtWidgets.QPushButton("+ Add Point")
        add_point_btn.clicked.connect(lambda: self._add_point_row())
        remove_point_btn = QtWidgets.QPushButton("- Remove Last")
        remove_point_btn.clicked.connect(self._remove_point_row)
        point_buttons.addWidget(add_point_btn)
        point_buttons.addWidget(remove_point_btn)
        point_buttons.addStretch()
        main_layout.addLayout(point_buttons)

        output_layout = QtWidgets.QHBoxLayout()
        self.output_path_edit = QtWidgets.QLineEdit()
        output_browse = QtWidgets.QPushButton("Browse")
        output_browse.clicked.connect(self._browse_output)
        output_auto = QtWidgets.QPushButton("Auto")
        output_auto.clicked.connect(self._auto_output)
        output_layout.addWidget(QtWidgets.QLabel("Output:"))
        output_layout.addWidget(self.output_path_edit)
        output_layout.addWidget(output_browse)
        output_layout.addWidget(output_auto)
        main_layout.addLayout(output_layout)

        action_layout = QtWidgets.QHBoxLayout()
        gen_btn = QtWidgets.QPushButton("Generate Preview Texture")
        gen_btn.clicked.connect(self._on_generate)
        assign_btn = QtWidgets.QPushButton("Assign to Selected")
        assign_btn.clicked.connect(self._on_assign)
        gen_assign_btn = QtWidgets.QPushButton("Generate + Assign")
        gen_assign_btn.clicked.connect(self._on_generate_and_assign)
        action_layout.addWidget(gen_btn)
        action_layout.addWidget(assign_btn)
        action_layout.addWidget(gen_assign_btn)
        main_layout.addLayout(action_layout)

        self.status_label = QtWidgets.QLabel("")
        self.status_label.setWordWrap(True)
        main_layout.addWidget(self.status_label)

    def _populate_defaults(self):
        self.value_path_edit.setText(VALUE_PATH)
        self.output_path_edit.setText(OUTPUT_PATH)
        for position, color in GRADIENT:
            self._add_point_row(position, color)

    # -- gradient rows --------------------------------------------------

    def _add_point_row(self, position=0.5, hex_color="#808080"):
        row = _GradientPointRow(position, hex_color)
        self._point_rows.append(row)
        self.gradient_layout.addWidget(row)

    def _remove_point_row(self):
        if len(self._point_rows) <= 2:
            self._set_status("Gradient needs at least two points.", error=True)
            return
        row = self._point_rows.pop()
        row.setParent(None)
        row.deleteLater()

    def _collect_gradient(self):
        return [row.get_point() for row in self._point_rows]

    # -- browse -----------------------------------------------------------

    def _browse_value(self):
        result = cmds.fileDialog2(
            fileMode=1, caption="Select VALUE Texture",
            fileFilter="Images (*.png *.jpg *.jpeg *.tif *.tiff *.bmp)",
        )
        if result:
            self.value_path_edit.setText(result[0])

    def _browse_output(self):
        result = cmds.fileDialog2(
            fileMode=0, caption="Select Output PNG", fileFilter="PNG (*.png)",
        )
        if result:
            self.output_path_edit.setText(result[0])

    def _auto_output(self):
        value_path = self.value_path_edit.text().strip()
        if not value_path:
            self._set_status("Set a VALUE map path first.", error=True)
            return
        self.output_path_edit.setText(auto_output_path(value_path))

    # -- status -----------------------------------------------------------

    def _set_status(self, message, error=False):
        color = "#c0392b" if error else "#2e7d32"
        self.status_label.setStyleSheet("color: %s;" % color)
        self.status_label.setText(message)

    # -- actions ------------------------------------------------------

    def _on_generate(self):
        self._run(self._do_generate)

    def _on_assign(self):
        self._run(self._do_assign)

    def _on_generate_and_assign(self):
        self._run(self._do_generate_and_assign)

    def _do_generate(self):
        output = generate_texture_only(
            value_path=self.value_path_edit.text().strip(),
            gradient_points=self._collect_gradient(),
            output_path=self.output_path_edit.text().strip() or None,
        )
        self.output_path_edit.setText(output)
        return "Preview texture generated:\n%s" % output

    def _do_assign(self):
        assign_existing_preview_to_selection()
        return "Assigned %s to selection." % SG_NAME

    def _do_generate_and_assign(self):
        output = generate_texture_only(
            value_path=self.value_path_edit.text().strip(),
            gradient_points=self._collect_gradient(),
            output_path=self.output_path_edit.text().strip() or None,
        )
        self.output_path_edit.setText(output)
        create_or_update_material(output)
        assign_to_selected(SG_NAME)
        cmds.refresh(force=True)
        return "Generated and assigned:\n%s" % output

    def _run(self, action):
        try:
            message = action()
            self._set_status(message)
        except VladPreviewError as exc:
            self._set_status(str(exc), error=True)
            QtWidgets.QMessageBox.warning(self, "VLAD Viewport Gradient Preview", str(exc))
        except Exception as exc:
            self._set_status("Unexpected error: %s" % exc, error=True)
            QtWidgets.QMessageBox.critical(self, "VLAD Viewport Gradient Preview", str(exc))
            raise


_UI_INSTANCE = None


def show_ui():
    """Open (or re-open) the tool window. Safe to call repeatedly -- closes
    any previous instance first instead of stacking windows.
    """
    global _UI_INSTANCE
    try:
        _UI_INSTANCE.close()
        _UI_INSTANCE.deleteLater()
    except Exception:
        pass
    _UI_INSTANCE = VladGradientPreviewUI()
    _UI_INSTANCE.show()
    return _UI_INSTANCE
