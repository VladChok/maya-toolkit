"""Compact CLEAR panel for authoring, baking and sending IDs."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import time

from maya import cmds
from maya.api import OpenMaya as om
from PySide6 import QtCore as QC, QtGui as QG, QtWidgets as QW

from . import bake, maya_scene as scene, protocol
from .maya_preview import Preview


def tool(text, callback, tooltip=""):
    button = QW.QToolButton()
    button.setText(text)
    button.setToolTip(tooltip)
    button.clicked.connect(callback)
    return button


def row(*widgets):
    layout = QW.QHBoxLayout()
    layout.setSpacing(5)
    for widget in widgets:
        layout.addWidget(widget)
    return layout


class NativeSelection:
    def __init__(self):
        self.previous = None
        self.active = None

    @staticmethod
    def state():
        flags = ("polymeshFace", "polymeshEdge", "polymeshUV")
        return om.MGlobal.selectionMode(), tuple(cmds.selectType(query=True, **{flag: True}) for flag in flags)

    def change(self, callback):
        current = self.state()
        if current != self.active:
            self.previous = current[0], om.MGlobal.componentSelectionMask()
        callback()
        self.active = self.state()

    def restore(self):
        if self.previous is not None and self.active == self.state():
            mode, mask = self.previous
            om.MGlobal.setComponentSelectionMask(mask)
            om.MGlobal.setSelectionMode(mode)
        self.previous = self.active = None


class Panel(QW.QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.preview = Preview()
        self.native_selection = NativeSelection()
        self.preferred_material = ""
        self.texture_overrides = {}
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="VI-ID-Bake")
        self.baking = None
        self.sending = None
        self.last_bake = None
        self.last_bake_input = None
        self.error_faces = ()
        self.add_error_selection = False
        self.subpixel_faces = ()
        self.project_poll_at = 0
        self.refresh_timer = QC.QTimer(self, singleShot=True, interval=100)
        self.refresh_timer.timeout.connect(self.refresh)
        self.progress_timer = QC.QTimer(self, interval=250)
        self.progress_timer.timeout.connect(self.poll)
        self.progress_timer.start()

        self.mode = QW.QComboBox()
        self.mode.addItems(scene.MODES)
        if cmds.selectMode(query=True, object=True):
            self.mode.setCurrentText("Object")
        self.mode.setToolTip("UV Shell uses map1. Face Loop starts from a selected edge.")
        self.mode.currentTextChanged.connect(
            lambda mode: self.perform(lambda: self.native_selection.change(lambda: scene.set_mode(mode)))
        )
        self.preview_button = tool("Preview ID", self.toggle_preview)
        self.preview_button.setCheckable(True)
        self.coverage = QW.QLabel()
        self.coverage.setWordWrap(True)

        self.swatches = QW.QListWidget()
        self.swatches.setAccessibleName("Color IDs")
        self.swatches.setViewMode(QW.QListView.ViewMode.IconMode)
        self.swatches.setResizeMode(QW.QListView.ResizeMode.Adjust)
        self.swatches.setMovement(QW.QListView.Movement.Static)
        self.swatches.setGridSize(QC.QSize(88, 55))
        self.swatches.setIconSize(QC.QSize(64, 23))
        self.swatches.setFixedHeight(122)
        self.swatches.setHorizontalScrollBarPolicy(QC.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.swatches.itemClicked.connect(self.paint_swatch)
        apply_swatch = QG.QShortcut(QG.QKeySequence("Return"), self.swatches)
        apply_swatch.setContext(QC.Qt.ShortcutContext.WidgetShortcut)
        apply_swatch.activated.connect(lambda: self.paint_swatch(self.swatches.currentItem()))
        self.swatches.setToolTip("Click a swatch to assign its ID to the current selection.")
        menu_button = tool("⋯", lambda: None, "Import palettes and legacy IDs")
        menu_button.setAccessibleName("Import palettes and legacy IDs")
        menu = QW.QMenu(menu_button)
        menu.addAction("Import VI Color palette", lambda: self.perform(self.import_vi_color))
        menu.addAction("Copy IDs from ID Map Picker", lambda: self.perform(self.import_legacy))
        menu_button.setMenu(menu)
        menu_button.setPopupMode(QW.QToolButton.ToolButtonPopupMode.InstantPopup)

        self.material = QW.QComboBox()
        self.material.setSizeAdjustPolicy(QW.QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.material.setToolTip("Bake requires every mesh in the scene using this material to be selected.")
        self.material.currentTextChanged.connect(self.material_changed)
        self.texture_set = QW.QLineEdit()
        self.texture_set.setPlaceholderText("Same as Maya material")
        self.texture_set.setToolTip("Exact Painter Texture Set name, when different from the Maya material.")
        self.texture_set.textEdited.connect(
            lambda text: self.texture_overrides.update({self.material.currentText(): text})
        )
        self.project = QW.QLabel()
        self.project.setTextFormat(QC.Qt.TextFormat.PlainText)
        self.project.setWordWrap(True)
        self.resolution = QW.QComboBox()
        self.resolution.addItems([str(n) for n in protocol.RESOLUTIONS])
        self.resolution.setCurrentText("2048")
        self.padding = QW.QComboBox()
        self.padding.addItems([f"{n} px" for n in protocol.PADDINGS])
        self.padding.setCurrentText("8 px")
        self.output = QW.QLineEdit()
        self.output.setPlaceholderText("Choose a bake folder")
        self.output.setClearButtonEnabled(True)
        self.bake_button = tool("Bake ID", lambda: self.perform(lambda: self.start_bake(False)))
        self.send_button = tool("Send to Substance", lambda: self.perform(lambda: self.start_bake(True)))
        self.bake_button.setObjectName("ViIdBakeButton")
        self.send_button.setObjectName("ViIdSendButton")
        self.bake_button.setMinimumHeight(30)
        self.send_button.setMinimumHeight(30)
        self.send_button.setMinimumWidth(140)
        self.status = QW.QLabel()
        self.status.setTextFormat(QC.Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(QC.Qt.TextInteractionFlag.TextSelectableByMouse)
        self.subpixel_notice = QW.QLabel()
        self.subpixel_notice.setWordWrap(True)
        self.subpixel_notice.setStyleSheet("color: #ffcb6b;")
        self.subpixel_notice.hide()
        self.errors_button = tool("Select Errors", lambda: self.perform(self.select_errors),
                                  "Select affected polygons from the latest Bake or Send.")
        self.errors_button.setEnabled(False)

        layout = QW.QVBoxLayout(self)
        layout.setContentsMargins(9, 9, 9, 9)
        layout.setSpacing(7)
        layout.addLayout(row(QW.QLabel("Select"), self.mode, self.preview_button))
        layout.addWidget(self.coverage)
        layout.addWidget(self.swatches)
        layout.addLayout(row(tool("Add ID", lambda: self.perform(lambda: self.edit_color(False))),
                             tool("Edit ID", lambda: self.perform(lambda: self.edit_color(True))),
                             tool("Pick", lambda: self.perform(self.pick)), menu_button))
        layout.addLayout(row(tool("Select by ID", lambda: self.perform(self.select_by_id)),
                             tool("Clear ID", lambda: self.perform(lambda: self.paint(None))),
                             tool("Undo", lambda: self.undo_redo(cmds.undo)),
                             tool("Redo", lambda: self.undo_redo(cmds.redo))))
        form = QW.QFormLayout()
        form.setFieldGrowthPolicy(QW.QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.addRow("Maya material", self.material)
        form.addRow("Texture Set", self.texture_set)
        form.addRow("Painter project", self.project)
        form.addRow("Resolution", row(self.resolution, QW.QLabel("Padding"), self.padding))
        form.addRow("Output", row(self.output, tool("Browse", self.browse)))
        layout.addLayout(form)
        layout.addLayout(row(self.bake_button, self.send_button))
        layout.addWidget(self.subpixel_notice)
        layout.addWidget(self.errors_button, alignment=QC.Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.status)
        layout.addStretch()

        self.callbacks = [
            om.MEventMessage.addEventCallback(event, self.schedule_refresh)
            for event in ("SelectionChanged", "Undo", "Redo")
        ]
        self.callbacks += [
            om.MSceneMessage.addCallback(event, callback) for event, callback in (
                (om.MSceneMessage.kBeforeSave, self.suspend_preview),
                (om.MSceneMessage.kAfterSave, self.schedule_refresh),
                (om.MSceneMessage.kBeforeOpen, self.reset_scene),
                (om.MSceneMessage.kBeforeNew, self.reset_scene),
                (om.MSceneMessage.kAfterOpen, self.schedule_refresh),
                (om.MSceneMessage.kAfterNew, self.schedule_refresh),
            )
        ]
        preview, callbacks, executor = self.preview, self.callbacks, self.executor
        native_selection = self.native_selection

        def cleanup(*_):
            om.MMessage.removeCallbacks(callbacks)
            executor.shutdown(wait=False, cancel_futures=True)
            preview.restore()
            native_selection.restore()

        self.destroyed.connect(cleanup)
        self.update_project()
        self.refresh()

    def hideEvent(self, event):
        self.reset_preview()
        self.native_selection.restore()
        super().hideEvent(event)

    def schedule_refresh(self, *_):
        self.refresh_timer.start()

    def say(self, message, error=False):
        self.status.setText(message)
        self.status.setStyleSheet("color: #ffad8f;" if error else "")

    def perform(self, action):
        try:
            action()
        except (ValueError, RuntimeError, OSError, KeyError) as error:
            self.report_error(error)
        self.refresh()

    def report_error(self, error):
        self.error_faces = getattr(error, "faces", ())
        self.add_error_selection = getattr(error, "add_to_selection", False)
        self.errors_button.setEnabled(bool(self.error_faces or self.subpixel_faces))
        self.say(str(error), error=True)

    def show_subpixel(self, manifest=None):
        self.subpixel_faces = manifest["subpixel_components"] if manifest else ()
        self.subpixel_notice.setText(protocol.subpixel_warning(manifest) if manifest else "")
        self.subpixel_notice.setVisible(bool(self.subpixel_faces))
        self.errors_button.setEnabled(bool(self.error_faces or self.subpixel_faces))

    def select_errors(self):
        components = self.error_faces or self.subpixel_faces
        self.native_selection.change(lambda: scene.select_components(components, self.add_error_selection))
        with QC.QSignalBlocker(self.mode):
            self.mode.setCurrentText("Face")

    def update_project(self):
        try:
            target = protocol.connection(protocol.bridge_root())
        except protocol.Conflict:
            self.project.setText("Connect in Painter")
            self.project.setToolTip("Open the target .spp and choose Edit > Connect VI ID Painter.")
        else:
            self.project.setText(target["project_name"])
            self.project.setToolTip(target["project_path"] or f"Unsaved Painter project {target['project_id']}")

    def material_changed(self, material):
        self.preferred_material = material
        self.texture_set.setText(self.texture_overrides.get(material, ""))
        self.schedule_refresh()

    def refresh(self):
        try:
            _, colors = scene.palette()
            current = self.swatches.currentItem()
            chosen = current.data(QC.Qt.ItemDataRole.UserRole) if current else None
            if self.swatches.property("palette") != colors:
                self.swatches.clear()
                self.swatches.setProperty("palette", colors)
                for item in colors:
                    swatch = QG.QPixmap(64, 23)
                    swatch.fill(QG.QColor(*item.rgb))
                    widget_item = QW.QListWidgetItem(QG.QIcon(swatch), item.name)
                    widget_item.setData(QC.Qt.ItemDataRole.UserRole, item.id)
                    widget_item.setToolTip("{}   #{:02X}{:02X}{:02X}".format(item.name, *item.rgb))
                    self.swatches.addItem(widget_item)
                    if item.id == chosen:
                        self.swatches.setCurrentItem(widget_item)
                if not self.swatches.currentItem() and self.swatches.count():
                    self.swatches.setCurrentRow(0)
            shapes = scene.selected_shapes()
            self.targets = scene.material_targets(shapes)
            with QC.QSignalBlocker(self.material):
                self.material.clear()
                self.material.addItems(sorted(self.targets))
                if self.preferred_material in self.targets:
                    self.material.setCurrentText(self.preferred_material)
                elif self.preferred_material:
                    self.preferred_material = ""
            selected = self.material.currentText()
            override = self.texture_overrides.get(selected, "")
            if self.texture_set.text() != override:
                self.texture_set.setText(override)
            self.texture_set.setPlaceholderText(selected or "Same as Maya material")
            if selected:
                painted, blank, invalid = scene.coverage(self.targets[selected])
                coverage = f"{painted:,} painted  ·  {blank:,} unpainted"
                if invalid:
                    coverage += f"  ·  {invalid:,} invalid"
                self.coverage.setText(coverage)
                self.coverage.setStyleSheet("color: #ffcb6b;" if blank or invalid else "")
            else:
                self.coverage.setText("Select meshes with a Maya material.")
            active = bool(selected) and not self.baking and not self.sending
            self.bake_button.setEnabled(bool(selected) and not self.baking)
            self.send_button.setEnabled(active)
            if self.preview_button.isChecked() and self.isVisible():
                self.preview.show(shapes)
        except (ValueError, RuntimeError, OSError, KeyError) as error:
            self.say(str(error), error=True)

    def toggle_preview(self, checked):
        if not checked:
            self.preview.restore()
        else:
            self.perform(lambda: self.preview.show(scene.selected_shapes() or scene.scene_shapes()))

    def suspend_preview(self, *_):
        self.preview.restore()

    def reset_preview(self, *_):
        self.preview_button.setChecked(False)
        self.preview.restore()

    def reset_scene(self, *_):
        self.reset_preview()
        self.native_selection.restore()
        self.preferred_material = ""
        self.texture_overrides.clear()
        self.last_bake = self.last_bake_input = None
        self.error_faces = ()
        self.show_subpixel()
        self.say("")

    def current_color(self):
        selected = self.swatches.currentItem()
        if selected:
            color_id = selected.data(QC.Qt.ItemDataRole.UserRole)
            return next((item for item in scene.palette()[1] if item.id == color_id), None)
        return None

    def paint(self, color_id):
        self.suspend_preview()
        count = scene.paint(scene.selected_faces(self.mode.currentText()), color_id)
        self.say(f"{'Painted' if color_id else 'Cleared'} {count:,} polygons.")

    def paint_swatch(self, item):
        if item:
            self.perform(lambda: self.paint(item.data(QC.Qt.ItemDataRole.UserRole)))

    def undo_redo(self, command):
        self.suspend_preview()
        self.perform(command)

    def pick(self):
        item = scene.pick(scene.selected_faces(self.mode.currentText()))
        for index in range(self.swatches.count()):
            if self.swatches.item(index).data(QC.Qt.ItemDataRole.UserRole) == item.id:
                self.swatches.setCurrentRow(index)
                break
        self.say(f"Picked {item.name}.")

    def select_by_id(self):
        item = self.current_color()
        if item:
            self.native_selection.change(lambda: scene.select_by_id(item.id))
            with QC.QSignalBlocker(self.mode):
                self.mode.setCurrentText("Face")

    def edit_color(self, existing):
        item = self.current_color() if existing else None
        if existing and item is None:
            raise protocol.Conflict("Choose an ID to edit.")
        dialog = QW.QDialog(self)
        dialog.setWindowTitle("Edit Color ID" if item else "Add Color ID")
        form = QW.QFormLayout(dialog)
        name = QW.QLineEdit(item.name if item else "")
        name.setMaxLength(96)
        hex_edit = QW.QLineEdit(QG.QColor(*item.rgb).name().upper() if item else "#C99A52")
        hex_edit.setMaxLength(7)

        def choose():
            selection = QW.QColorDialog.getColor(QG.QColor(hex_edit.text()), dialog, "ID color")
            if selection.isValid():
                hex_edit.setText(selection.name().upper())

        form.addRow("Name", name)
        form.addRow("RGB hex", row(hex_edit, tool("Choose", choose)))
        label = QW.QLabel()
        form.addRow(label)
        buttons = QW.QDialogButtonBox(QW.QDialogButtonBox.StandardButton.Save | QW.QDialogButtonBox.StandardButton.Cancel)
        form.addRow(buttons)

        def save():
            try:
                text = hex_edit.text().strip().removeprefix("#")
                if len(text) != 6:
                    raise ValueError("Use six hexadecimal RGB digits.")
                rgb = tuple(bytes.fromhex(text))
                color = (protocol.ColorID(item.id, name.text().strip(), rgb) if item
                         else protocol.ColorID.new(name.text(), rgb))
                self.suspend_preview()
                scene.save_color(color)
                self.say(f"Saved {color.name}.")
                dialog.accept()
            except (ValueError, RuntimeError) as error:
                label.setText(str(error))

        buttons.accepted.connect(save)
        buttons.rejected.connect(dialog.reject)
        dialog.exec()

    def import_vi_color(self):
        path = Path(os.environ["LOCALAPPDATA"]) / "VI" / "Color" / "palette-v1.json"
        if not path.is_file():
            raise protocol.Conflict("No saved VI Color palette was found.")
        data = protocol.read_json(path)
        if data.get("version") != 1:
            raise protocol.Conflict("Unsupported VI Color palette version.")
        imported = {f"VI Color {index:02}": tuple(bytes.fromhex(value.removeprefix("#")))
                    for index, value in enumerate(data["slots"], 1) if value}
        count = scene.add_colors(imported)
        self.say(f"Imported {count} new VI Color swatches.")

    def import_legacy(self):
        self.suspend_preview()
        count = scene.migrate_legacy(scene.selected_shapes())
        self.say(f"Copied IDs on {count:,} polygons from ID Map Picker.")

    def browse(self):
        initial = self.output.text() or cmds.workspace(query=True, rootDirectory=True)
        path = QW.QFileDialog.getExistingDirectory(self, "Choose a bake folder", initial)
        if path:
            self.output.setText(path)

    def start_bake(self, send):
        if self.baking or (send and self.sending):
            return
        self.error_faces = ()
        self.show_subpixel()
        material = self.material.currentText()
        targets = scene.complete_material_targets(material)
        texture = self.texture_set.text().strip() or material
        connection = protocol.connection(protocol.bridge_root()) if send else None
        if send and texture not in connection["texture_sets"]:
            raise protocol.Conflict(f"Texture Set {texture!r} is absent in {connection['project_name']!r}.")
        if not self.output.text().strip():
            self.browse()
        if not self.output.text().strip():
            return
        scene_id, colors, triangles, faces = scene.bake_input(targets)
        args = dict(scene_id=scene_id, material=material, texture_set=texture, uv_set=scene.UV_SET,
                    resolution=int(self.resolution.currentText()), padding=int(self.padding.currentText().split()[0]),
                    output=self.output.text().strip())
        inputs = (triangles, colors, faces, args)
        if self.last_bake_input == inputs and self.last_bake and self.last_bake.is_dir():
            manifest, _ = protocol.load_bundle(self.last_bake)
            self.show_subpixel(manifest)
            if send:
                self.queue(self.last_bake, connection)
            else:
                self.say(f"ID map and manifest already baked in {self.last_bake.name}.")
            return
        self.say(f"Baking {texture} at {args['resolution']}…")
        self.baking = self.executor.submit(bake.export, triangles, colors, faces=faces, **args), inputs, connection

    def queue(self, path, connection):
        request = protocol.submit(protocol.bridge_root(), path, connection)
        self.sending = request, time.monotonic(), False
        self.say(f"Sent to {connection['project_name']}. Waiting for Painter…")

    def poll(self):
        if time.monotonic() > self.project_poll_at:
            self.update_project()
            self.project_poll_at = time.monotonic() + 1
        if self.baking and self.baking[0].done():
            future, inputs, connection = self.baking
            self.baking = None
            try:
                path, manifest = future.result()
                self.last_bake, self.last_bake_input = path, inputs
                self.show_subpixel(manifest)
                if connection:
                    self.queue(path, connection)
                else:
                    self.say(f"Baked ID map and manifest in {path.name}.")
            except Exception as error:
                self.report_error(error)
            self.refresh()
        if self.sending:
            request, sent, warned = self.sending
            reply_path = request / "reply.json"
            if reply_path.is_file():
                self.sending = None
                try:
                    reply = protocol.read_json(reply_path)
                    if reply["status"] == "applied":
                        detail = " ".join(warning for warning in reply["warnings"]
                                          if warning != self.subpixel_notice.text())
                        self.say(f"Painter synchronized {reply['texture_set']}. {detail}".strip())
                    else:
                        self.report_error(protocol.Conflict(reply["message"], reply.get("faces", ())))
                except (OSError, ValueError, KeyError) as error:
                    self.say(f"Painter reply could not be read: {error}", error=True)
                self.refresh()
            elif (request.parent / "closed.json").is_file():
                self.sending = None
                self.say("Painter closed this connection before replying. Check the target project, then reconnect.",
                         error=True)
                self.refresh()
            elif not warned and time.monotonic() - sent > 25:
                self.sending = request, sent, True
                self.say("Painter has not acknowledged this request. Check the connected project.", error=True)
