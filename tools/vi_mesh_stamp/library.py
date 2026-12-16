"""P01 source recipes and open-backed, single-shell stamps. Local +Z points outward."""

import math
from functools import lru_cache

from .geometry import Preset, cross, dot, unit


def regular(n, rx, ry):
    a = math.pi / n
    return [
        (rx * math.cos(a + 2 * math.pi * i / n), ry * math.sin(a + 2 * math.pi * i / n)) for i in range(n)
    ]


def rect(w, h, cut=0):
    x, y = w / 2, h / 2
    if not cut:
        return [(-x, -y), (x, -y), (x, y), (-x, y)]
    c = min(cut, x * 0.8, y * 0.8)
    return [
        (-x + c, -y),
        (x - c, -y),
        (x, -y + c),
        (x, y - c),
        (x - c, y),
        (-x + c, y),
        (-x, y - c),
        (-x, -y + c),
    ]


def solid(rings):
    """CCW contours, bottom to top; closed solid, quad sides and planar caps."""
    n = len(rings[0][0])
    points = []
    faces = []
    for contour, z in rings:
        assert len(contour) == n
        points += [(x, y, z) for x, y in contour]
    faces.append(tuple(reversed(range(n))))
    for k in range(len(rings) - 1):
        a, b = k * n, (k + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((a + i, a + j, b + j, b + i))
    faces.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return points, faces


def button(n, oval=False, bevel=True):
    rx, ry = (0.36, 0.56) if oval else (0.5, 0.5)
    contour = regular(n, rx, ry)
    rings = [(contour, 0), (contour, 0.13 if bevel else 0.18)]
    if bevel:
        rings.append((regular(n, rx * 0.78, ry * 0.78), 0.22))
    return solid(rings)


def plate(w, h, depth, cut=0):
    base = rect(w, h, cut)
    inset = min(w, h) * 0.12
    top = rect(w - 2 * inset, h - 2 * inset, max(cut - inset * 0.55, cut * 0.35) if cut else 0)
    return solid([(base, 0), (base, depth * 0.55), (top, depth)])


def box():
    return solid([(rect(0.82, 0.82), 0), (rect(1, 1), 0.09), (rect(1, 1), 0.56), (rect(0.82, 0.82), 0.65)])


def frame(chamfer=False):
    """Closed frame, true hole, single front bevel on inner and outer rim."""
    w, h, iw, ih = 1.2, 0.88, 0.83, 0.51
    c = 0.11 if chamfer else 0
    ci = 0.065 if chamfer else 0
    b = 0.045
    # Each layer is ordered outer, inner. Top face has a narrower band.
    contours = [
        rect(w, h, c),
        rect(iw, ih, ci),
        rect(w, h, c),
        rect(iw, ih, ci),
        rect(w - 2 * b, h - 2 * b, c * 0.8),
        rect(iw + 2 * b, ih + 2 * b, ci * 1.1),
    ]
    zs = [0, 0, 0.105, 0.105, 0.17, 0.17]
    n = len(contours[0])
    pts = []
    faces = []
    for contour, z in zip(contours, zs):
        pts += [(x, y, z) for x, y in contour]
    # Bottom ring faces down; outside faces out; inside faces into hole.
    for i in range(n):
        j = (i + 1) % n
        faces += [
            (i, n + i, n + j, j),
            (i, j, 2 * n + j, 2 * n + i),
            (n + j, n + i, 3 * n + i, 3 * n + j),
            (2 * n + i, 2 * n + j, 4 * n + j, 4 * n + i),
            (3 * n + j, 3 * n + i, 5 * n + i, 5 * n + j),
            (4 * n + i, 4 * n + j, 5 * n + j, 5 * n + i),
        ]
    return pts, faces


# Every item is independent. Local +Z is outward; origin is base centre.
LIBRARY = {
    "Button_6": ("Button 6", lambda: button(6), 75),
    "Button_8": ("Button 8", lambda: button(8), 75),
    "Flat_6": ("Flat 6", lambda: button(6, bevel=False), 75),
    "Flat_8": ("Flat 8", lambda: button(8, bevel=False), 75),
    "Oval_8": ("Oval 8", lambda: button(8, oval=True), 75),
    "Plate_4": ("Plate 4", lambda: plate(1, 0.74, 0.18), 50),
    "Plate_8": ("Plate 8", lambda: plate(1, 0.74, 0.18, 0.12), 60),
    "Buckle_4": ("Frame 4", lambda: frame(False), 50),
    "Buckle_8": ("Frame 8", lambda: frame(True), 60),
    "Tongue": ("Tongue", lambda: plate(0.57, 0.16, 0.13, 0.045), 60),
    "Block": ("Block", box, 50),
    "Rivet_6": (
        "Rivet 6",
        lambda: solid(
            [(regular(6, 0.34, 0.34), 0), (regular(6, 0.34, 0.34), 0.08), (regular(6, 0.25, 0.25), 0.14)]
        ),
        75,
    ),
}


def diamond():
    base = [(0, -.56), (.38, 0), (0, .56), (-.38, 0)]
    top = [(x * .75, y * .75) for x, y in base]
    return solid([(base, 0), (base, .08), (top, .16)])


def stud():
    return solid([(regular(8, radius, radius), z)
                  for radius, z in ((.4, 0), (.4, .08), (.30, .24), (.15, .32))])


EXTRAS = {
    "Button_12": ("Button 12", lambda: button(12), 75),
    "Diamond": ("Diamond", diamond, 50),
    "Stud": ("Stud", stud, 75),
    "Bar": ("Bar", lambda: plate(1, .28, .11), 50),
}


def tri_count(faces):
    return sum(len(f) - 2 for f in faces)


@lru_cache(maxsize=2)
def presets(include_extras=False):
    keys = (*LIBRARY, *EXTRAS) if include_extras else LIBRARY
    return tuple(make_preset(key) for key in keys)


def unfold(points, width, rectangular, hollow):
    """Unroll the walls away from the front, sharing one UV per mesh vertex.

    Each layer has the same ordered corners. Frames interleave outer and
    inner contours, so the inside wall unfolds towards the hole.
    """
    uv = [None] * len(points)
    for i in reversed(range(len(points))):
        x, y, z = points[i]
        above = i + width
        if above >= len(points):
            uv[i] = x, y
            continue
        a, b, height = points[above]
        u, v = uv[above]
        if rectangular:
            direction = -1 if hollow and i % width >= width // 2 else 1
            du = math.hypot(x - a, height - z)
            dv = math.hypot(y - b, height - z)
            uv[i] = u + direction * math.copysign(du, x), v + direction * math.copysign(dv, y)
        else:
            scale = math.dist(points[i], points[above]) / math.hypot(x, y)
            uv[i] = u + x * scale, v + y * scale
    return uv


def stamp_surface(key, points, faces):
    width = sum(p[2] == 0 for p in points)
    hollow = key.startswith("Buckle_")
    rectangular = hollow or key.startswith("Plate_") or key in ("Block", "Tongue", "Bar")
    uv = unfold(points, width, rectangular, hollow)
    surface = []
    for face in faces:
        if all(points[i][2] == 0 for i in face):
            continue
        if len(face) <= 4:
            surface.append(face)
            continue
        # The only remaining n-gon is a convex, centred front cap.
        centre = len(points)
        points.append((0.0, 0.0, points[face[0]][2]))
        uv.append((0.0, 0.0))
        surface.extend((a, b, centre) for a, b in zip(face, face[1:] + face[:1]))
    extent = max(abs(value) for pair in uv for value in pair)
    scale = 0.47 / extent
    return surface, tuple((0.5 + u * scale, 0.5 + v * scale) for u, v in uv)


def make_preset(key):
    label, recipe, smoothing_angle = LIBRARY[key] if key in LIBRARY else EXTRAS[key]
    points, faces = recipe()
    faces, uv_coords = stamp_surface(key, points, faces)
    threshold = math.cos(math.radians(smoothing_angle))
    adjacent = {}
    smooth = set()
    for face in faces:
        a, b, c = (points[i] for i in face[:3])
        u = unit(tuple(x - y for x, y in zip(b, a)))
        n = unit(cross(u, tuple(x - y for x, y in zip(c, a))))
        for i, j in zip(face, face[1:] + face[:1]):
            edge = tuple(sorted((i, j)))
            if edge in adjacent and dot(adjacent[edge], n) >= threshold - 1e-12:
                smooth.add(edge)
            adjacent[edge] = n
    loops = tuple(faces)
    return Preset(label, tuple(points), loops, uv_coords, loops, frozenset(smooth))
