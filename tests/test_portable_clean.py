"""Checks which aggregate counts or a successful Maya file open cannot prove."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from maya_toolkit import portable_clean as portable


class PortableContractTests(unittest.TestCase):
    def test_equal_material_counts_cannot_hide_swapped_faces(self):
        original = {"dag":{},"materials":{"red":{},"blue":{}},
                    "meshes":{"body":{"face_groups":["red","blue","blue"],"normals":[[0.,1.,0.]]}}}
        changed = deepcopy(original)
        changed["meshes"]["body"]["face_groups"] = ["blue","red","blue"]
        with self.assertRaisesRegex(ValueError,"face_groups"):
            portable.equivalent(original,changed)

    def test_parent_and_secondary_mesh_are_protected(self):
        original = {"dag":{"paths":["|root"]},"materials":{},
                    "meshes":{"shell":{"coordinates":{"parent_uuid":"root"}},"pin":{"uv":{"uv2":[0.1]}}}}
        for mutate in (lambda r: r["meshes"]["shell"]["coordinates"].update(parent_uuid="another"),
                       lambda r: r["meshes"]["pin"]["uv"]["uv2"].append(0.2),
                       lambda r: r["meshes"].pop("pin")):
            changed = deepcopy(original)
            mutate(changed)
            with self.assertRaises(ValueError):
                portable.equivalent(original,changed)

    def test_texture_names_are_derived_only_from_lowercase_sha256(self):
        for bad in ("../base.png","C:/images/a.png","//server/assets","a"*63,"F"*64,"a"*64+".png","a"*64+"\n"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError,"HOLD_TEXTURE_ID"):
                portable.image_name(bad)

    def test_ambiguous_file_node_fails_before_rebinding(self):
        graph = {"file":{"name":"same"},"sha256":"a"*64,"color_space":"sRGB"}
        with self.assertRaisesRegex(ValueError,"HOLD_AMBIGUOUS_FILE"):
            portable.bindings({"materials":{"first":graph,"second":dict(graph,sha256="b"*64)}})
