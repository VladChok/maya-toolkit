"""MAYA-025 regressions. All coordinates in reports use a top-left pixel origin."""
from dataclasses import replace
import unittest
import numpy as np
from test_mirror_texture_transfer import fixture
from maya_toolkit.mirror_texture_transfer import Settings, Plane, transfer
from maya_toolkit.mirror_texture_transfer.geometry import Diagnostic, correspondence
from maya_toolkit.uv_conflict_inspector import inspect, _support, _shells


class InspectionTests(unittest.TestCase):
    def setUp(self):
        self.s, self.t, self.image = fixture()

    def report(self, t=None, protected=(), **kw):
        return inspect(self.s, t or self.t, protected, self.image, atlas_complete=True, **kw)

    def test_default_inspection_is_read_only(self):
        before = self.image.copy()
        fingerprints = [m.fingerprint() for m in (self.s, self.t)]
        report = self.report()
        self.assertEqual(report["status"], "INSPECTED")
        self.assertEqual(report["target_shells"]["count"], 4)
        self.assertEqual(report["target_shells"]["boundary_edges"], 12)
        self.assertEqual(fingerprints, [m.fingerprint() for m in (self.s, self.t)])
        np.testing.assert_array_equal(before, self.image)

    def test_boundaries_join_only_continuous_mesh_edges(self):
        ids = self.t.triangles[:2]
        uv = np.array([[[.1,.1],[.5,.1],[.1,.5]], [[.1,.1],[.1,.0],[.5,.1]]])
        mesh = replace(self.t, triangles=ids, uv=uv)
        self.assertEqual(_shells(mesh)[2]["count"], 1)
        self.assertEqual(_shells(mesh)[2]["boundary_edges"], 4)
        uv[1, 0] += .001
        self.assertEqual(_shells(replace(mesh, uv=uv))[2]["count"], 2)

    def test_subtexel_is_not_a_permission_and_resolution_matters(self):
        uv = self.t.uv.copy()
        uv[0] = uv[1] = np.array([[80.01,80.01],[80.47,80.01],[80.01,80.47]])/128
        t = replace(self.t, uv=uv)
        rep = self.report(t, comparison_sizes=[(512,512)])
        pair = next(p for p in rep["overlaps"] if p["scope"] == "target")
        self.assertEqual(pair["shared_centers"], 0)
        self.assertGreater(pair["shared_bilinear_support_texels"], 0)
        self.assertGreater(pair["resolution_comparison"][0]["shared_centers"], 0)
        self.assertEqual(rep["status"], "ISSUES_FOUND")
        self.assertEqual(transfer(self.s,t,(),self.image,atlas_complete=True).report["issues"][0]["code"], "OVERLAPPING_UV")

    def test_overlapping_geometry_conflicting_colors_and_equal_colors_both_refused(self):
        uv = self.t.uv.copy()
        uv[1] = uv[0]
        t = replace(self.t, uv=uv)
        pair = self.report(t)["overlaps"][0]
        self.assertGreater(pair["conflicting_write_centers"], 0)
        self.assertEqual(pair["witnesses"][0]["kind"], "write_center")
        self.image[:] = 127
        report = self.report(t)
        self.assertEqual(report["overlaps"][0]["conflicting_write_centers"], 0)
        self.assertEqual(report["status"], "ISSUES_FOUND")

    def test_zero_area_edge_multiple_write_is_reported(self):
        uv = self.t.uv.copy()
        tri = np.array([[80.5,80.5],[90.5,80.5],[80.5,90.5]])/128
        uv[0] = tri
        uv[1] = [[tri[0,0],tri[0,1]],[tri[1,0],tri[1,1]],[tri[0,0],70.5/128]]
        rep = self.report(replace(self.t, uv=uv))
        self.assertFalse(rep["overlaps"])
        self.assertGreater(rep["duplicate_writes"]["unequal_centers"], 0)
        self.assertIn("UNRESOLVED_SHARED_WRITE", [i["code"] for i in rep["issues"]])

    def test_cross_region_overlaps_are_always_protected(self):
        rep = self.report(replace(self.t, uv=self.s.uv))
        self.assertIn("target_vs_source", {p["scope"] for p in rep["overlaps"]})
        rep = self.report(protected=(replace(self.t,name="neighbor"),))
        self.assertIn("target_vs_protected", {p["scope"] for p in rep["overlaps"]})
        self.assertGreater(rep["sampling"]["protected_shared_centers"], 0)

    def test_sampling_support_detects_sliver_without_center(self):
        tri = np.array([[1.82,1.82],[1.96,1.82],[1.82,1.96]])
        x, y = _support(tri,4,3)
        self.assertEqual(set(zip(x,y)), {(1,1),(2,1),(1,2),(2,2)})

    def test_guard_checks_real_read_footprint_not_just_centers(self):
        neighbor = replace(self.s, uv=self.s.uv.copy(), name="neighbor")
        uv = neighbor.uv.copy()
        uv[0] = np.array([[88.82,70.82],[88.96,70.82],[88.82,70.96]])/[128,-128]+[0,1]
        neighbor = replace(neighbor, uv=uv)
        cand = self.image.copy()
        cand[70,88,0] ^= 1
        rep = self.report(protected=(neighbor,), candidate=cand)
        self.assertEqual(rep["writes"]["protected_centers"], 0)
        self.assertEqual(rep["writes"]["protected_filter"], 1)

    def test_padding_variants_and_outside_writes(self):
        zero = self.report(settings=Settings(padding=0))
        padded = self.report()
        self.assertEqual(zero["sampling"]["possible_gutter"], 0)
        self.assertGreater(padded["sampling"]["possible_gutter"], 0)
        candidate = self.image.copy()
        candidate[0,0] = 0
        rep = self.report(candidate=candidate)
        self.assertEqual(rep["writes"]["outside_scope"], 1)
        self.assertEqual(rep["writes"]["alpha"], 1)

    def test_degenerate_uv_has_ids_and_no_clearance(self):
        uv = self.t.uv.copy()
        uv[0,1] = uv[0,0]
        rep = self.report(replace(self.t, uv=uv))
        self.assertEqual(rep["status"], "DIAGNOSTIC")
        self.assertEqual(rep["issues"][0]["details"]["triangles"], [0])

    def test_incomplete_scope_and_resource_limits_fail_closed(self):
        self.assertEqual(inspect(self.s,self.t,(),self.image)["status"], "DIAGNOSTIC")
        self.assertEqual(self.report(settings=Settings(max_uv_pairs=1))["issues"][0]["code"], "RESOURCE_LIMIT")
        self.assertEqual(self.report(comparison_sizes=[(4096,4096)])["status"], "DIAGNOSTIC")

    def test_missing_mapping_retains_uv_analysis_and_blocks_agent(self):
        points = self.t.vertices.copy()
        points[0,0] += .02
        rep = self.report(replace(self.t, vertices=points))
        self.assertEqual(rep["status"], "ISSUES_FOUND")
        self.assertIn("target_shells", rep)
        self.assertIn("COLOR_CORRESPONDENCE_UNAVAILABLE", [i["code"] for i in rep["issues"]])

    def test_exact_crossing_pair_is_opt_in_and_requires_exact_geometry(self):
        pts = self.s.vertices.copy()
        pts[1,0] = .0001
        s = replace(self.s, vertices=pts)
        t = replace(self.t, vertices=pts*[-1,1,1])
        plane = Plane((1,0,0),0)
        with self.assertRaises(Diagnostic):
            correspondence(s,t,Settings(),plane)
        opts = Settings(exact_crossing_pair=True)
        self.assertTrue(correspondence(s,t,opts,plane)[1]["exact_single_tip_proof"])
        perturbed = t.vertices.copy()
        perturbed[0,1] += 1e-12
        with self.assertRaises(Diagnostic) as failed:
            correspondence(s,replace(t,vertices=perturbed),opts,plane)
        self.assertEqual(failed.exception.issue["code"], "INEXACT_CROSSING_PAIR")
        pts[1,0] = .1
        with self.assertRaises(Diagnostic):
            correspondence(replace(s,vertices=pts),replace(t,vertices=pts*[-1,1,1]),opts,plane)

    def test_uv_overlap_still_blocks_exact_symmetry_proof(self):
        t = replace(self.t, uv=np.repeat(self.t.uv[:1],len(self.t.uv),axis=0))
        result = transfer(self.s,t,(),self.image,settings=Settings(exact_crossing_pair=True),atlas_complete=True)
        self.assertIsNone(result.image)
        self.assertEqual(result.report["issues"][0]["code"],"OVERLAPPING_UV")
