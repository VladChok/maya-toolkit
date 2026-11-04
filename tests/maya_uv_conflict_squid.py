"""Reproduce the recorded Squid case in disposable mayapy only. No licensed artwork in Git."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from maya_toolkit.mirror_texture_transfer import Settings
from maya_toolkit.mirror_texture_transfer.files import sha256
from maya_toolkit.mirror_texture_transfer import maya as adapter
from maya_toolkit.uv_conflict_inspector import inspect_scene


from maya_toolkit.agent_inspector.squid_recipe import FBX, PNG, repair_copy, check


def save(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)


def run(args):
    import maya.cmds as cmds
    check(cmds.about(batch=True), "Requires standalone Maya")
    check((sha256(args.mesh), sha256(args.texture)) == (FBX, PNG), "Unexpected fixture bytes")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    cmds.loadPlugin("fbxmaya", quiet=True)
    cmds.file(str(args.mesh.resolve()), i=True, type="FBX", executeScriptNodes=False)
    src, dst = "squid_leg_r", "squid_leg_l"
    opts = Settings(exact_crossing_pair=True)
    grids = [(512, 512), (2048, 2048)]
    baseline = adapter.prepare(src, dst, args.texture, out/"Original_Diagnostic", settings=opts)
    blocked = json.loads((baseline/"Transfer_Report.json").read_text())
    check(blocked["issues"][0]["code"] == "OVERLAPPING_UV" and not list(baseline.glob("*.png")),
          "Original must be blocked even with exact symmetry proof")
    initial = inspect_scene(src, dst, args.texture, settings=opts, comparison_sizes=grids)
    save(out/"UV_Conflict_Original.json", initial)
    overlaps = [v for v in initial["overlaps"] if v["scope"] == "target"]
    check([v["triangles"] for v in overlaps] == [[680, 881], [681, 881], [881, 886]], "Unexpected overlap IDs")
    check([v["shared_centers"] for v in overlaps] == [0, 0, 2] and
          overlaps[-1]["conflicting_write_centers"] == 1, "Unexpected write conflict")

    fixed_scene = out/"Squid_UV_Repaired.mb"
    repair = repair_copy(src, dst, args.mesh, args.texture, fixed_scene)
    preview = adapter.prepare(src, dst, args.texture, out/"Preview", settings=opts)
    transfer = json.loads((preview/"Transfer_Report.json").read_text())
    check(transfer["status"] == "READY_FOR_REVIEW", str(transfer["issues"]))
    actual = inspect_scene(src, dst, args.texture, settings=opts, candidate_path=preview/"BaseColor_Preview.png")
    save(out/"UV_Conflict_Repaired.json", actual)
    check(actual["status"] == "INSPECTED" and actual["writes"]["protected_filter"] == 0, "Unsafe writes")
    check(actual["sampling"]["multi_owner_centers_including_edges"] == 0, "Unexpected multiple writes")
    unpadded = inspect_scene(src, dst, args.texture, settings=Settings(exact_crossing_pair=True, padding=0))
    padding_comparison = {str(rep["padding"]): {k: rep["sampling"][k] for k in
                          ("possible_gutter", "gutter_in_protected_filter", "target_filter_outside_surface_and_gutter")}
                          for rep in (unpadded, actual)}
    check((sha256(args.mesh), sha256(args.texture)) == (FBX, PNG), "Original files changed")
    save(out/"Repair_Evidence.json", dict(maya_api=cmds.about(apiVersion=True), source_fbx_sha256=FBX,
        source_png_sha256=PNG, fixed_scene_sha256=sha256(fixed_scene), originals_rehashed_unchanged=True,
        **repair, metrics=transfer["metrics"], symmetry=transfer["symmetry"],
        padding_comparison=padding_comparison,
        writes=actual["writes"], candidate_sha256=actual["candidate_sha256"],
        visual_qa="PENDING", production="NOT_READY"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("mesh", "texture", "output"):
        parser.add_argument("--"+key, required=True, type=Path)
    args = parser.parse_args()
    import maya.standalone
    maya.standalone.initialize(name="python")
    try:
        run(args)
    finally:
        maya.standalone.uninitialize()
