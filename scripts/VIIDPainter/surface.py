"""Read and compare face-corner positions and UVs across Maya and Painter."""

from collections import defaultdict
from dataclasses import dataclass
import gzip
from itertools import product
import json
import math
from pathlib import Path

from .protocol import Conflict


UV_TOLERANCE = 1.5e-6
NEIGHBORS = tuple(product((-1, 0, 1), repeat=3))


@dataclass(frozen=True)
class Face:
    component: str
    corners: tuple


def write(path, faces):
    # A stable gzip header keeps unchanged Maya surfaces byte-identical.
    with Path(path).open("wb") as stream, gzip.GzipFile(fileobj=stream, filename="", mode="wb", mtime=0) as output:
        for face in faces:
            output.write((json.dumps([face.component, face.corners], separators=(",", ":"),
                                     ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8"))


def read(path, face_count):
    result = []
    with gzip.open(path, "rb") as stream:
        for _ in range(face_count):
            line = stream.readline(1_000_001)
            if not line or len(line) > 1_000_000:
                raise Conflict("The surface snapshot has an invalid face count or record.")
            component, corners = json.loads(line)
            if (not isinstance(component, str) or len(corners) < 3
                    or any(len(corner) != 5 or not all(math.isfinite(value) for value in corner)
                           for corner in corners)):
                raise Conflict("The surface snapshot has invalid corners. Bake again in Maya.")
            result.append(Face(component, tuple(map(tuple, corners))))
        if stream.read(1):
            raise Conflict("The surface snapshot has more faces than the manifest.")
    if len({face.component for face in result}) != face_count:
        raise Conflict("The surface snapshot repeats faces. Bake again in Maya.")
    return result


def coordinates(fields, length):
    values = tuple(map(float, fields[:length]))
    if len(values) != length or not all(math.isfinite(value) for value in values):
        raise ValueError("Invalid OBJ coordinates")
    return values


def obj_index(text, values):
    index = int(text)
    if index == 0 or index > len(values) or index < -len(values):
        raise ValueError("Invalid OBJ index")
    return values[index - 1 if index > 0 else index]


def read_obj(path, material):
    positions, uvs, polygons = [], [], []
    active = None
    with Path(path).open(encoding="utf-8-sig") as stream:
        for line in stream:
            fields = line.partition("#")[0].split(None, 1)
            if len(fields) != 2:
                continue
            keyword, data = fields
            if keyword == "v":
                positions.append(coordinates(data.split(), 3))
            elif keyword == "vt":
                uvs.append(coordinates(data.split(), 2))
            elif keyword == "usemtl":
                active = data.strip()
            elif keyword == "f" and active == material:
                corners = []
                for index in data.split():
                    vertex, uv, *_ = index.split("/")
                    corners.append(obj_index(vertex, positions) + obj_index(uv, uvs))
                if len(corners) < 3:
                    raise ValueError("Invalid OBJ polygon")
                polygons.append(tuple(corners))
    return polygons


def bucket(corners, width):
    return tuple(math.floor(sum(corner[axis] for corner in corners) / len(corners) / width)
                 for axis in range(3))


def corner_match(first, second, position_tolerance):
    return all(abs(a - b) <= position_tolerance for a, b in zip(first[:3], second[:3]))


def matching_polygon(source, target, position_tolerance):
    """Return 0 for a different surface, 1 for a UV difference and 2 for a match."""
    result = 0
    for start, first in enumerate(target):
        if not corner_match(source[0], first, position_tolerance):
            continue
        for step in (1, -1):
            uv_match = True
            for offset, source_corner in enumerate(source):
                target_corner = target[(start + step * offset) % len(target)]
                if not corner_match(source_corner, target_corner, position_tolerance):
                    break
                uv_match &= all(abs(a - b) <= UV_TOLERANCE for a, b in zip(source_corner[3:], target_corner[3:]))
            else:
                if uv_match:
                    return 2
                result = 1
    return result


def require_match(source, target, texture_set):
    """Compare the complete material surface without assuming face or vertex order."""
    extent = max((abs(axis) for face in source for corner in face.corners for axis in corner[:3]), default=0)
    # Painter's OBJ uses six decimal places and FBX vertices may round to float32.
    tolerance = max(2e-6, extent * 2e-7)
    width = tolerance * 2
    table = defaultdict(dict)
    for index, corners in enumerate(target):
        table[(len(corners), *bucket(corners, width))][index] = corners

    geometry_errors, uv_errors = [], []
    for face in source:
        cell = bucket(face.corners, width)
        match = None
        found_geometry = False
        for x, y, z in NEIGHBORS:
            candidates = table.get((len(face.corners), cell[0] + x, cell[1] + y, cell[2] + z))
            if not candidates:
                continue
            for index, polygon in candidates.items():
                level = matching_polygon(face.corners, polygon, tolerance)
                if level == 2:
                    match = index
                    break
                found_geometry |= level == 1
            if match is not None:
                del candidates[match]
                break
        if match is None:
            (uv_errors if found_geometry else geometry_errors).append(face.component)

    if geometry_errors or uv_errors or len(source) != len(target):
        details = []
        if len(source) != len(target):
            details.append(f"face count {len(source):,} in Maya vs {len(target):,} in Painter")
        if geometry_errors:
            details.append(f"{len(geometry_errors):,} Maya faces with unmatched geometry")
        if uv_errors:
            details.append(f"{len(uv_errors):,} Maya faces with unmatched UVs")
        raise Conflict(f"Surface mismatch for {texture_set!r}. " + " · ".join(details)
                       + ". Reload the matching mesh in Painter before sending.",
                       faces=(*geometry_errors, *uv_errors))
