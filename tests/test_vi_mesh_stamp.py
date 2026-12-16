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
    slot_uvs,
    transform,
)
from tools.vi_mesh_stamp.library import EXTRAS, LIBRARY, make_preset, presets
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
                    self.assertEqual(LIBRARY[key][1](), (points, faces))
                    self.assertEqual(label, preset.label)
                    self.assertEqual(tuple(points), preset.points[:len(points)])
                    sides = [f for f in faces if len(f) <= 4 and any(points[i][2] for i in f)]
                    self.assertEqual(sides, [f for f in preset.faces if len(f) == 4])
                    self.assertEqual(LIBRARY[key][2], angle)
                    self.assertEqual(min(p[2] for p in preset.points), 0)

    def test_single_uv_shell_and_open_contact_rims(self):
        library = presets(include_extras=True)
        self.assertEqual(len(library), len(LIBRARY) + len(EXTRAS))
        for preset in library:
            with self.subTest(shape=preset.label):
                self.assertEqual(preset.faces, preset.uv_faces)
                self.assertEqual(len(preset.points), len(preset.uvs))
                self.assertTrue(all(0 < v < 1 for uv in preset.uvs for v in uv))
                directed = set()
                for face in preset.faces:
                    self.assertIn(len(face), (3, 4))
                    self.assertTrue(any(preset.points[i][2] > 0 for i in face))
                    for index, b in enumerate(face):
                        a, c = face[index - 1], face[(index + 1) % len(face)]
                        self.assertNotIn((a, b), directed)
                        directed.add((a, b))
                        x, y = preset.uvs[a]
                        u, v = preset.uvs[b]
                        s, t = preset.uvs[c]
                        self.assertGreater((u-x)*(t-v) - (v-y)*(s-u), 1e-8)
                rim = [(a, b) for a, b in directed if (b, a) not in directed]
                base = [i for i, p in enumerate(preset.points) if p[2] == 0]
                self.assertCountEqual([a for a, b in rim], base)
                self.assertCountEqual([b for a, b in rim], base)
                connected = {0}
                while True:
                    extended = connected | {b for a, b in directed if a in connected}
                    if extended == connected:
                        break
                    connected = extended
                self.assertEqual(connected, set(range(len(preset.uvs))))

    def test_hex_button_centre_and_concentric_rings(self):
        mesh = make_preset("Button_6")
        self.assertEqual(mesh.uvs[-1], (0.5, 0.5))
        self.assertEqual(mesh.points[-1], (0, 0, .22))
        self.assertEqual([f for f in mesh.faces if len(f) == 3],
                         [(12 + i, 12 + (i + 1) % 6, 18) for i in range(6)])
        previous = 1
        for start in (0, 6, 12):
            radii = [math.dist(uv, mesh.uvs[-1]) for uv in mesh.uvs[start:start + 6]]
            self.assertAlmostEqual(min(radii), max(radii))
            self.assertLess(max(radii), previous)
            previous = min(radii)

    def test_uv_packing_across_rows_and_tiles(self):
        mesh = make_preset("Button_6")
        for slot, col, row in ((0, 0, 0), (1, 1, 0), (12, 0, 1), (143, 11, 11),
                               (144, 12, 0), (1440, 0, 12)):
            for u, v in slot_uvs(mesh.uvs, slot):
                self.assertTrue(col < u * 12 < col + 1 and row < v * 12 < row + 1)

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
