from pathlib import Path
import tempfile
import unittest

from VIIDPainter import protocol, surface


A = ((-1, 0, 0, 0.1, 0.2), (0, 0, 0, 0.4, 0.2), (0, 1, 0, 0.4, 0.6), (-1, 1, 0, 0.1, 0.6))
B = ((1, 0, 0, 0.6, 0.2), (2, 0, 0, 0.9, 0.2), (1, 1, 0, 0.6, 0.6))


class SurfaceTests(unittest.TestCase):
    def test_reordered_faces_and_uv_corners_with_obj_precision(self):
        rounded = tuple((x + 5e-7, y, z, u - 5e-7, v) for x, y, z, u, v in A)
        reversed_rotated = tuple(reversed(rounded[1:] + rounded[:1]))
        surface.require_match([surface.Face("a", A), surface.Face("b", B)], [B, reversed_rotated], "same")

    def test_same_uv_values_on_different_corners_fail(self):
        remapped = tuple(corner[:3] + A[(index + 1) % len(A)][3:] for index, corner in enumerate(A))
        with self.assertRaisesRegex(protocol.Conflict, "unmatched UVs") as error:
            surface.require_match([surface.Face("a", A)], [remapped], "same")
        self.assertEqual(error.exception.faces, ("a",))

    def test_different_geometry_with_identical_uv_fails(self):
        moved = tuple((x + 1e-3, y, z, u, v) for x, y, z, u, v in A)
        with self.assertRaisesRegex(protocol.Conflict, "unmatched geometry") as error:
            surface.require_match([surface.Face("a", A)], [moved], "same")
        self.assertEqual(error.exception.faces, ("a",))

    def test_duplicate_multiplicity_and_missing_faces(self):
        source = [surface.Face("a", A), surface.Face("duplicate", A)]
        surface.require_match(source, [A, A], "same")
        with self.assertRaisesRegex(protocol.Conflict, "face count 2 in Maya vs 1 in Painter") as error:
            surface.require_match(source, [A], "same")
        self.assertEqual(error.exception.faces, ("duplicate",))
        with self.assertRaisesRegex(protocol.Conflict, "face count 1 in Maya vs 2 in Painter"):
            surface.require_match(source[:1], [A, A], "same")

    def test_obj_export_filters_original_material(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "base.obj"
            file.write_text(
                "v\t0 0 0\nv 1 0 0\nv 0 1 0\nvt 0 0\nvt 1 0\nvt 0 1\n"
                "usemtl Other\nf 1/1 2/2 3/3\nusemtl Original Name\nf -3/-3 -2/-2 -1/-1\n", encoding="utf-8",
            )
            polygons = surface.read_obj(file, "Original Name")
            self.assertEqual(polygons, [((0, 0, 0, 0, 0), (1, 0, 0, 1, 0), (0, 1, 0, 0, 1))])
