"""Deterministic Maya ASCII inputs. QA geometry is never registered as a P01 preset."""

import math
from pathlib import Path

from ..geometry import Preset, mesh_attributes

SCENES = Path(__file__).parent / "scenes"


def mesh(label, points, faces):
    # Per-corner UVs on purpose. Lost seams must be detectable even with equal counts.
    uvs, assigned = [], []
    for i, f in enumerate(faces):
        ids = []
        for j in range(len(f)):
            angle = math.tau * j / len(f)
            ids.append(len(uvs))
            uvs.append(((i % 7 + 0.5 + 0.4 * math.cos(angle)) / 7, (i % 5 + 0.5 + 0.4 * math.sin(angle)) / 5))
        assigned.append(tuple(ids))
    return Preset(label, tuple(points), tuple(tuple(f) for f in faces), tuple(uvs), tuple(assigned))


def patch(bent=False):
    n = 8 if bent else 1
    points = []
    for z in range(n + 1):
        for x in range(n + 1):
            u, v = 8 * x / n - 4, 8 * z / n - 4
            points.append((u, 1.4 * math.cos(u * 0.45) + 0.18 * math.sin(v) if bent else 0.0, v))
    faces = []
    for z in range(n):
        for x in range(n):
            a = z * (n + 1) + x
            faces.append((a, a + n + 1, a + n + 2, a + 1))
    return mesh("Cloth", points, faces)


def button(segments=48, bands=12):
    points = [(0.0, -0.24, 0.0)]
    for j in range(1, bands):
        a = math.pi * j / bands
        for i in range(segments):
            b = math.tau * i / segments
            points.append((math.sin(a) * math.cos(b), -0.24 * math.cos(a), math.sin(a) * math.sin(b)))
    points.append((0.0, 0.24, 0.0))

    def index(j, i):
        return 1 + (j - 1) * segments + i % segments

    faces = [(0, index(1, i), index(1, i + 1)) for i in range(segments)]
    for j in range(1, bands - 1):
        faces.extend(
            (index(j, i), index(j + 1, i), index(j + 1, i + 1), index(j, i + 1)) for i in range(segments)
        )
    faces.extend((index(bands - 1, i + 1), index(bands - 1, i), len(points) - 1) for i in range(segments))
    return mesh("Button", points, faces)


def buckle():
    points = []
    for y in (-0.18, 0.18):
        for x, z in ((2, 1.2), (1.6, 0.8)):
            points.extend((a * x, y, b * z) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)))
    faces = []
    for i in range(4):
        j = (i + 1) % 4
        faces.extend(
            (
                (i, j, j + 4, i + 4),
                (i + 8, i + 12, j + 12, j + 8),
                (i, i + 8, j + 8, j),
                (i + 4, j + 4, j + 12, i + 12),
            )
        )
    return mesh("Frame", points, faces)


def combined():
    cloth, detail = patch(True), button(12, 4)
    points = cloth.points + tuple((x, y + 1.9, z) for x, y, z in detail.points)
    return mesh(
        "Garment", points, cloth.faces + tuple(tuple(i + len(cloth.points) for i in f) for f in detail.faces)
    )


def contents():
    frame = buckle()
    # (transform name, mesh, local transform attributes)
    return {
        "plane": [("Plane", patch(), {})],
        "incline": [("Slope", patch(), {"r": (24, 12, -31), "t": (1, 2, -1)})],
        "curved-cloth": [("Cloth", patch(True), {})],
        "high-poly-buttons": [
            ("ButtonA", button(), {}),
            ("ButtonB", button(), {"t": (2.6, 1, 0), "r": (67, 12, 21)}),
        ],
        "oriented-buckles": [
            ("FrameA", frame, {"r": (13, 25, 57)}),
            ("FrameB", frame, {"r": (78, 0, 90), "t": (5, 1, 0)}),
        ],
        "offset-pivot": [
            ("OffsetPivot", frame, {"rp": (1.1, 0.7, -0.4), "sp": (-0.2, 0.6, 0.9), "r": (32, 11, -6)})
        ],
        "scaled": [
            ("Mirrored", frame, {"s": (-1.3, 0.6, 2.1), "r": (12, 47, -32)}),
            ("Stretched", frame, {"s": (1.4, 2, 0.7), "t": (6, 0, 0)}),
        ],
        "combined-shells": [("Garment", combined(), {})],
    }


def ascii_scene(items):
    lines = [
        "//Maya ASCII 2026 scene",
        'requires maya "2026";',
        "currentUnit -l centimeter -a degree -t film;",
        'createNode lambert -n "qaCloth";',
        'setAttr ".c" -type "float3" 0.22 0.46 0.70;',
        'createNode shadingEngine -n "qaClothSG";',
        'setAttr ".ihi" 0;',
        'connectAttr "qaCloth.oc" "qaClothSG.ss";',
        'connectAttr "qaClothSG.pa" ":renderPartition.st" -na;',
    ]
    for name, preset, attrs in items:
        lines.append(f'createNode transform -n "{name}";')
        for attr, values in attrs.items():
            lines.append(f'setAttr ".{attr}" -type "double3" ' + " ".join(map(str, values)) + ";")
        lines.append(f'createNode mesh -n "{name}Shape" -p "{name}";')
        lines.extend(mesh_attributes(preset))
        lines.append(f'connectAttr "{name}Shape.iog" "qaClothSG.dsm" -na;')
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    for name, items in contents().items():
        (SCENES / (name + ".ma")).write_bytes(ascii_scene(items).encode("ascii"))
