"""Headless regressions for geometry, protection, diagnostics and file lifecycle."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import tempfile
import os
import subprocess
import unittest
import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from maya_toolkit.mirror_texture_transfer import Mesh,Plane,Settings,transfer
from maya_toolkit.mirror_texture_transfer.geometry import Diagnostic
from maya_toolkit.mirror_texture_transfer.transfer import uv_mask,raster,sample
from maya_toolkit.mirror_texture_transfer.files import read_png,write_preview,publish,sha256


def fixture():
    vertices=np.array([[-2,0,0],[-1,0,0],[-2,1,0],[-2,0,1]],float)
    triangles=np.array([[0,2,1],[0,1,3],[0,3,2],[1,2,3]])
    uv=np.array([[[.04,.04],[.20,.04],[.04,.20]],[[.28,.04],[.44,.04],[.28,.20]],
                 [[.04,.28],[.20,.28],[.04,.44]],[[.28,.28],[.44,.28],[.28,.44]]])
    source=Mesh("source",vertices,triangles,uv,("atlas",)*4)
    target_vertices=vertices.copy();target_vertices[:,0]*=-1
    target=Mesh("target",target_vertices,triangles[:,[0,2,1]],uv[:,[0,2,1],::-1]+.5,("atlas",)*4)
    y,x=np.mgrid[0:128,0:128]
    image=np.stack([x,y,(x+2*y)%256,np.full_like(x,255)],axis=2).astype(np.uint8)
    image[uv_mask(target,128,128),:3]=255
    return source,target,image


class GeometryTests(unittest.TestCase):
    def setUp(self):
        self.source,self.target,self.image=fixture()

    def run_transfer(self,source=None,target=None,protected=(),image=None,**kwargs):
        return transfer(source or self.source,target or self.target,protected,
                        self.image if image is None else image,atlas_complete=True,**kwargs)

    def diagnostic(self,result,code=None):
        self.assertEqual(result.report["status"],"DIAGNOSTIC")
        self.assertIsNone(result.image)
        self.assertTrue(result.report["issues"])
        if code:
            self.assertIn(code,json.dumps(result.report["issues"]))

    def test_different_uv_layout_uses_geometry_and_exact_source_samples(self):
        result=self.run_transfer()
        self.assertEqual(result.report["status"],"READY_FOR_REVIEW")
        expected=np.zeros(self.image.shape[:2],bool)
        source_order=self.source.uv[:,[0,2,1]]
        for target_uv,source_uv in zip(self.target.uv,source_order):
            x,y,bary=raster(target_uv*[128,-128]+[0,128],128,128)
            np.testing.assert_array_equal(result.image[y,x,:3],sample(self.image,bary@source_uv)[:,:3])
            expected[y,x]=True
        self.assertEqual(result.report["metrics"]["covered_texels"],int(expected.sum()))

    def test_source_mesh_image_and_uv_are_unchanged(self):
        fingerprints=[m.fingerprint() for m in (self.source,self.target)]
        before=self.image.copy();result=self.run_transfer()
        self.assertEqual(fingerprints,[m.fingerprint() for m in (self.source,self.target)])
        np.testing.assert_array_equal(before,self.image)
        mask=uv_mask(self.source,128,128)
        np.testing.assert_array_equal(result.image[mask],before[mask])
        with self.assertRaises(ValueError):
            self.source.vertices[0,0]=0

    def test_alpha_is_unchanged(self):
        self.image[:,:,3]=128
        result=self.run_transfer()
        np.testing.assert_array_equal(result.image[:,:,3],self.image[:,:,3])

    def test_differing_source_target_alpha_is_diagnostic(self):
        self.image[uv_mask(self.target,128,128),3]=0
        self.diagnostic(self.run_transfer(),"ALPHA_MISMATCH")

    def test_bilinear_filter_never_samples_protected_neighbor(self):
        forbidden=np.zeros((128,128),bool);forbidden[0,0]=True
        with self.assertRaises(Diagnostic):
            sample(self.image,np.array([[1/128,1-1/128]]),forbidden)

    def test_only_target_and_bounded_gutter_can_change(self):
        result=self.run_transfer(settings=Settings(padding=0))
        mask=uv_mask(self.target,128,128)
        np.testing.assert_array_equal(result.image[~mask],self.image[~mask])

    def test_neighbor_island_and_guard_band_are_preserved(self):
        uv=np.array([[[.04,.65],[.20,.65],[.04,.81]]])
        other=replace(self.source,name="neighbor",triangles=self.source.triangles[:1],uv=uv,materials=("atlas",))
        result=self.run_transfer(protected=[other])
        self.assertIsNotNone(result.image)
        mask=uv_mask(other,128,128)
        np.testing.assert_array_equal(result.image[mask],self.image[mask])
        self.assertEqual(result.report["metrics"]["protected_changed_texels"],0)

    def test_auto_detects_rotated_translated_plane(self):
        angle=.71
        rotation=np.array([[np.cos(angle),-np.sin(angle),0],[np.sin(angle),np.cos(angle),0],[0,0,1]])
        source=replace(self.source,vertices=self.source.vertices@rotation.T+[3,4,5])
        target=replace(self.target,vertices=self.target.vertices@rotation.T+[3,4,5])
        result=self.run_transfer(source=source,target=target)
        self.assertIsNotNone(result.image)
        self.assertGreater(abs(np.dot(result.report["symmetry"]["normal"],rotation[:,0])),.999999)

    def test_explicit_plane_and_nonunit_normal(self):
        self.assertIsNotNone(self.run_transfer(plane=Plane((2,0,0),0)).image)

    def test_bad_explicit_plane(self):
        self.diagnostic(self.run_transfer(plane=Plane((0,1,0),0)),"PLANE_NOT_SEPARATING")

    def test_asymmetry_returns_diagnostic_without_partial_texture(self):
        v=self.target.vertices.copy();v[0,1]+=.02
        self.diagnostic(self.run_transfer(target=replace(self.target,vertices=v)),"ASYMMETRIC_GEOMETRY")

    def test_wrong_topology_is_rejected(self):
        target=replace(self.target,triangles=self.target.triangles[:3],uv=self.target.uv[:3],materials=("atlas",)*3)
        self.diagnostic(self.run_transfer(target=target),"TOPOLOGY_MISMATCH")

    def test_inverted_normals_are_rejected(self):
        target=replace(self.target,normals=-self.target.corner_normals())
        self.diagnostic(self.run_transfer(target=target),"NORMAL_MISMATCH")

    def test_zero_authored_normals_use_geometric_validation_with_warning(self):
        normals=self.target.corner_normals().copy();normals[0,0]=0
        result=self.run_transfer(target=replace(self.target,normals=normals))
        self.assertIsNotNone(result.image)
        self.assertEqual(result.report["symmetry"]["geometric_normal_fallback_triangles"],1)
        self.assertEqual(result.report["warnings"][0]["code"],"ZERO_AUTHORED_NORMALS")

    def test_nonfinite_normals_are_diagnostic(self):
        normals=self.target.corner_normals().copy();normals[0,0]=np.nan
        self.diagnostic(self.run_transfer(target=replace(self.target,normals=normals)),"INVALID_NORMALS")

    def test_coincident_vertices_are_ambiguous(self):
        source=replace(self.source,vertices=np.vstack([self.source.vertices,self.source.vertices[0]]))
        target=replace(self.target,vertices=np.vstack([self.target.vertices,self.target.vertices[0]]))
        self.diagnostic(self.run_transfer(source=source,target=target),"AMBIGUOUS_CORRESPONDENCE")

    def test_target_source_overlap(self):
        self.diagnostic(self.run_transfer(target=replace(self.target,uv=self.source.uv)),"OVERLAPPING_UV")

    def test_internal_target_uv_overlap(self):
        uv=self.target.uv.copy();uv[1]=uv[0]
        self.diagnostic(self.run_transfer(target=replace(self.target,uv=uv)),"OVERLAPPING_UV")

    def test_internal_source_uv_stack_is_read_only_and_reported(self):
        uv=self.source.uv.copy();uv[1]=uv[0]
        result=self.run_transfer(source=replace(self.source,uv=uv))
        self.assertIsNotNone(result.image)
        self.assertEqual(result.report["warnings"][0]["code"],"SOURCE_UV_OVERLAP_READ_ONLY")

    def test_subpixel_overlap_is_detected_continuously(self):
        center=self.target.uv[0].mean(axis=0)
        uv=np.array([[center,center+[1e-4,0],center+[0,1e-4]]])
        other=replace(self.source,name="tiny_neighbor",triangles=self.source.triangles[:1],uv=uv,materials=("atlas",))
        self.assertFalse(uv_mask(other,128,128).any())
        self.diagnostic(self.run_transfer(protected=[other]),"OVERLAPPING_UV")

    def test_missing_material(self):
        self.diagnostic(self.run_transfer(target=replace(self.target,materials=(None,)*4)),"MISSING_MATERIAL")

    def test_missing_uv(self):
        self.diagnostic(self.run_transfer(target=replace(self.target,uv=np.zeros((0,3,2)))),"MISSING_UV")

    def test_degenerate_uv(self):
        uv=self.target.uv.copy();uv[0]=uv[0,0]
        self.diagnostic(self.run_transfer(target=replace(self.target,uv=uv)),"DEGENERATE_UV")

    def test_udim_is_not_silently_wrapped(self):
        self.diagnostic(self.run_transfer(target=replace(self.target,uv=self.target.uv+[1,0])),"UNSUPPORTED_UV_TILE")

    def test_nan_coordinates(self):
        v=self.target.vertices.copy();v[0,0]=np.nan
        self.diagnostic(self.run_transfer(target=replace(self.target,vertices=v)),"NONFINITE_DATA")

    def test_wrong_image_dtype(self):
        self.diagnostic(self.run_transfer(image=self.image.astype(float)),"UNSUPPORTED_IMAGE")

    def test_rgb_and_nonsquare_resolution(self):
        image=np.full((96,160,3),128,np.uint8)
        result=self.run_transfer(image=image)
        self.assertEqual(result.image.shape,image.shape)

    def test_complete_atlas_scope_must_be_asserted(self):
        self.diagnostic(transfer(self.source,self.target,[],self.image),"INCOMPLETE_ATLAS_SCOPE")

    def test_resource_budgets_fail_closed(self):
        self.diagnostic(self.run_transfer(settings=Settings(max_pixels=1)),"RESOURCE_LIMIT")
        self.diagnostic(self.run_transfer(settings=Settings(max_vertex_pairs=1)),"RESOURCE_LIMIT")
        self.diagnostic(self.run_transfer(settings=Settings(max_uv_pairs=1)),"RESOURCE_LIMIT")

    def test_large_tolerance_cannot_hide_asymmetry(self):
        self.diagnostic(self.run_transfer(settings=Settings(absolute_tolerance=100)),"INVALID_SETTINGS")

    def test_runtime_and_visual_status_not_promoted_by_core(self):
        verification=self.run_transfer().report["verification"]
        self.assertEqual(verification["maya_runtime"],"NOT_RUN")
        self.assertEqual(verification["visual_qa"],"NOT_REVIEWED")
        self.assertEqual(verification["production"],"NOT_READY")

    def test_maya_not_imported_by_core(self):
        self.assertNotIn("maya.api.OpenMaya",sys.modules)


class FileTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.source,self.target,self.image=fixture()
        self.input=self.root/"input.png";Image.fromarray(self.image).save(self.input)
        self.result=transfer(self.source,self.target,[],self.image,atlas_complete=True)

    def tearDown(self):
        self.temp.cleanup()

    def preview(self):
        return write_preview(self.result,self.root/"preview",before=self.image,
            context=dict(texture_path=str(self.input),texture_sha256=sha256(self.input)))

    def test_roundtrip_png(self):
        image,metadata,digest=read_png(self.input)
        np.testing.assert_array_equal(image,self.image)
        self.assertEqual(digest,sha256(self.input))

    def test_publish_requires_explicit_review(self):
        preview=self.preview()
        with self.assertRaises(Diagnostic):
            publish(preview,self.root/"published")
        output=publish(preview,self.root/"published",reviewed=True)
        np.testing.assert_array_equal(np.array(Image.open(output)),self.result.image)

    def test_no_overwriting_previous_preview_or_publish(self):
        preview=self.preview();before=sha256(preview/"BaseColor_Preview.png")
        with self.assertRaises(FileExistsError):
            self.preview()
        publish(preview,self.root/"published",reviewed=True)
        with self.assertRaises(FileExistsError):
            publish(preview,self.root/"published",reviewed=True)
        self.assertEqual(before,sha256(preview/"BaseColor_Preview.png"))

    def test_changed_input_is_rejected(self):
        preview=self.preview();Image.new("RGBA",(128,128),"red").save(self.input)
        with self.assertRaises(Diagnostic):
            publish(preview,self.root/"published",reviewed=True)

    def test_tampered_preview_is_rejected(self):
        preview=self.preview();(preview/"BaseColor_Preview.png").write_bytes(b"changed")
        with self.assertRaises(Diagnostic):
            publish(preview,self.root/"published",reviewed=True)

    def test_diagnostic_has_report_but_no_texture_and_cannot_publish(self):
        result=transfer(self.source,self.target,[],self.image,atlas_complete=False)
        preview=write_preview(result,self.root/"diagnostic")
        self.assertEqual([p.name for p in preview.iterdir()],["Transfer_Report.json"])
        with self.assertRaises(Diagnostic):
            publish(preview,self.root/"published",reviewed=True)

    def test_high_bit_depth_png_is_rejected(self):
        path=self.root/"16bit.png";Image.fromarray(np.zeros((4,4),np.uint16)).save(path)
        with self.assertRaises(Diagnostic):
            read_png(path)

    def test_png_pixel_budget_is_checked_before_decode(self):
        with self.assertRaises(Diagnostic):
            read_png(self.input,max_pixels=4)

    def test_palette_png_is_rejected(self):
        path=self.root/"palette.png";Image.new("P",(4,4)).save(path)
        with self.assertRaises(Diagnostic):
            read_png(path)

    def test_snapshot_cli_generates_candidate_without_maya(self):
        def dto(mesh):
            return dict(name=mesh.name,vertices=mesh.vertices.tolist(),triangles=mesh.triangles.tolist(),
                        uv=mesh.uv.tolist(),materials=list(mesh.materials))
        snapshot=self.root/"snapshot.json"
        snapshot.write_text(json.dumps(dict(source=dto(self.source),target=dto(self.target),
                            protected=[],atlas_complete=True)),encoding="utf-8")
        env=dict(os.environ,PYTHONPATH=str(Path(__file__).resolve().parents[1]/"scripts"))
        run=subprocess.run([sys.executable,"-m","maya_toolkit.mirror_texture_transfer",str(snapshot),
                            str(self.input),str(self.root/"cli")],env=env,capture_output=True,text=True,timeout=30)
        self.assertEqual(run.returncode,0,run.stderr)
        self.assertTrue((self.root/"cli/BaseColor_Preview.png").is_file())
        publish(self.root/"cli",self.root/"cli_published",reviewed=True)
        snapshot.write_text("{}",encoding="utf-8")
        with self.assertRaises(Diagnostic):
            publish(self.root/"cli",self.root/"stale_snapshot_publish",reviewed=True)

    def test_cli_invalid_input_generates_diagnostic_report(self):
        env=dict(os.environ,PYTHONPATH=str(Path(__file__).resolve().parents[1]/"scripts"))
        run=subprocess.run([sys.executable,"-m","maya_toolkit.mirror_texture_transfer",str(self.root/"missing.json"),
                            str(self.input),str(self.root/"cli_diagnostic")],env=env,capture_output=True,text=True,timeout=30)
        self.assertEqual(run.returncode,2,run.stderr)
        report=json.loads((self.root/"cli_diagnostic/Transfer_Report.json").read_text())
        self.assertEqual(report["status"],"DIAGNOSTIC")
        self.assertFalse((self.root/"cli_diagnostic/BaseColor_Preview.png").exists())


if __name__=="__main__":
    unittest.main()
