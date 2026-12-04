import hashlib
import importlib.util
import math
import subprocess
import sys
import tempfile
import unittest
import zipfile
from collections import Counter
from pathlib import Path

from tools.vi_mesh_stamp.geometry import (
    AXES,
    Settings,
    cross,
    dot,
    frame,
    matrix,
    oriented_box,
    principal_axes,
    transform,
)
from tools.vi_mesh_stamp.library import LIBRARY, make_preset, presets
from tools.vi_mesh_stamp.qa.fixtures import SCENES, ascii_scene, contents


class GeometryTests(unittest.TestCase):
    def assertPoint(self, actual, expected):
        for x, y in zip(actual, expected):
            self.assertAlmostEqual(x, y, places=8)

    def test_p01_archive_and_all_twelve_recipes(self):
        archive = SCENES.parent / "VI_Mesh_Stamp_P01.zip"
        self.assertEqual(
            hashlib.sha256(archive.read_bytes()).hexdigest(),
            "b5a7faeb612840fc8a3b067d692515ce9e1b8ec44ec7c7214cb16828a8a6469f",
        )
        with tempfile.TemporaryDirectory() as temp, zipfile.ZipFile(archive) as z:
            for name in ("vi_mesh_stamp.py", "test_geometry.py"):
                z.extract(name, temp)
            result = subprocess.run(
                [sys.executable, "-B", "test_geometry.py"], cwd=temp, capture_output=True, check=False
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            spec = importlib.util.spec_from_file_location("p01_baseline", Path(temp) / "vi_mesh_stamp.py")
            baseline = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(baseline)
            self.assertEqual(list(LIBRARY), list(baseline.LIBRARY))
            self.assertEqual(len(presets()), 12)
            for key, preset in zip(LIBRARY, presets()):
                with self.subTest(key=key):
                    label, make, angle = baseline.LIBRARY[key]
                    points, faces = make()
                    self.assertEqual(
                        (label, tuple(points), tuple(faces)), (preset.label, preset.points, preset.faces)
                    )
                    self.assertEqual(LIBRARY[key][2], angle)
                    self.assertEqual(min(p[2] for p in preset.points), 0)
                    for face in preset.uv_faces:
                        coords = [preset.uvs[i] for i in face]
                        self.assertTrue(all(0 <= v <= 1 for xy in coords for v in xy))
                        self.assertGreater(
                            sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(coords, coords[1:] + coords[:1])), 0
                        )

    def test_scene_bytes(self):
        cases = contents()
        self.assertEqual(set(cases), {p.stem for p in SCENES.glob("*.ma")})
        for name, items in cases.items():
            with self.subTest(name=name):
                self.assertEqual((SCENES / (name + ".ma")).read_bytes().decode(), ascii_scene(items))

    def test_loops_winding_uv_and_boundaries(self):
        for name, items in contents().items():
            for _, mesh, _ in items:
                with self.subTest(scene=name, label=mesh.label):
                    edges, polygons = mesh.edges()
                    uses = Counter()
                    directed = set()
                    for f, loop in zip(mesh.faces, polygons):
                        p = mesh.points[f[0]]
                        n = [0.0, 0.0, 0.0]
                        for i, k in enumerate(loop):
                            a, b, _ = edges[k if k >= 0 else -k - 1]
                            if k < 0:
                                a, b = b, a
                            self.assertEqual((a, b), (f[i], f[(i + 1) % len(f)]))
                            self.assertNotIn((a, b), directed)
                            directed.add((a, b))
                            uses[tuple(sorted((a, b)))] += 1
                            term = cross(
                                tuple(x - y for x, y in zip(mesh.points[a], p)),
                                tuple(x - y for x, y in zip(mesh.points[b], p)),
                            )
                            n = [x + y for x, y in zip(n, term)]
                        self.assertGreater(dot(n, n), 1e-12)
                    self.assertLessEqual(max(uses.values()), 2)
                    borders = sum(v == 1 for v in uses.values())
                    self.assertEqual(
                        borders,
                        {"plane": 4, "incline": 4, "curved-cloth": 32, "combined-shells": 32}.get(name, 0),
                    )

    def test_closed_meshes_face_outward(self):
        for items in contents().values():
            for _, mesh, _ in items:
                if mesh.label not in ("Frame", "Button"):
                    continue
                # Signed volume from oriented triangle fans is positive for outward winding.
                volume = (
                    sum(
                        dot(mesh.points[f[0]], cross(mesh.points[f[i]], mesh.points[f[i + 1]]))
                        for f in mesh.faces
                        for i in range(1, len(f) - 1)
                    )
                    / 6
                )
                self.assertGreater(volume, 0)

    def test_frame_degenerate_hint(self):
        for normal in ((1, 0, 0), (0.2, -0.9, 0.6), (-0.001, 1, 0)):
            axes = frame(normal, normal)
            self.assertPoint(cross(axes[0], axes[1]), axes[2])
            self.assertAlmostEqual(dot(axes[0], axes[1]), 0)

    def test_base_contact_and_adjust(self):
        mesh = make_preset("Buckle_4")
        axes = frame((-0.4, 0.6, -1), (1, 0, 0))
        m = matrix(mesh, axes, (2, -4, 7), Settings(3, 0.2, 31, 0.5))
        pts = [transform(p, m) for p in mesh.points]
        expected_height = dot((2, -4, 7), axes[2]) - 0.2
        self.assertAlmostEqual(min(dot(p, axes[2]) for p in pts), expected_height)
        self.assertAlmostEqual(max(dot(p, axes[2]) for p in pts) - expected_height, 0.17 * 3 * 0.5)
        self.assertGreater(dot(cross(m[:3], m[4:7]), m[8:11]), 0)

    def test_frozen_rotated_scaled_fit(self):
        mesh = make_preset("Buckle_4")
        axes = frame((-0.4, 0.6, -1), (1, 0, 0))
        anchor = (-7, 1, 2)
        m = matrix(mesh, axes, anchor, Settings(rotation=43), fit=(4, 3, 0.7))
        pts = [transform(p, m) for p in mesh.points]
        axes = principal_axes(pts, AXES)
        center, dims = oriented_box(pts, axes)
        self.assertPoint(center, anchor)
        self.assertPoint(dims, (4, 3, 0.7))
        rebuilt = [transform(p, matrix(mesh, axes, center, Settings(), fit=dims)) for p in mesh.points]
        actual_center, actual_dims = oriented_box(rebuilt, axes)
        self.assertPoint(actual_center, center)
        self.assertPoint(actual_dims, dims)
        # Pivot mode seats the base while retaining all three fitted dimensions.
        pivot = (1, 2, 3)
        m = matrix(mesh, axes, pivot, Settings(), fit=dims, pivot=True)
        self.assertPoint(transform((0, 0, 0), m), pivot)

    def test_circular_button_basis(self):
        points = [
            (math.cos(i * math.tau / 8), y, math.sin(i * math.tau / 8)) for i in range(8) for y in (-0.1, 0.1)
        ]
        self.assertPoint(principal_axes(points, AXES)[0], AXES[0])


if __name__ == "__main__":
    unittest.main()
