"""Temporary Painter startup plugin for the VI ID Painter QA projects."""

import hashlib
import os
from pathlib import Path
import time
import traceback
from types import SimpleNamespace

import substance_painter as sp
from PySide6 import QtCore, QtGui, QtWidgets

from VIIDPainter import painter_sync as sync, protocol
import vi_id_bridge


ROOT = Path(os.environ["VI_ID_QA_DIR"])
QA = SimpleNamespace(report={}, index=0)
MOD = sp.layerstack
BASE = MOD.ChannelType.BaseColor
BLACK = MOD.MaskBackground.Black
NAMES = (("synthetic", "VI_Synthetic", "Synthetic.fbx"), ("clown", "VI_Clown", "Clown_Copy.fbx"))
TARGET_VERSION = "11.1.1"


def guarded(callback, *args):
    try:
        callback(*args)
    except Exception:
        QA.report["error"] = traceback.format_exc()
        QA.report["status"] = "QA_HOLD"
        QA.report["regression_pass"] = False
        QA.report["target_qa_pass"] = False
        protocol.write_json(ROOT / "painter_qa.json", QA.report)


def ready(callback, *args):
    sp.project.execute_when_not_busy(lambda: guarded(callback, *args))


def run():
    QA.report = {"painter": sp.application.version(), "api": sp.__version__, "target": TARGET_VERSION,
                 "status": "IN_PROGRESS", "regression_pass": False, "target_qa_pass": False, "cases": {}}
    protocol.write_json(ROOT / "painter_qa.json", QA.report)
    QA.maya = protocol.read_json(ROOT / "maya_qa.json")
    QA.use_brush = QA.report["painter"] == TARGET_VERSION or os.environ.get("VI_ID_QA_NATIVE_BRUSH") == "1"
    for case, _, model in NAMES:
        record = QA.maya["cases"].get(case) or {}
        if record.get("pass") is not True or not (ROOT / model).is_file():
            raise RuntimeError(f"Required Maya QA case {case!r} is missing or failed.")
        for item in ("initial", "updated", "interior_reference"):
            if not record.get(item) or not Path(record[item]).exists():
                raise RuntimeError(f"Required Maya QA artifact {case}/{item} is missing.")
    if QA.maya.get("pass") is not True:
        raise RuntimeError("The required Maya regression report did not pass.")
    sp.ui.show_main_window()
    window = sp.ui.get_main_window()
    window.showNormal()
    window.resize(1460, 870)
    start_case()


def start_case():
    if QA.index == len(NAMES):
        completed = all(QA.report["cases"].get(case, {}).get("pass") is True for case, _, _ in NAMES)
        QA.report["regression_pass"] = completed
        artwork = all(QA.report["cases"].get(case, {}).get("artwork_pass") is True for case, _, _ in NAMES)
        QA.report["target_qa_pass"] = completed and artwork and QA.report["painter"] == TARGET_VERSION
        if QA.report["target_qa_pass"]:
            QA.report["status"] = "TARGET_QA_PASS"
        elif QA.report["painter"] != TARGET_VERSION:
            QA.report["status"] = "TARGET_VERSION_UNVERIFIED"
        else:
            QA.report["status"] = "QA_HOLD"
        protocol.write_json(ROOT / "painter_qa.json", QA.report)
        if sp.project.is_open():
            sp.project.close()
        sp.project.open(str(ROOT / "Painter_synthetic.spp"))
        ready(connect_for_gui)
        return
    case, name, model = NAMES[QA.index]
    QA.case, QA.name, QA.model = case, name, ROOT / model
    QA.data = QA.maya["cases"][case]
    QA.report["cases"][case] = QA.record = {}
    if sp.project.is_open():
        sp.project.close()
    if case == "synthetic":
        sp.project.create(str(ROOT / "Synthetic_Wrong_Geometry.fbx"))
        ready(wrong_project)
    else:
        sp.project.create(str(QA.model))
        ready(first)


