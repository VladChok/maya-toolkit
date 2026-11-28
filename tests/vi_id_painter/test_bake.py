import tempfile
import unittest

import numpy as np

from VIIDPainter import bake, protocol, surface


class IDBakeTests(unittest.TestCase):
    def test_geometric_overlap_under_one_pixel(self):
        first = ((0.2, 0.2), (0.201, 0.2), (0.2, 0.201))
        overlapping = ((0.2001, 0.2001), (0.201, 0.2001), (0.2001, 0.201))
        self.assertTrue(bake.overlaps(first, overlapping))
        touching = ((0.201, 0.2), (0.202, 0.2), (0.201, 0.201))
        self.assertFalse(bake.overlaps(first, touching))
        sharing_edge = ((0.2, 0.201), (0.201, 0.2), (0.201, 0.201))
        self.assertFalse(bake.overlaps(first, sharing_edge))

    def test_padding_copies_nearest_and_uses_stable_tie(self):
        grid = np.zeros((16, 16), dtype=np.uint32)
        grid[7, 5] = 2
        grid[7, 7] = 1
        padded = bake.pad_labels(grid, 4)
        self.assertEqual(padded[7, 5], 2)
        self.assertEqual(padded[7, 6], 1)
        self.assertEqual(padded[11, 5], 2)
        self.assertEqual(padded[11, 4], 0)

    def test_stacked_same_id_and_manifest_checksum(self):
        item = protocol.ColorID.new("Black", (0, 0, 0))
        uv = ((0.1, 0.1), (0.4, 0.1), (0.1, 0.4))
        with tempfile.TemporaryDirectory() as output:
            destination, _ = bake.export(
                [bake.Triangle("a", uv, item.id), bake.Triangle("b", uv[::-1], item.id)],
                [item], faces=[surface.Face(name, tuple((u, v, 0, u, v) for u, v in uv)) for name in ("a", "b")],
                scene_id="01" * 16, material="Mat", texture_set="Mat", uv_set="map1",
                resolution=512, padding=4, output=output,
            )
            manifest, colors = protocol.load_bundle(destination)
            self.assertEqual(colors, (item,))
            self.assertEqual(manifest["colors"][0]["faces"], 2)
            self.assertNotEqual(manifest["background"], [0, 0, 0])
            image = destination / protocol.PNG_NAME
            snapshot = destination / protocol.SURFACE_NAME
            original = snapshot.read_bytes()
            snapshot.write_bytes(original + b"x")
            with self.assertRaisesRegex(protocol.Conflict, "surface snapshot differs"):
                protocol.load_bundle(destination)
            snapshot.write_bytes(original)
            image.write_bytes(image.read_bytes() + b"x")
            with self.assertRaisesRegex(protocol.Conflict, "differs"):
                protocol.load_bundle(destination)

    def test_stacked_different_ids_fail_before_write(self):
        items = [protocol.ColorID.new("Red", (255, 0, 0)), protocol.ColorID.new("Green", (0, 255, 0))]
        uv = ((0.1, 0.1), (0.4, 0.1), (0.1, 0.4))
        second_uv = tuple((u + 0.5, v) for u, v in uv)
        entries = [(str(i), item, polygon) for offset, polygon in ((0, uv), (2, second_uv))
                   for i, item in enumerate(items, offset)]
        with tempfile.TemporaryDirectory() as output:
            with self.assertRaisesRegex(protocol.Conflict, "UV overlap") as error:
                bake.export([bake.Triangle(name, polygon, item.id) for name, item, polygon in entries], items,
                            faces=[surface.Face(name, tuple((u, v, 0, u, v) for u, v in polygon))
                                   for name, _, polygon in entries],
                            scene_id="01" * 16, material="Mat", texture_set="Mat", uv_set="map1",
                            resolution=512, padding=4, output=output)
            self.assertEqual(set(error.exception.faces), {"0", "1", "2", "3"})

    def test_subpixel_components_and_warning(self):
        item = protocol.ColorID.new("Red", (255, 0, 0))
        uv = ((0.1, 0.1), (0.4, 0.1), (0.1, 0.4))
        tiny = ((0.7, 0.7), (0.70001, 0.7), (0.7, 0.70001))
        with tempfile.TemporaryDirectory() as output:
            bundle, _ = bake.export(
                [bake.Triangle("a", uv, item.id), bake.Triangle("tiny", tiny, item.id)], [item],
                faces=[surface.Face(name, tuple((u, v, 0, u, v) for u, v in polygon))
                       for name, polygon in (("a", uv), ("tiny", tiny))],
                scene_id="01" * 16, material="Mat", texture_set="Mat", uv_set="map1",
                resolution=512, padding=4, output=output,
            )
            manifest, _ = protocol.load_bundle(bundle)
            self.assertEqual(manifest["subpixel_components"], ["tiny"])
            self.assertEqual(protocol.subpixel_warning(manifest),
                             "Subpixel faces at 512 px (1 without a covered texel center).")


if __name__ == "__main__":
    unittest.main()
