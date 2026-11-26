"""Temporary Painter startup plugin for the VI ID Painter QA projects."""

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


def guarded(callback, *args):
    try:
        callback(*args)
    except Exception:
        QA.report["error"] = traceback.format_exc()
        protocol.write_json(ROOT / "painter_qa.json", QA.report)


def ready(callback, *args):
    sp.project.execute_when_not_busy(lambda: guarded(callback, *args))


def run():
    QA.report = {"painter": sp.application.version(), "api": sp.__version__, "cases": {}}
    QA.maya = protocol.read_json(ROOT / "maya_qa.json")
    sp.ui.show_main_window()
    window = sp.ui.get_main_window()
    window.resize(1460, 870)
    start_case()


def start_case():
    if QA.index == len(NAMES):
        QA.report["pass"] = True
        protocol.write_json(ROOT / "painter_qa.json", QA.report)
        if sp.project.is_open():
            sp.project.close()
        sp.project.open(str(ROOT / "Painter_synthetic.spp"))
        ready(vi_id_bridge.receiver.connect)
        return
    case, name, model = NAMES[QA.index]
    if not QA.maya["cases"].get(case, {}).get("pass"):
        QA.index += 1
        return start_case()
    QA.case, QA.name, QA.model = case, name, ROOT / model
    QA.data = QA.maya["cases"][case]
    QA.report["cases"][case] = QA.record = {}
    if sp.project.is_open():
        sp.project.close()
    sp.project.create(str(QA.model))
    ready(first)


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


def first():
    QA.record["texture_sets"] = [target.name() for target in sp.textureset.all_texture_sets()]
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


def color_at(image, u, v):
    position = int(image.width() * u), int(image.height() * (1 - v))
    return image.pixelColor(*position).getRgb()[:3]


def export_base_color(bundle):
    output = ROOT / "Painter_Exports"
    output.mkdir(exist_ok=True)
    preset = "VI QA Base Color"
    path = f"VI_QA_{QA.case}_BaseColor"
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
    id_image = QtGui.QImage(str(Path(bundle) / protocol.PNG_NAME))
    assert not output_image.isNull() and not id_image.isNull()
    if output_image.colorSpace().isValid():
        output_image = output_image.convertedToColorSpace(QtGui.QColorSpace(QtGui.QColorSpace.NamedColorSpace.SRgb))
    if QA.case == "synthetic":
        values = [(color_at(id_image, u, 0.5), color_at(output_image, u, 0.5)) for u in (0.19, 0.46, 0.79)]
        QA.record["painter_output_rgb_samples"] = values
        assert all(max(abs(a - b) for a, b in zip(expected, actual)) <= 1 for expected, actual in values), values
    else:
        _, colors = protocol.load_bundle(bundle)
        expected = {color.rgb for color in colors}
        counts = {color.rgb: 0 for color in colors}
        for y in range(1, 128):
            for x in range(1, 128):
                uv = x / 128, y / 128
                source = color_at(id_image, *uv)
                if source in expected:
                    actual = color_at(output_image, *uv)
                    counts[source] += max(abs(a - b) for a, b in zip(source, actual)) <= 1
        QA.record["painter_matching_texels"] = {str(key): value for key, value in counts.items()}
        assert all(counts.values()), counts


def got_initial(reply):
    QA.record["first_sync"] = reply
    root, groups = inspect_structure(QA.data["initial"])
    assert set(groups) == {"Skin", "Metal", "Fabric"}
    if QA.case == "synthetic":
        independent = sp.textureset.TextureSet.from_name("VI_Independent")
        assert independent.get_mesh_map_resource(sp.textureset.MeshMapUsage.ID) is None
        assert all(node.get_name() != sync.ROOT_NAME
                   for node in MOD.get_root_layer_nodes(independent.get_stack()))
        sp.textureset.set_active_stack(texture().get_stack())
        QA.record["other_texture_set_untouched"] = True
    export_base_color(QA.data["initial"])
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
    mask_effect = MOD.insert_paint(MOD.InsertPosition.below_node(native))
    mask_effect.set_name("Artist Mask Paint")
    QA.mask_paint_uid = mask_effect.uid()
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
    screenshots("updated", groups[skin_name])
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