def connect_for_gui():
    vi_id_bridge.receiver.connect()
    started = time.monotonic()

    def wait_for_clown():
        if (ROOT / "gui_request_clown.json").is_file():
            sp.project.close()
            sp.project.open(str(ROOT / "Painter_clown.spp"))
            ready(vi_id_bridge.receiver.connect)
        elif time.monotonic() - started < 600:
            QtCore.QTimer.singleShot(500, lambda: guarded(wait_for_clown))

    wait_for_clown()


def texture():
    return sp.textureset.TextureSet.from_name(QA.name)


def root_and_groups():
    stack = texture().get_stack()
    roots = MOD.get_root_layer_nodes(stack)
    roots = [node for node in roots if node.get_name() == sync.ROOT_NAME and isinstance(node, MOD.GroupLayerNode)]
    assert len(roots) == 1, roots
    return roots[0], {node.get_name(): node for node in roots[0].sub_layers()}


def send(path, callback, expected="applied"):
    conn = protocol.connection(vi_id_bridge.receiver.root)
    request = protocol.submit(vi_id_bridge.receiver.root, path, conn)
    deadline = time.monotonic() + 55

    def check():
        reply_file = request / "reply.json"
        if reply_file.is_file():
            reply = protocol.read_json(reply_file)
            assert reply["status"] == expected, reply
            ready(callback, reply)
        elif time.monotonic() < deadline:
            QtCore.QTimer.singleShot(250, lambda: guarded(check))
        else:
            raise RuntimeError(f"Painter reply timed out for {QA.case}.")

    QtCore.QTimer.singleShot(250, lambda: guarded(check))


def wrong_project():
    vi_id_bridge.receiver.connect()
    initial = stack_snapshot()

    def rejected(reply):
        assert "unmatched geometry" in reply["message"], reply
        assert len(reply.get("faces", [])) == 2, reply
        assert stack_snapshot() == initial
        QA.record["wrong_project_same_texture_set_rejection"] = reply
        sp.project.close()
        sp.project.create(str(QA.model))
        ready(first)

    send(QA.data["initial"], rejected, "error")


def first():
    QA.record["texture_sets"] = [target.name() for target in sp.textureset.all_texture_sets()]
    initial, _ = protocol.load_bundle(QA.data["initial"])
    size = initial["resolution"]
    texture().set_resolution(sp.textureset.Resolution(size, size))
    sp.textureset.set_active_stack(texture().get_stack())
    vi_id_bridge.receiver.actions[0].trigger()
    if QA.case == "synthetic":
        foreign = MOD.insert_group(MOD.InsertPosition.from_textureset_stack(texture().get_stack()))
        foreign.set_name(sync.ROOT_NAME)

        def rejected(reply):
            assert "without VI ID Painter ownership" in reply["message"], reply
            assert texture().get_mesh_map_resource(sp.textureset.MeshMapUsage.ID) is None
            QA.record["foreign_group_conflict"] = reply["message"]
            MOD.delete_node(foreign)
            sp.textureset.set_active_stack(sp.textureset.TextureSet.from_name("VI_Independent").get_stack())
            ready(send, QA.data["initial"], got_initial)

        send(QA.data["initial"], rejected, "error")
    else:
        send(QA.data["initial"], got_initial)


def inspect_structure(bundle):
    manifest, colors = protocol.load_bundle(bundle)
    root, groups = root_and_groups()
    bound_map = texture().get_mesh_map_resource(sp.textureset.MeshMapUsage.ID)
    assert bound_map and manifest["sha256"] in bound_map.name, bound_map
    for item in colors:
        group = groups[item.name]
        assert isinstance(group, MOD.GroupLayerNode)
        assert group.get_mask_background() == BLACK
        native = [node for node in group.mask_effects() if isinstance(node, MOD.ColorSelectionEffectNode)]
        assert len(native) == 1, group
        params = native[0].get_parameters()
        assert sync.same_resource(params.id_mask, bound_map)
        assert sync.colors_match(params.colors, [item.rgb])
        fill = next(node for node in group.sub_layers() if isinstance(node, MOD.FillLayerNode))
        assert fill.active_channels == {BASE}
    return root, groups


