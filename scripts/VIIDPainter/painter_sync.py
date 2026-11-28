"""Update native Color Selection effects in a Painter project."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import substance_painter as sp

from . import surface
from .protocol import Conflict, PNG_NAME, SURFACE_NAME, load_bundle, subpixel_warning


ROOT_NAME = "VI MATERIALS"
METADATA_CONTEXT = "VladChok.VIIdPainter.v1"
FILL_NAME = "Base Color"


def color(rgb, space):
    return sp.colormanagement.Color(*(channel / 255 for channel in rgb), color_space=space)


def colors_match(actual, expected):
    return len(actual) == len(expected) and all(
        all(abs(channel - byte / 255) < 1e-5 for channel, byte in zip(sample.value_raw, rgb))
        for sample, rgb in zip(actual, expected)
    )


def same_resource(first, second):
    if first is None or second is None:
        return first is second
    return (first.context == second.context and first.name == second.name
            and (not first.version or not second.version or first.version == second.version))


def resource_matches(resource, record):
    return resource is not None and resource.name == record["name"] and (
        not resource.version or not record["version"] or record["version"] == resource.version
    ) and resource.context == sp.resource.ResourceID.from_project(resource.name).context


def get_map(directory, checksum):
    # Each distinct image is embedded as a distinct versioned resource.
    name = "VI_ColorID_" + checksum
    existing = [res for res in sp.resource.list_project_resources() if res.name == name]
    if len(existing) > 1:
        raise Conflict("Several project resources share the same VI ID map name.")
    if existing:
        return existing[0]
    return sp.resource.import_project_resource(str(Path(directory) / PNG_NAME),
                                               sp.resource.Usage.TEXTURE, name=name).identifier()


def get_owned(nodes, uid, kind, description):
    node = next((node for node in nodes if str(node.uid()) == uid and isinstance(node, kind)), None)
    if node is None:
        raise Conflict(f"{description} was deleted, moved or replaced. Restore it before synchronizing.")
    return node


def fill_source(fill):
    base = sp.layerstack.ChannelType.BaseColor
    if fill.active_channels == {base} and fill.source_mode == sp.source.SourceMode.Split:
        source = fill.get_source(base)
        if isinstance(source, sp.source.SourceUniformColor):
            return source
    return None


def create_id(root, item):
    ls = sp.layerstack
    group = ls.insert_group(ls.InsertPosition.inside_node(root, ls.NodeStack.Substack))
    group.set_name(item.name)
    group.add_mask(ls.MaskBackground.Black)
    effect = ls.insert_color_selection_effect(ls.InsertPosition.inside_node(group, ls.NodeStack.Mask))
    fill = ls.insert_fill(ls.InsertPosition.inside_node(group, ls.NodeStack.Substack))
    fill.set_name(FILL_NAME)
    fill.active_channels = {ls.ChannelType.BaseColor}
    fill.set_source(ls.ChannelType.BaseColor, color(item.rgb, sp.colormanagement.GenericColorSpace.sRGB))
    return group, effect, fill


def verify_surface(directory, manifest, texture, textures):
    name = str(texture.name)
    # BaseMesh exports the original material name, even after a Texture Set rename.
    original = str(texture.original_name)
    if sum(str(item.original_name) == original for item in textures) != 1:
        raise Conflict(f"The Painter BaseMesh material for {name!r} is ambiguous.")
    expected = surface.read(Path(directory) / SURFACE_NAME, manifest["surface"]["faces"])
    with TemporaryDirectory(prefix="VI-ID-BaseMesh-") as temporary:
        mesh = Path(temporary) / "base.obj"
        try:
            result = sp.export.export_mesh(str(mesh), sp.export.MeshExportOption.BaseMesh)
            if result.status != sp.export.ExportStatus.Success or not mesh.is_file():
                raise ValueError(result.message or str(result.status))
            actual = surface.read_obj(mesh, original)
        except (AttributeError, OSError, RuntimeError, ValueError) as error:
            raise Conflict(f"Painter could not verify geometry and UVs for {name!r}: {error}") from error
    surface.require_match(expected, actual, name)


def apply_bundle(directory):
    """Apply one manifest to the exactly named, non-layered Texture Set."""
    manifest, colors = load_bundle(directory)
    if not sp.project.is_open() or sp.project.is_busy():
        raise Conflict("Wait for the target Painter project to finish loading.")
    ls = sp.layerstack
    ts = sp.textureset
    name = manifest["texture_set"]
    textures = ts.all_texture_sets()
    matches = [texture for texture in textures if texture.name() == name]
    if len(matches) != 1:
        raise Conflict(f"Expected exactly one Painter Texture Set named {name!r}.")
    texture = matches[0]
    if texture.is_layered_material() or any(tile.u != 0 or tile.v != 0 for tile in texture.all_uv_tiles()):
        raise Conflict("The receiving Texture Set must use one regular UV tile (1001).")
    stack = texture.get_stack()
    if not stack.has_channel(ls.ChannelType.BaseColor):
        raise Conflict(f"Texture Set {name!r} has no Base Color channel.")
    verify_surface(directory, manifest, texture, textures)
    metadata = sp.project.Metadata(METADATA_CONTEXT)
    key = "texture_" + str(texture.material_id)
    stored = metadata.get(key)
    roots = ls.get_root_layer_nodes(stack)
    previous_map = texture.get_mesh_map_resource(ts.MeshMapUsage.ID)
    source = manifest["source"]
    ids = {item.id: item for item in colors}
    notice = subpixel_warning(manifest)
    warnings = [notice] if notice else []
    root = None
    existing = {}
    by_name = {}

    if stored:
        if stored["source"] != source:
            raise Conflict(f"{name!r} is linked to a different Maya scene or material.")
        if not resource_matches(previous_map, stored["resource"]):
            raise Conflict(f"The ID mesh map of {name!r} changed in Painter. Restore the VI ID map.")
        root = get_owned(roots, stored["root"], ls.GroupLayerNode, "The VI MATERIALS group")
        if root.get_name() != ROOT_NAME:
            warnings.append("Preserved the renamed VI MATERIALS group.")
        children = root.sub_layers()
        for node in children:
            by_name.setdefault(node.get_name().casefold(), set()).add(str(node.uid()))
        for color_id, record in stored["ids"].items():
            group = get_owned(children, record["group"], ls.GroupLayerNode,
                              f"The {record['name']} group")
            if not group.has_mask() or group.get_mask_background() != ls.MaskBackground.Black:
                raise Conflict(f"{group.get_name()!r}: the managed black mask was changed.")
            effect = get_owned(group.mask_effects(), record["effect"], ls.ColorSelectionEffectNode,
                               f"The {group.get_name()} Color Selection effect")
            params = effect.get_parameters()
            previous_rgb = [record["rgb"]] if record["active"] else []
            if not same_resource(params.id_mask, previous_map) or not colors_match(params.colors, previous_rgb):
                raise Conflict(f"{group.get_name()!r}: the managed Color Selection colors or resource were edited.")
            fill = next((node for node in group.sub_layers() if str(node.uid()) == record["fill"]
                         and isinstance(node, ls.FillLayerNode)), None)
            if fill is None:
                warnings.append(f"{group.get_name()}: preserved the removed or moved Base Color fill.")
            existing[color_id] = group, effect, params, fill
    else:
        if previous_map is not None:
            raise Conflict(f"{name!r} already has an ID mesh map. Remove it on a project copy to link VI ID Painter.")
        if any(node.get_name().casefold() == ROOT_NAME.casefold() for node in roots):
            raise Conflict("A layer named VI MATERIALS already exists without VI ID Painter ownership.")

    for item in colors:
        previous = existing.get(item.id)
        actual_name = previous[0].get_name() if previous else None
        can_rename = not previous or actual_name == stored["ids"][item.id]["name"]
        if previous and not can_rename:
            warnings.append(f"{item.name}: preserved the renamed folder {actual_name!r}.")
        elif can_rename:
            colliders = by_name.get(item.name.casefold(), set())
            if colliders - ({str(previous[0].uid())} if previous else set()):
                raise Conflict(f"A different layer already uses the name {item.name!r} inside VI MATERIALS.")

    new_map = get_map(directory, manifest["sha256"])
    new_state = deepcopy(stored) if stored else {"source": source, "root": None, "ids": {}}
    new_state["resource"] = {"name": new_map.name, "version": new_map.version or ""}
    names_to_update = []
    sources_to_update = []
    masks_to_update = []
    new_ids = []
    retired = []
    for item in colors:
        if item.id not in existing:
            new_ids.append(item)
            continue
        group, effect, params, fill = existing[item.id]
        entry = new_state["ids"][item.id]
        if group.get_name() == entry["name"] and item.name != entry["name"]:
            names_to_update.append((group, entry["name"], item.name))
            entry["name"] = item.name
        if entry["rgb"] != list(item.rgb) and fill is not None:
            uniform_source = fill_source(fill)
            old_color = uniform_source.get_color() if uniform_source else None
            matches_rgb = old_color and all(
                abs(value - byte / 255) < 1e-5 for value, byte in zip(old_color.sRGB, entry["fill_rgb"])
            )
            if matches_rgb:
                sources_to_update.append((uniform_source, old_color, item.rgb))
                entry["fill_rgb"] = list(item.rgb)
            else:
                warnings.append(f"{group.get_name()}: preserved the customized Base Color fill.")
        if not entry["active"] or entry["rgb"] != list(item.rgb) or not same_resource(params.id_mask, new_map):
            masks_to_update.append((effect, params, [item.rgb]))
        entry["rgb"] = list(item.rgb)
        entry["active"] = True

    for color_id, (group, effect, params, _) in existing.items():
        if color_id in ids:
            continue
        entry = new_state["ids"][color_id]
        if entry["active"]:
            retired.append(group.get_name())
        if entry["active"] or not same_resource(params.id_mask, new_map):
            masks_to_update.append((effect, params, []))
        entry["active"] = False
    if retired:
        warnings.append("Kept folders and cleared Color Selection for unused IDs: " + ", ".join(retired))

    map_changed = not same_resource(previous_map, new_map)
    if not (map_changed or new_ids or names_to_update or sources_to_update or masks_to_update):
        return {"texture_set": name, "created": 0, "updated_masks": 0,
                "unchanged": True, "warnings": warnings}

    rollback = []
    with ls.ScopedModification("Synchronize VI Color IDs"):
        try:
            if map_changed:
                rollback.append(lambda: texture.set_mesh_map_resource(ts.MeshMapUsage.ID, previous_map))
                texture.set_mesh_map_resource(ts.MeshMapUsage.ID, new_map)
            if root is None:
                root = ls.insert_group(ls.InsertPosition.from_textureset_stack(stack))
                rollback.append(lambda: ls.delete_node(root))
                root.set_name(ROOT_NAME)
                new_state["root"] = str(root.uid())
            original_uids = {node.uid() for node in root.sub_layers()}
            rollback.append(lambda: delete_new_children(root, original_uids))
            for item in new_ids:
                group, effect, fill = create_id(root, item)
                set_mask(effect, effect.get_parameters(), new_map, [item.rgb], initialize=True)
                new_state["ids"][item.id] = {
                    "group": str(group.uid()), "effect": str(effect.uid()), "fill": str(fill.uid()),
                    "name": item.name, "rgb": list(item.rgb), "fill_rgb": list(item.rgb), "active": True,
                }
            for group, old_name, new_name in names_to_update:
                rollback.append(lambda group=group, old_name=old_name: group.set_name(old_name))
                group.set_name(new_name)
            for uniform, old_color, rgb in sources_to_update:
                rollback.append(lambda uniform=uniform, old_color=old_color: uniform.set_color(old_color))
                uniform.set_color(color(rgb, sp.colormanagement.GenericColorSpace.sRGB))
            for effect, params, rgb_list in masks_to_update:
                rollback.append(lambda effect=effect, params=params: effect.set_parameters(params))
                set_mask(effect, params, new_map, rgb_list)
            metadata.set(key, new_state)
        except Exception as error:
            failures = []
            for restore in reversed(rollback):
                try:
                    restore()
                except Exception as cleanup_error:
                    failures.append(str(cleanup_error))
            if failures:
                raise RuntimeError("Painter rollback was incomplete: " + " | ".join(failures)) from error
            raise
    return {"texture_set": name, "created": len(new_ids), "updated_masks": len(masks_to_update),
            "unchanged": False, "warnings": warnings}


def delete_new_children(root, original_uids):
    for node in root.sub_layers():
        if node.uid() not in original_uids:
            sp.layerstack.delete_node(node)


def set_mask(effect, previous, resource, rgb_list, initialize=False):
    ls = sp.layerstack
    space = sp.colormanagement.GenericColorSpace.Raw
    params = ls.ColorSelectionEffectParams(
        resource,
        1.0 if initialize else previous.output_value,
        1.0 if initialize else previous.hardness,
        0.001 if initialize else previous.tolerance,
        ls.ColorSelectionBackgroundColor.Black if initialize else previous.background_color,
        [color(rgb, space) for rgb in rgb_list],
    )
    effect.set_parameters(params)
