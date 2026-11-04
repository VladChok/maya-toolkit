"""Regression cases for the offline visual repeat release gate."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import visual_repeat_gate as gate


class RepeatGateTests(unittest.TestCase):
    def setUp(self):
        self.refs = [Path("first"),Path("second"),Path("third")]
        self.candidate = Path("candidate")
        self.ids = ["first","second","third"]
        self.values = {"first":[1,8],"second":[2,8],"third":[3,8],"candidate":[2,8]}
        self.mode = "textured"
        self.state = "original"

    def run_gate(self):
        def verified(path):
            frame = dict(mode=self.mode,sha256=path.name,path="frame.png")
            return dict(package_id=path.name,scene=self.state if path==self.candidate else "original",
                        images={"frame":frame}), {"frame":path}
        def decode(path, expected):
            return np.array(self.values[path.name],dtype="<u4"), ("RGBA",{})
        with patch.object(gate,"verified_run",side_effect=verified), patch.object(gate,"decoded",side_effect=decode):
            return gate.compare(self.refs,self.candidate,self.ids)

    def test_known_values_are_specific_to_the_coordinate(self):
        self.assertEqual(self.run_gate()["status"],"WITHIN_REFERENCE_OBSERVATIONS")
        self.values["candidate"] = [8,8]
        self.assertEqual(self.run_gate()["unseen_pixels"],{"frame":1})

    def test_channel_combinations_must_have_been_observed_together(self):
        self.values.update(first=[0xff000010,8],second=[0xff002000,8],third=[0xff000000,8],candidate=[0xff002010,8])
        self.assertEqual(self.run_gate()["status"],"REVIEW")
        self.values["candidate"] = [0xfe000010,8]
        self.assertEqual(self.run_gate()["status"],"REVIEW")

    def test_changed_state_lock_and_structural_references_are_rejected(self):
        self.state="different"
        with self.assertRaisesRegex(ValueError,"state"): self.run_gate()
        self.state="original"
        self.mode="material_id"
        with self.assertRaisesRegex(ValueError,"Structural"): self.run_gate()
        self.ids.reverse()
        with self.assertRaisesRegex(ValueError,"lock"): self.run_gate()

    def test_bound_decode_rechecks_the_actual_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"frame.png"
            path.write_bytes(b"replaced")
            with self.assertRaisesRegex(ValueError,"changed"):gate.decoded(path,"old")