def screenshots(kind, group):
    group.set_collapsed(False)
    MOD.set_selected_nodes([next(node for node in group.mask_effects() if isinstance(node, MOD.ColorSelectionEffectNode))])
    window = sp.ui.get_main_window()
    QtWidgets.QApplication.processEvents(QtCore.QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
    name = f"Painter_{QA.case}_{kind}"
    assert window.grab().save(str(ROOT / f"{name}.png"))
    screen = window.windowHandle().screen()
    screen.grabWindow(int(window.winId())).save(str(ROOT / f"{name}_native.png"))


def base_color_image(tag):
    output = ROOT / "Painter_Exports"
    output.mkdir(exist_ok=True)
    preset = "VI QA Base Color"
    path = f"VI_QA_{QA.case}_{tag}"
    settings = {"fileFormat": "png", "bitDepth": "8", "dithering": False}
    result = sp.export.export_project_textures({
        "exportPath": str(output), "exportShaderParams": False, "defaultExportPreset": preset,
        "exportPresets": [{"name": preset, "maps": [{
            "fileName": path, "parameters": settings,
            "channels": [dict(destChannel=channel, srcChannel=channel, srcMapType="documentMap",
                              srcMapName="basecolor") for channel in "RGB"],
        }]}],
        "exportList": [{"rootPath": str(texture().get_stack())}],
        "exportParameters": [{"parameters": {**settings, "paddingAlgorithm": "infinite"}}],
    })
    assert result.status == sp.export.ExportStatus.Success, result
    files = [Path(path) for paths in result.textures.values() for path in paths]
    assert len(files) == 1, files
    output_image = QtGui.QImage(str(files[0]))
    assert not output_image.isNull()
    if output_image.colorSpace().isValid():
        output_image = output_image.convertedToColorSpace(QtGui.QColorSpace(QtGui.QColorSpace.NamedColorSpace.SRgb))
    return output_image.convertToFormat(QtGui.QImage.Format.Format_RGBA8888)


def verify_interior(bundle):
    _, colors = protocol.load_bundle(bundle)
    result = base_color_image("BaseColor")
    reference = QtGui.QImage(QA.data["interior_reference"])
    reference = reference.convertToFormat(QtGui.QImage.Format.Format_RGBA8888)
    assert not reference.isNull() and reference.size() == result.size(), (reference.size(), result.size())
    expected, actual = bytes(reference.constBits()), bytes(result.constBits())
    counts = {bytes(item.rgb): {"name": item.name, "tested": 0, "mismatch": 0} for item in colors}
    for index in range(0, len(expected), 4):
        expected_rgb = expected[index:index + 3]
        row = counts.get(expected_rgb)
        if row is not None:
            row["tested"] += 1
            actual_rgb = actual[index:index + 3]
            if expected_rgb != actual_rgb and max(abs(a - b) for a, b in zip(expected_rgb, actual_rgb)) > 1:
                row["mismatch"] += 1
    QA.record["interior_texels"] = list(counts.values())
    assert all(row["tested"] > 0 and row["mismatch"] == 0 for row in counts.values()), counts


def got_initial(reply):
    QA.record["first_sync"] = reply
    manifest, _ = protocol.load_bundle(QA.data["initial"])
    notice = protocol.subpixel_warning(manifest)
    if notice:
        assert notice in reply["warnings"], reply
    root, groups = inspect_structure(QA.data["initial"])
    assert set(groups) == {"Skin", "Metal", "Fabric"}
    if QA.case == "synthetic":
        independent = sp.textureset.TextureSet.from_name("VI_Independent")
        assert independent.get_mesh_map_resource(sp.textureset.MeshMapUsage.ID) is None
        assert all(node.get_name() != sync.ROOT_NAME
                   for node in MOD.get_root_layer_nodes(independent.get_stack()))
        sp.textureset.set_active_stack(texture().get_stack())
        QA.record["other_texture_set_untouched"] = True
    verify_interior(QA.data["initial"])
    screenshots("initial", groups["Skin"])
    QA.root_uid = root.uid()
    QA.skin = groups["Skin"]
    QA.skin_uid = QA.skin.uid()
    QA.fill = next(node for node in QA.skin.sub_layers() if isinstance(node, MOD.FillLayerNode))
    QA.override = (195, 76, 91)
    QA.fill.set_source(BASE, sync.color(QA.override, sp.colormanagement.GenericColorSpace.sRGB))
    user_paint = MOD.insert_paint(MOD.InsertPosition.inside_node(QA.skin, MOD.NodeStack.Substack))
    user_paint.set_name("Artist Paint")
    QA.paint_uid = user_paint.uid()
    native = next(node for node in QA.skin.mask_effects() if isinstance(node, MOD.ColorSelectionEffectNode))
    mask_effect = MOD.insert_paint(MOD.InsertPosition.above_node(native))
    mask_effect.set_name("Artist Mask Paint")
    QA.mask_paint_uid = mask_effect.uid()
    if QA.use_brush:
        start_brush(user_paint, mask_effect)
    else:
        ready(exercise_rejections)


def settled(callback, *args):
    sp.project.execute_when_not_busy(
        lambda: QtCore.QTimer.singleShot(900, lambda: guarded(callback, *args))
    )


def viewport_layout(key):
    window = sp.ui.get_main_window()
    action = next((item for item in window.findChildren(QtGui.QAction) if item.isEnabled()
                   and any(shortcut.toString() == key for shortcut in item.shortcuts())), None)
    if action is not None:
        action.trigger()
    return window


def start_brush(material, mask):
    QA.brush_project = ROOT / f"P041_BRUSH_{QA.case}.spp"
    sp.project.save_as(str(QA.brush_project))
    window = viewport_layout("F3")
    window.raise_()
    window.activateWindow()

    def material_painted():
        request_brush("mask", mask, mask_painted)

    def mask_painted():
        vi_id_bridge.receiver.connect()
        capture_brush("before_update", exercise_rejections)

    settled(request_brush, "material", material, material_painted)


def request_brush(kind, layer, continuation):
    MOD.set_selected_nodes([layer])
    if isinstance(layer, MOD.LayerNode):
        MOD.set_selection_type(layer, MOD.SelectionType.Content)
    marker = ROOT / f"brush_{QA.case}_{kind}.done"
    protocol.write_json(ROOT / "painter_brush_request.json", {
        "case": QA.case, "step": kind, "project": QA.brush_project.name, "layer": layer.get_name(),
        "completion_marker": marker.name,
    })
    sp.logging.info(f"P04.1 QA: paint a visible {kind} stroke on {layer.get_name()} and signal the runner.")
    deadline = time.monotonic() + 600

    def check():
        if Path(sp.project.file_path() or "").resolve() != QA.brush_project.resolve():
            raise RuntimeError("The disposable brush QA project changed.")
        if marker.is_file():
            settled(continuation)
        elif time.monotonic() >= deadline:
            raise RuntimeError(f"Missing manual {kind} stroke for {QA.case}.")
        else:
            QtCore.QTimer.singleShot(400, lambda: guarded(check))

    check()


def exported_bytes(tag):
    image = base_color_image(tag)
    return bytes(image.constBits())


def paint_delta(enabled, disabled):
    assert len(enabled) == len(disabled)
    digest = hashlib.sha256()
    count = 0
    for index in range(0, len(enabled), 4):
        pixel = enabled[index:index + 4]
        if pixel != disabled[index:index + 4]:
            count += 1
            digest.update(index.to_bytes(4, "little") + pixel)
    return {"texels": count, "sha256": digest.hexdigest()}


def capture_brush(stage, continuation):
    root, groups = root_and_groups()
    skin = next(group for group in groups.values() if group.uid() == QA.skin_uid)
    material = next(node for node in skin.sub_layers() if node.uid() == QA.paint_uid)
    mask = next(node for node in skin.mask_effects() if node.uid() == QA.mask_paint_uid)
    siblings = [(node, node.is_visible()) for node in (
        *root.sub_layers(), *MOD.get_root_layer_nodes(texture().get_stack())
    ) if node.uid() not in (root.uid(), skin.uid())]
    for node, visible in siblings:
        if visible:
            node.set_visible(False)

    def both_visible():
        both = exported_bytes(f"{stage}_both")
        material.set_visible(False)
        settled(without_material, both)

    def without_material(both):
        only_mask = exported_bytes(f"{stage}_mask")
        material.set_visible(True)
        mask.set_visible(False)
        settled(without_mask, both, only_mask)

    def without_mask(both, only_mask):
        only_material = exported_bytes(f"{stage}_paint")
        mask.set_visible(True)
        for node, visible in siblings:
            if visible:
                node.set_visible(True)
        result = {"material": paint_delta(both, only_mask), "mask": paint_delta(both, only_material)}
        QA.record.setdefault("native_brush", {})[stage] = result
        assert all(value["texels"] > 0 for value in result.values()), result
        if stage != "before_update":
            assert result == QA.record["native_brush"]["before_update"], result
        settled(continuation)

    settled(both_visible)


def stack_snapshot():
    target = texture()
    mesh_map = target.get_mesh_map_resource(sp.textureset.MeshMapUsage.ID)
    metadata = sp.project.Metadata(sync.METADATA_CONTEXT).get(f"texture_{target.material_id}")

    def layer(node):
        state = [str(node.uid()), node.get_name(), node.is_visible()]
        if isinstance(node, MOD.GroupLayerNode):
            state.append([layer(child) for child in node.sub_layers()])
        if isinstance(node, MOD.FillLayerNode):
            state.append(sorted(channel.name for channel in node.active_channels))
            source = sync.fill_source(node)
            if source:
                state.append(tuple(source.get_color().sRGB))
        if isinstance(node, MOD.LayerNode) and node.has_mask():
            state.append([layer(effect) for effect in node.mask_effects()])
        if isinstance(node, MOD.ColorSelectionEffectNode):
            params = node.get_parameters()
            state.append((params.id_mask.url() if params.id_mask else None,
                          tuple(tuple(color.value_raw) for color in params.colors),
                          params.hardness, params.tolerance, params.output_value, params.background_color))
        return state

    roots = [layer(node) for node in MOD.get_root_layer_nodes(target.get_stack())]
    return mesh_map.url() if mesh_map else None, metadata, roots


def exercise_rejections():
    if QA.case != "synthetic":
        exercise_rollback()
        return
    initial = stack_snapshot()

    def uv_rejected(reply):
        assert "unmatched UVs" in reply["message"] and len(reply.get("faces", [])) == 2, reply
        assert stack_snapshot() == initial
        QA.record["uv_mismatch_rejection"] = reply
        exercise_rollback()

    def partial_rejected(reply):
        assert "face count 2 in Maya vs 3 in Painter" in reply["message"], reply
        assert stack_snapshot() == initial
        QA.record["partial_after_first_send_rejection"] = reply
        send(QA.data["wrong_uv"], uv_rejected, "error")

    send(QA.data["partial"], partial_rejected, "error")


class InjectedFailure(RuntimeError):
    pass


def exercise_rollback():
    initial = stack_snapshot()
    original_set_mask = sync.set_mask
    checkpoint = {}

    def injected(effect, previous, resource, rgb_list, initialize=False):
        original_set_mask(effect, previous, resource, rgb_list, initialize)
        if not initialize:
            current = stack_snapshot()
            checkpoint.update({"map_was_replaced": current[0] != initial[0],
                               "layers_were_modified": current[2] != initial[2]})
            raise InjectedFailure("QA fault after the first existing Color Selection was changed")

    sync.set_mask = injected
    try:
        sync.apply_bundle(QA.data["updated"])
    except InjectedFailure:
        pass
    else:
        raise AssertionError("The injected failure did not run.")
    finally:
        sync.set_mask = original_set_mask
    assert checkpoint and all(checkpoint.values())
    final = stack_snapshot()
    assert final[0] == initial[0], ("map", final[0], initial[0])
    assert final[1] == initial[1], ("metadata", final[1], initial[1])
    assert final[2] == initial[2], ("layers", final[2], initial[2])
    QA.record["rollback"] = dict(checkpoint, original_map=True, original_metadata=True, original_layers=True)
    ready(send, QA.data["updated"], got_update)


def assert_preservation(groups, skin_name):
    skin = groups[skin_name]
    assert skin.uid() == QA.skin_uid
    fills = [node for node in skin.sub_layers() if isinstance(node, MOD.FillLayerNode)]
    assert len(fills) == 1
    assert sync.colors_match([fills[0].get_source(BASE).get_color()], [QA.override]) or all(
        abs(actual - expected / 255) < 1e-5 for actual, expected in
        zip(fills[0].get_source(BASE).get_color().sRGB, QA.override)
    )
    assert any(isinstance(node, MOD.PaintLayerNode) and node.uid() == QA.paint_uid
               and node.get_name() == "Artist Paint" for node in skin.sub_layers())
    assert any(isinstance(node, MOD.PaintEffectNode) and node.uid() == QA.mask_paint_uid
               and node.get_name() == "Artist Mask Paint" for node in skin.mask_effects())
    assert not next(node for node in groups["Metal"].mask_effects()
                    if isinstance(node, MOD.ColorSelectionEffectNode)).get_parameters().colors


def got_update(reply):
    QA.record["update"] = reply
    root, groups = inspect_structure(QA.data["updated"])
    skin_name = "Skin Warm" if QA.case == "synthetic" else "Skin"
    assert root.uid() == QA.root_uid and len(groups) == 4
    assert_preservation(groups, skin_name)
    if QA.case == "synthetic":
        fabric = next(node for node in groups["Fabric"].sub_layers() if isinstance(node, MOD.FillLayerNode))
        rgb = fabric.get_source(BASE).get_color().sRGB
        assert all(abs(a - b / 255) <= 1e-5 for a, b in zip(rgb, (96, 71, 174))), rgb
    if QA.use_brush:
        capture_brush("after_update", save_updated)
    else:
        save_updated()


def save_updated():
    _, groups = root_and_groups()
    skin = next(group for group in groups.values() if group.uid() == QA.skin_uid)
    viewport_layout("F2")
    settled(screenshots_and_save, skin)


def screenshots_and_save(skin):
    screenshots("updated", skin)
    if QA.use_brush:
        QA.record["base_color_after_update"] = hashlib.sha256(exported_bytes("after_update_complete")).hexdigest()
    QA.spp = ROOT / f"Painter_{QA.case}.spp"
    sp.project.save_as(str(QA.spp))
    sp.project.close()
    sp.project.open(str(QA.spp))
    ready(reopened)


def reopened():
    root, groups = inspect_structure(QA.data["updated"])
    assert root.uid() == QA.root_uid
    assert_preservation(groups, "Skin Warm" if QA.case == "synthetic" else "Skin")
    QA.record["save_reopen"] = True
    if QA.use_brush:
        # Check the saved composition before toggling its layers for per-stroke evidence.
        reopened_hash = hashlib.sha256(exported_bytes("after_reopen_complete")).hexdigest()
        assert reopened_hash == QA.record["base_color_after_update"]
        QA.record["base_color_after_reopen"] = reopened_hash
        capture_brush("after_reopen", confirm_brush)
    else:
        repeat_after_reopen()


def confirm_brush():
    QA.record["artwork_pass"] = True
    repeat_after_reopen()


def repeat_after_reopen():
    vi_id_bridge.receiver.actions[0].trigger()
    send(QA.data["updated"], got_duplicate)


def got_duplicate(reply):
    assert reply["unchanged"] and reply["created"] == 0 and reply["updated_masks"] == 0, reply
    QA.record["repeat_sync_after_reopen"] = reply
    QA.record["pass"] = True
    QA.index += 1
    protocol.write_json(ROOT / "painter_qa.json", QA.report)
    start_case()


def start_plugin():
    QtCore.QTimer.singleShot(3500, lambda: guarded(run))


def close_plugin():
    pass
