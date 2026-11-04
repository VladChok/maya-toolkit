"""Host-independent guards on shared native scene evidence; live cases use the QA harness."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from maya_toolkit import clean_handoff as hand


class NativeEquivalenceTests(unittest.TestCase):
    def setUp(self):
        self.before = dict(coordinates={"world_matrix":[1,0,0,1],"bounds":[0,0,0,1,2,1]},
                           material={"face_sg_uuids":["sg1","sg1"],"sha256":"a"*64,"color_space":"sRGB"},
                           uv={"map1":{"corner_indices":[0,1,2]}}, normals=[[0,1,0]], normal_locks=[True])

    def test_small_binary32_normal_readback_has_no_effect_on_other_checks(self):
        reopened = deepcopy(self.before)
        reopened["normals"][0][0] = 2.14e-8
        hand.assert_equal(self.before,reopened)
        reopened["coordinates"]["world_matrix"][1] = 1e-12
        with self.assertRaisesRegex(ValueError,"coordinates"):
            hand.assert_equal(self.before,reopened)

    def test_normal_direction_lock_and_indices(self):
        for field,value in (("normals",[[0,.99999,0]]),("normals",[[0,1,float("nan")]]),
                            ("normal_locks",[False]),("uv",{"map1":{"corner_indices":[1,0,2]}})):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError,"MISMATCH"):
                hand.assert_equal(self.before,self.before|{field:value})

    def test_face_assignment_color_space_and_digest_are_independent(self):
        for field,value in (("face_sg_uuids",["sg1","sg2"]),("color_space","Raw"),("sha256","b"*64)):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError,"material"):
                hand.assert_equal(self.before,self.before|{"material":self.before["material"]|{field:value}})

    def test_missing_or_new_metadata_does_not_pass(self):
        changed = deepcopy(self.before)
        del changed["uv"]
        with self.assertRaises(ValueError):
            hand.assert_equal(self.before,changed)
        with self.assertRaises(ValueError):
            hand.assert_equal(self.before,self.before|{"other_graph":True})
